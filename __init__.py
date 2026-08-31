# Inside blender_qt/__init__.py
_global_manager = None

def get_qt_manager():
    global _global_manager
    if _global_manager is None:
        from .manager import BlenderQtWindowManager
        _global_manager = BlenderQtWindowManager()
    return _global_manager