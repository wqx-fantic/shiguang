from app.services.ai.pdf_text import read_pdf

_PAGE = (
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]"
    b"/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
)
_STREAM = (
    b"BT /F1 12 Tf 36 90 Td "
    b"(Hello PDF this page has a real text layer for the reader.) Tj ET"
)
_TEXT_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n"
    + _PAGE
    + b"4 0 obj<</Length "
    + str(len(_STREAM)).encode()
    + b">>stream\n"
    + _STREAM
    + b"endstream\nendobj\n"
    b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)

_BLANK_PDF = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R>>endobj
4 0 obj<</Length 0>>stream
endstream
endobj
trailer<</Root 1 0 R>>
%%EOF
"""


def test_text_pdf_is_extracted_without_images():
    text, images = read_pdf(_TEXT_PDF, max_chars=8000)
    assert "Hello PDF" in text
    assert images == []


def test_blank_pdf_is_rendered_for_vision():
    text, images = read_pdf(_BLANK_PDF, max_chars=8000)
    assert text == ""
    assert len(images) == 1
    assert images[0].startswith(b"\x89PNG")
