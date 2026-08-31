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