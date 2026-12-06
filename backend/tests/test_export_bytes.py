from app.services.ai.export_bytes import ExportError, build_bytes, safe_filename
from app.services.ai.pdf_text import read_pdf


def test_text_formats_and_filename():
    data, content_type, fmt = build_bytes("markdown", "# 标题\n正文")
    assert fmt == "md"
    assert content_type.startswith("text/markdown")
    assert data.decode("utf-8").startswith("# 标题")
    assert safe_filename("../周报.md", "md") == "周报.md"

    csv, csv_type, _fmt = build_bytes("csv", "名称,数量\n水,3")
    assert csv_type.startswith("text/csv")
    assert csv.startswith(b"\xef\xbb\xbf")


def test_xlsx_writes_cells():
    from io import BytesIO

    from openpyxl import load_workbook

    data, content_type, fmt = build_bytes(
        "excel",
        "名称,数量\n水,3\n线,\"1,200\"",
        title="待办清单",
    )
    assert fmt == "xlsx"
    assert content_type.endswith("sheet")
    assert safe_filename("周报.xls", "xlsx") == "周报.xlsx"
    book = load_workbook(BytesIO(data))
    sheet = book.active
    assert sheet.title == "待办清单"
    assert sheet["A2"].value == "水"
    assert sheet["B3"].value == "1,200"


def test_pdf_keeps_chinese():
    body = "这是一份中文待办清单，请下载查看。今天要买线、喝水，并整理菜谱。周末再核对一次。"
    data, content_type, fmt = build_bytes("pdf", body, title="待办")
    assert fmt == "pdf"
    assert content_type == "application/pdf"
    assert data.startswith(b"%PDF")
    text, images = read_pdf(data, max_chars=500)
    assert "待办" in text
    assert images == []


def test_empty_content_rejected():
    try:
        build_bytes("txt", "   ")
    except ExportError:
        return
    raise AssertionError("空内容应当拒绝")
