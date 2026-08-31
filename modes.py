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