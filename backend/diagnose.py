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
    loc_str = ', '.join(f'{k}={v}' for k, v in loc.items()) if loc else ''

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
    pre_keys = [i.get('rule_name') for i in pre_issues]
    post_keys = [i.get('rule_name') for i in post_issues]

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
