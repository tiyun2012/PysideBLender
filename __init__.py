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