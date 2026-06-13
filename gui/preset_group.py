from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from gui.preset_card import PresetCard


class PresetGroup(QFrame):
    pdf_dropped = Signal(dict, list)
    edit_requested = Signal(dict)
    delete_requested = Signal(dict)
    preferences_requested = Signal(dict)
    test_print_requested = Signal(dict)
    collapsed_changed = Signal(str, bool)

    def __init__(self, group_name: str, presets: list[tuple[dict, dict]], collapsed: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.group_name = group_name
        self.presets = presets
        self.cards: list[PresetCard] = []
        self.columns = 0
        self.setObjectName("PresetGroup")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 12)
        outer.setSpacing(8)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        self.toggle_button = QToolButton()
        self.toggle_button.setObjectName("GroupToggle")
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(not collapsed)
        self.toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_button.toggled.connect(self._on_toggled)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("GroupSummary")
        header.addWidget(self.toggle_button)
        header.addStretch(1)
        header.addWidget(self.summary_label)
        outer.addLayout(header)

        self.content = QWidget()
        self.grid = QGridLayout(self.content)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(10)
        outer.addWidget(self.content)

        for preset, task_stats in presets:
            card = PresetCard(preset, task_stats.get("total", 0), task_stats.get("sent", 0))
            card.pdf_dropped.connect(lambda item, paths: self.pdf_dropped.emit(item, paths))
            card.edit_requested.connect(lambda item: self.edit_requested.emit(item))
            card.delete_requested.connect(lambda item: self.delete_requested.emit(item))
            card.preferences_requested.connect(lambda item: self.preferences_requested.emit(item))
            card.test_print_requested.connect(lambda item: self.test_print_requested.emit(item))
            self.cards.append(card)

        self._update_header()
        self._apply_collapsed(collapsed)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout_cards()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._relayout_cards()

    def _on_toggled(self, expanded: bool) -> None:
        collapsed = not expanded
        self._apply_collapsed(collapsed)
        self.collapsed_changed.emit(self.group_name, collapsed)

    def _apply_collapsed(self, collapsed: bool) -> None:
        self.content.setVisible(not collapsed)
        self.toggle_button.setArrowType(Qt.ArrowType.RightArrow if collapsed else Qt.ArrowType.DownArrow)
        self._update_header()
        if not collapsed:
            self._relayout_cards()

    def _update_header(self) -> None:
        count = len(self.presets)
        total_tasks = sum(task_stats.get("total", 0) for _, task_stats in self.presets)
        self.toggle_button.setText(self.group_name)
        self.summary_label.setText(f"{count} 个预设 · {total_tasks} 个任务")

    def _relayout_cards(self) -> None:
        if not self.content.isVisible():
            return
        available_width = max(1, self.content.width())
        columns = max(1, min(4, available_width // 180))
        if columns == self.columns and self.grid.count() == len(self.cards):
            return
        self.columns = columns
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        for index, card in enumerate(self.cards):
            row = index // columns
            column = index % columns
            self.grid.addWidget(card, row, column)
        for column in range(4):
            self.grid.setColumnStretch(column, 1 if column < columns else 0)
