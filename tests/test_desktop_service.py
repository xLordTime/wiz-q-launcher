import io
import json
import sys

import pytest

from wizq import desktop_service as service
from wizq.paths import ProfileLock


def test_unlock_and_launch(profile, monkeypatch, capsys):
    paths, store, vault = profile
    aid = store.save_account(vault, "Test", "private-login", "private-pass", "de")
    requests = [
        dict(op="unlock", password="wrong"),
        dict(op="unlock", password="test-master-password"),
        dict(op="launch", region="us", language="de", steam=True),
        dict(op="launch", id=aid),
    ]
    monkeypatch.setattr(sys, "stdin", io.StringIO("".join(json.dumps(r) + "\n" for r in requests)))
    calls = []

    def start(store, vault, region, account, **kwargs):
        calls.append((region, account and account["id"], kwargs))
        return dict(
            pid=len(calls),
            created=1,
            hwnd=2,
            region=region,
            account_id=account and account["id"],
            warning=None,
        )

    monkeypatch.setattr(service.backend, "launch", start)
    service.serve(paths)
    data = capsys.readouterr().out
    assert "private-" not in data and "test-master" not in data
    events = [json.loads(line) for line in data.splitlines()]
    assert [r["op"] for r in events] == ["locked", "locked", "opened", "started", "started"]
    assert events[2]["database"] == str(paths.database)
    assert events[4]["account_id"] == aid
    assert calls == [
        ("us", None, {"language": "de", "steam": True}),
        ("de", aid, {"language": None, "steam": False}),
    ]
    assert not store.query("SELECT id FROM sessions")
    ProfileLock(paths.root).close()


def test_exclusive(profile):
    paths, _, _ = profile
    lock = ProfileLock(paths.root)
    try:
        with pytest.raises(RuntimeError):
            service.serve(paths)
    finally:
        lock.close()


def test_relock_blocks_operations_until_unlocked(profile, monkeypatch, capsys):
    paths, store, _ = profile
    unlock = dict(op="unlock", password="test-master-password")
    job = dict(op="tools", page=dict(action="group", value="Raid"), selection=[])
    requests = [unlock, dict(op="lock"), job, dict(op="unlock", password="wrong"), job, unlock, job]
    monkeypatch.setattr(sys, "stdin", io.StringIO("".join(json.dumps(r) + "\n" for r in requests)))
    service.serve(paths)
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [r["op"] for r in events] == ["locked", "opened", "locked", "locked", "unlocked", "returned"]
    assert store.query("SELECT name FROM groups") == [{"name": "Raid"}]
