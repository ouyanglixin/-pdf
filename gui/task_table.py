from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QSpinBox, QTableWidget, QTableWidgetItem


class TaskTable(QTableWidget):
    copies_changed = Signal(str, int)

    HEADERS = ["文件名", "完整路径", "页数", "首页尺寸", "纸张", "横纵向", "份数", "绑定预设", "打印机队列", "状态"]

    def __init__(self, parent=None) -> None:
        super().__init__(0, len(self.HEADERS), parent)
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.setAlternatingRowColors(True)
        self.setColumnWidth(0, 180)
        self.setColumnWidth(1, 300)
        self.setColumnWidth(4, 72)
        self.setColumnWidth(5, 96)
        self.setColumnWidth(6, 72)
        self.setColumnWidth(8, 260)
        self._task_ids: list[str] = []

    def load_tasks(self, tasks: list[dict]) -> None:
        self.setRowCount(0)
        self._task_ids = []
        for task in tasks:
            self.add_or_update_task(task)
        self.resizeRowsToContents()

    def add_or_update_task(self, task: dict) -> None:
        task_id = task["task_id"]
        row = self._row_for_task(task_id)
        if row < 0:
            row = self.rowCount()
            self.insertRow(row)
            self._task_ids.append(task_id)
        values = [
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
        for column, value in enumerate(values):
            if column == 6:
                continue
            item = QTableWidgetItem(str(value))
            if column in (2, 4, 5, 6):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, column, item)
        spin = QSpinBox()
        spin.setRange(1, 999)
        spin.setValue(int(task.get("copies") or 1))
        spin.valueChanged.connect(lambda value, tid=task_id: self.copies_changed.emit(tid, value))
        self.setCellWidget(row, 6, spin)

    def selected_task_ids(self) -> set[str]:
        return {self._task_ids[index.row()] for index in self.selectionModel().selectedRows()}

    def _row_for_task(self, task_id: str) -> int:
        try:
            return self._task_ids.index(task_id)
        except ValueError:
            return -1

    def _status_text(self, task: dict) -> str:
        if task.get("error"):
            return f"{task.get('status', '')}：{task.get('error', '')}"
        return str(task.get("status", ""))

    def _orientation_text(self, task: dict) -> str:
        labels = {"auto": "自动", "portrait": "纵向", "landscape": "横向"}
        return labels.get(str(task.get("paper_orientation", "auto")), "自动")
