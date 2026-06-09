"""
Валидатор расширенного форматирования документа.
Проверяет отступы, табуляцию, переносы, оформление источников и ссылок.
"""

from typing import Dict, Any, List
import time
import logging
import re

from . import BaseValidator, ValidationResult, ValidationIssue, Severity


logger = logging.getLogger(__name__)


class AdvancedFormatValidator(BaseValidator):
    """
    Валидатор для проверки расширенного форматирования (ГОСТ 6,7,12,25-27).

    Проверяет:
    - Отступы и выравнивание (правило 6)
    - Использование табуляции (правило 7)
    - Переносы слов (правило 12)
    - Оформление источников (правило 25)
    - Оформление ссылок (правило 26)
    - Перекрестные ссылки (правило 27)
    """

    @property
    def name(self) -> str:
        return "AdvancedFormatValidator"

    def validate(self, document: Any, document_data: Dict[str, Any]) -> ValidationResult:
        """
        Проверяет расширенное форматирование документа.

        Args:
            document: python-docx Document объект
            document_data: Извлечённые данные документа

        Returns:
            ValidationResult с найденными проблемами
        """
        start_time = time.time()
        issues: List[ValidationIssue] = []

        try:
            # Проверим отступы
            issues.extend(self._check_indents(document))

            # Проверим табуляцию
            issues.extend(self._check_tabs(document))

            # Проверим переносы
            issues.extend(self._check_hyphens(document))

            # Проверим оформление источников
            issues.extend(self._check_source_format(document))

            # Проверим ссылки
            issues.extend(self._check_references(document))

            execution_time = time.time() - start_time
            return ValidationResult(
                validator_name=self.name,
                passed=len(issues) == 0,
                issues=issues,
                execution_time=execution_time,
            )

        except Exception as e:
            logger.error(f"Error in advanced format validation: {e}")
            execution_time = time.time() - start_time
            return ValidationResult(
                validator_name=self.name,
                passed=False,
                issues=[
                    self._create_issue(
                        rule_id=6,
                        rule_name="Расширенное форматирование",
                        description=(
                            f"Критическая ошибка при проверке " f"форматирования: {str(e)}"
                        ),
                        severity=Severity.ERROR,
                        location="Document",
                        can_autocorrect=False,
                    )
                ],
                execution_time=execution_time,
            )

    def _check_indents(self, document: Any) -> List[ValidationIssue]:
        """
        Проверить правильность отступов в документе.

        Returns:
            List of validation issues
        """
        issues = []

        try:
            for para_idx, para in enumerate(document.paragraphs, 1):
                if not para.text.strip():
                    continue

                # Проверим на неправильные отступы (больше 2 см)
                if para.paragraph_format.left_indent:
                    # Конвертируем в сантиметры
                    indent_cm = (
                        para.paragraph_format.left_indent.cm
                        if hasattr(para.paragraph_format.left_indent, "cm")
                        else 0
                    )

                    if indent_cm > 3.0:
                        issues.append(
                            self._create_issue(
                                rule_id=6,
                                rule_name="Отступы",
                                description=(
                                    f"Параграф {para_idx}: "
                                    f"отступ слишком большой ({indent_cm:.1f} см)"
                                ),
                                severity=Severity.WARNING,
                                location=f"Параграф {para_idx}",
                                can_autocorrect=False,
                            )
                        )

        except Exception as e:
            logger.warning(f"Error checking indents: {e}")

        return issues

    def _check_tabs(self, document: Any) -> List[ValidationIssue]:
        """
        Проверить использование табуляции в документе.

        Returns:
            List of validation issues
        """
        issues = []

        try:
            for para_idx, para in enumerate(document.paragraphs, 1):
                text = para.text

                # Ищем символ табуляции
                if "\t" not in text:
                    continue

                # Пропускаем параграфы титульного листа (первые 25) — там табуляция
                # используется для выравнивания подписей, что является нормой.
                if para_idx <= 25:
                    continue

                # Пропускаем оглавление (строки вида "Заголовок\t42")
                style_name = para.style.name.lower() if para.style else ""
                if 'toc' in style_name or 'оглавл' in style_name or 'содержан' in style_name:
                    continue
                import re as _re
                # TOC-строки: текст + таб + номер страницы в конце
                if _re.search(r'\t\d+\s*$', text):
                    continue
                # Пропускаем параграфы с нумерованными перечислениями Word
                # вида "1.\tПункт первый" (автоматические нумерованные списки)
                if _re.match(r'^\d+\.\t', text) or _re.match(r'^[•–\-]\t', text):
                    continue
                # Пропускаем строки кода (в листингах нередко есть \t для отступов)
                if any(m in style_name for m in ('code', 'listing', 'листинг', 'код', 'mono')):
                    continue

                if "\t" in text:
                    issues.append(
                        self._create_issue(
                            rule_id=7,
                            rule_name="Табуляция",
                            description=(
                                f"Параграф {para_idx}: "
                                f"обнаружено использование табуляции. "
                                f"Используйте отступы вместо табов"
                            ),
                            severity=Severity.WARNING,
                            location=f"Параграф {para_idx}",
                            suggestion=(
                                "Замените табуляцию на отступы "
                                "или используйте предусмотренные стили"
                            ),
                            can_autocorrect=True,
                        )
                    )

        except Exception as e:
            logger.warning(f"Error checking tabs: {e}")

        return issues

    def _check_hyphens(self, document: Any) -> List[ValidationIssue]:
        """
        Проверить правильность переносов в словах.

        Returns:
            List of validation issues
        """
        issues = []

        try:
            # Ищем мягкие переносы
            for para_idx, para in enumerate(document.paragraphs, 1):
                text = para.text

                # Мягкий перенос (U+00AD или специальный символ)
                if "\xad" in text or "­" in text:
                    issues.append(
                        self._create_issue(
                            rule_id=12,
                            rule_name="Переносы",
                            description=(
                                f"Параграф {para_idx}: " f"обнаружен ручной перенос слова"
                            ),
                            severity=Severity.INFO,
                            location=f"Параграф {para_idx}",
                            suggestion=(
                                "Избегайте ручных переносов, " "используйте автоматический перенос"
                            ),
                            can_autocorrect=True,
                        )
                    )

        except Exception as e:
            logger.warning(f"Error checking hyphens: {e}")

        return issues

    def _check_source_format(self, document: Any) -> List[ValidationIssue]:
        """
        Проверить оформление источников (правило 25).

        Returns:
            List of validation issues
        """
        issues = []

        # Ключевые слова заголовка раздела библиографии
        _BIB_KEYWORDS = [
            'список использованных источников',
            'список литературы',
            'библиография',
            'список источников',
            'references',
        ]
        # Фильтр TOC-записей: «Название\t42» или «Название....42»
        _toc_re = re.compile(r'\t\s*\d+\s*$|\.{3,}\s*\d+\s*$')
        # Стоп-слова: встретили — перестаём сканировать список
        _stop_re = re.compile(
            r'^(приложени[еяи]|введение|заключение|содержание|оглавление)',
            re.IGNORECASE,
        )

        try:
            paragraphs = document.paragraphs
            bib_start_idx = None

            # Ищем ПЕРВЫЙ параграф, который начинается с ключевого слова библиографии
            # и не является TOC-записью
            for idx, para in enumerate(paragraphs):
                raw = para.text.strip()
                if not raw:
                    continue
                if _toc_re.search(raw):
                    continue
                raw_lower = raw.lower()
                for kw in _BIB_KEYWORDS:
                    if raw_lower.startswith(kw):
                        bib_start_idx = idx
                        break
                if bib_start_idx is not None:
                    break

            if bib_start_idx is None:
                return issues

            # Проверяем первый источник после заголовка
            for para in paragraphs[bib_start_idx + 1:]:
                line = para.text.strip()
                if not line:
                    continue
                if _stop_re.match(line):
                    break
                if line.startswith('Рисунок') or line.startswith('Таблица'):
                    break

                # Эвристика: источник должен содержать год
                if not re.search(r'\d{4}', line):
                    issues.append(
                        self._create_issue(
                            rule_id=25,
                            rule_name="Оформление источников",
                            description=(
                                "Источник в списке литературы "
                                "может быть неполным: отсутствует год"
                            ),
                            severity=Severity.WARNING,
                            location="Список литературы",
                            can_autocorrect=False,
                        )
                    )
                break  # проверяем только первый источник

        except Exception as e:
            logger.warning(f"Error checking source format: {e}")

        return issues

    def _check_references(self, document: Any) -> List[ValidationIssue]:
        """
        Проверить оформление ссылок (правила 26-27).

        Returns:
            List of validation issues
        """
        issues = []

        try:
            full_text = self._get_full_text(document)

            # Ищем ссылки в квадратных скобках [1], [2,3], [1-3]
            citation_pattern = re.compile(r"\[[\d,\-\s]+\]")
            citations = citation_pattern.findall(full_text)

            if not citations:
                # Нет ссылок - возможно, они использованы в другом формате
                return issues

            # Проверим на последовательность ссылок
            citation_numbers = []
            for citation in citations:
                # Извлечём числа из [1], [2,3], [1-3]
                numbers = re.findall(r"\d+", citation)
                citation_numbers.extend([int(n) for n in numbers])

            if citation_numbers:
                # Проверим на возрастающий порядок
                for i in range(1, len(citation_numbers)):
                    if citation_numbers[i] < citation_numbers[i - 1]:
                        issues.append(
                            self._create_issue(
                                rule_id=26,
                                rule_name="Оформление ссылок",
                                description=(f"Нарушена последовательность " f"нумерации ссылок"),
                                severity=Severity.WARNING,
                                location="Основной текст",
                                can_autocorrect=False,
                            )
                        )
                        break

        except Exception as e:
            logger.warning(f"Error checking references: {e}")

        return issues

    def _get_full_text(self, document: Any) -> str:
        """
        Получить весь текст документа.

        Returns:
            Full document text
        """
        try:
            paragraphs = []
            for para in document.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text)

            # Включим текст из таблиц
            for table in document.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:
                            if para.text.strip():
                                paragraphs.append(para.text)

            return "\n".join(paragraphs)

        except Exception as e:
            logger.warning(f"Error getting text: {e}")
            return ""
