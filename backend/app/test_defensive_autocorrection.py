# backend/app/test_defensive_autocorrection.py
import pytest
import sys
import os

# Make sure the backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from unittest.mock import patch, MagicMock


def _import_helpers():
    """Import helpers without triggering Flask app context."""
    import importlib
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
