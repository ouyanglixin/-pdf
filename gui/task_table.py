from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QSpinBox, QTableWidget, QTableWidgetItem

from core.task_manager import SENT


class TaskTable(QTableWidget):
    copies_changed = Signal(str, int)

    HEADERS = ["序号", "选项", "文件名", "完整路径", "页数", "首页尺寸", "纸张", "横纵向", "份数", "绑定预设", "打印机队列", "状态"]
    CHECK_COLUMN = 1
    COPIES_COLUMN = 8

    def __init__(self, parent=None) -> None:
        super().__init__(0, len(self.HEADERS), parent)
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.setAlternatingRowColors(True)
        self.setColumnWidth(0, 56)
        self.setColumnWidth(1, 56)
        self.setColumnWidth(2, 180)
        self.setColumnWidth(3, 300)
        self.setColumnWidth(6, 72)
        self.setColumnWidth(7, 96)
        self.setColumnWidth(8, 72)
        self.setColumnWidth(10, 260)
        self._task_ids: list[str] = []

    def load_tasks(self, tasks: list[dict]) -> None:
        checked_ids = self.checked_task_ids()
        self.setRowCount(0)
        self._task_ids = []
        for index, task in enumerate(tasks, start=1):
            self.add_or_update_task(task, index, task["task_id"] in checked_ids)
        self.resizeRowsToContents()

    def add_or_update_task(self, task: dict, sequence: int | None = None, checked: bool | None = None) -> None:
        task_id = task["task_id"]
        row = self._row_for_task(task_id)
        if row < 0:
            row = self.rowCount()
            self.insertRow(row)
            self._task_ids.append(task_id)
        if sequence is None:
            sequence = row + 1
        if checked is None:
            checked = self._is_row_checked(row)
        values = [
            sequence,
            "",
            task.get("file_name", ""),
            task.get("file_path", ""),
            task.get("page_count", ""),
            task.get("first_page_size", ""),
            task.get("paper_size", ""),
            self._orientation_text(task),
            "",
            task.get("preset_name", ""),
            task.get("printer_name", ""),
            self._status_text(task),
        ]
        is_sent = task.get("status") == SENT
        for column, value in enumerate(values):
            if column == self.CHECK_COLUMN:
                item = QTableWidgetItem()
                item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._apply_row_highlight(item, is_sent)
                self.setItem(row, column, item)
                continue
            if column == self.COPIES_COLUMN:
                continue
            item = QTableWidgetItem(str(value))
            if column in (0, 4, 6, 7, 8):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._apply_row_highlight(item, is_sent)
            self.setItem(row, column, item)
        spin = QSpinBox()
        spin.setRange(1, 999)
        spin.setValue(int(task.get("copies") or 1))
        spin.valueChanged.connect(lambda value, tid=task_id: self.copies_changed.emit(tid, value))
        if is_sent:
            spin.setStyleSheet("QSpinBox { background: #edf8f1; color: #12652f; border: 1px solid #b7e3c4; }")
        self.setCellWidget(row, self.COPIES_COLUMN, spin)

    def selected_task_ids(self) -> set[str]:
        checked = self.checked_task_ids()
        if checked:
            return checked
        return {self._task_ids[index.row()] for index in self.selectionModel().selectedRows()}

    def checked_task_ids(self) -> set[str]:
        task_ids = set()
        for row, task_id in enumerate(self._task_ids):
            item = self.item(row, self.CHECK_COLUMN)
            if item and item.checkState() == Qt.CheckState.Checked:
                task_ids.add(task_id)
        return task_ids

    def _row_for_task(self, task_id: str) -> int:
        try:
            return self._task_ids.index(task_id)
        except ValueError:
            return -1

    def _is_row_checked(self, row: int) -> bool:
        item = self.item(row, self.CHECK_COLUMN)
        return bool(item and item.checkState() == Qt.CheckState.Checked)

    def _status_text(self, task: dict) -> str:
        if task.get("error"):
            return f"{task.get('status', '')}：{task.get('error', '')}"
        return str(task.get("status", ""))

    def _orientation_text(self, task: dict) -> str:
        labels = {"auto": "自动", "portrait": "纵向", "landscape": "横向"}
        return labels.get(str(task.get("paper_orientation", "auto")), "自动")

    def _apply_row_highlight(self, item: QTableWidgetItem, is_sent: bool) -> None:
        if not is_sent:
            return
        item.setBackground(QColor("#edf8f1"))
        item.setForeground(QColor("#12652f"))
