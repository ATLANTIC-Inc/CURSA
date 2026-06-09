from docx import Document

from create_showcase_broken_normcontrol_docx import (
    create_showcase_broken_normcontrol_docx,
)


def test_create_showcase_broken_normcontrol_docx(tmp_path):
    output_path = tmp_path / "showcase_broken_normcontrol.docx"

    created = create_showcase_broken_normcontrol_docx(output_path)

    assert created.exists()
    assert created.name == "showcase_broken_normcontrol.docx"
    assert created.stat().st_size > 0

    doc = Document(str(created))

    assert len(doc.paragraphs) >= 30
    assert len(doc.tables) >= 1

    text_blob = "\n".join(p.text for p in doc.paragraphs if p.text)
    assert "курсовая работа" in text_blob.lower()
    assert "список литературы" in text_blob.lower()

    has_non_gost_font = any(
        run.font.name in {"Arial", "Calibri"}
        for paragraph in doc.paragraphs
        for run in paragraph.runs
    )
    assert has_non_gost_font
