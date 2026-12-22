from __future__ import annotations

"""QQ 桥接的设置窗口：连接、白名单、人格、记忆、黑话、习惯、空间和诊断。"""

import re
import threading
import time
import urllib.request
from pathlib import Path
from queue import Empty, Queue
from typing import Any

from PySide6.QtCore import Qt, QPoint, QTimer, QUrl, Signal
from PySide6.QtGui import QCursor, QDesktopServices, QGuiApplication, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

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
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 10px;
    background-color: #1a1316;
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 14px;
    margin-right: 4px;
    border-radius: 8px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
}}
QTabBar::tab:selected {{
    background-color: {CARD_2};
    color: {TEXT};
}}
QTabBar::tab:hover {{
    color: {TEXT};
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
    background-color: #120d0f;
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 9px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QPlainTextEdit:focus {{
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
    padding: 7px 14px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
}}
QPushButton:hover {{
    background-color: #38272d;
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
    padding: 6px 9px;
}}
QPushButton#ghost:hover {{
    color: {TEXT};
    background: {CARD_2};
}}
QGroupBox {{
    color: {MUTED};
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 14px;
    padding: 14px 12px 10px 12px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 11px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {MUTED};
}}
QListWidget, QTableWidget {{
    background-color: #120d0f;
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 12px;
    outline: none;
}}
QListWidget::item {{
    padding: 6px 8px;
}}
QListWidget::item:selected, QTableWidget::item:selected {{
    background-color: {ACCENT};
    color: #ffffff;
}}
QTableWidget::item {{
    padding: 4px 6px;
}}
QHeaderView::section {{
    background-color: {CARD_2};
    color: {MUTED};
    border: none;
    border-right: 1px solid {BORDER};
    border-bottom: 1px solid {BORDER};
    padding: 6px;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI";
    font-size: 11px;
}}
QTableCornerButton::section {{
    background-color: {CARD_2};
    border: none;
}}
QScrollArea {{
    background: transparent;
    border: none;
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
        self._drag_origin: QPoint | None = None
        self._window_origin: QPoint | None = None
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


class _ImagePreviewDialog(QDialog):
    """表情包大图预览。"""

    def __init__(self, title: str, pixmap: QPixmap, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"预览 · {title}" if title else "预览")
        self.setMinimumSize(320, 240)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 10)
        label = QLabel()
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if pixmap is None or pixmap.isNull():
            label.setText("无法预览这张图片")
        else:
            label.setPixmap(
                pixmap.scaled(
                    560,
                    500,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(label, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        layout.addLayout(row)


class _CustomFacePickerDialog(QDialog):
    """读取全部收藏表情后，勾选要载入的那些；描述和注释都可以直接改。"""

    def __init__(
        self,
        parent: "QQBridgeDialog",
        faces: list[dict[str, str]],
        selected_ids: list[str],
        notes: dict[str, str],
        descs: dict[str, str],
        ensure_face,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("选择收藏表情")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMinimumSize(760, 540)
        self.resize(860, 620)
        self._parent = parent
        self._ensure_face = ensure_face
        self._notes = dict(notes)
        self._descs = dict(descs)
        self._selected = set(selected_ids)
        self._labels: dict[str, list[QLabel]] = {}
        self._pixmaps: dict[str, QPixmap] = {}
        self._preview_pending: dict[str, str] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(8)
        hint = QLabel(
            f"已读取全部 {len(faces)} 个收藏表情。勾选想放进桥接的那些，"
            "描述和注释可以直接双击修改，然后点「载入所选」。"
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.table = QTableWidget(len(faces), 5)
        self.table.setHorizontalHeaderLabels(
            ["选择", "预览", "描述（可修改）", "ID", "注释（怎么用）"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 58)
        self.table.cellDoubleClicked.connect(self._preview_item)
        self.table.itemChanged.connect(self._update_status)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.status = QLabel("")
        bottom.addWidget(self.status, 1)
        check_all = QPushButton("全选")
        check_all.setObjectName("ghost")
        check_all.clicked.connect(lambda: self._check_all(True))
        uncheck_all = QPushButton("全不选")
        uncheck_all.setObjectName("ghost")
        uncheck_all.clicked.connect(lambda: self._check_all(False))
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        accept = QPushButton("载入所选")
        accept.clicked.connect(self._accept)
        bottom.addWidget(check_all)
        bottom.addWidget(uncheck_all)
        bottom.addWidget(cancel)
        bottom.addWidget(accept)
        layout.addLayout(bottom)

        if parent is not None:
            parent._face_bytes.connect(self._on_face_bytes)
        for row, face in enumerate(faces):
            self._add_row(row, face)
        self._update_status()

    def _add_row(self, row: int, face: dict[str, str]) -> None:
        emoji_id = str(face.get("emoji_id") or "").strip()
        url = str(face.get("url") or "").strip()
        check = QTableWidgetItem("")
        check.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        check.setCheckState(
            Qt.CheckState.Checked
            if emoji_id in self._selected
            else Qt.CheckState.Unchecked
        )
        self.table.setItem(row, 0, check)

        preview = QLabel()
        preview.setFixedSize(48, 48)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setProperty("face_url", url)
        self.table.setCellWidget(row, 1, preview)
        if url:
            self._labels.setdefault(url, []).append(preview)
            cached = self._parent._face_cache.get(url) if self._parent is not None else b""
            if cached:
                self._set_pixmap(url, cached)
            else:
                preview.setText("…")
                preview.setToolTip("正在读取预览")
                self._ensure_face(url)
        else:
            preview.setText("无图")

        desc = str(self._descs.get(emoji_id) or face.get("desc") or "").strip()
        self.table.setItem(row, 2, QTableWidgetItem(desc))
        id_item = QTableWidgetItem(emoji_id)
        id_item.setData(Qt.ItemDataRole.UserRole, url)
        id_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.table.setItem(row, 3, id_item)
        self.table.setItem(
            row, 4, QTableWidgetItem(str(self._notes.get(emoji_id) or ""))
        )
        self.table.setRowHeight(row, 56)

    def _set_pixmap(self, url: str, data: bytes) -> None:
        pixmap = QPixmap()
        if data:
            pixmap.loadFromData(data)
        if pixmap.isNull():
            self._pixmaps.pop(url, None)
            for label in self._labels.get(url, []):
                label.setText("失效")
                label.setToolTip("图片下载失败或格式不支持")
            return
        self._pixmaps[url] = pixmap
        for label in self._labels.get(url, []):
            label.setText("")
            label.setPixmap(
                pixmap.scaled(
                    48,
                    48,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def _on_face_bytes(self, url: str, data: bytes) -> None:
        if url not in self._labels:
            return
        self._set_pixmap(url, data)
        title = self._preview_pending.pop(url, "")
        if title:
            pixmap = self._pixmaps.get(url)
            if pixmap is None:
                self._parent._notify(f"预览失败：{title}", False)
            else:
                _ImagePreviewDialog(title, pixmap, self).exec()

    def _preview_item(self, row: int, column: int) -> None:
        if column != 1:
            return
        item = self.table.item(row, 3)
        if item is None:
            return
        emoji_id = item.text().strip()
        url = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not url:
            self._parent._notify("这个收藏表情没有预览地址。", False)
            return
        pixmap = self._pixmaps.get(url)
        if pixmap is not None:
            _ImagePreviewDialog(f"{emoji_id} · 收藏表情", pixmap, self).exec()
            return
        self._preview_pending[url] = f"{emoji_id} · 收藏表情"
        self._ensure_face(url)

    def _check_all(self, checked: bool) -> None:
        self.table.blockSignals(True)
        try:
            for row in range(self.table.rowCount()):
                item = self.table.item(row, 0)
                if item is not None:
                    item.setCheckState(
                        Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
                    )
        finally:
            self.table.blockSignals(False)
        self._update_status()

    def _update_status(self) -> None:
        selected = sum(
            1
            for row in range(self.table.rowCount())
            if self.table.item(row, 0) is not None
            and self.table.item(row, 0).checkState() == Qt.CheckState.Checked
        )
        self.status.setText(
            f"共 {self.table.rowCount()} 个，已勾选 {selected} 个；"
            "只会载入勾选的这些。"
        )

    def selected_rows(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for row in range(self.table.rowCount()):
            check = self.table.item(row, 0)
            id_item = self.table.item(row, 3)
            if (
                check is None
                or id_item is None
                or check.checkState() != Qt.CheckState.Checked
            ):
                continue
            desc_item = self.table.item(row, 2)
            note_item = self.table.item(row, 4)
            rows.append(
                {
                    "emoji_id": id_item.text().strip(),
                    "url": str(id_item.data(Qt.ItemDataRole.UserRole) or ""),
                    "desc": desc_item.text().strip() if desc_item else "",
                    "note": note_item.text().strip() if note_item else "",
                }
            )
        return rows

    def _accept(self) -> None:
        if not self.selected_rows():
            answer = QMessageBox.question(
                self,
                "没有勾选",
                "没有勾选任何收藏表情，载入后会清空桥接里的收藏表情列表。继续吗？",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.accept()


class QQBridgeDialog(QDialog):
    _face_bytes = Signal(str, bytes)

    def __init__(self, service: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self._face_cache: dict[str, bytes] = {}
        self._face_loading: set[str] = set()
        self._face_queue: Queue[str] = Queue()
        self._face_worker_lock = threading.Lock()
        self._face_workers_started = False
        self._pending_face_preview: dict[str, str] = {}
        self._custom_faces_cleared = False
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("QQ 桥接 · 设置")
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setMinimumSize(600, 420)

        self._build()
        self._load_settings()
        self._refresh_all()

        self._timer = QTimer(self)
        self._timer.setInterval(5000)
        self._timer.timeout.connect(self._refresh_status)
        self._timer.start()

    # ---------- 位置与尺寸 ----------

    def _place(self) -> None:
        """按当前屏幕可用区域决定大小：不超过屏幕，并整体落在屏幕内。"""
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        width = min(900, max(600, area.width() - 80))
        height = min(760, max(420, area.height() - 80))
        self.resize(width, height)

        parent = self.parentWidget()
        if parent is not None and parent.isVisible():
            center = parent.frameGeometry().center()
        else:
            center = area.center()
        x = center.x() - width // 2
        y = center.y() - height // 2
        x = max(area.left(), min(x, area.right() - width + 1))
        y = max(area.top(), min(y, area.bottom() - height + 1))
        self.move(x, y)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not getattr(self, "_placed", False):
            self._placed = True
            self._place()

    # ---------- 布局 ----------

    def _build(self) -> None:
        self._face_bytes.connect(self._on_face_bytes)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(0)

        card = QFrame()
        card.setObjectName("card")
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        header = _DragHeader(card)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("QQ 桥接")
        title.setObjectName("title")
        subtitle = _hint("通过 SnowLuma 连接 QQ。改完点“保存并应用”，白名单和人格等会立即生效。")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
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
        close_btn.clicked.connect(self.accept)
        header_layout.addLayout(title_box, 1)
        header_layout.addWidget(self.state_label, 0, Qt.AlignmentFlag.AlignVCenter)
        header_layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(header)
        layout.addWidget(_line())

        self.tabs = QTabWidget()
        for builder, label in (
            (self._build_connection, "连接"),
            (self._build_whitelist, "白名单"),
            (self._build_persona, "人格"),
            (self._build_memory, "记忆"),
            (self._build_slang, "黑话"),
            (self._build_habits, "习惯"),
            (self._build_qzone, "QQ 空间"),
            (self._build_voice, "语音"),
            (self._build_advanced, "高级"),
            (self._build_diagnostics, "诊断"),
        ):
            self.tabs.addTab(self._scroll_page(builder()), label)
        layout.addWidget(self.tabs, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.message = QLabel("")
        self.message.setObjectName("hint")
        self.message.setWordWrap(True)
        folder_btn = QPushButton("打开数据目录")
        folder_btn.setObjectName("ghost")
        folder_btn.clicked.connect(self._open_folder)
        apply_btn = QPushButton("保存并应用")
        apply_btn.setObjectName("primary")
        apply_btn.clicked.connect(self._apply_settings)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(self.message, 1)
        bottom.addWidget(folder_btn)
        bottom.addWidget(apply_btn)
        bottom.addWidget(close_btn)
        grip = QSizeGrip(card)
        grip.setFixedSize(14, 14)
        bottom.addWidget(grip, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(bottom)

    def _page(self) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        return page, layout

    def _scroll_page(self, page: QWidget) -> QWidget:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(page)
        return area

    # ---------- 连接 ----------

    def _build_connection(self) -> QWidget:
        page, layout = self._page()

        form_box = QGroupBox("SnowLuma")
        form = QFormLayout(form_box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        self.http_edit = QLineEdit()
        self.http_edit.setPlaceholderText("http://127.0.0.1:3000")
        self.token_edit = QLineEdit()
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_edit.setPlaceholderText("SnowLuma HTTP 适配器的 accessToken，没有就留空")
        self.owner_edit = QLineEdit()
        self.owner_edit.setPlaceholderText("你的 QQ 号，用指令管理和接收提醒")
        form.addRow("HTTP 地址", self.http_edit)
        form.addRow("Access Token", self.token_edit)
        self.auto_config_snowluma = QCheckBox("自动识别并配置当前登录的 SnowLuma 账号")
        self.auto_config_snowluma.setToolTip(
            "读取 SnowLuma 的 config/onebot_*.json，优先选择正在登录的账号，"
            "否则选择最近使用的账号；自动补好 HTTP 地址、令牌和事件上报，"
            "修改前会备份原配置。"
        )
        self.account_label = QLabel("")
        self.account_label.setObjectName("hint")
        self.account_label.setWordWrap(True)
        auto_config_btn = QPushButton("识别并配置")
        auto_config_btn.setObjectName("ghost")
        auto_config_btn.setToolTip("立刻检测一次，并把结果写入 SnowLuma 配置")
        auto_config_btn.clicked.connect(self._auto_configure_snowluma)
        account_row = QHBoxLayout()
        account_row.setSpacing(6)
        account_row.addWidget(auto_config_btn)
        account_row.addWidget(self.account_label, 1)
        form.addRow("", self.auto_config_snowluma)
        form.addRow("", account_row)
        form.addRow("主人 QQ", self.owner_edit)
        layout.addWidget(form_box)

        auto_box = QGroupBox("SnowLuma 自动启动")
        auto_form = QFormLayout(auto_box)
        auto_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        auto_form.setHorizontalSpacing(12)
        auto_form.setVerticalSpacing(8)
        self.auto_start_snowluma = QCheckBox("插件启用时在后台启动 SnowLuma")
        self.snowluma_dir_edit = QLineEdit()
        self.snowluma_dir_edit.setPlaceholderText(r"例如 D:\SnowLuma，留空则自动查找")
        dir_row = QHBoxLayout()
        dir_row.setSpacing(6)
        dir_row.addWidget(self.snowluma_dir_edit, 1)
        detect_btn = QPushButton("自动检测")
        detect_btn.setObjectName("ghost")
        detect_btn.clicked.connect(self._detect_snowluma_dir)
        browse_btn = QPushButton("浏览")
        browse_btn.setObjectName("ghost")
        browse_btn.clicked.connect(self._browse_snowluma_dir)
        dir_row.addWidget(detect_btn)
        dir_row.addWidget(browse_btn)
        self.auto_state_label = QLabel("")
        self.auto_state_label.setObjectName("hint")
        self.auto_state_label.setWordWrap(True)
        takeover_btn = QPushButton("接管并重启")
        takeover_btn.setObjectName("ghost")
        takeover_btn.setToolTip("结束正在运行的手动 SnowLuma（node.exe），再由插件在后台启动")
        takeover_btn.clicked.connect(self._takeover_snowluma)
        takeover_row = QHBoxLayout()
        takeover_row.addWidget(takeover_btn)
        takeover_row.addStretch(1)
        auto_form.addRow("", self.auto_start_snowluma)
        auto_form.addRow("程序目录", dir_row)
        auto_form.addRow("", takeover_row)
        auto_form.addRow("", self.auto_state_label)
        layout.addWidget(auto_box)
        layout.addWidget(
            _hint(
                "开启后，插件加载时如果 SnowLuma 没在运行，会在后台启动它，不弹控制台窗口。"
                "关闭插件或退出桌宠时，由插件启动的 SnowLuma 会被一起关闭；"
                "你自己手动启动的实例不会被接管。"
            )
        )

        event_box = QGroupBox("本机事件接收")
        event_form = QFormLayout(event_box)
        event_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        event_form.setHorizontalSpacing(12)
        event_form.setVerticalSpacing(8)
        self.host_edit = QLineEdit()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("/onebot")
        self.secret_edit = QLineEdit()
        self.secret_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.secret_edit.setPlaceholderText("与 SnowLuma 事件上报的 accessToken 保持一致，可留空")
        event_form.addRow("监听地址", self.host_edit)
        event_form.addRow("监听端口", self.port_spin)
        event_form.addRow("事件路径", self.path_edit)
        event_form.addRow("事件密钥", self.secret_edit)
        layout.addWidget(event_box)

        self.event_url_label = QLabel("")
        self.event_url_label.setObjectName("hint")
        self.event_url_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(self.event_url_label)

        actions = QHBoxLayout()
        test_btn = QPushButton("检测连接")
        test_btn.clicked.connect(self._probe)
        copy_btn = QPushButton("复制事件地址")
        copy_btn.setObjectName("ghost")
        copy_btn.clicked.connect(self._copy_event_url)
        self.test_result = QLabel("")
        self.test_result.setWordWrap(True)
        actions.addWidget(test_btn)
        actions.addWidget(copy_btn)
        actions.addWidget(self.test_result, 1)
        layout.addLayout(actions)

        layout.addWidget(
            _hint(
                "SnowLuma 里要启用 HTTP 服务，并把事件上报地址填成上面这个地址；"
                "如果 SnowLuma 配了 accessToken，这里的事件密钥也填同一个值。"
            )
        )
        layout.addStretch(1)
        return page

    # ---------- 白名单 ----------

    def _build_whitelist(self) -> QWidget:
        page, layout = self._page()
        layout.addWidget(
            _hint(
                "只有白名单里的私聊和群会被响应，也才会收到主动消息。主人 QQ 自动放行。\n"
                "备注只用于自己辨认，例如“室友小明”，不影响白名单匹配。"
            )
        )
        self.owner_label = QLabel("")
        self.owner_label.setObjectName("hint")
        layout.addWidget(self.owner_label)

        private_box = QGroupBox("好友 / 私聊")
        private_layout = QVBoxLayout(private_box)
        private_layout.setSpacing(8)
        self.private_list = QListWidget()
        self.private_list.setMinimumHeight(130)
        self.private_list.itemSelectionChanged.connect(
            lambda: self._load_allow_note("private")
        )
        self.private_input = QLineEdit()
        self.private_input.setPlaceholderText("QQ 号，纯数字")
        self.private_note = QLineEdit()
        self.private_note.setPlaceholderText("备注（可选，最多 40 字），例如：室友小明")
        self.private_note.setMaxLength(40)
        private_actions = QHBoxLayout()
        add_private = QPushButton("添加")
        add_private.setObjectName("primary")
        add_private.clicked.connect(lambda: self._allow_change("private", True))
        del_private = QPushButton("删除选中")
        del_private.clicked.connect(lambda: self._allow_change("private", False))
        private_actions.addWidget(self.private_input, 1)
        private_actions.addWidget(add_private)
        private_actions.addWidget(del_private)
        private_note_row = QHBoxLayout()
        save_private_note = QPushButton("保存备注")
        save_private_note.clicked.connect(lambda: self._save_allow_note("private"))
        private_note_row.addWidget(self.private_note, 1)
        private_note_row.addWidget(save_private_note)
        private_layout.addWidget(self.private_list)
        private_layout.addLayout(private_actions)
        private_layout.addLayout(private_note_row)
        layout.addWidget(private_box)

        group_box = QGroupBox("群聊")
        group_layout = QVBoxLayout(group_box)
        group_layout.setSpacing(8)
        self.group_list = QListWidget()
        self.group_list.setMinimumHeight(130)
        self.group_list.itemSelectionChanged.connect(
            lambda: self._load_allow_note("group")
        )
        self.group_input = QLineEdit()
        self.group_input.setPlaceholderText("群号，纯数字")
        self.group_note = QLineEdit()
        self.group_note.setPlaceholderText("备注（可选，最多 40 字），例如：公司摸鱼群")
        self.group_note.setMaxLength(40)
        group_actions = QHBoxLayout()
        add_group = QPushButton("添加")
        add_group.setObjectName("primary")
        add_group.clicked.connect(lambda: self._allow_change("group", True))
        del_group = QPushButton("删除选中")
        del_group.clicked.connect(lambda: self._allow_change("group", False))
        group_actions.addWidget(self.group_input, 1)
        group_actions.addWidget(add_group)
        group_actions.addWidget(del_group)
        group_note_row = QHBoxLayout()
        save_group_note = QPushButton("保存备注")
        save_group_note.clicked.connect(lambda: self._save_allow_note("group"))
        group_note_row.addWidget(self.group_note, 1)
        group_note_row.addWidget(save_group_note)
        group_layout.addWidget(self.group_list)
        group_layout.addLayout(group_actions)
        group_layout.addLayout(group_note_row)
        layout.addWidget(group_box)

        watch_box = QGroupBox("盯人")
        watch_layout = QVBoxLayout(watch_box)
        watch_layout.setSpacing(8)
        watch_layout.addWidget(
            _hint(
                "盯人名单里的 QQ 私聊时不用 @ 或叫名字，也不受接话概率限制，会直接回复；"
                "在群里只有白名单群会响应。盯人名单本身也可以直接私聊。"
            )
        )
        self.watch_list = QListWidget()
        self.watch_list.setMinimumHeight(100)
        self.watch_input = QLineEdit()
        self.watch_input.setPlaceholderText("要盯的 QQ 号，纯数字")
        watch_actions = QHBoxLayout()
        add_watch = QPushButton("开始盯")
        add_watch.setObjectName("primary")
        add_watch.clicked.connect(self._watch_add)
        del_watch = QPushButton("取消盯")
        del_watch.clicked.connect(self._watch_remove)
        watch_actions.addWidget(self.watch_input, 1)
        watch_actions.addWidget(add_watch)
        watch_actions.addWidget(del_watch)
        watch_layout.addWidget(self.watch_list)
        watch_layout.addLayout(watch_actions)
        layout.addWidget(watch_box)
        return page

    # ---------- 人格 ----------

    def _build_persona(self) -> QWidget:
        page, layout = self._page()
        layout.addWidget(
            _hint("人格卡会作为系统提示的一部分发给 AI。写清楚角色、语气和禁忌即可，最多 8000 字。")
        )
        self.persona_edit = QPlainTextEdit()
        self.persona_edit.setPlaceholderText("例如：你是一只桌面小猫，说话简短自然，不用列表。")
        layout.addWidget(self.persona_edit, 1)
        row = QHBoxLayout()
        self.persona_count = QLabel("")
        self.persona_count.setObjectName("hint")
        save_btn = QPushButton("保存人格卡")
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self._save_persona)
        reset_btn = QPushButton("恢复默认")
        reset_btn.clicked.connect(self._reset_persona)
        row.addWidget(self.persona_count, 1)
        row.addWidget(reset_btn)
        row.addWidget(save_btn)
        layout.addLayout(row)
        self.persona_edit.textChanged.connect(self._update_persona_count)
        return page

    # ---------- 记忆 ----------

    def _build_memory(self) -> QWidget:
        page, layout = self._page()
        alive_box = QGroupBox("活人感内核")
        alive_form = QFormLayout(alive_box)
        alive_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        alive_form.setHorizontalSpacing(12)
        alive_form.setVerticalSpacing(8)
        self.alive_enabled = QCheckBox("接入活人感内核")
        self.alive_enabled.setToolTip(
            "读取「活人感内核」导出的状态、自我认识和长期记忆，让回复更像同一个人。\n"
            "内核没安装或没启用时自动跳过，不影响原来的回复。"
        )
        self.alive_recall = QSpinBox()
        self.alive_recall.setRange(0, 10)
        self.alive_recall.setSuffix(" 条")
        self.alive_report = QCheckBox("把聊天写回内核")
        self.alive_report.setToolTip(
            "把主人和盯人对象的聊天、用到的记忆、更正写回内核。\n"
            "只在「活人感内核」已安装并启用时生效。"
        )
        self.alive_status = QLabel("")
        self.alive_status.setObjectName("hint")
        self.alive_status.setWordWrap(True)
        alive_form.addRow("", self.alive_enabled)
        alive_form.addRow("每次最多召回", self.alive_recall)
        alive_form.addRow("", self.alive_report)
        alive_form.addRow("", self.alive_status)
        layout.addWidget(alive_box)
        layout.addWidget(
            _hint("长期记忆会随聊天自动积累。可以点“立即整理”手动总结，也可以补充或删除内容。")
        )
        status_row = QHBoxLayout()
        self.memory_status = QLabel("")
        self.memory_status.setObjectName("hint")
        compact_btn = QPushButton("立即整理")
        compact_btn.clicked.connect(self._compact_memory)
        status_row.addWidget(self.memory_status, 1)
        status_row.addWidget(compact_btn)
        layout.addLayout(status_row)
        self.memory_list = QListWidget()
        layout.addWidget(self.memory_list, 1)
        row = QHBoxLayout()
        self.memory_input = QLineEdit()
        self.memory_input.setPlaceholderText("要记住的事，例如：主人喜欢喝冰美式")
        add_btn = QPushButton("添加")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self._add_memory)
        del_btn = QPushButton("删除选中")
        del_btn.clicked.connect(self._delete_memory)
        row.addWidget(self.memory_input, 1)
        row.addWidget(add_btn)
        row.addWidget(del_btn)
        layout.addLayout(row)
        return page

    # ---------- 黑话 ----------

    def _build_slang(self) -> QWidget:
        page, layout = self._page()
        layout.addWidget(
            _hint("黑话库记录群里的特殊说法。聊天时只把相关词条带给 AI，不会把所有词条都塞进去。")
        )
        self.slang_table = QTableWidget(0, 3)
        self.slang_table.setHorizontalHeaderLabels(["词", "含义", "出现次数"])
        slang_header = self.slang_table.horizontalHeader()
        slang_header.setStretchLastSection(False)
        slang_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        slang_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        slang_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.slang_table.verticalHeader().setVisible(False)
        self.slang_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.slang_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.slang_table, 1)
        row = QHBoxLayout()
        self.slang_term = QLineEdit()
        self.slang_term.setPlaceholderText("词")
        self.slang_meaning = QLineEdit()
        self.slang_meaning.setPlaceholderText("含义（可留空）")
        add_btn = QPushButton("添加")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self._add_slang)
        del_btn = QPushButton("删除选中")
        del_btn.clicked.connect(self._delete_slang)
        row.addWidget(self.slang_term, 1)
        row.addWidget(self.slang_meaning, 2)
        row.addWidget(add_btn)
        row.addWidget(del_btn)
        layout.addLayout(row)
        return page

    # ---------- 习惯 ----------

    def _build_habits(self) -> QWidget:
        page, layout = self._page()
        layout.addWidget(
            _hint("这里统计各个会话的消息习惯。插件会根据这些数据调整回复长度和表情概率，不需要的会话可以删掉。")
        )
        self.habit_table = QTableWidget(0, 6)
        self.habit_table.setHorizontalHeaderLabels(
            ["会话", "消息数", "短句率", "问句", "表情", "最后活跃"]
        )
        header = self.habit_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.habit_table.setColumnWidth(0, 240)
        for index in range(1, 5):
            header.setSectionResizeMode(index, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.habit_table.verticalHeader().setVisible(False)
        self.habit_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.habit_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.habit_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.habit_table, 1)
        row = QHBoxLayout()
        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._refresh_habits)
        del_btn = QPushButton("删除选中")
        del_btn.clicked.connect(self._delete_habit)
        row.addStretch(1)
        row.addWidget(del_btn)
        row.addWidget(refresh_btn)
        layout.addLayout(row)
        return page

    # ---------- QQ 空间 ----------

    def _build_qzone(self) -> QWidget:
        page, layout = self._page()
        self.qzone_enabled = QCheckBox("允许发 QQ 空间")
        layout.addWidget(self.qzone_enabled)

        form_box = QGroupBox("可见范围")
        form = QFormLayout(form_box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(12)
        self.qzone_perm = QComboBox()
        for label, key in (
            ("公开", "public"),
            ("好友可见", "friends"),
            ("部分好友", "some"),
            ("仅自己", "private"),
            ("隐藏", "hide"),
        ):
            self.qzone_perm.addItem(label, key)
        self.qzone_targets = QLineEdit()
        self.qzone_targets.setPlaceholderText("部分好友可见时填 QQ 号，逗号分隔")
        form.addRow("权限", self.qzone_perm)
        form.addRow("指定好友", self.qzone_targets)
        layout.addWidget(form_box)

        publish_box = QGroupBox("发一条说说")
        publish_layout = QVBoxLayout(publish_box)
        self.qzone_text = QPlainTextEdit()
        self.qzone_text.setPlaceholderText("说点什么…")
        self.qzone_text.setFixedHeight(90)
        publish_row = QHBoxLayout()
        publish_btn = QPushButton("发布")
        publish_btn.setObjectName("primary")
        publish_btn.clicked.connect(self._publish_qzone)
        publish_row.addStretch(1)
        publish_row.addWidget(publish_btn)
        publish_layout.addWidget(self.qzone_text)
        publish_layout.addLayout(publish_row)
        layout.addWidget(publish_box)

        auto_box = QGroupBox("自动回复评论")
        auto_layout = QVBoxLayout(auto_box)
        auto_layout.setSpacing(8)
        self.qzone_auto_reply = QCheckBox("自动回复我最近说说下的新评论")
        self.qzone_reply_interval = QSpinBox()
        self.qzone_reply_interval.setRange(1, 1440)
        self.qzone_reply_interval.setSuffix(" 分钟")
        self.qzone_reply_max = QSpinBox()
        self.qzone_reply_max.setRange(1, 10)
        self.qzone_reply_max.setSuffix(" 条 / 轮")
        auto_form = QFormLayout()
        auto_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        auto_form.setHorizontalSpacing(12)
        auto_form.addRow("检查间隔", self.qzone_reply_interval)
        auto_form.addRow("每轮最多", self.qzone_reply_max)
        auto_layout.addWidget(self.qzone_auto_reply)
        auto_layout.addLayout(auto_form)
        self.qzone_auto_status = _hint("")
        auto_layout.addWidget(self.qzone_auto_status)
        auto_layout.addWidget(
            _hint(
                "只读取自己最近 5 条说说，遇到没回复过的新评论时用 AI 写一句回复。"
                "第一次开启只记录已有评论，不会补回复旧评论；关闭后立即停止。"
            )
        )
        layout.addWidget(auto_box)

        manage_box = QGroupBox("最近说说")
        manage_layout = QVBoxLayout(manage_box)
        self.qzone_result = QPlainTextEdit()
        self.qzone_result.setReadOnly(True)
        self.qzone_result.setFixedHeight(110)
        row = QHBoxLayout()
        list_btn = QPushButton("读取最近说说")
        list_btn.clicked.connect(lambda: self._qzone_action("list"))
        self.qzone_tid = QLineEdit()
        self.qzone_tid.setPlaceholderText("说说 id（删除时填）")
        del_btn = QPushButton("删除")
        del_btn.clicked.connect(self._delete_qzone)
        row.addWidget(list_btn)
        row.addWidget(self.qzone_tid, 1)
        row.addWidget(del_btn)
        manage_layout.addWidget(self.qzone_result)
        manage_layout.addLayout(row)
        layout.addWidget(manage_box)
        layout.addWidget(
            _hint("QQ 空间依赖 SnowLuma 的对应动作；失败时先确认 SnowLuma 已登录且版本不低于 2.2.1。")
        )
        return page

    # ---------- 高级 ----------

    def _build_advanced(self) -> QWidget:
        page, layout = self._page()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        form = QFormLayout(host)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.bot_name_edit = QLineEdit()
        self.prefix_edit = QLineEdit()
        self.trigger_combo = QComboBox()
        self.trigger_combo.addItem("需要 @ 或叫名字", "at")
        self.trigger_combo.addItem("群里所有消息都可以接", "all")
        self.reply_chance = QDoubleSpinBox()
        self.reply_chance.setRange(0.0, 1.0)
        self.reply_chance.setSingleStep(0.01)
        self.reply_chance.setDecimals(2)
        self.max_replies = QSpinBox()
        self.max_replies.setRange(1, 60)
        self.max_chars = QSpinBox()
        self.max_chars.setRange(40, 1000)
        self.face_ids_edit = QLineEdit()
        self.face_ids_edit.setPlaceholderText("14,13,178,179")
        self.face_chance = QDoubleSpinBox()
        self.face_chance.setRange(0.0, 1.0)
        self.face_chance.setSingleStep(0.01)
        self.face_chance.setDecimals(2)
        self.sticker_chance = QDoubleSpinBox()
        self.sticker_chance.setRange(0.0, 1.0)
        self.sticker_chance.setSingleStep(0.01)
        self.sticker_chance.setDecimals(2)
        self.sticker_table = QTableWidget(0, 4)
        self.sticker_table.setHorizontalHeaderLabels(["可用", "预览", "文件", "注释（怎么用）"])
        self.sticker_table.verticalHeader().setVisible(False)
        self.sticker_table.setFixedHeight(190)
        self.sticker_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.sticker_table.setSelectionMode(
            QTableWidget.SelectionMode.ExtendedSelection
        )
        self.sticker_table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
        )
        sticker_header = self.sticker_table.horizontalHeader()
        sticker_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        sticker_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        sticker_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        sticker_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.sticker_table.setColumnWidth(1, 58)
        self.sticker_table.cellDoubleClicked.connect(self._preview_sticker_item)
        self.sticker_status = _hint("还没有添加表情包。添加后勾选「可用」，AI 才会定向选用。")
        sticker_box = QWidget()
        sticker_layout = QVBoxLayout(sticker_box)
        sticker_layout.setContentsMargins(0, 0, 0, 0)
        sticker_layout.setSpacing(6)
        sticker_layout.addWidget(self.sticker_table)
        sticker_row = QHBoxLayout()
        add_sticker_btn = QPushButton("添加表情包")
        add_sticker_btn.clicked.connect(self._add_stickers)
        check_stickers_btn = QPushButton("全选可用")
        check_stickers_btn.setObjectName("ghost")
        check_stickers_btn.clicked.connect(lambda: self._check_all_stickers(True))
        uncheck_stickers_btn = QPushButton("全不选")
        uncheck_stickers_btn.setObjectName("ghost")
        uncheck_stickers_btn.clicked.connect(lambda: self._check_all_stickers(False))
        delete_stickers_btn = QPushButton("删除所选")
        delete_stickers_btn.setObjectName("ghost")
        delete_stickers_btn.clicked.connect(self._delete_selected_stickers)
        clear_stickers_btn = QPushButton("一键删除全部")
        clear_stickers_btn.setObjectName("ghost")
        clear_stickers_btn.clicked.connect(self._clear_stickers)
        sticker_row.addWidget(add_sticker_btn)
        sticker_row.addStretch(1)
        sticker_row.addWidget(delete_stickers_btn)
        sticker_row.addWidget(clear_stickers_btn)
        sticker_layout.addLayout(sticker_row)
        sticker_check_row = QHBoxLayout()
        sticker_check_row.addWidget(check_stickers_btn)
        sticker_check_row.addWidget(uncheck_stickers_btn)
        sticker_check_row.addStretch(1)
        sticker_layout.addLayout(sticker_check_row)
        sticker_layout.addWidget(self.sticker_status)

        self.custom_face_enabled = QCheckBox("AI 回复时按概率附带一个收藏表情")
        self.custom_face_probability = QDoubleSpinBox()
        self.custom_face_probability.setRange(0.0, 1.0)
        self.custom_face_probability.setSingleStep(0.01)
        self.custom_face_probability.setDecimals(2)
        self.custom_face_table = QTableWidget(0, 5)
        self.custom_face_table.setHorizontalHeaderLabels(
            ["可用", "预览", "描述", "ID", "注释（怎么用）"]
        )
        self.custom_face_table.verticalHeader().setVisible(False)
        self.custom_face_table.setFixedHeight(190)
        self.custom_face_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.custom_face_table.setSelectionMode(
            QTableWidget.SelectionMode.ExtendedSelection
        )
        self.custom_face_table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
        )
        face_header = self.custom_face_table.horizontalHeader()
        face_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        face_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        face_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        face_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        face_header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.custom_face_table.setColumnWidth(1, 58)
        self.custom_face_table.cellDoubleClicked.connect(self._preview_custom_face_item)
        self.custom_face_status = _hint(
            "还没有载入收藏表情，点「读取全部收藏表情」后勾选。"
        )
        custom_face_box = QWidget()
        custom_face_layout = QVBoxLayout(custom_face_box)
        custom_face_layout.setContentsMargins(0, 0, 0, 0)
        custom_face_layout.setSpacing(6)
        custom_face_row = QHBoxLayout()
        self.refresh_custom_faces_btn = QPushButton("读取全部收藏表情")
        self.refresh_custom_faces_btn.setObjectName("ghost")
        self.refresh_custom_faces_btn.clicked.connect(self._refresh_custom_faces)
        check_faces_btn = QPushButton("全选可用")
        check_faces_btn.setObjectName("ghost")
        check_faces_btn.clicked.connect(lambda: self._check_all_custom_faces(True))
        uncheck_faces_btn = QPushButton("全不选")
        uncheck_faces_btn.setObjectName("ghost")
        uncheck_faces_btn.clicked.connect(lambda: self._check_all_custom_faces(False))
        delete_faces_btn = QPushButton("删除所选")
        delete_faces_btn.setObjectName("ghost")
        delete_faces_btn.clicked.connect(self._delete_selected_custom_faces)
        clear_faces_btn = QPushButton("一键删除全部")
        clear_faces_btn.setObjectName("ghost")
        clear_faces_btn.clicked.connect(self._clear_custom_faces)
        custom_face_row.addWidget(self.refresh_custom_faces_btn)
        custom_face_row.addWidget(self.custom_face_status, 1)
        custom_face_layout.addLayout(custom_face_row)
        custom_face_layout.addWidget(self.custom_face_table)
        custom_face_check_row = QHBoxLayout()
        custom_face_check_row.addWidget(check_faces_btn)
        custom_face_check_row.addWidget(uncheck_faces_btn)
        custom_face_check_row.addStretch(1)
        custom_face_check_row.addWidget(delete_faces_btn)
        custom_face_check_row.addWidget(clear_faces_btn)
        custom_face_layout.addLayout(custom_face_check_row)

        self.auto_face = QCheckBox("自动附带 QQ 表情")
        self.local_echo = QCheckBox("把发出的消息在桌宠气泡里复述")
        self.announce = QCheckBox("连接失败时让桌宠提醒")
        self.vision_enabled = QCheckBox("识别聊天里的图片（需要 AI 接口支持视觉）")
        self.memory_enabled = QCheckBox("启用长期记忆")
        self.slang_enabled = QCheckBox("启用黑话库")
        self.habit_enabled = QCheckBox("统计聊天习惯")

        self.memory_interval = QSpinBox()
        self.memory_interval.setRange(5, 1440)
        self.memory_interval.setSuffix(" 分钟")
        self.memory_min_batch = QSpinBox()
        self.memory_min_batch.setRange(3, 100)
        self.memory_batch = QSpinBox()
        self.memory_batch.setRange(10, 200)
        self.memory_max = QSpinBox()
        self.memory_max.setRange(10, 500)
        self.slang_max = QSpinBox()
        self.slang_max.setRange(20, 1000)

        form.addRow("机器人名字", self.bot_name_edit)
        form.addRow("指令前缀", self.prefix_edit)
        form.addRow("群聊触发", self.trigger_combo)
        form.addRow("主动接话概率", self.reply_chance)
        form.addRow("每分钟回复上限", self.max_replies)
        form.addRow("回复字数上限", self.max_chars)
        form.addRow("", self.auto_face)
        form.addRow("表情编号", self.face_ids_edit)
        form.addRow("表情附带概率", self.face_chance)
        form.addRow("表情包概率", self.sticker_chance)
        form.addRow("表情包（勾选可用）", sticker_box)
        form.addRow("", self.custom_face_enabled)
        form.addRow("收藏表情概率", self.custom_face_probability)
        form.addRow("可用收藏表情", custom_face_box)
        form.addRow("", self.local_echo)
        form.addRow("", self.announce)
        form.addRow("", self.vision_enabled)
        form.addRow("", self.memory_enabled)
        form.addRow("", self.slang_enabled)
        form.addRow("", self.habit_enabled)
        form.addRow("记忆整理间隔", self.memory_interval)
        form.addRow("最少攒多少条", self.memory_min_batch)
        form.addRow("每次整理条数", self.memory_batch)
        form.addRow("记忆上限", self.memory_max)
        form.addRow("黑话上限", self.slang_max)

        scroll.setWidget(host)
        layout.addWidget(scroll, 1)
        return page

    # ---------- 语音 ----------

    def _build_voice(self) -> QWidget:
        page, layout = self._page()

        engine_box = QGroupBox("TTS 引擎")
        engine_form = QFormLayout(engine_box)
        self.tts_engine = QComboBox()
        self.tts_engine.addItem("Windows 本地语音（开箱即用）", "windows")
        self.tts_engine.addItem("GPT-SoVITS 本地 API（自定义音色）", "gpt_sovits")
        engine_form.addRow("合成方式", self.tts_engine)
        engine_form.addRow(
            _hint(
                "TTS 会把模型回复的文字读成 WAV，再由 SnowLuma 转成 QQ 语音。"
                "Windows 引擎不需要额外安装；自定义音色需要本机运行 GPT-SoVITS。"
            )
        )
        layout.addWidget(engine_box)

        windows_box = QGroupBox("Windows 本地语音")
        self.tts_windows_box = windows_box
        windows_form = QFormLayout(windows_box)
        voice_row = QHBoxLayout()
        self.tts_voice_combo = QComboBox()
        self.tts_voice_combo.setEditable(True)
        self.tts_voice_combo.setMinimumWidth(240)
        refresh_voices = QPushButton("刷新音色")
        refresh_voices.setObjectName("ghost")
        refresh_voices.clicked.connect(self._refresh_tts_voices)
        voice_row.addWidget(self.tts_voice_combo, 1)
        voice_row.addWidget(refresh_voices)
        windows_form.addRow("音色", voice_row)
        self.tts_rate = QSpinBox()
        self.tts_rate.setRange(-10, 10)
        self.tts_rate.setValue(0)
        windows_form.addRow("语速", self.tts_rate)
        self.tts_volume = QSpinBox()
        self.tts_volume.setRange(0, 100)
        self.tts_volume.setValue(100)
        windows_form.addRow("音量", self.tts_volume)
        windows_form.addRow(
            _hint(
                "使用 Windows 已安装的 SAPI 语音；中文系统通常自带 Microsoft Huihui。"
                "音色留空时由系统选默认语音。"
            )
        )
        layout.addWidget(windows_box)

        self.tts_gpt_box = QGroupBox("GPT-SoVITS 本地 API")
        gpt_form = QFormLayout(self.tts_gpt_box)
        dir_row = QHBoxLayout()
        self.tts_sovits_dir = QLineEdit()
        self.tts_sovits_dir.setPlaceholderText(
            "整合包根目录，里面要有 api_v2.py 和 runtime\\python.exe"
        )
        detect_dir = QPushButton("自动检测")
        detect_dir.setObjectName("ghost")
        detect_dir.clicked.connect(self._detect_sovits_dir)
        browse_dir = QPushButton("选择")
        browse_dir.setObjectName("ghost")
        browse_dir.clicked.connect(self._browse_sovits_dir)
        dir_row.addWidget(self.tts_sovits_dir, 1)
        dir_row.addWidget(detect_dir)
        dir_row.addWidget(browse_dir)
        gpt_form.addRow("安装目录", dir_row)
        self.tts_auto_start = QCheckBox(
            "插件启用时在后台启动 GPT-SoVITS（隐藏窗口，不弹控制台）"
        )
        gpt_form.addRow(self.tts_auto_start)
        service_row = QHBoxLayout()
        self.sovits_state = QLabel("服务状态未知")
        self.sovits_state.setWordWrap(True)
        start_sovits = QPushButton("启动服务")
        start_sovits.setObjectName("ghost")
        start_sovits.clicked.connect(self._start_sovits)
        stop_sovits = QPushButton("停止服务")
        stop_sovits.setObjectName("ghost")
        stop_sovits.clicked.connect(self._stop_sovits)
        service_row.addWidget(self.sovits_state, 1)
        service_row.addWidget(start_sovits)
        service_row.addWidget(stop_sovits)
        gpt_form.addRow("服务", service_row)
        voice_row_gpt = QHBoxLayout()
        self.tts_sovits_voice = QComboBox()
        self.tts_sovits_voice.setMinimumWidth(240)
        self.tts_sovits_voice.currentIndexChanged.connect(self._apply_sovits_voice)
        scan_voices = QPushButton("扫描音色")
        scan_voices.setObjectName("ghost")
        scan_voices.clicked.connect(lambda: self._refresh_sovits_voices(force=True))
        voice_row_gpt.addWidget(self.tts_sovits_voice, 1)
        voice_row_gpt.addWidget(scan_voices)
        gpt_form.addRow("音色", voice_row_gpt)
        self.tts_gpt_url = QLineEdit()
        self.tts_gpt_url.setPlaceholderText("http://127.0.0.1:9880")
        gpt_form.addRow("API 地址", self.tts_gpt_url)
        ref_row = QHBoxLayout()
        self.tts_ref_audio = QLineEdit()
        self.tts_ref_audio.setPlaceholderText("参考音频的本地路径，例如数据集里的某个 wav")
        browse_ref = QPushButton("选择")
        browse_ref.setObjectName("ghost")
        browse_ref.clicked.connect(self._browse_tts_ref)
        ref_row.addWidget(self.tts_ref_audio, 1)
        ref_row.addWidget(browse_ref)
        gpt_form.addRow("参考音频", ref_row)
        self.tts_prompt_text = QLineEdit()
        self.tts_prompt_text.setPlaceholderText("参考音频里说的内容，要和音频一致")
        gpt_form.addRow("参考文字", self.tts_prompt_text)
        self.tts_prompt_lang = QComboBox()
        self.tts_text_lang = QComboBox()
        for label, value in (
            ("中文", "zh"),
            ("英文", "en"),
            ("日文", "ja"),
            ("韩文", "ko"),
            ("粤语", "yue"),
            ("自动", "auto"),
        ):
            self.tts_prompt_lang.addItem(label, value)
            self.tts_text_lang.addItem(label, value)
        gpt_form.addRow("参考语言", self.tts_prompt_lang)
        gpt_form.addRow("合成语言", self.tts_text_lang)
        self.tts_speed = QDoubleSpinBox()
        self.tts_speed.setRange(0.5, 2.0)
        self.tts_speed.setSingleStep(0.05)
        self.tts_speed.setDecimals(2)
        self.tts_speed.setValue(1.0)
        gpt_form.addRow("语速倍率", self.tts_speed)
        dataset_link = QLabel(
            '音色参考：<a href="https://modelscope.cn/datasets/YinZilu/da-fei-yu-girl-voice-zh">'
            "大飞鱼少女音数据集</a>（CC BY-NC 4.0，仅参考音频，不含在线接口）"
        )
        dataset_link.setOpenExternalLinks(True)
        dataset_link.setWordWrap(True)
        gpt_form.addRow("数据集", dataset_link)
        gpt_form.addRow(
            _hint(
                "填好安装目录后，插件会在后台用整合包自带的 runtime\\python.exe 启动 "
                "api_v2.py，控制台窗口是隐藏的；桌宠退出时一并结束。"
                "音色下拉列表会扫描整合包和它上一级目录里的 refs\\*.wav，"
                "同名 .txt 会自动填进参考文字。数据集只提供音色素材，"
                "请仅用于个人非商业用途，不要冒充他人或用于诈骗。"
            )
        )
        layout.addWidget(self.tts_gpt_box)

        use_box = QGroupBox("试听与发送")
        use_layout = QVBoxLayout(use_box)
        self.tts_text = QPlainTextEdit()
        self.tts_text.setFixedHeight(72)
        self.tts_text.setPlaceholderText("输入要合成的文字，例如：今天也要早点睡呀。")
        use_layout.addWidget(self.tts_text)
        target_row = QHBoxLayout()
        self.voice_target = QComboBox()
        self.voice_target.setEditable(True)
        self.voice_target.setMinimumWidth(280)
        if self.voice_target.lineEdit() is not None:
            self.voice_target.lineEdit().setPlaceholderText(
                "从白名单选择，或输入 private:QQ号 / group:群号"
            )
        target_btn = QPushButton("刷新对象")
        target_btn.setObjectName("ghost")
        target_btn.clicked.connect(self._refresh_voice_targets)
        target_row.addWidget(QLabel("发给"))
        target_row.addWidget(self.voice_target, 1)
        target_row.addWidget(target_btn)
        use_layout.addLayout(target_row)
        use_btns = QHBoxLayout()
        preview_btn = QPushButton("试听")
        preview_btn.clicked.connect(self._preview_tts)
        send_btn = QPushButton("发送语音")
        send_btn.setObjectName("primary")
        send_btn.clicked.connect(self._send_tts_text)
        use_btns.addWidget(preview_btn)
        use_btns.addWidget(send_btn)
        use_btns.addStretch(1)
        use_layout.addLayout(use_btns)
        self.tts_status = _hint("先在上面选好引擎，再输入文字试听或发送。")
        use_layout.addWidget(self.tts_status)
        layout.addWidget(use_box)

        auto_box = QGroupBox("自动语音")
        auto_layout = QVBoxLayout(auto_box)
        self.tts_reply_enabled = QCheckBox("AI 回复时按概率附带一条 TTS 语音")
        self.tts_reply_probability = QDoubleSpinBox()
        self.tts_reply_probability.setRange(0.0, 1.0)
        self.tts_reply_probability.setSingleStep(0.01)
        self.tts_reply_probability.setDecimals(2)
        self.tts_reply_probability.setPrefix("概率 ")
        prob_row = QHBoxLayout()
        prob_row.addWidget(self.tts_reply_probability)
        prob_row.addStretch(1)
        auto_layout.addWidget(self.tts_reply_enabled)
        auto_layout.addLayout(prob_row)
        max_row = QHBoxLayout()
        self.tts_max_chars = QSpinBox()
        self.tts_max_chars.setRange(20, 500)
        self.tts_max_chars.setValue(120)
        self.tts_max_chars.setSuffix(" 字")
        max_row.addWidget(QLabel("单条最多合成"))
        max_row.addWidget(self.tts_max_chars)
        max_row.addStretch(1)
        auto_layout.addLayout(max_row)
        auto_layout.addWidget(
            _hint(
                "模型在回复末尾写 [voice] 时必定尝试发语音；关闭自动语音后，"
                "仍可以用上面的「发送语音」手动发。"
            )
        )
        layout.addWidget(auto_box)
        layout.addStretch(1)
        self.tts_engine.currentIndexChanged.connect(self._update_tts_engine_visibility)
        return page

    # ---------- 诊断 ----------

    def _build_diagnostics(self) -> QWidget:
        page, layout = self._page()
        grid_box = QGroupBox("运行状态")
        grid = QGridLayout(grid_box)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        self.diag_state = QLabel("")
        self.diag_http = QLabel("")
        self.diag_event = QLabel("")
        self.diag_audience = QLabel("")
        self.diag_data = QLabel("")
        for row, (name, widget) in enumerate(
            (
                ("连接", self.diag_state),
                ("SnowLuma", self.diag_http),
                ("事件地址", self.diag_event),
                ("白名单", self.diag_audience),
                ("数据", self.diag_data),
            )
        ):
            key = QLabel(name)
            key.setObjectName("hint")
            grid.addWidget(key, row, 0)
            grid.addWidget(widget, row, 1)
        grid.setColumnStretch(1, 1)
        layout.addWidget(grid_box)

        test_box = QGroupBox("测试发送")
        test_layout = QHBoxLayout(test_box)
        self.send_target = QLineEdit()
        self.send_target.setPlaceholderText("private:QQ号 或 group:群号")
        self.send_text = QLineEdit()
        self.send_text.setPlaceholderText("要发送的内容")
        send_btn = QPushButton("发送")
        send_btn.setObjectName("primary")
        send_btn.clicked.connect(self._send_test)
        test_layout.addWidget(self.send_target, 1)
        test_layout.addWidget(self.send_text, 2)
        test_layout.addWidget(send_btn)
        layout.addWidget(test_box)

        log_box = QGroupBox("插件日志")
        log_layout = QVBoxLayout(log_box)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFixedHeight(180)
        log_layout.addWidget(self.log_view)
        row = QHBoxLayout()
        refresh_btn = QPushButton("刷新状态和日志")
        refresh_btn.clicked.connect(self._refresh_diagnostics)
        probe_btn = QPushButton("检测连接")
        probe_btn.clicked.connect(self._probe)
        row.addStretch(1)
        row.addWidget(probe_btn)
        row.addWidget(refresh_btn)
        log_layout.addLayout(row)
        layout.addWidget(log_box)
        return page

    # ---------- 数据填充 ----------

    def _sticker_rows(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for row in range(self.sticker_table.rowCount()):
            path_item = self.sticker_table.item(row, 2)
            if path_item is None:
                continue
            check = self.sticker_table.item(row, 0)
            note_item = self.sticker_table.item(row, 3)
            rows.append(
                {
                    "path": str(
                        path_item.data(Qt.ItemDataRole.UserRole) or path_item.text()
                    ),
                    "enabled": bool(
                        check is not None
                        and check.checkState() == Qt.CheckState.Checked
                    ),
                    "note": note_item.text().strip() if note_item else "",
                }
            )
        return rows

    def _update_sticker_status(self) -> None:
        total = self.sticker_table.rowCount()
        enabled = sum(1 for row in self._sticker_rows() if row["enabled"])
        if not total:
            self.sticker_status.setText(
                "还没有添加表情包。添加后勾选「可用」，AI 才会定向选用。"
            )
        else:
            self.sticker_status.setText(
                f"共 {total} 张，{enabled} 张可用；注释会写进 AI 提示词，"
                "例如「被夸时害羞」。删除只移出列表，不会删除图片文件。"
            )

    def _add_sticker_row(self, path: str, enabled: bool = True, note: str = "") -> None:
        row = self.sticker_table.rowCount()
        self.sticker_table.insertRow(row)
        self.sticker_table.setRowHeight(row, 56)
        check = QTableWidgetItem("")
        check.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        check.setCheckState(
            Qt.CheckState.Checked if enabled else Qt.CheckState.Unchecked
        )
        self.sticker_table.setItem(row, 0, check)
        preview = QLabel()
        preview.setFixedSize(48, 48)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(path)
        if pixmap.isNull():
            preview.setText("?")
            preview.setToolTip("无法预览：文件不存在或格式不支持")
        else:
            preview.setPixmap(
                pixmap.scaled(
                    48,
                    48,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        self.sticker_table.setCellWidget(row, 1, preview)
        file_item = QTableWidgetItem(Path(path).name)
        file_item.setToolTip(path)
        file_item.setData(Qt.ItemDataRole.UserRole, path)
        file_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.sticker_table.setItem(row, 2, file_item)
        self.sticker_table.setItem(row, 3, QTableWidgetItem(note))

    def _fill_stickers(self, items: list[dict[str, Any]] | None) -> None:
        self.sticker_table.setRowCount(0)
        for item in items or []:
            if not isinstance(item, dict):
                continue
            path = str(item.get("path") or "").strip()
            if not path:
                continue
            self._add_sticker_row(
                path,
                bool(item.get("enabled", True)),
                str(item.get("note") or ""),
            )
        self._update_sticker_status()

    def _add_stickers(self) -> None:
        files, _selected = QFileDialog.getOpenFileNames(
            self,
            "添加表情包",
            "",
            "图片 (*.png *.jpg *.jpeg *.gif *.webp *.bmp);;所有文件 (*.*)",
        )
        if not files:
            return
        existing = {
            str(row["path"]).casefold() for row in self._sticker_rows() if row["path"]
        }
        added = 0
        for file_path in files:
            path = str(Path(file_path))
            if path.casefold() in existing:
                continue
            existing.add(path.casefold())
            self._add_sticker_row(path)
            added += 1
        self._update_sticker_status()
        if added:
            self._notify(f"已添加 {added} 张表情包，记得保存。", True)
        else:
            self._notify("这些图片已经在列表里了。", False)

    def _selected_table_rows(self, table: QTableWidget) -> list[int]:
        return sorted(
            {index.row() for index in table.selectionModel().selectedRows()}
        )

    def _delete_selected_stickers(self) -> None:
        rows = self._selected_table_rows(self.sticker_table)
        if not rows:
            self._notify("先在列表里选中要删除的行，Ctrl/Shift 可以多选。", False)
            return
        answer = QMessageBox.question(
            self,
            "删除表情包",
            f"从列表移除选中的 {len(rows)} 张表情包？\n只影响插件使用，不会删除图片文件。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        for row in sorted(rows, reverse=True):
            self.sticker_table.removeRow(row)
        self._update_sticker_status()

    def _clear_stickers(self) -> None:
        total = self.sticker_table.rowCount()
        if not total:
            return
        answer = QMessageBox.question(
            self,
            "一键删除全部",
            f"从列表移除全部 {total} 张表情包？\n只影响插件使用，不会删除图片文件。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.sticker_table.setRowCount(0)
        self._update_sticker_status()

    def _check_all_stickers(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for row in range(self.sticker_table.rowCount()):
            item = self.sticker_table.item(row, 0)
            if item is not None:
                item.setCheckState(state)
        self._update_sticker_status()

    def _preview_sticker_item(self, row: int, column: int) -> None:
        if column != 1:
            return
        item = self.sticker_table.item(row, 2)
        if item is None:
            return
        path = str(item.data(Qt.ItemDataRole.UserRole) or "")
        pixmap = QPixmap(path) if path else QPixmap()
        _ImagePreviewDialog(Path(path).name if path else "表情包", pixmap, self).exec()

    def _custom_face_rows(self) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        for row in range(self.custom_face_table.rowCount()):
            id_item = self.custom_face_table.item(row, 3)
            if id_item is None:
                continue
            check = self.custom_face_table.item(row, 0)
            note_item = self.custom_face_table.item(row, 4)
            rows.append(
                {
                    "emoji_id": id_item.text().strip(),
                    "url": str(id_item.data(Qt.ItemDataRole.UserRole) or ""),
                    "desc": (
                        self.custom_face_table.item(row, 2).text()
                        if self.custom_face_table.item(row, 2)
                        else ""
                    ),
                    "checked": (
                        "1"
                        if check is not None
                        and check.checkState() == Qt.CheckState.Checked
                        else ""
                    ),
                    "note": note_item.text().strip() if note_item else "",
                }
            )
        return rows

    def _update_custom_face_status(self, prefix: str = "") -> None:
        total = self.custom_face_table.rowCount()
        enabled = sum(1 for row in self._custom_face_rows() if row["checked"])
        if not total:
            text = "还没有载入收藏表情，点「读取全部收藏表情」后勾选。"
        else:
            text = f"已载入 {total} 个收藏表情，{enabled} 个可用。"
        if prefix:
            text = f"{prefix} {text}"
        self.custom_face_status.setText(text)

    def _add_custom_face_row(
        self,
        emoji_id: str,
        desc: str,
        url: str,
        checked: bool,
        note: str,
    ) -> None:
        row = self.custom_face_table.rowCount()
        self.custom_face_table.insertRow(row)
        self.custom_face_table.setRowHeight(row, 56)
        check = QTableWidgetItem("")
        check.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        check.setCheckState(
            Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        )
        self.custom_face_table.setItem(row, 0, check)
        preview = QLabel()
        preview.setFixedSize(48, 48)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setProperty("face_url", url)
        if url and url in self._face_cache:
            pixmap = QPixmap()
            pixmap.loadFromData(self._face_cache[url])
            if pixmap.isNull():
                preview.setText("失效")
            else:
                preview.setPixmap(
                    pixmap.scaled(
                        48,
                        48,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        elif url:
            preview.setText("…")
            preview.setToolTip("正在读取预览")
            self._ensure_face_bytes(url)
        else:
            preview.setText("无图")
        self.custom_face_table.setCellWidget(row, 1, preview)
        desc_item = QTableWidgetItem(desc)
        desc_item.setToolTip("双击可以修改这张收藏表情的描述")
        self.custom_face_table.setItem(row, 2, desc_item)
        id_item = QTableWidgetItem(emoji_id)
        id_item.setData(Qt.ItemDataRole.UserRole, url)
        id_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.custom_face_table.setItem(row, 3, id_item)
        self.custom_face_table.setItem(row, 4, QTableWidgetItem(note))

    def _fill_custom_faces(
        self,
        ids: list[str],
        faces: list[dict[str, str]] | None = None,
        select_all: bool = False,
        notes: dict[str, str] | None = None,
        descs: dict[str, str] | None = None,
    ) -> None:
        current_notes = {
            row["emoji_id"]: row["note"]
            for row in self._custom_face_rows()
            if row["emoji_id"] and row["note"]
        }
        merged_notes = dict(self.service.settings.get("custom_face_notes") or {})
        merged_notes.update(current_notes)
        merged_notes.update(notes or {})
        merged_descs = dict(self.service.settings.get("custom_face_descs") or {})
        merged_descs.update(descs or {})
        known = {
            str(item.get("emoji_id", "")): item
            for item in (faces or [])
            if item.get("emoji_id")
        }
        # 只显示明确载入的 id；读取过但没勾选的不进列表。
        ordered = [emoji_id for emoji_id in ids if emoji_id]
        for emoji_id in ordered:
            known.setdefault(emoji_id, {"emoji_id": emoji_id, "desc": "", "url": ""})
        self.custom_face_table.setRowCount(0)
        for emoji_id in ordered:
            info = known.get(emoji_id, {})
            desc = str(
                merged_descs.get(emoji_id) or info.get("desc") or ""
            ).strip()
            self._add_custom_face_row(
                emoji_id,
                desc,
                str(info.get("url", "")).strip(),
                select_all or emoji_id in ids,
                str(merged_notes.get(emoji_id, "")),
            )
        self._update_custom_face_status()

    def _ensure_face_bytes(self, url: str) -> None:
        url = str(url or "").strip()
        if not url or url in self._face_cache or url in self._face_loading:
            return
        self._face_loading.add(url)
        self._face_queue.put(url)
        self._start_face_workers()

    def _start_face_workers(self) -> None:
        with self._face_worker_lock:
            if self._face_workers_started:
                return
            self._face_workers_started = True
        for index in range(3):
            threading.Thread(
                target=self._face_worker,
                name=f"qq-bridge-face-preview-{index}",
                daemon=True,
            ).start()

    def _face_worker(self) -> None:
        while True:
            try:
                url = self._face_queue.get(timeout=1.0)
            except Empty:
                continue
            data = b""
            try:
                if url.lower().startswith(("http://", "https://")):
                    request = urllib.request.Request(
                        url, headers={"User-Agent": "Mozilla/5.0"}
                    )
                    with urllib.request.urlopen(request, timeout=10) as response:
                        data = response.read(8 * 1024 * 1024 + 1)
                else:
                    path = Path(url[7:] if url.startswith("file://") else url)
                    if path.is_file():
                        data = path.read_bytes()
                if len(data) > 8 * 1024 * 1024:
                    data = b""
            except Exception:
                data = b""
            self._face_bytes.emit(url, data)
            self._face_queue.task_done()

    def _on_face_bytes(self, url: str, data: bytes) -> None:
        self._face_loading.discard(url)
        if data:
            self._face_cache[url] = data
        pixmap = QPixmap()
        if data:
            pixmap.loadFromData(data)
        for row in range(self.custom_face_table.rowCount()):
            label = self.custom_face_table.cellWidget(row, 1)
            if label is None or label.property("face_url") != url:
                continue
            if pixmap.isNull():
                label.setText("失效")
                label.setToolTip("图片下载失败或格式不支持")
            else:
                label.setText("")
                label.setPixmap(
                    pixmap.scaled(
                        48,
                        48,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        title = self._pending_face_preview.pop(url, "")
        if title:
            if pixmap.isNull():
                self._notify(f"预览失败：{title}", False)
            else:
                _ImagePreviewDialog(title, pixmap, self).exec()

    def _preview_custom_face_item(self, row: int, column: int) -> None:
        if column != 1:
            return
        item = self.custom_face_table.item(row, 3)
        if item is None:
            return
        emoji_id = item.text().strip()
        url = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not url:
            self._notify("这个收藏表情没有预览地址。", False)
            return
        data = self._face_cache.get(url)
        if data:
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            _ImagePreviewDialog(f"{emoji_id} · 收藏表情", pixmap, self).exec()
            return
        self._pending_face_preview[url] = f"{emoji_id} · 收藏表情"
        self._ensure_face_bytes(url)
        self._notify("正在读取预览，稍等…", True)

    def _check_all_custom_faces(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for row in range(self.custom_face_table.rowCount()):
            item = self.custom_face_table.item(row, 0)
            if item is not None:
                item.setCheckState(state)
        self._update_custom_face_status()

    def _delete_selected_custom_faces(self) -> None:
        rows = self._selected_table_rows(self.custom_face_table)
        if not rows:
            self._notify("先在列表里选中要删除的行，Ctrl/Shift 可以多选。", False)
            return
        answer = QMessageBox.question(
            self,
            "删除收藏表情",
            f"从插件里移除选中的 {len(rows)} 个收藏表情？\n"
            "只影响插件是否使用，不会删除 QQ 里的收藏。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        for row in sorted(rows, reverse=True):
            self.custom_face_table.removeRow(row)
        if self.custom_face_table.rowCount() == 0:
            self.custom_face_enabled.setChecked(False)
            self._custom_faces_cleared = True
        self._update_custom_face_status()

    def _clear_custom_faces(self) -> None:
        total = self.custom_face_table.rowCount()
        if not total:
            return
        answer = QMessageBox.question(
            self,
            "一键删除全部",
            f"从插件里移除全部 {total} 个收藏表情？\n"
            "只影响插件是否使用，不会删除 QQ 里的收藏。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.custom_face_table.setRowCount(0)
        self.custom_face_enabled.setChecked(False)
        self._custom_faces_cleared = True
        self._update_custom_face_status("已清空。")

    def _refresh_custom_faces(self) -> None:
        current = [
            row["emoji_id"]
            for row in self._custom_face_rows()
            if row["checked"] and row["emoji_id"]
        ]
        if not current:
            current = list(self.service.settings["custom_face_ids"])
        self.refresh_custom_faces_btn.setEnabled(False)
        self.custom_face_status.setText("正在读取全部收藏表情…")

        def done(faces: list[dict[str, str]]) -> None:
            self.refresh_custom_faces_btn.setEnabled(True)
            if not faces:
                self.custom_face_status.setText(
                    "没有读到收藏表情，确认 SnowLuma 已登录且版本支持该动作。"
                )
                self._notify("读取收藏表情失败，先检查 SnowLuma 连接。", False)
                return
            rows = self._custom_face_rows()
            notes = {
                row["emoji_id"]: row["note"]
                for row in rows
                if row["emoji_id"] and row["note"]
            }
            descs = {
                row["emoji_id"]: row["desc"]
                for row in rows
                if row["emoji_id"] and row["desc"]
            }
            picker = _CustomFacePickerDialog(
                self,
                faces,
                current,
                notes,
                descs,
                self._ensure_face_bytes,
            )
            if picker.exec() != QDialog.DialogCode.Accepted:
                self.custom_face_status.setText(
                    f"已读取全部 {len(faces)} 个收藏表情，载入列表没有改动。"
                )
                return
            selected = picker.selected_rows()
            self._fill_custom_faces(
                [row["emoji_id"] for row in selected],
                selected,
                notes={row["emoji_id"]: row["note"] for row in selected},
                descs={row["emoji_id"]: row["desc"] for row in selected},
            )
            self._custom_faces_cleared = not selected
            if not selected:
                self.custom_face_enabled.setChecked(False)
            self._update_custom_face_status(
                f"已从 {len(faces)} 个收藏表情中载入 {len(selected)} 个。"
            )

        self.service.refresh_custom_faces_async(done)

    def _load_settings(self) -> None:
        settings = self.service.settings
        self._custom_faces_cleared = False
        self.http_edit.setText(settings["snowluma_http"])
        self.token_edit.setText(settings["access_token"])
        self.owner_edit.setText(settings["owner_qq"])
        self.host_edit.setText(settings["http_host"])
        self.port_spin.setValue(int(settings["http_port"]))
        self.path_edit.setText(settings["event_path"])
        self.secret_edit.setText(settings["event_secret"])
        self.auto_config_snowluma.setChecked(bool(settings["auto_config_snowluma"]))
        self.account_label.setText(self._account_status_text())
        self.auto_start_snowluma.setChecked(bool(settings["auto_start_snowluma"]))
        self.snowluma_dir_edit.setText(settings["snowluma_dir"])

        self.bot_name_edit.setText(settings["bot_name"])
        self.prefix_edit.setText(settings["command_prefix"])
        index = self.trigger_combo.findData(settings["group_trigger"])
        self.trigger_combo.setCurrentIndex(max(0, index))
        self.reply_chance.setValue(float(settings["reply_chance"]))
        self.max_replies.setValue(int(settings["max_replies_per_minute"]))
        self.max_chars.setValue(int(settings["max_reply_chars"]))
        self.auto_face.setChecked(bool(settings["auto_face"]))
        self.face_ids_edit.setText(",".join(settings["face_ids"]))
        self.face_chance.setValue(float(settings["face_probability"]))
        self.sticker_chance.setValue(float(settings["sticker_probability"]))
        self._fill_stickers(settings.get("sticker_items") or [])
        self.custom_face_enabled.setChecked(bool(settings["custom_face_enabled"]))
        self.custom_face_probability.setValue(
            float(settings["custom_face_probability"])
        )
        # 只显示已经勾选载入的收藏表情，读取过但没勾选的不自动放进来。
        self._fill_custom_faces(
            list(settings["custom_face_ids"]),
            self.service.custom_face_items(),
            select_all=False,
        )
        self.local_echo.setChecked(bool(settings["local_echo"]))
        self.announce.setChecked(bool(settings["announce"]))
        self.vision_enabled.setChecked(bool(settings["vision_enabled"]))
        self.memory_enabled.setChecked(bool(settings["memory_enabled"]))
        self.slang_enabled.setChecked(bool(settings["slang_enabled"]))
        self.habit_enabled.setChecked(bool(settings["habit_enabled"]))
        self.memory_interval.setValue(int(settings["memory_interval_minutes"]))
        self.memory_min_batch.setValue(int(settings["memory_min_batch"]))
        self.memory_batch.setValue(int(settings["memory_batch_size"]))
        self.memory_max.setValue(int(settings["memory_max_items"]))
        self.slang_max.setValue(int(settings["slang_max_terms"]))
        self.alive_enabled.setChecked(bool(settings.get("alive_enabled", True)))
        self.alive_recall.setValue(int(settings.get("alive_recall", 5)))
        self.alive_report.setChecked(bool(settings.get("alive_report", True)))

        self.qzone_enabled.setChecked(bool(settings["qzone_enabled"]))
        perm_index = self.qzone_perm.findData(settings["qzone_permission"])
        self.qzone_perm.setCurrentIndex(max(0, perm_index))
        self.qzone_targets.setText(",".join(settings["qzone_target_uins"]))
        self.qzone_auto_reply.setChecked(bool(settings["qzone_auto_reply"]))
        self.qzone_reply_interval.setValue(int(settings["qzone_reply_interval"]))
        self.qzone_reply_max.setValue(int(settings["qzone_reply_max"]))

        engine_index = self.tts_engine.findData(settings["tts_engine"])
        self.tts_engine.setCurrentIndex(max(0, engine_index))
        self._fill_tts_voice(str(settings["tts_windows_voice"]))
        self.tts_rate.setValue(int(settings["tts_rate"]))
        self.tts_volume.setValue(int(settings["tts_volume"]))
        self.tts_gpt_url.setText(str(settings["tts_gpt_sovits_url"]))
        self.tts_sovits_dir.setText(str(settings["tts_sovits_dir"]))
        if not str(settings["tts_sovits_dir"]).strip():
            detected = self.service.detect_sovits_path()
            if detected:
                self.tts_sovits_dir.setText(detected)
        self.tts_auto_start.setChecked(bool(settings["tts_auto_start"]))
        self.tts_ref_audio.setText(str(settings["tts_ref_audio"]))
        self.tts_prompt_text.setText(str(settings["tts_prompt_text"]))
        prompt_index = self.tts_prompt_lang.findData(settings["tts_prompt_lang"])
        self.tts_prompt_lang.setCurrentIndex(max(0, prompt_index))
        text_index = self.tts_text_lang.findData(settings["tts_text_lang"])
        self.tts_text_lang.setCurrentIndex(max(0, text_index))
        self.tts_speed.setValue(float(settings["tts_speed"]))
        self.tts_reply_enabled.setChecked(bool(settings["tts_reply_enabled"]))
        self.tts_reply_probability.setValue(float(settings["tts_reply_probability"]))
        self.tts_max_chars.setValue(int(settings["tts_max_chars"]))
        self._update_tts_engine_visibility()
        self._refresh_tts_voices()
        self._refresh_sovits_voices()
        self._refresh_voice_targets()

        self.persona_edit.setPlainText(self.service.persona_text())
        self._update_persona_count()

    def _collect_settings(self) -> dict[str, Any]:
        face_ids = [
            "".join(ch for ch in part if ch.isdigit())
            for part in re.split(r"[,，\s]+", self.face_ids_edit.text())
        ]
        custom_face_rows = self._custom_face_rows()
        custom_face_ids = [
            row["emoji_id"] for row in custom_face_rows if row["checked"]
        ]
        custom_face_notes = {
            row["emoji_id"]: row["note"]
            for row in custom_face_rows
            if row["emoji_id"] and row["note"]
        }
        custom_face_descs = {
            row["emoji_id"]: row["desc"]
            for row in custom_face_rows
            if row["emoji_id"] and row["desc"]
        }
        if not custom_face_rows and not self._custom_faces_cleared:
            custom_face_ids = list(self.service.settings["custom_face_ids"])
            custom_face_descs = dict(
                self.service.settings.get("custom_face_descs") or {}
            )
        sticker_rows = self._sticker_rows()
        return {
            "snowluma_http": self.http_edit.text().strip(),
            "access_token": self.token_edit.text().strip(),
            "owner_qq": "".join(ch for ch in self.owner_edit.text() if ch.isdigit()),
            "http_host": self.host_edit.text().strip() or "127.0.0.1",
            "http_port": self.port_spin.value(),
            "event_path": self.path_edit.text().strip() or "/onebot",
            "event_secret": self.secret_edit.text().strip(),
            "auto_config_snowluma": self.auto_config_snowluma.isChecked(),
            "auto_start_snowluma": self.auto_start_snowluma.isChecked(),
            "snowluma_dir": self.snowluma_dir_edit.text().strip(),
            "bot_name": self.bot_name_edit.text().strip() or "小猫",
            "command_prefix": self.prefix_edit.text().strip() or "/",
            "group_trigger": self.trigger_combo.currentData(),
            "reply_chance": self.reply_chance.value(),
            "max_replies_per_minute": self.max_replies.value(),
            "max_reply_chars": self.max_chars.value(),
            "auto_face": self.auto_face.isChecked(),
            "face_ids": [item for item in face_ids if item],
            "face_probability": self.face_chance.value(),
            "sticker_probability": self.sticker_chance.value(),
            "sticker_items": sticker_rows,
            "sticker_paths": [row["path"] for row in sticker_rows if row["enabled"]],
            "custom_face_enabled": self.custom_face_enabled.isChecked(),
            "custom_face_probability": self.custom_face_probability.value(),
            "custom_face_ids": custom_face_ids,
            "custom_face_notes": custom_face_notes,
            "custom_face_descs": custom_face_descs,
            "custom_face_use_all": False,
            "local_echo": self.local_echo.isChecked(),
            "announce": self.announce.isChecked(),
            "vision_enabled": self.vision_enabled.isChecked(),
            "memory_enabled": self.memory_enabled.isChecked(),
            "slang_enabled": self.slang_enabled.isChecked(),
            "habit_enabled": self.habit_enabled.isChecked(),
            "memory_interval_minutes": self.memory_interval.value(),
            "memory_min_batch": self.memory_min_batch.value(),
            "memory_batch_size": self.memory_batch.value(),
            "memory_max_items": self.memory_max.value(),
            "slang_max_terms": self.slang_max.value(),
            "alive_enabled": self.alive_enabled.isChecked(),
            "alive_recall": self.alive_recall.value(),
            "alive_report": self.alive_report.isChecked(),
            "watch_users": [
                str(self.watch_list.item(index).data(Qt.ItemDataRole.UserRole))
                for index in range(self.watch_list.count())
                if self.watch_list.item(index) is not None
            ],
            "qzone_enabled": self.qzone_enabled.isChecked(),
            "qzone_permission": self.qzone_perm.currentData(),
            "qzone_target_uins": [
                "".join(ch for ch in part if ch.isdigit())
                for part in re.split(r"[,，\s]+", self.qzone_targets.text())
                if "".join(ch for ch in part if ch.isdigit())
            ],
            "qzone_auto_reply": self.qzone_auto_reply.isChecked(),
            "qzone_reply_interval": self.qzone_reply_interval.value(),
            "qzone_reply_max": self.qzone_reply_max.value(),
            "tts_engine": self.tts_engine.currentData() or "windows",
            "tts_windows_voice": self.tts_voice_combo.currentText().strip(),
            "tts_rate": self.tts_rate.value(),
            "tts_volume": self.tts_volume.value(),
            "tts_gpt_sovits_url": self.tts_gpt_url.text().strip(),
            "tts_sovits_dir": self.tts_sovits_dir.text().strip(),
            "tts_auto_start": self.tts_auto_start.isChecked(),
            "tts_ref_audio": self.tts_ref_audio.text().strip(),
            "tts_prompt_text": self.tts_prompt_text.text().strip(),
            "tts_prompt_lang": self.tts_prompt_lang.currentData() or "zh",
            "tts_text_lang": self.tts_text_lang.currentData() or "zh",
            "tts_speed": self.tts_speed.value(),
            "tts_reply_enabled": self.tts_reply_enabled.isChecked(),
            "tts_reply_probability": self.tts_reply_probability.value(),
            "tts_max_chars": self.tts_max_chars.value(),
        }

    def _refresh_all(self) -> None:
        self._refresh_status()
        self._refresh_whitelist()
        self._refresh_memory()
        self._refresh_slang()
        self._refresh_habits()
        self._refresh_voice_targets()
        self._refresh_diagnostics()

    def _account_status_text(self, snapshot: dict[str, Any] | None = None) -> str:
        snapshot = snapshot if snapshot is not None else self.service.snapshot()
        text = str(snapshot.get("snowluma_account") or "").strip()
        if not text:
            return "还没有识别账号，点「识别并配置」或保存设置会自动检测。"
        if snapshot.get("snowluma_http_blocked"):
            return f"{text}（OneBot HTTP 没有监听，点「接管并重启」恢复连接）"
        if snapshot.get("snowluma_restart_hint"):
            return f"{text}（配置已更新，重启 SnowLuma 后事件上报生效）"
        return text

    def _refresh_status(self) -> None:
        snapshot = self.service.snapshot()
        connection = snapshot["connection_ok"]
        if not self.service.started:
            self.state_label.setText("● 未运行")
            self.state_label.setToolTip("插件没有在运行，先到插件管理里启用。")
            self.state_label.setStyleSheet(f"color: {MUTED};")
        else:
            if connection is True:
                text, color = "已连接", OK
            elif connection is False:
                text, color = "连接失败", ERROR
            else:
                text, color = "等待检查", WARN
            port = snapshot["event_port"]
            port_text = f"端口 {port}" if port else "端口未启动"
            self.state_label.setText(f"● {text} · {port_text}")
            self.state_label.setToolTip(
                f"SnowLuma：{snapshot['http']}\n事件地址：{snapshot['event_url']}"
            )
            self.state_label.setStyleSheet(f"color: {color};")
        self.event_url_label.setText(f"把 SnowLuma 的事件上报地址填成：{snapshot['event_url']}")
        if hasattr(self, "account_label"):
            self.account_label.setText(self._account_status_text(snapshot))
        managed = snapshot.get("snowluma_managed") or {}
        if managed.get("managed"):
            auto_text = f"插件已启动 SnowLuma（PID {managed.get('pid')}）。"
        elif not snapshot.get("auto_start_snowluma"):
            auto_text = "自动启动已关闭。"
        elif managed.get("external"):
            auto_text = "SnowLuma 已在运行，插件没有接管它的进程。"
        else:
            auto_text = "等待自动启动，或 SnowLuma 已经在别处运行。"
        self.auto_state_label.setText(auto_text)
        if hasattr(self, "sovits_state"):
            service_state = snapshot.get("sovits_managed") or {}
            if service_state.get("managed"):
                text = f"插件已启动（PID {service_state.get('pid')}）"
            elif service_state.get("external"):
                text = "已在别处运行，插件不接管这个实例"
            elif service_state.get("error"):
                text = str(service_state["error"])
            elif not snapshot.get("tts_auto_start"):
                text = "未运行（自动启动已关闭）"
            else:
                text = "未运行"
            self.sovits_state.setText(text)
        self.owner_label.setText(
            f"主人 QQ：{snapshot['owner_qq'] or '未设置'}（主人消息会自动放行）"
        )
        if self.diag_state is not None:
            state_text = {True: "已连接", False: "连接失败", None: "还没检查"}.get(
                connection, "还没检查"
            )
            self.diag_state.setText(state_text)
            self.diag_http.setText(snapshot["http"])
            self.diag_event.setText(snapshot["event_url"])
            self.diag_audience.setText(
                f"好友 {snapshot['private_count']} 个，群 {snapshot['group_count']} 个，"
                f"盯人 {snapshot.get('watch_count', 0)} 个"
            )
            self.diag_data.setText(
                f"记忆 {snapshot['memory_count']} 条，黑话 {snapshot['slang_count']} 条，"
                f"TTS {snapshot.get('tts_engine', 'windows')}"
                f"{'（已配置）' if snapshot.get('tts_configured') else '（未配置）'}，"
                f"收藏表情 {snapshot.get('custom_face_count', 0)} 个，"
                f"QQ 空间{'开启' if snapshot['qzone_enabled'] else '关闭'}"
            )
        self._refresh_alive(snapshot.get("alive"))
        last = float(snapshot.get("qzone_last_check", 0) or 0)
        stamp = time.strftime("%m-%d %H:%M", time.localtime(last)) if last else "还没检查"
        if hasattr(self, "qzone_auto_status"):
            self.qzone_auto_status.setText(
                f"已回复 {snapshot.get('qzone_replied_count', 0)} 条评论；上次检查：{stamp}"
            )

    def _refresh_whitelist(self) -> None:
        items = self.service.allow_items()
        notes = self.service.allow_notes()
        for widget, kind in (
            (self.private_list, "private"),
            (self.group_list, "group"),
        ):
            widget.blockSignals(True)
            widget.clear()
            for value in items[kind]:
                note = notes.get(f"{kind}:{value}", "")
                item = QListWidgetItem(f"{value}  ·  {note}" if note else value)
                item.setData(Qt.ItemDataRole.UserRole, value)
                if note:
                    item.setToolTip(note)
                widget.addItem(item)
            widget.blockSignals(False)
        self.private_note.clear()
        self.group_note.clear()
        self._refresh_watch()

    def _refresh_watch(self) -> None:
        if not hasattr(self, "watch_list"):
            return
        self.watch_list.clear()
        for value in self.service.watch_items():
            item = QListWidgetItem(value)
            item.setData(Qt.ItemDataRole.UserRole, value)
            self.watch_list.addItem(item)

    def _refresh_alive(self, alive: dict[str, Any] | None) -> None:
        if not hasattr(self, "alive_status"):
            return
        info = alive if isinstance(alive, dict) else {}
        if not info.get("enabled"):
            self.alive_status.setText("未接入：回复只使用本地人格卡和记忆。")
            return
        if not info.get("available"):
            self.alive_status.setText(
                "未检测到可用的内核导出：请安装并启用「活人感内核（姐妹人格与记忆）」，"
                "或等它在桌宠里运行一分钟后再刷新。"
            )
            return
        age = float(info.get("age_seconds") or 0)
        self.alive_status.setText(
            f"已接入：名字 {info.get('name') or '未命名'}，"
            f"状态 {info.get('state') or '未知'}，"
            f"长期记忆 {info.get('memories', 0)} 条、情节 {info.get('episodes', 0)} 条，"
            f"导出 {max(0, int(age))} 秒前。"
        )

    def _refresh_memory(self) -> None:
        self.memory_list.clear()
        for item in self.service.memory_items(200):
            text = " ".join(str(item.get("text", "")).split())[:120]
            widget_item = QListWidgetItem(f"{text}  ·  {int(item.get('importance', 0))}")
            widget_item.setData(Qt.ItemDataRole.UserRole, str(item.get("id", "")))
            self.memory_list.addItem(widget_item)
        self.memory_status.setText(f"共 {self.memory_list.count()} 条长期记忆。")

    def _refresh_slang(self) -> None:
        terms = self.service.slang_items()
        self.slang_table.setRowCount(len(terms))
        for row, item in enumerate(terms):
            self.slang_table.setItem(
                row, 0, QTableWidgetItem(str(item.get("term", "")))
            )
            self.slang_table.setItem(
                row, 1, QTableWidgetItem(str(item.get("meaning", "")))
            )
            self.slang_table.setItem(
                row, 2, QTableWidgetItem(str(int(item.get("count", 0))))
            )

    def _refresh_habits(self) -> None:
        rows = self.service.habit_rows()
        self.habit_table.setRowCount(len(rows))
        for row, item in enumerate(rows):
            conversation = str(item.get("conversation", ""))
            updated = float(item.get("updated_at", 0) or 0)
            stamp = (
                time.strftime("%m-%d %H:%M", time.localtime(updated)) if updated else "-"
            )
            values = [
                conversation,
                str(item.get("count", 0)),
                f"{float(item.get('short_rate', 0)) * 100:.0f}%",
                str(item.get("question", 0)),
                str(item.get("faces", 0)),
                stamp,
            ]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, conversation)
                self.habit_table.setItem(row, column, cell)

    def _refresh_diagnostics(self) -> None:
        self._refresh_status()
        self.log_view.setPlainText(self.service.log_tail(40) or "还没有日志。")

    def _update_persona_count(self) -> None:
        self.persona_count.setText(f"{len(self.persona_edit.toPlainText())} / 8000 字")

    # ---------- 操作 ----------

    def _notify(self, text: str, ok: bool = True) -> None:
        color = OK if ok else ERROR
        self.message.setText(text)
        self.message.setStyleSheet(f"color: {color}; font-size: 11px;")

    def _apply_settings(self, silent: bool = False) -> None:
        result = self.service.apply_settings(self._collect_settings())
        self._load_settings()
        self._refresh_all()
        if not silent or not result.get("ok"):
            self._notify(str(result.get("message", "")), bool(result.get("ok")))
        if result.get("ok") and not silent and self.auto_config_snowluma.isChecked():
            # 保存时顺带对齐 SnowLuma 账号，避免用户还要再点一次按钮。
            self._auto_configure_snowluma()

    def _probe(self) -> None:
        self.test_result.setText("正在检测…")
        self.test_result.setStyleSheet(f"color: {MUTED}; font-size: 11px;")

        def done(ok: bool, text: str) -> None:
            self.test_result.setText(text)
            self.test_result.setStyleSheet(
                f"color: {OK if ok else ERROR}; font-size: 11px;"
            )
            self._refresh_status()

        self.service.probe(done)

    def _copy_event_url(self) -> None:
        snapshot = self.service.snapshot()
        QGuiApplication.clipboard().setText(snapshot["event_url"])
        self._notify("事件地址已复制。")

    def _detect_snowluma_dir(self) -> None:
        from .snowluma import detect_snowluma_dir

        folder = detect_snowluma_dir(self.snowluma_dir_edit.text().strip())
        if folder is None:
            self._notify("没找到 SnowLuma，请手动选择包含 index.mjs 的文件夹。", False)
            return
        self.snowluma_dir_edit.setText(str(folder))
        self._notify(f"已找到 SnowLuma：{folder}")

    def _browse_snowluma_dir(self) -> None:
        start = self.snowluma_dir_edit.text().strip() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "选择 SnowLuma 目录", start)
        if folder:
            self.snowluma_dir_edit.setText(folder)

    def _takeover_snowluma(self) -> None:
        answer = QMessageBox.question(
            self,
            "接管 SnowLuma",
            "会结束当前正在运行的 SnowLuma（node.exe），再由插件在后台重新启动。\n"
            "QQ 登录状态保存在 SnowLuma 自己的配置里，不会丢失。确定继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._notify("正在结束旧的 SnowLuma 并重新启动…")

        def done(text: str) -> None:
            self._notify(text)
            self._refresh_status()

        self.service.takeover_snowluma(done)

    def _auto_configure_snowluma(self) -> None:
        self._notify("正在识别 SnowLuma 账号并写入配置…")

        def done(ok: bool, message: str, needs_restart: bool) -> None:
            self._load_settings()
            self._refresh_all()
            self._notify(message, ok)
            if not ok or not needs_restart:
                return
            blocked = bool(self.service.snapshot().get("snowluma_http_blocked"))
            reason = (
                "SnowLuma 正在运行，但 OneBot HTTP 没有监听，需要重启才能恢复连接。\n"
                if blocked
                else "配置已经写入，但 SnowLuma 正在运行，需要重启后新的事件上报才会生效。\n"
            )
            answer = QMessageBox.question(
                self,
                "重启 SnowLuma",
                reason + "要现在接管并重启吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self._notify("正在结束旧的 SnowLuma 并重新启动…")

                def restarted(text: str) -> None:
                    self._notify(text)
                    self._refresh_status()

                self.service.takeover_snowluma(restarted)

        self.service.auto_configure_snowluma_async(done, self._collect_settings())

    def _allow_target_value(self, kind: str) -> str:
        widget = self.private_list if kind == "private" else self.group_list
        current = widget.currentItem()
        if current is None:
            return ""
        value = str(current.data(Qt.ItemDataRole.UserRole) or "")
        return value or current.text().split("  ·  ")[0].strip()

    def _load_allow_note(self, kind: str) -> None:
        target = self._allow_target_value(kind)
        note = self.private_note if kind == "private" else self.group_note
        note.setText(self.service.allow_note(kind, target) if target else "")

    def _select_allow_target(self, kind: str, target: str) -> None:
        widget = self.private_list if kind == "private" else self.group_list
        for row in range(widget.count()):
            item = widget.item(row)
            if item is not None and str(item.data(Qt.ItemDataRole.UserRole)) == target:
                widget.setCurrentRow(row)
                return

    def _save_allow_note(self, kind: str) -> None:
        target = self._allow_target_value(kind)
        if not target:
            self._notify("先选中要加备注的好友或群。", False)
            return
        note = self.private_note if kind == "private" else self.group_note
        text = self.service.set_allow_note(kind, target, note.text())
        self._refresh_whitelist()
        self._select_allow_target(kind, target)
        self._notify(text, text.startswith("已"))

    def _allow_change(self, kind: str, add: bool) -> None:
        if add:
            source = self.private_input if kind == "private" else self.group_input
            note_input = self.private_note if kind == "private" else self.group_note
            target = source.text().strip()
            if not target:
                self._notify("先填 QQ 号或群号。", False)
                return
            text = self.service.allow_target_text(
                kind, target, True, note_input.text().strip()
            )
            if not text.startswith("已"):
                self._notify(text, False)
                return
            source.clear()
            note_input.clear()
        else:
            target = self._allow_target_value(kind)
            if not target:
                self._notify("先选中要删除的条目。", False)
                return
            text = self.service.allow_target_text(kind, target, False)
        self._refresh_whitelist()
        self._refresh_status()
        self._notify(text, text.startswith("已"))

    def _watch_add(self) -> None:
        target = self.watch_input.text().strip()
        if not target:
            self._notify("先填要盯的 QQ 号。", False)
            return
        message = self.service.watch_add(target)
        if message.startswith("已"):
            self.watch_input.clear()
        self._refresh_watch()
        self._refresh_status()
        self._notify(message, message.startswith("已"))

    def _watch_remove(self) -> None:
        current = self.watch_list.currentItem()
        if current is None:
            self._notify("先选中要取消的 QQ 号。", False)
            return
        value = str(current.data(Qt.ItemDataRole.UserRole) or current.text())
        message = self.service.watch_remove(value)
        self._refresh_watch()
        self._refresh_status()
        self._notify(message, message.startswith("已"))

    def _save_persona(self) -> None:
        try:
            message = self.service.set_persona_text(self.persona_edit.toPlainText())
        except ValueError as exc:
            self._notify(str(exc), False)
            return
        self._notify(message)

    def _reset_persona(self) -> None:
        message = self.service.reset_persona()
        self.persona_edit.setPlainText(self.service.persona_text())
        self._notify(message)

    def _add_memory(self) -> None:
        text = self.memory_input.text().strip()
        if not text:
            self._notify("先输入要记住的内容。", False)
            return
        message = self.service.add_memory_text(text)
        self.memory_input.clear()
        self._refresh_memory()
        self._refresh_status()
        self._notify(message, message.startswith("记住"))

    def _delete_memory(self) -> None:
        current = self.memory_list.currentItem()
        if current is None:
            self._notify("先选中要删除的记忆。", False)
            return
        keyword = str(current.data(Qt.ItemDataRole.UserRole) or current.text())
        message = self.service.remove_memory_text(keyword)
        self._refresh_memory()
        self._refresh_status()
        self._notify(message)

    def _compact_memory(self) -> None:
        self.memory_status.setText("正在整理聊天记录…")

        def done(text: str) -> None:
            self._refresh_memory()
            self._refresh_slang()
            self._refresh_status()
            self._notify(text, not text.startswith("整理失败"))

        self.service.compact_now(done)

    def _delete_habit(self) -> None:
        row = self.habit_table.currentRow()
        if row < 0:
            self._notify("先选中要删除的会话。", False)
            return
        cell = self.habit_table.item(row, 0)
        conversation = str(cell.data(Qt.ItemDataRole.UserRole) or cell.text()) if cell else ""
        if not conversation:
            self._notify("没读到会话，刷新后再试。", False)
            return
        answer = QMessageBox.question(
            self,
            "删除聊天习惯",
            f"删除 {conversation} 的习惯统计？\n长期记忆和黑话库不受影响。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        message = self.service.remove_habit(conversation)
        self._refresh_habits()
        self._refresh_status()
        self._notify(message, message.startswith("已"))

    def _add_slang(self) -> None:
        term = self.slang_term.text().strip()
        if not term:
            self._notify("先填词。", False)
            return
        message = self.service.add_slang_text(term, self.slang_meaning.text().strip())
        self.slang_term.clear()
        self.slang_meaning.clear()
        self._refresh_slang()
        self._refresh_status()
        self._notify(message, message.startswith("收进"))

    def _delete_slang(self) -> None:
        row = self.slang_table.currentRow()
        if row < 0:
            self._notify("先选中要删除的词。", False)
            return
        item = self.slang_table.item(row, 0)
        if item is None:
            return
        message = self.service.remove_slang_text(item.text())
        self._refresh_slang()
        self._refresh_status()
        self._notify(message)

    def _publish_qzone(self) -> None:
        text = self.qzone_text.toPlainText().strip()
        if not text:
            self._notify("说说内容为空。", False)
            return
        self._apply_settings(silent=True)
        self.qzone_result.setPlainText("正在发布…")

        def done(ok: bool, message: str) -> None:
            self.qzone_result.setPlainText(message)
            self._notify(message, ok)

        self.service.qzone_action("publish", text, done)

    def _delete_qzone(self) -> None:
        tid = self.qzone_tid.text().strip()
        if not tid:
            self._notify("先填说说 id。", False)
            return

        def done(ok: bool, message: str) -> None:
            self.qzone_result.setPlainText(message)
            self._notify(message, ok)

        self.service.qzone_action("delete", tid, done)

    def _qzone_action(self, action: str) -> None:
        self.qzone_result.setPlainText("正在读取…")

        def done(ok: bool, message: str) -> None:
            self.qzone_result.setPlainText(message)
            self._notify(message if ok else message, ok)

        self.service.qzone_action(action, "", done)

    def _send_test(self) -> None:
        target = self.send_target.text().strip()
        text = self.send_text.text().strip()
        if not target or not text:
            self._notify("目标或内容为空。", False)
            return

        def done(ok: bool, message: str) -> None:
            self._notify(message, ok)

        self.service.send_test(target, text, done)

    # ---------- TTS 语音操作 ----------

    def _fill_tts_voice(self, voice: str) -> None:
        text = str(voice or "").strip()
        if not text:
            return
        index = self.tts_voice_combo.findText(text)
        if index >= 0:
            self.tts_voice_combo.setCurrentIndex(index)
        else:
            self.tts_voice_combo.setEditText(text)

    def _refresh_tts_voices(self, force: bool = False) -> None:
        if getattr(self, "_tts_voices_loaded", False) and not force:
            return
        current = self.tts_voice_combo.currentText().strip()
        voices = self.service.tts_voices()
        self.tts_voice_combo.blockSignals(True)
        self.tts_voice_combo.clear()
        self.tts_voice_combo.addItems(voices)
        self.tts_voice_combo.blockSignals(False)
        self._fill_tts_voice(current)
        self._tts_voices_loaded = True
        if voices:
            self.tts_status.setText(f"检测到 {len(voices)} 个 Windows 语音。")
        else:
            self.tts_status.setText(
                "没有读到 Windows 语音，可以手填语音名，或改用 GPT-SoVITS。"
            )

    def _update_tts_engine_visibility(self) -> None:
        engine = self.tts_engine.currentData() or "windows"
        self.tts_windows_box.setVisible(engine == "windows")
        self.tts_gpt_box.setVisible(engine == "gpt_sovits")

    def _browse_tts_ref(self) -> None:
        current = self.tts_ref_audio.text().strip()
        start = str(Path(current).parent) if current else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择参考音频",
            start,
            "音频文件 (*.wav *.mp3 *.flac *.ogg *.m4a);;所有文件 (*)",
        )
        if path:
            self.tts_ref_audio.setText(path)

    def _detect_sovits_dir(self) -> None:
        folder = self.service.detect_sovits_path()
        if not folder:
            self._notify(
                "没找到 GPT-SoVITS，请手动选择包含 api_v2.py 的整合包根目录。", False
            )
            return
        self.tts_sovits_dir.setText(folder)
        self._refresh_sovits_voices(force=True)
        self._notify(f"已找到 GPT-SoVITS：{folder}")

    def _browse_sovits_dir(self) -> None:
        start = self.tts_sovits_dir.text().strip() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "选择 GPT-SoVITS 目录", start)
        if folder:
            self.tts_sovits_dir.setText(folder)
            self._refresh_sovits_voices(force=True)

    def _refresh_sovits_voices(self, force: bool = False) -> None:
        current = self.tts_ref_audio.text().strip()
        voices = self.service.sovits_voices(self.tts_sovits_dir.text().strip())
        self._sovits_voices = voices
        self.tts_sovits_voice.blockSignals(True)
        self.tts_sovits_voice.clear()
        self.tts_sovits_voice.addItem("（直接使用下面的参考音频路径）", "")
        for item in voices:
            path = str(item.get("path") or "")
            label = str(item.get("name") or Path(path).stem)
            text = str(item.get("text") or "").strip()
            if text:
                label = f"{label} · {text[:16]}"
            self.tts_sovits_voice.addItem(label, path)
        index = self.tts_sovits_voice.findData(current)
        if index >= 0:
            self.tts_sovits_voice.setCurrentIndex(index)
        self.tts_sovits_voice.blockSignals(False)
        if voices:
            self.tts_status.setText(f"扫描到 {len(voices)} 个参考音色。")
        else:
            self.tts_status.setText(
                "没在 refs 目录里找到 wav，先把参考音频放进去再扫描。"
            )

    def _apply_sovits_voice(self, index: int) -> None:
        if index < 0:
            return
        path = str(self.tts_sovits_voice.itemData(index) or "")
        if not path:
            return
        self.tts_ref_audio.setText(path)
        for item in getattr(self, "_sovits_voices", []):
            if item.get("path") == path:
                if item.get("text"):
                    self.tts_prompt_text.setText(str(item["text"]))
                break
        self.tts_status.setText(f"已选择音色：{Path(path).stem}")

    def _start_sovits(self) -> None:
        self.sovits_state.setText("正在启动 GPT-SoVITS…首次加载模型约 20~40 秒。")

        def done(ok: bool, message: str) -> None:
            self._notify(message, ok)
            self._refresh_status()

        self.service.start_sovits(done, self.tts_sovits_dir.text().strip())

    def _stop_sovits(self) -> None:
        def done(ok: bool, message: str) -> None:
            self._notify(message, ok)
            self._refresh_status()

        self.service.stop_sovits(done)

    def _refresh_voice_targets(self) -> None:
        current = self.voice_target.currentText().strip()
        self.voice_target.blockSignals(True)
        self.voice_target.clear()
        items = self.service.allow_items()
        for value in items["private"]:
            self.voice_target.addItem(f"好友 {value}", f"private:{value}")
        for value in items["group"]:
            self.voice_target.addItem(f"群 {value}", f"group:{value}")
        self.voice_target.setCurrentIndex(-1)
        self.voice_target.setEditText(current)
        self.voice_target.blockSignals(False)

    def _voice_target_value(self) -> str:
        text = self.voice_target.currentText().strip()
        data = self.voice_target.currentData()
        index = self.voice_target.currentIndex()
        if (
            data
            and index >= 0
            and text == self.voice_target.itemText(index)
        ):
            return str(data)
        return text

    def _preview_tts(self) -> None:
        text = self.tts_text.toPlainText().strip()
        if not text:
            self._notify("先输入要合成的文字。", False)
            return
        self.tts_status.setText("正在合成试听音频…")

        def done(path: str, error: str) -> None:
            if error:
                self.tts_status.setText(f"合成失败：{error}")
                self._notify(f"合成失败：{error}", False)
                return
            self.tts_status.setText(f"试听文件：{path}")
            self._notify("试听音频已生成，正在打开。")
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

        self.service.preview_tts(text, done)

    def _send_tts_text(self) -> None:
        target = self._voice_target_value()
        text = self.tts_text.toPlainText().strip()
        if not target:
            self._notify("先选择或填写发送对象。", False)
            return
        if not text:
            self._notify("先输入要合成的文字。", False)
            return
        self.tts_status.setText("正在合成并发送…")

        def done(ok: bool, message: str) -> None:
            self.tts_status.setText(message)
            self._notify(message, ok)

        self.service.send_tts(target, text, done)

    def _open_folder(self) -> None:
        path = Path(str(getattr(self.service, "state_root", "")))
        if path.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:
            self._notify("数据目录还没创建。", False)
