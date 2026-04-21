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
