"""Conservative native Windows login control detection. No screenshots or secrets."""

import ctypes
import hashlib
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


def wait_for_login_mask(hwnd, pid, valid, timeout=15, references=None):
    deadline = time.monotonic() + timeout
    consecutive = 0
    while time.monotonic() < deadline and valid():
        try:
            visible = login_mask_visible(hwnd, pid)
            if not visible and references:
                fingerprint = capture_fingerprint(hwnd, pid)
                visible = bool(fingerprint and fingerprint in references)
        except (OSError, ValueError, AttributeError):
            return False
        consecutive = consecutive + 1 if visible else 0
        if consecutive >= 2:
            return valid()
        time.sleep(0.5)
    return False



def capture_fingerprint(hwnd, pid):
    """Fingerprint a visible foreground client. Exact match only, no stored screenshot."""
    user = ctypes.WinDLL("user32", use_last_error=True)
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.GetDC.argtypes = [wintypes.HWND]
    user.GetDC.restype = wintypes.HDC
    user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    gdi.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi.CreateCompatibleDC.restype = wintypes.HDC
    gdi.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HANDLE]
    gdi.SelectObject.restype = wintypes.HANDLE
    gdi.DeleteObject.argtypes = [wintypes.HANDLE]
    gdi.DeleteDC.argtypes = [wintypes.HDC]
    gdi.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                          wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    owner = wintypes.DWORD()
    rect = wintypes.RECT()
    if user.GetForegroundWindow() != hwnd:
        return None
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
    if owner.value != pid or not user.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    width, height = rect.right, rect.bottom
    if not (320 <= width <= 4096 and 240 <= height <= 2160):
        return None

    class Header(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
            ("planes", wintypes.WORD), ("bits", wintypes.WORD),
            ("compression", wintypes.DWORD), ("image_size", wintypes.DWORD),
            ("x", wintypes.LONG), ("y", wintypes.LONG),
            ("used", wintypes.DWORD), ("important", wintypes.DWORD),
        ]

    dc = user.GetDC(hwnd)
    if not dc:
        return None
    memory, bitmap, old = None, None, None
    try:
        memory = gdi.CreateCompatibleDC(dc)
        bitmap = gdi.CreateCompatibleBitmap(dc, width, height)
        if not memory or not bitmap:
            return None
        old = gdi.SelectObject(memory, bitmap)
        if not old or not gdi.BitBlt(memory, 0, 0, width, height, dc, 0, 0, 0x00CC0020):
            return None
        gdi.SelectObject(memory, old)
        old = None
        header = Header(ctypes.sizeof(Header), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        data = (ctypes.c_ubyte * (width * height * 4))()
        if gdi.GetDIBits(memory, bitmap, 0, height, data, ctypes.byref(header), 0) != height:
            return None
        # Ignore alpha, which is not consistently initialized by GDI.
        raw = bytes(data)
        rgb = raw[0::4] + raw[1::4] + raw[2::4]
        if len(set(rgb[::97])) < 16 or user.GetForegroundWindow() != hwnd:
            return None
        return f"{width}x{height}:" + hashlib.sha256(rgb).hexdigest()
    finally:
        if old:
            gdi.SelectObject(memory, old)
        if bitmap:
            gdi.DeleteObject(bitmap)
        if memory:
            gdi.DeleteDC(memory)
        user.ReleaseDC(hwnd, dc)
