# Blender PySide6 Window Management Framework

## 1. Purpose

`blender_qt` is a small framework for creating PySide6 tools inside Blender.

Its responsibility is limited to:

- managing Qt windows
- finding Blender's native HWND
- making Qt tools owned by Blender
- preventing duplicate tool windows
- focusing existing tools
- tracking window lifetime

The actual tools contain:

- PySide6 UI
- Blender Python API
- tool/business logic

### Core rule

> **Tools must never contain Win32 code.**

Tools should not use:

```python
ctypes
HWND
SetWindowLongPtrW
SetParent
EnumWindows
GetForegroundWindow
```

All of that belongs inside `manager.py`.

---

# 2. Architecture

```text
                         Blender
                            │
                            ▼
                    ┌────────────────┐
                    │   blender_qt   │
                    └───────┬────────┘
                            │
             ┌──────────────┴──────────────┐
             │                             │
             ▼                             ▼
        Window Manager                Base Window
        ───────────────                ───────────
        HWND discovery                Qt boilerplate
        Win32 ownership               common behavior
        window registry
        lifecycle
             │                             │
             └──────────────┬──────────────┘
                            │
                            ▼
                         Tools
                  ┌─────────┼─────────┐
                  ▼         ▼         ▼
              Animation   Weight   Retarget
```

The dependency direction is:

```text
Tools
  │
  ▼
BlenderToolWindow
  │
  ▼
Qt Manager
  │
  ▼
Win32 / Blender
```

The tools never depend directly on Win32.

---

# 3. Directory Structure

During development, the package can live outside Blender's installation:

```text
D:\Blender\
│
└── blender_qt\
    │
    ├── __init__.py
    ├── manager.py
    ├── modes.py
    ├── base_window.py
    │
    └── tools\
        ├── __init__.py
        └── animation_tool.py
```

Blender only needs:

```text
D:\Blender
```

on `sys.path`.

The framework does not need to be copied into Blender's Python installation.

---

# 4. Window Model

A PySide6 tool is a normal top-level Qt window.

It is **floating in front of Blender**, but it is not globally "always on top."

The desired relationship is:

```text
┌─────────────────────────────────────────────┐
│ Blender                                     │
│                                             │
│                 3D View                     │
│                                             │
│          ┌─────────────────────┐            │
│          │ Animation Tool      │            │
│          │                     │            │
│          │ Bake Keyframes      │            │
│          └─────────────────────┘            │
│                                             │
└─────────────────────────────────────────────┘
```

At the Windows level:

```text
Blender HWND
     │
     │ owns
     ▼
Qt Tool HWND
```

Do **not** use:

```python
WindowStaysOnTopHint
```

as the default mechanism because that can make the tool stay above unrelated applications such as Chrome or Visual Studio.

---

# 5. `modes.py`

Keep window ownership/type separate from "always on top."

For the initial framework, only one mode is required:

```python
from enum import Enum, auto
from dataclasses import dataclass

from PySide6 import QtWidgets


class WindowMode(Enum):
    BLENDER_OWNED_TOOL = auto()
    BLENDER_OWNED_DIALOG = auto()
    INDEPENDENT = auto()


@dataclass
class WindowRecord:
    key: str
    window: QtWidgets.QWidget
    mode: WindowMode
    hwnd: int
```

### Meaning

```text
BLENDER_OWNED_TOOL
    Normal floating Blender tool.

BLENDER_OWNED_DIALOG
    Blender-owned dialog.

INDEPENDENT
    Normal Qt window with no Blender ownership.
```

The framework does not automatically make windows globally topmost.

---

# 6. `base_window.py`

The base window contains only Qt behavior.

It knows nothing about Win32.

```python
from PySide6 import QtWidgets, QtCore


class BlenderToolWindow(QtWidgets.QWidget):
    """
    Base class for Blender PySide6 tools.

    This class contains no Win32 logic.
    """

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

        # Actually destroy the QWidget when the user closes it.
        self.setAttribute(
            QtCore.Qt.WidgetAttribute.WA_DeleteOnClose,
            True,
        )
```

---

# 7. `manager.py`

The manager is the only module that knows about Win32.

It is responsible for:

```text
HWND discovery
    +
Blender ownership
    +
window registry
    +
duplicate prevention
    +
focus
    +
lifecycle
```

```python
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
```

---

# 8. Important Import

Because `manager.py` uses `QtCore`, the import should be:

```python
from PySide6 import QtWidgets, QtCore
```

Therefore the complete import section is:

```python
import ctypes
import os
import sys

from ctypes import wintypes
from typing import Type

from PySide6 import QtWidgets, QtCore

import shiboken6

from .modes import WindowMode, WindowRecord
```

---

# 9. `__init__.py`

Keep `__init__.py` simple.

```python
from .modes import (
    WindowMode,
    WindowRecord,
)

from .base_window import (
    BlenderToolWindow,
)

from .manager import (
    get_qt_manager,
)


__all__ = [
    "WindowMode",
    "WindowRecord",
    "BlenderToolWindow",
    "get_qt_manager",
]
```

Do **not** put aggressive automatic reloading here.

Python module reloading is better handled explicitly during development because Qt objects can survive while Python classes/modules are being replaced.

This avoids a dangerous situation such as:

```text
Old manager
    │
    └── owns old Qt window

reload blender_qt
    │
    ▼
New manager
    │
    └── knows nothing about old window
```

The framework's runtime behavior should be deterministic rather than relying on implicit module reloading.

---

# 10. Example Tool

`tools/animation_tool.py`:

```python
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
            height=180,
        )

        self.build_ui()

    def build_ui(self):

        layout = QtWidgets.QVBoxLayout(self)

        layout.addWidget(
            QtWidgets.QLabel(
                "Animation operations:"
            )
        )

        self.btn_bake = (
            QtWidgets.QPushButton(
                "Bake Keyframes"
            )
        )

        layout.addWidget(
            self.btn_bake
        )

        layout.addStretch()

        self.btn_bake.clicked.connect(
            self.on_bake_clicked
        )

    def on_bake_clicked(self):

        obj = bpy.context.active_object

        if not obj:

            QtWidgets.QMessageBox.warning(
                self,
                "Animation Tool",
                "No object selected!",
            )

            return

        print(
            f"Executing logic on: {obj.name}"
        )

        self.btn_bake.setText(
            f"Processed: {obj.name}"
        )


def show():

    return get_qt_manager().show_tool(
        AnimationTool,
        key=TOOL_KEY,
    )
```

---

# 11. Opening a Tool from Blender

The simplest method is:

```python
from blender_qt.tools.animation_tool import show

show()
```

This is the preferred tool-level API.

The user does not need to know:

```text
HWND
ctypes
WindowMode
shiboken6
window registry
```

---

# 12. Reopening an Existing Tool

Calling:

```python
show()
```

multiple times is safe.

### First call

```text
show()
   │
   ▼
Manager
   │
   ▼
animation_tool exists?
   │
   └── NO
        │
        ▼
 AnimationTool()
        │
        ▼
 register
        │
        ▼
 show
```

### Second call

```text
show()
   │
   ▼
Manager
   │
   ▼
animation_tool exists?
   │
   └── YES
        │
        ▼
 focus existing
```

No duplicate window is created.

---

# 13. Closing and Reopening

If the user closes the window:

```text
Animation Tool
      │
      ▼
User clicks X
      │
      ▼
Qt destroys QWidget
      │
      ▼
destroyed signal
      │
      ▼
Manager removes record
```

Calling:

```python
show()
```

again creates a new instance.

Therefore the same command works for:

```text
open
reopen
focus
recreate
```

without the tool needing to manage any of this itself.

---

# 14. Multiple Tools

Each tool gets its own key.

```python
TOOL_KEY = "animation_tool"
```

Another:

```python
TOOL_KEY = "weight_tool"
```

Another:

```python
TOOL_KEY = "retarget_tool"
```

The manager registry becomes:

```python
{
    "animation_tool": WindowRecord(...),
    "weight_tool": WindowRecord(...),
    "retarget_tool": WindowRecord(...),
}
```

Each tool can therefore be opened independently:

```python
from blender_qt.tools.animation_tool import show as show_animation
from blender_qt.tools.weight_tool import show as show_weight
from blender_qt.tools.retarget_tool import show as show_retarget


show_animation()
show_weight()
show_retarget()
```

---

# 15. Blender Launcher

Because the framework is located at:

```text
D:\Blender\blender_qt
```

Blender needs the directory containing `blender_qt` on `sys.path`.

A simple launcher is:

```python
import sys


PACKAGE_DIR = r"D:\Blender"

if PACKAGE_DIR not in sys.path:
    sys.path.insert(0, PACKAGE_DIR)


from blender_qt.tools.animation_tool import show


show()
```

Run this from Blender's Text Editor.

---

# 16. Development Reloading

During development, the recommended workflow is:

1. Close the current Qt tool.
2. Reload the tool/framework modules.
3. Run the launcher again.

For example:

```python
import sys
import importlib


PACKAGE_DIR = r"D:\Blender"

if PACKAGE_DIR not in sys.path:
    sys.path.insert(0, PACKAGE_DIR)


import blender_qt
import blender_qt.modes
import blender_qt.base_window
import blender_qt.manager
import blender_qt.tools.animation_tool


# Reload dependency order.
importlib.reload(blender_qt.modes)
importlib.reload(blender_qt.base_window)
importlib.reload(blender_qt.manager)
importlib.reload(blender_qt.tools.animation_tool)


from blender_qt.tools.animation_tool import show

show()
```

### Why close first?

Because a live Qt window may still reference a Python class from the previous module version.

The safe development sequence is:

```text
Close old tool
      │
      ▼
Reload modules
      │
      ▼
Import new classes
      │
      ▼
Create new tool
```

This is more predictable than trying to transparently replace classes underneath live Qt objects.

---

# 17. Public API

The framework intentionally exposes only:

```python
from blender_qt import (
    BlenderToolWindow,
    WindowMode,
    WindowRecord,
    get_qt_manager,
)
```

The main manager API is:

```python
manager.show_tool(...)
manager.get_window(...)
manager.is_open(...)
manager.close_tool(...)
manager.close_all(...)
manager.list_windows(...)
```

---

# 18. Example: Full User Workflow

### Open Animation Tool

```python
from blender_qt.tools.animation_tool import show

show()
```

### Run again

```python
show()
```

Result:

```text
Existing Animation Tool
        │
        ▼
     Focus it
```

### Close it

User presses `X`.

### Run again

```python
show()
```

Result:

```text
No existing tool
        │
        ▼
Create AnimationTool
        │
        ▼
Register
        │
        ▼
Show
```

---

# 19. Framework Responsibilities vs Tool Responsibilities

| Responsibility | Framework | Tool |
|---|:---:|:---:|
| PySide6 widgets | | ✓ |
| Layouts | | ✓ |
| Buttons | | ✓ |
| Blender API | | ✓ |
| Animation logic | | ✓ |
| Weight processing | | ✓ |
| HWND discovery | ✓ | |
| Win32 API | ✓ | |
| Blender window ownership | ✓ | |
| Duplicate prevention | ✓ | |
| Focus existing window | ✓ | |
| Window lifecycle | ✓ | |
| Tool identifier | | ✓ |
| Tool-specific behavior | | ✓ |

This boundary should remain strict.

---

# 20. Final Principle

The framework should make this:

```python
show()
```

enough to launch a tool.

The tool developer should think:

```text
"I need to build an Animation Tool."
```

not:

```text
"How do I find Blender's HWND?"
"How do I parent this Qt window?"
"Does the old window still exist?"
"How do I prevent duplicates?"
"How do I focus the old window?"
```

Those are framework problems.

The final architecture is therefore:

```text
                BLENDER
                   │
                   ▼
          blender_qt launcher
                   │
                   ▼
              Tool.show()
                   │
                   ▼
          get_qt_manager()
                   │
                   ▼
       BlenderQtWindowManager
          │       │       │
          │       │       └── lifecycle
          │       └────────── registry
          └────────────────── HWND / ownership
                   │
                   ▼
            BlenderToolWindow
                   │
                   ▼
               Your Tool
```

**The framework owns the window.  
The tool owns the functionality.  
Win32 stays completely inside the framework.**