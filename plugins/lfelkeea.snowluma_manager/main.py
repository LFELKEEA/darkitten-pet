from __future__ import annotations

"""桌宠插件入口：SnowLuma 管理器。"""

import sys

_dialog = None


def _ensure_dialog(api, parent=None):
    """复用已打开的面板；被关闭后重新创建。"""
    global _dialog
    dialog = _dialog
    try:
        if dialog is not None and dialog.isVisible():
            return dialog
    except RuntimeError:  # 底层窗口已被销毁
        dialog = None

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
    for name in [
        key
        for key in list(sys.modules)
        if key == "lfelkeea_snowluma_manager"
        or key.startswith("lfelkeea_snowluma_manager.")
    ]:
        sys.modules.pop(name, None)
