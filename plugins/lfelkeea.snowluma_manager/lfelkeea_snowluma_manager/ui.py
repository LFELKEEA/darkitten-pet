from __future__ import annotations

"""SnowLuma 管理面板：实例列表、启停、更新、WebUI 与账号。"""

import html
import threading
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QClipboard, QCursor, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import discovery, runner, updater, webui

BG = "#171214"
CARD = "#21181c"
CARD_2 = "#2b1f24"
BORDER = "#432a31"
ACCENT = "#bf2b35"
ACCENT_LIGHT = "#e0525b"
TEXT = "#f6ecef"
MUTED = "#a58f95"
OK = "#8ed6a2"
WARN = "#e0b25b"
ERROR = "#e28189"
FONT = "Microsoft YaHei UI"

STYLE = f"""
QDialog {{
    background: transparent;
}}
QFrame#card {{
    background-color: {BG};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame#instance {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QLabel {{
    color: {TEXT};
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
    background: transparent;
}}
QLabel#title {{
    font-size: 17px;
    font-weight: 600;
}}
QLabel#cardTitle {{
    font-size: 14px;
    font-weight: 600;
}}
QLabel#hint {{
    color: {MUTED};
    font-size: 11px;
}}
QLabel#state {{
    font-size: 12px;
    font-weight: 600;
}}
QLabel#section {{
    color: {MUTED};
    font-size: 11px;
    letter-spacing: 1px;
}}
QLineEdit, QComboBox {{
    background-color: #120d0f;
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 9px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QComboBox:focus {{
    border: 1px solid {ACCENT_LIGHT};
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: #1a1316;
    color: {TEXT};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT};
    outline: none;
}}
QCheckBox {{
    color: {TEXT};
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
    spacing: 8px;
    background: transparent;
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {BORDER};
    background: #120d0f;
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border: 1px solid {ACCENT_LIGHT};
}}
QPushButton {{
    background-color: {CARD_2};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 12px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
}}
QPushButton:hover {{
    background-color: #38272d;
}}
QPushButton:disabled {{
    color: #6d5a60;
    background-color: #1c1417;
    border-color: #322126;
}}
QPushButton#primary {{
    background-color: {ACCENT};
    border: 1px solid {ACCENT_LIGHT};
    color: #ffffff;
    font-weight: 600;
}}
QPushButton#primary:hover {{
    background-color: {ACCENT_LIGHT};
}}
QPushButton#ghost {{
    background: transparent;
    border: 1px solid transparent;
    color: {MUTED};
    padding: 5px 9px;
}}
QPushButton#ghost:hover {{
    color: {TEXT};
    background: {CARD_2};
}}
QProgressBar {{
    background-color: #120d0f;
    border: 1px solid {BORDER};
    border-radius: 4px;
    max-height: 8px;
    min-height: 8px;
}}
QProgressBar::chunk {{
    background-color: {ACCENT};
    border-radius: 3px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #4a333a;
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: #63434b;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
"""


def _hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("hint")
    label.setWordWrap(True)
    return label


def _line() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background-color: {BORDER}; border: none;")
    return line


class _DragHeader(QWidget):
    """无边框窗口的拖动区域。"""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._drag_origin = None
        self._window_origin = None
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint()
            self._window_origin = self.window().pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is not None and self._window_origin is not None:
            delta = event.globalPosition().toPoint() - self._drag_origin
            self.window().move(self._window_origin + delta)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_origin = None
        self._window_origin = None
        super().mouseReleaseEvent(event)


class _Bridge(QObject):
    """后台线程 → 主线程的信号桥。"""

    done = Signal(str, object, str)
    progress = Signal(str, int, int, str)


class SnowLumaDialog(QDialog):
    """SnowLuma 管理面板。"""

    def __init__(self, api: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.api = api
        self._plugin_dir = Path(__file__).resolve().parents[1]
        self._data_dir = self._plugin_dir.parents[1]
        self._log_dir = self._plugin_dir / "logs"
        settings_value = getattr(api, "settings", {})
        if callable(settings_value):
            try:
                settings_value = settings_value()
            except Exception:
                settings_value = {}
        self._settings: dict[str, Any] = dict(settings_value or {})
        self._instances: list[discovery.InstanceInfo] = []
        self._online: dict[str, list[dict]] = {}
        self._passwords: dict[str, str] = {}
        self._latest: updater.Release | None = None
        self._latest_checked = False
        self._refreshing = False
        self._busy = False
        self._closing = False
        self._seq = 0
        self._callbacks: dict[str, tuple[Callable | None, Callable | None]] = {}
        self._active_task = ""
        self._bridge = _Bridge(self)
        self._bridge.done.connect(self._on_task_done)
        self._bridge.progress.connect(self._on_task_progress)
        self._load_passwords()

        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("SnowLuma 管理器")
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setMinimumSize(640, 480)

        self._build()
        self._render()

        self._timer = QTimer(self)
        self._timer.setInterval(9000)
        self._timer.timeout.connect(lambda: self._refresh_async(quiet=True))
        self._timer.start()

        self._refresh_async()
        QTimer.singleShot(600, self._check_latest_silent)

    # ---------- 位置与尺寸 ----------

    def _place(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        width = min(900, max(640, area.width() - 80))
        height = min(760, max(480, area.height() - 80))
        self.resize(width, height)
        parent = self.parentWidget()
        if parent is not None and parent.isVisible():
            center = parent.frameGeometry().center()
        else:
            center = area.center()
        x = max(area.left(), min(center.x() - width // 2, area.right() - width + 1))
        y = max(area.top(), min(center.y() - height // 2, area.bottom() - height + 1))
        self.move(x, y)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not getattr(self, "_placed", False):
            self._placed = True
            self._place()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._closing = True
        self._timer.stop()
        super().closeEvent(event)

    # ---------- 布局 ----------

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(0)

        card = QFrame()
        card.setObjectName("card")
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(9)

        header = _DragHeader(card)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("SnowLuma 管理器")
        title.setObjectName("title")
        title_box.addWidget(title)
        title_box.addWidget(
            _hint("下载、启停和更新本机 SnowLuma；打开 WebUI 查看绑定账号。")
        )
        self.state_label = QLabel("")
        self.state_label.setObjectName("state")
        close_btn = QPushButton("×")
        close_btn.setObjectName("ghost")
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(
            f"QPushButton {{ font-size: 16px; color: {MUTED}; background: transparent; border: none; }}"
            f"QPushButton:hover {{ color: #ffffff; background: {ACCENT}; border-radius: 6px; }}"
        )
        close_btn.clicked.connect(self.close)
        header_layout.addLayout(title_box, 1)
        header_layout.addWidget(self.state_label, 0, Qt.AlignmentFlag.AlignVCenter)
        header_layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(header)
        layout.addWidget(_line())

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.edition_combo = QComboBox()
        self.edition_combo.addItem("完整版", "full")
        self.edition_combo.addItem("轻量版", "lite")
        index = self.edition_combo.findData(str(self._settings.get("edition") or "full"))
        self.edition_combo.setCurrentIndex(max(0, index))
        self.download_btn = QPushButton("下载最新版到桌宠目录")
        self.download_btn.setObjectName("primary")
        self.download_btn.clicked.connect(self._download_latest)
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(lambda: self._refresh_async())
        self.add_btn = QPushButton("添加实例路径")
        self.add_btn.clicked.connect(self._add_path)
        self.check_btn = QPushButton("检查最新版本")
        self.check_btn.clicked.connect(lambda: self._check_latest(manual=True))
        self.settings_btn = QPushButton("设置")
        self.settings_btn.setObjectName("ghost")
        self.settings_btn.clicked.connect(self._open_settings)
        toolbar.addWidget(self.edition_combo)
        toolbar.addWidget(self.download_btn)
        toolbar.addStretch(1)
        toolbar.addWidget(self.check_btn)
        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.refresh_btn)
        toolbar.addWidget(self.settings_btn)
        layout.addLayout(toolbar)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        container = QWidget()
        self.instance_layout = QVBoxLayout(container)
        self.instance_layout.setContentsMargins(0, 2, 0, 2)
        self.instance_layout.setSpacing(10)
        self.instance_layout.addStretch(1)
        self.scroll.setWidget(container)
        layout.addWidget(self.scroll, 1)

        layout.addWidget(_line())
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.status_label = _hint("准备就绪。")
        bottom.addWidget(self.status_label, 1)
        hint = _hint("停止/更新前确认；进程按实例目录精确匹配。")
        bottom.addWidget(hint, 0)
        layout.addLayout(bottom)

    # ---------- 后台任务 ----------

    def _run(
        self,
        fn: Callable[[Callable[[int, int, str], None]], Any],
        on_done: Callable[[Any], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        *,
        busy: bool = False,
        status: str = "",
    ) -> None:
        self._seq += 1
        task_id = str(self._seq)
        self._callbacks[task_id] = (on_done, on_error)
        self._active_task = task_id
        if status:
            self._set_status(status)
        if busy:
            self._set_busy(True)

        def report(done: int, total: int, text: str) -> None:
            self._bridge.progress.emit(task_id, int(done), int(total), str(text))

        def target() -> None:
            try:
                result = fn(report)
                self._bridge.done.emit(task_id, result, "")
            except Exception as exc:  # 插件内部错误只影响本次操作
                self._bridge.done.emit(task_id, None, str(exc) or exc.__class__.__name__)

        threading.Thread(target=target, daemon=True, name="snowluma-manager").start()

    def _on_task_progress(self, task_id: str, done: int, total: int, text: str) -> None:
        if task_id != self._active_task or self._closing:
            return
        if text:
            self._set_status(text)
        self.progress.setVisible(True)
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(max(0, min(100, int(done * 100 / total))))
        else:
            self.progress.setRange(0, 0)

    def _on_task_done(self, task_id: str, result: object, error: str) -> None:
        on_done, on_error = self._callbacks.pop(task_id, (None, None))
        if self._closing:
            return
        if error:
            if on_error is not None:
                on_error(error)
            else:
                self._set_busy(False)
                self._set_status(f"操作失败：{error}")
                QMessageBox.warning(self, "操作失败", error)
            return
        if on_done is not None:
            try:
                on_done(result)
            except Exception as exc:
                self._set_status(f"界面处理失败：{exc}")
        else:
            self._set_busy(False)

    def _set_busy(self, busy: bool, status: str = "") -> None:
        self._busy = busy
        for button in (
            self.download_btn,
            self.refresh_btn,
            self.add_btn,
            self.check_btn,
            self.edition_combo,
        ):
            button.setEnabled(not busy)
        if not busy:
            self.progress.setVisible(False)
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
        if status:
            self._set_status(status)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    # ---------- 扫描与渲染 ----------

    def _refresh_async(self, quiet: bool = False) -> None:
        if self._closing or self._refreshing or self._busy:
            return
        self._refreshing = True
        if not quiet:
            self._set_status("正在扫描本机 SnowLuma…")

        def job(report: Callable[[int, int, str], None]):
            return discovery.discover(
                self._data_dir,
                self._settings.get("instance_paths") or [],
                str(self._settings.get("download_dir") or ""),
            )

        def done(instances):
            self._refreshing = False
            self._instances = list(instances or [])
            self._render()
            running = sum(1 for item in self._instances if item.running)
            self._set_status(
                f"找到 {len(self._instances)} 个实例，{running} 个在运行。" if self._instances else "没有找到 SnowLuma，可以点「下载最新版」或添加已有目录。"
            )

        def failed(error):
            self._refreshing = False
            self._set_status(f"扫描失败：{error}")

        self._run(job, done, failed)

    def _render(self) -> None:
        bar = self.scroll.verticalScrollBar()
        position = bar.value()
        while self.instance_layout.count() > 1:
            item = self.instance_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        instances = self._instances
        if not instances:
            empty = QLabel("还没有发现 SnowLuma。\n可以用上方的「下载最新版到桌宠目录」，或者「添加实例路径」。")
            empty.setObjectName("hint")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(140)
            self.instance_layout.insertWidget(0, empty)
        else:
            for index, info in enumerate(instances):
                self.instance_layout.insertWidget(index, self._build_card(info))
        running = sum(1 for item in instances if item.running)
        if instances:
            self.state_label.setText(f"{len(instances)} 个实例 · {running} 个运行中")
            self.state_label.setStyleSheet(f"color: {OK if running else MUTED};")
        else:
            self.state_label.setText("")
        bar.setValue(position)

    def _build_card(self, info: discovery.InstanceInfo) -> QWidget:
        card = QFrame()
        card.setObjectName("instance")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(6)

        # 标题行
        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel(info.title())
        title.setObjectName("cardTitle")
        head.addWidget(title)
        badge = QLabel()
        if info.running:
            pids = ", ".join(str(pid) for pid in (info.running_pids or [info.pid_on_webui]))
            badge.setText(f"运行中 · PID {pids}")
            badge.setStyleSheet(f"color: {OK}; font-size: 11px; font-weight: 600;")
        elif info.pid_on_webui:
            badge.setText(f"端口 {info.webui_port} 被其它进程占用（PID {info.pid_on_webui}）")
            badge.setStyleSheet(f"color: {WARN}; font-size: 11px;")
        else:
            badge.setText("未运行")
            badge.setStyleSheet(f"color: {MUTED}; font-size: 11px;")
        head.addWidget(badge)
        head.addStretch(1)
        update_text = "检查更新"
        if self._latest is not None and updater.is_newer(self._latest.version, info.version):
            update_text = f"更新到 v{self._latest.version}"
        update_btn = QPushButton(update_text)
        if update_text.startswith("更新"):
            update_btn.setObjectName("primary")
        update_btn.clicked.connect(lambda _=False, path=info.path: self._update(path))
        head.addWidget(update_btn)
        layout.addLayout(head)

        # 路径与端口
        path_label = QLabel(str(info.path))
        path_label.setObjectName("hint")
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(path_label)
        meta_parts = [f"WebUI {info.webui_url}"]
        if not info.has_node_exe and not info.node_on_path:
            meta_parts.append("缺少 node.exe（轻量版需要安装 Node.js）")
        if info.consent:
            meta_parts.append("已同意协议")
        meta = QLabel(" · ".join(meta_parts))
        meta.setObjectName("hint")
        layout.addWidget(meta)

        # 账号
        accounts_box = QVBoxLayout()
        accounts_box.setSpacing(2)
        if info.accounts:
            for account in info.accounts:
                online = self._online_account(info.path, account.uin)
                if online:
                    account.nickname = str(online.get("nickname") or "")
                    account.online = True
                else:
                    account.nickname = ""
                    account.online = False
                row = QLabel("账号 " + account.summary())
                if online:
                    row.setStyleSheet(f"color: {OK}; font-size: 11px;")
                else:
                    row.setStyleSheet(f"color: {MUTED}; font-size: 11px;")
                accounts_box.addWidget(row)
        else:
            empty = QLabel("还没有配置 OneBot 账号（打开 WebUI 登录 QQ 后会自动生成）。")
            empty.setObjectName("hint")
            accounts_box.addWidget(empty)
        for online in self._online.get(str(info.path), []):
            uin = str(online.get("uin") or "")
            if any(account.uin == uin for account in info.accounts):
                continue
            row = QLabel(f"在线 {uin} · {html.escape(str(online.get('nickname') or ''))}")
            row.setStyleSheet(f"color: {OK}; font-size: 11px;")
            accounts_box.addWidget(row)
        layout.addLayout(accounts_box)

        # 账号读取行
        if info.accounts or info.running:
            read_row = QHBoxLayout()
            read_row.setSpacing(6)
            password = QLineEdit()
            password.setEchoMode(QLineEdit.EchoMode.Password)
            password.setPlaceholderText("WebUI 密码（可选，填了才能显示在线昵称）")
            password.setText(self._passwords.get(str(info.path), ""))
            password.textChanged.connect(
                lambda text, path=info.path: self._passwords.__setitem__(str(path), text)
            )
            read_btn = QPushButton("读取账号")
            read_btn.clicked.connect(
                lambda _=False, path=info.path, edit=password: self._read_accounts(path, edit)
            )
            read_row.addWidget(password, 1)
            read_row.addWidget(read_btn)
            initial = discovery.read_initial_password(info.path)
            if initial:
                copy_btn = QPushButton("复制日志初始密码")
                copy_btn.setObjectName("ghost")
                copy_btn.setToolTip(f"launch.log 里的初始密码：{initial}")
                copy_btn.clicked.connect(
                    lambda _=False, value=initial: self._copy(value, "初始密码已复制（如果改过密码，这条已失效）")
                )
                read_row.addWidget(copy_btn)
            layout.addLayout(read_row)

        # 操作按钮
        actions = QHBoxLayout()
        actions.setSpacing(6)
        open_btn = QPushButton("打开网页")
        open_btn.setObjectName("primary")
        open_btn.setEnabled(bool(info.running))
        open_btn.clicked.connect(lambda _=False, info=info: self._open_webui(info))
        actions.addWidget(open_btn)

        if info.running:
            stop_btn = QPushButton("停止")
            stop_btn.clicked.connect(lambda _=False, path=info.path: self._stop(path))
            actions.addWidget(stop_btn)
        else:
            start_btn = QPushButton("启动")
            start_btn.setEnabled(info.can_run)
            start_btn.clicked.connect(lambda _=False, path=info.path: self._start(path))
            actions.addWidget(start_btn)

        dir_btn = QPushButton("打开目录")
        dir_btn.clicked.connect(
            lambda _=False, path=info.path: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        )
        actions.addWidget(dir_btn)

        log_btn = QPushButton("日志")
        log_btn.clicked.connect(lambda _=False, info=info: self._open_log(info))
        actions.addWidget(log_btn)

        if str(info.discovered_by) == "设置":
            remove_btn = QPushButton("移除路径")
            remove_btn.setObjectName("ghost")
            remove_btn.clicked.connect(lambda _=False, path=info.path: self._remove_path(path))
            actions.addWidget(remove_btn)

        actions.addStretch(1)
        layout.addLayout(actions)
        return card

    def _online_account(self, path: Path, uin: str) -> dict | None:
        for item in self._online.get(str(path), []):
            if str(item.get("uin") or "") == str(uin):
                return item
        return None

    def _instance_by_path(self, path: Path) -> discovery.InstanceInfo | None:
        for info in self._instances:
            if info.path == Path(path):
                return info
        return None

    # ---------- 打开网页 / 目录 / 日志 ----------

    def _open_webui(self, info: discovery.InstanceInfo) -> None:
        QDesktopServices.openUrl(QUrl(info.webui_url))
        self._set_status(f"已在浏览器打开 {info.webui_url}")

    def _open_log(self, info: discovery.InstanceInfo) -> None:
        candidates = [info.launch_log, self._log_dir / (info.path.name.replace(" ", "_") + ".log")]
        for candidate in candidates:
            if candidate.is_file():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(candidate)))
                return
        QMessageBox.information(self, "没有日志", "这个实例还没有 launch.log 或启动日志。")

    def _copy(self, text: str, message: str) -> None:
        clipboard: QClipboard = QApplication.clipboard()
        clipboard.setText(str(text))
        self._set_status(message)

    # ---------- 启动 / 停止 ----------

    def _start(self, path: Path) -> None:
        info = self._instance_by_path(path)
        if info is None or self._busy:
            return
        self._set_busy(True, f"正在启动 {info.title()}…")

        def job(report: Callable[[int, int, str], None]):
            started = runner.start_instance(info.path, self._log_dir)
            report(0, 0, f"已启动 PID {started.pid}，等待 WebUI 就绪…")
            ready = runner.wait_ready(info.webui_host, info.webui_port, timeout=45)
            return started, ready

        def done(result):
            started, ready = result
            self._set_busy(False)
            if ready:
                self._set_status(f"已启动（PID {started.pid}），WebUI 已就绪。")
                if self.api is not None:
                    try:
                        self.api.say("SnowLuma 已经启动了，去网页里扫码登录吧。", 5000)
                    except Exception:
                        pass
            else:
                self._set_status(
                    f"已启动（PID {started.pid}），但 WebUI 还没就绪；日志：{started.log_path}"
                )
            self._refresh_async(quiet=True)

        self._run(job, done, self._job_error)

    def _stop(self, path: Path) -> None:
        info = self._instance_by_path(path)
        if info is None or self._busy:
            return
        note = ""
        bridge_settings = discovery.qq_bridge_settings(self._data_dir)
        if bridge_settings.get("auto_start_snowluma"):
            note = "\n\n注意：QQ 桥接插件开着「自动启动 SnowLuma」，停止后它可能会重新拉起这个实例。"
        answer = QMessageBox.question(
            self,
            "停止 SnowLuma",
            f"要停止 {info.title()} 吗？\n\n目录：{info.path}\n"
            f"启动的 QQ 机器人会掉线，端口 {info.webui_port} 会被释放。{note}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True, f"正在停止 {info.title()}…")

        def job(report: Callable[[int, int, str], None]):
            return runner.stop_instance(info.path, info.webui_host, info.webui_port)

        def done(result):
            ok, message = result
            self._set_busy(False)
            self._set_status(message)
            if not ok:
                QMessageBox.warning(self, "停止失败", message)
            self._refresh_async(quiet=True)

        self._run(job, done, self._job_error)

    # ---------- 账号 ----------

    def _read_accounts(self, path: Path, password_edit: QLineEdit) -> None:
        info = self._instance_by_path(path)
        if info is None:
            return
        password = password_edit.text()
        if not password:
            self._set_status("先在输入框里填这个实例的 WebUI 密码。初始密码可以在 launch.log 里找到。")
            return
        if not info.running:
            self._set_status("实例没有在运行，先启动它再读取在线账号。")
            return
        self._set_status("正在登录 WebUI 读取账号…")

        def job(report: Callable[[int, int, str], None]):
            return webui.fetch_accounts(info.webui_host, info.webui_port, password)

        def done(result):
            accounts, error = result
            if error:
                self._set_status(f"读取账号失败：{error}")
                QMessageBox.warning(self, "读取账号失败", error)
                return
            self._online[str(info.path)] = accounts
            self._remember_password(info.path, password)
            self._set_status(f"读到 {len(accounts)} 个在线账号。")
            self._render()

        self._run(job, done, self._job_error)

    def _remember_password(self, path: Path, password: str) -> None:
        if not self._settings.get("remember_passwords"):
            return
        try:
            store = self.api.storage if self.api is not None else {}
            passwords = store.setdefault("passwords", {})
            passwords[str(path)] = password
            self.api.save_storage()
        except Exception:
            pass

    def _load_passwords(self) -> None:
        if not self._settings.get("remember_passwords"):
            return
        try:
            store = self.api.storage if self.api is not None else {}
            values = store.get("passwords")
            if isinstance(values, dict):
                self._passwords.update({str(key): str(value) for key, value in values.items()})
        except Exception:
            pass

    # ---------- 更新与下载 ----------

    def _mirror(self) -> str:
        return str(self._settings.get("mirror") or "auto")

    def _download_dir(self) -> Path:
        text = str(self._settings.get("download_dir") or "").strip()
        return Path(text) if text else (self._data_dir / "snowluma")

    def _package_dir(self) -> Path:
        """发行包缓存放在插件目录里，避免和安装目录混在一起。"""
        return self._plugin_dir / "packages"

    def _check_latest_silent(self) -> None:
        if self._busy or self._latest_checked or self._closing:
            return
        self._check_latest()

    def _check_latest(self, manual: bool = False) -> None:
        if self._busy:
            return
        self._latest_checked = True
        if manual:
            self._set_status("正在查询最新版本…")

        def job(report: Callable[[int, int, str], None]):
            return updater.fetch_latest_release(self._mirror())

        def done(release: updater.Release):
            self._latest = release
            self._render()
            newest = [info for info in self._instances if updater.is_newer(release.version, info.version)]
            if manual:
                if newest:
                    self._set_status(f"最新版本 v{release.version}，{len(newest)} 个实例可以更新。")
                else:
                    self._set_status(f"最新版本 v{release.version}，本机实例都是最新的。")

        def failed(error: str):
            if manual:
                self._set_status(f"查询最新版本失败：{error}")
                QMessageBox.warning(self, "查询失败", error)

        self._run(job, done, failed)

    def _update(self, path: Path) -> None:
        info = self._instance_by_path(path)
        if info is None or self._busy:
            return
        if self._latest is None or not updater.is_newer(self._latest.version, info.version):
            self._check_latest(manual=True)
            return
        release = self._latest
        # 自带 node.exe 或系统也没有 node 时用完整版；只有系统 node 才保持轻量。
        edition = "lite" if (not info.has_node_exe and info.node_on_path) else "full"
        answer = QMessageBox.question(
            self,
            "更新 SnowLuma",
            f"把实例更新到 v{release.version}？\n\n目录：{info.path}\n"
            f"当前版本：v{info.version or '未知'}\n"
            f"发行包：{'完整版' if edition == 'full' else '轻量版'}\n\n"
            "会先停止正在运行的实例，然后只替换程序文件；config、data、日志都会保留。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True, f"正在更新 {info.title()}…")
        target_dir = self._package_dir()
        backup = bool(self._settings.get("backup_before_update", True))

        def job(report: Callable[[int, int, str], None]):
            if info.running:
                report(0, 0, "正在停止实例…")
                ok, message = runner.stop_instance(info.path, info.webui_host, info.webui_port)
                if not ok:
                    raise updater.UpdateError(message)
            report(0, 0, f"正在下载 v{release.version}…")
            package = updater.download_release(
                release,
                edition,
                target_dir,
                self._mirror(),
                progress=lambda done, total: report(done, total, "正在下载发行包"),
            )
            report(0, 0, "正在替换文件…")
            return updater.install_package(
                info.path,
                package,
                backup=backup,
                progress=lambda label, percent: report(0, 0, label),
            )

        def done(result: dict):
            self._set_busy(False)
            from_version = result.get("from_version") or info.version or "未知"
            to_version = result.get("to_version") or release.version
            self._set_status(f"已从 v{from_version} 更新到 v{to_version}。")
            backup_dir = result.get("backup_dir") or ""
            text = f"更新完成：v{from_version} → v{to_version}。"
            if backup_dir:
                text += f"\n\n旧文件备份在：{backup_dir}"
            text += "\n\n可以点「启动」重新运行实例。"
            QMessageBox.information(self, "更新完成", text)
            if self.api is not None:
                try:
                    self.api.say("SnowLuma 更新好了，重新启动就能用。", 5000)
                except Exception:
                    pass
            self._refresh_async(quiet=True)

        self._run(job, done, self._job_error)

    def _download_latest(self) -> None:
        if self._busy:
            return
        edition = str(self.edition_combo.currentData() or "full")
        target = self._download_dir()
        cache = self._package_dir()
        self._set_busy(True, "正在查询最新版本…")

        def job(report: Callable[[int, int, str], None]):
            release = updater.fetch_latest_release(self._mirror())
            report(0, 0, f"正在下载 v{release.version}（{'完整版' if edition == 'full' else '轻量版'}）…")
            package = updater.download_release(
                release,
                edition,
                cache,
                self._mirror(),
                progress=lambda done, total: report(done, total, "正在下载发行包"),
            )
            updater.clean_old_packages(cache, keep=package)
            return release, package

        def done(result):
            release, package = result
            self._latest = release
            self._install_downloaded(release, package, target, edition)

        self._run(job, done, self._job_error)

    def _install_downloaded(
        self,
        release: updater.Release,
        package: Path,
        target: Path,
        edition: str,
    ) -> None:
        is_instance = (target / "index.mjs").is_file()
        answer = QMessageBox.question(
            self,
            "安装 SnowLuma",
            f"下载完成：v{release.version}（{edition == 'full' and '完整版' or '轻量版'}）\n"
            f"文件：{package}\n\n"
            + (
                f"目标目录已经是一个 SnowLuma 实例：\n{target}\n\n"
                "要就地更新它吗？config、data 和日志会保留。"
                if is_instance
                else f"要解压到桌宠目录吗？\n{target}"
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self._set_busy(False)
            self._set_status(f"安装包已保存：{package}")
            return

        def job(report: Callable[[int, int, str], None]):
            if is_instance:
                ok, message = runner.stop_instance(target)
                if not ok:
                    raise updater.UpdateError(message)
                return updater.install_package(
                    target,
                    package,
                    backup=bool(self._settings.get("backup_before_update", True)),
                    progress=lambda label, percent: report(0, 0, label),
                )
            updater.extract_new(target, package, progress=lambda label, percent: report(0, 0, label))
            return {"target": str(target)}

        def done(result):
            self._set_busy(False)
            self._set_status(f"SnowLuma v{release.version} 已放到 {target}")
            QMessageBox.information(
                self,
                "完成",
                f"SnowLuma v{release.version} 已安装到：\n{target}\n\n"
                "面板里的实例列表会自动刷新；点「启动」后打开网页扫码登录 QQ。",
            )
            self._refresh_async(quiet=True)

        self._run(job, done, self._job_error)

    # ---------- 路径与设置 ----------

    def _add_path(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择 SnowLuma 目录", str(Path.home()))
        if not folder:
            return
        info = discovery.inspect(Path(folder), "设置")
        if info is None:
            QMessageBox.warning(
                self,
                "不是 SnowLuma 目录",
                "这个目录里没有 index.mjs / release.json，看起来不是 SnowLuma 实例。",
            )
            return
        paths = list(self._settings.get("instance_paths") or [])
        text = str(info.path)
        if text not in paths:
            paths.append(text)
            self._settings["instance_paths"] = paths
            self.api.save_settings({"instance_paths": paths})
        self._refresh_async()

    def _remove_path(self, path: Path) -> None:
        paths = [item for item in (self._settings.get("instance_paths") or []) if Path(item) != path]
        self._settings["instance_paths"] = paths
        self.api.save_settings({"instance_paths": paths})
        self._instances = [info for info in self._instances if info.path != path]
        self._render()
        self._set_status(f"已从设置里移除 {path}（文件没有删除）。")

    def _open_settings(self) -> None:
        dialog = _SettingsDialog(self, dict(self._settings))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            values = dialog.values()
            self._settings.update(values)
            self.api.save_settings(values)
            if not self._settings.get("remember_passwords"):
                try:
                    self.api.storage.pop("passwords", None)
                    self.api.save_storage()
                except Exception:
                    pass
            self.edition_combo.setCurrentIndex(
                max(0, self.edition_combo.findData(str(self._settings.get("edition") or "full")))
            )
            self._latest_checked = False
            self._refresh_async()
            self._set_status("设置已保存。")

    def _job_error(self, error: str) -> None:
        self._set_busy(False)
        self._set_status(f"操作失败：{error}")
        QMessageBox.warning(self, "操作失败", error)


class _SettingsDialog(QDialog):
    """插件设置。"""

    def __init__(self, parent: QWidget, settings: dict[str, Any]) -> None:
        super().__init__(parent)
        self.setWindowTitle("SnowLuma 管理器设置")
        self.setMinimumWidth(480)
        # 主面板靠 QFrame#card 上色；设置窗是普通窗口，需要自己的深色底。
        self.setStyleSheet(
            STYLE
            + f"""
QDialog {{
    background-color: {BG};
}}
"""
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(8)

        self.download_edit = QLineEdit(str(settings.get("download_dir") or ""))
        self.download_edit.setPlaceholderText("留空则使用桌宠目录下的 snowluma 文件夹")
        browse = QPushButton("浏览")
        browse.clicked.connect(self._browse)
        download_row = QHBoxLayout()
        download_row.addWidget(self.download_edit, 1)
        download_row.addWidget(browse)
        download_wrap = QWidget()
        download_wrap.setLayout(download_row)
        form.addRow("下载目录", download_wrap)

        self.mirror_combo = QComboBox()
        self.mirror_combo.addItem("自动（直连失败时走镜像）", "auto")
        self.mirror_combo.addItem("只用 GitHub 直连", "direct")
        for prefix in updater.MIRRORS:
            self.mirror_combo.addItem(prefix, prefix)
        index = self.mirror_combo.findData(str(settings.get("mirror") or "auto"))
        self.mirror_combo.setCurrentIndex(max(0, index))
        form.addRow("下载源", self.mirror_combo)

        self.backup_check = QCheckBox("更新前把旧程序文件备份到 .snowluma-backup")
        self.backup_check.setChecked(bool(settings.get("backup_before_update", True)))
        form.addRow("", self.backup_check)

        self.remember_check = QCheckBox("记住 WebUI 密码（明文保存在桌宠的插件存储里）")
        self.remember_check.setChecked(bool(settings.get("remember_passwords", False)))
        form.addRow("", self.remember_check)

        layout.addLayout(form)
        layout.addWidget(
            _hint(
                "提示：下载和更新走 GitHub Release，国内网络失败时自动换镜像。"
                "更新只替换程序文件，config、data 和日志都会保留；停止实例前会先确认。"
            )
        )
        layout.addStretch(1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        save = QPushButton("保存")
        save.setObjectName("primary")
        save.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择下载目录", str(Path.home()))
        if folder:
            self.download_edit.setText(folder)

    def values(self) -> dict[str, Any]:
        return {
            "download_dir": self.download_edit.text().strip(),
            "mirror": str(self.mirror_combo.currentData() or "auto"),
            "backup_before_update": self.backup_check.isChecked(),
            "remember_passwords": self.remember_check.isChecked(),
        }
