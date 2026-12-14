# Changelog

## v6.0.7 – Stable (2026-12-14)

- Promote the tested beta.7 implementation without functional changes.
- Compact Mini theme, combined launch/account management, configurable columns and always-on-top option.
- Improved Steam cold start, regional patch profiles, optional calibrated automatic login and detailed diagnostics.
- Versioned updater destination with rollback, start-method validation and repair.

## v6.0.7-beta.7

- Calibrated spatial login-mask matching, focus attempt, longer detection timeout and automatic opt-in after calibration.

## v6.0.7-beta.6

- Detailed Steam autologin diagnostics and vault unlock when enabled.
- Optional locally confirmed exact-image login mask fingerprint; fail closed on unknown masks.

## v6.0.7-beta.5

- Versioned updater destination with rollback and frozen smoke test.
- Conservative native login control detection for opt-in Steam autologin; fail closed when unknown.

## v6.0.7-beta.4

- Fix Mini rendering assertions, configurable columns, compact window and pin toggle.
- Add launch diagnostics, profile repair and experimental opt-in Steam autologin.
- Update help and documentation.

## v6.0.7-beta.3

- Add Mini as the compact default theme for new profiles. Existing chosen themes are preserved.
- Combine account management and launch actions in the compact main page; retain advanced pages under Settings.

## v6.0.7-beta.2

- Resolve legacy generic Steam EU login endpoints to the regional default in existing profiles and launch previews; preserve custom hosts and non-default ports.

## v6.0.7-beta.1

- Use a shared Steam launch engine and restore the Windows DLL search directory for external processes in frozen builds.
- Validate the running Steam process and wait for a signed-in session; retain regional patch profiles.
- Experimental cold-start fix; real Windows verification pending.

## v6.0.6

- Activate official regional Steam patch profiles with backups and running-client conflict protection; distinguish NA and EU installations.
- Use the verified German Steam launch arguments and active Steam authentication, without forced native login.
- Allow optional encrypted username and password entry for Steam accounts.

## v6.0.5

- Restore Steam direct launch with active Steam session detection, App ID setup and the `-ST` flag.
- Preserve custom start methods, regional login endpoints and game language; includes previous 6.0.4 beta improvements.

## v6.0.4-beta.5

- Create and manage named start methods with a Wizard101 executable, EU or North American server profile, and standard or Steam direct start. Assign them in account properties.
- Sync method definitions and account assignments while configuring each computer's executable path locally.

## v6.0.4-beta.4

- Start Steam-marked profiles directly in the game client with a separate, editable login address per region.
- Open a manual sign-in instance through File → Steam-Direktstart. Existing Steam-marked profiles use this route automatically.

## v6.0.4-beta.3

- Find registered Wizard101 installations and common game folders on local drives, including A:. Choose the exact folder per region when several copies exist.
- Accept an absolute game folder, its Bin folder, or the path to WizardGraphicalClient.exe. Show the executable used for Quicklaunch.
- Open the official Wizard101 update assistant from the selected installation.

## v6.0.4-beta.2

- Press F6 three times at a startup master password prompt or open Settings → Debug to set up an empty local profile under `%LOCALAPPDATA%\New-WizQ-Launcher`.
- Make the new profile the default after vault setup succeeds. Existing profiles keep their data and protection.

## v6.0.4-beta.1

- Choose what the window close button does on each PC: exit, minimize to the taskbar, or continue in the notification area.
- Configure startup page and minimized startup, always-on-top behavior, the notification-area icon, navigation tree, toolbar and account details.
- Set the Quicklaunch default count, decide whether to load the previous launch selection, minimize after game launch, and toggle the two global shortcuts independently.

## v6.0.3

- Wizard101 accounts created through Steam can open the official Steam launcher from the account list. The File menu also offers a Steam launch without a saved account.
- Show guidance when a direct launch points to a Steam library installation.

## v6.0.2

- Cloud pairing now waits for the first readable profile and resumes automatically. The folder picker accepts the parent folder, the WizQ Cloud folder and the encrypted profile folder.
- Persist account data when media is pending or a cloud file is briefly locked. Show profile and file transfer status and allow the cloud folder to be changed while keeping the pairing key.

## v6.0.1

- Encrypted cloud synchronization through a user-selected cloud folder, with a pairing key for each additional PC.
- Synchronize accounts, groups, playtime, portable settings, saved profiles, custom themes, addon files and finished recordings. Merge offline edits and preserve local copies of replaced data.

## 6.0.0-beta.1 — complete PySide6 rebuild (development branch)

- New Launch, Account Management, Playtime, Addons, Settings and offline Help pages.
- Crash-resistant SQLite profile, authenticated vault, read-only legacy migration,
  checked rotating snapshots, recovery and password-protected transport exports.
- Twenty vector themes, reduced motion, live Theme Creator, Stat Monitor, segmented Replay/Record.
- Explicit GitHub update asset/digest checks, EXE relay and program/data rollback snapshot.
- Deimos-derived native launcher/login adapter, PID/creation-time session identity, Discord compatibility.
- Windows build and helper-pipe tests; no stable release until real US/DE client validation.

## v5.5.1 (2026-08-12) - Theme-Creator Stability & Color Handling

### Fixed
- Removed the unstable Theme-Creator live preview.
- Fixed Theme-Creator field-key mismatches that rejected valid button colors such as `#FFFFFF`.
- Hardened the Tk color picker result handling after pressing OK.

### Improved
- Color input now accepts `#RRGGBB`, `RRGGBB`, `#RGB`, and `RGB` formats.
- Valid colors are normalized to uppercase `#RRGGBB` values before saving.
- Invalid color fields are reported by name instead of causing a launcher error.

## v5.5.0 (2026-08-12) - UX, Themes & Release Build

### Added
- Custom Theme-Creator extension with persistent user themes.
- Built-in Steve-Green theme with dark, neon-green, and apple-green styling.
- Optional tooltips toggle in Settings, disabled by default.
- Launch-tab account search, Select All, Clear Selection, and resizable account list.

### Improved
- Sequential instance launch with per-window detection timeout and exact account mapping.
- Deferred Wizard101 install detection for faster startup on legacy PCs.
- Improved account add/edit dialog with validation and password visibility control.
- Release builds now include `release/WizQLauncher-5.5.0.exe`.

## v5.4.0 (2026-07-02) - Stability, Security, Storage & UX

### 🔧 Improvements
- **Auto-update staging behavior improved** — if `wiz-q-launcher_update.exe` is already present, the updater now offers `Restart & Apply` directly instead of downloading again
- **Auto-update staging hardening** — staged updates now use version-specific filenames to avoid applying stale update binaries from older releases
- **Legacy update compatibility strengthened** — updater now reads both modern and legacy staged filenames and refreshes legacy alias files after download for backward-compatible update flow
- **Master-password recovery flow** — invalid-password unlock now offers a guided recovery path that backs up the old accounts file and continues with placeholder mode
- **Logging initialized earlier** — startup logging now starts before Wizard101 auto-detection so launch-time diagnostics are captured in `logs/launcher.log`
- **Cleaner log setup** — logging now creates the log directory if needed and replaces duplicate root handlers on reinitialization
- **Crash capture** — uncaught main-thread and background-thread exceptions are now written to the launcher log
- **Configurable tab visibility** — Tools, Extensions, and Performance tabs can now be hidden or shown from Settings, with extension sub-tabs controlled independently
- **Pink theme added** — a new high-contrast Pink theme is available in the UI Theme selector
- **Launch UI stretches better** — key launch controls now expand with the window instead of staying rigidly fixed
- **Master password optional on first setup** — users can now choose password-protected accounts or a local Windows-protected secret on first run
- **Temporary password suspension** — the current master password can be cached locally for a configured number of days and re-used without prompting until expiry
- **Security settings UX polish** — the Settings security block now has clearer grouping and labels for startup protection, temporary unlock, and password management
- **Live security status in Settings** — the Security block now shows current mode (password-protected, temporary unlock with expiry, or local mode) and disables suspend controls when local mode is active
- **Local backup/restore added** — Settings now includes profile backup creation, restore-from-file, and quick-open for the backup folder
- **Stable backup format** — backups are stored as `.wizqbackup.zip` with a manifest plus config/data/log payloads
- **AppData profile storage** — runtime profile files now live under `%LOCALAPPDATA%/WizQLauncher` with first-run migration from legacy project/exe folders
- **Migration hardening** — legacy data/log files are now copied into AppData even when target folders already exist, preventing partial migrations on upgrades
- **Migration diagnostics in Settings** — explicit migration status (`migrated` / `nothing to migrate` / `error`) is now shown in Settings with last-run details
- **Migration dry-run preview** — Settings now includes a migration dry-run action that lists pending files and logs each planned migration file
- **Scoped backup/restore modes** — backup and restore now support `config`, `config_data`, and `full` scopes from Settings
- **Backup integrity enforcement** — restore now validates `manifest.json`, `format_version`, and per-file SHA-256 hashes before applying changes
- **Automatic restore rollback** — if restore fails, the launcher now automatically rolls back to a pre-restore snapshot when available
- **Temporary unlock countdown** — security status now shows live remaining time for temporary master-password suspension
- **Lock-now security control** — temporary cached unlock secrets can now be invalidated immediately from Settings via a dedicated lock button
- **Placeholder master password flow** — when no master password is chosen, the launcher now uses placeholder `0` and skips password verification until a real master password is set
- **Performance UI guard fix** — live performance refresh now checks widget existence before updating, preventing KeyErrors when the Performance tab is hidden
- **Critical action confirmations expanded** — restore, stats reset, and master-password change now show explicit critical warnings before execution
- **Logs UX upgrades** — Logs tab now supports one-click clipboard copy and a "last 15 minutes" quick filter
- **Issue reporter reliability fix** — reporter runtime targets now sync with updated settings, and failed auto-reports now open a pre-filled GitHub issue fallback in browser
- **Settings quick search** — Settings tab now includes a search field to find options by label, config key, or UI key with current value preview

### 🛠️ Tracking
- **Window tracking fallback hardened** — Wizard101 window discovery now combines wizwalker handles with a PID-verified Win32 fallback so sessions keep tracking even when the window title changes
- **Low-overhead polling preserved** — the fallback is only used during the existing session poll cycle, keeping the performance impact minimal

### 📝 Documentation
- Added `Update-3.1.md` for the logging update plan and rollout notes

## v5.3.0 (2026-05-30) - Self-Update, Release Pipeline & Performance

### ✨ New Features

#### Self-Update System
- **In-app download** — "⬇ Download Update" button downloads the new `.exe` directly inside the launcher (no browser redirect)
- **Zero-reinstall swap** — After download, button changes to "🔄 Restart & Apply"; clicking it writes a relay batch script that waits for the current process to exit, swaps the executables, and relaunches — no manual file replacement needed
- **Dev-mode fallback** — When running from source (not a frozen `.exe`), the button opens the GitHub Releases page in the browser instead

#### GitHub Release Pipeline
- **Automated `.exe` builds** — Pushing a `v*` tag triggers a GitHub Actions workflow (`windows-latest`, Python 3.11, PyInstaller `--onefile --windowed`) and produces `WizQLauncher-{tag}.exe`
- **Auto-published releases** — `softprops/action-gh-release` creates the GitHub Release, uploads the executable as a release asset, and generates release notes automatically
- **Pre-release detection** — Tags containing `alpha`, `beta`, or `rc` are automatically marked as pre-releases

### ⚡ Performance Improvements
- **psutil CPU fix** — `cpu_percent(interval=0.1)` caused a 100 ms main-thread sleep every poll cycle; changed to `interval=None` (non-blocking)
- **Win32 handle throttle** — `get_wizard_handles_safe()` now runs at most once every 2 s (was every 1 s tick)
- **Event-loop timeout** — `window.read()` timeout increased from 1 000 ms to 2 000 ms, halving idle CPU wake-ups
- **Discord RPC gating** — `update_presence()` and `get_total_last_24h()` are now skipped when RPC is disabled or the update interval has not elapsed; previously called on every tick regardless
- **Async Discord webhook** — All `requests.post` webhook calls moved to daemon threads; no more main-thread freeze when the webhook is slow or unreachable
- **Display list dedup** — Account display list for the launch/auto-login selectors is now built once per event and reused
- **LogViewer skip** — `_reload_from_file()` now does a `stat().st_size` check before opening the file; skips entirely when nothing has changed

### 🔧 Improvements
- `sync_discord_presence_config()` removed from the per-tick TIMEOUT handler; only called at startup and on Save Settings
- All app icons (window, taskbar, system tray) now resolve `icon.ico` from `sys._MEIPASS` (frozen) or project root (dev), with a drawn fallback
- `issue_reporter.py` default `github_repo` updated to `xLordTime/wiz-q-launcher`

### 🐛 Bug Fixes
- **Unbound `exc` in download handler** — `sg.popup(f"... {exc}")` was outside any `except` block; removed
- **Icon not shown in frozen `.exe`** — `resolve_icon_path()` used `Path.resolve()` (CWD-relative) which breaks when running as a bundled executable; now searches `sys._MEIPASS` and the executable directory first

### 📦 Build
- PyInstaller hidden imports updated: `cryptography.hazmat.primitives.kdf.scrypt`, `packaging`, `packaging.version`, `pypresence`, `pystray`, `PIL`, `PIL.Image`, `winreg`
- Output name changed from `Q-Launcher` to `WizQLauncher` for consistency

---

## v5.2.0 (2026-05-29) - Discord, Tray, Playtime & UI Overhaul

### ✨ New Features

#### Discord Integration
- **Discord Rich Presence** — Live status with account name, region, session time, and 24 h playtime; auto-updates every N seconds (configurable)
- **discord_rpc_yield_to_game** — Checkbox to let Discord auto-detect the game instead of showing the launcher status when a session is active
- **Discord Webhook Notifications** — Full webhook URL input + enable/disable toggle in Settings; separate toggles for session-start, session-end, and error notifications
- **Webhook Test Button** — One-click test ping to verify the webhook URL is working
- **discord_errors** — Optionally posts a webhook message when the launcher crashes in the TIMEOUT handler

#### System Tray (F4)
- **Tray icon via pystray + Pillow** — F4 now minimizes to a wizard-hat tray icon instead of just hiding; right-click menu with Restore and Exit; graceful fallback when pystray/Pillow are not installed
- `services/tray_icon.py` — New module with `TrayIcon` class and `TRAY_AVAILABLE` flag
- Startup log hint when pystray is missing

#### Playtime Tracking Improvements
- **auto_playtime_tracking toggle** — Enable/disable session tracking globally; Discord presence still works when disabled
- **track_without_autologin** — Auto-detects externally started Wizard101 windows and adds them to the session tracker even when not launched via the launcher
- **Live Stats table** — Stats tab auto-refreshes every second; active accounts show a 🟢 indicator and live `(+Xm)` session time; externally tracked windows appear as `🟢 External #N` rows
- **Reset Selected Account** — New button in Stats tab resets playtime for a single selected account (with confirmation); no window rebuild needed
- **Reset All Stats** now updates the table in-place instead of rebuilding the window

#### UI & Settings
- **10 Themes** — WizDark, WizLight, Midnight, Nord, Dracula, Catppuccin, Monokai, Emerald, Slate, Sunset; theme applies immediately without restart
- **Account Reorder (↑/↓)** — New buttons in Accounts tab to move accounts up/down in the list
- **extra_args** — Space-separated launch arguments field in Settings passed directly to the game executable
- **check_for_updates toggle** — Checkbox to enable/disable automatic update checks on startup
- **save_window_state** — Saves and restores the window position on next launch
- **Performance Monitor Enable/Disable** — Checkbox at the top of the Performance tab; takes effect within 1 second; persisted in config

### 🔧 Improvements
- `send_session_ended` was never being called — fixed; duration is now correctly passed to Discord and stats
- `discord_session_start` / `discord_session_end` toggles are now actually checked before sending notifications
- Stats "Refresh" button no longer rebuilds the entire window; updates the table in-place
- All new settings are saved by both the "Save settings" button and the Ctrl+S shortcut
- `window_x` / `window_y` saved on exit and restored via `sg.Window(location=...)` on next start
- Ctrl+S shortcut wires all the same keys as the Save button (previously they diverged)

### 🐛 Bug Fixes
- **Pylance `DiscordIntegration` is unbound** — redundant local import inside the webhook-test handler caused Python to treat `DiscordIntegration` as a local variable throughout `main()`, making any earlier usage an `UnboundLocalError`; removed the duplicate import
- `track_session_start` was called unconditionally even when `auto_playtime_tracking = False`
- `get_wizard_handles_safe()` was only called inside the `if active_sessions:` guard, making `track_without_autologin` effectively a no-op — hoisted the call outside the guard
- Theme tooltip said "Restart the launcher to apply" — theme now rebuilds the window immediately

### 📦 Dependencies
- Added `pystray>=0.19.0` and `Pillow>=10.0.0` to `requirements.txt` (optional, graceful fallback)

---

## v5.1.0 (2026-03-15) - Version Alignment
### 🔧 Changes
- Unified project version to 5.1.0 across application code and documentation.
- Added this release entry and preserved historical release numbering.

---

## v0.3.0 (2026-02-16) - Multi-Window Manager & App Icon
### ✨ New Features
- **Multi-Window Manager**: Arrange multiple Wizard101 windows in grid layouts
  - Support for 7 preset layouts: 2x1, 1x2, 2x2, 3x2, 3x3, 4x2, 4x3
  - **wizwalker Integration**: Enhanced window detection via `get_all_wizard_handles()`
  - **Smart Fallback**: Auto-falls back to win32gui if wizwalker unavailable
  - **Window Info**: Uses wizwalker's `get_window_rectangle()` and `get_window_title()`
  - **Layout Saving**: Save and restore custom window arrangements
  - **Position Query**: Get current position/size of any window
  - Automatic window detection with account mapping
  - One-click window arrangement with configurable padding
  - "Refresh Window List" to view all active windows
  - Integration with auto-login session tracking
- **App Icon**: Added Wizard101-themed icon (icon.png)
  - Automatic PNG to ICO conversion (with Pillow if available)
  - Configurable via `app_icon_path` in config.json
  - Window icon displayed in taskbar and window frame
- **Enhanced Launch Tab**: New "Multi-Window Management" section
  - Grid layout dropdown selector
  - "Arrange Windows" and "Refresh Window List" buttons
  - Compact account selection layout (size optimized)
- **Dependencies**: Added `pywin32>=307` for window management

### 🔧 Improvements
- **wizwalker Integration Enhanced**: Window Manager now uses wizwalker APIs as primary method
- Fixed `requirements.txt` formatting
- Improved error handling in main event loop
- Better module initialization with try-except wrappers

### 🐛 Bug Fixes
- Fixed syntax errors in main.py event loop structure
- Fixed bind_all() AttributeError (changed to bind())
- Fixed IssueReporter backtick escape sequences
- Resolved indentation issues after error handling additions

---

## v0.2.0 (2026-02-14) - Playtime Tracking & Region Management
### ✨ New Features
- **Playtime Tracker**: Automatically track session time per account
- **Region Management**: Support for 8 regions with per-region configuration
- **Enhanced UI**: New Stats tab showing playtime statistics for all accounts
- **Refactored Architecture**: Modular code structure
- **Account Features**: Edit and delete existing accounts
- **Improved Logging**: Dedicated logging_utils module with rotating logs

### 🐛 Bug Fixes
- Fixed region switching with proper window rebuild
- Fixed playtime tracking for multiple concurrent sessions
- Improved handle detection for new instances

---

## v0.1.0 (2026-02-13) - Initial Release
### ✨ Initial Features
- Quicklaunch with configurable server, port, and region
- Multi-instance start with optional auto-login via wizwalker
- Encrypted account storage with master password
- Install path detection (config, default path, registry)
- Window title and foreground control for started clients
- Configurable logging with rotating logs
- PyInstaller and GitHub Actions build workflow


## v0.3.0 (2026-02-16) - Multi-Window Manager & App Icon
### ✨ New Features
- **Multi-Window Manager**: Arrange multiple Wizard101 windows in grid layouts
  - Support for 7 preset layouts: 2x1, 1x2, 2x2, 3x2, 3x3, 4x2, 4x3
  - **wizwalker Integration**: Enhanced window detection via `get_all_wizard_handles()`
  - **Smart Fallback**: Auto-falls back to win32gui if wizwalker unavailable
  - **Window Info**: Uses wizwalker's `get_window_rectangle()` and `get_window_title()`
  - **Layout Saving**: Save and restore custom window arrangements
  - **Position Query**: Get current position/size of any window
  - Automatic window detection with account mapping
  - One-click window arrangement with configurable padding
  - "Refresh Window List" to view all active windows
  - Integration with auto-login session tracking
- **App Icon**: Added Wizard101-themed icon (icon.png)
  - Automatic PNG to ICO conversion (with Pillow if available)
  - Configurable via `app_icon_path` in config.json
  - Window icon displayed in taskbar and window frame
- **Enhanced Launch Tab**: New "Multi-Window Management" section
  - Grid layout dropdown selector
  - "Arrange Windows" and "Refresh Window List" buttons
  - Compact account selection layout (size optimized)
- **Dependencies**: Added `pywin32>=307` for window management

### 🔧 Improvements
- **wizwalker Integration Enhanced**: Window Manager now uses wizwalker APIs as primary method
  - `get_all_wizard_handles()` for accurate window detection
  - `get_window_rectangle()` for precise position/size querying
  - `get_window_title()` for window information
  - `set_foreground_window()` for reliable window focusing
- Fixed `requirements.txt` formatting (wizwalker line break issue)
- Improved error handling in main event loop
- Better module initialization with try-except wrappers

### 📝 Documentation
- Added WINDOW_MANAGER.md with complete window management guide including wizwalker integration details
- Updated README.md with window manager feature and wizwalker enhancements

### 🐛 Bug Fixes
- Fixed syntax errors in main.py event loop structure
- Fixed bind_all() AttributeError (changed to bind())
- Fixed IssueReporter backtick escape sequences
- Resolved indentation issues after error handling additions

---

## v0.2.0 (2026-02-14) - Playtime Tracking & Region Management
### ✨ New Features
- **Playtime Tracker**: Automatically track session time per account
  - Total playtime, session count, and average session duration
  - Stats export to file
  - Reset all stats functionality
- **Region Management**: Support for 8 regions with per-region configuration
  - DE (Deutschland), US (United States), FR (France), IT (Italia), GB (United Kingdom), PL (Polska), ES (España), GR (Ελλάδα)
  - Per-region tabs with custom install paths, servers, and ports
  - Live region visibility toggle (no restart needed)
  - One-click region switching
- **Enhanced UI**: New Stats tab showing playtime statistics for all accounts
- **Refactored Architecture**: Modular code structure (config, crypto, launcher, ui, logging_utils, playtime_tracker)
- **Account Features**: Edit and delete existing accounts
- **Improved Logging**: Dedicated logging_utils module with rotating logs

### 🐛 Bug Fixes
- Fixed region switching with proper window rebuild
- Fixed playtime tracking for multiple concurrent sessions
- Improved handle detection for new instances

### 📝 Documentation
- Added PLAYTIME_TRACKER.md with full tracking documentation
- Updated UI_UPDATE.md with region management details
- Added REFACTORING.md documenting code structure
- Extended USAGE.md with new features
- Expanded CONFIGURATION.md with region-specific keys

---

## v0.1.0 (2026-02-13) - Initial Release
### ✨ Initial Features
- Quicklaunch with configurable server, port, and region
- Multi-instance start with optional auto-login via wizwalker
- Encrypted account storage with master password
- Install path detection (config, default path, registry)
- Window title and foreground control for started clients
- Configurable logging with rotating logs
- PyInstaller and GitHub Actions build workflow

