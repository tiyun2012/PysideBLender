Blender PySide6 Window Framework
1. Directory

Place the package outside Blender's installation:

D:\Blender\
│
└── blender_qt\
    │
    ├── __init__.py
    ├── manager.py
    ├── modes.py
    ├── base_window.py
    ├── theme.py
    │
    └── tools\
        ├── __init__.py
        ├── animation_tool.py
        ├── weight_tool.py
        └── retarget_tool.py

Add:

D:\Blender

to sys.path.

2. modes.py
from enum import Enum, auto
from dataclasses import dataclass


class WindowMode(Enum):
    BLENDER_OWNED_TOOL = auto()
    ALWAYS_ON_TOP = auto()
    NORMAL = auto()


@dataclass
class WindowRecord:
    key: str
    window: object
    mode: WindowMode
    hwnd: int
3. theme.py

Keep all visual styling here.

DARK_THEME = """
QWidget {
    background-color: #2b2b2b;
    color: #dcdcdc;
    font-size: 13px;
}

QLabel {
    background: transparent;
    color: #dcdcdc;
}

QPushButton {
    background-color: #3a3a3a;
    color: #eeeeee;
    border: 1px solid #555555;
    border-radius: 3px;
    padding: 6px 12px;
}

QPushButton:hover {
    background-color: #4a4a4a;
}

QPushButton:pressed {
    background-color: #252525;
}

QLineEdit,
QTextEdit,
QPlainTextEdit,
QSpinBox,
QDoubleSpinBox,
QComboBox {
    background-color: #202020;
    color: #eeeeee;
    border: 1px solid #505050;
    border-radius: 3px;
    padding: 4px;
}

QComboBox QAbstractItemView {
    background-color: #2b2b2b;
    color: #eeeeee;
    selection-background-color: #4772a8;
}

QCheckBox {
    background: transparent;
    color: #dcdcdc;
}
"""
4. base_window.py

This contains no Win32 code and no theme code.

from PySide6 import QtWidgets, QtCore


class BlenderToolWindow(QtWidgets.QWidget):

    def __init__(
        self,
        title="Blender Tool",
        width=400,
        height=300,
        parent=None,
    ):
        super().__init__(parent)

        self.setWindowTitle(title)
        self.resize(width, height)

        self.setAttribute(
            QtCore.Qt.WidgetAttribute.WA_DeleteOnClose,
            True,
        )

Every tool inherits this:

class MyTool(BlenderToolWindow):
    ...
5. manager.py

This is the only file containing Win32 logic.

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
Why this singleton code matters

This:

if "_global_manager" not in globals():
    _global_manager = None

is intentional.

When Python executes:

importlib.reload(manager)

the module dictionary is reused.

Therefore the existing manager isn't automatically replaced with:

_global_manager = None

This is important for Blender development/reloading.

6. __init__.py

Keep the public API small.

import importlib

from . import theme
from . import modes
from . import base_window
from . import manager

from .theme import DARK_THEME
from .modes import WindowMode, WindowRecord
from .base_window import BlenderToolWindow
from .manager import get_qt_manager


def reload():

    manager_instance = manager.get_qt_manager()

    # Close old Qt windows first.
    manager_instance.close_all()

    # Reload framework dependencies.
    importlib.reload(theme)
    importlib.reload(modes)
    importlib.reload(base_window)
    importlib.reload(manager)

    # Refresh public references.
    globals()["DARK_THEME"] = theme.DARK_THEME
    globals()["WindowMode"] = modes.WindowMode
    globals()["WindowRecord"] = modes.WindowRecord
    globals()["BlenderToolWindow"] = (
        base_window.BlenderToolWindow
    )
    globals()["get_qt_manager"] = (
        manager.get_qt_manager
    )

    print("[blender_qt] Framework reloaded.")


__all__ = [
    "DARK_THEME",
    "WindowMode",
    "WindowRecord",
    "BlenderToolWindow",
    "get_qt_manager",
    "reload",
]
7. Example tool

tools/animation_tool.py

import bpy

from PySide6 import QtWidgets

from blender_qt import (
    BlenderToolWindow,
    get_qt_manager,
)


TOOL_KEY = "animation_tool"


class AnimationTool(BlenderToolWindow):

    def __init__(self):

        super().__init__(
            title="Animation Tool",
            width=300,
            height=160,
        )

        self._build_ui()

    def _build_ui(self):

        layout = QtWidgets.QVBoxLayout(self)

        layout.addWidget(
            QtWidgets.QLabel(
                "Animation operations:"
            )
        )

        self.bake_button = (
            QtWidgets.QPushButton(
                "Bake Keyframes"
            )
        )

        layout.addWidget(
            self.bake_button
        )

        self.bake_button.clicked.connect(
            self._on_bake
        )

    def _on_bake(self):

        obj = bpy.context.active_object

        if not obj:
            QtWidgets.QMessageBox.warning(
                self,
                "Animation Tool",
                "No object selected.",
            )
            return

        print(
            f"Processing: {obj.name}"
        )

        self.bake_button.setText(
            f"Processed: {obj.name}"
        )


def show():

    return get_qt_manager().show_tool(
        AnimationTool,
        key=TOOL_KEY,
    )

Notice the tool contains:

No ctypes
No HWND
No Win32
No stylesheet
No singleton

Only:

UI + Blender logic
8. Calling the tool from Blender

Your Blender Text Editor launcher should be:

import sys
import importlib

PACKAGE_DIR = r"D:\Blender"

if PACKAGE_DIR not in sys.path:
    sys.path.insert(0, PACKAGE_DIR)


import blender_qt
import blender_qt.tools.animation_tool as tool


# Reload framework.
blender_qt.reload()

# Reload this tool.
importlib.reload(tool)

# Show tool.
tool.show()

Press Run Script repeatedly.

The workflow is:

Run Script
    │
    ▼
blender_qt.reload()
    │
    ├── close old windows
    ├── reload theme
    ├── reload modes
    ├── reload base_window
    └── reload manager
    │
    ▼
reload animation_tool
    │
    ▼
tool.show()
    │
    ├── existing? → focus it
    │
    └── not existing? → create it
9. Calling multiple tools

Each tool has the same API:

tool.show()

For example:

import blender_qt.tools.animation_tool as animation_tool
import blender_qt.tools.weight_tool as weight_tool
import blender_qt.tools.retarget_tool as retarget_tool

animation_tool.show()
weight_tool.show()
retarget_tool.show()

Each has its own key:

TOOL_KEY = "animation_tool"
TOOL_KEY = "weight_tool"
TOOL_KEY = "retarget_tool"

Therefore they can all remain open simultaneously:

Blender
│
├── Animation Tool
├── Weight Tool
└── Retarget Tool

and clicking Animation Tool again doesn't create another copy—it focuses the existing one.

Final architecture
                         Blender
                            │
                            ▼
                    blender_qt.reload()
                            │
              ┌─────────────┴─────────────┐
              │                           │
        Framework                     Tools
              │                           │
       ┌──────┼──────┐             ┌──────┼──────┐
       ▼      ▼      ▼             ▼      ▼      ▼
     theme  base   manager       Anim   Weight Retarget
              │      │
              │      └── Win32 / HWND
              │
              └── QWidget base

The public framework API stays intentionally small:

from blender_qt import (
    BlenderToolWindow,
    get_qt_manager,
    reload,
)

And each individual tool exposes only:

tool.show()

This is the version I would use as the baseline before adding more features such as dialogs, modeless windows, per-tool state persistence, or Blender-area-aware parenting.