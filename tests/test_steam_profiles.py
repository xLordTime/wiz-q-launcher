import pytest

from wizq import steam_profiles


def test_official_profile_backup_and_conflict(tmp_path, monkeypatch):
    root = tmp_path / "steamapps" / "common" / "Wizard101"
    exe = root / "Bin" / "WizardGraphicalClient.exe"
    source = root / "PatchClient" / "BankA" / "Configs" / "de" / "PatchConfig.xml"
    target = exe.parent / "PatchConfig.xml"
    data = root / "Data" / "GameData" / "PatchConfig.xml"
    for path in (source, target, data):
        path.parent.mkdir(parents=True, exist_ok=True)
    profile = b'<root><PatchServerHostname host="patch-de.eu.wizard101.com"/><PatchServerPort port="12700"/></root>'
    source.write_bytes(profile)
    target.write_bytes(b"old bin")
    data.write_bytes(b"old data")
    monkeypatch.setattr(steam_profiles, "_running", lambda _: True)
    with pytest.raises(RuntimeError, match="laufendem"):
        steam_profiles.activate_profile(exe, "de", "de")
    assert target.read_bytes() == b"old bin"
    monkeypatch.setattr(steam_profiles, "_running", lambda _: False)
    steam_profiles.activate_profile(exe, "de", "de")
    assert target.read_bytes() == data.read_bytes() == profile
    assert target.with_name("PatchConfig.xml.wizq-backup").read_bytes() == b"old bin"
    monkeypatch.setattr(steam_profiles, "_running", lambda _: True)
    steam_profiles.activate_profile(exe, "de", "de")
    monkeypatch.setattr(steam_profiles, "_running", lambda _: False)
    steam_profiles.restore_profile(exe)
    assert target.read_bytes() == b"old bin"
    assert data.read_bytes() == b"old data"
