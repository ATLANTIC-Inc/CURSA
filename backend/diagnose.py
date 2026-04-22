#!/usr/bin/env python3
"""Diagnostic script: runs validation → correction → re-validation on a .docx file."""

from __future__ import annotations

import logging
import os
import shutil
import sys
import tempfile
import traceback
from datetime import datetime
from typing import Any, Dict, List, Tuple

# Allow importing app.* without Flask app context
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

_SEVERITY_ORDER = {'critical': 0, 'error': 1, 'warning': 2, 'info': 3}
_SEVERITY_LABEL = {
    'critical': '[CRITICAL]',
    'error':    '[ERROR]   ',
    'warning':  '[WARNING] ',
    'info':     '[INFO]    ',
}


def format_issue(issue: Dict[str, Any]) -> str:
    """Format a single issue dict into a human-readable line."""
    sev = issue.get('severity', 'info')
    label = _SEVERITY_LABEL.get(sev, f'[{sev.upper()}]')
    rule = issue.get('rule_name', '?')
    desc = issue.get('description', '')
    loc = issue.get('location') or {}
    if isinstance(loc, dict):
        loc_str = ', '.join(f'{k}={v}' for k, v in loc.items()) if loc else ''
    else:
        loc_str = str(loc)

    line = f'  {label} {rule}'
    if loc_str:
        line += f'  @ {loc_str}'
    line += f'\n    {desc}'

    actual = issue.get('actual')
    expected = issue.get('expected')
    if actual is not None or expected is not None:
        line += f'\n    actual: {actual}  |  expected: {expected}'

    return line


def format_action(action: Dict[str, Any]) -> str:
    """Format a single correction action into a human-readable line."""
    success = action.get('success', False)
    marker = '✓' if success else '✗'
    atype = action.get('action_type', '?')
    etype = action.get('element_type', '?')
    idx = action.get('element_index', '?')
    old_val = action.get('old_value')
    new_val = action.get('new_value')

    line = f'  {marker} {atype}  @  {etype}[{idx}]'
    if old_val is not None and new_val is not None:
        line += f'  ({old_val} → {new_val})'
    if not success:
        err = action.get('error_message', '')
        if err:
            line += f'\n      ERROR: {err}'
    return line


def compute_diff(
    pre_issues: List[Dict[str, Any]],
    post_issues: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compare pre/post issue lists and return fixed/remaining/new_bugs counts."""
    pre_keys = [i.get('rule_name') for i in pre_issues if i.get('rule_name') is not None]
    post_keys = [i.get('rule_name') for i in post_issues if i.get('rule_name') is not None]

    pre_counter: Dict[str, int] = {}
    for k in pre_keys:
        pre_counter[k] = pre_counter.get(k, 0) + 1

    post_counter: Dict[str, int] = {}
    for k in post_keys:
        post_counter[k] = post_counter.get(k, 0) + 1

    fixed = 0
    for key, count in pre_counter.items():
        post_count = post_counter.get(key, 0)
        fixed += max(0, count - post_count)

    new_bugs = 0
    for key, count in post_counter.items():
        pre_count = pre_counter.get(key, 0)
        new_bugs += max(0, count - pre_count)

    remaining = 0
    not_fixed = []
    for key, count in pre_counter.items():
        post_count = post_counter.get(key, 0)
        still_present = min(count, post_count)
        remaining += still_present
        for _ in range(still_present):
            not_fixed.append(key)

    return {
        'fixed': fixed,
        'remaining': remaining,
        'new_bugs': new_bugs,
        'not_fixed_rules': not_fixed,
    }


class _ListHandler(logging.Handler):
    """Captures log records into a list."""

    def __init__(self):
        super().__init__()
        self.records: List[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def _collect_all_issues(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Flatten all issues from a ValidationEngine report dict."""
    issues = []
    for sev_list in report.get('issues_by_severity', {}).values():
        issues.extend(sev_list)
    return issues


def run_pipeline(
    docx_path: str,
) -> Tuple[Dict[str, Any], Any, Dict[str, Any], List[str]]:
    """Run validation → correction → re-validation on a copy of the file.

    Returns:
        (pre_report, correction_report, post_report, log_lines)
    """
    from app.services.validation_engine import ValidationEngine
    from app.services.document_corrector import DocumentCorrector

    handler = _ListHandler()
    handler.setLevel(logging.DEBUG)
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.DEBUG)

    try:
        engine = ValidationEngine()
        corrector = DocumentCorrector()

        pre_report = engine.validate_document(docx_path)

        tmpdir = None
        tmp_path = None
        try:
            tmpdir = tempfile.mkdtemp(prefix='diag_')
            tmp_path = os.path.join(tmpdir, os.path.basename(docx_path))
            shutil.copy2(docx_path, tmp_path)

            correction_report = None
            try:
                _corrected_path, correction_report = corrector.correct_document_multipass(
                    tmp_path, out_path=tmp_path
                )
                post_report = engine.validate_document(tmp_path)
            except Exception:
                tb = traceback.format_exc()
                handler.records.append(
                    logging.makeLogRecord({
                        'levelname': 'ERROR',
                        'msg': f'Correction crashed:\n{tb}',
                    })
                )
                post_report = pre_report
        finally:
            if tmpdir:
                shutil.rmtree(tmpdir, ignore_errors=True)

    finally:
        root_logger.removeHandler(handler)

    log_lines = [
        f'[{r.levelname}] {r.getMessage()}'
        for r in handler.records
    ]

    return pre_report, correction_report, post_report, log_lines


def print_report(docx_path: str) -> int:
    """Run pipeline and print formatted report. Returns 0 if no CRITICAL remain, else 1."""
    size_mb = os.path.getsize(docx_path) / (1024 * 1024)
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    print('=' * 70)
    print('=== DIAGNOSTIC REPORT ===')
    print(f'File: {os.path.basename(docx_path)}  |  Size: {size_mb:.2f} MB  |  {now}')
    print('=' * 70)

    pre_report, correction_report, post_report, log_lines = run_pipeline(docx_path)

    pre_summary = pre_report.get('summary', {})
    pre_issues = _collect_all_issues(pre_report)

    print(f'\n=== [1] PRE-CORRECTION VALIDATION ===')
    print(
        f"TOTAL: {pre_summary.get('total_issues', '?')} issues  "
        f"(CRITICAL: {pre_summary.get('critical', 0)} | "
        f"ERROR: {pre_summary.get('errors', 0)} | "
        f"WARNING: {pre_summary.get('warnings', 0)} | "
        f"INFO: {pre_summary.get('info', 0)})"
    )
    sorted_pre = sorted(pre_issues, key=lambda i: _SEVERITY_ORDER.get(i.get('severity', 'info'), 9))
    for issue in sorted_pre:
        print(format_issue(issue))

    print(f'\n=== [2] CORRECTION LOG ===')
    if correction_report is None:
        print('  Correction did not complete (see errors above).')
    else:
        summary = correction_report.get_summary() if hasattr(correction_report, 'get_summary') else {}
        passes = summary.get('passes_completed', '?')
        print(f'Passes completed: {passes}')
        print(
            f"Issues found: {summary.get('total_issues_found', '?')}  |  "
            f"Fixed: {summary.get('total_issues_fixed', '?')}  |  "
            f"Remaining: {summary.get('remaining_issues', '?')}"
        )
        actions = getattr(correction_report, 'actions', [])
        current_phase = None
        for action in actions:
            phase = action.phase.value if hasattr(action.phase, 'value') else str(action.phase)
            if phase != current_phase:
                current_phase = phase
                print(f'\n  -- Phase: {phase} --')
            action_dict = {
                'phase': phase,
                'element_type': action.element_type,
                'element_index': action.element_index,
                'action_type': action.action_type,
                'old_value': action.old_value,
                'new_value': action.new_value,
                'description': action.description,
                'success': action.success,
                'error_message': action.error_message,
            }
            print(format_action(action_dict))

    post_summary = post_report.get('summary', {})
    post_issues = _collect_all_issues(post_report)

    print(f'\n=== [3] POST-CORRECTION VALIDATION ===')
    print(
        f"TOTAL: {post_summary.get('total_issues', '?')} issues  "
        f"(CRITICAL: {post_summary.get('critical', 0)} | "
        f"ERROR: {post_summary.get('errors', 0)} | "
        f"WARNING: {post_summary.get('warnings', 0)} | "
        f"INFO: {post_summary.get('info', 0)})"
    )
    sorted_post = sorted(post_issues, key=lambda i: _SEVERITY_ORDER.get(i.get('severity', 'info'), 9))
    for issue in sorted_post:
        print(format_issue(issue))

    diff = compute_diff(pre_issues, post_issues)
    print(f'\n=== [4] DIFF SUMMARY ===')
    print(f"Fixed:     {diff['fixed']} issues")
    print(f"New bugs:  {diff['new_bugs']} (issues introduced by correction)")
    print(f"Remaining: {diff['remaining']} issues")
    if diff['not_fixed_rules']:
        print('\nNOT FIXED:')
        for rule in sorted(set(diff['not_fixed_rules'])):
            print(f'  - {rule}')

    error_logs = [l for l in log_lines if l.startswith('[ERROR') or l.startswith('[CRITICAL')]
    print(f'\n=== [5] ERRORS FROM LOGS ===')
    if error_logs:
        for line in error_logs:
            print(f'  {line}')
    else:
        print('  (none)')

    print('\n' + '=' * 70)

    return 1 if post_summary.get('critical', 0) > 0 else 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(sys.argv) < 2:
        print('Usage: python diagnose.py <path/to/document.docx> [> dump.txt]')
        sys.exit(2)

    path = sys.argv[1]
    if not os.path.exists(path):
        print(f'ERROR: File not found: {path}')
        sys.exit(2)

    sys.exit(print_report(path))
