"""Private stdin/stdout protocol for the Rust desktop. No network listener."""

import json
import sys
from contextlib import ExitStack

from . import backend
from .desktop_options import manage, options
from .paths import Paths, ProfileLock
from .settings import GAME_LANGUAGES, REGIONS, get
from .storage import Store
from .vault import Vault


def emit(op, **fields):
    print(json.dumps(dict(op=op, **fields)), flush=True)


def launch(event, store, vault):
    if "id" in event:
        # Resolve the original routing settings here, never accept paths or credentials over IPC.
        row = store.query("SELECT id,nickname,region FROM accounts WHERE id=?", (event["id"],))[0]
        account = dict(
            row,
            steam=store.get("steam_account:" + row["id"], False),
            launch_method_id=store.get("launch_method_account:" + row["id"]),
        )
        region, language, steam = account["region"], None, False
    else:
        account = None
        region, language, steam = event["region"], event["language"] or None, event["steam"]
        if region not in REGIONS or (language and language not in GAME_LANGUAGES) or type(steam) is not bool:
            raise ValueError("Invalid profile")
    result = backend.launch(store, vault, region, account, language=language, steam=steam)
    public = {key: result[key] for key in ("pid", "created", "hwnd", "region", "account_id")}
    emit("started", **public, message=result["warning"] or f"{result['region'].upper()} · Client gestartet")


def serve(paths):
    if not paths.database.is_file():
        emit("notice", message="Öffne die Vollansicht, um dein Profil einzurichten.")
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
        emit(
            "opened",
            options=options(store),
            database=str(paths.database),
            regions=list(REGIONS),
            languages=["", *GAME_LANGUAGES],
            delay=get(store, "launch_delay"),
        )
        used_tools = False
        for line in sys.stdin:
            event = json.loads(line)
            if event.get("op") == "lock":
                vault.lock()
                emit("locked", windows=vault.mode == "windows")
                continue
            if vault.key is None:
                if event.get("op") == "unlock":
                    try:
                        vault.unlock(event.pop("password", None))
                    except ValueError:
                        emit("locked", windows=vault.mode == "windows", message="Entsperren fehlgeschlagen.")
                    else:
                        emit("unlocked")
                continue
            if event.get("op") == "tools":
                used_tools = True
                if isinstance(event.get("page"), dict):
                    try:
                        message = manage(paths, store, event["page"])
                    except (ValueError, TypeError, KeyError, OSError):
                        message = "Änderung fehlgeschlagen. Eingabe und Pfad prüfen."
                    emit("returned", selection=event.get("selection", []), options=options(store),
                         delay=get(store, "launch_delay"), message=message)
                    continue
                from .desktop_tools import run_tools

                result = run_tools(paths, store, vault, event, emit)
                if result is not None:
                    # Rust drops its SQLite connection before closing this pipe.
                    sys.stdin.read()
                    path, fresh = result
                    store.close()
                    if path:
                        from .storage import restore_backup

                        restore_backup(path, paths.database)
                    if fresh:
                        from .app import restart_launcher

                        restart_launcher("--new-local-profile")
                    return
            elif event.get("op") == "launch":
                try:
                    launch(event, store, vault)
                except Exception:
                    emit(
                        "failed", message="Start fehlgeschlagen. Region, Spielordner und Startmethode prüfen."
                    )
        if used_tools:
            store.backup(paths.directory("backups"), get(store, "backup_keep"))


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
