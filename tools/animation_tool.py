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