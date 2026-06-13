from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from core.printer_manager import PrinterInfo, PrinterManager


SCALE_MODE_OPTIONS = {
    "fit": "适合页面",
    "noscale": "实际大小",
    "shrink": "缩小过大页面",
}

PAPER_ORIENTATION_OPTIONS = {
    "auto": "自动横纵向",
    "portrait": "纵向",
    "landscape": "横向",
}


class PresetDialog(QDialog):
    def __init__(
        self,
        printer_manager: PrinterManager,
        printers: list[PrinterInfo],
        preset: dict | None = None,
        parent=None,
        note_text: str = "",
    ) -> None:
        super().__init__(parent)
        self.printer_manager = printer_manager
        self.printers = printers
        self.preset = preset or {}
        self.note_text = note_text
        self.setWindowTitle("编辑预设" if preset else "新建预设")
        self.resize(560, 400)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit(str(self.preset.get("preset_name", "")))
        self.group_edit = QLineEdit(str(self.preset.get("group_name", "默认分组")))
        self.printer_combo = QComboBox()
        self.printer_combo.setEditable(True)
        self.printer_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.printer_combo.setMinimumWidth(360)
        for printer in printers:
            self.printer_combo.addItem(printer.name)

        current_printer = str(self.preset.get("windows_printer_name", ""))
        if current_printer:
            index = self.printer_combo.findText(current_printer)
            if index < 0:
                self.printer_combo.addItem(current_printer)
                index = self.printer_combo.findText(current_printer)
            self.printer_combo.setCurrentIndex(index)

        self.device_edit = QLineEdit(str(self.preset.get("device_name", "")))
        self.paper_edit = QLineEdit(str(self.preset.get("paper_size", "A4")))
        self.orientation_combo = QComboBox()
        for value, label in PAPER_ORIENTATION_OPTIONS.items():
            self.orientation_combo.addItem(label, value)
        orientation = str(self.preset.get("paper_orientation", "auto"))
        if "横向" in str(self.preset.get("paper_size", "")):
            orientation = "landscape"
        elif "纵向" in str(self.preset.get("paper_size", "")):
            orientation = "portrait"
        orientation_index = self.orientation_combo.findData(
            orientation if orientation in PAPER_ORIENTATION_OPTIONS else "auto"
        )
        self.orientation_combo.setCurrentIndex(orientation_index)
        self.color_edit = QLineEdit(str(self.preset.get("color_mode", "黑白")))
        self.duplex_edit = QLineEdit(str(self.preset.get("duplex", "双面长边")))
        self.tray_edit = QLineEdit(str(self.preset.get("tray", "自动")))
        self.scale_combo = QComboBox()
        for value, label in SCALE_MODE_OPTIONS.items():
            self.scale_combo.addItem(label, value)
        scale = str(self.preset.get("scale_mode", "fit"))
        scale_index = self.scale_combo.findData(scale if scale in SCALE_MODE_OPTIONS else "fit")
        self.scale_combo.setCurrentIndex(scale_index)
        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, 999)
        self.copies_spin.setValue(int(self.preset.get("copies") or 1))
        self.enabled_check = QCheckBox("启用")
        self.enabled_check.setChecked(bool(self.preset.get("enabled", True)))

        form.addRow("预设名称", self.name_edit)
        form.addRow("分组名称", self.group_edit)
        form.addRow("绑定 Windows 打印机队列", self.printer_combo)
        form.addRow("设备名称", self.device_edit)
        form.addRow("纸张", self.paper_edit)
        form.addRow("横纵向", self.orientation_combo)
        form.addRow("颜色", self.color_edit)
        form.addRow("单双面", self.duplex_edit)
        form.addRow("纸盒", self.tray_edit)
        form.addRow("默认份数", self.copies_spin)
        form.addRow("缩放方式", self.scale_combo)
        form.addRow("", self.enabled_check)
        layout.addLayout(form)

        if self.note_text:
            note = QLabel(self.note_text)
            note.setWordWrap(True)
            note.setStyleSheet("color: #9a5b00;")
            layout.addWidget(note)

        helper = QLabel("第一版只把 PDF 发送到绑定队列；纸盒、颜色、单双面等请在 Windows 打印首选项中保存。")
        helper.setWordWrap(True)
        helper.setStyleSheet("color: #666;")
        layout.addWidget(helper)

        quick_layout = QHBoxLayout()
        pref_button = QPushButton("打开打印首选项")
        pref_button.clicked.connect(self.open_preferences)
        quick_layout.addWidget(pref_button)
        quick_layout.addStretch(1)
        layout.addLayout(quick_layout)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("保存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def open_preferences(self) -> None:
        printer_name = self.printer_combo.currentText().strip()
        if not printer_name:
            QMessageBox.warning(self, "没有打印机队列", "请先选择或输入一个 Windows 打印机队列名称。")
            return
        self.printer_manager.open_printer_preferences(printer_name)

    def get_data(self) -> dict:
        data = dict(self.preset)
        data.update(
            {
                "preset_name": self.name_edit.text().strip() or "未命名预设",
                "group_name": self.group_edit.text().strip() or "默认分组",
                "windows_printer_name": self.printer_combo.currentText().strip(),
                "device_name": self.device_edit.text().strip(),
                "paper_size": self.paper_edit.text().strip() or "A4",
                "paper_orientation": self.orientation_combo.currentData(),
                "color_mode": self.color_edit.text().strip() or "黑白",
                "duplex": self.duplex_edit.text().strip() or "双面长边",
                "tray": self.tray_edit.text().strip() or "自动",
                "copies": self.copies_spin.value(),
                "scale_mode": self.scale_combo.currentData(),
                "enabled": self.enabled_check.isChecked(),
            }
        )
        return data

    def accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "缺少预设名称", "请填写预设名称。")
            self.name_edit.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        if not self.printer_combo.currentText().strip():
            QMessageBox.warning(self, "缺少打印机队列", "请选择或输入绑定的 Windows 打印机队列。")
            self.printer_combo.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        super().accept()
