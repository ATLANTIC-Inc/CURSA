"""
Валидатор для проверки оформления списка литературы.
"""

from typing import Dict, Any, List
import time
import re
from datetime import datetime
from . import BaseValidator, ValidationResult, ValidationIssue, Severity


class BibliographyValidator(BaseValidator):
    """
    Валидатор для проверки оформления списка использованных источников.

    Проверяет:
    - Наличие раздела со списком литературы
    - Минимальное количество источников
    - Формат оформления (ГОСТ Р 7.0.5-2008)
    - Актуальность источников
    - Правильность библиографических ссылок в тексте
    """

    @property
    def name(self) -> str:
        return "BibliographyValidator"

    def validate(self, document: Any, document_data: Dict[str, Any]) -> ValidationResult:
        """
        Проверяет оформление списка литературы.

        Args:
            document: python-docx Document объект
            document_data: Извлечённые данные документа

        Returns:
            ValidationResult с найденными проблемами
        """
        start_time = time.time()
        issues: List[ValidationIssue] = []

        # Находим раздел со списком литературы
        bibliography_section = self._find_bibliography_section(document)

        if not bibliography_section:
            issues.append(self._create_issue(
                rule_id=29,
                rule_name="Список использованных источников",
                description="Не найден раздел 'Список использованных источников'",
                severity=Severity.CRITICAL,
                suggestion="Добавьте раздел 'Список использованных источников'",
                can_autocorrect=False
            ))

            execution_time = time.time() - start_time
            return ValidationResult(
                validator_name=self.name,
                passed=False,
                issues=issues,
                execution_time=execution_time
            )

        # Извлекаем источники
        sources = self._extract_sources(bibliography_section, document)

        # Проверка минимального количества источников
        min_sources = self._get_rule_config('bibliography.min_sources', 15)
        if len(sources) < min_sources:
            issues.append(self._create_issue(
                rule_id=29,
                rule_name="Количество источников",
                description=f"Недостаточное количество источников: {len(sources)}",
                severity=Severity.ERROR,
                expected=f"Не менее {min_sources}",
                actual=str(len(sources)),
                suggestion=f"Добавьте минимум {min_sources - len(sources)} источник(ов)",
                can_autocorrect=False
            ))

        # Проверка формата каждого источника
        patterns = self._get_bibliography_patterns()

        for idx, source in enumerate(sources, start=1):
            # Проверяем соответствие одному из паттернов
            matched = False
            source_text = source['text'].strip()

            for pattern_name, pattern in patterns.items():
                if re.search(pattern, source_text, re.IGNORECASE):
                    matched = True
                    break

            if not matched:
                issues.append(self._create_issue(
                    rule_id=29,
                    rule_name="Формат источника",
                    description=f"Источник №{idx} может не соответствовать ГОСТ Р 7.0.5-2008",
                    severity=Severity.WARNING,  # WARNING: шаблоны неполные, не ERROR
                    location=self._format_location(
                        paragraph_index=source['paragraph_index'],
                        source_number=idx,
                        text_preview=source_text[:100]
                    ),
                    expected="Формат ГОСТ Р 7.0.5-2008",
                    actual=source_text[:80] + "...",
                    suggestion=self._get_format_suggestion(source_text),
                    can_autocorrect=False
                ))

        # Проверка актуальности источников (по умолчанию 10 лет — реалистично для ВКР)
        max_age_years = self._get_rule_config('bibliography.max_age_years', 10)
        if max_age_years:
            issues.extend(self._check_source_relevance(sources, max_age_years))

        # Проверка нумерации
        issues.extend(self._check_numbering(sources))

        # Проверка ссылок на источники в тексте
        issues.extend(self._check_citations(document, len(sources)))

        execution_time = time.time() - start_time
        passed = len([i for i in issues if i.severity in [Severity.CRITICAL, Severity.ERROR]]) == 0

        return ValidationResult(
            validator_name=self.name,
            passed=passed,
            issues=issues,
            execution_time=execution_time
        )

    def _find_bibliography_section(self, document: Any) -> Dict[str, Any]:
        """
        Находит раздел со списком литературы в документе.

        Args:
            document: Document объект

        Returns:
            Словарь с информацией о разделе или None
        """
        bibliography_keywords = [
            'список использованных источников',
            'список литературы',
            'библиография',
            'библиографический список'
        ]

        # TOC-записи вида «Список использованных источников\t68» — не настоящий раздел.
        _toc_entry_re = re.compile(r'\t\s*\d+\s*$|\.{3,}\s*\d+\s*$')

        for idx, paragraph in enumerate(document.paragraphs):
            raw_text = paragraph.text.strip()
            # Пропускаем TOC-записи с номером страницы
            if _toc_entry_re.search(raw_text):
                continue
            text_lower = raw_text.lower()

            for keyword in bibliography_keywords:
                if keyword in text_lower:
                    # Принимаем только если это ЗАГОЛОВОК:
                    # текст начинается с ключевого слова (не упоминание в середине предложения).
                    # Это исключает буллеты («– список использованных источников, ...»)
                    # и длинные предложения, упоминающие название раздела.
                    if text_lower.startswith(keyword):
                        return {
                            'paragraph_index': idx,
                            'start_index': idx,
                            'keyword': keyword
                        }

        return None

    def _extract_sources(
        self, bibliography_section: Dict[str, Any], document: Any
    ) -> List[Dict[str, Any]]:
        """
        Извлекает источники из раздела библиографии.

        Args:
            bibliography_section: Информация о разделе
            document: Document объект

        Returns:
            Список источников
        """
        sources = []
        # Паттерн для номера источника: 1. или [1] или (1)
        number_pattern = re.compile(r'^\s*[\[\(]?(\d+)[\]\)]?[.\s]')

        start_idx = bibliography_section.get('start_index', 0)
        paragraphs = document.paragraphs

        # Заголовки-разделители — при встрече прекращаем сбор
        _stop_keywords = re.compile(
            r'^(приложени[еяи]|введение|заключение|содержание|оглавление)',
            re.IGNORECASE,
        )

        for idx in range(start_idx + 1, len(paragraphs)):
            para = paragraphs[idx]
            text = para.text.strip()

            if not text:
                continue

            # Если встретили следующий раздел — останавливаемся
            if _stop_keywords.match(text):
                break

            # Если встретили параграф в стиле заголовка — останавливаемся
            style_name = para.style.name.lower() if para.style else ''
            if 'heading' in style_name or 'заголовок' in style_name:
                break

            # Считаем источником каждый пронумерованный абзац
            m = number_pattern.match(text)
            if m:
                sources.append({
                    'text': text,
                    'paragraph_index': idx,
                    'number': int(m.group(1)),
                })

        return sources

    def _get_bibliography_patterns(self) -> Dict[str, str]:
        """
        Возвращает паттерны для проверки библиографических записей.

        Returns:
            Словарь с паттернами
        """
        # Получаем паттерны из профиля или используем дефолтные
        profile_patterns = self._get_rule_config('bibliography.patterns', {})

        # Необязательный числовой префикс «N. » в начале строки списка литературы
        _p = r'^(?:\d+\.\s+)?'

        default_patterns = {
            # Русский автор: «Фамилия И.О.» без запятой между фамилией и инициалами
            # (ГОСТ 7.1-2003, наиболее распространённый формат)
            'ru_author_no_comma': _p + r'[А-ЯЁ][а-яё]+\s[А-ЯЁ]\.',
            # Русский автор: «Фамилия, И.О.» с запятой (более старый формат)
            'ru_author_comma': _p + r'[А-ЯЁ][а-яё]+,\s[А-ЯЁ]\.',
            # Английский автор: «Surname I.» или «Surname A.B.»
            'en_author': _p + r'[A-Z][a-z]+\s[A-Z]\.',
            # Коллективный с [и др.]
            'collective': r'\[и\s+др\.\]',
            # Электронный ресурс с URL и датой обращения
            'web_resource': r'\[Электронный\s+ресурс\].*URL:.*\(дата\s+обращения',
            # Электронный ресурс без строгой структуры (начинается с [...])
            'web_resource_loose': r'\[Электронный\s+ресурс\]',
            # ГОСТ (включая «ГОСТ Р», «ГОСТ Р ИСО»)
            'gost': _p + r'ГОСТ\s+[А-ЯЁA-Z]?\s*[\d]',
            # СТО — стандарт организации
            'sto': _p + r'СТО\s+',
            # ISO / IEC / IEEE стандарты
            'iso': _p + r'(?:ISO|IEC|IEEE)\s+\d+',
            # Законодательство
            'law': r'(Федеральный закон|Постановление|Указ).*от\s+\d{2}\.\d{2}\.\d{4}.*№',
            # Интернет-источник с URL и датой без обязательного [Электронный ресурс]
            'web_url_date': r'URL:\s*https?://.+\(дата\s+обращения',
            # Английский et al.
            'en_et_al': r'\bet\s+al\.',
            # Английское название + год (Author, Title... Year)
            'en_source_year': _p + r'[A-Z][a-z]+.*\b(19|20)\d{2}\b',
        }

        return {**default_patterns, **profile_patterns}

    def _get_format_suggestion(self, source_text: str) -> str:
        """
        Возвращает подсказку по правильному оформлению.

        Args:
            source_text: Текст источника

        Returns:
            Подсказка по оформлению
        """
        # Определяем тип источника и даем соответствующую подсказку
        if 'http' in source_text.lower() or 'www' in source_text.lower():
            return "Интернет-источник: Название [Электронный ресурс]. URL: адрес (дата обращения: ДД.ММ.ГГГГ)."
        elif 'гост' in source_text.lower():
            return "ГОСТ: ГОСТ Номер–Год. Название. – Город: Издательство, Год."
        elif any(word in source_text.lower() for word in ['закон', 'постановление', 'указ']):
            return "Нормативный акт: Название документа от ДД.ММ.ГГГГ № Номер"
        else:
            return "Книга: Фамилия, И.О. Название / И.О. Фамилия. – Город: Издательство, Год. – Страниц с."

    def _check_source_relevance(
        self,
        sources: List[Dict[str, Any]],
        max_age_years: int
    ) -> List[ValidationIssue]:
        """
        Проверяет актуальность источников.

        Args:
            sources: Список источников
            max_age_years: Максимальный возраст источника в годах

        Returns:
            Список проблем
        """
        issues = []
        current_year = datetime.now().year

        # Паттерн для извлечения года.
        # ВАЖНО: используем НЕ-захватывающую группу (?:...).
        # re.findall с захватывающей группой (19|20) вернул бы только "19"/"20",
        # а не полный 4-значный год.
        year_pattern = r'\b(?:19|20)\d{2}\b'

        # Нормативные документы и стандарты — к ним требование актуальности не применяется.
        # Паттерн учитывает префикс «N. » в начале строки списка литературы.
        _normative_re = re.compile(
            r'^(?:\d+\.\s+)?(ГОСТ|ФЗ|СТО|ISO|IEC|IEEE|ГПНТБ|Федеральн|Приказ|Постановлен|СНиП|СП\s|РД\s)',
            re.IGNORECASE,
        )

        for idx, source in enumerate(sources, start=1):
            src_text = source['text']
            # Пропускаем нормативные/законодательные источники
            if _normative_re.match(src_text):
                continue

            years = re.findall(year_pattern, src_text)
            if years:
                # Берем последний год в записи (обычно год издания)
                year = int(years[-1])
                age = current_year - year

                if age > max_age_years:
                    issues.append(self._create_issue(
                        rule_id=29,
                        rule_name="Актуальность источника",
                        description=f"Источник №{idx} устарел ({year} год, {age} лет назад)",
                        severity=Severity.INFO,
                        location=self._format_location(
                            paragraph_index=source.get('paragraph_index'),
                            source_number=idx
                        ),
                        expected=f"Источники не старше {max_age_years} лет",
                        actual=f"{age} лет назад",
                        suggestion="Используйте более актуальные источники"
                    ))

        return issues

    def _check_numbering(self, sources: List[Dict[str, Any]]) -> List[ValidationIssue]:
        """
        Проверяет правильность нумерации источников.

        Args:
            sources: Список источников

        Returns:
            Список проблем
        """
        issues = []

        for idx, source in enumerate(sources, start=1):
            # Извлекаем номер из текста источника
            number_match = re.match(r'^\s*(\d+|[\[\(]\d+[\]\)])', source['text'])
            if number_match:
                # Преобразуем в число
                number_str = re.sub(r'[\[\]\(\)]', '', number_match.group(1))
                try:
                    number = int(number_str)
                    if number != idx:
                        issues.append(self._create_issue(
                            rule_id=27,
                            rule_name="Нумерация источников",
                            description=f"Неправильная нумерация источника: {number} вместо {idx}",
                            severity=Severity.ERROR,
                            location=self._format_location(
                                paragraph_index=source.get('paragraph_index'),
                                source_number=idx
                            ),
                            expected=str(idx),
                            actual=str(number),
                            can_autocorrect=True
                        ))
                except ValueError:
                    pass

        return issues

    def _check_citations(self, document: Any, sources_count: int) -> List[ValidationIssue]:
        """
        Проверяет наличие ссылок на источники в тексте.

        Args:
            document: Document объект
            sources_count: Количество источников в списке

        Returns:
            Список проблем
        """
        issues = []

        # Паттерн для библиографических ссылок: [1], [5, с. 28], [1, 2, 3], [1-3] и т.д.
        # Цитата: содержимое скобок начинается с цифры или пробела+цифры.
        # Намеренно исключаем Python-срезы ([:50]), C-массивы ([i+1]), etc.
        citation_block_pattern = re.compile(r'\[\s*(\d[\d,\s.–\-сСpPчЧ]*)\]')
        single_num_pattern = re.compile(r'\d+')

        cited_sources = set()

        # Сканируем весь текст на предмет ссылок
        for idx, paragraph in enumerate(document.paragraphs):
            # Пропускаем абзацы с кодом — в них скобки [] не являются цитатами
            if self._is_code_paragraph(paragraph.text):
                continue
            for block_match in citation_block_pattern.finditer(paragraph.text):
                block_content = block_match.group(1)
                # Разбираем диапазоны типа "1-3" и списки "1, 2, 3"
                nums = single_num_pattern.findall(block_content)
                if not nums:
                    continue
                for num_str in nums:
                    try:
                        source_num = int(num_str)
                        if source_num < 1:
                            continue
                        cited_sources.add(source_num)

                        # Проверяем что ссылка не выходит за пределы списка
                        if sources_count > 0 and source_num > sources_count:
                            issues.append(self._create_issue(
                                rule_id=30,
                                rule_name="Библиографическая ссылка",
                                description=f"Ссылка на несуществующий источник [{source_num}]",
                                severity=Severity.WARNING,
                                location=self._format_location(
                                    paragraph_index=idx,
                                    text_preview=paragraph.text[:50]
                                ),
                                expected=f"Номер от 1 до {sources_count}",
                                actual=str(source_num),
                                suggestion="Проверьте номер источника в списке литературы"
                            ))
                    except ValueError:
                        pass

        # Проверяем что все источники процитированы.
        # Понижено до INFO: не все ВКР цитируют все источники inline,
        # часть может использоваться в общей постановке задачи без цитаты.
        uncited = set(range(1, sources_count + 1)) - cited_sources
        if uncited:
            issues.append(self._create_issue(
                rule_id=26,
                rule_name="Ссылки на источники",
                description=f"Не все источники процитированы в тексте: {sorted(uncited)}",
                severity=Severity.INFO,
                expected="Все источники должны быть процитированы",
                actual=f"Не процитировано {len(uncited)} источников",
                suggestion="Добавьте ссылки на источники в тексте или удалите неиспользуемые источники"
            ))

        return issues

    # ------------------------------------------------------------------
    # Вспомогательные методы
    # ------------------------------------------------------------------

    @staticmethod
    def _is_code_paragraph(text: str) -> bool:
        """
        Проверяет, является ли абзац листингом кода.

        Признаки: многоуровневая точечная нотация, Python/JS-ключевые слова,
        отступы + присваивание, строки вида  '...'  или  "..." с кодовым синтаксисом.

        Returns:
            True если абзац похож на код
        """
        # Многоуровневая точечная нотация: obj.attr.method(
        if re.search(r'\b\w+\.\w+\.\w+', text):
            return True
        # Вызов метода с точкой: obj.method(
        if re.search(r'\b\w+\.\w+\(', text):
            return True
        # Типичные Python-ключевые слова в начале строки
        if re.match(
            r'^\s*(def |class |import |from |return |assert |raise |'
            r'self\.|print\(|#\s|//|/\*|\*\s)',
            text,
        ):
            return True
        # Строки с Python-срезами или индексами: text[:50], arr[i+1]
        if re.search(r'\w+\[[\w:+\-]+\]', text):
            return True
        return False
