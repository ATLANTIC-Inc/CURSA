from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

from app.services.document_corrector import DocumentCorrector


def test_title_page_alignment_and_spacing_are_preserved() -> None:
    """Корректор не должен ломать формат титульного листа."""
    doc = Document()

    title_1 = doc.add_paragraph("ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ")
    title_1.paragraph_format.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    title_1.paragraph_format.line_spacing = 1.0

    title_2 = doc.add_paragraph("ТЕМА РАБОТЫ")
    title_2.paragraph_format.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    title_2.paragraph_format.line_spacing = 1.0

    # Маркер начала основной части документа.
    main_heading = doc.add_paragraph("ВВЕДЕНИЕ")
    main_heading.style = doc.styles["Heading 1"]
    main_heading.paragraph_format.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT

    body = doc.add_paragraph("Это основной текст документа для проверки форматирования.")
    body.paragraph_format.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    body.paragraph_format.line_spacing = 1.0

    corrector = DocumentCorrector(
        profile_data={
            "rules": {
                "font": {"name": "Times New Roman", "size": 14.0},
                "margins": {"left": 3.0, "right": 1.5, "top": 2.0, "bottom": 2.0},
                "line_spacing": 1.5,
                "first_line_indent": 1.25,
                "headings": {
                    "h1": {"font_size": 14.0, "bold": True, "alignment": "CENTER", "all_caps": True},
                    "h2": {"font_size": 14.0, "bold": True, "alignment": "LEFT"},
                },
            }
        }
    )

    corrector._correct_line_spacing(doc)
    corrector._correct_first_line_indent(doc)
    corrector._correct_paragraph_alignment(doc)

    assert title_1.paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.CENTER
    assert title_2.paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.CENTER
    assert title_1.paragraph_format.line_spacing == 1.0
    assert title_2.paragraph_format.line_spacing == 1.0

    # Для основного текста правила должны применяться.
    assert body.paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.JUSTIFY
    assert body.paragraph_format.line_spacing == 1.5
