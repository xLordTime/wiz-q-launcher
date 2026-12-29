//! Desktop backend. Qt and the adapter communicate through separate anonymous pipes.
mod db;
mod process;
use db::Profile;
use serde_json::{json, Value};
use std::{
    io::{self, BufRead, BufReader, Write},
    process::{Child, Command, Stdio},
    sync::mpsc::{self, RecvTimeoutError},
    thread,
    time::{Duration, Instant},
};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn send(mut w: impl Write, v: &Value) -> Result<()> {
    serde_json::to_writer(&mut w, v)?;
    w.write_all(b"\n")?;
    w.flush()?;
    Ok(())
}
fn emit(v: Value) -> Result<()> {
    send(io::stdout().lock(), &v)
}

fn adapter() -> Result<Child> {
    #[cfg(windows)]
    let mut command = {
        use std::os::windows::process::CommandExt;
        let mut cmd = Command::new(std::env::current_exe()?.with_file_name("WizQAdapter.exe"));
        cmd.arg("--desktop-adapter").creation_flags(0x08000000);
        cmd
    };
    #[cfg(not(windows))]
    let mut command = {
        let mut cmd = Command::new("python3");
        cmd.args(["-m", "wizq.desktop_service"]);
        cmd
    };
    Ok(command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?)
}

struct Routes {
    accounts: Vec<Value>,
    regions: Vec<Value>,
    languages: Vec<Value>,
}
impl Routes {
    fn plan(&self, v: &Value, profile: &Profile) -> std::result::Result<Value, &'static str> {
        if let Some(id) = v.get("id") {
            let id = id.as_str().ok_or("Ungültige Account-ID")?;
            if !self.accounts.iter().any(|a| a["id"] == id) {
                return Err("Unbekannter Account");
            }
            if profile.busy(id) {
                return Err("Account läuft bereits.");
            }
            Ok(json!({"op":"launch","id":id}))
        } else if self.regions.contains(&v["region"])
            && self.languages.contains(&v["language"])
            && v["steam"].is_boolean()
        {
            Ok(
                json!({"op":"launch","region":v["region"],"language":v["language"],"steam":v["steam"]}),
            )
        } else {
            Err("Ungültiges Startprofil")
        }
    }
}

enum Event {
    Ui(Value),
    Adapter(Value),
    Quit,
    Offline,
}
fn read_events(reader: impl BufRead, tx: mpsc::SyncSender<Event>, ui: bool) {
    for line in reader.lines() {
        let Ok(line) = line else { break };
        let Ok(v) = serde_json::from_str(&line) else {
            break;
        };
        if tx
            .send(if ui { Event::Ui(v) } else { Event::Adapter(v) })
            .is_err()
        {
            return;
        }
    }
    let _ = tx.send(if ui { Event::Quit } else { Event::Offline });
}

fn serve(child: &mut Child) -> Result<()> {
    let input = child.stdin.as_mut().ok_or("pipe")?;
    let mut output = BufReader::new(child.stdout.take().ok_or("pipe")?);
    let opened = loop {
        let mut line = String::new();
        output.read_line(&mut line)?;
        let response: Value = serde_json::from_str(&line)?;
        match response["op"].as_str() {
            Some("opened") => break response,
            Some("notice") => return emit(response),
            Some("locked") => {
                emit(response)?;
                let mut unlock = String::new();
                if io::stdin().read_line(&mut unlock)? == 0 {
                    return Ok(());
                }
                let request: Value = serde_json::from_str(&unlock)?;
                if request["op"] != "unlock" || !request["password"].is_string() {
                    return Err("unlock".into());
                }
                send(&mut *input, &request)?;
            }
            _ => return Err("handshake".into()),
        }
    };
    let mut profile = Profile::open(opened["database"].as_str().ok_or("path")?)?;
    let regions = opened["regions"].as_array().ok_or("regions")?.clone();
    let routes = Routes {
        accounts: profile.accounts(&regions)?,
        regions,
        languages: opened["languages"].as_array().ok_or("languages")?.clone(),
    };
    emit(
        json!({"op":"profile","accounts":routes.accounts,"regions":routes.regions,"languages":routes.languages,"delay":opened["delay"]}),
    )?;
    let (tx, rx) = mpsc::sync_channel(16);
    let other = tx.clone();
    thread::spawn(move || read_events(output, other, false));
    thread::spawn(move || read_events(io::stdin().lock(), tx, true));
    let mut active: Option<Value> = None;
    let interval = Duration::from_secs(5);
    let mut next = Instant::now() + interval;
    let service_result = (|| -> Result<()> {
        loop {
            if profile.running() && Instant::now() >= next {
                if profile.heartbeat(false, process::alive)? {
                    emit(profile.clients())?;
                }
                next = Instant::now() + interval;
            }
            let event = if profile.running() {
                match rx.recv_timeout(next.saturating_duration_since(Instant::now())) {
                    Ok(e) => e,
                    Err(RecvTimeoutError::Timeout) => continue,
                    Err(_) => return Err("channel".into()),
                }
            } else {
                rx.recv()?
            };
            match event {
                Event::Quit => return Ok(()),
                Event::Offline => return Err("worker".into()),
                Event::Ui(v) if v["op"] == "launch" && active.is_none() => {
                    match routes.plan(&v, &profile) {
                        Ok(job) => {
                            send(&mut *input, &job)?;
                            active = Some(job);
                        }
                        Err(message) => emit(json!({"op":"complete","message":message}))?,
                    }
                }
                Event::Adapter(data) => {
                    let job = active.take().ok_or("unexpected result")?;
                    if data["op"] == "started" {
                        if job["id"] != data["account_id"]
                            || !routes.regions.contains(&data["region"])
                        {
                            return Err("identity".into());
                        }
                        if !profile.running() {
                            next = Instant::now() + interval;
                        }
                        profile.start(&data)?;
                        emit(profile.clients())?;
                    } else if data["op"] != "failed" {
                        return Err("protocol".into());
                    }
                    emit(json!({"op":"complete","message":data["message"]}))?;
                }
                Event::Ui(_) => {}
            }
        }
    })();
    profile.heartbeat(true, process::alive)?;
    service_result
}

fn run() -> Result<()> {
    let mut child = adapter()?;
    let result = serve(&mut child);
    // Keep the adapter's profile lock until the last SQLite transaction is complete.
    drop(child.stdin.take());
    child.wait()?;
    result
}

fn main() {
    if run().is_err() {
        let _ = emit(
            json!({"op":"notice","message":"Profildienst unterbrochen. Profil prüfen und Desktop neu starten."}),
        );
        std::process::exit(1);
    }
}
