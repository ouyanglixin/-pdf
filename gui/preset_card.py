from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFrame, QLabel, QMenu, QVBoxLayout


class PresetCard(QFrame):
    pdf_dropped = Signal(dict, list)
    edit_requested = Signal(dict)
    delete_requested = Signal(dict)
    preferences_requested = Signal(dict)
    test_print_requested = Signal(dict)

    def __init__(self, preset: dict, task_count: int = 0, parent=None) -> None:
        super().__init__(parent)
        self.preset = preset
        self.setAcceptDrops(True)
        self.setMinimumHeight(148)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("PresetCard")

        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        self.title_label = QLabel()
        self.title_label.setObjectName("CardTitle")
        self.printer_label = QLabel()
        self.printer_label.setWordWrap(True)
        self.meta_label = QLabel()
        self.count_label = QLabel()
        self.tip_label = QLabel("拖入 PDF 到这里")
        self.tip_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tip_label.setObjectName("DropTip")

        layout.addWidget(self.title_label)
        layout.addWidget(self.printer_label)
        layout.addWidget(self.meta_label)
        layout.addWidget(self.count_label)
        layout.addStretch(1)
        layout.addWidget(self.tip_label)
        self.update_content(task_count)

    def update_content(self, task_count: int = 0) -> None:
        self.title_label.setText(str(self.preset.get("preset_name") or "未命名预设"))
        self.printer_label.setText(f"队列：{self.preset.get('windows_printer_name', '')}")
        orientation_labels = {"auto": "自动横纵向", "portrait": "纵向", "landscape": "横向"}
        orientation = orientation_labels.get(str(self.preset.get("paper_orientation", "auto")), "自动横纵向")
        meta = " / ".join(
            value
            for value in (
                str(self.preset.get("paper_size", "")),
                orientation,
                str(self.preset.get("color_mode", "")),
                str(self.preset.get("duplex", "")),
                str(self.preset.get("tray", "")),
            )
            if value
        )
        self.meta_label.setText(meta)
        self.count_label.setText(f"当前任务：{task_count} 个，默认份数：{self.preset.get('copies', 1)}")

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            pdfs = self._pdf_paths_from_event(event)
            if pdfs:
                event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths = self._pdf_paths_from_event(event)
        if paths:
            self.pdf_dropped.emit(self.preset, paths)
            event.acceptProposedAction()

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        edit_action = QAction("编辑预设", self)
        delete_action = QAction("删除预设", self)
        preferences_action = QAction("打开打印首选项", self)
        test_action = QAction("测试打印", self)
        edit_action.triggered.connect(lambda: self.edit_requested.emit(self.preset))
        delete_action.triggered.connect(lambda: self.delete_requested.emit(self.preset))
        preferences_action.triggered.connect(lambda: self.preferences_requested.emit(self.preset))
        test_action.triggered.connect(lambda: self.test_print_requested.emit(self.preset))
        menu.addAction(edit_action)
        menu.addAction(preferences_action)
        menu.addAction(test_action)
        menu.addSeparator()
        menu.addAction(delete_action)
        menu.exec(event.globalPos())

    def mouseDoubleClickEvent(self, event) -> None:
        self.edit_requested.emit(self.preset)
        super().mouseDoubleClickEvent(event)

    def _pdf_paths_from_event(self, event) -> list[str]:
        paths = []
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.is_file() and path.suffix.lower() == ".pdf":
                paths.append(str(path))
        return paths
