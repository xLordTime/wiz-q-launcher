"""Activate official Steam locale profiles without overwriting running clients."""

import os
import tempfile
import threading
import xml.etree.ElementTree as ET
from pathlib import Path

import psutil

from .game_install import CLIENT, is_steam_install

LOCK = threading.RLock()
LOCALES = {"us": "en-US", "gb": "en-GB", "de": "de", "fr": "fr",
           "it": "it", "es": "es", "gr": "gr", "pl": "pl"}


def steam_client(exe, region):
    """Resolve NA vs EU when a Steam library root or its NA subfolder was selected."""
    exe = Path(exe)
    if not is_steam_install(exe) or exe.parent.name.casefold() != "bin":
        return exe
    root = exe.parent.parent
    if region == "us" and root.name.casefold() != "na" and (root / "NA" / CLIENT).is_file():
        return root / "NA" / CLIENT
    if region != "us" and root.name.casefold() == "na":
        if (root.parent / CLIENT).is_file():
            return root.parent / CLIENT
        raise RuntimeError("Die europäische Steam-Installation fehlt.")
    return exe


def _running(root):
    for proc in psutil.process_iter(["name", "exe"]):
        try:
            name = (proc.info["name"] or "").casefold()
            if name not in ("wizardgraphicalclient.exe", "wizard101.exe", "wizardlauncher.exe"):
                continue
            executable = proc.info["exe"]
            if not executable or Path(executable).resolve().is_relative_to(root.resolve()):
                return True
        except (psutil.Error, OSError):
            return True
    return False


def _replace(path, content):
    fd, temp = tempfile.mkstemp(prefix=".wizq-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _profile(root, locale):
    for bank in ("BankA", "BankB"):
        source = root / "PatchClient" / bank / "Configs" / locale / "PatchConfig.xml"
        if source.is_file():
            return source
    raise RuntimeError(f"Offizielles Steam-Profil {locale} fehlt. Prüfe die Spieldateien in Steam.")


def activate_profile(exe, region, language):
    """Caller holds LOCK through spawn. Keep config active for the whole game session."""
    exe = Path(exe)
    root = exe.parent.parent
    if not is_steam_install(exe) and not (root / "PatchClient" / "BankA" / "Configs").is_dir():
        return
    if region == "us":
        if root.name.casefold() != "na" and (root / "PatchClient" / "BankA" / "Configs").is_dir():
            raise RuntimeError("US-Steam benötigt den separaten NA-Spielordner.")
        return
    if language == "us":
        raise RuntimeError("Für Steam EU eine europäische Spielsprache wählen.")
    locale = LOCALES[language]
    source = _profile(root, locale)
    content = source.read_bytes()
    try:
        config = ET.fromstring(content)
        host = config.find("PatchServerHostname").get("host")
        port = config.find("PatchServerPort").get("port")
        expected = "en" if language == "gb" else language
        if host != f"patch-{expected}.eu.wizard101.com" or port != "12700":
            raise ValueError("unexpected patch endpoint")
    except (ET.ParseError, AttributeError, ValueError):
        raise RuntimeError("Das regionale Steam-Profil ist ungültig.") from None
    targets = [exe.parent / "PatchConfig.xml", root / "Data" / "GameData" / "PatchConfig.xml"]
    changes = [(p, p.read_bytes()) for p in targets if p.is_file()]
    if not targets[0].is_file():
        raise RuntimeError("PatchConfig.xml im Bin-Ordner fehlt. Prüfe die Spieldateien in Steam.")
    changes = [(p, old) for p, old in changes if old != content]
    if not changes:
        return
    if _running(root):
        raise RuntimeError("Steam-Region kann bei laufendem Spiel oder Launcher nicht gewechselt werden. Schließe diese zuerst.")
    written = []
    try:
        for path, old in changes:
            backup = path.with_name(path.name + ".wizq-backup")
            if not backup.exists():
                with backup.open("xb") as stream:
                    stream.write(old)
            _replace(path, content)
            written.append((path, old))
    except OSError:
        for path, old in reversed(written):
            _replace(path, old)
        raise


def restore_profile(exe):
    """Restore original backups only when no client from this installation runs."""
    exe = Path(exe)
    root = exe.parent.parent
    with LOCK:
        if _running(root):
            raise RuntimeError("Schließe Wizard101 vor der Wiederherstellung.")
        for path in (exe.parent / "PatchConfig.xml", root / "Data" / "GameData" / "PatchConfig.xml"):
            backup = path.with_name(path.name + ".wizq-backup")
            if backup.is_file():
                _replace(path, backup.read_bytes())
