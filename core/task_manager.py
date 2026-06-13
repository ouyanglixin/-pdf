from __future__ import annotations

import uuid
from pathlib import Path

from .pdf_analyzer import analyze_pdf


WAITING = "等待打印"
SENDING = "正在发送"
SENT = "已发送到队列"
FAILED = "发送失败"


class TaskManager:
    def __init__(self) -> None:
        self.tasks: list[dict] = []

    def add_task(self, file_path: str, preset: dict) -> dict:
        analysis = analyze_pdf(file_path)
        status = WAITING if analysis["valid"] else FAILED
        task = {
            "task_id": uuid.uuid4().hex,
            "file_path": str(Path(file_path)),
            "file_name": Path(file_path).name,
            "page_count": analysis.get("page_count", 0),
            "first_page_size": analysis.get("first_page_size", ""),
            "copies": int(preset.get("copies") or 1),
            "preset_id": preset.get("preset_id", ""),
            "preset_name": preset.get("preset_name", ""),
            "printer_name": preset.get("windows_printer_name", ""),
            "paper_size": preset.get("paper_size", "A4"),
            "paper_orientation": preset.get("paper_orientation", "auto"),
            "scale_mode": preset.get("scale_mode", "fit"),
            "status": status,
            "error": analysis.get("error", ""),
        }
        self.tasks.append(task)
        return task

    def add_pdf_files(self, paths: list[str], preset: dict) -> list[dict]:
        added = []
        for path in paths:
            if Path(path).suffix.lower() == ".pdf":
                added.append(self.add_task(path, preset))
        return added

    def remove_tasks(self, task_ids: set[str]) -> None:
        self.tasks = [task for task in self.tasks if task["task_id"] not in task_ids]

    def clear_tasks(self) -> None:
        self.tasks.clear()

    def update_task(self, task_id: str, **kwargs) -> None:
        task = self.get_task(task_id)
        if task:
            task.update(kwargs)

    def get_task(self, task_id: str) -> dict | None:
        return next((task for task in self.tasks if task["task_id"] == task_id), None)

    def get_printable_tasks(self, only_failed: bool = False) -> list[dict]:
        if only_failed:
            for task in self.tasks:
                if task["status"] == FAILED:
                    task["status"] = WAITING
                    task["error"] = ""
            return [task for task in self.tasks if task["status"] == WAITING]
        return [task for task in self.tasks if task["status"] in (WAITING, FAILED)]

    def counts(self) -> tuple[int, int, int]:
        sent = sum(1 for task in self.tasks if task["status"] == SENT)
        failed = sum(1 for task in self.tasks if task["status"] == FAILED)
        return len(self.tasks), sent, failed
