# Wiz Q Launcher 6
**Version 6.0.7 Stable for Windows, rebuilt with PySide6.**

A local Windows launcher for Wizard101: multi-account launch, groups and drag & drop, playtime, 4 desktop presets plus 20 themes, optional addons, Discord and a crash-resistant profile.

![PySide6 preview with synthetic example accounts](documentation/images/v6-aero-explorer.png)

## Start
Download the Windows EXE from [Releases](https://github.com/xLordTime/wiz-q-launcher/releases). Python and Rust are not required to run it. In Settings → Updates choose **Beta** for prereleases or **Stable** for production releases.

The first 5.x → 6.0 transition may download a new EXE and require starting it once. Subsequent 6.x updates use the verified download and relay. The usual profile location is `%LOCALAPPDATA%\WizQLauncher`.

First start:
1. Choose Windows account protection or a real master password.
2. If found, unlock and import your old profile. Source files are not modified.
3. Choose the game folder per region under Settings → Launcher & Regionen. **Installationen suchen …** lists registered installations and common folders on local drives. **Spiel aktualisieren** opens the official Wizard101 Assistant from the saved game folder.
4. Add/select accounts and launch. F1 opens offline help.

Press F6 three times at a startup master password prompt, or use **Einstellungen → Debug → Neues Standardprofil einrichten …**, to set up an empty profile under `%LOCALAPPDATA%\New-WizQ-Launcher`. Completing setup selects it for future starts. The previous profile keeps its data and protection.

## What is implemented
- Clear checked-account state with visible ticks, Startauswahl labels and high-contrast focused/unfocused selection in all themes.
- Native Explorer window, menu/toolbar, account and instance tables, resizable splitters.
- Interactive breadcrumb menus synchronized with the tree, back/forward/up navigation.
- Per-device settings for the close button, minimized startup, default page, tray icon, window priority, visible controls, global shortcuts and Quicklaunch.
- Launch, Account Management, Playtime, Addons, Settings, Help.
- Nickname/username/password, groups, drag & drop, favorites, saved launch selections.
- SQLite WAL/FULL, serialized transactions, checked rotating snapshots, original-preserving restore.
- AES-GCM vault, per-user DPAPI or scrypt-wrapped master key; no fixed password fallback.
- Read-only import of the 5.5.1 encrypted formats and historical playtime totals.
- PID + creation time session identity, heartbeat checkpoints and no offline credit after crashes.
- Native game launch and automatic sign-in through the game window, without a required wizwalker installation.
- Steam-Direktstart activates the official regional patch profile, uses the active Steam session and supports optional encrypted account details. Close all clients in a shared installation before changing its patch profile. Original PatchConfig.xml files are backed up as .wizq-backup beside the originals; restore them with the game closed or verify files through Steam.
- Multi-monitor window editor with drag/resize preview, layouts, borderless/custom client sizes, saved account templates and durable undo.
- Independent server and game language for every launch; per-region defaults, one-off overrides and credential-free login diagnostics.
- Discord RPC/yield-to-game and optional encrypted webhook.
- Stat Monitor, Clips and Record (external FFmpeg), Theme Creator, Aero Explorer/Graphit Werkbank/Arkaner Explorer and all 20 earlier themes.
- Trusted custom addon workers and example SDK.
- Opt-in encrypted cloud sync for accounts, playtime, portable settings, themes, addons and recordings through a folder synced by OneDrive, Dropbox, Google Drive or a similar service. See **Addons → Cloud-Synchronisierung** and the in-app help.
- Explicit GitHub asset selection, size/SHA256 verification, restart helper and rollback snapshots.

**Limits:** Real game login, long recording sessions and global hotkeys need user/device validation. The Windows pipeline tests the packaged GUI and a real EXE exchange with data preservation. KingsIsle keeps Steam and website accounts separate. Steam-only accounts need Steam sign-in. The first beta UI is German; an imported English preference is retained for later translation. Updates currently rely on the HTTPS GitHub API asset digest; no separate publisher signature is configured. Custom code workers are not a security sandbox.

## Development on Windows
Use Python 3.12 x64 and Rust stable (MSVC build tools).
```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pip install ./native
.venv\Scripts\python -m pytest -q
.venv\Scripts\python main.py
.venv\Scripts\python build.py
```
Or run `make_exe.bat`. It stops on dependency/test/build errors.

Qt/core development on other systems can run with an explicit disposable profile:
```sh
python main.py --profile /path/to/development-profile
QT_QPA_PLATFORM=offscreen python -m pytest -q
```
A non-Windows run requires master-password protection and cannot launch Wizard101.

`--safe-mode` disables addons/custom themes without resetting data.
Alt+Left/Right navigates history, Alt+Up opens the parent, Alt+Home opens all accounts.
F5 launches visible checked accounts; Ctrl+N adds an account and Ctrl+Shift+N opens Quicklaunch.
Ctrl+1…6 changes page, Ctrl+L locks the vault, F1 opens Help, Ctrl+Q exits.
Windows global hotkeys: Ctrl+Alt+L starts the selected accounts, Ctrl+Alt+C saves a replay clip. Occupied combinations are not taken from another app.

## Documentation
- [Windows testing guide (Deutsch)](documentation/V6_TESTING.md)
- [Release notes](documentation/V6_RELEASE_NOTES.md)
- [Historical beta status, tests and limits](documentation/V6_BETA.md)
- [Full rebuild specification](documentation/VERSION_6_PLAN.md)
- [Create addons](documentation/ADDON_SDK.md)
- [Storage, migration and recovery](documentation/V6_STORAGE.md)
- [Native source provenance](native/PROVENANCE.md)

Other older documents describe the 5.x interface; they are historical reference only. The obsolete PySimpleGUI modules were removed; the importer does not execute their code.

## Licensing
The combined 6.0 application and new core are GPL-3.0-only because the native adapter derives from Deimos GPL code. See [LICENSE](LICENSE), [original MIT notices](LICENSE-MIT), and [third-party inventory](THIRD_PARTY.md).
The original MIT copyright notice is retained. Complete native adapter source and its pinned upstream origin are included under `native/`.






### Mini und Steam-Diagnose
Mini ist Standard für neue Profile. Rechtsklick auf Tabellenkopf: Spalten wählen; Immer oben optional. Einstellungen → Debug → Logordner: Startphasen in launch.log. Startmethoden verwalten → Prüfen / reparieren. Steam-Autologin: Leere Loginmaske über das Kontextmenü einer laufenden Instanz als Referenz speichern. Bei unbekannter Maske wird keine automatische Eingabe ausgelöst. Referenzen aus Versionen vor Beta 7 neu speichern.

Auto-Updates ab Beta 5 übernehmen den versionsbezogenen EXE-Dateinamen; vorhandene Verknüpfungen gegebenenfalls anpassen.
