"""Prepare the active Steam session for a direct Wizard101 client launch."""

import logging
import time
from pathlib import Path

import psutil

from .external_process import external_popen
from .steam_profiles import LOCK, activate_profile

LOG = logging.getLogger(__name__)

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


def _running():
    pid = _registry("pid", active=True)
    if pid:
        try:
            if psutil.Process(pid).name().casefold() == "steam.exe":
                return True
        except (psutil.Error, OSError):
            pass
    return any((p.info["name"] or "").casefold() == "steam.exe"
               for p in psutil.process_iter(["name"]))


def _ready():
    return bool(_registry("ActiveUser", active=True) and _running())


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
        if not _running():
            executable = _steam_exe()
            LOG.info("Steam: starting executable")
            external_popen([str(executable)], cwd=executable.parent)
        LOG.info("Steam: waiting for signed-in session")
        deadline = time.monotonic() + timeout
        while not _ready():
            if time.monotonic() >= deadline:
                raise RuntimeError("Steam-Anmeldung fehlt. Melde dich in Steam an und versuche es erneut.")
            time.sleep(1)
        time.sleep(3)
    LOG.info("Steam: session ready; preparing App ID")
    appid = Path(bin_dir) / "steam_appid.txt"
    try:
        if appid.read_text(encoding="utf-8").strip() == APP_ID:
            return
    except (FileNotFoundError, UnicodeError):
        pass
    appid.write_text(APP_ID, encoding="utf-8")



def steam_arguments(server, port, language):
    args = ["-ST", "-L", server, str(port)]
    if language != "us":
        args += ["-A", language]
    return args


def start_client(exe, server, port, language, region, *, prepare=None, activate=None, progress=None):
    """Shared Steam launch route for the GUI and diagnostic script."""
    exe = Path(exe)
    report = progress or (lambda _: None)
    with LOCK:
        report("Steam: Sitzung prüfen und gegebenenfalls starten")
        (prepare or prepare_steam)(exe.parent)
        report("Steam: regionales Patchprofil aktivieren")
        LOG.info("Steam: applying regional patch profile (%s/%s)", region, language)
        (activate or activate_profile)(exe, region, language)
        report("Steam: Client mit bereinigter Prozessumgebung starten")
        LOG.info("Steam: launching game client")
        process = external_popen([str(exe), *steam_arguments(server, port, language)], cwd=exe.parent)
        LOG.info("Steam: game PID %s", process.pid)
        return process
