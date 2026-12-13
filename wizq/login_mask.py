"""Conservative native Windows login control detection. No screenshots or secrets."""

import ctypes
import time
from ctypes import wintypes


def login_mask_visible(hwnd, pid):
    """Only accept visible, empty native Edit controls with password style and username focus."""
    user = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    fields = []
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowThreadProcessId.restype = wintypes.DWORD
    user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.IsWindowEnabled.argtypes = [wintypes.HWND]
    user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user.GetWindowLongW.restype = ctypes.c_long
    user.SendMessageTimeoutW.argtypes = [
        wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
    ]
    user.SendMessageTimeoutW.restype = ctypes.c_ssize_t

    @callback_type
    def visit(child, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(child, ctypes.byref(owner))
        if owner.value != pid or not user.IsWindowVisible(child) or not user.IsWindowEnabled(child):
            return True
        name = ctypes.create_unicode_buffer(64)
        user.GetClassNameW(child, name, len(name))
        if name.value.casefold() != "edit":
            return True
        length = ctypes.c_size_t()
        if user.SendMessageTimeoutW(child, 0x000E, 0, 0, 0x23, 200, ctypes.byref(length)):
            fields.append((int(child), bool(user.GetWindowLongW(child, -16) & 0x20), length.value))
        return True

    user.EnumChildWindows.argtypes = [wintypes.HWND, callback_type, wintypes.LPARAM]
    user.EnumChildWindows(hwnd, visit, 0)
    if len(fields) != 2 or any(length for _, _, length in fields):
        return False
    usernames = [child for child, password, _ in fields if not password]
    passwords = [child for child, password, _ in fields if password]
    if len(usernames) != 1 or len(passwords) != 1:
        return False

    class GuiInfo(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
            *((name, wintypes.HWND) for name in (
                "active", "focus", "capture", "menu", "move", "caret"
            )),
            ("rect", wintypes.RECT),
        ]

    info = GuiInfo()
    info.cbSize = ctypes.sizeof(info)
    thread = user.GetWindowThreadProcessId(hwnd, None)
    user.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GuiInfo)]
    return bool(thread and user.GetGUIThreadInfo(thread, ctypes.byref(info)) and info.focus == usernames[0])


def wait_for_login_mask(hwnd, pid, valid, timeout=15):
    deadline = time.monotonic() + timeout
    consecutive = 0
    while time.monotonic() < deadline and valid():
        try:
            visible = login_mask_visible(hwnd, pid)
        except (OSError, ValueError, AttributeError):
            return False
        consecutive = consecutive + 1 if visible else 0
        if consecutive >= 2:
            return valid()
        time.sleep(0.5)
    return False
