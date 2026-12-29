"""Exercise the packaged desktop service with an isolated UTF-8 test profile."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from wizq.paths import Paths
from wizq.storage import Store
from wizq.vault import Vault


def main():
    command = [sys.argv[1]] if len(sys.argv) > 1 else ["desktop/backend/target/debug/wizq-service"]
    with tempfile.TemporaryDirectory() as root:
        paths = Paths(Path(root) / "WizQLauncher")
        paths.prepare()
        store = Store(paths.database)
        try:
            vault = Vault(store)
            vault.initialize("Täst-äöü-123")
            aid = store.save_account(vault, "Äther", "demo", "example", "de")
            store.set("launch_method:demo", {"name": "US", "region": "us", "steam": True})
            store.set("launch_method_account:" + aid, "demo")
            bad = store.save_account(vault, "Defekt", "unused", "example", "de")
            with store.transaction() as con:
                con.execute(
                    "INSERT INTO settings(key,value) VALUES(?,?)", ("launch_method_account:" + bad, "{")
                )
                con.execute(
                    "INSERT INTO sessions(id,account_id,region,pid,created,hwnd,started,seen,elapsed)"
                    " VALUES('old',?,'de',1,1,1,10,90,80)",
                    (aid,),
                )
            vault.lock()
        finally:
            store.close()
        result = subprocess.run(
            [*command, "--desktop-service"],
            input="".join(
                json.dumps(msg, ensure_ascii=False) + "\n"
                for msg in [
                    {"op": "unlock", "password": "wrong"},
                    {"op": "unlock", "password": "Täst-äöü-123"},
                    {"op": "launch", "id": bad},
                    {"op": "launch", "id": "missing-account"},
                    {"op": "launch", "region": "unknown", "language": "", "steam": False},
                ]
            ),
            encoding="utf-8",
            capture_output=True,
            env={**os.environ, "LOCALAPPDATA": root},
            timeout=30,
            check=True,
        )
        events = [json.loads(line) for line in result.stdout.splitlines()]
        assert [event["op"] for event in events] == [
            "locked",
            "locked",
            "profile",
            "complete",
            "complete",
            "complete",
        ]
        assert events[2]["accounts"][0]["name"] == "Äther"
        row = events[2]["accounts"][0]
        assert row["region"] == "us" and row["steam"] and row["time"] == "0h 01m"
        assert not row["blocked"] and events[2]["accounts"][1]["blocked"]
        assert all(event["failed"] for event in events[3:])
        assert "Startmethode" in events[3]["message"]
        assert "database" not in events[2]
        store = Store(paths.database)
        try:
            assert store.query("SELECT ended,reason FROM sessions") == [{"ended": 90, "reason": "recovered"}]
        finally:
            store.close()
        assert "example" not in result.stdout and "Täst" not in result.stdout


if __name__ == "__main__":
    main()
