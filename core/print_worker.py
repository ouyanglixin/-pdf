from __future__ import annotations

import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .logger_manager import LoggerManager
from .paths import DATA_DIR, SUMATRA_EXE
from .task_manager import FAILED, SENDING, SENT


SUPPORTED_PAPER_SIZES = {
    "A2": "A2",
    "A3": "A3",
    "A4": "A4",
    "A5": "A5",
    "A6": "A6",
    "LETTER": "letter",
    "LEGAL": "legal",
    "TABLOID": "tabloid",
    "STATEMENT": "statement",
}

PAPER_SIZE_POINTS = {
    "A2": (1190.55, 1683.78),
    "A3": (841.89, 1190.55),
    "A4": (595.28, 841.89),
    "A5": (419.53, 595.28),
    "A6": (297.64, 419.53),
    "LETTER": (612.0, 792.0),
    "LEGAL": (612.0, 1008.0),
    "TABLOID": (792.0, 1224.0),
    "STATEMENT": (396.0, 612.0),
}


class PrintWorker(QThread):
    task_status_changed = Signal(str, str, str)
    finished_all = Signal()

    def __init__(self, tasks: list[dict], logger: LoggerManager, parent=None) -> None:
        super().__init__(parent)
        self.tasks = tasks
        self.logger = logger

    def run(self) -> None:
        for index, task in enumerate(self.tasks):
            self.task_status_changed.emit(task["task_id"], SENDING, "")
            success, error = self.print_task(task)
            if success:
                self.task_status_changed.emit(task["task_id"], SENT, "")
                self.logger.write_print_log(task, SENT)
            else:
                self.task_status_changed.emit(task["task_id"], FAILED, error)
                self.logger.write_print_log(task, FAILED, error)
            if index != len(self.tasks) - 1:
                time.sleep(1)
        self.finished_all.emit()

    def print_task(self, task: dict) -> tuple[bool, str]:
        if not SUMATRA_EXE.exists():
            return False, f"未找到 SumatraPDF.exe：{SUMATRA_EXE}"
        pdf_path = Path(task["file_path"])
        if not pdf_path.exists():
            return False, "PDF 文件不存在"
        printer_name = task.get("printer_name", "")
        if not printer_name:
            return False, "未绑定打印机队列"
        print_path = prepare_print_pdf(pdf_path, task)
        if print_path != pdf_path:
            task["print_file_path"] = str(print_path)
            task["prepared_print_mode"] = task.get("scale_mode") or "fit"
        defaults_error = apply_printer_defaults(
            printer_name,
            str(task.get("paper_size", "")),
            str(task.get("print_orientation") or task.get("paper_orientation") or "auto"),
        )
        if defaults_error:
            return False, defaults_error
        print_settings = build_print_settings(task)
        cmd = [
            str(SUMATRA_EXE),
            "-silent",
            "-print-to",
            printer_name,
            "-print-settings",
            print_settings,
            str(print_path),
        ]
        try:
            task["print_settings"] = print_settings
            completed = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            if completed.returncode == 0:
                return True, ""
            error = completed.stderr.strip() or completed.stdout.strip() or f"返回码 {completed.returncode}"
            return False, error
        except subprocess.TimeoutExpired:
            return False, "调用 SumatraPDF 超时"
        except Exception as exc:
            return False, str(exc)


def paper_size_key(value: str) -> str:
    normalized = value.strip().upper().replace(" ", "")
    for token in ("横向", "纵向", "LANDSCAPE", "PORTRAIT"):
        normalized = normalized.replace(token, "")
    return normalized


def paper_orientation(value: str, paper_value: str = "") -> str:
    normalized = value.strip().lower()
    paper_normalized = paper_value.strip().upper().replace(" ", "")
    if normalized in {"landscape", "横向"} or "横向" in paper_normalized or "LANDSCAPE" in paper_normalized:
        return "landscape"
    if normalized in {"portrait", "纵向"} or "纵向" in paper_normalized or "PORTRAIT" in paper_normalized:
        return "portrait"
    return "auto"


def is_landscape_paper(value: str) -> bool:
    normalized = value.strip().upper().replace(" ", "")
    return "横向" in normalized or "LANDSCAPE" in normalized


def normalize_paper_size(value: str) -> str:
    return SUPPORTED_PAPER_SIZES.get(paper_size_key(value), "")


def build_print_settings(task: dict) -> str:
    copies = max(1, int(task.get("copies") or 1))
    scale_mode = "noscale" if task.get("print_file_path") else task.get("scale_mode") or "fit"
    settings = [scale_mode, f"{copies}x"]
    paper_size = normalize_paper_size(str(task.get("paper_size", "")))
    if paper_size:
        settings.append(f"paper={paper_size}")
    return ",".join(settings)


def prepare_print_pdf(pdf_path: Path, task: dict) -> Path:
    scale_mode = task.get("scale_mode") or "fit"
    if scale_mode not in {"fit", "noscale", "shrink"}:
        return pdf_path
    paper_value = str(task.get("paper_size", ""))
    paper_key = paper_size_key(paper_value)
    paper_size = PAPER_SIZE_POINTS.get(paper_key)
    if not paper_size:
        return pdf_path
    orientation = paper_orientation(str(task.get("paper_orientation", "auto")), paper_value)

    temp_dir = DATA_DIR / "print_temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / f"{pdf_path.stem}_{paper_key}_{orientation}_{scale_mode}_{task.get('task_id', '')}.pdf"
    prepared_orientation = create_prepared_print_pdf(pdf_path, temp_path, paper_size, orientation, scale_mode)
    task["print_orientation"] = prepared_orientation
    return temp_path


def create_prepared_print_pdf(
    source_path: Path,
    target_path: Path,
    paper_size: tuple[float, float],
    orientation: str,
    scale_mode: str,
) -> str:
    import fitz  # type: ignore

    render_zoom = 300 / 72
    portrait_width, portrait_height = sorted(paper_size)
    first_page_orientation = "portrait"
    with fitz.open(str(source_path)) as source, fitz.open() as target:
        for page_index, source_page in enumerate(source):
            source_rect = source_page.rect
            page_orientation = orientation
            if page_orientation == "auto":
                page_orientation = best_page_orientation(source_rect.width, source_rect.height)
            if page_index == 0:
                first_page_orientation = page_orientation
            if page_orientation == "landscape":
                paper_width, paper_height = portrait_height, portrait_width
            else:
                paper_width, paper_height = portrait_width, portrait_height
            scale = print_scale_factor(source_rect.width, source_rect.height, paper_width, paper_height, scale_mode)
            content_width = source_rect.width * scale
            content_height = source_rect.height * scale
            target_page = target.new_page(width=paper_width, height=paper_height)
            left = (paper_width - content_width) / 2
            top = (paper_height - content_height) / 2
            rect = fitz.Rect(left, top, left + content_width, top + content_height)
            pixmap = source_page.get_pixmap(matrix=fitz.Matrix(render_zoom, render_zoom), alpha=False)
            target_page.insert_image(rect, pixmap=pixmap, keep_proportion=True)
        target.save(str(target_path), garbage=4, deflate=True)
    return first_page_orientation


def best_page_orientation(source_width: float, source_height: float) -> str:
    return "landscape" if source_width > source_height else "portrait"


def apply_printer_defaults(printer_name: str, paper_value: str, orientation: str) -> str:
    paper_key = paper_size_key(paper_value)
    paper_id = win32_paper_size_id(paper_key)
    if not paper_id and orientation not in {"portrait", "landscape"}:
        return ""
    try:
        import win32print  # type: ignore

        handle = win32print.OpenPrinter(printer_name, {"DesiredAccess": win32print.PRINTER_ALL_ACCESS})
        try:
            properties = win32print.GetPrinter(handle, 2)
            devmode = properties["pDevMode"]
            fields = int(getattr(devmode, "Fields", 0))
            if paper_id:
                devmode.PaperSize = paper_id
                fields |= 2
            if orientation == "landscape":
                devmode.Orientation = 2
                fields |= 1
            elif orientation == "portrait":
                devmode.Orientation = 1
                fields |= 1
            devmode.Fields = fields
            properties["pDevMode"] = devmode
            win32print.SetPrinter(handle, 2, properties, 0)
        finally:
            win32print.ClosePrinter(handle)
    except Exception as exc:
        return f"设置打印机纸张/方向失败：{exc}"
    return ""


def win32_paper_size_id(paper_key: str) -> int:
    return {
        "LETTER": 1,
        "TABLOID": 3,
        "LEGAL": 5,
        "STATEMENT": 6,
        "A3": 8,
        "A4": 9,
        "A5": 11,
        "A2": 66,
        "A6": 70,
    }.get(paper_key, 0)


def print_scale_factor(
    source_width: float,
    source_height: float,
    paper_width: float,
    paper_height: float,
    scale_mode: str,
) -> float:
    fit_scale = min(paper_width / source_width, paper_height / source_height)
    if scale_mode == "fit":
        return fit_scale
    if scale_mode == "shrink":
        return min(1.0, fit_scale)
    return 1.0


def build_sumatra_command(task: dict) -> list[str]:
    pdf_path = Path(task.get("file_path", ""))
    print_path = prepare_print_pdf(pdf_path, task) if pdf_path.exists() else pdf_path
    if print_path != pdf_path:
        task["print_file_path"] = str(print_path)
    return [
        str(SUMATRA_EXE),
        "-silent",
        "-print-to",
        task.get("printer_name", ""),
        "-print-settings",
        build_print_settings(task),
        str(print_path),
    ]
