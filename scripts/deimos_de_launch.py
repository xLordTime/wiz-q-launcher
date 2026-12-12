"""Standalone DE diagnostic of the Deimos wizlaunch flow (no ticket capture).

Run from repository root: python -m scripts.deimos_de_launch
Optional: --login (only if you have your own Wizard101 username/password).
Source: Deimos-Wizard101/wizlaunch at 99194d7d053b011f2db36bcc2d2bf6635acb7d7e.
"""
import argparse
import getpass
import sys
import time
from pathlib import Path

from wizq import backend
from wizq.steam_launch import start_client, steam_arguments

HOST = "login-de.eu.wizard101.com"
PORT = "12000"
DEFAULT_CLIENT = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Wizard101\Bin\WizardGraphicalClient.exe")


def launch_de(client, *, language=False, login=False):
    if sys.platform != "win32":
        raise RuntimeError("Windows erforderlich.")
    client = Path(client).resolve()
    if not client.is_file() or client.name.casefold() != "wizardgraphicalclient.exe":
        raise ValueError("Bitte die echte WizardGraphicalClient.exe auswählen.")
    native = backend.native_module() if login else None
    if login and (native is None or not hasattr(native, "login")):
        raise RuntimeError("Für --login wird das installierte wizq_native-Modul benötigt.")
    credentials = None
    if login:
        credentials = (input("Wizard101-Benutzername: "), getpass.getpass("Wizard101-Passwort: "))
        if not all(credentials):
            raise ValueError("Keine leeren Zugangsdaten verwenden.")
    locale = "de" if language else "us"
    args = [str(client), *steam_arguments(HOST, PORT, locale)]
    print("Startparameter:", args, flush=True)
    before = set(backend.window_handles())
    process = start_client(client, HOST, PORT, locale, "de",
                           activate=None if language else lambda *_: None)
    print("Gestartete PID:", process.pid, flush=True)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Originalclient beendet (Exitcode {process.returncode}). "
                               "Falls der offizielle Launcher geöffnet wurde, ist das kein Direktstart.")
        hwnd = next((h for h, p in backend.window_handles()
                     if p == process.pid and (h, p) not in before), None)
        if hwnd:
            print("Originalclient-Fenster:", hwnd, flush=True)
            if credentials:
                time.sleep(2)
                if process.poll() is not None or (hwnd, process.pid) not in backend.window_handles():
                    raise RuntimeError("Originalclient nicht mehr verfügbar.")
                try:
                    native.login(hwnd, *credentials)
                except Exception:
                    raise RuntimeError("Nativer Login-Aufruf fehlgeschlagen.") from None
                print("Login-Aufruf ausgeführt; tatsächlichen Login im Spiel prüfen.", flush=True)
            else:
                print("Kein Login-Aufruf: Steam-Verhalten im Fenster prüfen.", flush=True)
            return process.pid
        time.sleep(0.5)
    raise RuntimeError("Kein Fenster des gestarteten Prozesses innerhalb von 30 Sekunden.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, default=DEFAULT_CLIENT)
    parser.add_argument("--de-language", action="store_true")
    parser.add_argument("--login", action="store_true")
    args = parser.parse_args()
    try:
        launch_de(args.client, language=args.de_language, login=args.login)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
