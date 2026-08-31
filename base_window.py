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