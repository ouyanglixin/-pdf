from __future__ import annotations

import subprocess
from dataclasses import dataclass


TOOL_PRINTER_MARK = "【工具】"


@dataclass(frozen=True)
class PrinterInfo:
    name: str
    is_default: bool = False
    status: str = ""


class PrinterManager:
    def __init__(self) -> None:
        self._printers: list[PrinterInfo] = []

    def refresh_printers(self) -> list[PrinterInfo]:
        self._printers = self.get_all_printers()
        return self._printers

    def get_all_printers(self) -> list[PrinterInfo]:
        try:
            import win32print  # type: ignore

            default_name = ""
            try:
                default_name = win32print.GetDefaultPrinter()
            except Exception:
                default_name = ""
            flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            printers = win32print.EnumPrinters(flags)
            result = []
            for printer in printers:
                name = str(printer[2])
                result.append(PrinterInfo(name=name, is_default=name == default_name))
            return sorted(result, key=lambda item: item.name.casefold())
        except Exception:
            return self._get_printers_by_powershell()

    def _get_printers_by_powershell(self) -> list[PrinterInfo]:
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            "Get-Printer | Select-Object Name,Default,PrinterStatus | ConvertTo-Json -Compress",
        ]
        try:
            completed = subprocess.run(cmd, capture_output=True, text=True, timeout=12, encoding="utf-8")
            if completed.returncode != 0 or not completed.stdout.strip():
                return []
            import json

            data = json.loads(completed.stdout)
            if isinstance(data, dict):
                data = [data]
            result = [
                PrinterInfo(
                    name=str(item.get("Name", "")),
                    is_default=bool(item.get("Default", False)),
                    status=str(item.get("PrinterStatus", "")),
                )
                for item in data
                if item.get("Name")
            ]
            return sorted(result, key=lambda item: item.name.casefold())
        except Exception:
            return []

    def get_tool_printers(self) -> list[PrinterInfo]:
        printers = self._printers or self.refresh_printers()
        return [printer for printer in printers if TOOL_PRINTER_MARK in printer.name]

    def check_printer_exists(self, printer_name: str) -> bool:
        printers = self._printers or self.refresh_printers()
        return any(printer.name == printer_name for printer in printers)

    def open_printer_preferences(self, printer_name: str) -> None:
        subprocess.Popen(["rundll32", "printui.dll,PrintUIEntry", "/e", "/n", printer_name])

    def open_printer_properties(self, printer_name: str) -> None:
        subprocess.Popen(["rundll32", "printui.dll,PrintUIEntry", "/p", "/n", printer_name])

    def open_printer_queue(self, printer_name: str) -> None:
        subprocess.Popen(["rundll32", "printui.dll,PrintUIEntry", "/o", "/n", printer_name])
