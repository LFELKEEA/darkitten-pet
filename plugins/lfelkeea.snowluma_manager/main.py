from __future__ import annotations

"""桌宠插件入口：SnowLuma 管理器。"""

import sys
from pathlib import Path

_PLUGIN_DIR = str(Path(__file__).resolve().parent)
_dialog = None


def _ensure_import_path() -> None:
    """宿主只在加载期间把插件目录放进 sys.path，之后打开面板要自己保证。"""
    if _PLUGIN_DIR not in sys.path:
        sys.path.insert(0, _PLUGIN_DIR)


def _ensure_dialog(api, parent=None):
    """复用已创建的面板；被关闭销毁后重新创建。"""
    global _dialog
    dialog = _dialog
    if dialog is not None:
        try:
            dialog.isVisible()  # 能访问说明底层窗口还活着
            return dialog
        except RuntimeError:  # 底层窗口已被销毁
            dialog = None

    _ensure_import_path()
    from lfelkeea_snowluma_manager.ui import SnowLumaDialog

    dialog = SnowLumaDialog(api, parent)

    def forget(*_args):
        global _dialog
        if _dialog is dialog:
            _dialog = None

    dialog.destroyed.connect(forget)
    _dialog = dialog
    return dialog


def _open_manager(api) -> None:
    dialog = _ensure_dialog(api)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()


def setup(api) -> None:
    _ensure_import_path()
    # 让父包进入 sys.modules：宿主恢复 sys.path 后，懒加载的子模块
    # 仍能通过父包的 __path__ 找到。
    import lfelkeea_snowluma_manager  # noqa: F401
    api.add_menu_item("SnowLuma 管理", lambda: _open_manager(api))
    api.log("SnowLuma 管理器已就绪")


def open_settings(api, parent=None):
    """插件管理里的「设置」按钮入口。"""
    return _ensure_dialog(api, parent)


def teardown() -> None:
    global _dialog
    dialog = _dialog
    _dialog = None
    if dialog is not None:
        try:
            dialog.close()
        except Exception:
            pass
    try:
        if _PLUGIN_DIR in sys.path:
            sys.path.remove(_PLUGIN_DIR)
    except ValueError:
        pass
    for name in [
        key
        for key in list(sys.modules)
        if key == "lfelkeea_snowluma_manager"
        or key.startswith("lfelkeea_snowluma_manager.")
    ]:
        sys.modules.pop(name, None)
