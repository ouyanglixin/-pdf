from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from core.paths import ensure_app_dirs
from gui.main_window import MainWindow


def main() -> int:
    ensure_app_dirs()
    app = QApplication(sys.argv)
    app.setApplicationName("PDFBatchPrinter")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
