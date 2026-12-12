from types import SimpleNamespace

import pytest

from wizq import external_process


def test_source_launch_unchanged(monkeypatch):
    monkeypatch.setattr(external_process.sys, "frozen", False, raising=False)
    calls = []
    monkeypatch.setattr(external_process.subprocess, "Popen", lambda *a, **kw: calls.append((a, kw)))
    external_process.external_popen(["game.exe"], cwd="game")
    assert calls == [((["game.exe"],), {"cwd": "game"})]


@pytest.mark.skipif(external_process.sys.platform != "win32", reason="Windows DLL API")
def test_frozen_launch_restores_dll_directory(monkeypatch, tmp_path):
    class Function:
        def __init__(self, func):
            self.func = func

        def __call__(self, *args):
            return self.func(*args)

    changes = []
    original = str(tmp_path / "bundle")

    def get_dir(size, buffer):
        if buffer is not None:
            buffer.value = original
        return len(original) + 1

    def set_dir(value):
        changes.append(value)
        return 1

    kernel = SimpleNamespace(GetDllDirectoryW=Function(get_dir), SetDllDirectoryW=Function(set_dir))
    monkeypatch.setattr(external_process.ctypes, "WinDLL", lambda *a, **kw: kernel)
    monkeypatch.setattr(external_process.sys, "frozen", True, raising=False)
    monkeypatch.setattr(external_process.sys, "_MEIPASS", original, raising=False)

    def fail(*args, **kwargs):
        assert changes == [None]
        assert original not in kwargs["env"]["PATH"]
        raise OSError("test")

    monkeypatch.setattr(external_process.subprocess, "Popen", fail)
    with pytest.raises(OSError, match="test"):
        external_process.external_popen(["game.exe"], env={"PATH": original})
    assert changes == [None, original]
