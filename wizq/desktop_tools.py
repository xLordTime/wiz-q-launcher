"""Full Qt Widgets pages, loaded on demand within the unlocked desktop adapter."""

from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QPushButton

from . import backend
from .app import Window, app_icon, unlock
from .desktop import ADDON_NAMES, Location
from .desktop_options import options
from .sessions import Sessions
from .settings import get

PAGES = {
    "launcher": Location(0),
    "accounts": Location(1),
    "add": Location(1),
    "playtime": Location(2),
    "addons": Location(3),
    "settings": Location(4),
    "help": Location(5),
    "windows": Location(0),
    "methods": Location(4, section="Launcher & Regionen"),
    "updates": Location(4, section="Updates"),
    "stats": Location(3, section=ADDON_NAMES[1]),
    "capture": Location(3, section=ADDON_NAMES[2]),
    "themes": Location(3, section=ADDON_NAMES[3]),
    "cloud": Location(3, section=ADDON_NAMES[4]),
}


class SharedSessions(Sessions):
    """Adopt only live rows handed off by Rust while holding the same profile lock."""

    def __init__(self, store):
        import time

        self.store, self.clock, self.wall = store, time.monotonic, time.time
        self.live = {}
        for row in store.query("SELECT * FROM sessions WHERE ended IS NULL"):
            self.live[(row["pid"], row["created"])] = {
                "id": row["id"],
                "hwnd": row["hwnd"],
                "region": row["region"],
                "account_id": row["account_id"],
                "seconds": row["elapsed"],
                "tick": self.clock(),
            }
        self.returning = True

    def stop(self):
        if self.returning:
            self.heartbeat(backend.alive)
        else:
            super().stop()


class FullWindow(Window):
    def __init__(self, paths, store, vault):
        super().__init__(paths, store, vault, sessions=SharedSessions(store))
        self.setWindowTitle("Wiz Q · Test 3 · Klassische Werkzeuge")
        back = QPushButton("Zurück zum Desktop")
        back.setToolTip("Zurück zur Rust-Oberfläche (Strg+Umschalt+K)")
        back.clicked.connect(self.quit_app)
        self.statusBar().addPermanentWidget(back)
        QShortcut(QKeySequence("Ctrl+Shift+K"), self, activated=self.quit_app)

    def launch_accounts(self, accounts, region=None, language=None, *, steam=False):
        live = {s["account_id"] for s in self.sessions.live.values() if s["account_id"]}
        available = [a for a in accounts if not a or a["id"] not in live]
        if not available:
            self.notice("Die ausgewählten Accounts laufen bereits.")
            return
        super().launch_accounts(available, region, language, steam=steam)


def run_tools(paths, store, vault, event, emit):
    app = QApplication.instance() or QApplication(["WizQDesktop"])
    app.setApplicationName("WizQLauncher")
    app.setWindowIcon(app_icon())
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    paths.prepare()
    window = FullWindow(paths, store, vault)
    page = event.get("page", "launcher")
    selected = set(event.get("selection") or [])
    if "selection" in event:
        window.launch_page.checked = selected
        window.launch_page.refresh()
    window.go(PAGES.get(page, PAGES["launcher"]))
    window.show()
    window.raise_()
    window.activateWindow()
    emit("visible")
    action = {
        "windows": window.arrange_windows,
        "methods": window.manage_launch_methods,
        "add": window.accounts_page.add,
    }.get(page)
    if action:
        QTimer.singleShot(0, action)
    app.exec()
    special = window.restore_path or window.restart_with_new_profile
    window.sessions.returning = not special
    window.shutdown()
    selected = sorted(window.launch_page.checked)
    result = (window.restore_path, window.restart_with_new_profile)
    window.log_handler.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    if special:
        emit("restart")
        return result
    if vault.key is None and not unlock(vault):
        emit("restart")
        return (None, False)
    emit("returned", options=options(store), selection=selected, delay=get(store, "launch_delay"))
    return None
