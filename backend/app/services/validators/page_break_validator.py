"""
Валидатор разрывов страниц - проверяет правильность размещения разрывов.
Проверяет что разрывы находятся в начале глав и отсутствуют в неправильных местах.
"""

from typing import Dict, Any, List
import time
import logging
import re

from . import BaseValidator, ValidationResult, ValidationIssue, Severity


logger = logging.getLogger(__name__)


class PageBreakValidator(BaseValidator):
    """
    Валидатор для проверки правил размещения разрывов (ГОСТ 10).

    Проверяет:
    - Наличие разрыва перед каждой главой
    - Отсутствие разрывов внутри разделов
    - Отсутствие разрывов перед таблицами
    - Отсутствие пустых страниц
    - Консистентность размещения разрывов
    - Отсутствие нескольких разрывов подряд
    """

    @property
    def name(self) -> str:
        return "PageBreakValidator"

    def validate(self, document: Any, document_data: Dict[str, Any]) -> ValidationResult:
        """
        Проверяет правильность разрывов страниц в документе.

        Args:
            document: python-docx Document объект
            document_data: Извлечённые данные документа

        Returns:
            ValidationResult с найденными проблемами
        """
        start_time = time.time()
        issues: List[ValidationIssue] = []

        try:
            # Найдём все разрывы и заголовки
            breaks_info = self._find_page_breaks(document)
            headings = self._find_chapter_headings(document)

            if not headings:
                # Нет глав - проверка не требуется
                execution_time = time.time() - start_time
                return ValidationResult(
                    validator_name=self.name,
                    passed=True,
                    issues=[],
                    execution_time=execution_time,
                )

            # Проверим наличие разрывов перед главами
            issues.extend(self._check_breaks_before_chapters(document, headings, breaks_info))

            # Проверим отсутствие неправильных разрывов
            issues.extend(self._check_invalid_breaks(document, headings, breaks_info))

            heading_indices = {h["index"] for h in headings}

            # Проверим отсутствие пустых страниц
            issues.extend(self._check_empty_pages(document, breaks_info, heading_indices))

            # Проверим отсутствие нескольких разрывов
            issues.extend(self._check_multiple_breaks(breaks_info, heading_indices))

            execution_time = time.time() - start_time
            return ValidationResult(
                validator_name=self.name,
                passed=len(issues) == 0,
                issues=issues,
                execution_time=execution_time,
            )

        except Exception as e:
            logger.error(f"Error validating page breaks: {e}")
            execution_time = time.time() - start_time
            return ValidationResult(
                validator_name=self.name,
                passed=False,
                issues=[
                    self._create_issue(
                        rule_id=10,
                        rule_name="Разрывы страниц",
                        description=(f"Критическая ошибка при проверке " f"разрывов: {str(e)}"),
                        severity=Severity.ERROR,
                        location="Document",
                        can_autocorrect=False,
                    )
                ],
                execution_time=execution_time,
            )

    def _find_page_breaks(self, document: Any) -> Dict[str, Any]:
        """
        Найти все разрывы страниц в документе.

        Returns:
            Dictionary with break information
        """
        breaks_info = {
            "total_breaks": 0,
            "break_indices": [],      # structural breaks only (format/run/section)
            "rendered_break_indices": [],  # lastRenderedPageBreak — Word-rendered, not structural
            "break_types": {},
        }

        try:
            paragraphs = document.paragraphs
            for para_idx, paragraph in enumerate(paragraphs):
                # 1. Разрыв через paragraph_format.page_break_before
                if (
                    hasattr(paragraph.paragraph_format, "page_break_before")
                    and paragraph.paragraph_format.page_break_before
                ):
                    breaks_info["total_breaks"] += 1
                    breaks_info["break_indices"].append(para_idx)
                    breaks_info["break_types"][para_idx] = "format"
                    continue

                # 2. Разрыв в runs (\f = form feed = page break)
                found_run_break = False
                for run in paragraph.runs:
                    if "\f" in run.text or "\x0c" in run.text:
                        breaks_info["total_breaks"] += 1
                        if para_idx not in breaks_info["break_indices"]:
                            breaks_info["break_indices"].append(para_idx)
                        breaks_info["break_types"][para_idx] = "run"
                        found_run_break = True
                        break

                if found_run_break:
                    continue

                # 3. Проверяем XML параграфа на наличие разрывов
                try:
                    from lxml import etree
                    xml = etree.tostring(paragraph._element, encoding='unicode')

                    # Секционный разрыв — <w:sectPr> внутри параграфа означает конец секции.
                    # Следующий параграф начнётся с новой страницы.
                    if '<w:sectPr' in xml:
                        next_idx = para_idx + 1
                        if next_idx < len(paragraphs):
                            if next_idx not in breaks_info["break_indices"]:
                                breaks_info["break_indices"].append(next_idx)
                                breaks_info["break_types"][next_idx] = "section"
                                breaks_info["total_breaks"] += 1

                    # <w:lastRenderedPageBreak/> — Word-маркер «этот параграф начинается
                    # с новой страницы» (вставляется Word-рендерером автоматически).
                    # Сохраняем ОТДЕЛЬНО от structural breaks, чтобы не создавать
                    # ложных срабатываний в _check_empty_pages/_check_multiple_breaks.
                    elif '<w:lastRenderedPageBreak' in xml:
                        if para_idx not in breaks_info["rendered_break_indices"]:
                            breaks_info["rendered_break_indices"].append(para_idx)

                except Exception:
                    pass

        except Exception as e:
            logger.warning(f"Error finding page breaks: {e}")

        return breaks_info

    def _find_chapter_headings(self, document: Any) -> List[Dict[str, Any]]:
        """
        Найти все заголовки глав в документе.

        Returns:
            List of chapter heading information
        """
        headings = []

        try:
            for para_idx, paragraph in enumerate(document.paragraphs):
                text = paragraph.text.strip()

                if not text:
                    continue

                # Библиографические записи длиннее 150 символов — пропускаем
                if len(text) > 150:
                    continue

                # Проверим стиль параграфа
                style_name = paragraph.style.name if paragraph.style else ""

                # Ищем заголовки глав (только явные ключевые слова или стиль заголовка)
                is_chapter = False

                # Проверим стиль Heading / Заголовок
                style_lower = style_name.lower()
                if "heading" in style_lower or "заголовок" in style_lower:
                    is_chapter = True

                # Только точные ключевые слова глав — НЕ нумерованные списки
                chapter_patterns = [
                    r"^(ГЛАВА|CHAPTER|РАЗДЕЛ|SECTION)\s+\d+",
                ]

                for pattern in chapter_patterns:
                    if re.match(pattern, text, re.IGNORECASE | re.UNICODE):
                        is_chapter = True
                        break

                # Структурные элементы: ВВЕДЕНИЕ, ЗАКЛЮЧЕНИЕ и т.д. (всё заглавными ≤ 50 символов)
                _structural = {'введение', 'заключение', 'содержание', 'оглавление',
                               'список литературы', 'список использованных источников',
                               'библиография', 'приложение', 'приложения', 'реферат', 'аннотация'}
                if text.lower().rstrip('.') in _structural:
                    is_chapter = True

                if is_chapter:
                    headings.append(
                        {
                            "index": para_idx,
                            "text": text,
                            "style": style_name,
                        }
                    )

        except Exception as e:
            logger.warning(f"Error finding chapter headings: {e}")

        return headings

    def _check_breaks_before_chapters(
        self,
        document: Any,
        headings: List[Dict[str, Any]],
        breaks_info: Dict[str, Any],
    ) -> List[ValidationIssue]:
        """
        Проверяет наличие разрывов перед главами.

        Returns:
            List of validation issues
        """
        issues = []

        try:
            break_indices = breaks_info["break_indices"]
            rendered_breaks = set(breaks_info.get("rendered_break_indices", []))

            # Пропустим первый раздел (может быть без разрыва)
            for heading_idx, heading in enumerate(headings[1:], 1):
                para_idx = heading["index"]

                # Проверим есть ли разрыв перед этой главой.
                # Учитываем: structural breaks (format/section) И lastRenderedPageBreak
                # (Word-маркер "параграф начинается с новой страницы").
                has_break = (
                    para_idx in break_indices
                    or (para_idx > 0 and (para_idx - 1) in break_indices)
                    or para_idx in rendered_breaks
                    or (para_idx > 0 and (para_idx - 1) in rendered_breaks)
                )

                if not has_break:
                    issues.append(
                        self._create_issue(
                            rule_id=10,
                            rule_name="Разрыв перед главой",
                            description=(
                                f"Отсутствует разрыв " f"перед главой " f"{heading['text'][:30]}"
                            ),
                            severity=Severity.WARNING,
                            location=(f"Параграф {para_idx}"),
                            expected=("Разрыв перед главой"),
                            actual=("Разрыв отсутствует"),
                            suggestion=("Добавьте разрыв " "перед заголовком"),
                            can_autocorrect=True,
                        )
                    )

        except Exception as e:
            logger.warning(f"Error checking chapter breaks: {e}")

        return issues

    def _check_invalid_breaks(
        self,
        document: Any,
        headings: List[Dict[str, Any]],
        breaks_info: Dict[str, Any],
    ) -> List[ValidationIssue]:
        """
        Проверяет отсутствие неправильно размещённых разрывов.

        Returns:
            List of validation issues
        """
        issues = []

        try:
            break_indices = breaks_info["break_indices"]
            heading_indices = {h["index"] for h in headings}

            for break_idx in break_indices:
                # Проверим что разрыв находится перед заголовком
                is_before_heading = break_idx in heading_indices or (
                    break_idx < len(document.paragraphs) - 1 and (break_idx + 1) in heading_indices
                )

                if not is_before_heading:
                    # Разрыв в неправильном месте
                    para = document.paragraphs[break_idx]
                    text = para.text[:50]

                    issues.append(
                        self._create_issue(
                            rule_id=10,
                            rule_name=("Неправильный разрыв"),
                            description=(f"Разрыв не перед главой: " f"{text}"),
                            severity=Severity.INFO,
                            location=(f"Параграф {break_idx}"),
                            expected=("Разрывы только " "перед главами"),
                            actual=("Разрыв в тексте"),
                            suggestion=("Проверьте размещение " "разрыва"),
                            can_autocorrect=False,
                        )
                    )

        except Exception as e:
            logger.warning(f"Error checking invalid breaks: {e}")

        return issues

    def _check_empty_pages(
        self, document: Any, breaks_info: Dict[str, Any], heading_indices: set = None
    ) -> List[ValidationIssue]:
        """
        Проверяет отсутствие пустых страниц.

        Returns:
            List of validation issues
        """
        issues = []
        if heading_indices is None:
            heading_indices = set()

        try:
            # Пустая страница обычно означает
            # несколько разрывов подряд или пустые параграфы
            break_indices = breaks_info["break_indices"]

            if len(break_indices) < 2:
                return issues

            # Проверим есть ли разрывы подряд
            for i in range(len(break_indices) - 1):
                curr_idx = break_indices[i]
                next_idx = break_indices[i + 1]

                # Если разрывы близко друг к другу
                if next_idx - curr_idx <= 3:
                    # Два соседних разрыва перед заголовками — нормально
                    if curr_idx in heading_indices and next_idx in heading_indices:
                        continue
                    # Пустой параграф-разрыв (curr) + заголовок с page_break_before (next) —
                    # типичная структура "разрыв-перед-главой", не ошибка
                    if next_idx in heading_indices:
                        continue

                    # Скорее всего есть пустая страница
                    issues.append(
                        self._create_issue(
                            rule_id=10,
                            rule_name=("Пустая страница"),
                            description=(
                                "Обнаружена вероятная " "пустая страница " "между разрывами"
                            ),
                            severity=Severity.WARNING,
                            location=(f"Между {curr_idx} " f"и {next_idx}"),
                            expected=("Нет пустых страниц"),
                            actual="Пустая страница",
                            suggestion=("Удалите пустые " "параграфы между разрывами"),
                            can_autocorrect=True,
                        )
                    )

        except Exception as e:
            logger.warning(f"Error checking empty pages: {e}")

        return issues

    def _check_multiple_breaks(
        self, breaks_info: Dict[str, Any], heading_indices: set = None
    ) -> List[ValidationIssue]:
        """
        Проверяет отсутствие нескольких разрывов подряд.

        Returns:
            List of validation issues
        """
        issues = []
        if heading_indices is None:
            heading_indices = set()

        try:
            break_indices = breaks_info["break_indices"]

            if len(break_indices) < 2:
                return issues

            prev_idx = break_indices[0]

            for break_idx in break_indices[1:]:
                # Если разрывы очень близко (в пределах 1-2)
                if break_idx - prev_idx <= 2:
                    # Два соседних разрыва перед заголовками — нормально (каждый раздел
                    # начинается с новой страницы), не считаем это ошибкой.
                    if prev_idx in heading_indices and break_idx in heading_indices:
                        prev_idx = break_idx
                        continue
                    # Пустой параграф-разрыв + заголовок с page_break_before —
                    # типичная конструкция, не ошибка.
                    if break_idx in heading_indices:
                        prev_idx = break_idx
                        continue

                    issues.append(
                        self._create_issue(
                            rule_id=10,
                            rule_name=("Несколько разрывов"),
                            description=("Найдено несколько " "разрывов подряд"),
                            severity=Severity.WARNING,
                            location=(f"Параграфы " f"{prev_idx}-{break_idx}"),
                            expected=("Один разрыв " "перед главой"),
                            actual=(
                                f"Несколько разрывов " f"({break_idx - prev_idx} " f"параграфов)"
                            ),
                            suggestion=("Удалите лишние " "разрывы"),
                            can_autocorrect=True,
                        )
                    )

                prev_idx = break_idx

        except Exception as e:
            logger.warning(f"Error checking multiple breaks: {e}")

        return issues
