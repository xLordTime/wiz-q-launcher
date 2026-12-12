"""Launch external Windows executables without the frozen application's DLL path."""

import ctypes
import os
import subprocess
import sys
import threading
from pathlib import Path

_LOCK = threading.RLock()


def external_popen(args, **kwargs):
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return subprocess.Popen(args, **kwargs)
    with _LOCK:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        get_dir = kernel.GetDllDirectoryW
        get_dir.argtypes = [ctypes.c_uint32, ctypes.c_wchar_p]
        get_dir.restype = ctypes.c_uint32
        set_dir = kernel.SetDllDirectoryW
        set_dir.argtypes = [ctypes.c_wchar_p]
        set_dir.restype = ctypes.c_int
        size = get_dir(0, None)
        buffer = ctypes.create_unicode_buffer(size + 1)
        if size:
            get_dir(len(buffer), buffer)
        original = buffer.value or None
        env = dict(kwargs.get("env") or os.environ)
        bundle = Path(sys._MEIPASS).resolve()
        env["PATH"] = os.pathsep.join(
            entry for entry in env.get("PATH", "").split(os.pathsep)
            if entry and not Path(entry.strip('"')).resolve().is_relative_to(bundle)
        )
        kwargs["env"] = env
        if not set_dir(None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return subprocess.Popen(args, **kwargs)
        finally:
            if not set_dir(original):
                raise ctypes.WinError(ctypes.get_last_error())
