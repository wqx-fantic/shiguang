"""把助手要给出的正文收成可下载字节。不访问存储。"""

from __future__ import annotations

import csv
import re
import threading
from io import BytesIO
from pathlib import Path

_MAX_CHARS = 20_000
_FORMATS = {
    "txt": ("text/plain; charset=utf-8", ".txt"),
    "md": ("text/markdown; charset=utf-8", ".md"),
    "csv": ("text/csv; charset=utf-8", ".csv"),
    "pdf": ("application/pdf", ".pdf"),
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xlsx",
    ),
}
_ALIASES = {"markdown": "md", "text": "txt", "excel": "xlsx", "xls": "xlsx"}
_UNSAFE = re.compile(r"[^\w\u4e00-\u9fff.\-]+", re.UNICODE)


class ExportError(ValueError):
    """用户或模型给出的导出参数不合法。"""


def normalize_format(value: str) -> str:
    key = (value or "").strip().lower().lstrip(".")
    key = _ALIASES.get(key, key)
    if key not in _FORMATS:
        raise ExportError("格式只支持 txt、md、csv、xlsx、pdf")
    return key


def content_type_for(fmt: str) -> str:
    return _FORMATS[normalize_format(fmt)][0]


def safe_filename(name: str, fmt: str) -> str:
    ext = _FORMATS[normalize_format(fmt)][1]
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    lowered = base.lower()
    for known in (".xlsx", ".xls", ".csv", ".pdf", ".md", ".txt"):
        if lowered.endswith(known):
            base = base[: -len(known)]
            break
    base = _UNSAFE.sub("_", base).strip("._") or "导出"
    return f"{base[:80]}{ext}"


def build_bytes(fmt: str, content: str, *, title: str = "") -> tuple[bytes, str, str]:
    """返回 (字节, content_type, 规范化格式)。正文超过上限会截断。"""
    key = normalize_format(fmt)
    text = (content or "").strip()
    if not text:
        raise ExportError("文件内容是空的")
    if len(text) > _MAX_CHARS:
        text = text[:_MAX_CHARS] + "\n…（内容过长已截断）"
    content_type, _ext = _FORMATS[key]
    if key == "csv":
        payload = text.encode("utf-8-sig")
    elif key == "pdf":
        payload = _pdf(title.strip() or "导出", text)
    elif key == "xlsx":
        payload = _xlsx(title.strip() or "导出", text)
    else:
        payload = text.encode("utf-8")
    return payload, content_type, key


# 优先嵌入本机或镜像里的中文字体。CID 字体不嵌入，浏览器里经常是方框。
_CJK_FONTS = (
    Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/System/Library/Fonts/STHeiti Medium.ttc"),
    Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
    Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
)
_EMBEDDED_FONT = "ShiguangCJK"
_FONT_LOCK = threading.Lock()


def _pdf_font() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont

    with _FONT_LOCK:
        if _EMBEDDED_FONT in pdfmetrics.getRegisteredFontNames():
            return _EMBEDDED_FONT
        for path in _CJK_FONTS:
            if not path.is_file():
                continue
            try:
                pdfmetrics.registerFont(TTFont(_EMBEDDED_FONT, str(path), subfontIndex=0))
            except Exception:
                pdfmetrics.registerFont(TTFont(_EMBEDDED_FONT, str(path)))
            return _EMBEDDED_FONT
        fallback = "STSong-Light"
        if fallback not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(UnicodeCIDFont(fallback))
        return fallback


def _pdf(title: str, content: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    font = _pdf_font()
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    _width, height = A4
    margin = 48
    line_height = 16
    y = height - margin
    pdf.setTitle(title)
    pdf.setFont(font, 14)
    pdf.drawString(margin, y, title[:40])
    y -= line_height * 2
    pdf.setFont(font, 11)
    for line in _wrap(content, 38):
        if y < margin:
            pdf.showPage()
            pdf.setFont(font, 11)
            y = height - margin
        pdf.drawString(margin, y, line)
        y -= line_height
    pdf.save()
    return buffer.getvalue()


def _xlsx(title: str, content: str) -> bytes:
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = _sheet_title(title)
    sample = next((line for line in content.splitlines() if line.strip()), "")
    delimiter = "\t" if "\t" in sample and "," not in sample else ","
    for row in csv.reader(content.splitlines(), delimiter=delimiter):
        if any(cell.strip() for cell in row):
            sheet.append(row)
    if sheet.max_row == 1 and sheet["A1"].value is None:
        raise ExportError("表格没有可写入的单元格")
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _sheet_title(title: str) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]", "", title).strip() or "导出"
    return cleaned[:31]


def _wrap(text: str, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph:
            lines.append("")
            continue
        while len(paragraph) > width:
            lines.append(paragraph[:width])
            paragraph = paragraph[width:]
        lines.append(paragraph)
    return lines
