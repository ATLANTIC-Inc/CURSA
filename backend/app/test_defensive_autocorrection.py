# backend/app/test_defensive_autocorrection.py
import pytest
import sys
import os

# Make sure the backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from unittest.mock import patch, MagicMock


def _import_helpers():
    """Import helpers without triggering Flask app context."""
    import app.api.document_routes as routes
    return routes


class TestCountIssuesByType:
    def test_empty_check_results(self):
        routes = _import_helpers()
        assert routes._count_issues_by_type({}) == {}

    def test_not_a_dict(self):
        routes = _import_helpers()
        assert routes._count_issues_by_type(None) == {}
        assert routes._count_issues_by_type([]) == {}

    def test_no_issues_key(self):
        routes = _import_helpers()
        assert routes._count_issues_by_type({'total_issues_count': 5}) == {}

    def test_counts_by_type_field(self):
        routes = _import_helpers()
        check_results = {
            'issues': [
                {'type': 'font_name', 'description': 'wrong font'},
                {'type': 'font_name', 'description': 'wrong font 2'},
                {'type': 'line_spacing', 'description': 'wrong spacing'},
            ]
        }
        result = routes._count_issues_by_type(check_results)
        assert result == {'font_name': 2, 'line_spacing': 1}

    def test_falls_back_to_rule_name(self):
        routes = _import_helpers()
        check_results = {
            'issues': [
                {'rule_name': 'bibliography_gost_format', 'description': 'bad format'},
            ]
        }
        result = routes._count_issues_by_type(check_results)
        assert result == {'bibliography_gost_format': 1}

    def test_type_takes_priority_over_rule_name(self):
        routes = _import_helpers()
        check_results = {
            'issues': [
                {'type': 'font_name', 'rule_name': 'something_else'},
            ]
        }
        result = routes._count_issues_by_type(check_results)
        assert result == {'font_name': 1}

    def test_skips_issues_without_type_or_rule_name(self):
        routes = _import_helpers()
        check_results = {
            'issues': [
                {'description': 'no type field'},
                {'type': 'font_name'},
            ]
        }
        result = routes._count_issues_by_type(check_results)
        assert result == {'font_name': 1}


class TestIssueTypeKey:
    def test_returns_type_field(self):
        routes = _import_helpers()
        issue = {'type': 'font_name', 'rule_name': 'other'}
        assert routes._issue_type_key(issue) == 'font_name'

    def test_falls_back_to_rule_name(self):
        routes = _import_helpers()
        issue = {'rule_name': 'line_spacing'}
        assert routes._issue_type_key(issue) == 'line_spacing'

    def test_empty_type_uses_rule_name(self):
        routes = _import_helpers()
        issue = {'type': '', 'rule_name': 'margin'}
        assert routes._issue_type_key(issue) == 'margin'

    def test_neither_field_returns_empty_string(self):
        routes = _import_helpers()
        assert routes._issue_type_key({}) == ''


class TestForceAutofixableIssuesSafetyLoop:
    """Tests that the safety loop excludes regression-causing types from subsequent passes."""

    def _make_check_results(self, issues):
        return {
            'total_issues_count': len(issues),
            'issues': issues,
            'statistics': {'auto_fixable_count': sum(1 for i in issues if i.get('auto_fixable'))}
        }

    def _make_issue(self, type_, auto_fixable=True):
        return {
            'type': type_,
            'rule_name': type_,
            'auto_fixable': auto_fixable,
            'can_autocorrect': auto_fixable,
            'description': f'issue of type {type_}',
        }

    def test_regression_type_excluded_from_next_pass(self):
        """If fixing type A creates more type A issues, type A is excluded from pass 2."""
        routes = _import_helpers()

        pass_counter = {'n': 0}
        # analyze is called AFTER each correction pass, so index 0 = result after pass 1
        results_per_pass = [
            # after pass 1: bibliography regressed (1→2), font_name fixed,
            # but font_size still pending — so pass 2 must run
            self._make_check_results([
                self._make_issue('bibliography_gost_format', True),
                self._make_issue('bibliography_gost_format', True),  # regression
                self._make_issue('font_size', True),                  # still needs fixing
            ]),
            # after pass 2 (bibliography excluded, font_size fixed): all done
            self._make_check_results([]),
        ]

        call_order = []

        def mock_analyze(path, filename, profile_id):
            call_order.append('analyze')
            idx = min(pass_counter['n'], len(results_per_pass) - 1)
            pass_counter['n'] += 1
            return {'success': True, 'check_results': results_per_pass[idx]}

        def mock_correct(file_path, errors, out_path):
            call_order.append(f'correct:{",".join(routes._issue_type_key(e) for e in errors)}')

        mock_app = MagicMock()
        mock_app.logger = MagicMock()

        with patch('app.api.document_routes.workflow_service') as mock_wf, \
             patch('app.api.document_routes.DocumentCorrector') as MockCorrector, \
             patch('app.api.document_routes.current_app', new=mock_app), \
             patch('app.api.document_routes._load_default_profile_data', return_value={}):

            mock_wf.analyze_document.side_effect = mock_analyze
            mock_instance = MockCorrector.return_value
            mock_instance.correct_document.side_effect = mock_correct

            initial = self._make_check_results([
                self._make_issue('font_name', True),
                self._make_issue('font_size', True),
                self._make_issue('bibliography_gost_format', True),
            ])

            final_results, metrics = routes._force_autofixable_issues_to_zero(
                '/fake/path.docx', 'test.docx', 'bgpu_2023', initial
            )

        # bibliography_gost_format should appear in regressed_types metric
        assert 'bibliography_gost_format' in metrics.get('regressed_types', [])
        # Pass 2 must have run (analyze called twice: once per correction pass)
        assert pass_counter['n'] == 2, (
            f"Expected 2 analyze calls (one per pass), got {pass_counter['n']}. "
            "The no_progress guard may have fired before pass 2 ran."
        )
        # final auto_fixable count should be 0
        assert metrics['remaining_autofixable'] == 0


class TestBibliographyNotAutocorrectable:
    """bibliography_* issue types must NOT be reported as autocorrectable."""

    def _get_corrector_cls(self):
        from app.services.document_corrector import DocumentCorrector
        return DocumentCorrector

    def test_bibliography_gost_format_not_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('bibliography_gost_format') is False

    def test_bibliography_unknown_format_not_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('bibliography_unknown_format') is False

    def test_bibliography_missing_not_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('bibliography_missing') is False

    def test_bibliography_law_format_not_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('bibliography_law_format') is False

    def test_bibliography_web_resource_format_not_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('bibliography_web_resource_format') is False

    def test_bibliography_missing_year_not_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('bibliography_missing_year') is False

    def test_bibliography_2_3_authors_format_not_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('bibliography_2_3_authors_format') is False

    def test_font_name_still_supported(self):
        """Sanity: font_* must still be autocorrectable."""
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('font_name') is True

    def test_line_spacing_still_supported(self):
        DC = self._get_corrector_cls()
        assert DC.is_issue_type_autocorrect_supported('line_spacing') is True


class TestCorrectGostBibliographyNoStyleMutation:
    """_correct_gost_bibliography must not change paragraph style names."""

    def _make_doc_with_bibliography(self):
        from docx import Document
        doc = Document()
        # Add a heading before bibliography
        h = doc.add_paragraph('1 Введение')
        h.style = doc.styles['Heading 1']
        doc.add_paragraph('Some introduction text.')
        # Bibliography heading — use Normal style intentionally
        bib_heading = doc.add_paragraph('СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ')
        bib_heading.style = doc.styles['Normal']
        # Bibliography entries
        doc.add_paragraph('1. Иванов, И.И. Название книги. М., 2020. 200 с.')
        doc.add_paragraph('2. Петров, П.П. Другая книга. СПб., 2021. 150 с.')
        return doc, bib_heading

    def test_does_not_change_heading_style_name(self):
        from app.services.document_corrector import DocumentCorrector
        import json, os

        profile_path = os.path.join(
            os.path.dirname(__file__), '..', 'profiles', 'bgpu_2023.json'
        )
        with open(profile_path, encoding='utf-8') as f:
            profile = json.load(f)

        corrector = DocumentCorrector(profile_data=profile)
        doc, bib_heading = self._make_doc_with_bibliography()

        original_style_name = bib_heading.style.name
        corrector._correct_gost_bibliography(doc)
        assert bib_heading.style.name == original_style_name, (
            f"_correct_gost_bibliography changed bibliography heading style "
            f"from '{original_style_name}' to '{bib_heading.style.name}'"
        )

    def test_does_not_mutate_run_text(self):
        from app.services.document_corrector import DocumentCorrector
        import json, os

        profile_path = os.path.join(
            os.path.dirname(__file__), '..', 'profiles', 'bgpu_2023.json'
        )
        with open(profile_path, encoding='utf-8') as f:
            profile = json.load(f)

        corrector = DocumentCorrector(profile_data=profile)
        doc, _ = self._make_doc_with_bibliography()

        # Collect all run texts before correction
        before = [run.text for para in doc.paragraphs for run in para.runs]
        corrector._correct_gost_bibliography(doc)
        after = [run.text for para in doc.paragraphs for run in para.runs]

        assert before == after, (
            "Run text was mutated by _correct_gost_bibliography. "
            f"Before: {before}\nAfter: {after}"
        )


class TestApplyAutofixRegistryOverrides:
    """_apply_autofix_registry_overrides reclassifies known-exhausted issues."""

    def _routes(self):
        import app.api.document_routes as routes
        return routes

    def _make_issue(self, *, type_='font_name', location='p1', auto_fixable=True):
        return {
            'type': type_,
            'rule_name': type_,
            'location': location,
            'description': f'{type_} issue',
            'auto_fixable': auto_fixable,
            'can_autocorrect': auto_fixable,
        }

    def test_reclassifies_matching_issue(self):
        routes = self._routes()
        issue = self._make_issue()
        sig = routes._build_issue_signature(issue)
        check_results = {'issues': [issue], 'auto_fixable_count': 1, 'total_issues_count': 1}

        registry = {
            'sha256:abc': {
                'signatures': [sig],
                'updated_at': '2026-04-22T00:00:00+00:00',
                'file_hash': 'abc',
                'content_fingerprint': 'fp1',
            }
        }

        with patch('app.api.document_routes.os.path.exists', return_value=True), \
             patch('app.api.document_routes._calculate_file_sha256', return_value='abc'), \
             patch('app.api.document_routes._calculate_docx_content_fingerprint', return_value='fp1'), \
             patch('app.api.document_routes._load_autofix_registry', return_value=registry):
            count = routes._apply_autofix_registry_overrides('/fake/path.docx', check_results)

        assert count == 1
        assert issue['auto_fixable'] is False
        assert issue['can_autocorrect'] is False
        assert issue.get('autocorrect_exhausted') is True

    def test_unmatched_issue_unchanged(self):
        routes = self._routes()
        issue = self._make_issue()
        check_results = {'issues': [issue], 'auto_fixable_count': 1, 'total_issues_count': 1}
        # registry has a different signature
        registry = {
            'sha256:abc': {
                'signatures': ['other_type||p2|other desc'],
                'updated_at': '2026-04-22T00:00:00+00:00',
                'file_hash': 'abc',
                'content_fingerprint': None,
            }
        }

        with patch('app.api.document_routes.os.path.exists', return_value=True), \
             patch('app.api.document_routes._calculate_file_sha256', return_value='abc'), \
             patch('app.api.document_routes._calculate_docx_content_fingerprint', return_value=None), \
             patch('app.api.document_routes._load_autofix_registry', return_value=registry):
            count = routes._apply_autofix_registry_overrides('/fake/path.docx', check_results)

        assert count == 0
        assert issue['auto_fixable'] is True

    def test_empty_registry_returns_zero(self):
        routes = self._routes()
        issue = self._make_issue()
        check_results = {'issues': [issue], 'auto_fixable_count': 1, 'total_issues_count': 1}

        with patch('app.api.document_routes.os.path.exists', return_value=True), \
             patch('app.api.document_routes._calculate_file_sha256', return_value='abc'), \
             patch('app.api.document_routes._calculate_docx_content_fingerprint', return_value=None), \
             patch('app.api.document_routes._load_autofix_registry', return_value={}):
            count = routes._apply_autofix_registry_overrides('/fake/path.docx', check_results)

        assert count == 0

    def test_file_not_exist_returns_zero(self):
        routes = self._routes()
        check_results = {'issues': [self._make_issue()]}

        with patch('app.api.document_routes.os.path.exists', return_value=False):
            count = routes._apply_autofix_registry_overrides('/fake/path.docx', check_results)

        assert count == 0


class TestRegisterExhaustedAutofixIssues:
    """_register_exhausted_autofix_issues saves sha256: and docx: keys."""

    def _routes(self):
        import app.api.document_routes as routes
        return routes

    def test_saves_both_keys(self):
        routes = self._routes()
        issue = {
            'type': 'font_name', 'rule_name': 'font_name',
            'location': 'p1', 'description': 'bad font',
            'auto_fixable': False, 'autocorrect_exhausted': True,
        }
        check_results = {'issues': [issue]}
        saved = {}

        def fake_save(reg):
            saved.update(reg)

        with patch('app.api.document_routes.os.path.exists', return_value=True), \
             patch('app.api.document_routes._calculate_file_sha256', return_value='deadbeef'), \
             patch('app.api.document_routes._calculate_docx_content_fingerprint', return_value='fp42'), \
             patch('app.api.document_routes._load_autofix_registry', return_value={}), \
             patch('app.api.document_routes._save_autofix_registry', side_effect=fake_save):
            routes._register_exhausted_autofix_issues('/fake/file.docx', check_results)

        assert 'sha256:deadbeef' in saved
        assert 'docx:fp42' in saved
        sig = routes._build_issue_signature(issue)
        assert sig in saved['sha256:deadbeef']['signatures']

    def test_no_exhausted_issues_does_not_write(self):
        routes = self._routes()
        issue = {
            'type': 'font_name', 'rule_name': 'font_name',
            'location': 'p1', 'description': 'bad font',
            'auto_fixable': True,
            # autocorrect_exhausted NOT set
        }
        check_results = {'issues': [issue]}
        save_called = []

        with patch('app.api.document_routes.os.path.exists', return_value=True), \
             patch('app.api.document_routes._calculate_file_sha256', return_value='abc'), \
             patch('app.api.document_routes._calculate_docx_content_fingerprint', return_value='fp'), \
             patch('app.api.document_routes._load_autofix_registry', return_value={}), \
             patch('app.api.document_routes._save_autofix_registry', side_effect=lambda r: save_called.append(r)):
            routes._register_exhausted_autofix_issues('/fake/file.docx', check_results)

        assert save_called == [], "Should not write registry when no exhausted issues"

    def test_overrides_existing_entry(self):
        routes = self._routes()
        issue = {
            'type': 'line_spacing', 'rule_name': 'line_spacing',
            'location': 'p2', 'description': 'wrong spacing',
            'auto_fixable': False, 'autocorrect_exhausted': True,
        }
        check_results = {'issues': [issue]}
        old_registry = {
            'sha256:deadbeef': {
                'signatures': ['old_sig'],
                'updated_at': '2025-01-01T00:00:00+00:00',
                'file_hash': 'deadbeef',
                'content_fingerprint': 'fp42',
            }
        }
        saved = {}

        def fake_save(reg):
            saved.update(reg)

        with patch('app.api.document_routes.os.path.exists', return_value=True), \
             patch('app.api.document_routes._calculate_file_sha256', return_value='deadbeef'), \
             patch('app.api.document_routes._calculate_docx_content_fingerprint', return_value='fp42'), \
             patch('app.api.document_routes._load_autofix_registry', return_value=old_registry), \
             patch('app.api.document_routes._save_autofix_registry', side_effect=fake_save):
            routes._register_exhausted_autofix_issues('/fake/file.docx', check_results)

        new_sig = routes._build_issue_signature(issue)
        assert 'old_sig' not in saved['sha256:deadbeef']['signatures']
        assert new_sig in saved['sha256:deadbeef']['signatures']


# ============================================================================
# Tests for _add_table_numbers
# ============================================================================

def _make_docx_with_tables(caption_texts):
    """Return a python-docx Document with alternating caption paragraph + empty table.

    Both paragraph and table XML elements are appended directly to body so that
    the document order is exactly [p_caption, tbl, p_caption, tbl, ...] without
    python-docx's add_paragraph inserting before sectPr at a different position.
    """
    from docx import Document
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    doc = Document()

    for caption in caption_texts:
        # Build paragraph XML directly and append to body
        p_elem = OxmlElement('w:p')
        r_elem = OxmlElement('w:r')
        t_elem = OxmlElement('w:t')
        t_elem.text = caption
        r_elem.append(t_elem)
        p_elem.append(r_elem)
        doc.element.body.append(p_elem)

        # Add a minimal table (1x1)
        tbl = OxmlElement('w:tbl')
        tr = OxmlElement('w:tr')
        tc = OxmlElement('w:tc')
        tc_pr = OxmlElement('w:tcPr')
        tc_w = OxmlElement('w:tcW')
        tc_w.set(qn('w:w'), '0')
        tc_w.set(qn('w:type'), 'auto')
        tc_pr.append(tc_w)
        tc.append(tc_pr)
        inner_p = OxmlElement('w:p')
        tc.append(inner_p)
        tr.append(tc)
        tbl.append(tr)
        doc.element.body.append(tbl)
    return doc


def _import_corrector():
    from app.services.document_corrector import DocumentCorrector
    return DocumentCorrector


class TestAddTableNumbers:
    def _corrector(self):
        cls = _import_corrector()
        return cls.__new__(cls)

    def test_unnumbered_captions_get_sequential_numbers(self):
        doc = _make_docx_with_tables(['Таблица – Первая', 'Таблица – Вторая'])
        c = self._corrector()
        c._add_table_numbers(doc)
        texts = [p.text for p in doc.paragraphs if p.text.strip().lower().startswith('таблица')]
        assert 'Таблица 1 – Первая' in texts
        assert 'Таблица 2 – Вторая' in texts

    def test_already_numbered_captions_are_preserved(self):
        doc = _make_docx_with_tables(['Таблица 3 – Уже пронумерована'])
        c = self._corrector()
        c._add_table_numbers(doc)
        texts = [p.text for p in doc.paragraphs if p.text.strip().lower().startswith('таблица')]
        assert texts[0] == 'Таблица 3 – Уже пронумерована'

    def test_missing_number_continues_after_existing(self):
        doc = _make_docx_with_tables(['Таблица 2 – Пронумерована', 'Таблица – Без номера'])
        c = self._corrector()
        c._add_table_numbers(doc)
        texts = [p.text for p in doc.paragraphs if p.text.strip().lower().startswith('таблица')]
        assert 'Таблица 2 – Пронумерована' in texts
        assert 'Таблица 3 – Без номера' in texts

    def test_no_tables_does_not_crash(self):
        from docx import Document
        doc = Document()
        c = self._corrector()
        c._add_table_numbers(doc)  # should not raise


# ============================================================================
# Tests for _correct_text_accents
# ============================================================================

def _make_para_with_runs(doc, run_specs):
    """
    run_specs: list of (text, bold) tuples.
    Returns added paragraph.
    """
    para = doc.add_paragraph()
    for text, bold in run_specs:
        run = para.add_run(text)
        run.font.bold = bold
    return para


class TestCorrectTextAccents:
    def _corrector(self):
        cls = _import_corrector()
        c = cls.__new__(cls)
        return c

    def test_inconsistent_bold_gets_reset_to_none(self):
        from docx import Document
        doc = Document()
        para = _make_para_with_runs(doc, [('Normal text ', False), ('Bold part', True)])
        c = self._corrector()
        c._correct_text_accents(doc)
        for run in para.runs:
            assert run.font.bold is None

    def test_consistent_bold_unchanged(self):
        from docx import Document
        doc = Document()
        para = _make_para_with_runs(doc, [('All bold ', True), ('also bold', True)])
        c = self._corrector()
        c._correct_text_accents(doc)
        # All runs had the same bold value – the method should not have changed them
        for run in para.runs:
            assert run.font.bold is True

    def test_single_run_paragraph_untouched(self):
        from docx import Document
        doc = Document()
        para = _make_para_with_runs(doc, [('Single run', True)])
        c = self._corrector()
        c._correct_text_accents(doc)
        assert para.runs[0].font.bold is True

    def test_empty_paragraph_skipped(self):
        from docx import Document
        doc = Document()
        doc.add_paragraph('')
        c = self._corrector()
        c._correct_text_accents(doc)  # should not raise
