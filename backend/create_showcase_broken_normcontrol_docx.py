"""Создает демонстрационный DOCX с множественными нарушениями нормоконтроля.

Цель файла: показать максимальную ценность автоматической проверки и коррекции.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.shared import Cm, Pt


def _apply_font(paragraph, name: str, size: float, bold: bool = False, italic: bool = False):
    if not paragraph.runs:
        paragraph.add_run(paragraph.text or " ")

    for run in paragraph.runs:
        run.font.name = name
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic


def create_showcase_broken_normcontrol_docx(output_path: str | Path | None = None) -> Path:
    """Генерирует проблемный DOCX для демонстрации возможностей системы.

    Args:
        output_path: Путь для сохранения. По умолчанию
            backend/test_data/showcase_broken_normcontrol.docx.

    Returns:
        Абсолютный путь к созданному документу.
    """
    if output_path is None:
        output_file = Path(__file__).parent / "test_data" / "showcase_broken_normcontrol.docx"
    else:
        output_file = Path(output_path)

    output_file.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    section = doc.sections[0]

    # Некорректные поля страницы.
    section.left_margin = Cm(1.0)
    section.right_margin = Cm(2.7)
    section.top_margin = Cm(0.8)
    section.bottom_margin = Cm(3.0)

    # Титульный блок с нарушениями регистра, выравнивания и шрифта.
    title = doc.add_paragraph("курсовая работа по дисциплине программирование")
    title.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(title, "Calibri", 13, bold=False)

    subtitle = doc.add_paragraph("тема: исследование системы автоматического нормоконтроля")
    subtitle.alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
    _apply_font(subtitle, "Arial", 11, italic=True)

    doc.add_paragraph("ФИО: Иванов Иван Иванович")
    doc.add_paragraph("ГРУППА: Б9121-09.03.04")
    doc.add_paragraph("год: 2026")
    doc.add_paragraph("")

    # Секция "Содержание" с умышленно плохой структурой.
    toc = doc.add_paragraph("содержание")
    toc.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(toc, "Calibri", 12)

    doc.add_paragraph("1 введение ........................................ 1")
    doc.add_paragraph("1.1 Цель и задачи ................................ 2")
    doc.add_paragraph("2 ОСНОВНАЯ ЧАСТЬ .................................. 4")
    doc.add_paragraph("заключение ....................................... 17")
    doc.add_paragraph("СПИСОК ЛИТЕРАТУРЫ ................................ 19")
    doc.add_paragraph("")

    # Заголовки и тело с серией нарушений.
    h1 = doc.add_paragraph("1. введение")
    h1.style = "Heading 1"
    h1.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(h1, "Arial", 12, bold=False)

    p1 = doc.add_paragraph(
        "данный абзац написан без заглавной буквы в начале, содержит слишком короткие предложения. "
        "а также намеренно использует неправильный шрифт и размер для нормоконтроля"
    )
    p1.paragraph_format.first_line_indent = Cm(0)
    p1.paragraph_format.line_spacing = 1.0
    p1.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(p1, "Calibri", 11)

    p2 = doc.add_paragraph(
        "В 3 главе было протестировано 5 модулей, при этом 1 модуль был отключен. "
        "В 1 абзаце есть 2 ошибки и 3 замечания."
    )
    p2.paragraph_format.first_line_indent = Cm(0.2)
    p2.paragraph_format.line_spacing = 1.0
    p2.alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
    _apply_font(p2, "Arial", 12)

    h2 = doc.add_paragraph("1.1 актуальность темы")
    h2.style = "Heading 2"
    h2.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    _apply_font(h2, "Calibri", 12, bold=False)

    code_like = doc.add_paragraph("def calculate(x,y): return x+y")
    code_like.paragraph_format.first_line_indent = Cm(0)
    code_like.paragraph_format.line_spacing = 1.0
    _apply_font(code_like, "Times New Roman", 14)

    # Неправильные списки.
    doc.add_paragraph("Основные результаты:")
    for text in ["• метод работает", "• скорость 2x", "• стабильность ok"]:
        item = doc.add_paragraph(text)
        item.paragraph_format.first_line_indent = Cm(0)
        _apply_font(item, "Arial", 11)

    doc.add_paragraph("Этапы внедрения:")
    for text in ["1) анализ", "2) проектирование", "3) реализация", "4) тест"]:
        item = doc.add_paragraph(text)
        item.paragraph_format.first_line_indent = Cm(0)
        _apply_font(item, "Calibri", 12)

    # Таблица и подпись с нарушениями.
    bad_caption = doc.add_paragraph("таблица 1 - Сравнение алгоритмов")
    bad_caption.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    _apply_font(bad_caption, "Arial", 12)

    table = doc.add_table(rows=4, cols=3)
    table.style = "Table Grid"
    table.cell(0, 0).text = "модель"
    table.cell(0, 1).text = "точность"
    table.cell(0, 2).text = "комментарий"

    rows = [
        ("A", "67", "ok"),
        ("B", "72", "лучше"),
        ("C", "59", "хуже"),
    ]
    for i, row in enumerate(rows, start=1):
        for j, value in enumerate(row):
            cell_par = table.cell(i, j).paragraphs[0]
            cell_par.text = value
            _apply_font(cell_par, "Calibri", 10)
            cell_par.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT

    # Подпись рисунка в неверном формате.
    fig = doc.add_paragraph("рис. 1 - диаграмма модулей")
    fig.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(fig, "Arial", 12)

    # Заключение с плохим форматированием.
    concl = doc.add_paragraph("заключение")
    concl.style = "Heading 1"
    concl.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(concl, "Calibri", 12)

    concl_text = doc.add_paragraph(
        "работа в целом выполнена, но часть требований еще не соблюдена; "
        "оформление проверялось частично и вручную"
    )
    concl_text.paragraph_format.first_line_indent = Cm(0)
    concl_text.paragraph_format.line_spacing = 1.0
    _apply_font(concl_text, "Arial", 12)

    # Список литературы с нарушениями библиографии.
    bib = doc.add_paragraph("список литературы")
    bib.style = "Heading 1"
    bib.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(bib, "Calibri", 12)

    invalid_sources = [
        "1. Петров П П книга про AI 2024",
        "2. Wikipedia URL https://wikipedia.org",
        "3. ГОСТ какой-то без номера",
        "4. Иванов, исследование систем, 2011",
        "5. Сайт компании example.com без даты обращения",
        "6. Федеральный закон без реквизитов",
        "7. " + "Очень длинный источник без нужного формата " * 4,
    ]
    for src in invalid_sources:
        p = doc.add_paragraph(src)
        p.paragraph_format.first_line_indent = Cm(0)
        _apply_font(p, "Arial", 11)

    # Приложения оформлены неверно.
    appendix = doc.add_paragraph("приложения")
    appendix.style = "Heading 1"
    appendix.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    _apply_font(appendix, "Calibri", 12)

    doc.add_paragraph("Приложение a - фрагмент исходного кода")
    doc.add_paragraph("print('hello world')")

    doc.save(str(output_file))
    return output_file.resolve()


if __name__ == "__main__":
    generated = create_showcase_broken_normcontrol_docx()
    print(f"Создан демонстрационный файл: {generated}")
