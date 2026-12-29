use rusqlite::{params, Connection, OpenFlags, Result};
use serde_json::{json, Value};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

fn now() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs_f64()
}

fn duration(seconds: f64) -> String {
    let mins = seconds as u64 / 60;
    format!("{}h {:02}m", mins / 60, mins % 60)
}

#[derive(Clone)]
struct Session {
    key: String,
    pid: u32,
    created: f64,
    account: Option<String>,
    region: String,
    tick: Instant,
    elapsed: f64,
}

pub struct Profile {
    db: Connection,
    live: Vec<Session>,
}

impl Profile {
    pub fn open(path: &str) -> Result<Self> {
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        db.busy_timeout(Duration::from_secs(3))?;
        db.execute_batch("PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL;")?;
        if db.query_row("PRAGMA user_version", [], |row| row.get::<_, i64>(0))? != 1 {
            return Err(rusqlite::Error::InvalidQuery);
        }
        db.execute(
            "UPDATE sessions SET ended=seen, reason='recovered' WHERE ended IS NULL",
            [],
        )?;
        Ok(Self {
            db,
            live: Vec::new(),
        })
    }

    // Only the columns needed by the UI. Never fetch the credentials or vault.
    pub fn accounts(&self, regions: &[Value]) -> Result<Vec<Value>> {
        let mut stmt = self.db.prepare(
            "SELECT a.id,a.nickname,a.region,coalesce(g.name,''),
             a.legacy_seconds+coalesce(t.total,0),s.value,r.value,m.value
             FROM accounts a LEFT JOIN groups g ON g.id=a.group_id
             LEFT JOIN (SELECT account_id,sum(elapsed) total FROM sessions GROUP BY account_id) t ON t.account_id=a.id
             LEFT JOIN settings s ON s.key='steam_account:'||a.id
             LEFT JOIN settings r ON r.key='launch_method_account:'||a.id
             LEFT JOIN settings m ON m.key='launch_method:'||CASE WHEN json_valid(r.value) THEN json_extract(r.value,'$') END
             ORDER BY a.position,a.nickname")?;
        let rows = stmt.query_map([], |r| {
            let mut region: String = r.get(2)?;
            // A damaged route must not disable the entire profile or silently
            // launch with the default server instead of the configured one.
            let mode = r.get::<_, Option<String>>(5)?;
            let mode = mode.as_deref().map_or(Some(false), |v| serde_json::from_str::<bool>(v).ok());
            let mut steam = mode.unwrap_or_default();
            let route = r.get::<_, Option<String>>(6)?;
            let mut blocked = mode.is_none();
            if let Some(raw) = route {
                let key = serde_json::from_str::<String>(&raw).ok();
                let method = r.get::<_, Option<String>>(7)?
                    .and_then(|s| serde_json::from_str::<Value>(&s).ok())
                    .filter(|m| {
                        m["name"].is_string() && m["steam"].is_boolean() && regions.contains(&m["region"])
                    });
                match (key, method) {
                    (Some(id), Some(m)) if !id.is_empty() => {
                        region = m["region"].as_str().unwrap_or_default().into();
                        steam = m["steam"] == true;
                    }
                    _ => blocked = true,
                }
            }
            blocked |= !regions.iter().any(|r| r == &region);
            Ok(
                json!({"id":r.get::<_,String>(0)?,"name":r.get::<_,String>(1)?,"region":region,
                "blocked":blocked,"steam":steam,"group":r.get::<_,String>(3)?,"time":duration(r.get(4)?)}),
            )
        })?;
        rows.collect()
    }

    // A handoff is possible only inside the same locked adapter lifetime.
    // Normal startup still closes orphaned sessions in open().
    pub fn resume(&mut self) -> Result<()> {
        let mut stmt = self.db.prepare(
            "SELECT id,pid,created,account_id,region,elapsed FROM sessions WHERE ended IS NULL",
        )?;
        let tick = Instant::now();
        let rows = stmt.query_map([], |r| {
            Ok(Session {
                key: r.get(0)?,
                pid: r.get(1)?,
                created: r.get(2)?,
                account: r.get(3)?,
                region: r.get(4)?,
                elapsed: r.get(5)?,
                tick,
            })
        })?;
        self.live = rows.collect::<Result<Vec<_>>>()?;
        Ok(())
    }

    pub fn busy(&self, id: &str) -> bool {
        self.live.iter().any(|s| s.account.as_deref() == Some(id))
    }
    pub fn running(&self) -> bool {
        !self.live.is_empty()
    }
    pub fn clients(&self) -> Value {
        let items: Vec<_> = self
            .live
            .iter()
            .map(|s| json!({"pid":s.pid,"id":s.account,"region":s.region}))
            .collect();
        json!({"op":"clients","items":items})
    }

    pub fn start(&mut self, data: &Value) -> Result<()> {
        let invalid = || rusqlite::Error::InvalidQuery;
        let pid = data["pid"]
            .as_u64()
            .and_then(|n| u32::try_from(n).ok())
            .filter(|n| *n > 0)
            .ok_or_else(invalid)?;
        let created = data["created"]
            .as_f64()
            .filter(|n| *n > 0.)
            .ok_or_else(invalid)?;
        let region = data["region"].as_str().ok_or_else(invalid)?.to_owned();
        let hwnd = data["hwnd"].as_i64().ok_or_else(invalid)?;
        let account = data["account_id"].as_str().map(String::from);
        if self
            .live
            .iter()
            .any(|s| s.pid == pid && s.created == created)
            || account.as_deref().is_some_and(|id| self.busy(id))
        {
            return Err(invalid());
        }
        let wall = now();
        let tx = self.db.transaction()?;
        let key = tx.query_row(
            "INSERT INTO sessions(id,account_id,region,pid,created,hwnd,started,seen)
            VALUES(lower(hex(randomblob(16))),?1,?2,?3,?4,?5,?6,?6) RETURNING id",
            params![account, region, pid, created, hwnd, wall],
            |row| row.get(0),
        )?;
        if let Some(id) = &account {
            tx.execute(
                "UPDATE accounts SET last_used=? WHERE id=?",
                params![wall, id],
            )?;
        }
        tx.commit()?;
        self.live.push(Session {
            key,
            pid,
            created,
            region,
            account,
            tick: Instant::now(),
            elapsed: 0.,
        });
        Ok(())
    }

    // Stage changes outside the live state so a failed commit cannot advance the clock.
    pub fn heartbeat(&mut self, end: bool, alive: impl Fn(u32, f64) -> bool) -> Result<bool> {
        if self.live.is_empty() {
            return Ok(false);
        }
        let wall = now();
        let tick = Instant::now();
        let mut next = Vec::new();
        let tx = self.db.transaction()?;
        for s in &self.live {
            let valid = alive(s.pid, s.created);
            let delta = tick.saturating_duration_since(s.tick).as_secs_f64();
            let mut updated = s.clone();
            updated.tick = tick;
            if valid && delta > 0. && delta <= 30. {
                updated.elapsed += delta;
                tx.execute(
                    "INSERT INTO activity(id,started,ended) VALUES(lower(hex(randomblob(16))),?,?)",
                    params![wall - delta, wall],
                )?;
            }
            let reason = if !valid {
                Some("process-ended")
            } else if end {
                Some("launcher-exit")
            } else {
                None
            };
            tx.execute(
                "UPDATE sessions SET elapsed=?,seen=?,ended=?,reason=? WHERE id=?",
                params![updated.elapsed, wall, reason.map(|_| wall), reason, s.key],
            )?;
            if reason.is_none() {
                next.push(updated);
            }
        }
        tx.execute("DELETE FROM activity WHERE ended<?", [wall - 172800.])?;
        tx.commit()?;
        let changed = next.len() != self.live.len();
        self.live = next;
        Ok(changed)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Routes;

    fn fixture() -> Profile {
        let db = Connection::open_in_memory().unwrap();
        db.execute_batch("CREATE TABLE accounts(id TEXT PRIMARY KEY,last_used REAL);
            INSERT INTO accounts VALUES('a',0);
            CREATE TABLE sessions(id TEXT PRIMARY KEY,account_id TEXT,region TEXT,pid INTEGER,created REAL,
            hwnd INTEGER,started REAL,seen REAL,elapsed REAL DEFAULT 0,ended REAL,reason TEXT);
            CREATE TABLE activity(id TEXT PRIMARY KEY,started REAL,ended REAL);").unwrap();
        Profile {
            db,
            live: Vec::new(),
        }
    }

    fn client() -> Value {
        json!({"pid":42,"created":4.5,"region":"de","hwnd":23,"account_id":"a"})
    }

    #[test]
    fn filter_routes_and_duplicates() {
        let mut p = fixture();
        let routes = Routes {
            accounts: vec![json!({"id":"a"})],
            regions: vec![json!("us")],
            languages: vec![json!(""), json!("de")],
        };
        let quick = json!({"region":"us","language":"de","steam":true,"path":"ignored"});
        assert_eq!(
            routes.plan(&quick, &p).unwrap(),
            json!({"op":"launch","region":"us","language":"de","steam":true})
        );
        assert!(routes.plan(&json!({"id":"other"}), &p).is_err());
        assert!(routes
            .plan(&json!({"region":"xx","language":"","steam":false}), &p)
            .is_err());
        assert!(routes.plan(&json!({"id":"a"}), &p).is_ok());
        p.start(&client()).unwrap();
        assert!(routes.plan(&json!({"id":"a"}), &p).is_err());
        assert!(p.start(&client()).is_err());
        assert_eq!(p.clients()["items"].as_array().unwrap().len(), 1);
    }
    #[test]
    fn ignore_suspend_and_dead_clients() {
        let mut p = fixture();
        p.start(&client()).unwrap();
        p.live[0].tick -= Duration::from_secs(90);
        p.heartbeat(false, |_, _| true).unwrap();
        assert_eq!(p.live[0].elapsed, 0.);
        p.live[0].tick -= Duration::from_secs(7);
        p.heartbeat(false, |pid, start| pid == 42 && start == 4.5)
            .unwrap();
        assert!((7.0..8.0).contains(&p.live[0].elapsed));
        let elapsed = p.live[0].elapsed;
        assert!(p.heartbeat(false, |_, _| false).unwrap());
        assert!(!p.running());
        let row: (f64, String) =
            p.db.query_row("SELECT elapsed,reason FROM sessions", [], |r| {
                Ok((r.get(0)?, r.get(1)?))
            })
            .unwrap();
        assert_eq!(row, (elapsed, "process-ended".into()));
    }
    #[test]
    fn handoff_keeps_session_identity_and_elapsed() {
        let mut p = fixture();
        p.start(&client()).unwrap();
        let key = p.live[0].key.clone();
        p.db.execute("UPDATE sessions SET elapsed=125", []).unwrap();
        p.resume().unwrap();
        assert_eq!(p.live.len(), 1);
        assert_eq!(p.live[0].key, key);
        assert_eq!(p.live[0].elapsed, 125.);
        p.db.execute("UPDATE sessions SET ended=seen", []).unwrap();
        p.resume().unwrap();
        assert!(!p.running());
    }
    #[test]
    fn failed_write_rolls_back() {
        let mut p = fixture();
        p.start(&client()).unwrap();
        let tick = p.live[0].tick;
        p.db.execute_batch(
            "CREATE TRIGGER fail BEFORE UPDATE ON sessions BEGIN SELECT RAISE(ABORT,'stop'); END;",
        )
        .unwrap();
        assert!(p.heartbeat(true, |_, _| true).is_err());
        assert_eq!(p.live[0].tick, tick);
        assert_eq!(
            p.db.query_row("SELECT count(*) FROM activity", [], |r| r
                .get::<_, usize>(0))
                .unwrap(),
            0
        );
        p.db.execute_batch("DROP TRIGGER fail").unwrap();
        assert!(p.heartbeat(true, |_, _| true).unwrap());
        assert_eq!(
            p.db.query_row("SELECT reason FROM sessions", [], |r| r.get::<_, String>(0))
                .unwrap(),
            "launcher-exit"
        );
    }
}
