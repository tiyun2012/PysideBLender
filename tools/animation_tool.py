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