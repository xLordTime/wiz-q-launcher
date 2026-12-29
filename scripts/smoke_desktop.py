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
    command = [sys.argv[1]] if len(sys.argv) > 1 else [sys.executable, "main.py"]
    with tempfile.TemporaryDirectory() as root:
        paths = Paths(Path(root) / "WizQLauncher")
        paths.prepare()
        store = Store(paths.database)
        try:
            vault = Vault(store)
            vault.initialize("Täst-äöü-123")
            store.save_account(vault, "Äther", "demo", "example", "de")
            vault.lock()
        finally:
            store.close()
        result = subprocess.run(
            [*command, "--desktop-service"],
            input=json.dumps({"op": "unlock", "password": "Täst-äöü-123"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
            capture_output=True,
            env={**os.environ, "LOCALAPPDATA": root},
            timeout=30,
            check=True,
        )
        events = [json.loads(line) for line in result.stdout.splitlines()]
        assert [event["op"] for event in events] == ["locked", "profile"]
        assert events[1]["accounts"][0]["name"] == "Äther"
        assert "example" not in result.stdout and "Täst" not in result.stdout


if __name__ == "__main__":
    main()
