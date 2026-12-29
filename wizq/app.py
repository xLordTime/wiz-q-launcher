from __future__ import annotations

import argparse
import ctypes
import logging
import os
import sqlite3
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from cryptography.fernet import InvalidToken
from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QSignalBlocker, Qt, QThreadPool, QTimer
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPalette, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFormLayout,
    QGraphicsOpacityEffect,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from . import __version__, backend, updates
from .addon_pages import AddonsPage
from .desktop import DesktopShell
from .hotkeys import Hotkeys
from .launch_method_dialog import LaunchMethodsDialog
from .launch_page import LaunchPage
from .migration import legacy_sources, migrate
from .pages import AccountsPage, HelpPage, PlaytimePage
from .paths import NEW_LOCAL_FOLDER, Paths, ProfileLock
from .profile_setup import create_new_local_profile, new_profile_destination
from .selection import selection_colors
from .sessions import Sessions
from .settings import STARTUP_PAGES, THEME_SETTINGS, get
from .settings_page import SettingsPage
from .storage import ProfileError, Store, check_database, restore_backup
from .themes import BUILTINS, catalog, stylesheet
from .vault import Vault
from .widgets import Button, Task, label, row
from .windowing import WindowManager


class NewLocalProfileRequested(Exception):
    """Leave the current startup prompt and enter the separate first-run setup."""


def confirm_new_local_profile(parent, current):
    try:
        target = new_profile_destination()
    except (OSError, RuntimeError, ValueError) as exc:
        QMessageBox.warning(parent, "Neues Standardprofil", str(exc))
        return False
    return (
        QMessageBox.warning(
            parent,
            "Achtung · Neues Standardprofil",
            f"Der Launcher richtet ein leeres Profil unter {target.root} ein und nutzt es künftig beim normalen Start. "
            f"Für deine bisherigen Accounts, Einstellungen und Spielzeiten öffnest du das Profil unter {current.root}.\n\n"
            "Möchtest du das neue Profil einrichten?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        == QMessageBox.StandardButton.Yes
    )


def password_dialog(parent, title, confirm=False, windows_option=False, *, fresh_from=None):
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(470)
    layout = QVBoxLayout(dialog)
    layout.addWidget(
        label(
            "Accounts werden lokal verschlüsselt gespeichert. Ein vergessenes echtes Masterpasswort kann nicht umgangen werden.",
            muted=True,
        )
    )
    windows = QCheckBox("Windows-Schutz für dieses Benutzerkonto verwenden")
    windows.setChecked(windows_option and sys.platform == "win32")
    if windows_option and sys.platform == "win32":
        layout.addWidget(windows)
    form = QFormLayout()
    password, repeat = QLineEdit(), QLineEdit()
    for field in (password, repeat):
        field.setEchoMode(QLineEdit.EchoMode.Password)
    form.addRow("Masterpasswort", password)
    if confirm:
        form.addRow("Wiederholen", repeat)
    layout.addLayout(form)
    error = label("")
    layout.addWidget(error)
    fresh_result = 2
    if fresh_from is not None:
        layout.addWidget(label("Für ein leeres Standardprofil dreimal F6 drücken.", muted=True))
        presses = 0

        def offer_new_profile():
            nonlocal presses
            presses += 1
            if presses == 3:
                presses = 0
                if confirm_new_local_profile(dialog, fresh_from):
                    dialog.done(fresh_result)

        shortcut = QShortcut(QKeySequence("F6"), dialog, activated=offer_new_profile)
        shortcut.setAutoRepeat(False)

    def accept():
        if windows.isChecked():
            dialog.accept()
        elif confirm and (len(password.text()) < 8 or password.text() != repeat.text()):
            error.setText("Mindestens 8 Zeichen; beide Eingaben müssen übereinstimmen.")
        else:
            dialog.accept()

    layout.addLayout(row(Button("Abbrechen", dialog.reject), Button("Weiter", accept, primary=True)))
    windows.toggled.connect(lambda on: (password.setEnabled(not on), repeat.setEnabled(not on)))
    password.setEnabled(not windows.isChecked())
    repeat.setEnabled(not windows.isChecked())
    result = dialog.exec()
    accepted = result == QDialog.DialogCode.Accepted
    value = password.text() if accepted and not windows.isChecked() else None
    password.clear()
    repeat.clear()
    if result == fresh_result:
        raise NewLocalProfileRequested
    return accepted, value


def unlock(vault, parent=None, *, fresh_from=None):
    if vault.mode == "windows":
        try:
            vault.unlock()
            return True
        except ValueError as exc:
            QMessageBox.warning(parent, "Windows-Schutz", str(exc))
            return False
    while True:
        ok, password = password_dialog(parent, "Tresor entsperren", fresh_from=fresh_from)
        if not ok:
            return False
        try:
            vault.unlock(password)
            return True
        except ValueError as exc:
            QMessageBox.warning(parent, "Nicht entsperrt", str(exc))


def app_icon():
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" rx="16" fill="#19152c"/><circle cx="32" cy="32" r="22" fill="none" stroke="#dfc17c" stroke-width="2"/><path d="M42 19 35 35 20 44 27 27Z" fill="#dfc17c"/><circle cx="32" cy="32" r="3" fill="#19152c"/></svg>'
    pix = QPixmap()
    pix.loadFromData(svg)
    return QIcon(pix)


class Window(DesktopShell, QMainWindow):
    def __init__(self, paths, store, vault, safe_mode=False, *, sessions=None):
        super().__init__()
        self.paths, self.store, self.vault, self.safe_mode = paths, store, vault, safe_mode
        self.launch_logger = logging.Logger("wizq.launch")
        self.log_handler = RotatingFileHandler(paths.directory("logs") / "launch.log", maxBytes=1024 * 1024, backupCount=4, encoding="utf-8")
        self.log_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        self.launch_logger.addHandler(self.log_handler)
        self.window_manager = WindowManager(store)
        self.sessions = sessions if sessions is not None else Sessions(store)
        self.tasks, self.launch_tasks = set(), set()
        self.pool, self.launch_pool = QThreadPool(self), QThreadPool(self)
        self.pool.setMaxThreadCount(3)
        self.force_quit, self.restore_path = False, None
        self.restart_with_new_profile = False
        self.last_interaction = self.last_backup = time.monotonic()
        self.poll_pending = self.rpc_pending = False
        self.shutting_down = False
        self.updating = False
        self.quit_pending = False
        self.found = []
        self.setWindowTitle("Wiz Q Launcher · " + __version__)
        self.setWindowIcon(app_icon())
        self.setMinimumSize(900, 610)
        size = store.get("window_size", [1120, 760])
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(
            max(900, min(screen.width(), int(size[0]))), max(610, min(screen.height() - 35, int(size[1])))
        )
        self.background = QWidget()
        self.background.setObjectName("desktopBackground")
        self.stack = QStackedWidget()
        self.launch_page, self.accounts_page = LaunchPage(self), AccountsPage(self)
        self.playtime_page, self.addons_page = PlaytimePage(self), AddonsPage(self)
        self.settings_page, self.help_page = SettingsPage(self), HelpPage(self)
        for page in (
            self.launch_page,
            self.accounts_page,
            self.playtime_page,
            self.addons_page,
            self.settings_page,
            self.help_page,
        ):
            self.stack.addWidget(page)
        self.build_desktop()
        self.fade_effect = QGraphicsOpacityEffect(self.stack)
        self.stack.setGraphicsEffect(self.fade_effect)
        self.fade_effect.setOpacity(1)
        self.fade = QPropertyAnimation(self.fade_effect, b"opacity", self)
        self.fade.setDuration(120)
        self.fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.apply_theme()
        self.navigate(tuple(STARTUP_PAGES).index(get(store, "launcher_startup_page")))
        for i in range(6):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda index=i: self.navigate(index))
        QShortcut(QKeySequence("F1"), self, activated=lambda: self.open_help(""))
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.lock_vault)
        QShortcut(QKeySequence("Ctrl+Q"), self, activated=self.quit_app)
        self.in_tray = False
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip("Wiz Q Launcher 6")
        menu = QMenu(self)
        menu.addAction("Öffnen", self.reveal)
        menu.addAction("Auswahl starten", self.launch_page.launch_selected)
        menu.addAction("Tresor sperren", self.lock_vault)
        menu.addSeparator()
        menu.addAction("Beenden", self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.reveal() if reason == QSystemTrayIcon.ActivationReason.Trigger else None
        )
        self.hotkeys = None
        self.apply_settings(
            {
                "launcher_tray_icon",
                "launcher_keep_above",
                "show_navigation_tree",
                "show_launcher_toolbar",
                "show_account_details",
                "global_launch_shortcut",
                "global_clip_shortcut",
            }
        )
        from integrations.discord_presence import DEFAULT_CLIENT_ID, DiscordRichPresence

        self.rpc = DiscordRichPresence(DEFAULT_CLIENT_ID)
        self.heartbeat = QTimer(self)
        self.heartbeat.setInterval(10000)
        self.heartbeat.timeout.connect(self.poll)
        self.heartbeat.start()
        self.maintenance = QTimer(self)
        self.maintenance.setInterval(30000)
        self.maintenance.timeout.connect(self.maintain)
        self.maintenance.start()
        QApplication.instance().installEventFilter(self)
        QTimer.singleShot(200, self.poll)
        self.addons_page.cloud.start()

    def show_at_startup(self):
        if get(self.store, "launcher_start_minimized") and self.store.get("tutorial_seen", False):
            self.showMinimized()
        else:
            self.show()

    def apply_theme(self):
        themes = BUILTINS if self.safe_mode else catalog(self.paths.directory("themes"))
        ident = "obsidian" if self.safe_mode else get(self.store, "theme")
        self.theme = next((t for t in themes if t.id == ident), BUILTINS[0])
        selection = selection_colors(self.theme)
        palette = QApplication.palette()
        for role, color in (
            (QPalette.ColorRole.Window, self.theme.background),
            (QPalette.ColorRole.WindowText, self.theme.text),
            (QPalette.ColorRole.Base, self.theme.panel),
            (QPalette.ColorRole.AlternateBase, self.theme.background),
            (QPalette.ColorRole.Text, self.theme.text),
            (QPalette.ColorRole.Button, self.theme.elevated),
            (QPalette.ColorRole.Highlight, selection.background),
            (QPalette.ColorRole.HighlightedText, selection.foreground),
            (QPalette.ColorRole.ButtonText, self.theme.text),
            (QPalette.ColorRole.ToolTipBase, self.theme.elevated),
            (QPalette.ColorRole.ToolTipText, self.theme.text),
            (QPalette.ColorRole.Light, QColor(self.theme.elevated).lighter(135).name()),
            (QPalette.ColorRole.Midlight, self.theme.elevated),
            (QPalette.ColorRole.Dark, QColor(self.theme.elevated).darker(130).name()),
            (QPalette.ColorRole.Mid, self.theme.elevated),
        ):
            palette.setColor(role, QColor(color))
        QApplication.setPalette(palette)
        QApplication.instance().setStyleSheet(stylesheet(self.theme, get(self.store, "font_size")))
        motion = (
            get(self.store, "animations") and get(self.store, "performance") != "eco" and not self.safe_mode and self.theme.id != "mini"
        )
        if sys.platform == "win32":
            enabled = ctypes.c_int(1)
            ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
            motion = motion and bool(enabled.value)
        Button.motion = motion
        self.desktop_theme_changed()
        self.launch_page.refresh_selection_style()

    def addon_enabled(self, ident):
        return not self.safe_mode and self.store.get("addon:" + ident, True)

    def apply_settings(self, changed):
        if changed & THEME_SETTINGS:
            self.apply_theme()
        if "launcher_tray_icon" in changed:
            self.update_tray_visibility()
        if "launcher_keep_above" in changed:
            flag = Qt.WindowType.WindowStaysOnTopHint
            keep_above = get(self.store, "launcher_keep_above")
            with QSignalBlocker(self.mini_pin):
                self.mini_pin.setChecked(keep_above)
            if bool(self.windowFlags() & flag) != keep_above:
                visible, state = self.isVisible(), self.windowState()
                self.setWindowFlag(flag, keep_above)
                self.setWindowState(state)
                if visible:
                    self.show()
        for key, widget in (
            ("show_navigation_tree", self.navigation_tree),
            ("show_launcher_toolbar", self.toolbar),
            ("show_account_details", self.launch_page.details),
        ):
            if key in changed:
                visible = get(self.store, key)
                widget.setVisible(visible and not getattr(self, "_mini_mode", False))
                if key in self.actions:
                    self.actions[key].setChecked(visible)
        if "quicklaunch_default_count" in changed:
            self.launch_page.quicklaunch_count = get(self.store, "quicklaunch_default_count")
        if changed & {"global_launch_shortcut", "global_clip_shortcut"}:
            if self.hotkeys:
                self.hotkeys.close()
            self.hotkeys = Hotkeys(
                QApplication.instance(),
                self.launch_page.launch_selected if get(self.store, "global_launch_shortcut") else None,
                self.hotkey_clip if get(self.store, "global_clip_shortcut") else None,
            )

    def update_tray_visibility(self):
        self.tray.setVisible(
            QSystemTrayIcon.isSystemTrayAvailable()
            and (self.in_tray or get(self.store, "launcher_tray_icon"))
        )

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel):
            self.last_interaction = time.monotonic()
        return super().eventFilter(obj, event)

    def notice(self, text, transient=False):
        text = str(text)[:600]
        self.status.setText(text)
        self.status.setToolTip(text)
        if transient:
            QTimer.singleShot(
                3500,
                lambda: (
                    self.notice("Bereit · Daten lokal geschützt")
                    if self.status.text() == text
                    else None
                ),
            )

    def guard(self, fn):
        try:
            return fn()
        except Exception as exc:
            self.notice(
                str(exc)
                if isinstance(exc, (ValueError, RuntimeError))
                else f"{type(exc).__name__}: Aktion fehlgeschlagen. Daten bleiben erhalten."
            )

    def task(self, fn, done=None):
        task = Task(fn)
        self.run_task(task, done)
        return task

    def run_task(self, task, done=None, launch=False):
        # Keep the signal QObject on the GUI thread and release its Python
        # callback closures there once the QRunnable has finished.
        task.signals.setParent(self)
        self.tasks.add(task)
        if launch:
            self.launch_tasks.add(task)
        if done:
            task.signals.result.connect(done)
        task.signals.error.connect(self.notice)
        task.signals.done.connect(lambda: self.tasks.discard(task))
        if launch:
            task.signals.done.connect(lambda: self.launch_task_finished(task))
        task.signals.done.connect(task.signals.deleteLater)
        (self.launch_pool if launch else self.pool).start(task)

    def launch_task_finished(self, task):
        self.launch_tasks.discard(task)
        if self.quit_pending and not self.launch_tasks:
            QTimer.singleShot(0, self.quit_app)

    def refresh_accounts(self):
        self.accounts_page.refresh()
        self.launch_page.refresh_groups()
        self.refresh_navigation()
        self.playtime_page.refresh()

    def manage_launch_methods(self, parent=None):
        dialog = LaunchMethodsDialog(parent or self, self.store)
        dialog.exec()
        if dialog.changed:
            self.refresh_accounts()

    def ensure_unlocked(self):
        if self.vault.key is None and not unlock(self.vault, self):
            return False
        self.last_interaction = time.monotonic()
        return True

    def lock_vault(self):
        self.vault.lock()
        self.notice("Tresor gesperrt · Spiele und Spielzeiterfassung bleiben aktiv.")

    def ask_new_password(self, title="Masterpasswort ändern"):
        ok, password = password_dialog(self, title, confirm=True)
        return password if ok else None

    def open_help(self, text):
        self.navigate(5)
        self.help_page.open_topic(text)

    def tutorial(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Willkommen · deine erste Reise")
        dialog.resize(580, 400)
        layout = QVBoxLayout(dialog)
        title, body = label("", name="title"), label("")
        layout.addWidget(title)
        layout.addWidget(body, 1)
        steps = [
            (
                "1 · Dein Launcher",
                "Accounts und Einstellungen bleiben auf deinem PC. Die Baumansicht und die klickbare Pfadleiste öffnen alle Bereiche. F1 erklärt jede Funktion.",
            ),
            (
                "2 · Die passende Region",
                "Unter Einstellungen → Launcher & Regionen pro Region den Spielordner wählen. Er enthält Bin/WizardGraphicalClient.exe.",
            ),
            (
                "3 · Accounts organisieren",
                "Nickname, Username und Passwort im Account Management speichern. Gruppen und Drag & Drop helfen beim Sortieren.",
            ),
            (
                "4 · Gemeinsam starten und navigieren",
                "Accounts unter Alle Accounts ankreuzen. Die Pfadleiste öffnet Gruppen per Dropdown. Alt+Links und Alt+Rechts wechseln im Verlauf. Quicklaunch öffnet leere Instanzen über Datei.",
            ),
            (
                "5 · Dein Stil",
                "Addons enthält Stat Monitor, Clips and Record und den Theme Creator mit 20 Themes. Das Sparprofil reduziert Effekte auf älteren PCs.",
            ),
        ]
        current = [0]
        button = Button("Weiter", primary=True)

        def next_step():
            current[0] += 1
            if current[0] == len(steps):
                dialog.accept()
                return
            title.setText(steps[current[0]][0])
            body.setText(steps[current[0]][1])
            button.setText("Los geht’s" if current[0] == len(steps) - 1 else "Weiter")

        button.clicked.connect(next_step)
        title.setText(steps[0][0])
        body.setText(steps[0][1])
        layout.addLayout(row(Button("Später", dialog.reject), button))
        dialog.exec()
        self.store.set("tutorial_seen", True)

    def launch_accounts(self, accounts, region=None, language=None, *, steam=False):
        if self.addons_page.cloud.busy or self.quit_pending:
            self.notice("Nach dem Cloud-Abgleich kannst du neue Spielinstanzen starten.")
            return
        if self.updating:
            self.notice("Ein Update wird vorbereitet. Neue Spielstarts sind bis zum Neustart pausiert.")
            return
        self.launch_pool.setMaxThreadCount(get(self.store, "parallel_launches"))
        if len(self.launch_tasks) + len(accounts) > 32:
            self.notice("Maximal 32 Startaufträge gleichzeitig vormerken.")
            return
        self.notice(f"{len(accounts)} Startauftrag/Startaufträge in der Warteschlange …")
        for index, account in enumerate(accounts):
            code = account["region"] if account else region

            def start(
                a=account, c=code, lang=language, delay=get(self.store, "launch_delay") if index else 0, report=None
            ):
                if delay:
                    time.sleep(delay)
                return backend.launch(self.store, self.vault, c, a, language=lang, steam=steam, progress=report)

            task = Task(lambda: None)
            task.fn = lambda fn=start, signal=task.signals.stage: fn(report=signal.emit)
            task.signals.stage.connect(self.launch_progress)
            task.signals.error.connect(lambda _: self.launch_logger.error("Launch failed; see last stage"))
            self.run_task(task, self.instance_started, launch=True)

    def launch_progress(self, stage):
        self.launch_logger.info("%s", stage)
        self.notice(stage)

    def instance_started(self, result):
        minimize = (
            not self.quit_pending and get(self.store, "launcher_minimize_on_launch") and self.isVisible()
        )
        if get(self.store, "auto_playtime_tracking"):
            self.sessions.start(
                result["pid"], result["created"], result["hwnd"], result["region"], result["account_id"]
            )
        if result["steam"]:
            message = result["warning"] or f"Steam-Direktstart · {result['login_endpoint']} · Aktive Steam-Sitzung; Anmeldung im Spiel prüfen"
        else:
            message = result["warning"] or (
                "Client gestartet · Anmeldedaten eingegeben. Serveranmeldung im Spiel prüfen."
                if result["account_id"]
                else "Leere Instanz gestartet"
            )
        method = result.get("launch_method_name")
        prefix = f"{method} · " if method else ""
        self.notice(f"{prefix}{message} · {result['exe']}")
        self.guard(lambda: self.window_manager.apply_saved(result))
        self.addons_page.emit_event("session.started", {"region": result["region"], "pid": result["pid"]})
        self.webhook("start", result["account_id"])
        self.poll()
        if minimize and not result["warning"]:
            self.showMinimized()

    def poll(self):
        if self.poll_pending or self.shutting_down or self.quit_pending:
            return
        self.poll_pending = True

        def collect():
            ended = self.sessions.heartbeat(backend.alive)
            return backend.instances(), ended

        def done(result):
            self.found, ended = result
            for state in ended:
                self.webhook("end", state["account_id"], state["seconds"])
                self.addons_page.emit_event(
                    "session.ended", {"region": state["region"], "seconds": state["seconds"]}
                )
            visible = (
                self.found
                if get(self.store, "track_without_autologin")
                else [i for i in self.found if (i["pid"], i["created"]) in self.sessions.live]
            )
            self.launch_page.refresh_running(visible)
            if self.stack.currentIndex() == 2:
                self.playtime_page.refresh()
            self.update_discord()

        task = self.task(collect, done)
        task.signals.done.connect(lambda: setattr(self, "poll_pending", False))

    def update_discord(self):
        if self.rpc_pending:
            return
        self.rpc_pending = True
        account = next(
            (
                a
                for a in self.store.accounts()
                if any(s["account_id"] == a["id"] for s in self.sessions.live.values())
            ),
            None,
        )
        values = dict(
            total_24h_seconds=self.sessions.activity_24h(),
            selected_account_name=account["nickname"]
            if account and get(self.store, "discord_show_nickname")
            else None,
            selected_session_seconds=max((s["seconds"] for s in self.sessions.live.values()), default=0),
            active_sessions_count=len(self.found),
            region=account["region"] if account else get(self.store, "current_region"),
            total_account_playtime_seconds=account["total_seconds"] if account else 0,
        )

        def update():
            self.rpc.enabled = get(self.store, "discord_rich_presence")
            self.rpc.rpc_yield_to_game = get(self.store, "discord_rpc_yield_to_game")
            self.rpc.update_interval_seconds = get(self.store, "discord_rpc_update_interval")
            if self.rpc.enabled:
                self.rpc.update_presence(**values)
            elif self.rpc._connected:
                self.rpc.close()

        task = self.task(update)
        task.signals.done.connect(lambda: setattr(self, "rpc_pending", False))

    def webhook(self, event, account_id, seconds=0):
        if (
            not get(self.store, "discord_notifications")
            or not get(self.store, "discord_session_" + event)
            or self.vault.key is None
        ):
            return
        secret = self.store.get("discord_webhook", meta=True)
        account = next((a for a in self.store.accounts() if a["id"] == account_id), None)
        if not secret or not account:
            return
        try:
            url = self.vault.decrypt(secret, "discord-webhook")
        except Exception:
            return
        from integrations.discord_integration import DiscordIntegration

        discord = DiscordIntegration(url)
        if event == "start":
            discord.send_custom_message(
                "Wizard101 · Sitzung gestartet", account["nickname"] + " · " + account["region"].upper()
            )
        else:
            discord.send_session_ended(account["nickname"], seconds / 60)

    def maintain(self):
        if time.monotonic() - self.last_backup >= get(self.store, "backup_interval") * 60:
            self.last_backup = time.monotonic()
            self.backup()
        minutes = get(self.store, "lock_minutes")
        if (
            minutes
            and self.vault.key is not None
            and time.monotonic() - self.last_interaction >= minutes * 60
        ):
            self.lock_vault()

    def backup(self):
        return self.task(
            lambda: self.store.backup(self.paths.directory("backups"), get(self.store, "backup_keep")),
            lambda _: self.notice("Sicherung erstellt und geprüft.", transient=True),
        )

    def arrange_windows(self):
        self.open_window_editor()

    def open_window_editor(self, account=None, instance=None):
        from .window_dialog import WindowDialog

        self.guard(lambda: WindowDialog(self, account=account, instance=instance).exec())

    def window_entries(self):
        result = []
        for instance in self.found:
            state = self.sessions.live.get((instance["pid"], instance["created"]), {})
            result.append(
                {
                    "instance": instance,
                    "account_id": state.get("account_id") or self.window_manager.account_for(instance),
                }
            )
        return result

    def save_layout(self):
        def save():
            count = self.window_manager.save_accounts(self.window_entries())
            self.notice(f"Fensterposition, Größe und Modus für {count} zugeordnete Accounts gespeichert.")

        self.guard(save)

    def hotkey_clip(self):
        if self.addon_enabled("clips-record"):
            self.addons_page.capture.save_clip()

    def request_restore(self, path):
        if self.addons_page.cloud.busy or self.quit_pending:
            self.notice("Nach dem Cloud-Abgleich kannst du die Sicherung wiederherstellen.")
            return

        def request():
            check_database(path, full=True)
            if (
                QMessageBox.question(
                    self,
                    "Sicherung wiederherstellen",
                    "Launcher schließen und Sicherung verwenden? Aktuelle Daten bleiben als Recovery-Kopie erhalten. Änderungen seit der Sicherung fehlen danach.",
                )
                == QMessageBox.StandardButton.Yes
            ):
                self.restore_path = path
                self.quit_app()

        self.guard(request)

    def request_new_local_profile(self):
        if self.updating or self.quit_pending or self.restore_path is not None:
            self.notice("Warte, bis der Launcher den laufenden Vorgang abgeschlossen hat.")
        elif confirm_new_local_profile(self, self.paths):
            self.restart_with_new_profile = True
            self.quit_app()

    def reveal(self):
        if self.quit_pending:
            return
        self.in_tray = False
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()
        self.update_tray_visibility()

    def quit_app(self):
        self.force_quit = True
        self.close()

    def closeEvent(self, event):
        cloud = self.addons_page.cloud
        if not (self.force_quit or self.updating or self.quit_pending or self.shutting_down):
            action = get(self.store, "launcher_close_action")
            if action != "quit":
                event.ignore()
                if action == "tray" and QSystemTrayIcon.isSystemTrayAvailable():
                    self.in_tray = True
                    self.update_tray_visibility()
                    self.hide()
                else:
                    self.showMinimized()
                return
        if self.launch_tasks or cloud.busy or cloud.flush_on_exit():
            self.quit_pending = True
            self.notice("Der Launcher beendet sich nach Abschluss der laufenden Vorgänge …")
            self.setEnabled(False)
            event.ignore()
        else:
            event.accept()
            QApplication.instance().quit()

    def shutdown(self):
        self.shutting_down = True
        QApplication.instance().removeEventFilter(self)
        self.heartbeat.stop()
        self.maintenance.stop()
        self.hotkeys.close()
        self.addons_page.shutdown()
        self.pool.waitForDone()
        self.launch_pool.waitForDone()
        self.rpc.close()
        self.sessions.stop()
        size = self.normalGeometry().size()
        if size.isValid():
            self.store.set("mini_window_size" if getattr(self, "_mini_mode", False) else "window_size", [size.width(), size.height()])
        if get(self.store, "show_navigation_tree") and not getattr(self, "_mini_mode", False):
            self.store.set("desktop_split", self.desktop_split.sizes())
        self.store.set("launch_split", self.launch_page.splitter.sizes())
        self.tray.hide()


def startup_profile(paths, exe_dir, *, allow_new_profile=True):
    fresh_from = paths if allow_new_profile and not paths.is_new_default else None

    def setup_password():
        return password_dialog(
            None, "Lokalen Tresor einrichten", confirm=True, windows_option=True, fresh_from=fresh_from
        )

    first_install = not paths.database.exists()
    if first_install:
        ok, password = setup_password()
        if not ok:
            return None, None
    store = Store(paths.database)
    try:
        vault = Vault(store)
        if not vault.initialized:
            if not first_install:
                ok, password = setup_password()
            if not ok:
                store.close()
                return None, None
            vault.initialize(password)
        elif not unlock(vault, fresh_from=fresh_from):
            store.close()
            return None, None
        if not store.get("migration_checked", False, meta=True):
            sources = [] if paths.is_new_default else legacy_sources(paths.root, exe_dir)
            if sources:
                source = sources[0]
                if len(sources) > 1:
                    choice, ok = QInputDialog.getItem(
                        None,
                        "Altprofil wählen",
                        "Welches alte Profil übernehmen?",
                        list(map(str, sources)),
                        0,
                        False,
                    )
                    if not ok:
                        store.close()
                        return None, None
                    source = Path(choice)
                password = None
                while True:
                    try:
                        report = migrate(store, vault, source, password)
                        QMessageBox.information(
                            None,
                            "Übernahme abgeschlossen",
                            f"{report['accounts']} Accounts und alle {report['seconds']:.0f} gespeicherten Spielzeitsekunden übernommen. Quelldateien bleiben unverändert.",
                        )
                        break
                    except (PermissionError, InvalidToken):
                        ok, password = password_dialog(
                            None, "Bisheriges Masterpasswort für die Übernahme", fresh_from=fresh_from
                        )
                        if not ok:
                            store.close()
                            return None, None
            store.set("migration_checked", True, meta=True)
        return store, vault
    except BaseException:
        store.close()
        raise


def choose_startup_backup(paths):
    backups = []
    for candidate in sorted(paths.directory("backups").glob("profile-*.sqlite3"), reverse=True):
        try:
            check_database(candidate, full=True)
            backups.append(candidate)
        except (OSError, sqlite3.DatabaseError, ProfileError):
            pass
    if not backups:
        raise ProfileError(
            "Profil beschädigt, keine geprüfte Sicherung vorhanden. Original bleibt erhalten. Eine .sqlite3-Sicherung im backups-Ordner ablegen und erneut starten."
        )
    choice, ok = QInputDialog.getItem(
        None,
        "Profil wiederherstellen",
        "Original bleibt erhalten. Geprüfte Sicherung wählen:",
        [p.name for p in backups],
        0,
        False,
    )
    return next(p for p in backups if p.name == choice) if ok else None


def restart_launcher(*arguments):
    command = [sys.executable]
    if getattr(sys, "frozen", False):
        subprocess.Popen([*command, *arguments], env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    else:
        command.append(str(Path(__file__).resolve().parent.parent / "main.py"))
        subprocess.Popen([*command, *arguments])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Wiz Q Launcher 6")
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--safe-mode", action="store_true")
    parser.add_argument("--update-job", type=Path)
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--new-local-profile", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.smoke_test and args.profile is None:
        parser.error("Smoke tests require an explicit disposable profile.")
    if args.new_local_profile and (args.profile or args.update_job or args.smoke_test):
        parser.error("Das neue Standardprofil erhält seinen eigenen Profilordner.")
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("WizQLauncher")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    app.setWindowIcon(app_icon())
    app.setStyleSheet(stylesheet(BUILTINS[0]))
    lock, store, window = None, None, None
    try:
        paths = Paths(args.profile.resolve()) if args.profile else Paths.default()
        # The updater's snapshot and health receipt belong to the original launch request.
        update_profile = paths.root
        new_profile = args.new_local_profile
        if not new_profile:
            exe_dir = (
                Path(sys.executable).parent
                if getattr(sys, "frozen", False)
                else Path(__file__).resolve().parent.parent
            )
            lock = ProfileLock(paths.root)
            try:
                try:
                    store, vault = startup_profile(paths, exe_dir, allow_new_profile=not args.smoke_test)
                except (sqlite3.DatabaseError, ProfileError):
                    backup = choose_startup_backup(paths)
                    if backup is None:
                        return 1
                    restore_backup(backup, paths.database)
                    store, vault = startup_profile(paths, exe_dir, allow_new_profile=not args.smoke_test)
            except NewLocalProfileRequested:
                lock.close()
                lock = None
                new_profile = True
        if new_profile:
            new_profile_destination()
            ok, password = password_dialog(
                None, f"Tresor für {NEW_LOCAL_FOLDER} einrichten", confirm=True, windows_option=True
            )
            if not ok:
                return 0
            paths = create_new_local_profile(password)
            lock = ProfileLock(paths.root)
            store = Store(paths.database)
            vault = Vault(store)
            vault.unlock(password)
            del password
        if store is None:
            return 0
        paths.prepare()
        window = Window(paths, store, vault, args.safe_mode)
        window.show_at_startup()
        store.set("last_successful_version", __version__, meta=True)
        if not store.get("tutorial_seen", False):
            QTimer.singleShot(300, window.tutorial)
        if args.update_job:
            QTimer.singleShot(
                500, lambda: window.guard(lambda: updates.confirm_start(args.update_job, update_profile))
            )
        if get(store, "check_for_updates"):
            QTimer.singleShot(3000, window.settings_page.check_update)
        if args.smoke_test:
            QTimer.singleShot(1500, window.quit_app)
        result = app.exec()
        window.shutdown()
        store.backup(paths.directory("backups"), get(store, "backup_keep"))
        store.close()
        store = None
        if window.restore_path:
            restore_backup(window.restore_path, paths.database)
            lock.close()
            restart_launcher("--profile", str(paths.root))
        elif window.restart_with_new_profile:
            lock.close()
            restart_launcher("--new-local-profile")
        return result
    except Exception as exc:
        QMessageBox.critical(
            None,
            "Launcher konnte nicht starten",
            str(exc)
            if isinstance(exc, (ValueError, RuntimeError))
            else f"{type(exc).__name__}: Start angehalten. Vorhandene Daten wurden nicht zurückgesetzt.",
        )
        return 1
    finally:
        if store:
            store.close()
        if lock:
            lock.close()
