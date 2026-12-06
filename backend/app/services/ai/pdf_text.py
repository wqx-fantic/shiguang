from __future__ import annotations

import logging
import struct
import zlib

logger = logging.getLogger(__name__)

# 文字层够用就不再渲染。扫描件通常抽不出这么多字。
_MIN_TEXT_CHARS = 40
_MAX_PAGES = 30
_MAX_RENDER_PAGES = 4
_MAX_EDGE = 1024


def read_pdf(data: bytes, *, max_chars: int) -> tuple[str, list[bytes]]:
    """抽出文字层。几乎没有文字时，把前几页渲染成 PNG，交给视觉模型。"""
    try:
        text = _text(data, max_chars)
    except Exception:
        logger.exception("PDF 文字抽取失败")
        return "", []
    if len(text) >= _MIN_TEXT_CHARS:
        return text, []
    try:
        images = _render(data)
    except Exception:
        logger.exception("PDF 页面渲染失败")
        return text, []
    if images:
        return "", images
    return text, []


def _text(data: bytes, max_chars: int) -> str:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(data)
    try:
        pieces: list[str] = []
        used = 0
        page_count = min(len(pdf), _MAX_PAGES)
        for index in range(page_count):
            page = pdf[index]
            text_page = page.get_textpage()
            try:
                piece = text_page.get_text_bounded().replace("\x00", "").strip()
            finally:
                text_page.close()
                page.close()
            if not piece:
                continue
            pieces.append(piece)
            used += len(piece)
            if used >= max_chars:
                break
        return "\n\n".join(pieces)[:max_chars].strip()
    finally:
        pdf.close()


def _render(data: bytes) -> list[bytes]:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(data)
    try:
        images = [
            _png(pdf[index])
            for index in range(min(len(pdf), _MAX_RENDER_PAGES))
        ]
        return [item for item in images if item]
    finally:
        pdf.close()


def _png(page: object) -> bytes:
    try:
        width = page.get_width() or 1  # type: ignore[attr-defined]
        height = page.get_height() or 1  # type: ignore[attr-defined]
        scale = min(2.0, _MAX_EDGE / max(width, height))
        bitmap = page.render(scale=scale)  # type: ignore[attr-defined]
        try:
            return _encode_png(bitmap)
        finally:
            bitmap.close()
    finally:
        page.close()  # type: ignore[attr-defined]


def _encode_png(bitmap: object) -> bytes:
    width = bitmap.width  # type: ignore[attr-defined]
    height = bitmap.height  # type: ignore[attr-defined]
    stride = bitmap.stride  # type: ignore[attr-defined]
    channels = bitmap.n_channels  # type: ignore[attr-defined]
    raw = bytes(bitmap.buffer)  # type: ignore[attr-defined]
    rows: list[bytes] = []
    for y in range(height):
        start = y * stride
        row = raw[start : start + width * channels]
        if channels >= 3:
            rgb = bytearray(width * 3)
            for x in range(width):
                offset = x * channels
                rgb[x * 3] = row[offset + 2]
                rgb[x * 3 + 1] = row[offset + 1]
                rgb[x * 3 + 2] = row[offset]
            rows.append(b"\x00" + bytes(rgb))
        else:
            rows.append(b"\x00" + row[:width])
    compressed = zlib.compress(b"".join(rows), 6)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + tag
            + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )
