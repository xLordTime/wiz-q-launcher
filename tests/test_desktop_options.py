import pytest
from wizq.desktop_options import manage, options
from wizq.settings import SETTINGS


def test_desktop_preferences(profile):
    paths, store, _ = profile
    store.set("discord_webhook", "secret", meta=True)
    data = options(store)
    assert {x["key"] for x in data} == {x.key for x in SETTINGS if not x.hidden}
    assert "secret" not in str(data)
    for key, value in [("launch_delay", -1), ("region_server_de", "invalid address"),
                       ("discord_webhook", "text"), ("steam_autologin", 1)]:
        with pytest.raises(ValueError):
            manage(paths, store, dict(action="setting", key=key, value=value))
    manage(paths, store, dict(action="setting", key="launch_delay", value=3))
    assert store.get("launch_delay") == 3
    manage(paths, store, dict(action="group", value="Raid"))
    assert store.query("SELECT name FROM groups")[0]["name"] == "Raid"
    manage(paths, store, dict(action="backup"))
    assert list(paths.directory("backups").glob("*.sqlite3"))
