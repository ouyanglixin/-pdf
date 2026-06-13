from __future__ import annotations

from datetime import datetime

from .paths import LOGS_DIR, ensure_app_dirs


class LoggerManager:
    def __init__(self) -> None:
        ensure_app_dirs()

    @property
    def today_log_path(self):
        return LOGS_DIR / f"print_log_{datetime.now().strftime('%Y-%m-%d')}.txt"

    def write_print_log(self, task: dict, status: str, error: str = "") -> None:
        lines = [
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            f"文件：{task.get('file_name', '')}",
            f"路径：{task.get('file_path', '')}",
            f"页数：{task.get('page_count', '')}",
            f"首页尺寸：{task.get('first_page_size', '')}",
            f"份数：{task.get('copies', '')}",
            f"纸张：{task.get('paper_size', '')}",
            f"横纵向：{task.get('paper_orientation', '')}",
            f"实际打印方向：{task.get('print_orientation', '')}",
            f"打印参数：{task.get('print_settings', '')}",
            f"预设：{task.get('preset_name', '')}",
            f"队列：{task.get('printer_name', '')}",
            f"状态：{status}",
        ]
        if error:
            lines.append(f"失败原因：{error}")
        lines.append("-" * 60)
        with self.today_log_path.open("a", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")

    def write_error_log(self, message: str) -> None:
        with self.today_log_path.open("a", encoding="utf-8") as file:
            file.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}\n错误：{message}\n{'-' * 60}\n")

    def load_today_logs(self) -> str:
        if not self.today_log_path.exists():
            return ""
        return self.today_log_path.read_text(encoding="utf-8", errors="replace")
