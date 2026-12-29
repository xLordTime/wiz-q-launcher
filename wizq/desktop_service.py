"""Private stdin/stdout protocol for the Rust desktop. No network listener."""

import json
import sys
import threading
from contextlib import ExitStack

from . import backend
from .paths import Paths, ProfileLock
from .sessions import Sessions, duration
from .settings import GAME_LANGUAGES, REGIONS, get
from .storage import Store
from .vault import Vault

_output_lock = threading.Lock()


def emit(op, **fields):
    with _output_lock:
        print(json.dumps(dict(op=op, **fields)), flush=True)


def publish_clients(sessions):
    emit(
        "clients",
        items=[
            dict(pid=pid, region=state["region"], id=state["account_id"])
            for (pid, _), state in sessions.live.items()
        ],
    )


def profile(store):
    groups = {g["id"]: g["name"] for g in store.query("SELECT id,name FROM groups")}
    accounts = {a["id"]: a for a in store.accounts()}
    rows = [
        dict(
            id=a["id"],
            name=a["nickname"],
            region=a["region"],
            steam=bool(a["steam"]),
            group=groups.get(a["group_id"], ""),
            time=duration(a["total_seconds"]),
        )
        for a in accounts.values()
    ]
    emit(
        "profile",
        accounts=rows,
        regions=list(REGIONS),
        languages=["", *GAME_LANGUAGES],
        delay=get(store, "launch_delay"),
    )
    return accounts


def launch(event, accounts, store, vault, sessions, mutex):
    if "id" in event:
        account = accounts[event["id"]]
        region, language, steam = account["region"], None, False
        with mutex:
            if any(s["account_id"] == account["id"] for s in sessions.live.values()):
                return "Account läuft bereits."
    else:
        account = None
        region, language, steam = event["region"], event["language"] or None, event["steam"]
        if region not in REGIONS or (language and language not in GAME_LANGUAGES) or type(steam) is not bool:
            raise ValueError("Invalid profile")
    result = backend.launch(store, vault, region, account, language=language, steam=steam)
    with mutex:
        sessions.start(*(result[key] for key in ("pid", "created", "hwnd", "region", "account_id")))
        publish_clients(sessions)
    return result["warning"] or f"{result['region'].upper()} · Client gestartet"


def serve(paths):
    if not paths.database.is_file():
        emit("notice", message="Bitte zuerst in Wiz Q 6 ein Profil einrichten.")
        return
    with ExitStack() as stack:
        stack.callback(ProfileLock(paths.root).close)
        store = Store(paths.database)
        stack.callback(store.close)
        vault = Vault(store)
        stack.callback(vault.lock)
        if vault.mode == "windows":
            vault.unlock()
        else:
            emit("locked")
            for line in sys.stdin:
                event = json.loads(line)
                if event.get("op") == "unlock":
                    try:
                        vault.unlock(event.pop("password"))
                        break
                    except ValueError:
                        emit("locked", message="Entsperren fehlgeschlagen.")
            else:
                return
        sessions = Sessions(store)
        stack.callback(sessions.stop)
        accounts = profile(store)
        stop, mutex = threading.Event(), threading.Lock()

        def track():
            while not stop.wait(5):
                with mutex:
                    if sessions.live and sessions.heartbeat(backend.alive):
                        publish_clients(sessions)

        thread = threading.Thread(target=track, daemon=True)
        thread.start()
        stack.callback(thread.join)
        stack.callback(stop.set)
        for line in sys.stdin:
            event = json.loads(line)
            if event.get("op") == "launch":
                try:
                    message = launch(event, accounts, store, vault, sessions, mutex)
                except Exception:
                    message = "Start fehlgeschlagen. Region, Spielordner und Startmethode in Wiz Q 6 prüfen."
                emit("complete", message=message)


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        serve(Paths.default())
    except RuntimeError:
        emit("notice", message="Profil nicht verfügbar. Andere Launcher schließen und erneut öffnen.")
    except Exception:
        emit("notice", message="Profil konnte nicht geöffnet werden. Bitte in Wiz Q 6 prüfen.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
