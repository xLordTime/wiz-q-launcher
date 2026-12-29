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
            let account = self
                .accounts
                .iter()
                .find(|a| a["id"] == id)
                .ok_or("Unbekannter Account")?;
            if account["blocked"] == true {
                return Err("Startmethode in Wiz Q 6 prüfen.");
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

// Steam can wait 183s, the window 180s and the login worker 115s.
// A missing reply beyond those limits must not permanently block the queue.
const START_LIMIT: Duration = Duration::from_secs(540);
const OPEN_LIMIT: Duration = Duration::from_secs(60);

fn next_wakeup(heartbeat: Option<Instant>, launch: Option<Instant>) -> Option<Instant> {
    heartbeat.into_iter().chain(launch).min()
}

fn serve(child: &mut Child, restoring: &mut bool) -> Result<()> {
    let input = child.stdin.as_mut().ok_or("pipe")?;
    let output = BufReader::new(child.stdout.take().ok_or("pipe")?);
    let (tx, rx) = mpsc::sync_channel(16);
    let other = tx.clone();
    thread::spawn(move || read_events(output, other, false));
    let opened = loop {
        let response = match rx.recv_timeout(OPEN_LIMIT) {
            Ok(Event::Adapter(data)) => data,
            Err(RecvTimeoutError::Timeout) => {
                return Err(io::Error::from(io::ErrorKind::TimedOut).into())
            }
            _ => return Err("adapter handshake".into()),
        };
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
    let mut routes = Routes {
        accounts: profile.accounts(&regions)?,
        regions,
        languages: opened["languages"].as_array().ok_or("languages")?.clone(),
    };
    emit(
        json!({"op":"profile","accounts":routes.accounts,"regions":routes.regions,"languages":routes.languages,"delay":opened["delay"],"stats":profile.stats()?,"groups":profile.groups()?,"options":opened["options"]}),
    )?;
    thread::spawn(move || read_events(io::stdin().lock(), tx, true));
    let mut active: Option<(Value, Instant)> = None;
    let interval = Duration::from_secs(5);
    let mut next = Instant::now() + interval;
    let mut locked = false;
    let service_result = (|| -> Result<()> {
        loop {
            if profile.running() && Instant::now() >= next {
                if profile.heartbeat(false, process::alive)? {
                    emit(profile.clients())?;
                }
                next = Instant::now() + interval;
            }
            let limit = active.as_ref().map(|(_, deadline)| *deadline);
            if limit.is_some_and(|d| Instant::now() >= d) {
                return Err(io::Error::from(io::ErrorKind::TimedOut).into());
            }
            let event =
                if let Some(deadline) = next_wakeup(profile.running().then_some(next), limit) {
                    match rx.recv_timeout(deadline.saturating_duration_since(Instant::now())) {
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
                Event::Ui(v) if v["op"] == "lock" && !locked && active.is_none() => {
                    locked = true;
                    send(&mut *input, &json!({"op":"lock"}))?;
                }
                Event::Ui(v) if locked => {
                    if v["op"] == "unlock" {
                        send(
                            &mut *input,
                            &json!({"op":"unlock","password":v["password"]}),
                        )?;
                    }
                }
                Event::Adapter(data) if locked && data["op"] == "locked" => emit(data)?,
                Event::Adapter(data) if locked && data["op"] == "unlocked" => {
                    locked = false;
                    emit(data)?;
                }
                Event::Ui(v) if v["op"] == "edit" && active.is_none() => {
                    let ok = profile.edit(&v).is_ok();
                    routes.accounts = profile.accounts(&routes.regions)?;
                    emit(json!({"op":"edited","accounts":routes.accounts,"ok":ok}))?;
                    emit(profile.clients())?;
                }
                Event::Ui(v) if v["op"] == "tools" && active.is_none() => {
                    // Exactly one writer owns the sessions during the entire switch.
                    profile.heartbeat(false, process::alive)?;
                    send(
                        &mut *input,
                        &json!({"op":"tools","page":v["page"],"selection":v["selection"]}),
                    )?;
                    loop {
                        match rx.recv()? {
                            Event::Adapter(data) if data["op"] == "visible" => {
                                emit(json!({"op":"visible"}))?
                            }
                            Event::Adapter(data) if data["op"] == "returned" => {
                                profile.resume()?;
                                next = Instant::now() + interval;
                                routes.accounts = profile.accounts(&routes.regions)?;
                                emit(
                                    json!({"op":"profile","accounts":routes.accounts,"regions":routes.regions,
                                    "languages":routes.languages,"delay":data["delay"],"selection":data["selection"],"stats":profile.stats()?,"groups":profile.groups()?, "options":data["options"],"message":data["message"]}),
                                )?;
                                emit(profile.clients())?;
                                break;
                            }
                            Event::Adapter(data) if data["op"] == "restart" => {
                                *restoring = true;
                                profile.resume()?;
                                return Ok(());
                            }
                            Event::Quit => return Ok(()),
                            Event::Ui(_) => continue,
                            _ => return Err("tools".into()),
                        }
                    }
                }
                Event::Ui(v) if v["op"] == "launch" && active.is_none() => {
                    match routes.plan(&v, &profile) {
                        Ok(job) => {
                            send(&mut *input, &job)?;
                            active = Some((job, Instant::now() + START_LIMIT));
                        }
                        Err(message) => {
                            emit(json!({"op":"complete","failed":true,"message":message}))?
                        }
                    }
                }
                Event::Adapter(data) => {
                    let (job, _) = active.take().ok_or("unexpected result")?;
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
                    emit(
                        json!({"op":"complete","failed":data["op"]=="failed","message":data["message"]}),
                    )?;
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
    let mut restoring = false;
    let result = serve(&mut child, &mut restoring);
    // Keep the adapter's profile lock until the last SQLite transaction is complete.
    drop(child.stdin.take());
    // A confirmed restore must not be interrupted while replacing the profile.
    if restoring {
        if !child.wait()?.success() {
            return Err("restore".into());
        }
        return emit(
            json!({"op":"notice","message":"Profil geschlossen. Bitte Desktop erneut öffnen."}),
        );
    }
    // Give the adapter time to release the profile, even on a broken pipe.
    // Only the adapter is ours to terminate, never Steam or the game.
    let deadline = Instant::now() + Duration::from_secs(15);
    while child.try_wait()?.is_none() {
        if Instant::now() >= deadline {
            child.kill()?;
            child.wait()?;
            return Err(io::Error::from(io::ErrorKind::TimedOut).into());
        }
        thread::sleep(Duration::from_millis(25));
    }
    result
}

fn main() {
    if let Err(error) = run() {
        let message = if error
            .downcast_ref::<io::Error>()
            .is_some_and(|e| e.kind() == io::ErrorKind::TimedOut)
        {
            "Zeitlimit des Profildienstes erreicht. Wartende Starts wurden verworfen. Desktop neu öffnen."
        } else {
            "Profildienst unterbrochen. Profil prüfen und Desktop neu starten."
        };
        let _ = emit(json!({"op":"notice","message":message}));
        std::process::exit(1);
    }
}

#[test]
fn watchdog_does_not_poll_when_idle_or_skip_heartbeats() {
    let now = Instant::now();
    let deadline = now + START_LIMIT;
    assert_eq!(next_wakeup(None, None), None);
    assert_eq!(next_wakeup(None, Some(deadline)), Some(deadline));
    assert_eq!(next_wakeup(Some(now), Some(deadline)), Some(now));
    assert_eq!(next_wakeup(Some(deadline), Some(now)), Some(now));
}
