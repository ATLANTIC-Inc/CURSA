"""Генератор DOCX для пробной проверки курсовой работы.

Документ создается с типичными нарушениями оформления, чтобы его можно было
использовать как демо-файл для тестовой проверки в системе нормоконтроля.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.shared import Cm, Pt


def create_trial_coursework_check_docx(output_path: str | Path | None = None) -> Path:
    """Создает DOCX-файл для пробной проверки курсовой.

    Args:
        output_path: Путь, куда сохранить документ. Если не указан,
            используется backend/test_data/trial_coursework_check.docx.

    Returns:
        Абсолютный путь к созданному файлу.
    """
    if output_path is None:
        output_file = Path(__file__).parent / "test_data" / "trial_coursework_check.docx"
    else:
        output_file = Path(output_path)

    output_file.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # Намеренно задаем не полностью корректные поля для демонстрации проверки.
    section = doc.sections[0]
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.top_margin = Cm(1.5)
    section.bottom_margin = Cm(1.5)

    title = doc.add_paragraph("Пробная проверка курсовой работы")
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    title_run = title.runs[0]
    title_run.bold = True
    title_run.font.name = "Times New Roman"
    title_run.font.size = Pt(16)

    doc.add_paragraph("ФИО студента: __________________________")
    doc.add_paragraph("Тема работы: _________________________________")
    doc.add_paragraph("Группа: _____________________________________")
    doc.add_paragraph("Курс: ________________  Дата: ______________")
    doc.add_paragraph("Преподаватель: ________________________________")
    doc.add_paragraph("")

    checklist_title = doc.add_paragraph("Чек-лист пробной проверки")
    checklist_title.runs[0].bold = True

    doc.add_paragraph("")
    issues_title = doc.add_paragraph("Найденные нарушения (пример)")
    issues_title.runs[0].bold = True

    p1 = doc.add_paragraph("1. В одном из разделов используется шрифт Calibri вместо Times New Roman.")
    p1.paragraph_format.first_line_indent = Cm(0)
    p1.paragraph_format.line_spacing = 1.0
    for run in p1.runs:
        run.font.name = "Calibri"
        run.font.size = Pt(12)

    p2 = doc.add_paragraph("2. В тексте встречается выравнивание по левому краю вместо ширины.")
    p2.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT

    p3 = doc.add_paragraph("3. Межстрочный интервал установлен одинарный вместо полуторного.")
    p3.paragraph_format.line_spacing = 1.0

    p4 = doc.add_paragraph("4. В списке литературы не соблюден формат оформления источников.")
    p4.paragraph_format.first_line_indent = Cm(0)

    doc.add_paragraph("")
    comments_title = doc.add_paragraph("Рекомендации перед повторной проверкой")
    comments_title.runs[0].bold = True
    doc.add_paragraph("- Привести весь текст к шрифту Times New Roman 14 пт.")
    doc.add_paragraph("- Установить поля страницы в соответствии с требованиями профиля.")
    doc.add_paragraph("- Проверить межстрочный интервал и абзацный отступ в основном тексте.")
    doc.add_paragraph("- Нормализовать заголовки и формат списка литературы.")

    doc.add_paragraph("")
    table = doc.add_table(rows=4, cols=2)
    table.style = "Table Grid"
    table.cell(0, 0).text = "Критерий"
    table.cell(0, 1).text = "Статус"
    table.cell(1, 0).text = "Шрифты"
    table.cell(1, 1).text = "Есть замечания"
    table.cell(2, 0).text = "Поля и интервалы"
    table.cell(2, 1).text = "Есть замечания"
    table.cell(3, 0).text = "Структура документа"
    table.cell(3, 1).text = "Частично соответствует"

    final_note = doc.add_paragraph("Итог: документ подходит для пробной проверки курсовой, но требует доработки.")
    final_note.runs[0].italic = True

    doc.save(str(output_file))
    return output_file.resolve()


if __name__ == "__main__":
    path = create_trial_coursework_check_docx()
    print(f"Создан файл: {path}")
