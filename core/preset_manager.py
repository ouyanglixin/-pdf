from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path

from .paths import PRESETS_FILE, ensure_app_dirs


DEFAULT_PRESET = {
    "preset_id": "",
    "preset_name": "",
    "group_name": "默认分组",
    "windows_printer_name": "",
    "device_name": "",
    "paper_size": "A4",
    "paper_orientation": "auto",
    "color_mode": "黑白",
    "duplex": "双面长边",
    "tray": "自动",
    "copies": 1,
    "scale_mode": "fit",
    "enabled": True,
    "sort_order": 1,
}


class PresetManager:
    def __init__(self, path: Path = PRESETS_FILE) -> None:
        ensure_app_dirs()
        self.path = path
        self.presets: list[dict] = self.load_presets()

    def load_presets(self) -> list[dict]:
        if not self.path.exists():
            self.path.write_text("[]\n", encoding="utf-8")
        try:
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, list):
                return []
            return [self.normalize_preset(item, index + 1) for index, item in enumerate(data)]
        except Exception:
            return []

    def save_presets(self) -> None:
        self.path.write_text(json.dumps(self.presets, ensure_ascii=False, indent=2), encoding="utf-8")

    def normalize_preset(self, data: dict, sort_order: int | None = None) -> dict:
        preset = deepcopy(DEFAULT_PRESET)
        preset.update(data or {})
        paper_size = str(preset.get("paper_size", "A4"))
        if "横向" in paper_size:
            preset["paper_orientation"] = preset.get("paper_orientation") or "landscape"
            if preset["paper_orientation"] == "auto":
                preset["paper_orientation"] = "landscape"
            preset["paper_size"] = paper_size.replace("横向", "").strip() or "A4"
        elif "纵向" in paper_size:
            preset["paper_orientation"] = preset.get("paper_orientation") or "portrait"
            if preset["paper_orientation"] == "auto":
                preset["paper_orientation"] = "portrait"
            preset["paper_size"] = paper_size.replace("纵向", "").strip() or "A4"
        if not preset["preset_id"]:
            preset["preset_id"] = self.new_id()
        preset["copies"] = max(1, int(preset.get("copies") or 1))
        if sort_order is not None and not preset.get("sort_order"):
            preset["sort_order"] = sort_order
        return preset

    def new_id(self) -> str:
        return uuid.uuid4().hex[:12]

    def add_preset(self, preset: dict) -> dict:
        item = self.normalize_preset(preset)
        item["preset_id"] = item.get("preset_id") or self.new_id()
        item["sort_order"] = item.get("sort_order") or len(self.presets) + 1
        self.presets.append(item)
        self.presets.sort(key=lambda value: int(value.get("sort_order") or 0))
        self.save_presets()
        return item

    def update_preset(self, preset_id: str, preset: dict) -> dict | None:
        for index, item in enumerate(self.presets):
            if item["preset_id"] == preset_id:
                updated = self.normalize_preset({**item, **preset})
                updated["preset_id"] = preset_id
                self.presets[index] = updated
                self.save_presets()
                return updated
        return None

    def delete_preset(self, preset_id: str) -> None:
        self.presets = [item for item in self.presets if item["preset_id"] != preset_id]
        self.save_presets()

    def duplicate_preset(self, preset_id: str) -> dict | None:
        for item in self.presets:
            if item["preset_id"] == preset_id:
                copied = deepcopy(item)
                copied["preset_id"] = self.new_id()
                copied["preset_name"] = f"{copied.get('preset_name', '预设')} 副本"
                copied["sort_order"] = len(self.presets) + 1
                self.presets.append(copied)
                self.save_presets()
                return copied
        return None

    def get_enabled_presets(self) -> list[dict]:
        return [item for item in self.presets if item.get("enabled", True)]

    def get_preset(self, preset_id: str) -> dict | None:
        return next((item for item in self.presets if item["preset_id"] == preset_id), None)
