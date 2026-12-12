from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from . import backend, updates
from .cloud import META
from .cloud_profile import CHECKPOINT
from .game_install import detect_installs
from .paths import NEW_LOCAL_FOLDER
from .settings import GAME_LANGUAGES, REGIONS, SETTING_CHOICES, SETTINGS, get, set_value
from .storage import Store
from .themes import catalog
from .vault import Vault
from .widgets import Button, Combo, Task, label, panel, row


class SettingsPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.addWidget(label("Einstellungen", name="title"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Einstellung finden …")
        layout.addWidget(self.search)
        split = QSplitter()
        self.categories = QListWidget()
        self.sections = [*dict.fromkeys(s.section for s in SETTINGS), "Debug"]
        self.categories.addItems(self.sections)
        self.categories.setMaximumWidth(230)
        split.addWidget(self.categories)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("settingsBody")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(10, 0, 10, 10)
        self.body.setSpacing(12)
        self.rows, self.controls = [], {}
        self.extra("Launcher & Regionen", self.install_actions(), "Spielordner Installationen suchen Spiel aktualisieren")
        method_card, method_layout = panel()
        method_layout.addWidget(label("Startmethoden", name="metric"))
        method_layout.addWidget(label("Clientdatei und Serverprofil für die Account-Auswahl hinterlegen.", muted=True))
        method_layout.addWidget(Button("Startmethoden verwalten …", lambda: window.manage_launch_methods()))
        self.extra("Launcher & Regionen", method_card, "Startmethoden verwalten Clientdatei Serverprofil Steam EU NA")
        for spec in SETTINGS:
            if spec.hidden:
                continue
            card = QFrame()
            card.setObjectName("settingRow")
            content = QFormLayout(card)
            content.setContentsMargins(5, 9, 5, 9)
            content.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            content.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            heading = label(spec.title)
            heading.setMinimumWidth(150)
            heading.setMaximumWidth(210)
            value = get(window.store, spec.key)
            if spec.key == "theme":
                control = Combo()
                for theme in catalog(window.paths.directory("themes")):
                    control.addItem(theme.name, theme.id)
                control.setCurrentIndex(max(0, control.findData(value)))
                control.currentIndexChanged.connect(
                    lambda _, k=spec.key, c=control: self.save(k, c.currentData())
                )
            elif spec.choices:
                control = Combo()
                titles = (
                    GAME_LANGUAGES
                    if spec.key.startswith("region_language_")
                    else SETTING_CHOICES.get(spec.key, {})
                )
                if spec.key in ("window_layout", "window_mode"):
                    from .windowing import LAYOUTS, MODES

                    titles = LAYOUTS if spec.key == "window_layout" else MODES
                for choice in spec.choices:
                    control.addItem(titles.get(choice, str(choice)), choice)
                control.setCurrentIndex(max(0, control.findData(value)))
                control.currentIndexChanged.connect(
                    lambda _, k=spec.key, c=control: self.save(k, c.currentData())
                )
            elif isinstance(spec.default, bool):
                control = QCheckBox("Aktiviert")
                control.setChecked(value)
                control.toggled.connect(lambda val, k=spec.key: self.save(k, val))
            elif isinstance(spec.default, int):
                control = QSpinBox()
                control.setRange(spec.low, spec.high)
                control.setValue(value)
                control.valueChanged.connect(lambda val, k=spec.key: self.save(k, val))
            else:
                control = QLineEdit(str(value))
                control.editingFinished.connect(lambda k=spec.key, c=control: self.save(k, c.text()))
            control.setAccessibleName(spec.title)
            control.setToolTip(spec.help)
            self.controls[spec.key] = control
            help_button = Button("?", lambda _, k=spec.title: window.open_help(k))
            help_button.setMaximumWidth(30)
            help_button.setAccessibleName("Hilfe: " + spec.title)
            actions = row(control, help_button)
            if spec.key.startswith("region_install_") or spec.key == "ffmpeg_path":
                actions.addWidget(
                    Button("Auswählen …", lambda _, k=spec.key, c=control: self.pick_path(k, c))
                )
            content.addRow(heading, actions)
            content.addRow("", label(spec.help, muted=True))
            self.body.addWidget(card)
            self.rows.append((spec.section, spec.title + " " + spec.help + " " + spec.key, card))
        advanced, advanced_layout = panel()
        advanced_layout.addWidget(label("Weitere Funktionen", name="metric"))
        for title, index in (("Account- und Gruppenverwaltung", 1), ("Spielzeit", 2), ("Add-ons", 3), ("Hilfe", 5)):
            advanced_layout.addWidget(Button(title, lambda _, i=index: window.navigate(i)))
        self.extra("Allgemein", advanced, "Account Gruppen Spielzeit Addons Hilfe")
        window_card, window_layout = panel()
        window_layout.addWidget(label("Spielfenster", name="metric"))
        window_layout.addWidget(Button("Fenster anordnen und bearbeiten …", window.arrange_windows))
        self.extra("Fenster & Shortcuts", window_card)
        self.extra("Sicherheit", self.security_actions())
        self.extra("Speicher & Sicherungen", self.backup_actions())
        self.extra("Discord", self.discord_actions())
        self.extra("Updates", self.update_actions())
        self.extra("Debug", self.debug_actions(), "Neues Standardprofil Debug Profilordner F6")
        self.body.addStretch()
        scroll.setWidget(body)
        split.addWidget(scroll)
        split.setStretchFactor(1, 1)
        layout.addWidget(split, 1)
        self.categories.currentTextChanged.connect(self.filter)
        self.search.textChanged.connect(self.filter)
        self.categories.setCurrentRow(0)
        self.update_info = None
        self.update_path = None

    def extra(self, section, card, search=""):
        self.rows.append((section, search or section, card))
        self.body.addWidget(card)

    def debug_actions(self):
        card, layout = panel()
        layout.addWidget(label("Startdiagnose", name="metric"))
        layout.addWidget(Button("Logordner öffnen", lambda: __import__("os").startfile(str(self.window.paths.directory("logs")))))
        layout.addWidget(label("launch.log enthält Startphasen und Prozess-IDs; maximal fünf rotierende Dateien, keine Zugangsdaten.", muted=True))
        layout.addWidget(label("Achtung · Neues Standardprofil", name="metric"))
        layout.addWidget(label(f"Aktuelles Profil · {self.window.paths.root}", muted=True))
        layout.addWidget(
            label(
                f"Richtet unter %LOCALAPPDATA%\\{NEW_LOCAL_FOLDER} ein leeres Profil ein. "
                "Du richtest den Tresor neu ein. Deine bisherigen Accounts, Einstellungen und Spielzeiten findest du im bisherigen Profil.",
                muted=True,
            )
        )
        button = Button("Neues Standardprofil einrichten …", self.window.request_new_local_profile)
        if self.window.paths.is_new_default:
            button.setEnabled(False)
            button.setText("Neues Standardprofil ist aktiv")
        layout.addWidget(button)
        return card

    def filter(self, *_):
        query = self.search.text().casefold()
        section = self.categories.currentItem().text() if self.categories.currentItem() else "Allgemein"
        for category, text, card in self.rows:
            card.setVisible(query in text.casefold() if query else category == section)

    def save(self, key, value):
        try:
            set_value(self.window.store, key, value)
        except Exception as exc:
            self.window.notice("Nicht gespeichert: " + str(exc))
            return False
        self.window.apply_settings({key})
        if key in ("show_navigation_tree", "show_launcher_toolbar"):
            with QSignalBlocker(self.controls[key]):
                self.controls[key].setChecked(value)
        self.window.notice("Gespeichert", transient=True)
        return True

    def refresh_window_settings(self):
        for key in ("window_layout", "window_mode", "window_gap", "window_margin"):
            control = self.controls[key]
            value = get(self.window.store, key)
            with QSignalBlocker(control):
                if isinstance(control, QSpinBox):
                    control.setValue(value)
                else:
                    control.setCurrentIndex(max(0, control.findData(value)))

    def refresh_cloud_settings(self, changed, themes):
        if "settings/close_to_tray" in changed:
            changed = changed | {"settings/launcher_close_action"}
        for key, control in self.controls.items():
            if "settings/" + key not in changed and not (key == "theme" and themes):
                continue
            value = get(self.window.store, key)
            with QSignalBlocker(control):
                if key == "theme":
                    control.clear()
                    for theme in catalog(self.window.paths.directory("themes")):
                        control.addItem(theme.name, theme.id)
                    control.setCurrentIndex(max(0, control.findData(value)))
                elif isinstance(control, QSpinBox):
                    control.setValue(value)
                elif isinstance(control, QCheckBox):
                    control.setChecked(value)
                elif isinstance(control, QLineEdit) and not (control.hasFocus() and control.isModified()):
                    control.setText(value)
                elif isinstance(control, Combo):
                    control.setCurrentIndex(max(0, control.findData(value)))

    def pick_path(self, key, control):
        path = (
            QFileDialog.getOpenFileName(self, "FFmpeg auswählen", "", "Programm (*.exe)")[0]
            if key == "ffmpeg_path"
            else QFileDialog.getExistingDirectory(self, "Spielordner auswählen")
        )
        if path:
            path = str(Path(path))
            if self.save(key, path):
                control.setText(path)

    def install_actions(self):
        card, layout = panel()
        layout.addWidget(label("Wizard101-Installation", name="metric"))
        layout.addWidget(
            label(
                "Wähle eine Region und die gewünschte Installation. Meldet Wizard101 einen veralteten Client, "
                "öffnet Spiel aktualisieren den offiziellen Assistenten aus dem gespeicherten Spielordner.",
                muted=True,
            )
        )
        regions = Combo()
        regions.setAccessibleName("Serverregion für Installation und Spielupdate")
        for code, name in REGIONS.items():
            regions.addItem(f"{code.upper()} · {name}", code)
        layout.addLayout(
            row(
                regions,
                Button("Installationen suchen …", lambda: self.detect(regions.currentData())),
                Button("Spiel aktualisieren", lambda: self.patch_game(regions.currentData())),
            )
        )
        return card

    def detect(self, region):
        def done(found):
            if not found:
                self.window.notice(
                    f"Kein Spielordner gefunden. Öffne Auswählen … bei {region.upper()} · Spielordner."
                )
                return
            options = list(map(str, found))
            chosen, ok = QInputDialog.getItem(
                self,
                "Wizard101-Installation wählen",
                f"Spielordner für {region.upper()}",
                ["Spielordner auswählen …", *options],
                0,
                False,
            )
            if ok and chosen in options:
                key = "region_install_" + region
                if self.save(key, chosen):
                    self.controls[key].setText(chosen)
                    self.window.notice(f"{region.upper()} · Spielordner gewählt · {chosen}")
            else:
                self.window.notice("Spielordnersuche abgeschlossen.")

        self.window.notice("Suche Wizard101 in der Windows-Registrierung und auf lokalen Laufwerken …")
        self.window.task(detect_installs, done)

    def patch_game(self, region):
        self.window.task(
            lambda: backend.open_game_patcher(self.window.store, region),
            lambda path: self.window.notice(f"{region.upper()} · Wizard101-Assistent gestartet · {path}"),
        )

    def security_actions(self):
        card, layout = panel()
        layout.addWidget(label("Tresorschutz", name="metric"))
        layout.addWidget(
            label(
                "Windows-Schutz für diesen Benutzer oder echtes Masterpasswort. Ein Wechsel erhält die Zugangsdaten.",
                muted=True,
            )
        )
        layout.addLayout(
            row(
                Button("Masterpasswort setzen/ändern", self.change_password),
                Button("Windows-Schutz verwenden", self.use_windows),
                Button("Jetzt sperren", self.window.lock_vault),
            )
        )
        return card

    def change_password(self):
        if not self.window.ensure_unlocked():
            return
        password = self.window.ask_new_password()
        if password is not None:
            self.window.guard(lambda: self.window.vault.change_protection(password))

    def use_windows(self):
        if self.window.ensure_unlocked():
            self.window.guard(lambda: self.window.vault.change_protection())

    def backup_actions(self):
        card, layout = panel()
        layout.addWidget(label("Sicherung & Umzug", name="metric"))
        layout.addWidget(
            label(
                "Normale Sicherungen bewahren deinen Schutzmodus. Ein Export mit Transportpasswort kann auf einem anderen PC entsperrt werden.",
                muted=True,
            )
        )
        layout.addLayout(
            row(
                Button("Jetzt sichern", self.window.backup),
                Button("Sicherung wiederherstellen", self.restore),
                Button("Geschützt exportieren", self.export_profile),
            )
        )
        layout.addWidget(
            Button(
                "Profilordner öffnen",
                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.window.paths.root))),
            )
        )
        return card

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Sicherung wählen",
            str(self.window.paths.directory("backups")),
            "Launcher-Sicherung (*.sqlite3)",
        )
        if path:
            self.window.request_restore(Path(path))

    def export_profile(self):
        if not self.window.ensure_unlocked():
            return
        password = self.window.ask_new_password("Transportpasswort für Export")
        if password is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Geschützter Export", "WizQ-Profil.sqlite3", "Launcher-Sicherung (*.sqlite3)"
        )
        if not path:
            return
        key = self.window.vault.key

        def export():
            temp = Path(tempfile.mkdtemp(dir=self.window.paths.directory("cache"), prefix="export-"))
            try:
                copy = self.window.store.backup(temp)
                snapshot = Store(copy)
                try:
                    vault = Vault(snapshot)
                    vault.key = key
                    vault.change_protection(password)
                    with snapshot.transaction() as db:
                        db.execute("DELETE FROM meta WHERE key IN (?,?)", (META, CHECKPOINT))
                finally:
                    snapshot.close()
                staged = Path(path).with_suffix(".part")
                shutil.copy2(copy, staged)
                import os

                os.replace(staged, path)
                return path
            finally:
                shutil.rmtree(temp, ignore_errors=True)

        self.window.task(export, lambda _: self.window.notice("Geschütztes Profil exportiert."))

    def discord_actions(self):
        card, layout = panel()
        layout.addWidget(label("Webhook-URL", name="metric"))
        self.webhook = QLineEdit()
        self.webhook.setEchoMode(QLineEdit.EchoMode.Password)
        self.webhook.setPlaceholderText("Neue URL eingeben · vorhandene URL wird nicht angezeigt")
        layout.addWidget(self.webhook)
        layout.addLayout(
            row(
                Button("Verschlüsselt speichern", self.save_webhook),
                Button("Webhook entfernen", self.remove_webhook),
            )
        )
        return card

    def save_webhook(self):
        from urllib.parse import urlparse

        value = self.webhook.text()
        url = urlparse(value)
        if (
            url.scheme != "https"
            or url.netloc not in ("discord.com", "discordapp.com")
            or not url.path.startswith("/api/webhooks/")
        ):
            self.window.notice("Eine gültige HTTPS-Discord-Webhook-URL eingeben.")
            return
        if self.window.ensure_unlocked():
            self.window.store.set(
                "discord_webhook", self.window.vault.encrypt(value, "discord-webhook"), meta=True
            )
            self.webhook.clear()
            self.window.notice("Webhook verschlüsselt gespeichert.")

    def remove_webhook(self):
        self.window.store.set("discord_webhook", None, meta=True)
        self.window.notice("Webhook entfernt.")

    def update_actions(self):
        card, layout = panel()
        layout.addWidget(label("Launcher aktualisieren", name="metric"))
        layout.addWidget(
            label(
                "Prüft Größe und SHA256 anhand der GitHub-Release-API über HTTPS. Zusätzliche Herausgebersignatur ist in dieser Beta noch nicht eingerichtet.",
                muted=True,
            )
        )
        self.update_status = label("Noch keine Prüfung.")
        self.update_status.setTextFormat(
            __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.TextFormat.PlainText
        )
        layout.addWidget(self.update_status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.check_button = Button("Nach Updates suchen", self.check_update)
        self.download_button = Button("Herunterladen", self.download_update)
        self.download_button.setEnabled(False)
        self.apply_button = Button("Neustarten & anwenden", self.apply_update, primary=True)
        self.apply_button.setEnabled(False)
        layout.addLayout(row(self.check_button, self.download_button, self.apply_button))
        return card

    def check_update(self):
        self.check_button.setEnabled(False)
        self.update_status.setText("GitHub wird geprüft …")

        def done(info):
            self.update_info = info
            self.download_button.setEnabled(info is not None)
            self.update_status.setText(
                f"Version {info['version']} verfügbar.\n\n{info['notes'][:3000]}"
                if info
                else "Keine neuere Version im gewählten Kanal verfügbar."
            )

        task = self.window.task(lambda: updates.check(get(self.window.store, "update_channel")), done)
        task.signals.done.connect(lambda: self.check_button.setEnabled(True))

    def download_update(self):
        if not self.update_info:
            return
        info = dict(self.update_info)
        self.download_button.setEnabled(False)
        self.progress.show()
        self.progress.setValue(0)
        task = Task(
            lambda: updates.download(info, self.window.paths.directory("updates"), task.signals.progress.emit)
        )
        task.signals.progress.connect(self.progress.setValue)

        def done(path):
            self.update_path = path
            self.update_status.setText("Download vollständig und SHA256 geprüft. Bereit für den Neustart.")
            import sys

            self.apply_button.setEnabled(getattr(sys, "frozen", False) and sys.platform == "win32")

        self.window.run_task(task, done)

    def apply_update(self):
        if self.update_info and self.update_path:
            if self.window.addons_page.cloud.busy or self.window.quit_pending:
                self.window.notice("Nach dem Cloud-Abgleich kannst du das Update anwenden.")
                return
            if self.window.launch_tasks:
                self.window.notice(
                    "Zuerst die laufenden Spielstarts abschließen lassen, dann das Update anwenden."
                )
                return
            self.window.updating = True
            self.window.setEnabled(False)
            task = self.window.task(
                lambda: updates.prepare_apply(
                    self.window.paths, self.window.store, self.update_path, self.update_info
                ),
                lambda _: self.window.quit_app(),
            )

            def failed(_):
                self.window.updating = False
                self.window.setEnabled(True)

            task.signals.error.connect(failed)
