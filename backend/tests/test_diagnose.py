# backend/tests/test_diagnose.py
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from diagnose import format_issue, format_action, compute_diff


def _make_issue(rule_name, severity, location=None, actual=None, expected=None):
    return {
        'rule_name': rule_name,
        'severity': severity,
        'description': f'{rule_name} problem',
        'location': location or {'paragraph': 3},
        'actual': actual,
        'expected': expected,
        'can_autocorrect': True,
    }


def test_format_issue_critical_shows_severity():
    issue = _make_issue('font_size', 'critical', actual='12pt', expected='14pt')
    result = format_issue(issue)
    assert '[CRITICAL]' in result
    assert 'font_size' in result
    assert '12pt' in result
    assert '14pt' in result


def test_format_issue_no_actual_expected():
    issue = _make_issue('margin_left', 'warning')
    result = format_issue(issue)
    assert '[WARNING]' in result
    assert 'margin_left' in result


def test_format_action_success():
    action = {
        'phase': 'formatting',
        'element_type': 'paragraph',
        'element_index': 3,
        'action_type': 'font_size',
        'old_value': '12pt',
        'new_value': '14pt',
        'description': 'Fixed font size',
        'success': True,
        'error_message': '',
    }
    result = format_action(action)
    assert '✓' in result
    assert 'font_size' in result
    assert '12pt' in result
    assert '14pt' in result


def test_format_action_failure():
    action = {
        'phase': 'formatting',
        'element_type': 'heading',
        'element_index': 7,
        'action_type': 'heading_format',
        'old_value': None,
        'new_value': None,
        'description': 'Fix heading',
        'success': False,
        'error_message': "AttributeError: 'NoneType'",
    }
    result = format_action(action)
    assert '✗' in result
    assert 'heading_format' in result
    assert "AttributeError" in result


def test_compute_diff_counts_fixed():
    pre = [
        _make_issue('font_size', 'critical'),
        _make_issue('margin_left', 'warning'),
        _make_issue('heading_spacing', 'warning'),
    ]
    post = [
        _make_issue('heading_spacing', 'warning'),
    ]
    diff = compute_diff(pre, post)
    assert diff['fixed'] == 2
    assert diff['remaining'] == 1
    assert diff['new_bugs'] == 0


def test_compute_diff_detects_new_bugs():
    pre = [_make_issue('font_size', 'critical')]
    post = [
        _make_issue('font_size', 'critical'),
        _make_issue('new_issue', 'error'),
    ]
    diff = compute_diff(pre, post)
    assert diff['new_bugs'] == 1
    assert diff['fixed'] == 0
    assert diff['remaining'] == 1


def test_format_issue_no_location():
    # Build issues directly so location=None/empty are not overridden by _make_issue
    issue = {
        'rule_name': 'margin_left',
        'severity': 'info',
        'description': 'margin_left problem',
        'location': None,
        'actual': None,
        'expected': None,
        'can_autocorrect': True,
    }
    result = format_issue(issue)
    assert '[INFO]' in result
    assert 'margin_left' in result
    # Should not crash and should not contain '@'
    assert '@' not in result

    issue_empty = dict(issue, location={})
    result_empty = format_issue(issue_empty)
    assert '@' not in result_empty
