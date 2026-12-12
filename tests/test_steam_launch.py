import pytest

from wizq import steam_launch


def test_prepares_selected_folder_and_preserves_correct_file(tmp_path, monkeypatch):
    monkeypatch.setattr(steam_launch, "_ready", lambda: True)
    steam_launch.prepare_steam(tmp_path)
    appid = tmp_path / "steam_appid.txt"
    assert appid.read_text() == "799960"
    appid.write_text("799960\n")
    steam_launch.prepare_steam(tmp_path)
    assert appid.read_text() == "799960\n"


def test_signed_out_steam_times_out_without_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(steam_launch, "_ready", lambda: False)
    monkeypatch.setattr(steam_launch, "_running", lambda: True)
    with pytest.raises(RuntimeError, match="Steam-Anmeldung"):
        steam_launch.prepare_steam(tmp_path, timeout=0)
    assert not (tmp_path / "steam_appid.txt").exists()


def test_starts_steam_and_waits_for_login(tmp_path, monkeypatch):
    states = iter([False, False, True])
    monkeypatch.setattr(steam_launch, "_ready", lambda: next(states))
    monkeypatch.setattr(steam_launch, "_running", lambda: False)
    monkeypatch.setattr(steam_launch, "_steam_exe", lambda: tmp_path / "steam.exe")
    calls = []
    monkeypatch.setattr(steam_launch, "external_popen", lambda args, **kw: calls.append((args, kw)))
    monkeypatch.setattr(steam_launch.time, "sleep", lambda _: None)
    steam_launch.prepare_steam(tmp_path)
    assert calls == [([str(tmp_path / "steam.exe")], {"cwd": tmp_path})]
    assert (tmp_path / "steam_appid.txt").read_text() == "799960"
