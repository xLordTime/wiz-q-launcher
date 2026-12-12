"""Prepare the active Steam session for a direct Wizard101 client launch."""

import subprocess
import time
from pathlib import Path

APP_ID = "799960"
STEAM_KEY = r"Software\Valve\Steam"


def _registry(name, *, active=False, machine=False):
    import winreg

    root = winreg.HKEY_LOCAL_MACHINE if machine else winreg.HKEY_CURRENT_USER
    key = STEAM_KEY + (r"\ActiveProcess" if active else "")
    access = winreg.KEY_READ | (winreg.KEY_WOW64_32KEY if machine else 0)
    try:
        with winreg.OpenKey(root, key, 0, access) as handle:
            return winreg.QueryValueEx(handle, name)[0]
    except OSError:
        return None


def _ready():
    return bool(_registry("pid", active=True) and _registry("ActiveUser", active=True))


def _steam_exe():
    user = _registry("SteamExe")
    machine = _registry("InstallPath", machine=True)
    for candidate in (Path(user) if user else None, Path(machine) / "steam.exe" if machine else None):
        if candidate and candidate.is_file():
            return candidate
    raise RuntimeError("Steam wurde nicht gefunden. Installiere Steam oder starte es manuell.")


def prepare_steam(bin_dir, timeout=180):
    """Wait for a signed-in Steam client and configure the selected game folder."""
    if not _ready():
        if not _registry("pid", active=True):
            subprocess.Popen([str(_steam_exe())])
        deadline = time.monotonic() + timeout
        while not _ready():
            if time.monotonic() >= deadline:
                raise RuntimeError("Steam-Anmeldung fehlt. Melde dich in Steam an und versuche es erneut.")
            time.sleep(1)
    appid = Path(bin_dir) / "steam_appid.txt"
    try:
        if appid.read_text(encoding="utf-8").strip() == APP_ID:
            return
    except (FileNotFoundError, UnicodeError):
        pass
    appid.write_text(APP_ID, encoding="utf-8")
