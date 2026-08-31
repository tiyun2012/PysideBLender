import ctypes
import os
import sys

from ctypes import wintypes
from typing import Type

from PySide6 import QtWidgets,QtCore

import shiboken6

from .modes import WindowMode, WindowRecord


# ----------------------------------------------------------------------
# Win32
# ----------------------------------------------------------------------

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

GWL_HWNDPARENT = -8


# ----------------------------------------------------------------------
# Blender HWND
# ----------------------------------------------------------------------

def _get_blender_hwnd() -> int:
    """
    Find Blender's main window using the current process ID.

    The foreground window is deliberately NOT used.
    """

    current_pid = os.getpid()
    candidates = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HWND,
        wintypes.LPARAM,
    )

    @EnumWindowsProc
    def enum_callback(hwnd, lparam):

        if not user32.IsWindowVisible(hwnd):
            return True

        window_pid = wintypes.DWORD()

        user32.GetWindowThreadProcessId(
            hwnd,
            ctypes.byref(window_pid),
        )

        if window_pid.value != current_pid:
            return True

        class_name = ctypes.create_unicode_buffer(256)

        user32.GetClassNameW(
            hwnd,
            class_name,
            256,
        )

        candidates.append(
            (
                int(hwnd),
                class_name.value,
            )
        )

        return True

    user32.EnumWindows(
        enum_callback,
        0,
    )

    # Prefer Blender's GHOST window.
    for hwnd, class_name in candidates:
        if class_name == "GHOST_WindowClass":
            return hwnd

    # Fallback to another visible top-level window belonging
    # to the same Blender process.
    if candidates:
        return candidates[0][0]

    raise RuntimeError(
        f"Could not find Blender HWND for PID {current_pid}"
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

        self.blender_hwnd = _get_blender_hwnd()

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    @staticmethod
    def _is_valid(record: WindowRecord) -> bool:
        """
        Check whether the underlying Qt/C++ object still exists.
        """

        if record is None:
            return False

        if record.window is None:
            return False

        return shiboken6.isValid(record.window)

    # ------------------------------------------------------------------
    # Ownership
    # ------------------------------------------------------------------

    @staticmethod
    def _set_owner(
        child_hwnd: int,
        owner_hwnd: int,
    ):
        """
        Make owner_hwnd the native Windows owner of child_hwnd.
        """

        user32.SetWindowLongPtrW(
            child_hwnd,
            GWL_HWNDPARENT,
            owner_hwnd,
        )

    # ------------------------------------------------------------------
    # Focus
    # ------------------------------------------------------------------

    @staticmethod
    def _focus(window):

        if not window.isVisible():
            window.show()

        window.raise_()
        window.activateWindow()

    # ------------------------------------------------------------------
    # Register
    # ------------------------------------------------------------------

    def _register(
        self,
        key: str,
        window: QtWidgets.QWidget,
        mode: WindowMode,
        hwnd: int,
    ):

        record = WindowRecord(
            key=key,
            window=window,
            mode=mode,
            hwnd=hwnd,
        )

        self.windows[key] = record

        window.destroyed.connect(
            lambda: self._on_destroyed(key)
        )

    # ------------------------------------------------------------------
    # Destroy callback
    # ------------------------------------------------------------------

    def _on_destroyed(self, key):

        self.windows.pop(
            key,
            None,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def show_tool(
        self,
        window_factory: Type[QtWidgets.QWidget],
        key: str,
        mode=WindowMode.BLENDER_OWNED_TOOL,
        **kwargs,
    ):
        """
        Show a tool.

        Existing valid window:
            focus it.

        Missing/dead window:
            create a new one.
        """

        existing = self.windows.get(key)

        # --------------------------------------------------------------
        # Existing window
        # --------------------------------------------------------------

        if existing:

            if self._is_valid(existing):

                self._focus(
                    existing.window
                )

                return existing.window

            # Remove stale record.
            self.windows.pop(
                key,
                None,
            )

        # --------------------------------------------------------------
        # Create window
        # --------------------------------------------------------------

        window = window_factory(
            **kwargs
        )

        # Make it a top-level tool window.
        window.setWindowFlag(
            QtCore.Qt.WindowType.Tool,
            True,
        )

        # Show first so Qt creates the native HWND.
        window.show()

        qt_hwnd = int(
            window.winId()
        )

        # --------------------------------------------------------------
        # Blender ownership
        # --------------------------------------------------------------

        if mode in (
            WindowMode.BLENDER_OWNED_TOOL,
            WindowMode.BLENDER_OWNED_DIALOG,
        ):
            self._set_owner(
                qt_hwnd,
                self.blender_hwnd,
            )

        # --------------------------------------------------------------
        # Register
        # --------------------------------------------------------------

        self._register(
            key=key,
            window=window,
            mode=mode,
            hwnd=qt_hwnd,
        )

        self._focus(window)

        return window

    # ------------------------------------------------------------------
    # Get
    # ------------------------------------------------------------------

    def get_window(self, key):

        record = self.windows.get(key)

        if not record:
            return None

        if not self._is_valid(record):

            self.windows.pop(
                key,
                None,
            )

            return None

        return record.window

    # ------------------------------------------------------------------
    # Is open
    # ------------------------------------------------------------------

    def is_open(self, key):

        return (
            self.get_window(key)
            is not None
        )

    # ------------------------------------------------------------------
    # Close
    # ------------------------------------------------------------------

    def close_tool(self, key):

        record = self.windows.get(key)

        if not record:
            return False

        if self._is_valid(record):
            record.window.close()

        self.windows.pop(
            key,
            None,
        )

        return True

    # ------------------------------------------------------------------
    # Close all
    # ------------------------------------------------------------------

    def close_all(self):

        for key in list(
            self.windows.keys()
        ):
            self.close_tool(key)

    # ------------------------------------------------------------------
    # Debug
    # ------------------------------------------------------------------

    def list_windows(self):

        dead_keys = []

        for key, record in self.windows.items():

            if not self._is_valid(record):
                dead_keys.append(key)

        for key in dead_keys:
            self.windows.pop(
                key,
                None,
            )

        return list(
            self.windows.keys()
        )


# ----------------------------------------------------------------------
# Global manager
# ----------------------------------------------------------------------

_global_manager = None


def get_qt_manager():

    global _global_manager

    if _global_manager is None:

        _global_manager = (
            BlenderQtWindowManager()
        )

    return _global_manager