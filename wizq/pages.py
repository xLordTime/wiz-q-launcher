from __future__ import annotations

import csv
import sqlite3

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .launch_methods import LAUNCH_METHOD_PATH_PREFIX, MODE_NAMES, launch_methods
from .sessions import duration
from .settings import REGIONS, SETTING_CHOICES, SETTINGS, get, login_endpoint
from .widgets import Button, Combo, label, row

ROLE = Qt.ItemDataRole.UserRole


def page(title, subtitle):
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(10, 8, 10, 8)
    layout.setSpacing(16)
    layout.addWidget(label(title, name="title"))
    layout.addWidget(label(subtitle, muted=True))
    return widget, layout


class AccountDialog(QDialog):
    def __init__(self, window, account=None):
        super().__init__(window)
        self.window, self.account = window, account
        self.setWindowTitle("Account bearbeiten" if account else "Account hinzufügen")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.nick, self.user, self.password = QLineEdit(), QLineEdit(), QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.region, self.group = Combo(), Combo()
        self.method = Combo()
        self.method.setAccessibleName("Startmethode")
        self.method.setSizeAdjustPolicy(Combo.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.method.setMinimumContentsLength(16)
        manage = Button("Verwalten …", self.manage_methods)
        manage.setAccessibleName("Startmethoden verwalten")
        manage.setAutoDefault(False)
        method_row = row(self.method, manage)
        method_row.setStretch(0, 1)
        for code, name in REGIONS.items():
            self.region.addItem(f"{code.upper()} · {name}", code)
        self.group.addItem("Ohne Gruppe", None)
        for g in window.store.query("SELECT * FROM groups ORDER BY position"):
            self.group.addItem(g["name"], g["id"])
        self.default_region = account.get("default_region", account["region"]) if account else get(
            window.store, "current_region"
        )
        for title, control in (
            ("Nickname", self.nick),
            ("Startmethode", method_row),
            ("Username", self.user),
            ("Passwort", self.password),
            ("Region", self.region),
            ("Gruppe", self.group),
        ):
            form.addRow(title, control)
        layout.addLayout(form)
        self.visible_password = QCheckBox("Passwort kurz anzeigen")
        self.visible_password.toggled.connect(
            lambda on: self.password.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password
            )
        )
        layout.addWidget(self.visible_password)
        from PySide6.QtCore import QTimer

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(lambda: self.visible_password.setChecked(False))
        self.visible_password.toggled.connect(
            lambda on: self.hide_timer.start(10000) if on else self.hide_timer.stop()
        )
        self.login_help = label("", muted=True)
        layout.addWidget(self.login_help)
        self.error = label("", muted=True)
        layout.addWidget(self.error)
        layout.addLayout(
            row(Button("Abbrechen", self.reject), Button("Account speichern", self.save, primary=True))
        )
        selected = False
        if account:
            credentials = window.store.credentials(window.vault, account["id"])
            self.nick.setText(account["nickname"])
            self.user.setText(credentials["username"])
            self.password.setText(credentials["password"])
            self.group.setCurrentIndex(max(0, self.group.findData(account["group_id"])))
            selected = account.get("launch_method_id") or bool(account.get("steam"))
            layout.addWidget(
                Button(
                    "Fenster-Startvorgabe bearbeiten …", lambda: window.open_window_editor(account=account)
                )
            )
        self.method.currentIndexChanged.connect(self.update_login_method)
        self.region.currentIndexChanged.connect(self.remember_region)
        self.refresh_methods(selected)

    def manage_methods(self):
        selected = self.method.currentData()
        self.window.manage_launch_methods(self)
        self.refresh_methods(selected)

    def refresh_methods(self, selected):
        self.methods = launch_methods(self.window.store)
        with QSignalBlocker(self.method):
            self.method.clear()
            for steam, title in MODE_NAMES.items():
                self.method.addItem(title, steam)
            for method in sorted(self.methods.values(), key=lambda value: value.name.casefold()):
                self.method.addItem(f"{method.name} · {method.region.upper()}", method.id)
            if isinstance(selected, str) and selected not in self.methods:
                self.method.addItem("Startmethode fehlt", selected)
            self.method.setCurrentIndex(max(0, self.method.findData(selected)))
        self.update_login_method()

    def remember_region(self):
        self.default_region = self.region.currentData()

    def update_login_method(self):
        selected = self.method.currentData()
        method = self.methods.get(selected)
        region = method.region if method else self.default_region
        with QSignalBlocker(self.region):
            self.region.setCurrentIndex(self.region.findData(region))
        custom = isinstance(selected, str)
        self.region.setEnabled(not custom)
        steam = method.steam if method else selected is True
        for widget in (self.user, self.password, self.visible_password):
            widget.setEnabled(True)
        help_text = (
            "Username und Passwort können wie bei normalen Accounts verschlüsselt gespeichert werden. Steam nutzt die aktive Sitzung. Für die automatische Eingabe wähle nach dem Start im Instanzmenü „Anmeldedaten eingeben“, sobald die Anmeldemaske sichtbar ist."
            if steam
            else "Wiz Q speichert deine Zugangsdaten verschlüsselt und gibt sie beim Direktstart ein."
        )
        if method:
            store = self.window.store
            host, port = login_endpoint(store, region, steam=steam)
            path = store.get(LAUNCH_METHOD_PATH_PREFIX + method.id, "")
            help_text += f"\nLoginserver · {host}:{port}\n{path or 'Clientdatei über Verwalten … auswählen.'}"
        elif custom:
            help_text = "Diese Startmethode fehlt. Wähle eine andere oder öffne Verwalten …"
        self.login_help.setText(help_text)

    def save(self):
        method = self.method.currentData()
        try:
            self.window.store.save_account(
                self.window.vault,
                self.nick.text(),
                self.user.text(),
                self.password.text(),
                self.default_region,
                self.group.currentData(),
                self.account["id"] if self.account else None,
                steam=method if isinstance(method, bool) else None,
                launch_method_id=method if isinstance(method, str) else None,
            )
            self.password.clear()
            self.accept()
        except (ValueError, OSError, sqlite3.Error) as exc:
            self.error.setText(
                str(exc)
                if isinstance(exc, ValueError)
                else "Nicht gespeichert. Freien Speicher und Schreibrechte prüfen."
            )


class AccountTree(QTreeWidget):
    reordered = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderLabels(["Nickname / Gruppe", "Region", "Spielzeit", "Sitzungen"])
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

    def dropEvent(self, event):
        super().dropEvent(event)
        self.reordered.emit()


class AccountsPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.group_filter = "all"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.addWidget(label("Accounts verwalten", name="title"))
        layout.addWidget(
            label("Ordnen, gruppieren, gemeinsam starten. Zugangsdaten bleiben lokal.", muted=True)
        )
        self.search = QLineEdit()
        self.search.setPlaceholderText("Accounts nach Nickname oder Region finden …")
        layout.addWidget(self.search)
        self.tree = AccountTree()
        layout.addWidget(self.tree, 1)
        layout.addLayout(
            row(
                Button("＋ Account", self.add, primary=True),
                Button("＋ Gruppe", self.add_group),
                Button("Bearbeiten", self.edit),
                Button("★ Favorit", self.favorite),
                Button("Entfernen", self.remove),
            )
        )
        self.search.textChanged.connect(self.filter)
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit())
        self.tree.reordered.connect(self.reorder)
        self.refresh()

    def selected(self):
        ids = {i.data(0, ROLE) for i in self.tree.selectedItems() if i.data(0, ROLE + 1) == "account"}
        return [a for a in self.window.store.accounts() if a["id"] in ids]

    def refresh(self):
        self.tree.clear()
        groups = {None: QTreeWidgetItem(["Ohne Gruppe"])}
        for g in self.window.store.query("SELECT * FROM groups ORDER BY position"):
            groups[g["id"]] = QTreeWidgetItem([g["name"]])
        for ident, item in groups.items():
            item.setData(0, ROLE, ident)
            item.setData(0, ROLE + 1, "group")
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDropEnabled
            )
            self.tree.addTopLevelItem(item)
            item.setExpanded(True)
        for a in self.window.store.accounts():
            item = QTreeWidgetItem(
                [
                    ("★  " if a["favorite"] else "") + a["nickname"],
                    a["region"].upper(),
                    duration(a["total_seconds"]),
                    str(a["session_count"]),
                ]
            )
            item.setData(0, ROLE, a["id"])
            item.setData(0, ROLE + 1, "account")
            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDragEnabled
            )
            groups.get(a["group_id"], groups[None]).addChild(item)
        self.filter(self.search.text())

    def filter(self, text):
        text = text.casefold()
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            ident = group.data(0, ROLE)
            group.setHidden(
                self.group_filter != "all"
                and ident != (None if self.group_filter == "ungrouped" else self.group_filter)
            )
            for j in range(group.childCount()):
                item = group.child(j)
                item.setHidden(
                    text not in (item.text(0) + " " + item.text(1) + " " + group.text(0)).casefold()
                )

    def set_group_filter(self, group):
        self.group_filter = group
        self.filter(self.search.text())

    def add(self):
        if self.window.ensure_unlocked() and AccountDialog(self.window).exec():
            self.window.refresh_accounts()

    def edit(self):
        accounts = self.selected()
        if len(accounts) != 1:
            self.window.notice("Einen Account zum Bearbeiten auswählen.")
            return
        if self.window.ensure_unlocked() and AccountDialog(self.window, accounts[0]).exec():
            self.window.refresh_accounts()

    def add_group(self):
        name, ok = QInputDialog.getText(self, "Gruppe", "Gruppenname")
        if ok and name.strip():
            self.window.store.add_group(name)
            self.window.refresh_accounts()

    def favorite(self):
        with self.window.store.transaction() as db:
            for a in self.selected():
                db.execute("UPDATE accounts SET favorite=1-favorite WHERE id=?", (a["id"],))
        self.window.refresh_accounts()

    def remove(self):
        selected = self.selected()
        if selected:
            if (
                QMessageBox.question(
                    self,
                    "Accounts entfernen",
                    "Ausgewählte Accounts entfernen? Ihre bisherigen Sitzungen bleiben ohne Accountzuordnung erhalten.",
                )
                == QMessageBox.StandardButton.Yes
            ):
                with self.window.store.transaction():
                    for a in selected:
                        self.window.store.delete_account(a["id"])
        else:
            item = self.tree.currentItem()
            ident = item.data(0, ROLE) if item else None
            if (
                ident
                and QMessageBox.question(
                    self, "Gruppe entfernen", "Gruppe entfernen? Accounts bleiben ohne Gruppe erhalten."
                )
                == QMessageBox.StandardButton.Yes
            ):
                with self.window.store.transaction() as db:
                    db.execute("DELETE FROM groups WHERE id=?", (ident,))
        self.window.refresh_accounts()

    def reorder(self):
        try:
            with self.window.store.transaction():
                for i in range(self.tree.topLevelItemCount()):
                    group = self.tree.topLevelItem(i)
                    if group.data(0, ROLE + 1) != "group":
                        raise ValueError("Accounts bitte in eine Gruppe ziehen.")
                    ids = [group.child(j).data(0, ROLE) for j in range(group.childCount())]
                    self.window.store.reorder(ids, group.data(0, ROLE))
        except Exception:
            self.window.notice("Accounts bitte auf eine Gruppe oder innerhalb einer Gruppe ziehen.")
        self.window.refresh_accounts()


class PlaytimePage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.addWidget(label("Spielzeit", name="title"))
        self.summary = label("", name="metric")
        layout.addWidget(self.summary)
        layout.addWidget(
            label(
                "Client-Laufzeit einschließlich historischer Summen. Gleichzeitige Accounts zählen getrennt; 24h-Aktivität zählt Überschneidungen nur einmal.",
                muted=True,
            )
        )
        self.search = QLineEdit()
        self.search.setPlaceholderText("Nickname oder Region filtern …")
        layout.addWidget(self.search)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Account", "Region", "Gesamtzeit", "Sitzungen"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 2)
        layout.addWidget(label("Neue Sitzungen nach Tag", muted=True))
        self.days = QListWidget()
        layout.addWidget(self.days, 1)
        layout.addLayout(
            row(Button("Statistik als CSV exportieren", self.export), Button("Aktualisieren", self.refresh))
        )
        self.search.textChanged.connect(self.refresh)

    def refresh(self, *_):
        accounts = self.window.store.accounts()
        self.summary.setText(
            duration(sum(a["total_seconds"] for a in accounts))
            + " insgesamt   ·   "
            + duration(self.window.sessions.activity_24h())
            + " aktiv / 24h"
        )
        visible = [
            a
            for a in accounts
            if self.search.text().casefold() in (a["nickname"] + " " + a["region"]).casefold()
        ]
        self.table.setRowCount(len(visible))
        for index, a in enumerate(visible):
            for col, text in enumerate(
                (a["nickname"], a["region"].upper(), duration(a["total_seconds"]), str(a["session_count"]))
            ):
                self.table.setItem(index, col, QTableWidgetItem(text))
        self.days.clear()
        for r in self.window.store.query(
            "SELECT date(started,'unixepoch','localtime') day,SUM(elapsed) seconds,COUNT(*) count FROM sessions GROUP BY day ORDER BY day DESC LIMIT 60"
        ):
            self.days.addItem(f"{r['day']}    ·    {duration(r['seconds'])}    ·    {r['count']} Sitzungen")

    def export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Statistik exportieren", "WizQ-Spielzeit.csv", "CSV (*.csv)"
        )
        if path:

            def write():
                with open(path, "w", newline="", encoding="utf-8-sig") as handle:
                    writer = csv.writer(handle, delimiter=";")
                    writer.writerow(["Nickname", "Region", "Sekunden", "Sitzungen"])
                    for a in self.window.store.accounts():
                        # Avoid spreadsheet formula execution from account nicknames.
                        name = a["nickname"]
                        if name.startswith(("=", "+", "-", "@")):
                            name = "'" + name
                        writer.writerow([name, a["region"], a["total_seconds"], a["session_count"]])
                self.window.notice("Statistik exportiert.")

            self.window.guard(write)


ARTICLES = {
    "Navigation & Pfadleiste": "# Explorer-Navigation\n\nDie Pfadleiste ist interaktiv: **Mein Launcher** öffnet alle Accounts und hebt Such-/Regionsfilter auf. Jeder weitere Pfadteil öffnet seinen Bereich. Der kleine Pfeil am Pfadteil zeigt ein Menü mit Bereichen, Gruppen oder Unterseiten. Baumansicht und Pfadleiste bleiben synchron.\n\n**Beispiel:** Mein Launcher → Alle Accounts → Entdecker-Team. Ein Klick auf Alle Accounts zeigt wieder alle Gruppen. Gruppen werden anhand ihrer IDs gefiltert, auch wenn sie Accounts aus mehreren Regionen enthalten.\n\n**Zurück/Vorwärts:** Alt+Links / Alt+Rechts. **Eine Ebene höher:** Alt+Oben. **Startansicht:** Alt+Pos1. Ein Rechtsklick auf die Pfadleiste kopiert den sichtbaren Pfad.\n\nEine markierte Zeile zeigt die Accountdetails. Haken, fette Schrift und **Ausgewählt** in der Spalte **Startauswahl** bestätigen die Accounts für den Start. Der Startknopf nennt ihre Anzahl. Angekreuzte Accounts bleiben beim Filtern gemerkt. **Gestartet werden nur sichtbare, angekreuzte Accounts.** F5 startet diese Auswahl. Strg+N legt einen Account an, Strg+Umschalt+N öffnet Quicklaunch und Strg+S erstellt eine Sicherung.\n\nUnter Einstellungen → Darstellung stehen Aero Explorer, Graphit Werkbank, Arkaner Explorer sowie die bisherigen 20 Themes bereit. Fensteraufteilungen lassen sich an den Trennleisten ziehen und werden beim Beenden gespeichert.",
    "Schnellstart": "# Willkommen bei Wiz Q Launcher 6\n\n1. Unter **Einstellungen → Launcher & Regionen** den Spielordner je Region auswählen.\n2. Im **Account Management** einen Nickname, Username, Passwort und die passende Region speichern.\n3. Unter **Launch** die Accounts ankreuzen und **Auswahl starten** wählen.\n\nEine **leere Instanz** startet ohne gespeicherte Zugangsdaten. Nach Spielupdates kann Autologin vorübergehend nicht verfügbar sein. In diesem Fall bleibt die manuelle Anmeldung möglich.",
    "Mini": "# Mini-Oberfläche\n\nLaunch vereint Accountverwaltung und Startauswahl. Rechtsklick auf Tabellenköpfe erlaubt Spalten ein- und auszublenden; Spalten können verschoben und in der Breite geändert werden. Immer oben ist optional. Weitere Funktionen liegen unter Einstellungen → Allgemein. Startdiagnose: Einstellungen → Debug → Logordner.",
    "Accounts & Gruppen": "# Accounts und Gruppen\n\nDer Nickname ist dein frei änderbarer Anzeigename; der Username wird für die Anmeldung benötigt. Passwörter werden nicht gekürzt oder getrimmt. Gruppen organisieren Accounts, ohne Zugangsdaten zu duplizieren.\n\n**Beispiel:** Eine Gruppe ‚DE-Team‘ und eine Gruppe ‚US‘. Ziehe einen Account auf einen Gruppennamen oder innerhalb einer Gruppe an seine gewünschte Position. Sterne markieren Favoriten. Ein Startprofil speichert die Auswahl anhand stabiler Account-IDs.",
    "Steam-Accounts": (
        "# Steam-Direktstart\n\n"
        "Wähle beim Account **Startmethode → Steam-Direktstart**. Für eine leere Instanz öffne "
        "**Datei → Steam-Direktstart …** und wähle die Region und Spielsprache. Wiz Q öffnet den "
        "Spielclient direkt aus dem gespeicherten Spielordner der Region.\n\n"
        "Unter **Einstellungen → Launcher & Regionen** hat jede Region eine eigene **Steam-Loginadresse**. "
        "Wiz Q aktiviert das mitgelieferte regionale Steam-Patchprofil. Verwende die Loginadresse "
        "des gewünschten Servers, wenn dein Konto zu einer anderen Spielwelt gehört.\n\n"
        "Optional: unter Launcher & Regionen die automatische Steam-Eingabe mit Maskenprüfung aktivieren. Bei grafischen Loginmasken kann über das Instanzmenü eine leere Maske als lokale Referenz gespeichert werden. Nur ein exakter Bild-Fingerabdruck im Vordergrund wird akzeptiert. Bei unbekannter Maske keine Eingabe; die bestätigte Eingabe bleibt verfügbar.\n\n"
        "Username und Passwort sind optional und werden wie bei normalen Accounts verschlüsselt gespeichert. Steam nutzt die aktive Steam-Sitzung. Im Instanzmenü kann die Eingabe gespeicherter Daten nach Sichtprüfung der Anmeldemaske ausgelöst werden. "
        "Steam- und Website-Konten sind bei KingsIsle getrennt. Für Figuren eines reinen Steam-Kontos "
        "benötigst du weiterhin die Steam-Anmeldung. [Wizard101-FAQ](https://eu.wizard101.com/game/help-faq)"
    ),
    "Eigene Startmethoden": (
        "# Eigene Startmethoden\n\n"
        "Öffne **Einstellungen → Launcher & Regionen → Startmethoden verwalten …** und klicke auf **Neu …**. "
        "Vergib einen Namen, wähle das EU- oder NA-Serverprofil und suche die `WizardGraphicalClient.exe` "
        "der gewünschten Installation aus. Der Startmodus bestimmt, ob Wiz Q den normalen Autologin "
        "verwendet oder den Client mit der aktiven Steam-Sitzung öffnet.\n\n"
        "Wähle deine Methode unter **Account-Eigenschaften → Startmethode**. Du kannst sie mehreren Accounts "
        "zuweisen. Bei Cloud-Synchronisierung hinterlegst du die Clientdatei auf jedem PC einmal."
    ),
    "Regionen & Autologin": (
        "# Regionen und Autologin\n\n"
        "Unter **Einstellungen → Launcher & Regionen** die Region wählen und **Installationen suchen …** "
        "öffnen. Die Liste zeigt gefundene Spielordner auf lokalen Laufwerken. Bei einer verlegten Installation "
        "kannst du den Ordner über **Auswählen …** von Hand setzen. Das Pfadfeld akzeptiert den "
        "Installationsordner, den Bin-Ordner und den vollständigen Pfad zu WizardGraphicalClient.exe. "
        "Die Statuszeile nennt die verwendete EXE.\n\n"
        "Meldet Wizard101 **Der Client ist nicht mehr aktuell**, wähle für dieselbe Region **Spiel aktualisieren**. "
        "Der offizielle Assistent startet aus diesem Spielordner. Nach dem Patch den Assistenten schließen und "
        "erneut über Quicklaunch starten.\n\n"
        "**Spielsprache** pro Serverprofil unter Einstellungen → Launcher & Regionen wählen. Die Auswahl über "
        "der Accountliste oder im Quicklaunch-Dialog gilt für den nächsten Start. English (US) startet ohne -A. "
        "Für den deutschen Server startet -L login-de.eu.wizard101.com 12000 auf Englisch. Mit -A de startet "
        "derselbe Server auf Deutsch. Die Installation muss die Sprachdateien enthalten.\n\n"
        "**Autologin** gibt die Zugangsdaten im Fenster der gestarteten Instanz ein. Erhöhe die "
        "Initialisierungswartezeit, wenn der Anmeldebildschirm später erscheint. Bei input_failed prüfe, ob "
        "Spiel und Launcher mit denselben Windows-Berechtigungen laufen. Eine unterbrochene Eingabe endet mit "
        "einem Fehlercode. Ob die Serveranmeldung erfolgreich war, siehst du im Spielfenster."
    ),
    "Spielfenster anordnen": "# Fenster anordnen und eigene Größen\n\nUnter **Launch → Laufende Instanzen → Anordnen …**, **Extras → Spielfenster anordnen** oder **Einstellungen → Fenster & Shortcuts** öffnest du die Monitorvorschau. Die Haken wählen die betroffenen Clients; per Drag & Drop bestimmst du die Reihenfolge. Der erste Client ist das Hauptfenster. Eine Vorschau verändert keine Spielfenster. Erst **Anwenden** führt die Anordnung aus.\n\n**Layouts:** Automatisches Raster, 2×2, eigenes Raster mit Spalten/Zeilen, nebeneinander, untereinander, Hauptfenster links/rechts/oben, Kaskade und Monitor füllen. Der Hauptfensteranteil ist einstellbar. Alle Monitore verteilt Clients gleichmäßig; Taskleiste freilassen verwendet die Arbeitsfläche je Monitor. Abstände und Ränder werden in physischen Pixeln berechnet.\n\n**Eigene Fenster:** In der Vorschau ziehen und unten rechts skalieren oder X/Y/Breite/Höhe eingeben. Negative Koordinaten sind für Monitore links/oberhalb normal. Außenmaß enthält den Rahmen; Spielbereich bezeichnet die Fläche ohne Rahmen. Die Größenvorgaben umfassen unter anderem 960×540, 1280×720, 1920×1080, 2560×1440 und Ultrawide. Zentrieren und rahmenloses Füllen sind direkt verfügbar.\n\n**Rahmen und Vordergrund:** Vorhandenen Rahmen beibehalten, skalierbarer Fensterrahmen oder rahmenlos. Immer im Vordergrund ist unabhängig wählbar. Rahmenlose Fenster bearbeitest du über die Vorschau. Per Rechtsklick auf eine laufende Instanz kannst du außerdem minimieren, maximieren, wiederherstellen und den Rahmen wechseln.\n\n**Merken:** Fensterprofile speichern mehrere Fenster anhand der Account-IDs. Nicht verfügbare Accounts werden beim Laden ausgelassen. Account-Startvorgaben gelten beim nächsten Spielstart, auch wenn du sie vor dem Start über den Fenster-Button eines Accounts erstellst. Startvorgaben lassen sich getrennt entfernen. Bestehende Positionen werden übernommen; nach Entfernen eines Monitors werden unzugängliche Fenster zurückgeholt.\n\n**Wiederherstellen:** Letzte Änderung rückgängig oder Originalzustand wiederherstellen. Der Zustand wird vor der Änderung im lokalen Profil gesichert und bleibt nach einem Launcher-Neustart verfügbar, solange derselbe Spielprozess lebt. Wiederverwendete IDs und geschlossene Clients werden nicht verändert.\n\n**Spielgrafik:** Wizard101 im Fenstermodus verwenden. Die Maße steuern das Windows-Fenster; interne Grafikauflösung und Spielkamera stellst du im Spiel ein. Falls das Bild gestreckt wirkt oder Klicks versetzt reagieren, eine passende Spielauflösung wählen. Ein festes Raster-Seitenverhältnis bezieht sich auf die Außenmaße. Exklusives Vollbild oder ein weiteres Fensterwerkzeug kann Position und Rahmen erneut ändern.",
    "Spielzeit": "# Spielzeit verstehen\n\nGemessen wird die **Client-Laufzeit**, keine AFK- oder Charakterspielzeit. Zwei gleichzeitig laufende Accounts ergeben zwei Accountstunden pro realer Stunde. Die 24h-Aktivität vereint Überschneidungen.\n\nHistorische Summen werden genau einmal importiert. Eine nachträgliche Tageshistorie lässt sich daraus nicht rekonstruieren. Neue Tageswerte beziehen sich auf den Sitzungstag.\n\nAlle zehn Sekunden wird ein Zwischenstand gespeichert. Nach einem Absturz wird bis zum letzten gespeicherten Stand gezählt; die Zeit bis zum nächsten PC-Start zählt nicht. Lange Suspend-/Zeitlücken werden nicht pauschal gutgeschrieben. Nicht zugeordnete externe Clients kannst du im Launch-Tab einem Account zuweisen.",
    "Sicherheit & Sicherungen": "# Sicherheit und Wiederherstellung\n\nPasswörter und Webhook-URLs sind authentifiziert verschlüsselt. Ohne Masterpasswort schützt Windows den Profilschlüssel für dein Benutzerkonto. Für einen PC-Wechsel kannst du die Cloud-Synchronisierung oder einen passwortgeschützten Export nutzen. Ein vergessenes echtes Masterpasswort kann der Launcher nicht umgehen.\n\nEinstellungen werden in SQLite mit WAL und FULL-Synchronisation geschrieben. Regelmäßige Sicherungen werden vor Aktivierung geprüft. Eine lokale Kopie schützt nicht vor dem Verlust der ganzen Festplatte.\n\nBei beschädigter Datenbank bietet der Startdialog eine geprüfte Sicherung an. Die Originaldateien bleiben im Recovery-Ordner erhalten. Normale Sicherungen bewahren auch den bisherigen Schutzmodus. Der Export mit Transportpasswort lässt sich auf einem anderen PC öffnen.",
    "Updates": "# Updates\n\nDer Wechsel von 5.x darf eine neue EXE herunterladen. Die alten Daten im AppData-Profil bleiben erhalten und werden beim ersten Start übernommen. Der alte 5.5.1-Austauschfehler kann einen einmaligen manuellen Start nötig machen.\n\n6.0 wählt das richtige Produkt-Asset explizit und prüft Größe und SHA256 gegen die über HTTPS gelieferte GitHub-Release-Metadatei. Das ist **keine zusätzliche Herausgebersignatur**. Fehlt der Digest oder stimmt er nicht, erfolgt kein Austausch.\n\nVor dem Austausch gibt es einen Datensnapshot und eine vorige EXE. Ein Helper wartet auf das Ende des alten Prozesses. Startet die neue App nicht erfolgreich, wird nach ihrem Ende zurückgerollt. Eine noch laufende App wird wegen eines verzögerten Entsperrdialogs nicht abgewürgt.",
    "Addons": "# Addons\n\nStat Monitor, Clips and Record, Theme Creator und Cloud-Synchronisierung sind enthalten und einzeln abschaltbar. Aufnahme startet niemals automatisch. Deaktivierte Erweiterungen geben ihre Timer und Prozesse frei.\n\nEigene Erweiterungen liegen in **addons/<id>/addon.json** und werden erst nach bewusster Aktivierung ausgeführt. Ein eigener Prozess schützt gegen manche Abstürze. Fremder Python-Code läuft mit deinen Benutzerrechten. Installiere nur Code, dem du vertraust.\n\nDie Entwickleranleitung und ein lauffähiges Beispiel befinden sich im Repository unter **documentation/ADDON_SDK.md** und **examples/addons**.",
    "Cloud-Synchronisierung": "# Cloud-Synchronisierung\n\n1. Öffne **Addons → Cloud-Synchronisierung → Cloud-Profil erstellen**. Wähle einen Ordner deines Cloud-Dienstes, etwa OneDrive, Dropbox oder Google Drive. Bewahre den Cloud-Schlüssel sicher auf.\n2. Der Launcher schreibt den verschlüsselten Profilstand in **WizQ Cloud**. Dein Cloud-Dienst synchronisiert diesen Ordner. **Cloud-Ordner öffnen** zeigt dir seinen Speicherort.\n3. Öffne den Launcher auf dem zweiten PC, richte den lokalen Tresor ein und wähle **Gerät verbinden**. Wähle den synchronisierten Ordner oder **WizQ Cloud** selbst und gib den bisherigen Cloud-Schlüssel ein. Wenn der erste Profilstand noch fehlt, bleibt die Verknüpfung gespeichert und der Launcher prüft automatisch erneut.\n\nAccounts mit Zugangsdaten, Gruppen, Spielzeit, portable Einstellungen, Start- und Fensterprofile, Themes, Add-on-Dateien und fertige Aufnahmen werden vor der Übertragung verschlüsselt. Eigene Add-ons aktivierst du auf jedem Gerät bewusst. Spielordner, FFmpeg und Audiogeräte richtest du auf jedem Gerät ein.\n\nDer Launcher gleicht bei entsperrtem Tresor alle 30 Sekunden ab. **Jetzt abgleichen** aktualisiert den lokalen Cloud-Ordner. Den Upload und Download zwischen PCs übernimmt dein Cloud-Dienst. Warte vor einem PC-Wechsel auf dessen Bestätigung. Die Statusanzeige unterscheidet Profileinträge von fertigen Aufnahmen und anderen Dateien. Ausstehende Dateien werden beim nächsten Abgleich erneut geprüft. Über **Ordner wechseln** kannst du den Speicherort desselben Cloud-Profils anpassen.\n\nBeim Verbinden werden bestehende Daten ergänzt. Der Cloud-Stand entscheidet bei bereits vorhandenen Einstellungen mit demselben Namen. Änderungen an verschiedenen Datensätzen, Namen oder Accountfeldern werden zusammengeführt. Bei Änderungen am selben Wert entscheidet die gespeicherte Änderungsversion. Ersetzte Daten bleiben in lokalen Sicherungen unter **backups/cloud** verfügbar.\n\n**Dieses Gerät trennen** beendet den Abgleich für dieses Gerät. Das lokale Profil und der verschlüsselte Ordner bleiben verfügbar. Der Cloud-Schlüssel öffnet das gesamte Cloud-Profil.",
    "Clips & Aufnahme": "# Clips and Record\n\nWähle ein laufendes Wizard101-Fenster. **Aufnahme** schreibt eine MKV-Datei; **Replay** speichert komprimierte Fünf-Sekunden-Segmente und verwirft ältere Segmente nach Dauer/Speicherlimit. **Clip speichern** setzt die letzten vollständigen Segmente als MP4 zusammen. Am Anfang kann der Clip kürzer sein; das gerade geschriebene Segment ist nicht enthalten.\n\nFFmpeg muss vorhanden sein; Pfad unter Einstellungen setzen. Es wird kein Encoder ungefragt heruntergeladen. Benötigt: gdigrab, libx264, AAC bei Audio. Audio bleibt aus, bis ein genauer DirectShow-Gerätename eingetragen ist. Minimierte Fenster können je nach Spiel/Grafiktreiber schwarze Bilder ergeben.\n\nBei wenig Speicher wird gestoppt. Fertige Aufnahmen werden nicht automatisch gelöscht.",
    "Themes & Leistung": "# Themes und Leistung\n\nDrei Desktop-Presets und die bisherigen 20 Themes stehen zur Wahl. Die Explorer-Oberfläche behält kompakte Bedienelemente; dekorative Motive lassen sich im Theme Creator ansehen. Animierte Themes funktionieren auch statisch. **Sparsam** schaltet dekorative Bewegung aus; verdeckte/minimierte Fenster pausieren Effekte.\n\nDer Theme Creator erzeugt JSON-Daten, keinen ausführbaren Code. Live-Vorschau, Kontrastanzeige und Import/Export helfen beim Gestalten. Ungültige Designs werden nicht geladen.\n\n**Shortcuts:** Strg+1 bis Strg+6 für die Hauptseiten, Strg+L zum Sperren, F1 für Hilfe, Strg+Q zum vollständigen Beenden. Globale Hotkeys: Strg+Alt+L startet die gespeicherte Auswahl; Strg+Alt+C speichert einen Replay-Clip.",
    "Discord": "# Discord\n\nDie bisherigen Funktionen bleiben über Einstellungen steuerbar. **Normale Wizard101-Spielerkennung bevorzugen** gibt den Launcher-Status frei, solange Spielinstanzen laufen. Deaktiviere diese Option für den eigenen Launcher-Rich-Presence-Status.\n\nNicknames erscheinen nur nach Aktivierung der entsprechenden Sichtbarkeitsoption. Webhook-URL und Zugangsdaten werden nicht öffentlich gezeigt. Webhook-Benachrichtigungen sind optional. Discord muss für lokale RPC laufen, ein eigener Botserver ist nicht nötig.",
    "Fehlerhilfe": "# Häufige Probleme\n\n**Spielordner fehlt:** Den richtigen Regionsordner mit der Bin-Unterstruktur wählen.\n\n**Autologin nicht verfügbar:** Wenn das Anmeldefenster zu spät bereit ist, die Initialisierungswartezeit erhöhen. Bei einer unterbrochenen Eingabe im offenen Fenster manuell anmelden.\n\n**Tresor gesperrt:** Mit dem bisherigen Schutzmodus entsperren. Keinen neuen Tresor über die vorhandenen Daten legen.\n\n**Speichern fehlgeschlagen:** Freien Speicher, Schreibrechte und Virenscanner prüfen. Bei Fehlern werden die letzten gültigen Daten nicht durch leere Defaults ersetzt.\n\n**Problem mit Theme/Addon:** Mit **--safe-mode** starten. Benutzerdefinierte Themes und Erweiterungen bleiben dabei deaktiviert.\n\n**Versionsstatus:** Dies ist eine Entwicklungs-Beta. Windows-/Client-Tests vor Stable sind erforderlich.",
}


class HelpPage(QWidget):
    def __init__(self, window):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.addWidget(label("Hilfe", name="title"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Funktion, Einstellung oder Problem suchen …")
        layout.addWidget(self.search)
        split = QSplitter()
        self.topics, self.body = QListWidget(), QTextBrowser()
        self.body.setOpenExternalLinks(False)
        self.body.anchorClicked.connect(
            lambda url: QDesktopServices.openUrl(url) if url.scheme() == "https" else None
        )
        split.addWidget(self.topics)
        split.addWidget(self.body)
        split.setStretchFactor(1, 3)
        layout.addWidget(split, 1)
        self.articles = dict(ARTICLES)
        for spec in SETTINGS:
            if spec.hidden:
                continue
            default = SETTING_CHOICES.get(spec.key, {}).get(spec.default, spec.default)
            self.articles["Einstellung · " + spec.title] = (
                f"# {spec.title}\n\nBereich: **{spec.section}**\n\n{spec.help}\n\nStandardwert: **{default}**\n\nTechnischer Schlüssel: **{spec.key}**"
            )
        self.topics.currentTextChanged.connect(
            lambda title: self.body.setMarkdown(self.articles.get(title, ""))
        )
        self.search.textChanged.connect(self.filter)
        self.filter("")

    def filter(self, text):
        self.topics.clear()
        for title, body in self.articles.items():
            if text.casefold() in (title + " " + body).casefold():
                self.topics.addItem(title)
        if self.topics.count():
            self.topics.setCurrentRow(0)

    def open_topic(self, text):
        self.search.setText(text)
