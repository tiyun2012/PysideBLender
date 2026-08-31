import ctypes
import os
import sys

from ctypes import wintypes

from PySide6 import QtWidgets, QtCore
import shiboken6

from .modes import WindowMode, WindowRecord
from .theme import DARK_THEME


user32 = ctypes.windll.user32

GWL_HWNDPARENT = -8


# ----------------------------------------------------------------------
# Blender HWND
# ----------------------------------------------------------------------

def _get_blender_hwnd():

    pid = os.getpid()
    candidates = []

    @ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HWND,
        wintypes.LPARAM,
    )
    def callback(hwnd, _):

        if not user32.IsWindowVisible(hwnd):
            return True

        window_pid = wintypes.DWORD()

        user32.GetWindowThreadProcessId(
            hwnd,
            ctypes.byref(window_pid),
        )

        if window_pid.value != pid:
            return True

        buffer = ctypes.create_unicode_buffer(256)

        user32.GetClassNameW(
            hwnd,
            buffer,
            256,
        )

        candidates.append(
            (hwnd, buffer.value)
        )

        return True

    user32.EnumWindows(callback, 0)

    for hwnd, class_name in candidates:
        if class_name == "GHOST_WindowClass":
            return int(hwnd)

    if candidates:
        return int(candidates[0][0])

    raise RuntimeError(
        f"Could not find Blender HWND for PID {pid}"
    )


# ----------------------------------------------------------------------
# Manager
# ----------------------------------------------------------------------

class BlenderQtWindowManager:

    def __init__(self):

        self.windows = {}

        self.app = (
            QtWidgets.QApplication.instance()
            or QtWidgets.QApplication(sys.argv)
        )

        self.app.setStyleSheet(DARK_THEME)

        self.blender_hwnd = _get_blender_hwnd()

    # ------------------------------------------------------------------

    def _is_valid(self, record):

        return (
            record is not None
            and record.window is not None
            and shiboken6.isValid(record.window)
        )

    # ------------------------------------------------------------------

    def _set_owner(self, child_hwnd):

        user32.SetWindowLongPtrW(
            child_hwnd,
            GWL_HWNDPARENT,
            self.blender_hwnd,
        )

    # ------------------------------------------------------------------

    def _focus(self, window):

        window.show()
        window.raise_()
        window.activateWindow()

    # ------------------------------------------------------------------

    def show_tool(
        self,
        window_class,
        key,
        **kwargs,
    ):

        record = self.windows.get(key)

        # Existing window
        if record:

            if self._is_valid(record):
                self._focus(record.window)
                return record.window

            self.windows.pop(key, None)

        # Create
        window = window_class(**kwargs)

        window.setWindowFlags(
            QtCore.Qt.WindowType.Window
            | QtCore.Qt.WindowType.Tool
        )

        window.show()

        # Force native HWND creation
        hwnd = int(window.winId())

        # Make Blender the native owner
        self._set_owner(hwnd)

        # Register
        self.windows[key] = WindowRecord(
            key=key,
            window=window,
            mode=WindowMode.BLENDER_OWNED_TOOL,
            hwnd=hwnd,
        )

        self._focus(window)

        return window

    # ------------------------------------------------------------------

    def close_all(self):

        for record in list(self.windows.values()):

            if self._is_valid(record):
                record.window.close()

        self.windows.clear()


# ----------------------------------------------------------------------
# Persistent singleton
# ----------------------------------------------------------------------

if "_global_manager" not in globals():
    _global_manager = None


def get_qt_manager():

    global _global_manager

    if _global_manager is None:
        _global_manager = BlenderQtWindowManager()

    return _global_manager