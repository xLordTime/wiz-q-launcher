from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from wizq import backend
from wizq.desktop_tools import FullWindow, run_tools
from wizq.sessions import Sessions


def test_repeated_handoff(profile, monkeypatch):
    paths, store, vault = profile
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(backend, "alive", lambda *args: True)
    monkeypatch.setattr(backend, "instances", lambda: [])
    store.set("discord_rich_presence", False)
    aid = store.save_account(vault, "Äther", "demo", "example", "de")
    sid = Sessions(store).start(123, 1, 2, "de", aid)
    events = []

    def emit(op, **data):
        events.append((op, data))
        if op == "visible":
            window = next(w for w in app.topLevelWidgets() if isinstance(w, FullWindow))
            QTimer.singleShot(100, window.quit_app)

    for page in ("accounts", "playtime", "settings", "addons", "help"):
        selection = [] if page == "help" else [aid]
        run_tools(paths, store, vault, {"page": page, "selection": selection}, emit)
        assert [e[0] for e in events[-2:]] == ["visible", "returned"]
        assert events[-1][1]["selection"] == selection
        rows = store.query("SELECT * FROM sessions")
        assert len(rows) == 1 and rows[0]["id"] == sid and rows[0]["ended"] is None


def test_invalid_route_stays_unavailable(profile):
    _, store, vault = profile
    aid = store.save_account(vault, "Test", "demo", "example", "de")
    with store.transaction() as con:
        con.execute("INSERT INTO settings(key,value) VALUES(?,?)", ("launch_method_account:" + aid, "{"))
    row = store.accounts()[0]
    assert row["launch_method_id"] and row["launch_method_name"] is None
