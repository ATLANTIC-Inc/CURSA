from docx import Document

from create_trial_coursework_check_docx import create_trial_coursework_check_docx


def test_create_trial_coursework_check_docx(tmp_path):
    output_path = tmp_path / "trial_coursework_check.docx"

    created_path = create_trial_coursework_check_docx(output_path)

    assert created_path.exists()
    assert created_path.name == "trial_coursework_check.docx"
    assert created_path.stat().st_size > 0

    doc = Document(str(created_path))

    assert len(doc.paragraphs) >= 15
    assert len(doc.tables) == 1
    assert "Пробная проверка курсовой работы" in doc.paragraphs[0].text

    # В демо-документе должно быть хотя бы одно намеренное нарушение по шрифту.
    has_calibri_run = any(
        run.font.name == "Calibri"
        for paragraph in doc.paragraphs
        for run in paragraph.runs
    )
    assert has_calibri_run
