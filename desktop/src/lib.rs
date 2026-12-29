//! Desktop state machine. Only opaque account IDs cross the launch queue.
use serde_json::{json, Value};
use std::{
    cell::RefCell,
    collections::{HashSet, VecDeque},
    ffi::{c_char, CStr, CString},
};

#[derive(Default)]
struct App {
    accounts: Vec<Value>,
    selected: HashSet<String>,
    search: String,
    jobs: VecDeque<Value>,
    active: Option<Value>,
    failures: usize,
    first_error: String,
    waiting: bool,
    delay: u64,
    ready: bool,
    regions: Value,
    languages: Value,
}
impl App {
    fn view(&self) -> Value {
        let rows: Vec<_> = self
            .accounts
            .iter()
            .filter(|row| {
                ["name", "region", "group"].iter().any(|k| {
                    row[*k]
                        .as_str()
                        .unwrap_or("")
                        .to_lowercase()
                        .contains(&self.search)
                })
            })
            .collect();
        json!(rows)
    }
    fn update(&mut self, e: Value) -> Value {
        let mut out = json!({});
        let id = e["id"].as_str().unwrap_or("");
        let mut added = Vec::new();
        match e["op"].as_str().unwrap_or("") {
            "edited" => {
                self.accounts = e["accounts"].as_array().cloned().unwrap_or_default();
                out["rows"] = self.view();
                out["directory"] = json!(self.accounts);
                out["ready"] = json!(true);
                out["status"] = json!(if e["ok"] == true {
                    "Gespeichert"
                } else {
                    "Änderung abgelehnt"
                });
            }
            "profile" => {
                self.ready = true;
                self.accounts = e["accounts"].as_array().cloned().unwrap_or_default();
                if let Some(ids) = e["selection"].as_array() {
                    self.selected = ids
                        .iter()
                        .filter_map(Value::as_str)
                        .filter(|id| {
                            self.accounts
                                .iter()
                                .any(|a| a["id"] == *id && a["blocked"] != true)
                        })
                        .map(str::to_owned)
                        .collect();
                    out["selection"] = json!(self.selected);
                }
                self.regions = e["regions"].clone();
                self.languages = e["languages"].clone();
                self.delay = e["delay"].as_u64().unwrap_or(2).min(30) * 1000;
                out["rows"] = self.view();
                out["regions"] = self.regions.clone();
                out["languages"] = self.languages.clone();
                out["ready"] = json!(true);
                out["stats"] = e["stats"].clone();
                out["options"] = e["options"].clone();
                out["groups"] = e["groups"].clone();
                out["directory"] = json!(self.accounts);
                out["status"] = json!(e["message"].as_str().unwrap_or("Bereit"));
            }
            "clients" => {
                let mut clients = e["items"].as_array().cloned().unwrap_or_default();
                for client in &mut clients {
                    client["name"] = self
                        .accounts
                        .iter()
                        .find(|row| row["id"] == client["id"])
                        .map(|row| row["name"].clone())
                        .unwrap_or_else(|| json!("Quicklaunch"));
                }
                out["clients"] = json!(clients);
            }
            "search" => {
                self.search = e["text"].as_str().unwrap_or("").trim().to_lowercase();
                out["rows"] = self.view();
            }
            "toggle" if self.accounts.iter().any(|a| a["id"] == id) => {
                if self
                    .accounts
                    .iter()
                    .any(|a| a["id"] == id && a["blocked"] == true)
                {
                    return json!({"status":"Startmethode dieses Accounts in Wiz Q 6 prüfen."});
                }
                if !self.selected.remove(id) {
                    self.selected.insert(id.into());
                }
                out["selection"] = json!(self.selected);
            }
            "clear" => {
                self.selected.clear();
                out["selection"] = json!([]);
            }
            "accounts" if self.ready => {
                for row in &self.accounts {
                    if self.selected.contains(row["id"].as_str().unwrap_or("")) {
                        added.push(json!({"op":"launch","id":row["id"]}));
                    }
                }
            }
            "quick" if self.ready => {
                let n = e["count"].as_u64().unwrap_or(0);
                if !(1..=8).contains(&n)
                    || !self
                        .regions
                        .as_array()
                        .is_some_and(|r| r.contains(&e["region"]))
                    || !self
                        .languages
                        .as_array()
                        .is_some_and(|r| r.contains(&e["language"]))
                {
                    return json!({"status":"Ungültiges Startprofil"});
                }
                for _ in 0..n {
                    added.push(json!({"op":"launch","region":e["region"],"language":e["language"],"steam":e["steam"]==true}));
                }
            }
            "complete" if self.active.is_some() => {
                if e["failed"] == true {
                    self.failures += 1;
                    if self.failures == 1 {
                        let job = self.active.as_ref().unwrap();
                        let label = self
                            .accounts
                            .iter()
                            .find(|row| row["id"] == job["id"])
                            .and_then(|row| row["name"].as_str())
                            .map(String::from)
                            .unwrap_or_else(|| job["region"].as_str().unwrap_or("").to_uppercase());
                        let message = e["message"].as_str().unwrap_or("Start fehlgeschlagen");
                        self.first_error = format!("{label} · {message}");
                    }
                }
                self.active = None;
                out["status"] = if self.failures == 0 {
                    e["message"].clone()
                } else {
                    json!(format!(
                        "Fehlgeschlagen · {}  |  {}",
                        self.failures, self.first_error
                    ))
                };
                self.waiting = self.delay > 0;
                if self.waiting {
                    out["after"] = json!(self.delay);
                }
            }
            "resume" => self.waiting = false,
            "cancel" => {
                self.jobs.clear();
                out["status"] = json!("Wartende Starts entfernt");
            }
            "offline" => {
                *self = Self::default();
                return json!({"ready":false,"pending":0,"clients":[],"rows":[],"selection":[],"status":"Profildienst beendet. Launcher neu öffnen."});
            }
            _ => return out,
        }
        if added.len() + self.jobs.len() + usize::from(self.active.is_some()) > 32 {
            return json!({"status":"Maximal 32 Startaufträge"});
        }
        if added.iter().any(|j| {
            !j["id"].is_null()
                && self
                    .jobs
                    .iter()
                    .chain(self.active.iter())
                    .any(|q| q["id"] == j["id"])
        }) {
            return json!({"status":"Ein Account ist bereits in der Warteschlange"});
        }
        if !added.is_empty() && self.jobs.is_empty() && self.active.is_none() {
            self.failures = 0;
            self.first_error.clear();
        }
        self.jobs.extend(added);
        if !self.waiting && self.active.is_none() {
            if let Some(job) = self.jobs.pop_front() {
                out["send"] = job.clone();
                self.active = Some(job);
                out["status"] = if self.failures == 0 {
                    json!("Spiel wird gestartet …")
                } else {
                    json!(format!(
                        "Weitere Starts …  |  Fehlgeschlagen · {}",
                        self.failures
                    ))
                };
            }
        }
        out["pending"] = json!(self.jobs.len() + usize::from(self.active.is_some()));
        out
    }
}
thread_local! { static STATE:RefCell<App>=RefCell::new(App::default()); }
/// # Safety
/// Caller supplies a valid NUL-terminated JSON string on the Qt GUI thread.
#[no_mangle]
pub unsafe extern "C" fn wiz_dispatch(input: *const c_char) -> *mut c_char {
    let v = serde_json::from_slice(CStr::from_ptr(input).to_bytes()).unwrap_or_default();
    let out = STATE.with(|s| s.borrow_mut().update(v));
    CString::new(out.to_string()).unwrap().into_raw()
}
/// # Safety
/// Pass each result of wiz_dispatch exactly once.
#[no_mangle]
pub unsafe extern "C" fn wiz_free(ptr: *mut c_char) {
    drop(CString::from_raw(ptr));
}

#[cfg(test)]
mod tests {
    use super::*;
    fn app() -> App {
        let mut a = App::default();
        a.update(json!({"op":"profile","accounts":[{"id":"a","name":"Äther"}],"regions":["us","de"],"languages":["","de"]}));
        a
    }
    #[test]
    fn clients() {
        let mut a = app();
        let data =
            a.update(json!({"op":"clients","items":[{"pid":1,"id":"a"},{"pid":2,"id":null}]}));
        assert_eq!(data["clients"][0]["name"], "Äther");
        assert_eq!(data["clients"][1]["name"], "Quicklaunch");
        assert!(data.get("rows").is_none());
    }
    #[test]
    fn damaged_account_cannot_be_queued() {
        let mut a = app();
        a.accounts[0]["blocked"] = json!(true);
        assert!(a.update(json!({"op":"toggle","id":"a"}))["status"].is_string());
        assert!(a.update(json!({"op":"accounts"}))["send"].is_null());
    }
    #[test]
    fn earlier_failure_survives_later_success() {
        for delay in [0, 2000] {
            let mut a = app();
            a.delay = delay;
            let quick = json!({"op":"quick","count":2,"region":"us","language":"de","steam":false});
            a.update(quick.clone());
            let mut next =
                a.update(json!({"op":"complete","failed":true,"message":"Spielordner fehlt"}));
            if delay > 0 {
                next = a.update(json!({"op":"resume"}));
            }
            assert_eq!(next["send"]["region"], "us");
            let result = a.update(json!({"op":"complete","failed":false,"message":"Gestartet"}));
            assert_eq!(result["pending"], 0);
            assert!(result["status"]
                .as_str()
                .unwrap()
                .contains("Spielordner fehlt"));
            a.update(json!({"op":"resume"}));
            a.update(json!({"op":"quick","count":1,"region":"us","language":"","steam":false}));
            let result = a.update(json!({"op":"complete","failed":false,"message":"Bereit"}));
            assert_eq!(result["status"], "Bereit");
        }
    }
    #[test]
    fn timing() {
        let mut a = app();
        let r =
            a.update(json!({"op":"quick","count":2,"region":"us","language":"de","steam":true}));
        assert_eq!(r["send"]["language"], "de");
        assert_eq!(r["pending"], 2);
        let end = a.update(json!({"op":"complete"}));
        assert_eq!(end["after"], 2000);
        assert!(end["send"].is_null());
        assert_eq!(a.update(json!({"op":"resume"}))["send"]["region"], "us");
    }
    #[test]
    fn filter_and_duplicate() {
        let mut a = app();
        a.update(json!({"op":"toggle","id":"a"}));
        assert_eq!(
            a.update(json!({"op":"search","text":"ÄT"}))["rows"][0]["id"],
            "a"
        );
        assert_eq!(a.update(json!({"op":"accounts"}))["send"]["id"], "a");
        assert!(a.update(json!({"op":"accounts"}))["send"].is_null());
        assert!(a.jobs.is_empty());
    }
    #[test]
    fn limits_and_cancel() {
        let mut a = app();
        for n in [0, 9, 500] {
            a.update(json!({"op":"quick","count":n,"region":"de","language":""}));
        }
        assert!(a.active.is_none());
        a.update(json!({"op":"quick","count":8,"region":"de","language":""}));
        assert_eq!(a.update(json!({"op":"cancel"}))["pending"], 1);
        assert_eq!(a.update(json!({"op":"offline"}))["pending"], 0);
    }
}
