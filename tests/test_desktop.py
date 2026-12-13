import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QInputDialog,
    QLabel,
    QMessageBox,
    QSpinBox,
    QStyleOptionViewItem,
    QSystemTrayIcon,
)

from wizq.app import Window, backend
from wizq.cloud import new_code
from wizq.desktop import Location
from wizq.game_install import CLIENT
from wizq.launch_method_dialog import LaunchMethodDialog, LaunchMethodsDialog
from wizq.pages import AccountDialog
from wizq.paths import Paths
from wizq.selection import contrast, mix, selection_colors
from wizq.settings import get, set_value
from wizq.themes import BUILTINS, DESKTOP_THEMES, catalog
from wizq.widgets import Button


@pytest.fixture
def desktop(profile, monkeypatch):
    app = QApplication.instance() or QApplication([])
    paths, store, vault = profile
    for key in ("check_for_updates", "discord_rich_presence", "animations"):
        store.set(key, False)
    store.set("performance", "eco")
    store.set("theme", "aero-explorer")
    # No game, network or global keyboard hooks are needed for navigation tests.
    monkeypatch.setattr(Window, "poll", lambda self: None)
    monkeypatch.setattr("wizq.app.Hotkeys", lambda *args: type("Keys", (), {"close": lambda self: None})())
    de = store.add_group("Entdecker-Team")
    us = store.add_group("US-Accounts")
    ids = [
        store.save_account(vault, name, "synthetic-user", "synthetic-password", region, group)
        for name, region, group in (("Merlin", "de", de), ("Luna", "us", de), ("Orion", "us", us))
    ]
    window = Window(paths, store, vault)
    window.heartbeat.stop()
    window.maintenance.stop()
    window.show()
    app.processEvents()
    yield window, app, de, us, ids
    window.shutdown()
    window.force_quit = True
    window.close()
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def visible_ids(window):
    return [item.data(0, Qt.ItemDataRole.UserRole) for item in window.launch_page.items()]


def test_path_dropdown_tree_history_and_parent_are_synchronized(desktop):
    window, app, de, us, ids = desktop
    assert window.breadcrumb.path_text == "Mein Launcher > Alle Accounts"
    group_menu = window.breadcrumb.buttons[-1].menu()
    next(a for a in group_menu.actions() if a.data() == Location(0, de)).trigger()
    app.processEvents()
    assert visible_ids(window) == ids[:2]  # This group deliberately spans DE and US.
    assert window.breadcrumb.path_text.endswith("Alle Accounts > Entdecker-Team")
    assert window.navigation_tree.currentItem().data(0, Qt.ItemDataRole.UserRole) == Location(0, de)
    window.navigation_tree.setCurrentItem(window.route_items[Location(0, us)])
    assert visible_ids(window) == ids[2:]
    window.actions["back"].trigger()
    assert window.location == Location(0, de)
    window.actions["forward"].trigger()
    assert window.location == Location(0, us)
    window.actions["up"].trigger()
    assert visible_ids(window) == ids
    window.launch_page.search.setText("Orion")
    window.launch_page.region.setCurrentIndex(window.launch_page.region.findData("us"))
    window.breadcrumb.buttons[0].click()
    assert visible_ids(window) == ids
    assert not window.launch_page.search.text()
    assert window.launch_page.region.currentData() == "all"


def test_settings_and_addon_submenus_have_clickable_parents(desktop):
    window, app, *_ = desktop
    window.go(Location(4, section="Darstellung"))
    assert window.breadcrumb.path_text.endswith("Einstellungen > Darstellung")
    menu = window.breadcrumb.buttons[-1].menu()
    next(a for a in menu.actions() if a.text() == "Updates").trigger()
    assert window.settings_page.categories.currentItem().text() == "Updates"
    window.back()
    assert window.settings_page.categories.currentItem().text() == "Darstellung"
    window.breadcrumb.buttons[-2].click()
    assert window.location == Location(4)
    assert window.breadcrumb.path_text.endswith("Einstellungen")
    window.go(Location(3, section="Theme Creator"))
    assert window.addons_page.navigation.currentRow() == 3
    window.up()
    assert window.location == Location(3)
    assert window.addons_page.navigation.currentRow() == 0
    window.up()
    assert window.location == Location()
    window.go(Location(4))
    assert not window.actions["forward"].isEnabled()


def test_debug_new_profile_requires_confirmation(desktop, tmp_path, monkeypatch):
    window, _, *_ = desktop
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    requests = []
    choices = iter([QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes])
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: next(choices))
    monkeypatch.setattr(window, "quit_app", lambda: requests.append(window.restart_with_new_profile))
    window.go(Location(4, section="Debug"))
    button = next(
        button
        for button in window.settings_page.findChildren(Button)
        if button.text().startswith("Neues Standardprofil einrichten")
    )
    assert button.isVisible()
    button.click()
    assert not requests and not window.restart_with_new_profile
    button.click()
    assert requests == [True]
    assert not Paths.new_local().root.exists()


def test_install_picker_and_patcher_use_the_chosen_region(desktop, tmp_path, monkeypatch):
    window, *_ = desktop
    page = window.settings_page
    old, current = (tmp_path / drive / "Wizard101(DE)" for drive in ("C", "A"))
    window.store.set("region_install_de", str(old))
    monkeypatch.setattr(window, "task", lambda fn, done: done(fn()))
    monkeypatch.setattr("wizq.settings_page.detect_installs", lambda: [current, old])
    choices = iter([(str(current), False), (str(current), True)])
    patch_calls = []

    def choose(_parent, _title, prompt, items, index, editable):
        assert "DE" in prompt and index == 0 and not editable
        assert items[1:] == [str(current), str(old)]
        return next(choices)

    def patch(store, code):
        patch_calls.append((code, get(store, "region_install_" + code)))
        return current / "Wizard101.exe"

    monkeypatch.setattr(QInputDialog, "getItem", choose)
    monkeypatch.setattr(backend, "open_game_patcher", patch)
    window.go(Location(4, section="Launcher & Regionen"))
    search = next(button for button in page.findChildren(Button) if button.text() == "Installationen suchen …")
    update = next(button for button in page.findChildren(Button) if button.text() == "Spiel aktualisieren")
    assert search.isVisible() and update.isVisible()
    search.click()
    assert get(window.store, "region_install_de") == str(old)
    search.click()
    assert get(window.store, "region_install_de") == str(current)
    assert page.controls["region_install_de"].text() == str(current)
    update.click()
    assert patch_calls == [("de", str(current))]
    assert str(current / "Wizard101.exe") in window.status.toolTip()


@pytest.mark.parametrize(
    ("action", "available", "quit_requested", "minimized", "hidden"),
    (
        ("quit", True, True, False, False),
        ("minimize", True, False, True, False),
        ("tray", True, False, False, True),
        ("tray", False, False, True, False),
    ),
)
def test_close_button_obeys_setting(
    desktop, monkeypatch, action, available, quit_requested, minimized, hidden
):
    window, app, *_ = desktop
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", lambda: available)
    quit_calls = []
    monkeypatch.setattr(app, "quit", lambda: quit_calls.append(True))
    controls = window.settings_page.controls
    window.go(Location(4, section="Allgemein"))
    controls["launcher_tray_icon"].setChecked(False)
    control = controls["launcher_close_action"]
    control.setCurrentIndex(control.findData(action))
    assert get(window.store, "launcher_close_action") == action
    assert not window.tray.isVisible()
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted() is quit_requested
    assert bool(quit_calls) is quit_requested
    assert window.isMinimized() is minimized
    assert window.isHidden() is hidden
    assert window.in_tray is hidden
    assert window.tray.isVisible() is hidden
    if hidden:
        window.reveal()
        assert window.isVisible() and not window.in_tray and not window.tray.isVisible()


def test_explicit_quit_ignores_minimize_and_finishes_cloud_work(desktop, monkeypatch):
    window, app, *_ = desktop
    set_value(window.store, "launcher_close_action", "minimize")
    calls = []
    monkeypatch.setattr(app, "quit", lambda: calls.append("quit"))
    cloud = window.addons_page.cloud
    cloud.busy = True
    window.quit_app()
    assert window.quit_pending
    assert not window.isMinimized() and not calls
    cloud.finished()
    app.processEvents()
    assert calls == ["quit"]


def test_close_waits_for_game_launch_then_quits_without_second_click(desktop, monkeypatch):
    window, app, *_ = desktop
    set_value(window.store, "launcher_close_action", "quit")
    calls = []
    monkeypatch.setattr(app, "quit", lambda: calls.append("quit"))
    task = object()
    window.launch_tasks.add(task)
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted() and window.quit_pending and not calls
    window.launch_task_finished(task)
    app.processEvents()
    assert calls == ["quit"]


def test_desktop_settings_sync_menu_and_window_controls(desktop):
    window, app, *_ = desktop
    window.go(Location(4, section="Darstellung"))
    controls = window.settings_page.controls
    controls["show_navigation_tree"].setChecked(False)
    assert window.navigation_tree.isHidden()
    assert not window.actions["show_navigation_tree"].isChecked()
    window.actions["show_navigation_tree"].trigger()
    assert controls["show_navigation_tree"].isChecked()
    assert not window.navigation_tree.isHidden()
    window.actions["show_launcher_toolbar"].trigger()
    assert window.toolbar.isHidden() and not controls["show_launcher_toolbar"].isChecked()
    controls["show_account_details"].setChecked(False)
    assert window.launch_page.details.isHidden()
    controls["launcher_keep_above"].setChecked(True)
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert window.isVisible()
    controls["launcher_keep_above"].setChecked(False)
    assert not window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    app.processEvents()


def test_new_startup_preferences_load_from_profile(profile, monkeypatch):
    app = QApplication.instance() or QApplication([])
    paths, store, vault = profile
    store.set("tutorial_seen", True)
    store.set("performance", "eco")
    store.set("discord_rich_presence", False)
    set_value(store, "launcher_start_minimized", True)
    set_value(store, "launcher_startup_page", "playtime")
    set_value(store, "remember_launch_selection", False)
    set_value(store, "quicklaunch_default_count", 3)
    ident = store.save_account(vault, "Example", "user", "password", "de")
    store.set("last_launch_selection", [ident])
    monkeypatch.setattr(Window, "poll", lambda *_: None)
    monkeypatch.setattr("wizq.app.Hotkeys", lambda *args: type("Keys", (), {"close": lambda self: None})())
    window = Window(paths, store, vault)
    try:
        window.show_at_startup()
        assert window.isMinimized()
        assert window.location == Location(2)
        assert not window.launch_page.selected_ids()
        assert window.launch_page.quicklaunch_count == 3
    finally:
        window.shutdown()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def test_cloud_page_creates_a_profile_in_the_chosen_folder(desktop, tmp_path, monkeypatch):
    window, app, *_ = desktop
    page = window.addons_page.cloud
    folder = tmp_path / "Synced folder"
    folder.mkdir()
    codes = []
    loop = QEventLoop()
    monkeypatch.setattr(page, "pick_folder", lambda: str(folder))
    monkeypatch.setattr(page, "key_dialog", lambda code: (codes.append(code), loop.quit()))
    window.go(Location(3, section="Cloud-Synchronisierung"))
    assert window.addons_page.stack.currentWidget() is page
    assert page.create_button.isEnabled()
    page.create_button.click()
    QTimer.singleShot(5000, loop, loop.quit)
    loop.exec()
    assert codes == [page.service.code()]
    assert not page.busy
    assert page.sync_button.isEnabled()
    assert page.timer.isActive()
    page.disconnect_button.click()
    app.processEvents()
    assert page.service.config() is None
    assert page.create_button.isEnabled()
    assert not page.timer.isActive()


def test_cloud_page_shows_waiting_pairing_and_allows_retry(desktop, tmp_path, monkeypatch):
    window, app, *_ = desktop
    page = window.addons_page.cloud
    folder = tmp_path / "Cloud destination"
    folder.mkdir()
    code = new_code()
    loop = QEventLoop()
    complete = page.finished

    def finished():
        complete()
        loop.quit()

    monkeypatch.setattr(page, "finished", finished)
    monkeypatch.setattr(page, "pick_folder", lambda: str(folder))
    monkeypatch.setattr("wizq.cloud_page.QInputDialog.getText", lambda *args: (code, True))
    window.go(Location(3, section="Cloud-Synchronisierung"))
    page.join_button.click()
    QTimer.singleShot(5000, loop, loop.quit)
    loop.exec()
    assert "Verknüpfung gespeichert" in page.status.text()
    assert page.sync_button.isEnabled()
    assert page.move_button.isEnabled()
    assert page.timer.isActive()
    page.disconnect_button.click()
    app.processEvents()
    assert page.join_button.isEnabled()


def test_hidden_accounts_are_remembered_but_never_launched(desktop, monkeypatch):
    window, app, de, us, ids = desktop
    launched = []
    monkeypatch.setattr(
        window, "launch_accounts", lambda accounts, region=None: launched.append((accounts, region))
    )
    window.go(Location(0, de))
    window.launch_page.accounts.topLevelItem(0).setCheckState(0, Qt.CheckState.Checked)
    window.go(Location(0, us))
    window.launch_page.launch_selected()
    assert not launched
    window.launch_page.select_all()
    window.launch_page.launch_selected()
    assert [a["id"] for a in launched[-1][0]] == ids[2:]
    window.back()
    assert window.launch_page.selected_ids() == ids[:1]
    assert "synthetic-user" not in window.launch_page.detail_values.text()


def test_deleted_group_falls_back_without_stale_path(desktop):
    window, app, de, *_ = desktop
    window.go(Location(0, de))
    with window.store.transaction() as db:
        db.execute("DELETE FROM groups WHERE id=?", (de,))
    window.refresh_accounts()
    assert window.location == Location()
    assert "Entdecker-Team" not in window.breadcrumb.path_text
    assert len(visible_ids(window)) == 3


def test_quicklaunch_uses_the_chosen_region_and_count(desktop, monkeypatch):
    window, app, *_ = desktop
    launched = []
    monkeypatch.setattr(
        window, "launch_accounts", lambda accounts, region=None: launched.append((accounts, region))
    )

    def choose(dialog):
        region = dialog.findChild(QComboBox)
        region.setCurrentIndex(region.findData("us"))
        dialog.findChild(QSpinBox).setValue(2)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", choose)
    window.launch_page.empty_dialog()
    assert launched == [([None, None], "us")]


def test_language_override_applies_to_accounts_and_empty_quicklaunch(desktop, monkeypatch):
    window, app, *_ = desktop
    launched = []
    monkeypatch.setattr(window, "launch_accounts", lambda *args, **kwargs: launched.append((args, kwargs)))
    language = window.launch_page.game_language
    language.setCurrentIndex(language.findData("us"))
    window.launch_page.select_all()
    window.launch_page.launch_selected()
    assert len(launched[0][0][0]) == 3
    assert launched[0][1] == {"language": "us"}

    def choose(dialog):
        region, selected_language = dialog.findChildren(QComboBox)
        region.setCurrentIndex(region.findData("de"))
        assert selected_language.currentData() == "us"
        selected_language.setCurrentIndex(selected_language.findData("fr"))
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", choose)
    window.launch_page.empty_dialog()
    assert launched[-1] == (([None], "de"), {"language": "fr"})
    # Overrides are for this start; the saved region language stays untouched.
    assert window.store.get("region_language_de") is None


def test_steam_account_can_be_saved_without_credentials_and_selected_with_locked_vault(desktop, monkeypatch):
    window, _, *_ = desktop
    dialog = AccountDialog(window)
    dialog.method.setCurrentIndex(dialog.method.findData(True))
    dialog.nick.setText("Steam Wizard")
    assert dialog.user.isEnabled() and dialog.password.isEnabled()
    dialog.save()
    assert dialog.result() == QDialog.DialogCode.Accepted
    account = next(a for a in window.store.accounts() if a["steam"])
    window.refresh_accounts()
    item = next(item for item in window.launch_page.items() if item.text(0) == "Steam Wizard")
    item.setCheckState(0, Qt.CheckState.Checked)
    window.vault.lock()
    launched = []
    monkeypatch.setattr(window, "launch_accounts", lambda accounts: launched.extend(accounts))
    monkeypatch.setattr(window, "ensure_unlocked", lambda: pytest.fail("Steam does not unlock the vault"))
    window.launch_page.launch_selected()
    assert launched == [account]


def test_steam_account_accepts_and_preserves_optional_credentials(desktop):
    window, _, *_ = desktop
    dialog = AccountDialog(window)
    dialog.method.setCurrentIndex(dialog.method.findData(True))
    dialog.nick.setText("Steam with credentials")
    assert dialog.user.isEnabled() and dialog.password.isEnabled()
    dialog.user.setText("synthetic-steam-user")
    dialog.password.setText("synthetic-steam-password")
    dialog.save()
    assert dialog.result() == QDialog.DialogCode.Accepted
    account = next(a for a in window.store.accounts() if a["nickname"] == "Steam with credentials")
    assert account["steam"]
    assert window.store.credentials(window.vault, account["id"]) == {
        "username": "synthetic-steam-user", "password": "synthetic-steam-password",
    }
    reopened = AccountDialog(window, account)
    assert reopened.user.text() == "synthetic-steam-user"
    assert reopened.password.text() == "synthetic-steam-password"
    assert reopened.user.isEnabled() and reopened.password.isEnabled()


def test_account_properties_create_and_assign_named_start_method(desktop, monkeypatch, tmp_path):
    window, _, _, _, ids = desktop
    client = tmp_path / "Steam installation" / CLIENT
    account = next(a for a in window.store.accounts() if a["id"] == ids[0])
    dialog = AccountDialog(window, account)
    managed = []

    def fill(editor):
        editor.name.setText("Steam NA auf A")
        editor.region.setCurrentIndex(editor.region.findData("us"))
        editor.mode.setCurrentIndex(editor.mode.findData(True))
        editor.path.setText(str(client))
        assert "login.us.wizard101.com:12000" in editor.endpoint.text()
        editor.save()
        return editor.result()

    def manage(manager):
        next(button for button in manager.findChildren(Button) if button.text() == "Neu …").click()
        managed.append(manager.selected_method().id)
        assert str(client) in manager.details.text()
        manager.accept()
        return manager.result()

    monkeypatch.setattr(LaunchMethodDialog, "exec", fill)
    monkeypatch.setattr(LaunchMethodsDialog, "exec", manage)
    next(button for button in dialog.findChildren(Button) if button.text() == "Verwalten …").click()
    (method_id,) = managed
    dialog.method.setCurrentIndex(dialog.method.findData(method_id))
    assert dialog.method.currentText() == "Steam NA auf A · US"
    assert dialog.region.currentData() == "us" and not dialog.region.isEnabled()
    assert dialog.user.isEnabled() and dialog.password.isEnabled()
    dialog.method.setCurrentIndex(dialog.method.findData(False))
    assert dialog.region.currentData() == "de" and dialog.region.isEnabled()
    dialog.method.setCurrentIndex(dialog.method.findData(method_id))
    dialog.save()
    assert dialog.result() == QDialog.DialogCode.Accepted
    saved = next(a for a in window.store.accounts() if a["id"] == account["id"])
    assert saved["launch_method_id"] == method_id and saved["region"] == "us"
    assert window.store.credentials(window.vault, account["id"]) == {
        "username": "synthetic-user", "password": "synthetic-password",
    }


def test_steam_menu_starts_directly_with_selected_region_and_language(desktop, monkeypatch):
    window, *_ = desktop
    launched = []
    set_value(window.store, "region_steam_address_it", "login-override.example.test:12008")
    monkeypatch.setattr(window, "launch_accounts", lambda *args, **kwargs: launched.append((args, kwargs)))

    def choose(dialog):
        assert dialog.windowTitle() == "Quicklaunch – Steam-Direktstart"
        region, language = dialog.findChildren(QComboBox)
        region.setCurrentIndex(region.findData("it"))
        language.setCurrentIndex(language.findData("us"))
        assert any("login-override.example.test:12008" in label.text() for label in dialog.findChildren(QLabel))
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", choose)
    window.actions["steam"].trigger()
    assert launched == [(([None], "it"), {"steam": True, "language": "us"})]


def test_per_region_language_has_readable_settings_and_survives_navigation(desktop):
    window, app, *_ = desktop
    control = window.settings_page.controls["region_language_de"]
    control.setCurrentIndex(control.findData("us"))
    assert window.store.get("region_language_de") == "us"
    assert "English (US)" in control.currentText()
    window.go(Location(0))
    assert window.launch_page.game_language.currentData() is None
    assert window.store.get("region_language_de") == "us"


@pytest.fixture
def window_editor(desktop):
    from types import SimpleNamespace

    from wizq.window_dialog import WindowDialog
    from wizq.windowing import Monitor

    window, app, _, _, ids = desktop
    monitors = [
        Monitor("primary", (0, 0, 1920, 1080), (0, 0, 1920, 1040), True),
        Monitor("left", (-1280, 0, 1280, 1024), (-1280, 0, 1280, 984)),
    ]
    calls = []
    window.found = [{"pid": 100 + i, "created": float(i), "hwnd": 200 + i} for i in range(3)]
    api = SimpleNamespace(
        monitors=lambda: monitors,
        valid=lambda instance: instance in window.found,
        snapshot=lambda hwnd: {"rect": [30, 40, 800, 600], "style": 0x16C80000, "topmost": False},
        apply=lambda *args: calls.append(args),
        restore=lambda *args: calls.append(args),
    )
    window.window_manager._api = api
    for instance, account_id in zip(window.found, ids):
        window.window_manager.bind(instance, account_id)
    dialog = WindowDialog(window, monitors=monitors)
    dialog.show()
    app.processEvents()
    yield dialog, window, app, calls
    dialog.close()
    dialog.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def test_window_preview_drag_and_custom_size_do_not_change_live_windows(window_editor):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    dialog, window, app, calls = window_editor
    assert len(dialog.plans) == 3
    assert dialog.canvas.active == 0
    dialog.monitor.setCurrentIndex(dialog.monitor.findData("all"))
    before = list(dialog.plans[0]["rect"])
    point = dialog.canvas.canvas_rect(before).center().toPoint()
    QTest.mousePress(dialog.canvas, Qt.MouseButton.LeftButton, pos=point)
    QTest.mouseMove(dialog.canvas, point + QPoint(15, 10))
    QTest.mouseRelease(dialog.canvas, Qt.MouseButton.LeftButton, pos=point + QPoint(15, 10))
    assert dialog.layout_choice.currentData() == "custom"
    assert dialog.plans[0]["rect"] != before
    dialog.width_value.setValue(960)
    dialog.height_value.setValue(540)
    dialog.custom_mode.setCurrentIndex(dialog.custom_mode.findData("borderless"))
    assert dialog.plans[0]["rect"][2:] == [960, 540]
    assert dialog.plans[0]["mode"] == "borderless"
    assert not calls
    dialog.save_defaults()
    saved = window.store.get("window_placements")
    assert saved[window.store.accounts()[0]["id"]]["rect"][2:] == [960, 540]
    assert not calls


def test_window_profiles_match_accounts_and_never_assign_missing_account_to_another_window(
    window_editor, monkeypatch
):
    from PySide6.QtWidgets import QInputDialog

    dialog, window, app, calls = window_editor
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("Zwei Monitore", True))
    dialog.monitor.setCurrentIndex(dialog.monitor.findData("all"))
    expected = [p["rect"] for p in dialog.plans]
    dialog.save_profile()
    profile = window.store.get("window_profiles")["Zwei Monitore"]
    assert [p["rect"] for p in profile["windows"]] == expected
    assert "instance" not in str(profile) and "synthetic-user" not in str(profile)
    missing_account = profile["windows"][0]["account_id"]
    window.store.set("window_profiles", {"Zwei Monitore": profile})
    first = dialog.windows.takeTopLevelItem(0)
    del first
    dialog.load_profile()
    assert len(dialog.plans) == 2
    assert all(p["entry"]["account_id"] != missing_account for p in dialog.plans)
    assert [p["rect"] for p in dialog.plans] == expected[1:]
    assert "1 aktuell nicht verfügbar" in dialog.status.text()
    assert not calls


def test_window_apply_runs_the_checked_batch_and_updates_saved_controls(window_editor):
    from PySide6.QtTest import QTest

    dialog, window, app, calls = window_editor
    dialog.mode.setCurrentIndex(dialog.mode.findData("borderless"))
    dialog.layout_choice.setCurrentIndex(dialog.layout_choice.findData("main-left"))
    dialog.gap.setValue(16)
    dialog.apply_button.click()
    for _ in range(300):
        app.processEvents()
        if not dialog.busy:
            break
        QTest.qWait(10)
    assert not dialog.busy
    assert len(calls) == 3
    assert all(call[2] == "borderless" for call in calls)
    assert len(window.store.get("window_originals")) == 3
    assert window.settings_page.controls["window_mode"].currentData() == "borderless"
    assert window.settings_page.controls["window_layout"].currentData() == "main-left"
    assert window.settings_page.controls["window_gap"].value() == 16
    assert "3 Spielfenster angeordnet" in dialog.status.text()


def test_account_window_template_can_be_edited_before_launch(desktop):
    from wizq.window_dialog import WindowDialog

    window, app, *_ = desktop
    dialog = WindowDialog(window, account=window.store.accounts()[0])
    try:
        assert dialog.current_entry()["instance"] is None
        assert not dialog.apply_button.isEnabled()
        dialog.width_value.setValue(960)
        dialog.height_value.setValue(540)
        dialog.save_defaults()
        assert len(window.store.get("window_placements")) == 1
    finally:
        dialog.close()
        dialog.deleteLater()
        app.processEvents()


def test_desktop_presets_and_small_window_render(desktop):
    window, app, *_ = desktop
    assert len(catalog(window.paths.directory("themes"))) >= 23
    for theme in DESKTOP_THEMES:
        window.store.set("theme", theme.id)
        window.apply_theme()
        window.resize(1000, 700)
        app.processEvents()
        assert window.width() <= 1000
        assert window.height() <= 700
        assert not window.grab().isNull()
        assert window.breadcrumb.buttons[0].isVisible() == (theme.id != "mini")


def test_selection_contrast_in_all_themes_and_low_contrast_custom_themes():
    from dataclasses import replace

    for theme in [*DESKTOP_THEMES, *BUILTINS]:
        for candidate in (theme, replace(theme, accent=theme.panel)):
            colors = selection_colors(candidate)
            assert contrast(colors.background, theme.panel) >= 3
            assert contrast(colors.background, mix(theme.panel, theme.background, 0.42)) >= 3
            assert contrast(colors.background, colors.foreground) >= 4.5
            assert contrast(colors.checked_background, colors.checked_foreground) >= 4.5


def test_checkbox_and_unfocused_selection_are_rendered_in_every_theme(desktop):
    window, app, *_ = desktop
    view = window.launch_page.accounts
    first, second = view.topLevelItem(0), view.topLevelItem(1)
    for theme in [*DESKTOP_THEMES, *BUILTINS]:
        window.store.set("theme", theme.id)
        window.apply_theme()
        colors = selection_colors(theme)
        view.setCurrentItem(second)
        first.setCheckState(0, Qt.CheckState.Unchecked)
        app.processEvents()
        index = view.indexFromItem(first, 0)
        option = QStyleOptionViewItem()
        option.initFrom(view)
        option.widget = view
        option.rect = view.visualRect(index)
        box = view.itemDelegateForColumn(0).indicator_rect(option, index)
        assert not box.isEmpty()
        before = view.viewport().grab().toImage()
        first.setCheckState(0, Qt.CheckState.Checked)
        app.processEvents()
        after = view.viewport().grab().toImage()
        scale = after.devicePixelRatio()
        inner = box.adjusted(3, 3, -3, -3)
        tick_pixels = sum(
            contrast(after.pixelColor(round(x * scale), round(y * scale)), colors.background) >= 4.5
            for x in range(inner.left(), inner.right() + 1)
            for y in range(inner.top(), inner.bottom() + 1)
        )
        assert tick_pixels >= 2, theme.id
        assert before != after
        assert first.text(1) == "Ausgewählt"
        assert first.font(0).bold()
        assert window.launch_page.launch_button.text() == "1 Account starten"
        view.setCurrentItem(first)
        window.launch_page.search.setFocus()
        app.processEvents()
        # The row must remain strongly highlighted after focus moves to the search box.
        cell = view.visualRect(view.indexFromItem(first, 3 if theme.id == "mini" else 4))
        image = view.viewport().grab().toImage()
        actual = image.pixelColor(round((cell.right() - 8) * scale), round(cell.center().y() * scale))
        assert actual.name() == colors.background, (theme.id, actual.name(), colors.background)
        assert "Für den Start ausgewählt" in window.launch_page.detail_start.text()
        first.setCheckState(0, Qt.CheckState.Unchecked)
        assert first.text(1) == "—"
        assert not window.launch_page.launch_button.isEnabled()



def test_mini_layout_and_settings_access(desktop):
    window, app, *_ = desktop
    window.store.set("theme", "mini")
    window.apply_theme()
    app.processEvents()
    assert window.mini_header.isVisible()
    assert window.navigation_tree.isHidden()
    assert window.toolbar.isHidden()
    assert window.launch_page.mini_controls.isVisible()
    assert window.launch_page.accounts.isColumnHidden(1)
    window.navigate(4)
    app.processEvents()
    assert window.settings_page.isVisible()
    window.store.set("theme", "aero-explorer")
    window.apply_theme()
    assert window.mini_header.isHidden()
    assert not window.navigation_tree.isHidden()



def test_mini_is_default_for_new_profile(profile):
    _, store, _ = profile
    assert get(store, "theme") == "mini"



def test_enabled_steam_autologin_requests_vault_unlock(desktop, monkeypatch):
    window, _, *_ = desktop
    ident = window.store.save_account(window.vault, "Steam", "user", "password", "de", steam=True)
    window.store.set("steam_autologin", True)
    window.refresh_accounts()
    window.launch_page.select_none()
    item = next(i for i in window.launch_page.items() if i.data(0, Qt.ItemDataRole.UserRole) == ident)
    item.setCheckState(0, Qt.CheckState.Checked)
    window.vault.lock()
    requests = []
    monkeypatch.setattr(window, "ensure_unlocked", lambda: requests.append(True) or False)
    monkeypatch.setattr(window, "launch_accounts", lambda *_: pytest.fail("Cancelled unlock"))
    window.launch_page.launch_selected()
    assert requests == [True]
