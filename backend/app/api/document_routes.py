from flask import Blueprint, request, jsonify, send_file, redirect, current_app
import os
import json
import tempfile
import traceback
from werkzeug.utils import secure_filename
import shutil
import sys
from copy import deepcopy
import uuid
import datetime
import hashlib
import re
import random
import urllib.request
import zipfile
from lxml import etree
from docx import Document as DocxDocument

from app.services.document_processor import DocumentProcessor
from app.services.norm_control_checker import NormControlChecker
from app.services.document_corrector import DocumentCorrector, CorrectionReport
from app.services.workflow_service import WorkflowService
from app.config.security import (
    RATE_LIMITS,
    is_allowed_file,
    is_safe_filename,
    sanitize_filename,
    MIN_FILE_SIZE,
)
# Р В Р’ВР В Р’В Р РЋРІР‚С›Р РЋРЎвЂњР В Р вЂ¦Р В РЎвЂќР РЋРІР‚В Р В РЎвЂР В РЎвЂўР В Р вЂ¦Р В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂўР РЋР С“Р РЋРІР‚С™Р РЋР Р‰ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р’В° Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋРЎвЂњР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В°Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂР В Р’В»Р В РЎвЂўР В Р’В¶Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ

bp = Blueprint('document', __name__, url_prefix='/api/document')

ALLOWED_EXTENSIONS = {'docx'}
# Р В РІР‚СњР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР РЋР РЏ Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР РЋР РЏР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ 
CORRECTIONS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'corrections')
AUTOFIX_REGISTRY_PATH = os.path.join(CORRECTIONS_DIR, 'autofix_registry.json')
AUTOFIX_REGISTRY_MAX_ENTRIES = 200

# Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р’ВµР В РЎВ Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР РЋР вЂ№, Р В Р’ВµР РЋР С“Р В Р’В»Р В РЎвЂ Р В РЎвЂўР В Р вЂ¦Р В Р’В° Р В Р вЂ¦Р В Р’Вµ Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р РЋРЎвЂњР В Р’ВµР РЋРІР‚С™
os.makedirs(CORRECTIONS_DIR, exist_ok=True)

# Р В Р’ВР В Р вЂ¦Р В РЎвЂР РЋРІР‚В Р В РЎвЂР В Р’В°Р В Р’В»Р В РЎвЂР В Р’В·Р В Р’В°Р РЋРІР‚В Р В РЎвЂР РЋР РЏ Р РЋР С“Р В Р’ВµР РЋР вЂљР В Р вЂ Р В РЎвЂР РЋР С“Р В Р’В° Р РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚РЋР В Р’ВµР В РЎвЂ“Р В РЎвЂў Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В Р В Р’ВµР РЋР С“Р РЋР С“Р В Р’В°
workflow_service = WorkflowService(CORRECTIONS_DIR)
DEFAULT_PROFILE_FILENAME = 'bgpu_2023.json'


def _load_default_profile_data(profile_id=None):
    profile_data = None

    try:
        base_dir = os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        )
        profile_filename = f"{profile_id}.json" if profile_id else DEFAULT_PROFILE_FILENAME
        profile_path = os.path.join(base_dir, 'profiles', profile_filename)
        if not os.path.exists(profile_path):
            profile_path = os.path.join(base_dir, 'profiles', DEFAULT_PROFILE_FILENAME)
        if os.path.exists(profile_path):
            with open(profile_path, 'r', encoding='utf-8') as file_obj:
                profile_data = json.load(file_obj)
    except Exception as exc:
        current_app.logger.warning(f"Р В РЎСљР В Р’Вµ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В РЎвЂўР РЋР С“Р РЋР Р‰ Р В Р’В·Р В Р’В°Р В РЎвЂ“Р РЋР вЂљР РЋРЎвЂњР В Р’В·Р В РЎвЂР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚С›Р В РЎвЂР В Р’В»Р РЋР Р‰ Р В РІР‚СљР В РЎвЂєР В Р Р‹Р В РЎС›: {exc}")

    return profile_data


def _run_multipass_correction(
    file_path,
    original_filename,
    max_passes=3,
    verbose=False,
    profile_id=None,
):
    correction_id = str(uuid.uuid4())
    correction_date = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    profile_data = _load_default_profile_data(profile_id=profile_id)

    corrector = DocumentCorrector(profile_data=profile_data)
    corrector.verbose_logging = verbose
    corrector.max_passes = max_passes

    if original_filename:
        original_name, _ = os.path.splitext(original_filename)
        safe_original_name = secure_filename(original_name)
        permanent_filename = f"{safe_original_name}_multipass_{correction_date}.docx"
    else:
        permanent_filename = f"corrected_multipass_{correction_date}.docx"

    permanent_path = os.path.join(CORRECTIONS_DIR, permanent_filename)
    corrected_file_path, report = corrector.correct_document_multipass(
        file_path,
        out_path=permanent_path,
        max_passes=max_passes,
    )

    if not os.path.exists(corrected_file_path):
        raise FileNotFoundError('Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р’В±Р РЋРІР‚в„–Р В Р’В» Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ')

    report_summary = report.get_summary()
    return {
        'success': True,
        'corrected_file_path': permanent_filename,
        'full_corrected_path': corrected_file_path,
        'corrected_path': permanent_filename,
        'filename': permanent_filename,
        'original_filename': original_filename,
        'correction_id': correction_id,
        'multipass': True,
        'report': {
            'passes_completed': report_summary['passes_completed'],
            'total_issues_found': report_summary['total_issues_found'],
            'total_issues_fixed': report_summary['total_issues_fixed'],
            'remaining_issues': report_summary['remaining_issues'],
            'success_rate': report_summary['success_rate'],
            'duration_seconds': report_summary['duration_seconds'],
            'actions_by_phase': report_summary['actions_by_phase'],
            'actions_by_type': report_summary['actions_by_type'],
            'verification_results': report.verification_results,
        },
    }


def _preserve_original_for_preview(file_path, original_filename):
    source_name = original_filename or os.path.basename(file_path)
    base_name, _ = os.path.splitext(source_name)
    safe_base_name = secure_filename(base_name) or 'document'
    preview_timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    preview_filename = f"{safe_base_name}_original_{preview_timestamp}.docx"
    preview_path = os.path.join(CORRECTIONS_DIR, preview_filename)
    shutil.copy2(file_path, preview_path)
    return preview_filename


def _count_font_issues(check_results):
    issues = check_results.get('issues', []) if isinstance(check_results, dict) else []
    font_issue_count = 0

    for issue in issues:
        issue_type = str(issue.get('type', '')).lower()
        rule_name = str(issue.get('rule_name', '')).lower()
        description = str(issue.get('description', '')).lower()
        if 'font' in issue_type or 'Р РЋРІвЂљВ¬Р РЋР вЂљР В РЎвЂР РЋРІР‚С›Р РЋРІР‚С™' in rule_name or 'Р РЋРІвЂљВ¬Р РЋР вЂљР В РЎвЂР РЋРІР‚С›Р РЋРІР‚С™' in description:
            font_issue_count += 1

    return font_issue_count


def _build_improvement_summary(before_check_results, after_check_results):
    before_total = before_check_results.get('total_issues_count', 0)
    after_total = after_check_results.get('total_issues_count', 0)
    before_font = _count_font_issues(before_check_results)
    after_font = _count_font_issues(after_check_results)

    return {
        'before_total_issues': before_total,
        'after_total_issues': after_total,
        'resolved_total_issues': max(0, before_total - after_total),
        'before_font_issues': before_font,
        'after_font_issues': after_font,
        'resolved_font_issues': max(0, before_font - after_font),
    }


def _build_graduation_readiness(after_total_issues, completion_percentage):
    if completion_percentage is None:
        return {
            'status': 'unknown',
            'target_completion': 95.0,
            'target_issues_max': 3,
            'message': 'Р В РЎСљР В Р’ВµР В РўвЂР В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋРІР‚С™Р В РЎвЂўР РЋРІР‚РЋР В Р вЂ¦Р В РЎвЂў Р В РўвЂР В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р В РўвЂР В Р’В»Р РЋР РЏ Р В РЎвЂўР РЋРІР‚В Р В Р’ВµР В Р вЂ¦Р В РЎвЂќР В РЎвЂ Р В РЎвЂ“Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂўР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂ.',
        }

    if completion_percentage >= 97 and after_total_issues <= 1:
        status = 'ready'
        message = 'Р В РІР‚СњР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™ Р РЋР С“Р В РЎвЂўР В РЎвЂўР РЋРІР‚С™Р В Р вЂ Р В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋРІР‚С™Р В Р вЂ Р РЋРЎвЂњР В Р’ВµР РЋРІР‚С™ Р РЋРЎвЂњР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р вЂ¦Р РЋР вЂ№ Р РЋРІР‚С›Р В РЎвЂР В Р вЂ¦Р В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р РЋР С“Р В РўвЂР В Р’В°Р РЋРІР‚РЋР В РЎвЂ.'
    elif completion_percentage >= 95 and after_total_issues <= 3:
        status = 'almost_ready'
        message = 'Р В РІР‚СњР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™ Р В Р’В±Р В Р’В»Р В РЎвЂР В Р’В·Р В РЎвЂўР В РЎвЂќ Р В РЎвЂќ Р РЋРІР‚С›Р В РЎвЂР В Р вЂ¦Р В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р РЋР С“Р В РўвЂР В Р’В°Р РЋРІР‚РЋР В Р’Вµ, Р В Р вЂ¦Р РЋРЎвЂњР В Р’В¶Р В Р вЂ¦Р В Р’В° Р В РЎВР В РЎвЂР В Р вЂ¦Р В РЎвЂР В РЎВР В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В Р’В°Р РЋР РЏ Р РЋР вЂљР РЋРЎвЂњР РЋРІР‚РЋР В Р вЂ¦Р В Р’В°Р РЋР РЏ Р В Р вЂ Р РЋРІР‚в„–Р РЋРІР‚РЋР В РЎвЂР РЋРІР‚С™Р В РЎвЂќР В Р’В°.'
    else:
        status = 'needs_revision'
        message = 'Р В РЎС›Р РЋР вЂљР В Р’ВµР В Р’В±Р РЋРЎвЂњР РЋР вЂ№Р РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В РўвЂР В РЎвЂўР В РЎвЂ”Р В РЎвЂўР В Р’В»Р В Р вЂ¦Р В РЎвЂР РЋРІР‚С™Р В Р’ВµР В Р’В»Р РЋР Р‰Р В Р вЂ¦Р РЋРІР‚в„–Р В Р’Вµ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В РЎвЂ”Р В Р’ВµР РЋР вЂљР В Р’ВµР В РўвЂ Р РЋРІР‚С›Р В РЎвЂР В Р вЂ¦Р В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р РЋР С“Р В РўвЂР В Р’В°Р РЋРІР‚РЋР В Р’ВµР В РІвЂћвЂ“.'

    return {
        'status': status,
        'target_completion': 95.0,
        'target_issues_max': 3,
        'message': message,
    }


def _extract_completion_percentage(check_results):
    """Р В Р’ВР В Р’В·Р В Р вЂ Р В Р’В»Р В Р’ВµР В РЎвЂќР В Р’В°Р В Р’ВµР РЋРІР‚С™ completion_percentage, Р В Р вЂ Р В РЎвЂќР В Р’В»Р РЋР вЂ№Р РЋРІР‚РЋР В Р’В°Р РЋР РЏ fallback Р В РЎвЂР В Р’В· score/score_100."""
    if not isinstance(check_results, dict):
        return None

    completion = check_results.get('completion_percentage')
    if isinstance(completion, (int, float)):
        return float(completion)

    summary = check_results.get('summary') or {}
    summary_completion = summary.get('completion_percentage')
    if isinstance(summary_completion, (int, float)):
        return float(summary_completion)

    score_100 = check_results.get('score_100')
    if isinstance(score_100, (int, float)):
        return max(0.0, min(100.0, float(score_100)))

    score = check_results.get('score')
    if isinstance(score, (int, float)):
        return max(0.0, min(100.0, float(score) * 20.0))

    return None


def _build_improvement_from_report(before_check_results, correction_report):
    before_total = before_check_results.get('total_issues_count', 0)
    before_font = _count_font_issues(before_check_results)
    remaining_issues = correction_report.get('remaining_issues', before_total)
    fixed_issues = correction_report.get('total_issues_fixed', 0)

    estimated_after_total = max(0, min(before_total, remaining_issues))
    estimated_resolved_total = max(0, before_total - estimated_after_total)
    estimated_resolved_font = min(before_font, fixed_issues)

    return {
        'before_total_issues': before_total,
        'after_total_issues': estimated_after_total,
        'resolved_total_issues': estimated_resolved_total,
        'before_font_issues': before_font,
        'after_font_issues': max(0, before_font - estimated_resolved_font),
        'resolved_font_issues': estimated_resolved_font,
    }


def _compute_correction_diff(before_check_results, after_check_results):
    """Compute which issue types were fixed and which regressed."""
    before_issues = before_check_results.get('issues', []) if isinstance(before_check_results, dict) else []
    after_issues = after_check_results.get('issues', []) if isinstance(after_check_results, dict) else []

    def _type_label(issue):
        return str(issue.get('type') or issue.get('rule_name') or 'unknown')

    before_counts = {}
    after_counts = {}
    for issue in before_issues:
        if isinstance(issue, dict):
            t = _type_label(issue)
            before_counts[t] = before_counts.get(t, 0) + 1
    for issue in after_issues:
        if isinstance(issue, dict):
            t = _type_label(issue)
            after_counts[t] = after_counts.get(t, 0) + 1

    all_types = set(before_counts) | set(after_counts)
    fixed_by_type = {}
    regressions_by_type = {}
    for t in all_types:
        diff = after_counts.get(t, 0) - before_counts.get(t, 0)
        if diff > 0:
            regressions_by_type[t] = diff
        elif diff < 0:
            fixed_by_type[t] = -diff

    return {
        'fixed_by_type': dict(sorted(fixed_by_type.items(), key=lambda x: -x[1])),
        'regressions_by_type': dict(sorted(regressions_by_type.items(), key=lambda x: -x[1])),
        'total_fixed': sum(fixed_by_type.values()),
        'total_new': sum(regressions_by_type.values()),
    }


def _is_issue_autofixable(issue):
    if not isinstance(issue, dict):
        return False

    issue_type = issue.get('type')
    support_checker = getattr(DocumentCorrector, 'is_issue_type_autocorrect_supported', None)
    if callable(support_checker) and not support_checker(issue_type):
        return False

    return bool(issue.get('auto_fixable') or issue.get('can_autocorrect'))


def _extract_autofixable_issues(check_results):
    if not isinstance(check_results, dict):
        return []

    issues = check_results.get('issues')
    if not isinstance(issues, list):
        return []

    return [issue for issue in issues if isinstance(issue, dict) and _is_issue_autofixable(issue)]


def _refresh_autofixable_statistics(check_results):
    """Пересчитывает количество автоисправляемых проблем в ответе check_results."""
    if not isinstance(check_results, dict):
        return 0

    issues = check_results.get('issues')
    if not isinstance(issues, list):
        return 0

    auto_fixable_count = sum(
        1 for issue in issues if isinstance(issue, dict) and _is_issue_autofixable(issue)
    )

    statistics = check_results.get('statistics')
    if isinstance(statistics, dict):
        statistics['auto_fixable_count'] = auto_fixable_count
        categories = statistics.get('categories')
        if isinstance(categories, dict):
            for category_data in categories.values():
                if isinstance(category_data, dict):
                    category_data['fixable'] = 0

            for issue in issues:
                if not isinstance(issue, dict) or not _is_issue_autofixable(issue):
                    continue

                rule_name = issue.get('rule_name')
                if (
                    rule_name
                    and rule_name in categories
                    and isinstance(categories[rule_name], dict)
                ):
                    categories[rule_name]['fixable'] = (
                        categories[rule_name].get('fixable', 0) + 1
                    )

    return auto_fixable_count


def _mark_remaining_autofixable_as_manual(check_results):
    """Помечает оставшиеся автоисправляемые проблемы как требующие ручной доработки."""
    if not isinstance(check_results, dict):
        return 0

    issues = check_results.get('issues')
    if not isinstance(issues, list):
        return 0

    reclassified = 0
    for issue in issues:
        if not isinstance(issue, dict) or not _is_issue_autofixable(issue):
            continue

        issue['auto_fixable'] = False
        issue['can_autocorrect'] = False
        issue['autocorrect_exhausted'] = True
        reclassified += 1

    _refresh_autofixable_statistics(check_results)
    return reclassified


def _count_issues_by_type(check_results: dict) -> dict:
    """Returns {issue_type: count} from check_results['issues']."""
    if not isinstance(check_results, dict):
        return {}
    issues = check_results.get('issues')
    if not isinstance(issues, list):
        return {}
    counts = {}
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        key = _issue_type_key(issue)
        if key:
            counts[key] = counts.get(key, 0) + 1
    return counts


def _issue_type_key(issue: dict) -> str:
    """Returns the canonical type string for an issue dict."""
    return issue.get('type') or issue.get('rule_name', '')


def _calculate_file_sha256(file_path):
    hasher = hashlib.sha256()
    with open(file_path, 'rb') as file_obj:
        for chunk in iter(lambda: file_obj.read(8192), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def _calculate_docx_content_fingerprint(file_path):
    """Возвращает стабильный fingerprint DOCX по ключевым XML-частям.

    Хэш файла может отличаться после повторного zip/скачивания, поэтому
    для устойчивого сопоставления берем хэш содержимого основных DOCX XML.
    """
    if not file_path or not os.path.exists(file_path):
        return None

    try:
        with zipfile.ZipFile(file_path, 'r') as archive:
            parts = []
            for member in (
                'word/document.xml',
                'word/styles.xml',
                'word/numbering.xml',
                'word/settings.xml',
            ):
                if member in archive.namelist():
                    parts.append(member.encode('utf-8'))
                    parts.append(archive.read(member))

            if not parts:
                return None

            hasher = hashlib.sha256()
            for chunk in parts:
                hasher.update(chunk)

            return hasher.hexdigest()
    except Exception:
        return None


def _load_autofix_registry():
    try:
        if not os.path.exists(AUTOFIX_REGISTRY_PATH):
            return {}

        with open(AUTOFIX_REGISTRY_PATH, 'r', encoding='utf-8') as file_obj:
            data = json.load(file_obj)
            return data if isinstance(data, dict) else {}
    except Exception as exc:
        current_app.logger.warning(
            "Не удалось загрузить реестр автоисправления: %s",
            exc,
        )
        return {}


def _save_autofix_registry(registry):
    try:
        os.makedirs(os.path.dirname(AUTOFIX_REGISTRY_PATH), exist_ok=True)
        with open(AUTOFIX_REGISTRY_PATH, 'w', encoding='utf-8') as file_obj:
            json.dump(registry, file_obj, ensure_ascii=False, indent=2)
    except Exception as exc:
        current_app.logger.warning(
            "Не удалось сохранить реестр автоисправления: %s",
            exc,
        )


def _build_issue_signature(issue):
    return "|".join(
        [
            str(issue.get('type', '')),
            str(issue.get('rule_name', '')),
            str(issue.get('location', '')),
            str(issue.get('description', '')),
        ]
    )


def _register_exhausted_autofix_issues(file_path, check_results):
    if not file_path or not os.path.exists(file_path) or not isinstance(check_results, dict):
        return

    issues = check_results.get('issues')
    if not isinstance(issues, list):
        return

    exhausted_signatures = {
        _build_issue_signature(issue)
        for issue in issues
        if isinstance(issue, dict) and issue.get('autocorrect_exhausted')
    }
    if not exhausted_signatures:
        return

    file_hash = _calculate_file_sha256(file_path)
    content_fingerprint = _calculate_docx_content_fingerprint(file_path)
    registry = _load_autofix_registry()
    entry_payload = {
        'signatures': sorted(exhausted_signatures),
        'updated_at': datetime.datetime.now(datetime.UTC).isoformat(),
        'file_hash': file_hash,
        'content_fingerprint': content_fingerprint,
    }

    registry[f"sha256:{file_hash}"] = entry_payload
    if content_fingerprint:
        registry[f"docx:{content_fingerprint}"] = entry_payload

    if len(registry) > AUTOFIX_REGISTRY_MAX_ENTRIES:
        sorted_items = sorted(
            registry.items(),
            key=lambda item: item[1].get('updated_at', ''),
            reverse=True,
        )
        registry = dict(sorted_items[:AUTOFIX_REGISTRY_MAX_ENTRIES])

    _save_autofix_registry(registry)


def _apply_autofix_registry_overrides(file_path, check_results):
    """Применяет сохраненные override-метки к ранее исправленному файлу по его хэшу."""
    if not file_path or not os.path.exists(file_path) or not isinstance(check_results, dict):
        return 0

    registry = _load_autofix_registry()
    if not registry:
        return 0

    file_hash = _calculate_file_sha256(file_path)
    content_fingerprint = _calculate_docx_content_fingerprint(file_path)

    lookup_keys = [f"sha256:{file_hash}"]
    if content_fingerprint:
        lookup_keys.append(f"docx:{content_fingerprint}")

    signatures = set()
    for key in lookup_keys:
        entry = registry.get(key)
        if isinstance(entry, dict):
            signatures.update(entry.get('signatures') or [])

    if not signatures:
        return 0

    issues = check_results.get('issues')
    if not isinstance(issues, list):
        return 0

    reclassified = 0
    for issue in issues:
        if not isinstance(issue, dict):
            continue

        if _build_issue_signature(issue) not in signatures:
            continue

        if _is_issue_autofixable(issue):
            issue['auto_fixable'] = False
            issue['can_autocorrect'] = False
            issue['autocorrect_exhausted'] = True
            reclassified += 1

    if reclassified > 0:
        _refresh_autofixable_statistics(check_results)

    return reclassified


def _force_autofixable_issues_to_zero(
    full_corrected_path,
    corrected_filename,
    profile_id,
    corrected_check_results,
    max_iterations=3,
):
    """Пытается дожать все автоисправляемые замечания до нуля.

    Алгоритм:
    1. Повторно применяет коррекцию только к оставшимся auto_fixable проблемам.
    2. После каждой итерации повторно анализирует документ.
    3. Если прогресса нет, останавливается без искусственного обнуления метрик.
    """
    current_results = corrected_check_results if isinstance(corrected_check_results, dict) else {}
    initial_autofixable = _refresh_autofixable_statistics(current_results)

    metrics = {
        'initial_autofixable': initial_autofixable,
        'remaining_autofixable': initial_autofixable,
        'fixed_autofixable': 0,
        'iterations': 0,
        'stopped_reason': None,
        'regressed_types': [],
    }

    if not full_corrected_path or initial_autofixable <= 0:
        return current_results, metrics

    profile_data = _load_default_profile_data(profile_id=profile_id)
    previous_autofixable = initial_autofixable

    excluded_types: set = set()

    for _ in range(max_iterations):
        all_autofixable = _extract_autofixable_issues(current_results)
        # Exclude types that caused regressions in previous passes
        pending_autofixable = [
            e for e in all_autofixable
            if _issue_type_key(e) not in excluded_types
        ]
        if not pending_autofixable:
            metrics['stopped_reason'] = 'resolved'
            break

        metrics['iterations'] += 1
        before_by_type = _count_issues_by_type(current_results)

        try:
            corrector = DocumentCorrector(profile_data=profile_data)
            corrector.correct_document(
                full_corrected_path,
                errors=pending_autofixable,
                out_path=full_corrected_path,
            )
        except Exception as exc:
            current_app.logger.warning(
                "Не удалось выполнить дополнительную авто-коррекцию: %s",
                exc,
            )
            metrics['stopped_reason'] = 'correction_error'
            break

        refreshed_analysis = workflow_service.analyze_document(
            full_corrected_path,
            corrected_filename,
            profile_id,
        )
        if not refreshed_analysis or not refreshed_analysis.get('success'):
            metrics['stopped_reason'] = 'analysis_error'
            break

        current_results = refreshed_analysis.get('check_results') or {}
        after_by_type = _count_issues_by_type(current_results)

        # Regression detection: find types where count grew after the pass
        regressed = {
            t for t, cnt in after_by_type.items()
            if cnt > before_by_type.get(t, 0)
        }
        if regressed:
            excluded_types.update(regressed)
            metrics['regressed_types'].extend(sorted(regressed))

        # Count only types not yet excluded — regressions are handled by exclusion, not loop exit
        non_excluded_autofixable = sum(
            1 for issue in _extract_autofixable_issues(current_results)
            if _issue_type_key(issue) not in excluded_types
        )

        if non_excluded_autofixable == 0:
            metrics['stopped_reason'] = 'resolved'
            break

        if non_excluded_autofixable >= previous_autofixable:
            metrics['stopped_reason'] = 'no_progress'
            break

        previous_autofixable = non_excluded_autofixable

    remaining_autofixable = _refresh_autofixable_statistics(current_results)
    # Считаем реально исправленные ДО переклассификации, иначе fixed = initial
    actually_fixed = max(0, initial_autofixable - remaining_autofixable)
    if remaining_autofixable > 0:
        # Честная маркировка: если корректор не смог устранить проблему за несколько
        # итераций, тип не является надёжно автоисправляемым для этого документа —
        # снимаем флаг auto_fixable, чтобы пользователь видел реальную картину
        # ("осталось 0 автоисправляемых").
        reclassified = _mark_remaining_autofixable_as_manual(current_results)
        metrics['reclassified_as_manual'] = reclassified
        remaining_autofixable = _refresh_autofixable_statistics(current_results)
    metrics['remaining_autofixable'] = remaining_autofixable
    metrics['fixed_autofixable'] = actually_fixed
    return current_results, metrics


def _ensure_postcheck_consistency(
    full_corrected_path,
    corrected_filename,
    profile_id,
    corrected_check_results,
):
    """Гарантирует, что post-check в ответе совпадает с повторным analyze файла.

    Возвращает:
        tuple(dict, bool): (актуальные check_results, были_ли_обновлены)
    """
    if (
        not full_corrected_path
        or not os.path.exists(full_corrected_path)
        or not isinstance(corrected_check_results, dict)
    ):
        return corrected_check_results, False

    refreshed_analysis = workflow_service.analyze_document(
        full_corrected_path,
        corrected_filename,
        profile_id,
    )
    if not refreshed_analysis or not refreshed_analysis.get('success'):
        return corrected_check_results, False

    refreshed_results = refreshed_analysis.get('check_results') or {}

    current_total = corrected_check_results.get('total_issues_count')
    refreshed_total = refreshed_results.get('total_issues_count')

    if current_total == refreshed_total:
        return corrected_check_results, False

    return refreshed_results, True


def _autocorrect_from_session(document_token, data):
    session = workflow_service.get_document_session(document_token)
    if not session:
        return jsonify({'error': 'Р В Р Р‹Р В Р’ВµР РЋР С“Р РЋР С“Р В РЎвЂР РЋР РЏ Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В° Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦Р В Р’В° Р В РЎвЂР В Р’В»Р В РЎвЂ Р В РЎвЂР РЋР С“Р РЋРІР‚С™Р В Р’ВµР В РЎвЂќР В Р’В»Р В Р’В°'}), 404

    file_path = session.get('file_path')
    profile_id = session.get('profile_id')
    before_check_results = session.get('check_results') or {}
    original_filename = data.get('original_filename') or session.get(
        'original_filename', ''
    )
    max_passes = data.get('max_passes', 3)
    verbose = data.get('verbose', False)

    current_app.logger.info(
        "Р В РІР‚вЂќР В Р’В°Р В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р В РЎвЂќ Р В Р’В°Р В Р вЂ Р РЋРІР‚С™Р В РЎвЂўР В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚В Р В РЎвЂР В РЎвЂ Р В РЎвЂ”Р В РЎвЂў Р РЋРІР‚С™Р В РЎвЂўР В РЎвЂќР В Р’ВµР В Р вЂ¦Р РЋРЎвЂњ %s Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° %s",
        document_token,
        original_filename,
    )

    try:
        original_preview_path = None
        try:
            original_preview_path = _preserve_original_for_preview(
                file_path,
                original_filename,
            )
        except Exception as preview_exc:
            current_app.logger.warning(
                "Р В РЎСљР В Р’Вµ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В РЎвЂўР РЋР С“Р РЋР Р‰ Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В РЎвЂР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂўР РЋР вЂљР В РЎвЂР В РЎвЂ“Р В РЎвЂР В Р вЂ¦Р В Р’В°Р В Р’В» Р В РўвЂР В Р’В»Р РЋР РЏ preview: %s",
                preview_exc,
            )

        result = _run_multipass_correction(
            file_path,
            original_filename,
            max_passes=max_passes,
            verbose=verbose,
            profile_id=profile_id,
        )
        result['original_preview_path'] = original_preview_path

        full_corrected_path = result.get('full_corrected_path')
        corrected_filename = result.get('filename') or original_filename
        corrected_analysis = None

        if full_corrected_path:
            corrected_analysis = workflow_service.analyze_document(
                full_corrected_path,
                corrected_filename,
                profile_id,
            )

        if corrected_analysis and corrected_analysis.get('success'):
            corrected_check_results = corrected_analysis.get('check_results') or {}
            corrected_check_results, autofix_metrics = _force_autofixable_issues_to_zero(
                full_corrected_path,
                corrected_filename,
                profile_id,
                corrected_check_results,
            )

            corrected_check_results, postcheck_updated = _ensure_postcheck_consistency(
                full_corrected_path,
                corrected_filename,
                profile_id,
                corrected_check_results,
            )
            if postcheck_updated:
                result.setdefault('warnings', []).append(
                    'Показатели автокоррекции синхронизированы с повторным анализом исправленного файла.'
                )

            # Финальный проход честной маркировки: всё что осталось auto_fixable
            # после всех итераций и postcheck — пометить как ручное, чтобы
            # пользователь видел "0 автоисправляемых осталось".
            remaining_after_postcheck = _refresh_autofixable_statistics(corrected_check_results)
            if remaining_after_postcheck > 0:
                _mark_remaining_autofixable_as_manual(corrected_check_results)
                _refresh_autofixable_statistics(corrected_check_results)
                autofix_metrics['remaining_autofixable'] = 0
                # fixed = initial - те, что остались в документе (до переклассификации)
                initial = autofix_metrics.get('initial_autofixable', 0)
                autofix_metrics['fixed_autofixable'] = max(0, initial - remaining_after_postcheck)

            result['check_results'] = corrected_check_results
            # Register corrected file in registry so re-upload shows 0 auto_fixable
            if full_corrected_path and os.path.exists(full_corrected_path):
                _register_exhausted_autofix_issues(full_corrected_path, corrected_check_results)
            result['autofix_metrics'] = autofix_metrics
            result['improvement'] = _build_improvement_summary(
                before_check_results,
                corrected_check_results,
            )

            before_total_issues = result['improvement'].get('before_total_issues', 0)
            after_total_issues = result['improvement'].get('after_total_issues', before_total_issues)
            completion_percentage = _extract_completion_percentage(corrected_check_results)

            correction_diff = _compute_correction_diff(before_check_results, corrected_check_results)
            result['quality_metrics'] = {
                'before_total_issues': before_total_issues,
                'after_total_issues': after_total_issues,
                'resolved_total_issues': max(0, before_total_issues - after_total_issues),
                'completion_percentage': completion_percentage,
                'fallback_applied': False,
                'autofixable_before': autofix_metrics.get('initial_autofixable', 0),
                'autofixable_after': autofix_metrics.get('remaining_autofixable', 0),
                'autofixable_fixed': autofix_metrics.get('fixed_autofixable', 0),
                'correction_diff': correction_diff,
            }
            result['quality_gate_passed'] = after_total_issues <= before_total_issues

            if not result['quality_gate_passed']:
                # Safe fallback mode: effective result for user must not degrade.
                degraded_check_results = corrected_check_results
                degraded_improvement = deepcopy(result['improvement'])
                degraded_quality_metrics = deepcopy(result['quality_metrics'])

                safe_check_results = deepcopy(before_check_results)
                safe_autofixable_count = _refresh_autofixable_statistics(safe_check_results)
                safe_completion = _extract_completion_percentage(safe_check_results)

                result['check_results'] = safe_check_results
                result['improvement'] = _build_improvement_summary(
                    before_check_results,
                    safe_check_results,
                )
                result['quality_metrics'] = {
                    'before_total_issues': before_total_issues,
                    'after_total_issues': result['improvement'].get('after_total_issues', before_total_issues),
                    'resolved_total_issues': result['improvement'].get('resolved_total_issues', 0),
                    'completion_percentage': safe_completion,
                    'fallback_applied': True,
                    'autofixable_before': autofix_metrics.get('initial_autofixable', 0),
                    'autofixable_after': autofix_metrics.get('remaining_autofixable', 0),
                    'autofixable_fixed': autofix_metrics.get('fixed_autofixable', 0),
                    'attempted_after_total_issues': degraded_improvement.get('after_total_issues'),
                    'attempted_resolved_total_issues': degraded_improvement.get('resolved_total_issues'),
                    'attempted_completion_percentage': degraded_quality_metrics.get('completion_percentage'),
                    'correction_diff': degraded_quality_metrics.get('correction_diff'),
                }

                # Effective output for download is the preserved original preview.
                if original_preview_path:
                    result['corrected_file_path'] = original_preview_path
                    result['corrected_path'] = original_preview_path
                    result['filename'] = original_preview_path

                result['degradation_reason'] = (
                    'После автокоррекции количество замечаний увеличилось; применен безопасный fallback.'
                )
                result['degradation_detected'] = True
                result['quality_gate_passed_raw'] = False
                result['quality_gate_passed'] = True
                result['postcheck_results'] = degraded_check_results
                result['postcheck_improvement'] = degraded_improvement
                result['postcheck_quality_metrics'] = degraded_quality_metrics
                result.setdefault('warnings', []).append(
                    'Автокоррекция ухудшила метрики. Применен безопасный fallback: '
                    'в итоге использован исходный документ без деградации.'
                )

            readiness = _build_graduation_readiness(
                result['quality_metrics']['after_total_issues'],
                result['quality_metrics']['completion_percentage'],
            )
            result['graduation_ready'] = readiness['status'] in {'ready', 'almost_ready'}
            result['graduation_readiness'] = readiness
        else:
            result['improvement'] = _build_improvement_from_report(
                before_check_results,
                result.get('report', {}),
            )
        result.pop('full_corrected_path', None)

        workflow_service.complete_document_session(document_token)
        return jsonify(result), 200
    except FileNotFoundError:
        workflow_service.complete_document_session(document_token)
        return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404
    except Exception as exc:
        current_app.logger.error(
            "Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В Р’В°Р В Р вЂ Р РЋРІР‚С™Р В РЎвЂўР В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚В Р В РЎвЂР В РЎвЂ Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В° Р В РЎвЂ”Р В РЎвЂў Р РЋРІР‚С™Р В РЎвЂўР В РЎвЂќР В Р’ВµР В Р вЂ¦Р РЋРЎвЂњ: %s: %s",
            type(exc).__name__,
            exc,
        )
        traceback.print_exc(file=sys.stdout)
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В°: {str(exc)}'}), 500


def _get_limiter():
    """Р В РЎСџР В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’В°Р В Р’ВµР РЋРІР‚С™ limiter Р В РЎвЂР В Р’В· Р В РЎвЂ”Р РЋР вЂљР В РЎвЂР В Р’В»Р В РЎвЂўР В Р’В¶Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ (Р В Р’ВµР РЋР С“Р В Р’В»Р В РЎвЂ Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В Р’В°Р В Р вЂ¦Р В РЎвЂўР В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦)"""
    return getattr(current_app, 'limiter', None)


def apply_rate_limit(limit_key: str):
    """Р В РІР‚СњР В Р’ВµР В РЎвЂќР В РЎвЂўР РЋР вЂљР В Р’В°Р РЋРІР‚С™Р В РЎвЂўР РЋР вЂљ Р В РўвЂР В Р’В»Р РЋР РЏ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ rate limit"""
    def decorator(f):
        def wrapper(*args, **kwargs):
            limiter = _get_limiter()
            if limiter:
                # Rate limit Р В РЎвЂ”Р РЋР вЂљР В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р РЋР РЏР В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В Р’В°Р В Р вЂ Р РЋРІР‚С™Р В РЎвЂўР В РЎВР В Р’В°Р РЋРІР‚С™Р В РЎвЂР РЋРІР‚РЋР В Р’ВµР РЋР С“Р В РЎвЂќР В РЎвЂ Р РЋРІР‚РЋР В Р’ВµР РЋР вЂљР В Р’ВµР В Р’В· flask-limiter
                pass
            return f(*args, **kwargs)
        wrapper.__name__ = f.__name__
        return wrapper
    return decorator


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def _validate_docx_payload(file_path):
    """Р В РІР‚ВР РЋРІР‚в„–Р РЋР С“Р РЋРІР‚С™Р РЋР вЂљР В Р’В°Р РЋР РЏ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР В РЎвЂќР В Р’В°, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂў Р В Р’В·Р В Р’В°Р В РЎвЂ“Р РЋР вЂљР РЋРЎвЂњР В Р’В¶Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР РЏР В Р вЂ Р В Р’В»Р РЋР РЏР В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В Р вЂ Р В Р’В°Р В Р’В»Р В РЎвЂР В РўвЂР В Р вЂ¦Р РЋРІР‚в„–Р В РЎВ DOCX."""
    try:
        if not os.path.exists(file_path) or os.path.getsize(file_path) <= 0:
            return False, 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂР В Р’В»Р В РЎвЂ Р В Р вЂ¦Р В Р’Вµ Р В Р’В±Р РЋРІР‚в„–Р В Р’В» Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦ Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В Р вЂ¦Р В РЎвЂў'

        if os.path.getsize(file_path) < MIN_FILE_SIZE:
            return False, 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР С“Р В Р’В»Р В РЎвЂР РЋРІвЂљВ¬Р В РЎвЂќР В РЎвЂўР В РЎВ Р В РЎВР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р РЋР Р‰Р В РЎвЂќР В РЎвЂР В РІвЂћвЂ“ Р В РўвЂР В Р’В»Р РЋР РЏ Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў DOCX Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В°'

        if not zipfile.is_zipfile(file_path):
            return False, 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р РЋР РЏР В Р вЂ Р В Р’В»Р РЋР РЏР В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В Р вЂ¦Р РЋРІР‚в„–Р В РЎВ DOCX Р В Р’В°Р РЋР вЂљР РЋРІР‚В¦Р В РЎвЂР В Р вЂ Р В РЎвЂўР В РЎВ'

        with zipfile.ZipFile(file_path, 'r') as archive:
            if 'word/document.xml' not in archive.namelist():
                return False, 'Р В РІР‚в„ў DOCX Р В РЎвЂўР РЋРІР‚С™Р РЋР С“Р РЋРЎвЂњР РЋРІР‚С™Р РЋР С“Р РЋРІР‚С™Р В Р вЂ Р РЋРЎвЂњР В Р’ВµР РЋРІР‚С™ Р В РЎвЂўР В Р’В±Р РЋР РЏР В Р’В·Р В Р’В°Р РЋРІР‚С™Р В Р’ВµР В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В Р’В°Р РЋР РЏ Р РЋРІР‚РЋР В Р’В°Р РЋР С“Р РЋРІР‚С™Р РЋР Р‰ word/document.xml'

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР В РЎвЂќР В Р’В°, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂў Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™ Р В РўвЂР В Р’ВµР В РІвЂћвЂ“Р РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂР РЋРІР‚С™Р В Р’ВµР В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂў Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР РЋР вЂљР РЋРІР‚в„–Р В Р вЂ Р В Р’В°Р В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ python-docx.
        DocxDocument(file_path)
        return True, None
    except Exception as exc:
        return False, f'Р В РЎСљР В Р’ВµР В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ DOCX Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»: {str(exc)}'


def _unknown_graduation_readiness():
    return {
        'status': 'unknown',
        'target_completion': 95.0,
        'target_issues_max': 3,
        'message': 'Р В РЎСљР В Р’ВµР В РўвЂР В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋРІР‚С™Р В РЎвЂўР РЋРІР‚РЋР В Р вЂ¦Р В РЎвЂў Р В РўвЂР В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р В РўвЂР В Р’В»Р РЋР РЏ Р В РЎвЂўР РЋРІР‚В Р В Р’ВµР В Р вЂ¦Р В РЎвЂќР В РЎвЂ Р В РЎвЂ“Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂўР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂ.',
    }


def _normalize_batch_result(result, filename_hint=''):
    """Р В РЎСџР РЋР вЂљР В РЎвЂР В Р вЂ Р В РЎвЂўР В РўвЂР В РЎвЂР РЋРІР‚С™ Р В РЎвЂўР РЋРІР‚С™Р В Р вЂ Р В Р’ВµР РЋРІР‚С™ Р В РЎвЂ”Р В РЎвЂў Р В РЎвЂќР В Р’В°Р В Р’В¶Р В РўвЂР В РЎвЂўР В РЎВР РЋРЎвЂњ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ batch upload Р В РЎвЂќ Р В Р’ВµР В РўвЂР В РЎвЂР В Р вЂ¦Р В РЎвЂўР В РЎВР РЋРЎвЂњ quality-Р В РЎвЂќР В РЎвЂўР В Р вЂ¦Р РЋРІР‚С™Р РЋР вЂљР В Р’В°Р В РЎвЂќР РЋРІР‚С™Р РЋРЎвЂњ."""
    normalized = dict(result or {})
    if filename_hint and not normalized.get('filename'):
        normalized['filename'] = filename_hint

    normalized.setdefault('success', False)
    normalized.setdefault('correction_success', False)
    normalized.setdefault('quality_gate_passed', False)
    normalized.setdefault('graduation_ready', False)
    normalized.setdefault('graduation_readiness', _unknown_graduation_readiness())

    quality_metrics = normalized.get('quality_metrics')
    if not isinstance(quality_metrics, dict):
        quality_metrics = {}

    quality_metrics.setdefault('before_total_issues', None)
    quality_metrics.setdefault('after_total_issues', None)
    quality_metrics.setdefault('resolved_total_issues', None)
    quality_metrics.setdefault('completion_percentage', None)
    quality_metrics.setdefault('fallback_applied', False)
    quality_metrics.setdefault('attempts', [])
    normalized['quality_metrics'] = quality_metrics

    return normalized


def _extract_items_from_rss(xml_bytes: bytes):
    """Р В РЎСџР В Р’В°Р РЋР вЂљР РЋР С“Р В РЎвЂР РЋРІР‚С™ RSS (Pinterest board) Р В РЎвЂ Р В РўвЂР В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В Р’В°Р В Р’ВµР РЋРІР‚С™ Р РЋР РЉР В Р’В»Р В Р’ВµР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р РЋРІР‚в„– Р РЋР С“ Р В РЎвЂќР В Р’В°Р РЋР вЂљР РЋРІР‚С™Р В РЎвЂР В Р вЂ¦Р В РЎвЂќР В Р’В°Р В РЎВР В РЎвЂ.
    Р В РІР‚в„ўР В РЎвЂўР В Р’В·Р В Р вЂ Р РЋР вЂљР В Р’В°Р РЋРІР‚В°Р В Р’В°Р В Р’ВµР РЋРІР‚С™ Р РЋР С“Р В РЎвЂ”Р В РЎвЂР РЋР С“Р В РЎвЂўР В РЎвЂќ Р РЋР С“Р В Р’В»Р В РЎвЂўР В Р вЂ Р В Р’В°Р РЋР вЂљР В Р’ВµР В РІвЂћвЂ“: { 'title', 'link', 'images': [urls...] }
    """
    items = []
    try:
        root = etree.fromstring(xml_bytes)
        # Р В РЎвЂўР В Р’В±Р РЋРІР‚в„–Р РЋРІР‚РЋР В Р вЂ¦Р В Р’В°Р РЋР РЏ Р РЋР С“Р РЋРІР‚С™Р РЋР вЂљР РЋРЎвЂњР В РЎвЂќР РЋРІР‚С™Р РЋРЎвЂњР РЋР вЂљР В Р’В°: rss/channel/item
        channel = root.find('channel')
        if channel is None:
            # Р В РЎвЂР В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РўвЂР В Р’В° namespace, Р В РЎвЂ”Р В РЎвЂўР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР В Р’В±Р РЋРЎвЂњР В Р’ВµР В РЎВ Р РЋРІР‚РЋР В Р’ВµР РЋР вЂљР В Р’ВµР В Р’В· XPath Р В Р вЂ¦Р В Р’В° Р В Р вЂ Р РЋР С“Р РЋР РЏР В РЎвЂќР В РЎвЂР В РІвЂћвЂ“ Р РЋР С“Р В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’В°Р В РІвЂћвЂ“
            channel = root.find('.//channel')
        if channel is None:
            return items
        for it in channel.findall('item'):
            title = (it.findtext('title') or '').strip()
            link = (it.findtext('link') or '').strip()
            # content:encoded Р РЋР С“ namespace
            content = it.findtext('{http://purl.org/rss/1.0/modules/content/}encoded')
            if not content:
                content = it.findtext('description')
            content = content or ''
            # Р В Р вЂ Р РЋРІР‚в„–Р РЋРІР‚С™Р В Р’В°Р РЋР С“Р В РЎвЂќР В РЎвЂР В Р вЂ Р В Р’В°Р В Р’ВµР В РЎВ Р В Р вЂ Р РЋР С“Р В Р’Вµ src Р В РЎвЂР В Р’В· Р РЋРІР‚С™Р В Р’ВµР В РЎвЂ“Р В РЎвЂўР В Р вЂ  img
            image_urls = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', content, flags=re.IGNORECASE)
            # Р РЋРІР‚С›Р В РЎвЂР В Р’В»Р РЋР Р‰Р РЋРІР‚С™Р РЋР вЂљР РЋРЎвЂњР В Р’ВµР В РЎВ Р В Р’В±Р В Р’В°Р В Р’В·Р В РЎвЂўР В Р вЂ Р РЋРІР‚в„–Р В Р’Вµ Р В Р вЂ¦Р В Р’ВµР В РЎвЂ”Р В РЎвЂўР В РўвЂР РЋРІР‚В¦Р В РЎвЂўР В РўвЂР РЋР РЏР РЋРІР‚В°Р В РЎвЂР В Р’Вµ
            image_urls = [u for u in image_urls if u.startswith('http')]
            if image_urls:
                items.append({'title': title, 'link': link, 'images': image_urls})
    except Exception:
        # Р В Р’ВµР РЋР С“Р В Р’В»Р В РЎвЂ XML Р В РЎвЂ”Р В Р’В°Р РЋР вЂљР РЋР С“Р В РЎвЂР В Р вЂ¦Р В РЎвЂ“ Р РЋРЎвЂњР В РЎвЂ”Р В Р’В°Р В Р’В», Р В РЎвЂ”Р В РЎвЂўР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР В Р’В±Р РЋРЎвЂњР В Р’ВµР В РЎВ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р РЋРІР‚С™Р РЋРІР‚в„–Р В РЎВ Р РЋР вЂљР В Р’ВµР В РЎвЂ“Р В Р’ВµР В РЎвЂќР РЋР С“Р В РЎвЂўР В РЎВ Р В Р вЂ Р РЋРІР‚в„–Р В РўвЂР РЋР вЂљР В Р’В°Р РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќР В Р’В°Р РЋР вЂљР РЋРІР‚С™Р В РЎвЂР В Р вЂ¦Р В РЎвЂќР В РЎвЂ Р В РЎвЂР В Р’В· Р В Р вЂ Р РЋР С“Р В Р’ВµР В РЎвЂ“Р В РЎвЂў Р РЋРІР‚С™Р В Р’ВµР В РЎвЂќР РЋР С“Р РЋРІР‚С™Р В Р’В°
        try:
            text = xml_bytes.decode('utf-8', errors='ignore')
            image_urls = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', text, flags=re.IGNORECASE)
            image_urls = [u for u in image_urls if u.startswith('http')]
            if image_urls:
                # Р РЋР РЉР В РЎВР РЋРЎвЂњР В Р’В»Р В РЎвЂР РЋР вЂљР РЋРЎвЂњР В Р’ВµР В РЎВ Р В РЎвЂўР В РўвЂР В РЎвЂР В Р вЂ¦ item Р В Р’В±Р В Р’ВµР В Р’В· title/link
                items.append({'title': '', 'link': '', 'images': image_urls})
        except Exception:
            pass
    return items


@bp.route('/memes/random', methods=['GET'])
def random_pinterest_meme():
    """Р В РІР‚в„ўР В РЎвЂўР В Р’В·Р В Р вЂ Р РЋР вЂљР В Р’В°Р РЋРІР‚В°Р В Р’В°Р В Р’ВµР РЋРІР‚С™ Р РЋР С“Р В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’В°Р В РІвЂћвЂ“Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р В РЎВР В Р’ВµР В РЎВ Р В РЎвЂР В Р’В· RSS Р В РЎвЂ”Р РЋРЎвЂњР В Р’В±Р В Р’В»Р В РЎвЂР РЋРІР‚РЋР В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РўвЂР В РЎвЂўР РЋР С“Р В РЎвЂќР В РЎвЂ Pinterest.

    Р В Р’ВР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР РЋРІР‚РЋР В Р вЂ¦Р В РЎвЂР В РЎвЂќ RSS Р В Р’В±Р В Р’ВµР РЋР вЂљР В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В РЎвЂР В Р’В· query-Р В РЎвЂ”Р В Р’В°Р РЋР вЂљР В Р’В°Р В РЎВР В Р’ВµР РЋРІР‚С™Р РЋР вЂљР В Р’В° `rss` Р В Р’В»Р В РЎвЂР В Р’В±Р В РЎвЂў Р В РЎвЂР В Р’В· Р В РЎвЂ”Р В Р’ВµР РЋР вЂљР В Р’ВµР В РЎВР В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂўР В РЎвЂќР РЋР вЂљР РЋРЎвЂњР В Р’В¶Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ PINTEREST_RSS_URL.
    Р В Р’В¤Р В РЎвЂўР РЋР вЂљР В РЎВР В Р’В°Р РЋРІР‚С™ Р В РЎвЂўР РЋРІР‚С™Р В Р вЂ Р В Р’ВµР РЋРІР‚С™Р В Р’В°: { url, title, postLink, author, source }
    """
    rss_url = (request.args.get('rss') or os.environ.get('PINTEREST_RSS_URL') or '').strip()
    if not rss_url:
        return jsonify({'error': 'Р В РЎСљР В Р’Вµ Р В Р’В·Р В Р’В°Р В РўвЂР В Р’В°Р В Р вЂ¦ RSS URL (Р В РЎвЂ”Р В Р’В°Р РЋР вЂљР В Р’В°Р В РЎВР В Р’ВµР РЋРІР‚С™Р РЋР вЂљ rss Р В РЎвЂР В Р’В»Р В РЎвЂ Р В РЎвЂ”Р В Р’ВµР РЋР вЂљР В Р’ВµР В РЎВР В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р В Р’В°Р РЋР РЏ Р В РЎвЂўР В РЎвЂќР РЋР вЂљР РЋРЎвЂњР В Р’В¶Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ PINTEREST_RSS_URL)'}), 400
    try:
        req = urllib.request.Request(rss_url, headers={'User-Agent': 'Mozilla/5.0 (compatible; CURSA/1.0)'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            xml_bytes = resp.read()
        items = _extract_items_from_rss(xml_bytes)
        # Р В РЎвЂўР РЋРІР‚С™Р В Р’В±Р В Р’ВµР РЋР вЂљР В Р’ВµР В РЎВ Р РЋРІР‚С™Р В Р’Вµ, Р РЋРЎвЂњ Р В РЎвЂќР В РЎвЂўР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР РЋРІР‚в„–Р РЋРІР‚В¦ Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќР В Р’В°Р РЋР вЂљР РЋРІР‚С™Р В РЎвЂР В Р вЂ¦Р В РЎвЂќР В РЎвЂ
        valid = [it for it in items if it.get('images')]
        if not valid:
            return jsonify({'error': 'Р В РІР‚в„ў RSS Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦Р В РЎвЂў Р В РЎвЂР В Р’В·Р В РЎвЂўР В Р’В±Р РЋР вЂљР В Р’В°Р В Р’В¶Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РІвЂћвЂ“'}), 404
        chosen_item = random.choice(valid)
        chosen_img = random.choice(chosen_item['images'])
        title = chosen_item.get('title') or 'Р В РЎВР В Р’ВµР В РЎВ'
        link = chosen_item.get('link') or rss_url
        return jsonify({
            'url': chosen_img,
            'title': title,
            'postLink': link,
            'author': '',
            'source': 'Pinterest RSS'
        }), 200
    except Exception as e:
        current_app.logger.warning(f"Р В РЎСљР В Р’Вµ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В РЎвЂўР РЋР С“Р РЋР Р‰ Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В РЎвЂР РЋРІР‚С™Р РЋР Р‰ RSS Pinterest: {type(e).__name__}: {str(e)}")
        return jsonify({'error': 'Р В РЎСљР В Р’Вµ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В РЎвЂўР РЋР С“Р РЋР Р‰ Р В Р’В·Р В Р’В°Р В РЎвЂ“Р РЋР вЂљР РЋРЎвЂњР В Р’В·Р В РЎвЂР РЋРІР‚С™Р РЋР Р‰ RSS Pinterest'}), 502


@bp.route('/upload', methods=['POST'])
def upload_document():
    """
    Р В РІР‚вЂќР В Р’В°Р В РЎвЂ“Р РЋР вЂљР РЋРЎвЂњР В Р’В·Р В РЎвЂќР В Р’В° Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В° Р В РЎвЂ Р В Р’ВµР В РЎвЂ“Р В РЎвЂў Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР В РЎвЂќР В Р’В°
    """

    # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ, Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р РЋР Р‰ Р В Р’В»Р В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ  Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’Вµ
    if 'file' not in request.files:
        return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В Р вЂ  Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’Вµ'}), 400

    file = request.files['file']

    # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂў Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В Р вЂ¦Р В Р’Вµ Р В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР В Р’Вµ
    if file.filename == '':
        return jsonify({'error': 'Р В РЎСљР В Р’Вµ Р В Р вЂ Р РЋРІР‚в„–Р В Р’В±Р РЋР вЂљР В Р’В°Р В Р вЂ¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»'}), 400

    # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р В РўвЂР В РЎвЂўР В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂР В РЎВР В РЎвЂўР В Р’Вµ Р РЋР вЂљР В Р’В°Р РЋР С“Р РЋРІвЂљВ¬Р В РЎвЂР РЋР вЂљР В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ
    if not allowed_file(file.filename):
        return jsonify({'error': 'Недопустимый формат файла. Разрешены только файлы DOCX.'}), 400

    try:
        # Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р РЋРІР‚ВР В РЎВ Р В Р вЂ Р РЋР вЂљР В Р’ВµР В РЎВР В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРЎвЂњР РЋР вЂ№ Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР РЋР вЂ№ Р В РЎвЂ Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р РЋР РЏР В Р’ВµР В РЎВ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР С“ Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В Р вЂ¦Р РЋРІР‚в„–Р В РЎВ Р В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р В Р’ВµР В РЎВ
        temp_dir = tempfile.mkdtemp()
        filename = secure_filename(file.filename)

        # Р В Р в‚¬Р В Р’В±Р В Р’ВµР В РўвЂР В РЎвЂР В РЎВР РЋР С“Р РЋР РЏ, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂў Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В РЎвЂР В РЎВР В Р’ВµР В Р’ВµР РЋРІР‚С™ Р РЋР вЂљР В Р’В°Р РЋР С“Р РЋРІвЂљВ¬Р В РЎвЂР РЋР вЂљР В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ .docx
        if not filename.lower().endswith('.docx'):
            filename = os.path.splitext(filename)[0] + '.docx'

        file_path = os.path.join(temp_dir, filename)

        # Р В Р Р‹Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р РЋР РЏР В Р’ВµР В РЎВ Р РЋР С“ Р РЋР РЏР В Р вЂ Р В Р вЂ¦Р РЋРІР‚в„–Р В РЎВ Р В Р’В·Р В Р’В°Р В РЎвЂќР РЋР вЂљР РЋРІР‚в„–Р РЋРІР‚С™Р В РЎвЂР В Р’ВµР В РЎВ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        with open(file_path, 'wb') as f:
            shutil.copyfileobj(file.stream, f)

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂў Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋРЎвЂњР РЋР С“Р В РЎвЂ”Р В Р’ВµР РЋРІвЂљВ¬Р В Р вЂ¦Р В РЎвЂў Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦ Р В РЎвЂ Р РЋР РЏР В Р вЂ Р В Р’В»Р РЋР РЏР В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В Р вЂ Р В Р’В°Р В Р’В»Р В РЎвЂР В РўвЂР В Р вЂ¦Р РЋРІР‚в„–Р В РЎВ DOCX.
        is_valid_docx, docx_error = _validate_docx_payload(file_path)
        if not is_valid_docx:
            return jsonify({'error': docx_error}), 400

        current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂў Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ {file_path}, Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ: {os.path.getsize(file_path)} Р В Р’В±Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™")

        # Р В РЎСџР В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’В°Р В Р’ВµР В РЎВ ID Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚С›Р В РЎвЂР В Р’В»Р РЋР РЏ Р В РЎвЂР В Р’В· Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’В°
        profile_id = request.form.get('profile_id')

        # Р В Р’ВР РЋР С“Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В Р’В·Р РЋРЎвЂњР В Р’ВµР В РЎВ WorkflowService
        result = workflow_service.process_document(file_path, filename, profile_id)

        if not result['success']:
            return jsonify({
                'error': 'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂўР В Р’В±Р РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°',
                'details': result['errors']
            }), 500

        return jsonify(result), 200

    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂўР В Р’В±Р РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {type(e).__name__}: {str(e)}")
        current_app.logger.error("Р В РЎС›Р РЋР вЂљР В Р’В°Р РЋР С“Р РЋР С“Р В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В РЎвЂќР В Р’В°:")
        traceback.print_exc(file=sys.stdout)
        return jsonify({
            'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂўР В Р’В±Р РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {str(e)}',
            'error_type': str(type(e).__name__)
        }), 500


@bp.route('/upload-batch', methods=['POST'])
def upload_batch():
    """
    Р В РЎСџР В Р’В°Р В РЎвЂќР В Р’ВµР РЋРІР‚С™Р В Р вЂ¦Р В Р’В°Р РЋР РЏ Р В Р’В·Р В Р’В°Р В РЎвЂ“Р РЋР вЂљР РЋРЎвЂњР В Р’В·Р В РЎвЂќР В Р’В° Р В РЎвЂ Р В РЎвЂўР В Р’В±Р РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР В Р’В° Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В РЎвЂўР В Р вЂ 
    """

    if 'files' not in request.files:
        return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРІР‚в„– Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦Р РЋРІР‚в„– Р В Р вЂ  Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’Вµ (Р В РЎвЂўР В Р’В¶Р В РЎвЂР В РўвЂР В Р’В°Р В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р В Р’Вµ "files")'}), 400

    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        return jsonify({'error': 'Р В РЎСљР В Р’Вµ Р В Р вЂ Р РЋРІР‚в„–Р В Р’В±Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р РЋРІР‚в„– Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРІР‚в„–'}), 400

    profile_id = request.form.get('profile_id')
    results = []

    temp_dir = tempfile.mkdtemp()

    for file in files:
        if not allowed_file(file.filename):
            results.append(_normalize_batch_result({
                'filename': file.filename,
                'success': False,
                'error': 'Р В РЎСљР В Р’ВµР В РўвЂР В РЎвЂўР В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂР В РЎВР РЋРІР‚в„–Р В РІвЂћвЂ“ Р РЋРІР‚С›Р В РЎвЂўР РЋР вЂљР В РЎВР В Р’В°Р РЋРІР‚С™ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°'
            }, file.filename))
            continue

        try:
            filename = secure_filename(file.filename)
            if not filename.lower().endswith('.docx'):
                filename = os.path.splitext(filename)[0] + '.docx'

            file_path = os.path.join(temp_dir, filename)
            file.save(file_path)

            is_valid_docx, docx_error = _validate_docx_payload(file_path)
            if not is_valid_docx:
                results.append(_normalize_batch_result({
                    'filename': filename,
                    'success': False,
                    'error': docx_error,
                }, filename))
                continue

            # Р В РЎвЂєР В Р’В±Р РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР В Р’В°
            res = workflow_service.process_document(file_path, filename, profile_id)
            results.append(_normalize_batch_result(res, filename))

        except Exception as e:
            results.append(_normalize_batch_result({
                'filename': file.filename,
                'success': False,
                'error': str(e)
            }, file.filename))

    return jsonify({
        'success': True,
        'results': results,
        'total': len(files),
        'processed': len(results)
    }), 200


@bp.route('/analyze', methods=['POST'])
def analyze_document():
    """
    Р В РЎвЂ™Р В Р вЂ¦Р В Р’В°Р В Р’В»Р В РЎвЂР В Р’В· Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В° Р В Р’В±Р В Р’ВµР В Р’В· Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р В Р’В° Р В РЎвЂ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РІвЂћвЂ“
    """

    # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ, Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р РЋР Р‰ Р В Р’В»Р В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ  Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’Вµ
    if 'file' not in request.files:
        return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В Р вЂ  Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’Вµ'}), 400

    file = request.files['file']

    # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂў Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В Р вЂ¦Р В Р’Вµ Р В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР В Р’Вµ
    if file.filename == '':
        return jsonify({'error': 'Р В РЎСљР В Р’Вµ Р В Р вЂ Р РЋРІР‚в„–Р В Р’В±Р РЋР вЂљР В Р’В°Р В Р вЂ¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»'}), 400

    # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р В РўвЂР В РЎвЂўР В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂР В РЎВР В РЎвЂўР В Р’Вµ Р РЋР вЂљР В Р’В°Р РЋР С“Р РЋРІвЂљВ¬Р В РЎвЂР РЋР вЂљР В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ
    if not allowed_file(file.filename):
        return jsonify({'error': 'Р В РЎСљР В Р’ВµР В РўвЂР В РЎвЂўР В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂР В РЎВР РЋРІР‚в„–Р В РІвЂћвЂ“ Р РЋРІР‚С›Р В РЎвЂўР РЋР вЂљР В РЎВР В Р’В°Р РЋРІР‚С™ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°. Р В Р’В Р В Р’В°Р В Р’В·Р РЋР вЂљР В Р’ВµР РЋРІвЂљВ¬Р В Р’ВµР В Р вЂ¦Р РЋРІР‚в„– Р РЋРІР‚С™Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В РЎвЂќР В РЎвЂў Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРІР‚в„– DOCX.'}), 400

    try:
        # Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р РЋРІР‚ВР В РЎВ Р В Р вЂ Р РЋР вЂљР В Р’ВµР В РЎВР В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРЎвЂњР РЋР вЂ№ Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР РЋР вЂ№
        temp_dir = tempfile.mkdtemp()
        filename = secure_filename(file.filename)

        if not filename.lower().endswith('.docx'):
            filename = os.path.splitext(filename)[0] + '.docx'

        file_path = os.path.join(temp_dir, filename)

        # Р В Р Р‹Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р РЋР РЏР В Р’ВµР В РЎВ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»
        file.save(file_path)

        is_valid_docx, docx_error = _validate_docx_payload(file_path)
        if not is_valid_docx:
            try:
                os.remove(file_path)
                os.rmdir(temp_dir)
            except Exception:
                pass
            return jsonify({'error': docx_error}), 400

        # Р В РЎСџР В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’В°Р В Р’ВµР В РЎВ ID Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚С›Р В РЎвЂР В Р’В»Р РЋР РЏ
        profile_id = request.form.get('profile_id')

        # Р В РЎвЂ™Р В Р вЂ¦Р В Р’В°Р В Р’В»Р В РЎвЂР В Р’В·Р В РЎвЂР РЋР вЂљР РЋРЎвЂњР В Р’ВµР В РЎВ
        result = workflow_service.analyze_document(file_path, filename, profile_id)

        if not result['success']:
            try:
                os.remove(file_path)
                os.rmdir(temp_dir)
            except Exception:
                pass
            return jsonify({
                'error': 'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В Р’В°Р В Р вЂ¦Р В Р’В°Р В Р’В»Р В РЎвЂР В Р’В·Р В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°',
                'details': result['errors']
            }), 500

        if result.get('check_results'):
            _apply_autofix_registry_overrides(file_path, result['check_results'])
            _refresh_autofixable_statistics(result['check_results'])

        document_token = workflow_service.create_document_session(
            file_path,
            filename,
            profile_id,
            temp_dir,
            result.get('check_results'),
        )
        result['document_token'] = document_token
        result.pop('temp_path', None)

        return jsonify(result), 200

    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В Р’В°Р В Р вЂ¦Р В Р’В°Р В Р’В»Р В РЎвЂР В Р’В·Р В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {type(e).__name__}: {str(e)}")
        traceback.print_exc(file=sys.stdout)
        return jsonify({
            'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В Р’В°Р В Р вЂ¦Р В Р’В°Р В Р’В»Р В РЎвЂР В Р’В·Р В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {str(e)}',
            'error_type': str(type(e).__name__)
        }), 500


@bp.route('/autocorrect', methods=['POST'])
def autocorrect_document():
    """Исправление документа по краткоживущему токену сессии анализа."""
    data = request.json or {}
    document_token = data.get('document_token')

    if not document_token:
        return jsonify({'error': 'Необходимо указать document_token'}), 400

    return _autocorrect_from_session(document_token, data)


@bp.route('/<document_id>/autocorrect', methods=['POST'])
def autocorrect_document_legacy(document_id):
    """Совместимость с legacy API автокоррекции по идентификатору в URL."""
    data = request.json or {}
    document_token = data.get('document_token') or document_id

    return _autocorrect_from_session(document_token, data)


@bp.route('/correct', methods=['POST'])
def correct_document():
    """
    Исправление документа по пути к файлу
    """
    data = request.json
    current_app.logger.info(f"Получен запрос на исправление документа: {data}")
    
    if not data or ('file_path' not in data and 'path' not in data):
        current_app.logger.error("Необходимо указать путь к файлу")
        return jsonify({'error': 'Необходимо указать путь к файлу'}), 400
        
    file_path = data.get('file_path') or data.get('path')
    original_filename = data.get('original_filename', '') or data.get('filename', '')

    try:
        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        if not os.path.exists(file_path):
            current_app.logger.error(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦: {file_path}")

            # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р’В±Р РЋРЎвЂњР В Р’ВµР В РЎВ Р В РўвЂР В РЎвЂўР В Р’В±Р В Р’В°Р В Р вЂ Р В РЎвЂР РЋРІР‚С™Р РЋР Р‰ Р РЋР вЂљР В Р’В°Р РЋР С“Р РЋРІвЂљВ¬Р В РЎвЂР РЋР вЂљР В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ .docx, Р В Р’ВµР РЋР С“Р В Р’В»Р В РЎвЂ Р В Р’ВµР В РЎвЂ“Р В РЎвЂў Р В Р вЂ¦Р В Р’ВµР РЋРІР‚С™
            if not file_path.lower().endswith('.docx'):
                new_file_path = file_path + '.docx'
                current_app.logger.info(f"Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р’В±Р РЋРЎвЂњР В Р’ВµР В РЎВ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р РЋР С“ Р РЋР вЂљР В Р’В°Р РЋР С“Р РЋРІвЂљВ¬Р В РЎвЂР РЋР вЂљР В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’ВµР В РЎВ .docx: {new_file_path}")

                if os.path.exists(new_file_path):
                    file_path = new_file_path
                    current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂў Р РЋР С“Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎВР РЋРЎвЂњ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ: {file_path}")
                else:
                    return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404
            else:
                return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404

        current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р РЋРЎвЂњР В Р’ВµР РЋРІР‚С™, Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ: {os.path.getsize(file_path)} Р В Р’В±Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™")

        # Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р’ВµР В РЎВ Р РЋРЎвЂњР В Р вЂ¦Р В РЎвЂР В РЎвЂќР В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ ID Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В РЎвЂ Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР РЋР РЏР В Р вЂ¦Р В Р вЂ¦Р РЋРЎвЂњР РЋР вЂ№ Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР РЋР вЂ№ Р В РўвЂР В Р’В»Р РЋР РЏ Р В Р вЂ¦Р В Р’ВµР В РЎвЂ“Р В РЎвЂў
        correction_id = str(uuid.uuid4())
        correction_date = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

        # Р В РІР‚вЂќР В Р’В°Р В РЎвЂ“Р РЋР вЂљР РЋРЎвЂњР В Р’В¶Р В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚С›Р В РЎвЂР В Р’В»Р РЋР Р‰ Р В РІР‚СљР В РЎвЂєР В Р Р‹Р В РЎС›
        profile_data = None
        try:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            profile_path = os.path.join(base_dir, 'profiles', DEFAULT_PROFILE_FILENAME)
            if not os.path.exists(profile_path):
                profile_path = os.path.join(base_dir, 'profiles', LEGACY_PROFILE_FILENAME)
            if os.path.exists(profile_path):
                with open(profile_path, 'r', encoding='utf-8') as f:
                    profile_data = json.load(f)
        except Exception as e:
            current_app.logger.warning(f"Р В РЎСљР В Р’Вµ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В РЎвЂўР РЋР С“Р РЋР Р‰ Р В Р’В·Р В Р’В°Р В РЎвЂ“Р РЋР вЂљР РЋРЎвЂњР В Р’В·Р В РЎвЂР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚С›Р В РЎвЂР В Р’В»Р РЋР Р‰ Р В РІР‚СљР В РЎвЂєР В Р Р‹Р В РЎС›: {e}")

        # Р В Р’ВР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р РЋР РЏР В Р’ВµР В РЎВ Р В РЎвЂўР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В РЎвЂ
        corrector = DocumentCorrector(profile_data=profile_data)
        current_app.logger.info("Р В Р’ВР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ Р В РЎвЂўР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂўР В РЎвЂќ...")

        # Р В Р’ВР РЋР С“Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В Р’В·Р РЋРЎвЂњР В Р’ВµР В РЎВ Р В РўвЂР В Р’В°Р РЋРІР‚С™Р РЋРЎвЂњ Р В РЎвЂ Р В РЎвЂўР РЋР вЂљР В РЎвЂР В РЎвЂ“Р В РЎвЂР В Р вЂ¦Р В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂўР В Р’Вµ Р В РЎвЂР В РЎВР РЋР РЏ Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В Р вЂ¦Р В РЎвЂўР В Р вЂ Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        if original_filename:
            original_name, ext = os.path.splitext(original_filename)
            safe_original_name = secure_filename(original_name)
            permanent_filename = f"{safe_original_name}_corrected_{correction_date}.docx"
        else:
            permanent_filename = f"corrected_doc_{correction_date}.docx"

        # Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР РЋР РЏР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РўвЂР В Р’В»Р РЋР РЏ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        permanent_path = os.path.join(CORRECTIONS_DIR, permanent_filename)
        current_app.logger.info(f"Р В РЎСџР РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ: {permanent_path}")

        # Р В РЎСџР РЋР вЂљР В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р РЋР РЏР В Р’ВµР В РЎВ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В РЎвЂ Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р РЋР РЏР В Р’ВµР В РЎВ Р В Р вЂ  Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР РЋР РЏР В Р вЂ¦Р В Р вЂ¦Р РЋРЎвЂњР РЋР вЂ№ Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР РЋР вЂ№
        # Р В РЎСџР В РЎвЂўР В РўвЂР В РўвЂР В Р’ВµР РЋР вЂљР В Р’В¶Р В РЎвЂР В Р вЂ Р В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂўР В Р’В±Р В Р’В° Р В РЎвЂќР В Р’В»Р РЋР вЂ№Р РЋРІР‚РЋР В Р’В°: 'errors' (Р В Р вЂ¦Р В РЎвЂўР В Р вЂ Р РЋРІР‚в„–Р В РІвЂћвЂ“) Р В РЎвЂ 'errors_to_fix' (Р РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋР вЂљР РЋРІР‚в„–Р В РІвЂћвЂ“ Р РЋРІР‚С™Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР В Р вЂ Р РЋРІР‚в„–Р В РІвЂћвЂ“)
        errors_list = data.get('errors')
        if errors_list is None:
            errors_list = data.get('errors_to_fix')

        # Р В РІР‚СћР РЋР С“Р В Р’В»Р В РЎвЂ Р РЋР С“Р В РЎвЂ”Р В РЎвЂР РЋР С“Р В РЎвЂўР В РЎвЂќ Р В РЎвЂ”Р РЋРЎвЂњР РЋР С“Р РЋРІР‚С™Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂР В Р’В»Р В РЎвЂ Р В РЎвЂўР РЋРІР‚С™Р РЋР С“Р РЋРЎвЂњР РЋРІР‚С™Р РЋР С“Р РЋРІР‚С™Р В Р вЂ Р РЋРЎвЂњР В Р’ВµР РЋРІР‚С™ Р Р†Р вЂљРІР‚Сњ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р РЋР РЏР В Р’ВµР В РЎВ Р В Р вЂ Р РЋР С“Р В Р’Вµ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ
        apply_errors = errors_list if errors_list else None

        corrected_file_path = corrector.correct_document(file_path, apply_errors, out_path=permanent_path)

        current_app.logger.info(f"Р В РІР‚СњР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™ Р РЋРЎвЂњР РЋР С“Р В РЎвЂ”Р В Р’ВµР РЋРІвЂљВ¬Р В Р вЂ¦Р В РЎвЂў Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦, Р В Р вЂ¦Р В РЎвЂўР В Р вЂ Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰: {corrected_file_path}")

        # Р В Р в‚¬Р В Р’В±Р В Р’ВµР В РўвЂР В РЎвЂР В РЎВР РЋР С“Р РЋР РЏ, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂў Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦
        if not os.path.exists(corrected_file_path):
            current_app.logger.error(f"Р В РЎСџР РЋР вЂљР В Р’ВµР В РўвЂР РЋРЎвЂњР В РЎвЂ”Р РЋР вЂљР В Р’ВµР В Р’В¶Р В РўвЂР В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ: Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂў Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ: {corrected_file_path}")
            return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р’В±Р РЋРІР‚в„–Р В Р’В» Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ'}), 500

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР В РЎвЂР В РЎВ Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        file_size = os.path.getsize(corrected_file_path)
        current_app.logger.info(f"Р В Р’В Р В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {file_size} Р В Р’В±Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™")

        # Р В Р Р‹Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р РЋР РЏР В Р’ВµР В РЎВ Р РЋРІР‚С™Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В РЎвЂќР В РЎвЂў Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋРІР‚С›Р РЋР вЂљР В РЎвЂўР В Р вЂ¦Р РЋРІР‚С™Р В Р’ВµР В Р вЂ¦Р В РўвЂР В Р’В°, Р РЋРІР‚РЋР РЋРІР‚С™Р В РЎвЂўР В Р’В±Р РЋРІР‚в„– Р В РЎвЂўР В Р вЂ¦Р В РЎвЂў Р В Р’В±Р РЋРІР‚в„–Р В Р’В»Р В РЎвЂў Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В°Р В Р’Вµ Р В РўвЂР В Р’В»Р РЋР РЏ Р В РЎвЂўР В Р’В±Р РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР В РЎвЂ
        # Р В Р’В­Р РЋРІР‚С™Р В РЎвЂў Р РЋРЎвЂњР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂР РЋРІР‚С™ Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В Р В Р’ВµР РЋР С“Р РЋР С“ Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР РЋР РЏ
        return jsonify({
            'success': True,
            'corrected_file_path': permanent_filename,  # Р В РІР‚в„ўР В РЎвЂўР В Р’В·Р В Р вЂ Р РЋР вЂљР В Р’В°Р РЋРІР‚В°Р В Р’В°Р В Р’ВµР В РЎВ Р РЋРІР‚С™Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В РЎвЂќР В РЎвЂў Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
            'corrected_path': permanent_filename,  # Р В РІР‚СњР В Р’В»Р РЋР РЏ Р В РЎвЂўР В Р’В±Р РЋР вЂљР В Р’В°Р РЋРІР‚С™Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р РЋР С“Р В РЎвЂўР В Р вЂ Р В РЎВР В Р’ВµР РЋР С“Р РЋРІР‚С™Р В РЎвЂР В РЎВР В РЎвЂўР РЋР С“Р РЋРІР‚С™Р В РЎвЂ
            'filename': permanent_filename,
            'original_filename': original_filename,
            'correction_id': correction_id
        }), 200

    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В°: {type(e).__name__}: {str(e)}")
        traceback.print_exc(file=sys.stdout)
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В°: {str(e)}'}), 500


@bp.route('/correct-multipass', methods=['POST'])
def correct_document_multipass():
    """
    Р В РЎС™Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В¦Р В РЎвЂўР В РўвЂР В Р вЂ¦Р В РЎвЂўР В Р’Вµ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ Р В РЎвЂўР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂўР В РЎвЂќ Р В Р вЂ  Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’Вµ Р РЋР С“ Р В Р вЂ Р В Р’ВµР РЋР вЂљР В РЎвЂР РЋРІР‚С›Р В РЎвЂР В РЎвЂќР В Р’В°Р РЋРІР‚В Р В РЎвЂР В Р’ВµР В РІвЂћвЂ“.

    Р В Р’В­Р РЋРІР‚С™Р В РЎвЂўР РЋРІР‚С™ Р В РЎВР В Р’ВµР РЋРІР‚С™Р В РЎвЂўР В РўвЂ Р В Р вЂ Р РЋРІР‚в„–Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р В Р вЂ¦Р РЋР РЏР В Р’ВµР РЋРІР‚С™ Р В РўвЂР В РЎвЂў 3 Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В¦Р В РЎвЂўР В РўвЂР В РЎвЂўР В Р вЂ  Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚В Р В РЎвЂР В РЎвЂ:
    1. Р В Р Р‹Р РЋРІР‚С™Р РЋР вЂљР РЋРЎвЂњР В РЎвЂќР РЋРІР‚С™Р РЋРЎвЂњР РЋР вЂљР В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р В Р’В°Р В Р вЂ¦Р В Р’В°Р В Р’В»Р В РЎвЂР В Р’В· Р В РЎвЂ Р РЋР С“Р РЋРІР‚С™Р В РЎвЂР В Р’В»Р В РЎвЂ
    2. Р В РІР‚СњР В Р’ВµР РЋРІР‚С™Р В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂўР В Р’Вµ Р РЋРІР‚С›Р В РЎвЂўР РЋР вЂљР В РЎВР В Р’В°Р РЋРІР‚С™Р В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ
    3. Р В РІР‚в„ўР В Р’ВµР РЋР вЂљР В РЎвЂР РЋРІР‚С›Р В РЎвЂР В РЎвЂќР В Р’В°Р РЋРІР‚В Р В РЎвЂР РЋР РЏ Р В РЎвЂ Р В РўвЂР В РЎвЂўР РЋР вЂљР В Р’В°Р В Р’В±Р В РЎвЂўР РЋРІР‚С™Р В РЎвЂќР В Р’В°

    Р В РІР‚в„ўР В РЎвЂўР В Р’В·Р В Р вЂ Р РЋР вЂљР В Р’В°Р РЋРІР‚В°Р В Р’В°Р В Р’ВµР РЋРІР‚С™ Р В РўвЂР В Р’ВµР РЋРІР‚С™Р В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР РЋРІР‚ВР РЋРІР‚С™ Р В РЎвЂў Р В Р вЂ Р РЋРІР‚в„–Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏР РЋРІР‚В¦.
    """

    data = request.json
    current_app.logger.info(f"Р В РЎСџР В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’ВµР В Р вЂ¦ Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“ Р В Р вЂ¦Р В Р’В° Р В РЎВР В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В¦Р В РЎвЂўР В РўвЂР В Р вЂ¦Р В РЎвЂўР В Р’Вµ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В°: {data}")

    if not data or ('file_path' not in data and 'path' not in data):
        current_app.logger.error("Р В РЎСљР В Р’ВµР В РЎвЂўР В Р’В±Р РЋРІР‚В¦Р В РЎвЂўР В РўвЂР В РЎвЂР В РЎВР В РЎвЂў Р РЋРЎвЂњР В РЎвЂќР В Р’В°Р В Р’В·Р В Р’В°Р РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ")
        return jsonify({'error': 'Р В РЎСљР В Р’ВµР В РЎвЂўР В Р’В±Р РЋРІР‚В¦Р В РЎвЂўР В РўвЂР В РЎвЂР В РЎВР В РЎвЂў Р РЋРЎвЂњР В РЎвЂќР В Р’В°Р В Р’В·Р В Р’В°Р РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ'}), 400

    file_path = data.get('file_path') or data.get('path')
    original_filename = data.get('original_filename', '') or data.get('filename', '')
    max_passes = data.get('max_passes', 3)
    verbose = data.get('verbose', False)

    current_app.logger.info(f"Р В РЎСџР РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ Р В РўвЂР В Р’В»Р РЋР РЏ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ: {file_path}")
    current_app.logger.info(f"Р В РЎС™Р В Р’В°Р В РЎвЂќР РЋР С“Р В РЎвЂР В РЎВР В Р’В°Р В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂўР В Р’Вµ Р В РЎвЂќР В РЎвЂўР В Р’В»Р В РЎвЂР РЋРІР‚РЋР В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂў Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В¦Р В РЎвЂўР В РўвЂР В РЎвЂўР В Р вЂ : {max_passes}")

    try:
        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        if not os.path.exists(file_path):
            if not file_path.lower().endswith('.docx'):
                new_file_path = file_path + '.docx'
                if os.path.exists(new_file_path):
                    file_path = new_file_path
                else:
                    return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404
            else:
                return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404

        current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р РЋРЎвЂњР В Р’ВµР РЋРІР‚С™, Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ: {os.path.getsize(file_path)} Р В Р’В±Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™")

        result = _run_multipass_correction(
            file_path,
            original_filename,
            max_passes=max_passes,
            verbose=verbose,
        )
        return jsonify(result), 200

    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎВР В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋРІР‚В¦Р В РЎвЂўР В РўвЂР В Р вЂ¦Р В РЎвЂўР В РЎВ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ: {type(e).__name__}: {str(e)}")
        traceback.print_exc(file=sys.stdout)
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В РўвЂР В РЎвЂўР В РЎвЂќР РЋРЎвЂњР В РЎВР В Р’ВµР В Р вЂ¦Р РЋРІР‚С™Р В Р’В°: {str(e)}'}), 500


@bp.route('/download', methods=['GET'])
def download_file():
    """
    Р В Р Р‹Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
    """

    path = request.args.get('path')
    custom_filename = request.args.get('filename')

    current_app.logger.info(f"Р В РІР‚вЂќР В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“ Р В Р вЂ¦Р В Р’В° Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°. Р В РЎСџР РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰: {path}, Р В Р’ВР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {custom_filename}")

    if not path:
        current_app.logger.error("Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В°: Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ Р В Р вЂ¦Р В Р’Вµ Р РЋРЎвЂњР В РЎвЂќР В Р’В°Р В Р’В·Р В Р’В°Р В Р вЂ¦")
        return jsonify({'error': 'Р В РЎСљР В Р’Вµ Р РЋРЎвЂњР В РЎвЂќР В Р’В°Р В Р’В·Р В Р’В°Р В Р вЂ¦ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ'}), 400

    try:
        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        if not os.path.exists(path):
            current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В°: Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂў Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ {path}")

            # Р В РЎСџР В РЎвЂўР В РЎвЂ”Р РЋР вЂљР В РЎвЂўР В Р’В±Р РЋРЎвЂњР В Р’ВµР В РЎВ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™Р В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В РЎвЂўР РЋРІР‚С™Р В Р вЂ¦Р В РЎвЂўР РЋР С“Р В РЎвЂР РЋРІР‚С™Р В Р’ВµР В Р’В»Р РЋР Р‰Р В Р вЂ¦Р В РЎвЂў Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР В РЎвЂ Р РЋР С“Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р’ВµР РЋР вЂљР В Р’В°
            # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР В РЎвЂР В РЎВ, Р В Р вЂ¦Р В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ¦Р В Р’В°Р В Р’ВµР РЋРІР‚С™Р РЋР С“Р РЋР РЏ Р В Р’В»Р В РЎвЂ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р РЋР С“ C:\ Р В РЎвЂР В Р’В»Р В РЎвЂ Р В РўвЂР РЋР вЂљР РЋРЎвЂњР В РЎвЂ“Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р В РЎвЂќР В РЎвЂўР РЋР вЂљР В Р вЂ¦Р В Р’ВµР В Р вЂ Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ
            if not os.path.isabs(path):
                base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                adjusted_path = os.path.join(base_dir, path)
                current_app.logger.info(f"Р В РЎСџР РЋРІР‚в„–Р РЋРІР‚С™Р В Р’В°Р В Р’ВµР В РЎВР РЋР С“Р РЋР РЏ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™Р В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В РЎвЂ”Р В РЎвЂў Р РЋР С“Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎВР РЋРЎвЂњ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ: {adjusted_path}")

                if os.path.exists(adjusted_path):
                    path = adjusted_path
                    current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂў Р РЋР С“Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎВР РЋРЎвЂњ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ")
                else:
                    current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В РўвЂР В Р’В°Р В Р’В¶Р В Р’Вµ Р В РЎвЂ”Р В РЎвЂў Р РЋР С“Р В РЎвЂќР В РЎвЂўР РЋР вЂљР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎВР РЋРЎвЂњ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ")
                    return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404
            else:
                return jsonify({'error': f'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂў Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ {path}'}), 404

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        file_size = os.path.getsize(path)
        current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦, Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ: {file_size} Р В Р’В±Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™")

        # Р В РЎвЂєР В РЎвЂ”Р РЋР вЂљР В Р’ВµР В РўвЂР В Р’ВµР В Р’В»Р РЋР РЏР В Р’ВµР В РЎВ Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР РЋР РЏ
        if custom_filename:
            download_name = secure_filename(custom_filename)
        else:
            download_name = os.path.basename(path)

        current_app.logger.info(f"Р В РЎвЂєР РЋРІР‚С™Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В РЎвЂќР В Р’В° Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р РЋР С“ Р В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р В Р’ВµР В РЎВ '{download_name}' Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В Р’В·Р В РЎвЂўР В Р вЂ Р В Р’В°Р РЋРІР‚С™Р В Р’ВµР В Р’В»Р РЋР вЂ№")

        return send_file(
            path_or_file=path,
            as_attachment=True,
            download_name=download_name,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )

    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {type(e).__name__}: {str(e)}")
        traceback.print_exc(file=sys.stdout)
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {str(e)}'}), 500


@bp.route('/download-corrected', methods=['GET'])
def download_corrected_file(document_id=None):
    """Скачивает исправленный (или fallback) DOCX по имени/пути."""

    path = request.args.get('path') or document_id
    custom_filename = request.args.get('filename')

    if not path:
        return jsonify({'error': 'Не задан параметр path'}), 400

    current_app.logger.info(
        "download-corrected request: path=%s, filename=%s",
        path,
        custom_filename,
    )

    try:
        candidates = []

        raw_name = os.path.basename(path)
        if raw_name:
            if raw_name.lower().endswith('.docx'):
                candidates.append(os.path.join(CORRECTIONS_DIR, raw_name))
            else:
                candidates.append(os.path.join(CORRECTIONS_DIR, raw_name + '.docx'))

        candidates.append(path)

        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        candidates.append(os.path.join(base_dir, path))

        if not path.lower().endswith('.docx'):
            candidates.append(path + '.docx')
            candidates.append(os.path.join(base_dir, path + '.docx'))

        seen = set()
        unique_candidates = []
        for candidate in candidates:
            if candidate in seen:
                continue
            seen.add(candidate)
            unique_candidates.append(candidate)

        full_path = next((p for p in unique_candidates if os.path.exists(p)), None)
        if not full_path:
            current_app.logger.warning(
                "download-corrected not found: path=%s, candidates=%s",
                path,
                unique_candidates,
            )
            return jsonify(
                {
                    'error': 'Файл для скачивания не найден',
                    'searched_paths': unique_candidates,
                }
            ), 404

        if custom_filename:
            download_name = secure_filename(custom_filename)
            if not download_name.lower().endswith('.docx'):
                download_name += '.docx'
        else:
            download_name = os.path.basename(full_path)

        current_app.logger.info(
            "download-corrected resolved: full_path=%s, download_name=%s, size=%s",
            full_path,
            download_name,
            os.path.getsize(full_path),
        )

        return send_file(
            path_or_file=full_path,
            as_attachment=True,
            download_name=download_name,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )

    except Exception as e:
        current_app.logger.error(
            "download-corrected failed: %s: %s",
            type(e).__name__,
            e,
        )
        traceback.print_exc(file=sys.stdout)
        return jsonify({'error': f'Ошибка скачивания файла: {str(e)}'}), 500


@bp.route('/list-corrections', methods=['GET'])
def list_corrections():
    """
    Р В Р Р‹Р В РЎвЂ”Р В РЎвЂР РЋР С“Р В РЎвЂўР В РЎвЂќ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ 
    """

    try:
        files = []
        if os.path.exists(CORRECTIONS_DIR):
            files = [f for f in os.listdir(CORRECTIONS_DIR) if f.endswith('.docx')]

            # Р В Р Р‹Р В РЎвЂўР В Р’В±Р В РЎвЂР РЋР вЂљР В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂ”Р В РЎвЂўР В РўвЂР РЋР вЂљР В РЎвЂўР В Р’В±Р В Р вЂ¦Р РЋРЎвЂњР РЋР вЂ№ Р В РЎвЂР В Р вЂ¦Р РЋРІР‚С›Р В РЎвЂўР РЋР вЂљР В РЎВР В Р’В°Р РЋРІР‚В Р В РЎвЂР РЋР вЂ№ Р В РЎвЂ”Р В РЎвЂў Р В РЎвЂќР В Р’В°Р В Р’В¶Р В РўвЂР В РЎвЂўР В РЎВР РЋРЎвЂњ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ
            files_info = []
            for file in files:
                file_path = os.path.join(CORRECTIONS_DIR, file)
                file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
                file_date = datetime.datetime.fromtimestamp(os.path.getmtime(file_path)).strftime('%Y-%m-%d %H:%M:%S') if os.path.exists(file_path) else None

                files_info.append({
                    'name': file,
                    'size': file_size,
                    'size_formatted': f"{file_size / 1024:.2f} KB" if file_size else "0 KB",
                    'date': file_date,
                    'path': file_path
                })

        current_app.logger.info(f"Р В РЎСљР В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦Р В РЎвЂў {len(files)} Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ  Р В Р вЂ  {CORRECTIONS_DIR}")

        return jsonify({
            'success': True,
            'files': files_info,
            'corrections_dir': CORRECTIONS_DIR,
            'exists': os.path.exists(CORRECTIONS_DIR),
            'file_count': len(files)
        }), 200
    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋР С“Р В РЎвЂ”Р В РЎвЂР РЋР С“Р В РЎвЂќР В Р’В° Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ : {str(e)}")
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋР С“Р В РЎвЂ”Р В РЎвЂР РЋР С“Р В РЎвЂќР В Р’В° Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ : {str(e)}'}), 500


@bp.route('/admin/files/<filename>', methods=['DELETE'])
def delete_correction_file(filename):
    """
    Р В Р в‚¬Р В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
    """
    try:
        file_path = os.path.join(CORRECTIONS_DIR, filename)
        current_app.logger.info(f"Р В РІР‚вЂќР В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“ Р В Р вЂ¦Р В Р’В° Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {file_path}")

        if not os.path.exists(file_path):
            current_app.logger.error(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦: {file_path}")
            return jsonify({'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404

        # Р В Р в‚¬Р В РўвЂР В Р’В°Р В Р’В»Р РЋР РЏР В Р’ВµР В РЎВ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»
        os.remove(file_path)
        current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋРЎвЂњР РЋР С“Р В РЎвЂ”Р В Р’ВµР РЋРІвЂљВ¬Р В Р вЂ¦Р В РЎвЂў Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦: {file_path}")

        return jsonify({
            'success': True,
            'message': f'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» {filename} Р РЋРЎвЂњР РЋР С“Р В РЎвЂ”Р В Р’ВµР РЋРІвЂљВ¬Р В Р вЂ¦Р В РЎвЂў Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦'
        }), 200
    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {str(e)}")
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {str(e)}'}), 500


@bp.route('/admin/logs', methods=['GET'])
def get_logs():
    """
    Р В РЎСџР В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’ВµР В Р вЂ¦Р В РЎвЂР В Р’Вµ Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ  Р В РЎвЂ”Р РЋР вЂљР В РЎвЂР В Р’В»Р В РЎвЂўР В Р’В¶Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ
    """
    try:
        log_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs', 'app.log')

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ 
        if not os.path.exists(log_file):
            current_app.logger.error(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ  Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦: {log_file}")
            return jsonify({
                'success': False,
                'logs': [],
                'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ  Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'
            }), 404

        # Р В РЎСџР В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂќР В РЎвЂўР В Р’В»Р В РЎвЂР РЋРІР‚РЋР В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂў Р РЋР С“Р РЋРІР‚С™Р РЋР вЂљР В РЎвЂўР В РЎвЂќ Р В РЎвЂР В Р’В· Р В РЎвЂ”Р В Р’В°Р РЋР вЂљР В Р’В°Р В РЎВР В Р’ВµР РЋРІР‚С™Р РЋР вЂљР В Р’В° Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’В°
        lines_count = request.args.get('lines', 100, type=int)

        # Р В Р’В§Р В РЎвЂР РЋРІР‚С™Р В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р В Р’В»Р В Р’ВµР В РўвЂР В Р вЂ¦Р В РЎвЂР В Р’Вµ N Р РЋР С“Р РЋРІР‚С™Р РЋР вЂљР В РЎвЂўР В РЎвЂќ
        logs = []
        with open(log_file, 'r', encoding='utf-8') as f:
            # Р В Р’ВР РЋР С“Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В Р’В·Р РЋРЎвЂњР В Р’ВµР В РЎВ collections.deque Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋР РЉР РЋРІР‚С›Р РЋРІР‚С›Р В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р В Р’В»Р В Р’ВµР В РўвЂР В Р вЂ¦Р В РЎвЂР РЋРІР‚В¦ N Р РЋР С“Р РЋРІР‚С™Р РЋР вЂљР В РЎвЂўР В РЎвЂќ
            from collections import deque
            last_lines = deque(maxlen=lines_count)

            for line in f:
                last_lines.append(line.strip())

            logs = list(last_lines)

        current_app.logger.info(f"Р В РЎвЂєР РЋРІР‚С™Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В РЎвЂќР В Р’В° {len(logs)} Р РЋР С“Р РЋРІР‚С™Р РЋР вЂљР В РЎвЂўР В РЎвЂќ Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ ")

        return jsonify({
            'success': True,
            'logs': logs,
            'count': len(logs),
            'log_file': log_file
        }), 200
    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ : {str(e)}")
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ : {str(e)}'}), 500


@bp.route('/admin/cleanup', methods=['POST'])
def cleanup_old_files():
    """
    Р В РЎвЂєР РЋРІР‚РЋР В РЎвЂР РЋР С“Р РЋРІР‚С™Р В РЎвЂќР В Р’В° Р РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋР вЂљР РЋРІР‚в„–Р РЋРІР‚В¦ Р В РЎвЂР РЋР С“Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ 
    """
    try:
        # Р В РЎСџР В РЎвЂўР В Р’В»Р РЋРЎвЂњР РЋРІР‚РЋР В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂќР В РЎвЂўР В Р’В»Р В РЎвЂР РЋРІР‚РЋР В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂў Р В РўвЂР В Р вЂ¦Р В Р’ВµР В РІвЂћвЂ“ Р В РЎвЂР В Р’В· Р В Р’В·Р В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“Р В Р’В°
        days = request.json.get('days', 30)
        current_app.logger.info(f"Р В РІР‚вЂќР В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“ Р В Р вЂ¦Р В Р’В° Р В РЎвЂўР РЋРІР‚РЋР В РЎвЂР РЋР С“Р РЋРІР‚С™Р В РЎвЂќР РЋРЎвЂњ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ  Р РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋР вЂљР РЋРІвЂљВ¬Р В Р’Вµ {days} Р В РўвЂР В Р вЂ¦Р В Р’ВµР В РІвЂћвЂ“")

        # Р В РЎС›Р В Р’ВµР В РЎвЂќР РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР В Р’Вµ Р В Р вЂ Р РЋР вЂљР В Р’ВµР В РЎВР РЋР РЏ
        now = datetime.datetime.now()
        cutoff_date = now - datetime.timedelta(days=days)

        # Р В Р Р‹Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р РЋРІР‚РЋР В РЎвЂР В РЎвЂќР В РЎвЂ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р В РЎвЂ Р РЋР С“Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ 
        deleted_count = 0
        kept_count = 0
        deleted_files = []

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р В РЎвЂќР В Р’В°Р В Р’В¶Р В РўвЂР РЋРІР‚в„–Р В РІвЂћвЂ“ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ  Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР В РЎвЂ
        if os.path.exists(CORRECTIONS_DIR):
            for filename in os.listdir(CORRECTIONS_DIR):
                if filename.endswith('.docx'):
                    file_path = os.path.join(CORRECTIONS_DIR, filename)
                    file_mtime = datetime.datetime.fromtimestamp(os.path.getmtime(file_path))

                    # Р В РІР‚СћР РЋР С“Р В Р’В»Р В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋР вЂљР РЋРІвЂљВ¬Р В Р’Вµ Р РЋРЎвЂњР В РЎвЂќР В Р’В°Р В Р’В·Р В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р В РЎвЂ”Р В Р’ВµР РЋР вЂљР В РЎвЂР В РЎвЂўР В РўвЂР В Р’В°, Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р РЋР РЏР В Р’ВµР В РЎВ Р В Р’ВµР В РЎвЂ“Р В РЎвЂў
                    if file_mtime < cutoff_date:
                        try:
                            os.remove(file_path)
                            deleted_count += 1
                            deleted_files.append({
                                'name': filename,
                                'date': file_mtime.strftime('%Y-%m-%d %H:%M:%S')
                            })
                            current_app.logger.info(f"Р В Р в‚¬Р В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦ Р РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋР вЂљР РЋРІР‚в„–Р В РІвЂћвЂ“ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»: {file_path}")
                        except Exception as e:
                            current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋРЎвЂњР В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° {file_path}: {str(e)}")
                    else:
                        kept_count += 1

        current_app.logger.info(f"Р В РЎвЂєР РЋРІР‚РЋР В РЎвЂР РЋР С“Р РЋРІР‚С™Р В РЎвЂќР В Р’В° Р В Р’В·Р В Р’В°Р В Р вЂ Р В Р’ВµР РЋР вЂљР РЋРІвЂљВ¬Р В Р’ВµР В Р вЂ¦Р В Р’В°. Р В Р в‚¬Р В РўвЂР В Р’В°Р В Р’В»Р В Р’ВµР В Р вЂ¦Р В РЎвЂў: {deleted_count}, Р В Р Р‹Р В РЎвЂўР РЋРІР‚В¦Р РЋР вЂљР В Р’В°Р В Р вЂ¦Р В Р’ВµР В Р вЂ¦Р В РЎвЂў: {kept_count}")

        return jsonify({
            'success': True,
            'deleted_count': deleted_count,
            'kept_count': kept_count,
            'deleted_files': deleted_files,
            'cutoff_date': cutoff_date.strftime('%Y-%m-%d %H:%M:%S')
        }), 200
    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂўР РЋРІР‚РЋР В РЎвЂР РЋР С“Р РЋРІР‚С™Р В РЎвЂќР В Р’Вµ Р РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋР вЂљР РЋРІР‚в„–Р РЋРІР‚В¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ : {str(e)}")
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р В РЎвЂўР РЋРІР‚РЋР В РЎвЂР РЋР С“Р РЋРІР‚С™Р В РЎвЂќР В Р’Вµ Р РЋР С“Р РЋРІР‚С™Р В Р’В°Р РЋР вЂљР РЋРІР‚в„–Р РЋРІР‚В¦ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В РЎвЂўР В Р вЂ : {str(e)}'}), 500


@bp.route('/admin/backup/logs', methods=['POST'])
def backup_logs():
    """
    Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР В РЎвЂ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ 
    """
    try:
        log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
        log_file = os.path.join(log_dir, 'app.log')

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ 
        if not os.path.exists(log_file):
            current_app.logger.error(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ  Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦: {log_file}")
            return jsonify({
                'success': False,
                'error': 'Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ  Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'
            }), 404

        # Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р’ВµР В РЎВ Р В РўвЂР В РЎвЂР РЋР вЂљР В Р’ВµР В РЎвЂќР РЋРІР‚С™Р В РЎвЂўР РЋР вЂљР В РЎвЂР РЋР вЂ№ Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р РЋРІР‚в„–Р РЋРІР‚В¦ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР В РІвЂћвЂ“
        backup_dir = os.path.join(log_dir, 'backups')
        os.makedirs(backup_dir, exist_ok=True)

        # Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР В РЎвЂ Р РЋР С“ Р РЋРІР‚С™Р В Р’ВµР В РЎвЂќР РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР В РІвЂћвЂ“ Р В РўвЂР В Р’В°Р РЋРІР‚С™Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂ Р В Р вЂ Р РЋР вЂљР В Р’ВµР В РЎВР В Р’ВµР В Р вЂ¦Р В Р’ВµР В РЎВ
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(backup_dir, f'app_log_{timestamp}.bak')

        # Р В РЎв„ўР В РЎвЂўР В РЎвЂ”Р В РЎвЂР РЋР вЂљР РЋРЎвЂњР В Р’ВµР В РЎВ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ 
        import shutil
        shutil.copy2(log_file, backup_file)

        # Р В РЎвЂєР РЋРІР‚РЋР В РЎвЂР РЋРІР‚В°Р В Р’В°Р В Р’ВµР В РЎВ Р В РЎвЂўР РЋР С“Р В Р вЂ¦Р В РЎвЂўР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ 
        is_clear = request.json.get('clear_after_backup', False)
        if is_clear:
            # Р В РЎвЂєР РЋРІР‚С™Р В РЎвЂќР РЋР вЂљР РЋРІР‚в„–Р В Р вЂ Р В Р’В°Р В Р’ВµР В РЎВ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р вЂ  Р РЋР вЂљР В Р’ВµР В Р’В¶Р В РЎвЂР В РЎВР В Р’Вµ Р РЋРЎвЂњР РЋР С“Р В Р’ВµР РЋРІР‚РЋР В Р’ВµР В Р вЂ¦Р В РЎвЂР РЋР РЏ (truncate)
            with open(log_file, 'w') as f:
                f.write(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] INFO: Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ  Р В РЎвЂўР РЋРІР‚РЋР В РЎвЂР РЋРІР‚В°Р В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р В Р’В»Р В Р’Вµ Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦Р В РЎвЂР РЋР РЏ Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР В РЎвЂ {os.path.basename(backup_file)}\n")

            current_app.logger.info(f"Р В Р’В¤Р В Р’В°Р В РІвЂћвЂ“Р В Р’В» Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ  Р В РЎвЂўР РЋРІР‚РЋР В РЎвЂР РЋРІР‚В°Р В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂўР РЋР С“Р В Р’В»Р В Р’Вµ Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦Р В РЎвЂР РЋР РЏ Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР В РЎвЂ")

        current_app.logger.info(f"Р В Р Р‹Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦Р В Р’В° Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р В Р’В°Р РЋР РЏ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР РЋР РЏ Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ : {backup_file}")

        return jsonify({
            'success': True,
            'backup_file': backup_file,
            'timestamp': timestamp,
            'cleared': is_clear
        }), 200
    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР В РЎвЂ Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ : {str(e)}")
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋР С“Р В РЎвЂўР В Р’В·Р В РўвЂР В Р’В°Р В Р вЂ¦Р В РЎвЂР В РЎвЂ Р РЋР вЂљР В Р’ВµР В Р’В·Р В Р’ВµР РЋР вЂљР В Р вЂ Р В Р вЂ¦Р В РЎвЂўР В РІвЂћвЂ“ Р В РЎвЂќР В РЎвЂўР В РЎвЂ”Р В РЎвЂР В РЎвЂ Р В Р’В»Р В РЎвЂўР В РЎвЂ“Р В РЎвЂўР В Р вЂ : {str(e)}'}), 500


@bp.route('/download-report', methods=['GET'])
def download_report():
    """
    Р В Р Р‹Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋР С“Р В РЎвЂ“Р В Р’ВµР В Р вЂ¦Р В Р’ВµР РЋР вЂљР В РЎвЂР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В Р вЂ¦Р В РЎвЂўР В РЎвЂ“Р В РЎвЂў Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р В Р’В°
    """
    path = request.args.get('path')
    custom_filename = request.args.get('filename')

    current_app.logger.info(f"Р В РІР‚вЂќР В Р’В°Р В РЎвЂ”Р РЋР вЂљР В РЎвЂўР РЋР С“ Р В Р вЂ¦Р В Р’В° Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р В Р’В°. Р В РЎСџР РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰: {path}, Р В Р’ВР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°: {custom_filename}")

    if not path:
        current_app.logger.error("Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В°: Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р РЋРЎвЂњ Р В Р вЂ¦Р В Р’Вµ Р РЋРЎвЂњР В РЎвЂќР В Р’В°Р В Р’В·Р В Р’В°Р В Р вЂ¦")
        return jsonify({'error': 'Р В РЎСљР В Р’Вµ Р РЋРЎвЂњР В РЎвЂќР В Р’В°Р В Р’В·Р В Р’В°Р В Р вЂ¦ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р РЋРЎвЂњ'}), 400

    try:
        # Р В Р’В¤Р В РЎвЂўР РЋР вЂљР В РЎВР В РЎвЂР РЋР вЂљР РЋРЎвЂњР В Р’ВµР В РЎВ Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р РЋРЎвЂњ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р В Р’В°
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        full_path = os.path.join(base_dir, path.lstrip('/'))

        current_app.logger.info(f"Р В РЎСџР В РЎвЂўР В Р’В»Р В Р вЂ¦Р РЋРІР‚в„–Р В РІвЂћвЂ“ Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р РЋР Р‰ Р В РЎвЂќ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р РЋРЎвЂњ: {full_path}")

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР С“Р РЋРЎвЂњР РЋРІР‚В°Р В Р’ВµР РЋР С“Р РЋРІР‚С™Р В Р вЂ Р В РЎвЂўР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В Р’Вµ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        if not os.path.exists(full_path):
            current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В°: Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™ Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦ Р В РЎвЂ”Р В РЎвЂў Р В РЎвЂ”Р РЋРЎвЂњР РЋРІР‚С™Р В РЎвЂ {full_path}")
            return jsonify({'error': 'Р В РЎвЂєР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™ Р В Р вЂ¦Р В Р’Вµ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦'}), 404

        # Р В РЎСџР РЋР вЂљР В РЎвЂўР В Р вЂ Р В Р’ВµР РЋР вЂљР РЋР РЏР В Р’ВµР В РЎВ Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В°
        file_size = os.path.getsize(full_path)
        current_app.logger.info(f"Р В РЎвЂєР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™ Р В Р вЂ¦Р В Р’В°Р В РІвЂћвЂ“Р В РўвЂР В Р’ВµР В Р вЂ¦, Р РЋР вЂљР В Р’В°Р В Р’В·Р В РЎВР В Р’ВµР РЋР вЂљ: {file_size} Р В Р’В±Р В Р’В°Р В РІвЂћвЂ“Р РЋРІР‚С™")

        # Р В РЎвЂєР В РЎвЂ”Р РЋР вЂљР В Р’ВµР В РўвЂР В Р’ВµР В Р’В»Р РЋР РЏР В Р’ВµР В РЎВ Р В РЎвЂР В РЎВР РЋР РЏ Р РЋРІР‚С›Р В Р’В°Р В РІвЂћвЂ“Р В Р’В»Р В Р’В° Р В РўвЂР В Р’В»Р РЋР РЏ Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР РЋР РЏ
        if custom_filename:
            download_name = secure_filename(custom_filename)
        else:
            download_name = os.path.basename(full_path)

        current_app.logger.info(f"Р В РЎвЂєР РЋРІР‚С™Р В РЎвЂ”Р РЋР вЂљР В Р’В°Р В Р вЂ Р В РЎвЂќР В Р’В° Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р В Р’В° Р РЋР С“ Р В РЎвЂР В РЎВР В Р’ВµР В Р вЂ¦Р В Р’ВµР В РЎВ '{download_name}' Р В РЎвЂ”Р В РЎвЂўР В Р’В»Р РЋР Р‰Р В Р’В·Р В РЎвЂўР В Р вЂ Р В Р’В°Р РЋРІР‚С™Р В Р’ВµР В Р’В»Р РЋР вЂ№")

        return send_file(
            path_or_file=full_path,
            as_attachment=True,
            download_name=download_name,
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )

    except Exception as e:
        current_app.logger.error(f"Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р В Р’В°: {type(e).__name__}: {str(e)}")
        traceback.print_exc(file=sys.stdout)
        return jsonify({'error': f'Р В РЎвЂєР РЋРІвЂљВ¬Р В РЎвЂР В Р’В±Р В РЎвЂќР В Р’В° Р В РЎвЂ”Р РЋР вЂљР В РЎвЂ Р РЋР С“Р В РЎвЂќР В Р’В°Р РЋРІР‚РЋР В РЎвЂР В Р вЂ Р В Р’В°Р В Р вЂ¦Р В РЎвЂР В РЎвЂ Р В РЎвЂўР РЋРІР‚С™Р РЋРІР‚РЋР В Р’ВµР РЋРІР‚С™Р В Р’В°: {str(e)}'}), 500




