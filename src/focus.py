"""Detect whether CS2 currently owns the foreground (focused) window.

The overlay should only be visible while CS2 is focused, so the user can look at
anything else without the panels sitting on top of it. This is done with
read-only Win32 calls (``GetForegroundWindow`` + the foreground process image
name), which need **no** administrator rights, no driver and no hooking.

When the platform cannot answer (non-Windows, or the process name cannot be read
even through the window-title fallback) ``is_cs2_focused()`` returns ``None`` so
the overlay can degrade to "only draw once a demo is loaded" instead of drawing
on top of everything all the time.
"""

import ctypes
import os
import sys

# OpenProcess access right that is enough to read the image name and that is
# still granted for processes owned by the same user.
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

_TITLE_BUFFER = 512
_IMAGE_BUFFER = 1024


class _Win32:
    """Thin wrapper around the three Win32 calls the focus check needs."""

    def __init__(self):
        from ctypes import wintypes

        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.GetForegroundWindow.argtypes = ()
        self.user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        self.user32.GetWindowThreadProcessId.argtypes = (
            wintypes.HWND,
            ctypes.POINTER(wintypes.DWORD),
        )
        self.user32.GetWindowTextW.restype = ctypes.c_int
        self.user32.GetWindowTextW.argtypes = (
            wintypes.HWND,
            wintypes.LPWSTR,
            ctypes.c_int,
        )

        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.OpenProcess.argtypes = (
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        )
        self.kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        self.kernel32.QueryFullProcessImageNameW.argtypes = (
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        )
        self.kernel32.CloseHandle.restype = wintypes.BOOL
        self.kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    def foreground_window(self):
        return self.user32.GetForegroundWindow()

    def window_pid(self, hwnd):
        pid = ctypes.c_ulong(0)
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)

    def process_image_name(self, pid):
        """Full image path of ``pid``, or None when it cannot be opened."""
        handle = self.kernel32.OpenProcess(
            PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid)
        )
        if not handle:
            return None
        try:
            size = ctypes.c_ulong(_IMAGE_BUFFER)
            buffer = ctypes.create_unicode_buffer(_IMAGE_BUFFER)
            ok = self.kernel32.QueryFullProcessImageNameW(
                handle, 0, buffer, ctypes.byref(size)
            )
            if not ok:
                return None
            return buffer.value or None
        finally:
            self.kernel32.CloseHandle(handle)

    def window_title(self, hwnd):
        buffer = ctypes.create_unicode_buffer(_TITLE_BUFFER)
        length = self.user32.GetWindowTextW(hwnd, buffer, _TITLE_BUFFER)
        return buffer.value[:length] if length > 0 else ""


class FocusMonitor:
    """Answer "is CS2 the foreground window?" with a small per-pid cache.

    Only the foreground window is inspected, and the process image name is
    looked up once per foreground process, so polling this every few hundred
    milliseconds is cheap.
    """

    def __init__(self, process_names=("cs2.exe",), window_titles=("counter-strike 2",)):
        self._process_names = {
            name.strip().lower() for name in process_names if name and name.strip()
        }
        self._window_titles = {
            title.strip().lower() for title in window_titles if title and title.strip()
        }
        self._api = None
        self._cached_pid = None
        self._cached_is_cs2 = False

        if sys.platform != "win32":
            return
        try:
            self._api = _Win32()
        except (OSError, AttributeError) as exc:
            print(f"[Focus] Foreground-window detection is unavailable: {exc}")

    @property
    def supported(self):
        """False when this platform cannot tell which window is focused."""
        return self._api is not None

    def is_cs2_focused(self):
        """True / False, or None when the focused window cannot be identified."""
        if self._api is None:
            return None

        hwnd = self._api.foreground_window()
        if not hwnd:
            return None

        pid = self._api.window_pid(hwnd)
        if pid and pid == self._cached_pid:
            return self._cached_is_cs2

        image = self._api.process_image_name(pid) if pid else None
        if image:
            self._cached_pid = pid
            self._cached_is_cs2 = os.path.basename(image).lower() in self._process_names
            return self._cached_is_cs2

        # The process image is unreadable (CS2 running elevated while this tool
        # is not, for example): the window title needs no access rights, so use
        # it as a fallback.
        title = self._api.window_title(hwnd).strip().lower()
        if not title:
            return None
        return any(title == known or title.startswith(known) for known in self._window_titles)
