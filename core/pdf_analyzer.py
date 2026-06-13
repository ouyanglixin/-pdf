from __future__ import annotations

from pathlib import Path


MM_PER_POINT = 25.4 / 72


def _size_name(width_mm: float, height_mm: float) -> str:
    w, h = sorted((width_mm, height_mm))
    known = {
        "A0": (841, 1189),
        "A1": (594, 841),
        "A2": (420, 594),
        "A3": (297, 420),
        "A4": (210, 297),
        "A5": (148, 210),
    }
    for name, (kw, kh) in known.items():
        if abs(w - kw) <= 5 and abs(h - kh) <= 5:
            return name
    return f"{width_mm:.0f} x {height_mm:.0f} mm"


def analyze_pdf(file_path: str) -> dict:
    path = Path(file_path)
    result = {
        "file_path": str(path),
        "page_count": 0,
        "first_page_size": "",
        "mixed_size": False,
        "valid": False,
        "error": "",
    }
    if not path.exists():
        result["error"] = "文件不存在"
        return result
    if path.suffix.lower() != ".pdf":
        result["error"] = "不是 PDF 文件"
        return result
    try:
        import fitz  # type: ignore

        with fitz.open(str(path)) as doc:
            if doc.is_encrypted:
                result["error"] = "PDF 已加密"
                return result
            page_count = doc.page_count
            if page_count <= 0:
                result["error"] = "PDF 没有页面"
                return result
            first_rect = doc[0].rect
            width_mm = first_rect.width * MM_PER_POINT
            height_mm = first_rect.height * MM_PER_POINT
            first_size = _size_name(width_mm, height_mm)
            mixed = False
            base = (round(first_rect.width), round(first_rect.height))
            for page in doc:
                size = (round(page.rect.width), round(page.rect.height))
                if size != base and size != base[::-1]:
                    mixed = True
                    break
            result.update(
                {
                    "page_count": page_count,
                    "first_page_size": first_size,
                    "mixed_size": mixed,
                    "valid": True,
                    "error": "",
                }
            )
            return result
    except Exception as exc:
        result["error"] = f"无法读取 PDF：{exc}"
        return result


def get_page_count(file_path: str) -> int:
    return int(analyze_pdf(file_path).get("page_count") or 0)


def get_first_page_size(file_path: str) -> str:
    return str(analyze_pdf(file_path).get("first_page_size") or "")


def check_pdf_valid(file_path: str) -> bool:
    return bool(analyze_pdf(file_path).get("valid"))


def check_mixed_page_size(file_path: str) -> bool:
    return bool(analyze_pdf(file_path).get("mixed_size"))
