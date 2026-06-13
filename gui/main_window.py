from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from core.logger_manager import LoggerManager
from core.preset_manager import PresetManager
from core.printer_manager import PrinterManager
from core.print_worker import PrintWorker
from core.task_manager import FAILED, TaskManager
from gui.log_window import LogWindow
from gui.preset_card import PresetCard
from gui.preset_dialog import PresetDialog
from gui.task_table import TaskTable


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PDF 批量打印预设助手")
        self.resize(1280, 760)

        self.printer_manager = PrinterManager()
        self.preset_manager = PresetManager()
        self.task_manager = TaskManager()
        self.logger = LoggerManager()
        self.printers = self.printer_manager.refresh_printers()
        self.show_all_printers = False
        self.worker: PrintWorker | None = None

        self._build_ui()
        self.refresh_cards()
        self.refresh_task_table()

    def _build_ui(self) -> None:
        self._build_toolbar()
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_preset_panel())
        splitter.addWidget(self._build_task_panel())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        self.setCentralWidget(splitter)
        self.setStatusBar(QStatusBar())
        self.update_status()
        self.setStyleSheet(
            """
            QMainWindow { background: #f6f7f9; }
            QToolBar { spacing: 8px; padding: 6px; }
            QPushButton { padding: 6px 10px; }
            #PresetCard { background: white; border: 1px solid #d8dde6; border-radius: 8px; }
            #PresetCard:hover { border-color: #4b83f0; }
            #CardTitle { font-size: 17px; font-weight: 700; color: #1f2937; }
            #DropTip { color: #4b83f0; border: 1px dashed #8ab0ff; border-radius: 6px; padding: 8px; }
            """
        )

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("工具栏")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        actions = [
            ("添加 PDF", self.add_pdf_files),
            ("添加文件夹", self.add_pdf_folder),
            ("新建预设", self.create_preset),
            ("刷新打印机", self.refresh_printers),
            ("显示全部打印机", self.toggle_show_all_printers),
            ("开始打印", self.start_printing),
            ("重试失败", self.retry_failed),
            ("删除选中任务", self.delete_selected_tasks),
            ("清空任务", self.clear_tasks),
            ("查看日志", self.show_logs),
        ]
        for text, handler in actions:
            button = QPushButton(text)
            button.clicked.connect(handler)
            toolbar.addWidget(button)

    def _build_preset_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        header = QLabel("打印预设")
        header.setStyleSheet("font-size: 18px; font-weight: 700;")
        layout.addWidget(header)
        self.printer_filter_label = QLabel()
        self.printer_filter_label.setWordWrap(True)
        layout.addWidget(self.printer_filter_label)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.card_container = QWidget()
        self.card_layout = QVBoxLayout(self.card_container)
        self.card_layout.setSpacing(10)
        self.card_layout.addStretch(1)
        scroll.setWidget(self.card_container)
        layout.addWidget(scroll)
        return panel

    def _build_task_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        top = QHBoxLayout()
        title = QLabel("待打印任务")
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        top.addWidget(title)
        top.addStretch(1)
        layout.addLayout(top)
        self.task_table = TaskTable()
        self.task_table.copies_changed.connect(self.update_task_copies)
        layout.addWidget(self.task_table)
        return panel

    def available_printers(self):
        return self.printers if self.show_all_printers else self.printer_manager.get_tool_printers()

    def preset_dialog_printers(self) -> tuple[list, str]:
        tool_printers = self.printer_manager.get_tool_printers()
        if self.show_all_printers:
            return self.printers, "当前已启用“显示全部打印机”。"
        if tool_printers:
            return tool_printers, "默认只显示名称包含“【工具】”的打印机队列。"
        if self.printers:
            return (
                self.printers,
                "没有找到名称包含“【工具】”的队列，已临时显示全部打印机。建议把工具专用队列重命名为“【工具】...”开头。",
            )
        return [], "没有读取到 Windows 打印机队列，请确认系统中已安装打印机后点击“刷新打印机”。"

    def refresh_cards(self) -> None:
        while self.card_layout.count() > 1:
            item = self.card_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        counts = {}
        for task in self.task_manager.tasks:
            counts[task.get("preset_id")] = counts.get(task.get("preset_id"), 0) + 1
        presets = self.preset_manager.get_enabled_presets()
        for preset in presets:
            card = PresetCard(preset, counts.get(preset.get("preset_id"), 0))
            card.pdf_dropped.connect(self.add_tasks_for_preset)
            card.edit_requested.connect(self.edit_preset)
            card.delete_requested.connect(self.delete_preset)
            card.preferences_requested.connect(self.open_preferences)
            card.test_print_requested.connect(self.test_print)
            self.card_layout.insertWidget(self.card_layout.count() - 1, card)
        if not presets:
            empty = QLabel("还没有预设。点击“新建预设”，绑定一个 Windows 打印机队列。")
            empty.setWordWrap(True)
            self.card_layout.insertWidget(0, empty)
        self.printer_filter_label.setText(
            f"当前打印机列表：{'全部' if self.show_all_printers else '仅包含“【工具】”'}，共 {len(self.available_printers())} 个"
        )

    def refresh_task_table(self) -> None:
        self.task_table.load_tasks(self.task_manager.tasks)
        self.refresh_cards()
        self.update_status()

    def update_status(self) -> None:
        total, sent, failed = self.task_manager.counts()
        self.statusBar().showMessage(f"当前任务：{total} 个    已发送：{sent} 个    失败：{failed} 个")

    def refresh_printers(self) -> None:
        self.printers = self.printer_manager.refresh_printers()
        self.refresh_cards()
        QMessageBox.information(self, "刷新完成", f"已读取 {len(self.printers)} 个 Windows 打印机队列。")

    def toggle_show_all_printers(self) -> None:
        self.show_all_printers = not self.show_all_printers
        self.refresh_cards()

    def create_preset(self) -> None:
        printers, note = self.preset_dialog_printers()
        dialog = PresetDialog(self.printer_manager, printers, parent=self, note_text=note)
        if dialog.exec():
            self.preset_manager.add_preset(dialog.get_data())
            self.refresh_cards()

    def edit_preset(self, preset: dict) -> None:
        printers, note = self.preset_dialog_printers()
        dialog = PresetDialog(self.printer_manager, printers, preset, self, note_text=note)
        if dialog.exec():
            self.preset_manager.update_preset(preset["preset_id"], dialog.get_data())
            self.refresh_cards()

    def delete_preset(self, preset: dict) -> None:
        reply = QMessageBox.question(self, "删除预设", f"确定删除预设“{preset.get('preset_name')}”吗？")
        if reply == QMessageBox.StandardButton.Yes:
            self.preset_manager.delete_preset(preset["preset_id"])
            self.refresh_cards()

    def open_preferences(self, preset: dict) -> None:
        printer = preset.get("windows_printer_name", "")
        if not printer:
            QMessageBox.warning(self, "无法打开", "这个预设没有绑定打印机队列。")
            return
        self.printer_manager.open_printer_preferences(printer)

    def test_print(self, preset: dict) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择一个 PDF 作为测试打印", "", "PDF 文件 (*.pdf)")
        if path:
            self.add_tasks_for_preset(preset, [path])
            self.start_printing()

    def add_pdf_files(self) -> None:
        preset = self._choose_default_preset()
        if not preset:
            return
        paths, _ = QFileDialog.getOpenFileNames(self, "选择 PDF 文件", "", "PDF 文件 (*.pdf)")
        if paths:
            self.add_tasks_for_preset(preset, paths)

    def add_pdf_folder(self) -> None:
        preset = self._choose_default_preset()
        if not preset:
            return
        folder = QFileDialog.getExistingDirectory(self, "选择 PDF 文件夹")
        if folder:
            paths = [str(path) for path in Path(folder).rglob("*.pdf")]
            self.add_tasks_for_preset(preset, paths)

    def _choose_default_preset(self) -> dict | None:
        presets = self.preset_manager.get_enabled_presets()
        if not presets:
            QMessageBox.warning(self, "缺少预设", "请先创建至少一个打印预设。")
            return None
        if len(presets) == 1:
            return presets[0]
        names = [str(preset.get("preset_name") or "未命名预设") for preset in presets]
        name, ok = QInputDialog.getItem(self, "选择打印预设", "请选择要绑定的预设：", names, 0, False)
        if not ok:
            return None
        return presets[names.index(name)]

    def add_tasks_for_preset(self, preset: dict, paths: list[str]) -> None:
        added = self.task_manager.add_pdf_files(paths, preset)
        self.refresh_task_table()
        if not added:
            QMessageBox.warning(self, "没有添加任务", "未发现可添加的 PDF 文件。")

    def update_task_copies(self, task_id: str, copies: int) -> None:
        self.task_manager.update_task(task_id, copies=copies)
        self.update_status()

    def delete_selected_tasks(self) -> None:
        selected = self.task_table.selected_task_ids()
        if selected:
            self.task_manager.remove_tasks(selected)
            self.refresh_task_table()

    def clear_tasks(self) -> None:
        if not self.task_manager.tasks:
            return
        reply = QMessageBox.question(self, "清空任务", "确定清空全部待打印任务吗？")
        if reply == QMessageBox.StandardButton.Yes:
            self.task_manager.clear_tasks()
            self.refresh_task_table()

    def start_printing(self) -> None:
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, "正在打印", "当前已有打印任务正在执行。")
            return
        tasks = self.task_manager.get_printable_tasks()
        if not tasks:
            QMessageBox.information(self, "没有任务", "没有可打印任务。")
            return
        missing = [task for task in tasks if not self.printer_manager.check_printer_exists(task.get("printer_name", ""))]
        if missing:
            names = "\n".join(sorted({task.get("printer_name", "") for task in missing}))
            QMessageBox.warning(self, "打印机队列不存在", f"以下绑定队列不存在，请刷新或重新绑定：\n{names}")
            return
        self.worker = PrintWorker(tasks, self.logger, self)
        self.worker.task_status_changed.connect(self.on_task_status_changed)
        self.worker.finished_all.connect(self.on_print_finished)
        self.worker.start()

    def retry_failed(self) -> None:
        failed_tasks = [task for task in self.task_manager.tasks if task["status"] == FAILED]
        if not failed_tasks:
            QMessageBox.information(self, "没有失败任务", "当前没有发送失败的任务。")
            return
        for task in failed_tasks:
            task["status"] = "等待打印"
            task["error"] = ""
        self.refresh_task_table()
        self.start_printing()

    def on_task_status_changed(self, task_id: str, status: str, error: str) -> None:
        self.task_manager.update_task(task_id, status=status, error=error)
        self.refresh_task_table()

    def on_print_finished(self) -> None:
        self.refresh_task_table()
        QMessageBox.information(self, "打印完成", "本轮任务已处理完成。")

    def show_logs(self) -> None:
        LogWindow(self.logger.load_today_logs(), self).exec()

    def closeEvent(self, event) -> None:
        if self.worker and self.worker.isRunning():
            QMessageBox.warning(self, "正在打印", "打印任务执行中，请等待完成后再关闭。")
            event.ignore()
            return
        super().closeEvent(event)
