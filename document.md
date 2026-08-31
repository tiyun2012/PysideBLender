Blender PySide6 Window Management ArchitectureThis document outlines the recommended production architecture for a PySide6 window management framework within Blender. The primary goal is separation of concerns: your Qt tools should know about Blender UI, but they should be completely isolated from the underlying Windows API (Win32) logic.1. Recommended Directory StructureBy organizing your code into a dedicated Python package (blender_qt), you create a clean boundary between framework logic and tool development.Plaintextblender_qt/
│
├── __init__.py              # Exposes public API (e.g., get_qt_manager, BlenderToolWindow)
│
├── manager.py               # Win32 integration, HWND discovery, window modes
├── modes.py                 # WindowMode Enum definitions
├── base_window.py           # Reusable Qt UI base class (BlenderToolWindow)
│
└── tools/                   # Your actual business logic/tools
    ├── weight_tool.py
    ├── animation_tool.py
    └── retarget_tool.py
2. Separation of ResponsibilitiesEach layer of the architecture has a strict, single responsibility.ModuleResponsibilityWhat it Handlesmanager.pyOS IntegrationHWND discovery, Win32 API calls (ctypes), window ownership, semantic APIs (show_tool(), show_dialog()), and lifecycle tracking.base_window.pyUI BoilerplateReusable Qt behavior. Standardizes window titles, default sizes, close event handling, and common UI helpers via inheritance.tools/*.pyBusiness LogicThe actual tool UI and functionality (buttons, layouts, Blender data processing). Contains zero Win32 code.3. Key Architectural ImprovementsA. The Singleton ManagerInstead of instantiating BlenderQtWindowManager() inside every single tool, the framework should maintain one global manager per Blender session.Because the manager caches Blender's HWND and tracks active windows, reusing it is highly efficient.Python# Inside blender_qt/__init__.py
_global_manager = None

def get_qt_manager():
    global _global_manager
    if _global_manager is None:
        from .manager import BlenderQtWindowManager
        _global_manager = BlenderQtWindowManager()
    return _global_manager
B. Dictionary-Based Window TrackingCurrently, the framework tracks windows using a list (self.windows = []). Upgrading this to a dictionary using a unique tool identifier (key) prevents duplicate windows from opening when a user clicks a tool button multiple times.Python# manager.py conceptually:
self.windows = {}

def show_tool(self, window, key="default"):
    # If tool is already open, just focus it
    if key in self.windows:
        self.windows[key].activateWindow()
        self.windows[key].raise_()
        return

    # Otherwise, register and show it
    self.windows[key] = window
    self._show_internal(window, WindowMode.BLENDER_OWNED_TOOL)
Benefit: If you run a script repeatedly from Blender's Text Editor, it simply brings the existing tool to the front rather than spawning infinite clones.C. The Base Window AbstractionProviding a standardized base class removes boilerplate from the tool scripts.Python# base_window.py
from PySide6 import QtWidgets

class BlenderToolWindow(QtWidgets.QWidget):
    def __init__(self, title="Blender Tool", width=500, height=400, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(width, height)
4. The Developer Experience (Final Implementation)With this architecture in place, creating a new tool becomes incredibly clean. The tool developer only needs to subclass the base window, build their UI, and pass it to the global manager.Notice how the tool script contains absolutely no Windows API logic:Python# tools/weight_tool.py

from PySide6 import QtWidgets
from blender_qt import BlenderToolWindow, get_qt_manager

class WeightTool(BlenderToolWindow):
    def __init__(self):
        # 1. Initialize the standardized base window
        super().__init__(title="Weight Tool", width=600, height=500)
        self.build_ui()

    def build_ui(self):
        # 2. Add actual business logic
        layout = QtWidgets.QVBoxLayout(self)
        button = QtWidgets.QPushButton("Smooth Weights")
        layout.addWidget(button)


# 3. Launch the tool
if __name__ == "__main__":
    manager = get_qt_manager()
    tool = WeightTool()
    
    # The framework automatically handles parenting this safely to Blender
    manager.show_tool(tool, key="weight_tool")
