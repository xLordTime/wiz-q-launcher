from dataclasses import dataclass

REGIONS = {
    "de": "Deutschland",
    "us": "United States",
    "fr": "France",
    "it": "Italia",
    "gb": "United Kingdom",
    "pl": "Polska",
    "es": "España",
    "gr": "Ελλάδα",
}

# Client resource locale, deliberately independent of the login server.
# English (US) is the client's default and must omit -A entirely.
GAME_LANGUAGES = {
    "us": "English (US) · Standard",
    "de": "Deutsch",
    "fr": "Français",
    "it": "Italiano",
    "gb": "English (UK)",
    "pl": "Polski",
    "es": "Español",
    "gr": "Ελληνικά",
}

CLOSE_ACTIONS = {
    "quit": "Launcher vollständig beenden",
    "minimize": "In die Taskleiste minimieren",
    "tray": "Im Infobereich weiterlaufen",
}
STARTUP_PAGES = {
    "launch": "Alle Accounts",
    "accounts": "Accounts verwalten",
    "playtime": "Spielzeit",
    "addons": "Addons",
    "settings": "Einstellungen",
    "help": "Hilfe",
}
SETTING_CHOICES = {
    "launcher_close_action": CLOSE_ACTIONS,
    "launcher_startup_page": STARTUP_PAGES,
    "performance": {"eco": "Sparsam", "balanced": "Ausgewogen", "effects": "Effekte"},
    "update_channel": {"stable": "Stable", "beta": "Beta"},
}
THEME_SETTINGS = {"theme", "animations", "performance", "font_size"}


def game_language(store, region, override=None):
    if region not in REGIONS:
        raise ValueError("Unbekannte Serverregion")
    language = get(store, "region_language_" + region) if override is None else override
    if language not in GAME_LANGUAGES:
        raise ValueError("Unbekannte Spielsprache")
    return language


def server_hostname(value):
    return bool(value) and not any(char.isspace() or char in ":/\\" for char in value)


def steam_endpoint(value):
    host, separator, port = value.partition(":")
    if not separator:
        port = "12000"
    if (
        not server_hostname(host)
        or not port.isascii()
        or not port.isdecimal()
        or len(port) > 5
        or not 1 <= int(port) <= 65535
    ):
        raise ValueError("Gib einen Hostnamen mit optionalem Port ein, etwa login-en.eu.wizard101.com:12000.")
    return host, int(port)


def login_endpoint(store, region, *, steam=False):
    if steam:
        return steam_endpoint(get(store, "region_steam_address_" + region))
    return get(store, "region_server_" + region), get(store, "region_port_" + region)


@dataclass(frozen=True)
class Setting:
    key: str
    section: str
    title: str
    default: object
    help: str
    choices: tuple = ()
    low: int = 0
    high: int = 100000
    local: bool = False
    hidden: bool = False


SETTINGS = [
    Setting(
        "language",
        "Allgemein",
        "Sprache",
        "de",
        "Deutsch ist die Sprache der ersten 6.0-Beta. Bestehende Sprachwahl bleibt gespeichert; die vollständige englische UI folgt.",
        ("de", "en"),
    ),
    Setting(
        "launcher_close_action",
        "Allgemein",
        "Verhalten beim Schließen (X)",
        "tray",
        "Wähle Beenden, Minimieren in die Taskleiste oder Weiterlaufen im Infobereich. Fehlt der Infobereich, minimiert der Launcher in die Taskleiste. Datei → Beenden und Strg+Q beenden vollständig.",
        tuple(CLOSE_ACTIONS),
        local=True,
    ),
    Setting(
        "close_to_tray",
        "Allgemein",
        "Beim Schließen im Tray weiterlaufen",
        True,
        "Damit wird Spielzeit weiter erfasst. Vollständig beenden über das Tray-Menü oder Strg+Q.",
        hidden=True,
    ),
    Setting(
        "launcher_start_minimized",
        "Allgemein",
        "Launcher minimiert starten",
        False,
        "Öffnet das Fenster nach dem Entsperren minimiert in der Taskleiste.",
        local=True,
    ),
    Setting(
        "launcher_startup_page",
        "Allgemein",
        "Startseite",
        "launch",
        "Legt fest, welcher Bereich beim Start des Launchers geöffnet wird.",
        tuple(STARTUP_PAGES),
        local=True,
    ),
    Setting(
        "launcher_keep_above",
        "Allgemein",
        "Launcher im Vordergrund halten",
        False,
        "Hält das Launcher-Fenster über anderen Fenstern auf diesem PC.",
        local=True,
    ),
    Setting(
        "launcher_tray_icon",
        "Allgemein",
        "Tray-Symbol dauerhaft anzeigen",
        True,
        "Zeigt das Symbol auch bei geöffnetem Fenster. Beim Weiterlaufen im Infobereich erscheint es zum Wiederöffnen.",
        local=True,
    ),
    Setting(
        "theme",
        "Darstellung",
        "Theme",
        "mini",
        "Mini ist die kompakte Standardoberfläche. Drei klassische Desktop-Stile, 20 weitere Themes und eigene Designs. Mini reduziert zusätzlich die Hauptnavigation; alle Funktionen bleiben erreichbar.",
    ),
    Setting(
        "performance",
        "Darstellung",
        "Leistungsprofil",
        "balanced",
        "Sparsam schaltet dekorative Bewegung aus. Ausgewogen und Effekte aktivieren begrenzte Animationen.",
        ("eco", "balanced", "effects"),
    ),
    Setting(
        "animations",
        "Darstellung",
        "Sanfte Übergänge",
        True,
        "Kurze Animationen für Seiten, Menüs und Fokus. Windows-Einstellungen für reduzierte Bewegung werden berücksichtigt.",
    ),
    Setting(
        "font_size",
        "Darstellung",
        "Schriftgröße",
        9,
        "Die Schrift wird zusätzlich zur Windows-DPI-Skalierung angepasst.",
        low=9,
        high=18,
    ),
    Setting(
        "show_navigation_tree",
        "Darstellung",
        "Navigationsbaum anzeigen",
        True,
        "Blendet die Baumansicht links ein. Pfadleiste und Menü Ansicht öffnen die Bereiche ebenfalls.",
        local=True,
    ),
    Setting(
        "show_launcher_toolbar",
        "Darstellung",
        "Werkzeugleiste anzeigen",
        True,
        "Zeigt die Leiste mit Navigation, Starten, Account- und Sicherungsaktionen.",
        local=True,
    ),
    Setting(
        "show_account_details",
        "Darstellung",
        "Accountdetails im Startbereich anzeigen",
        True,
        "Zeigt den ausgewählten Account mit Spielzeit, Gruppe und Schnellzugriffen unter der Accountliste.",
        local=True,
    ),
    Setting(
        "current_region",
        "Launcher & Regionen",
        "Standardregion",
        "de",
        "DE und US sind getrennte Installationen/Startprofile. Ein fehlender Pfad wird nie durch eine andere Region ersetzt.",
        tuple(REGIONS),
    ),
    Setting(
        "launcher_minimize_on_launch",
        "Launcher & Regionen",
        "Launcher nach Spielstart minimieren",
        False,
        "Minimiert den Launcher, sobald das direkt gestartete Spielfenster geöffnet ist. Meldungen zum Autologin bleiben sichtbar.",
        local=True,
    ),
    Setting(
        "remember_launch_selection",
        "Launcher & Regionen",
        "Letzte Startauswahl beim Öffnen laden",
        True,
        "Übernimmt die zuletzt gestarteten Accounts beim Öffnen und beim Cloud-Abgleich in die Checkboxen. Gespeicherte Startprofile sind separat auswählbar.",
        local=True,
    ),
    Setting(
        "quicklaunch_default_count",
        "Launcher & Regionen",
        "Quicklaunch · Anzahl leerer Instanzen",
        1,
        "Startwert im Dialog Leere Instanz. Die Auswahl im Dialog gilt für die laufende Launcher-Sitzung.",
        low=1,
        high=8,
        local=True,
    ),
    Setting(
        "parallel_launches",
        "Launcher & Regionen",
        "Parallele Startaufträge",
        1,
        "Ein Auftrag ist auf älteren PCs zuverlässiger. Mehrere Aufträge sind eindeutig über Prozess-IDs zugeordnet.",
        low=1,
        high=4,
    ),
    Setting(
        "launch_delay",
        "Launcher & Regionen",
        "Pause zwischen Starts (Sekunden)",
        2,
        "Entlastet CPU und Festplatte beim Öffnen mehrerer Clients.",
        low=0,
        high=30,
    ),
    Setting(
        "login_timeout",
        "Launcher & Regionen",
        "Fenster-Timeout (Sekunden)",
        45,
        "Wartezeit auf das Fenster der exakt gestarteten Prozess-ID.",
        low=10,
        high=180,
    ),
    Setting(
        "steam_autologin",
        "Launcher & Regionen",
        "Steam · Automatische Eingabe (mit Maskenprüfung)",
        False,
        "Prüft native Anmeldefelder oder eine lokal bestätigte Loginmasken-Referenz mit strenger räumlicher Farbübereinstimmung. Das Spielfenster wird für die Bilderkennung fokussiert. Bei unbekannter Maske keine Eingabe. Referenz über das Instanzmenü speichern.",
        local=True,
    ),
    Setting(
        "login_ready_timeout",
        "Launcher & Regionen",
        "Autologin: Initialisierung abwarten (Sekunden)",
        15,
        "Wartezeit ab Erscheinen des Spielfensters, bevor die Zugangsdaten eingegeben werden. Erhöhen, falls der Anmeldebildschirm später erscheint.",
        low=2,
        high=60,
    ),
    Setting(
        "set_window_title",
        "Fenster & Shortcuts",
        "Nickname als Fenstertitel",
        True,
        "Verwendet nur den Nickname, niemals Username oder Passwort.",
    ),
    Setting(
        "global_launch_shortcut",
        "Fenster & Shortcuts",
        "Globaler Shortcut für Spielstart",
        True,
        "Strg+Alt+L startet die sichtbare Accountauswahl auch bei minimiertem Launcher. F5 funktioniert innerhalb des Launchers.",
        local=True,
    ),
    Setting(
        "global_clip_shortcut",
        "Fenster & Shortcuts",
        "Globaler Shortcut für Replay-Clip",
        True,
        "Strg+Alt+C speichert einen Clip aus dem laufenden Replay-Puffer. Der Button im Add-on bleibt verfügbar.",
        local=True,
    ),
    Setting(
        "window_layout",
        "Fenster & Shortcuts",
        "Fensteranordnung",
        "2x2",
        "Im Fensterdialog Monitor, Abstände, Raster und Hauptfenster festlegen. Das Raster erweitert sich bei Bedarf, damit kein gewählter Client ausgelassen wird.",
        (
            "auto",
            "2x2",
            "horizontal",
            "vertical",
            "grid",
            "main-left",
            "main-right",
            "main-top",
            "cascade",
            "fill",
            "custom",
        ),
    ),
    Setting(
        "borderless",
        "Fenster & Shortcuts",
        "Rahmenlose Fenster beim Anordnen",
        False,
        "Entfernt die Titelleiste bei der Anordnung. Normale Fensterrahmen lassen sich über dieselbe Einstellung wiederherstellen.",
        hidden=True,
    ),
    Setting(
        "window_mode",
        "Fenster & Shortcuts",
        "Fenstermodus",
        "windowed",
        "Fenster mit skalierbarem Rahmen, rahmenlos oder vorhandenen Rahmen beibehalten. Der Originalzustand lässt sich im Fensterdialog wiederherstellen.",
        ("windowed", "borderless", "unchanged"),
    ),
    Setting(
        "window_gap",
        "Fenster & Shortcuts",
        "Abstand zwischen Fenstern (Pixel)",
        8,
        "Freier Abstand beim automatischen Anordnen in physischen Bildschirmpixeln.",
        low=0,
        high=200,
    ),
    Setting(
        "window_margin",
        "Fenster & Shortcuts",
        "Rand zum Bildschirm (Pixel)",
        8,
        "Rand zur Arbeitsfläche bzw. zum gewählten Monitor. Die Taskleiste kann im Fensterdialog berücksichtigt werden.",
        low=0,
        high=200,
    ),
    Setting(
        "auto_playtime_tracking",
        "Playtime",
        "Spielzeit erfassen",
        True,
        "Misst Client-Laufzeit, keine AFK-Erkennung. Regelmäßige Zwischenstände begrenzen Zeitverlust nach Abstürzen.",
    ),
    Setting(
        "track_without_autologin",
        "Playtime",
        "Nicht zugeordnete Instanzen anzeigen",
        True,
        "Extern gestartete Clients erscheinen ohne geratenen Accountnamen und können manuell zugeordnet werden.",
    ),
    Setting(
        "discord_rich_presence",
        "Discord",
        "Discord Rich Presence",
        True,
        "Zeigt auf Wunsch Nickname, Sitzung und Spielzeit in Discord. Keine Discord-Anmeldung im Launcher nötig.",
    ),
    Setting(
        "discord_rpc_yield_to_game",
        "Discord",
        "Normale Wizard101-Spielerkennung bevorzugen",
        True,
        "Während Clients laufen wird Launcher-RPC freigegeben, damit Discord Wizard101 wie bisher erkennen kann.",
    ),
    Setting(
        "discord_rpc_update_interval",
        "Discord",
        "Discord-Aktualisierung (Sekunden)",
        15,
        "Häufigere Abfragen sind für den Status nicht nötig.",
        low=5,
        high=120,
    ),
    Setting(
        "discord_show_nickname",
        "Discord",
        "Nickname im Status anzeigen",
        False,
        "Aktivieren, wenn der ausgewählte Accountname im öffentlichen Discord-Status sichtbar sein darf.",
    ),
    Setting(
        "discord_notifications",
        "Discord",
        "Webhook-Benachrichtigungen",
        False,
        "Sendet nur bei hinterlegter Webhook-URL und aktivierten Ereignissen. Die URL wird verschlüsselt gespeichert.",
    ),
    Setting(
        "discord_session_start",
        "Discord",
        "Webhook bei Sitzungsstart",
        True,
        "Versendet einen Hinweis bei einem neuen Launcher-Startauftrag, nicht bei einer Wiederherstellung.",
    ),
    Setting(
        "discord_session_end",
        "Discord",
        "Webhook bei Sitzungsende",
        True,
        "Versendet Nickname und erfasste Dauer. Kein Username oder Passwort.",
    ),
    Setting(
        "check_for_updates",
        "Updates",
        "Automatisch nach Updates suchen",
        True,
        "Prüft GitHub ohne Telemetrie. Download und Anwendung erfolgen erst auf deine Aktion.",
    ),
    Setting(
        "update_channel",
        "Updates",
        "Updatekanal",
        "stable",
        "Beta-Versionen sind nur im Beta-Kanal verfügbar.",
        ("stable", "beta"),
    ),
    Setting(
        "backup_interval",
        "Speicher & Sicherungen",
        "Sicherungsintervall (Minuten)",
        5,
        "Erstellt konsistente lokale Sicherungen über die SQLite Backup API.",
        low=1,
        high=60,
    ),
    Setting(
        "backup_keep",
        "Speicher & Sicherungen",
        "Anzahl rollierender Sicherungen",
        10,
        "Die letzte gute Sicherung wird erst nach einem geprüften Ersatz rotiert.",
        low=3,
        high=50,
    ),
    Setting(
        "lock_minutes",
        "Sicherheit",
        "Tresor nach Inaktivität sperren (Minuten, 0 = aus)",
        15,
        "Sperrt Zugangsdaten, ohne laufende Spiele zu schließen. Neue Starts und Accountbearbeitung benötigen erneutes Entsperren.",
        low=0,
        high=240,
    ),
    Setting(
        "capture_fps",
        "Clips and Record",
        "Aufnahme-FPS",
        20,
        "Niedrigere Werte entlasten ältere PCs. Aufnahme läuft als eigener Encoderprozess.",
        low=5,
        high=60,
    ),
    Setting(
        "clip_buffer_seconds",
        "Clips and Record",
        "Replay-Dauer (Sekunden)",
        30,
        "Komprimierte kurze Segmente auf der Festplatte; kein großer Rohbildpuffer im RAM.",
        low=10,
        high=120,
    ),
    Setting(
        "capture_quota_mb",
        "Clips and Record",
        "Replay-Speicherlimit (MiB)",
        512,
        "Begrenzt den Replay-Puffer. Fertige Aufnahmen werden nicht automatisch gelöscht.",
        low=64,
        high=4096,
    ),
    Setting(
        "ffmpeg_path",
        "Clips and Record",
        "FFmpeg-EXE (optional)",
        "",
        "Leer verwendet einen vorhandenen FFmpeg-Befehl. Es wird nichts ungefragt heruntergeladen. Ein eigener Build benötigt gdigrab und libx264.",
    ),
    Setting(
        "capture_audio_device",
        "Clips and Record",
        "Audio-Gerätename (optional)",
        "",
        "Leer bedeutet ohne Audio. Exakter DirectShow-Name eines Aufnahmegeräts; kein Mikrofon wird automatisch aktiviert.",
    ),
]
for code, title in REGIONS.items():
    SETTINGS.extend(
        [
            Setting(
                "region_install_" + code,
                "Launcher & Regionen",
                f"{code.upper()} · Spielordner",
                "",
                f"Installation für {title}. Wähle den Spielordner auf dem gewünschten Laufwerk. "
                "Du kannst auch den Bin-Ordner oder den vollständigen Pfad zu WizardGraphicalClient.exe eintragen.",
            ),
            Setting(
                "region_server_" + code,
                "Launcher & Regionen",
                f"{code.upper()} · Loginserver",
                "login.us.wizard101.com" if code == "us" else f"login-{code}.eu.wizard101.com",
                "Aus der bisherigen Version übernommenes Serverprofil. Verfügbarkeit und Autologin hängen vom aktuellen Spielclient ab.",
            ),
            Setting(
                "region_port_" + code,
                "Launcher & Regionen",
                f"{code.upper()} · Port",
                12000,
                "Loginport des Serverprofils.",
                low=1,
                high=65535,
            ),
            Setting(
                "region_steam_address_" + code,
                "Launcher & Regionen",
                f"{code.upper()} · Steam-Loginadresse",
                "login.us.wizard101.com:12000" if code == "us" else f"login-{'en' if code == 'gb' else code}.eu.wizard101.com:12000",
                "Host und optionaler Port für Steam-Direktstart. Ohne Portangabe wird 12000 verwendet.",
            ),
            Setting(
                "region_language_" + code,
                "Launcher & Regionen",
                f"{code.upper()} · Spielsprache",
                code,
                "Sprache des Spielclients, unabhängig vom Loginserver und von der Launcher-Sprache. English (US) startet ohne -A; andere Sprachen verwenden -A mit dem Sprachcode. Die Installation muss die benötigten Sprachdateien enthalten.",
                tuple(GAME_LANGUAGES),
            ),
        ]
    )

BY_KEY = {s.key: s for s in SETTINGS}


def get(store, key):
    spec = BY_KEY[key]
    if key.startswith("region_steam_address_"):
        value = store.get(key, spec.default)
        region = key.removeprefix("region_steam_address_")
        # Resolve legacy defaults on every read, including imported profiles.
        if region != "us" and isinstance(value, str):
            host, _, port = value.strip().lower().partition(":")
            if port in ("", "12000") and (
                host == "login.eu.wizard101.com"
                or (region != "gb" and host == "login-en.eu.wizard101.com")
                or (region == "gb" and host == "login-gb.eu.wizard101.com")
            ):
                return spec.default
        return value
    if key == "launcher_close_action":
        chosen = store.get(key)
        if chosen in spec.choices:
            return chosen
        return "tray" if store.get("close_to_tray", True) else "quit"
    if key == "launcher_startup_page":
        chosen = store.get(key, spec.default)
        return chosen if chosen in spec.choices else spec.default
    if key == "window_mode" and store.get(key) is None:
        return "borderless" if store.get("borderless", False) else spec.default
    return store.get(key, spec.default)


def set_value(store, key, value):
    spec = BY_KEY[key]
    if type(value) is not type(spec.default):
        raise ValueError("Ungültiger Einstellungstyp")
    if spec.choices and value not in spec.choices:
        raise ValueError("Ungültige Auswahl")
    if type(value) is int and not spec.low <= value <= spec.high:
        raise ValueError("Wert außerhalb des gültigen Bereichs")
    if key.startswith("region_server_") and not server_hostname(value):
        raise ValueError("Nur Serverhostname ohne Port oder Pfad eingeben")
    if key.startswith("region_steam_address_"):
        steam_endpoint(value)
    store.set(key, value)
    if key == "borderless":
        store.set("window_mode", "borderless" if value else "windowed")
