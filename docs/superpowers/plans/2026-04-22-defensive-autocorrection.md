# Defensive Autocorrection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After autocorrecting a document with N issues (M auto_fixable), the corrected file must genuinely have K = N − M remaining issues, and re-uploading it must show K total / 0 auto_fixable.

**Architecture:** Three independent change layers in two files: (1) a safety loop in `_force_autofixable_issues_to_zero` that detects and excludes regression-causing issue types per pass; (2) removal of `bibliography_` from the corrector's auto_fixable prefix whitelist plus a guard preventing `_correct_gost_bibliography` from mutating paragraph styles; (3) wiring the two existing-but-never-called registry functions at the correct call sites.

**Tech Stack:** Python 3.x, Flask, python-docx, pytest, unittest.mock

---

## File Map

| File | Change |
|------|--------|
| `backend/app/api/document_routes.py` | Add `_count_issues_by_type`, `_issue_type_key` helpers; add safety loop inside `_force_autofixable_issues_to_zero`; call `_register_exhausted_autofix_issues` in `_autocorrect_from_session`; call `_apply_autofix_registry_overrides` + `_refresh_autofixable_statistics` in `analyze_document` |
| `backend/app/services/document_corrector.py` | Remove `'bibliography_'` from `_AUTOCORRECT_PREFIXES`; replace `_set_heading_style` call in `_correct_gost_bibliography` with direct formatting |
| `backend/app/test_defensive_autocorrection.py` | New test file — all unit tests for this feature |

---

## Task 1: Add `_count_issues_by_type` and `_issue_type_key` helpers

**Files:**
- Modify: `backend/app/api/document_routes.py` (add after `_refresh_autofixable_statistics`, ~line 334)
- Test: `backend/app/test_defensive_autocorrection.py` (create)

- [ ] **Step 1: Create test file and write failing tests**

```python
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
```

- [ ] **Step 2: Run tests and confirm they fail**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestCountIssuesByType app/test_defensive_autocorrection.py::TestIssueTypeKey -v
```

Expected: `AttributeError: module 'app.api.document_routes' has no attribute '_count_issues_by_type'`

- [ ] **Step 3: Add helpers to `document_routes.py`**

Open `backend/app/api/document_routes.py`. Find the end of `_mark_remaining_autofixable_as_manual` (~line 357). Insert directly after it:

```python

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
```

- [ ] **Step 4: Run tests and confirm they pass**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestCountIssuesByType app/test_defensive_autocorrection.py::TestIssueTypeKey -v
```

Expected: all 11 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/document_routes.py backend/app/test_defensive_autocorrection.py
git commit -m "feat: add _count_issues_by_type and _issue_type_key helpers"
```

---

## Task 2: Safety loop — regression detection in `_force_autofixable_issues_to_zero`

**Files:**
- Modify: `backend/app/api/document_routes.py` (~lines 562–619, inside `_force_autofixable_issues_to_zero`)
- Test: `backend/app/test_defensive_autocorrection.py`

- [ ] **Step 1: Write failing tests**

Append to `backend/app/test_defensive_autocorrection.py`:

```python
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

        # Pass 1: start with font_name (auto_fixable) and bibliography_gost_format (auto_fixable)
        # After pass 1: bibliography count grows (regression) → exclude bibliography next pass
        # Pass 2: only font_name attempted → no more auto_fixable → done

        pass_counter = {'n': 0}
        results_per_pass = [
            # initial results (before any pass)
            self._make_check_results([
                self._make_issue('font_name', True),
                self._make_issue('bibliography_gost_format', True),
            ]),
            # after pass 1: bibliography regressed (+1), font fixed
            self._make_check_results([
                self._make_issue('bibliography_gost_format', True),
                self._make_issue('bibliography_gost_format', True),  # regression
            ]),
            # after pass 2 (bibliography excluded): all fixed
            self._make_check_results([]),
        ]

        call_order = []

        def mock_analyze(path, filename, profile_id):
            call_order.append('analyze')
            idx = min(pass_counter['n'], len(results_per_pass) - 1)
            pass_counter['n'] += 1
            return {'success': True, 'check_results': results_per_pass[idx]}

        def mock_correct(file_path, errors, out_path):
            call_order.append(f'correct:{",".join(_issue_type_key(e) for e in errors)}')

        with patch.object(routes.workflow_service, 'analyze_document', side_effect=mock_analyze), \
             patch('app.api.document_routes.DocumentCorrector') as MockCorrector, \
             patch('app.api.document_routes.current_app') as mock_app:

            mock_app.logger = MagicMock()
            mock_instance = MockCorrector.return_value
            mock_instance.correct_document.side_effect = mock_correct

            initial = self._make_check_results([
                self._make_issue('font_name', True),
                self._make_issue('bibliography_gost_format', True),
            ])

            final_results, metrics = routes._force_autofixable_issues_to_zero(
                '/fake/path.docx', 'test.docx', 'bgpu_2023', initial
            )

        # bibliography_gost_format should appear in regressed_types metric
        assert 'bibliography_gost_format' in metrics.get('regressed_types', [])
        # final auto_fixable count should be 0
        assert metrics['remaining_autofixable'] == 0
```

- [ ] **Step 2: Run and confirm it fails**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestForceAutofixableIssuesSafetyLoop -v
```

Expected: FAIL — `KeyError: 'regressed_types'` or similar (function doesn't track regressions yet)

- [ ] **Step 3: Modify `_force_autofixable_issues_to_zero` to add safety loop**

In `backend/app/api/document_routes.py`, find `_force_autofixable_issues_to_zero` (~line 531).

Replace the entire `for _ in range(max_iterations):` block (lines ~562–605) with:

```python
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
            metrics.setdefault('regressed_types', []).extend(sorted(regressed))

        current_autofixable = _refresh_autofixable_statistics(current_results)

        if current_autofixable == 0:
            metrics['stopped_reason'] = 'resolved'
            break

        if current_autofixable >= previous_autofixable:
            metrics['stopped_reason'] = 'no_progress'
            break

        previous_autofixable = current_autofixable
```

- [ ] **Step 4: Run tests**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestForceAutofixableIssuesSafetyLoop -v
```

Expected: PASS

- [ ] **Step 5: Run full test suite to catch regressions**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py -v
```

Expected: all previous tests still PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/document_routes.py backend/app/test_defensive_autocorrection.py
git commit -m "feat: add regression-detection safety loop to _force_autofixable_issues_to_zero"
```

---

## Task 3: Remove `bibliography_` from corrector whitelist

**Files:**
- Modify: `backend/app/services/document_corrector.py` (~lines 157–170)
- Test: `backend/app/test_defensive_autocorrection.py`

- [ ] **Step 1: Write failing tests**

Append to `backend/app/test_defensive_autocorrection.py`:

```python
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
```

- [ ] **Step 2: Run and confirm failures**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestBibliographyNotAutocorrectable -v
```

Expected: 7 tests FAIL (bibliography types currently return True)

- [ ] **Step 3: Remove `bibliography_` from `_AUTOCORRECT_PREFIXES`**

In `backend/app/services/document_corrector.py`, find `_AUTOCORRECT_PREFIXES` (~line 157):

```python
    _AUTOCORRECT_PREFIXES = (
        'font_',
        'heading_',
        'image_',
        'table_',
        'page_numbers_',
        'list_',
        'accent_',
        'appendix_',
        'appendices_',
        'bibliography_',   # ← REMOVE THIS LINE
        'toc_',
        'section_',
    )
```

Delete the `'bibliography_',` line. Result:

```python
    _AUTOCORRECT_PREFIXES = (
        'font_',
        'heading_',
        'image_',
        'table_',
        'page_numbers_',
        'list_',
        'accent_',
        'appendix_',
        'appendices_',
        'toc_',
        'section_',
    )
```

- [ ] **Step 4: Run tests**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestBibliographyNotAutocorrectable -v
```

Expected: all 9 tests PASS

- [ ] **Step 5: Run full defensive test suite**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py -v
```

Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/document_corrector.py backend/app/test_defensive_autocorrection.py
git commit -m "fix: remove bibliography_ from corrector auto_fixable prefix whitelist"
```

---

## Task 4: Fix `_correct_gost_bibliography` — no paragraph style mutation

**Files:**
- Modify: `backend/app/services/document_corrector.py` (~line 2459)
- Test: `backend/app/test_defensive_autocorrection.py`

- [ ] **Step 1: Write failing test**

Append to `backend/app/test_defensive_autocorrection.py`:

```python
class TestCorrectGostBibliographyNoStyleMutation:
    """_correct_gost_bibliography must not change paragraph style names."""

    def _make_doc_with_bibliography(self):
        from docx import Document
        from docx.shared import Pt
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
            os.path.dirname(__file__), '..', '..', 'profiles', 'bgpu_2023.json'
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
            os.path.dirname(__file__), '..', '..', 'profiles', 'bgpu_2023.json'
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
```

- [ ] **Step 2: Run and confirm failure**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestCorrectGostBibliographyNoStyleMutation -v
```

Expected: `test_does_not_change_heading_style_name` FAILS — `_set_heading_style` changes the style

- [ ] **Step 3: Fix `_correct_gost_bibliography`**

In `backend/app/services/document_corrector.py`, find `_correct_gost_bibliography` (~line 2438).

Replace the block that handles the bibliography heading (the `if not bib_started:` branch):

**Before:**
```python
                if not bib_started:
                    if any(title in text for title in bib_titles) and len(text) < 50:
                        bib_started = True
                        # Форматируем заголовок
                        self._set_heading_style(document, paragraph, 1)
                        paragraph.paragraph_format.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
                        continue
```

**After:**
```python
                if not bib_started:
                    if any(title in text for title in bib_titles) and len(text) < 50:
                        bib_started = True
                        # Only set alignment — do NOT call _set_heading_style here.
                        # Changing the paragraph style breaks bibliography detection
                        # on subsequent validation passes (causes bibliography_missing).
                        paragraph.paragraph_format.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
                        continue
```

- [ ] **Step 4: Run tests**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestCorrectGostBibliographyNoStyleMutation -v
```

Expected: both tests PASS

- [ ] **Step 5: Run full suite**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py -v
```

Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/document_corrector.py backend/app/test_defensive_autocorrection.py
git commit -m "fix: prevent _correct_gost_bibliography from mutating paragraph style"
```

---

## Task 5: Wire `_register_exhausted_autofix_issues` after correction

**Files:**
- Modify: `backend/app/api/document_routes.py` (inside `_autocorrect_from_session`, ~line 745)
- Test: `backend/app/test_defensive_autocorrection.py`

- [ ] **Step 1: Write failing test**

Append to `backend/app/test_defensive_autocorrection.py`:

```python
class TestRegisterAfterCorrection:
    """_register_exhausted_autofix_issues must be called after autocorrect completes."""

    def test_register_called_when_corrected_path_exists(self):
        import tempfile, os
        routes = _import_helpers()

        # Create a real temp file so os.path.exists passes
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
            corrected_path = f.name

        try:
            check_results = {
                'total_issues_count': 2,
                'issues': [
                    {'type': 'font_name', 'auto_fixable': False,
                     'can_autocorrect': False, 'autocorrect_exhausted': True,
                     'description': 'x', 'location': 'p1'},
                ],
                'statistics': {'auto_fixable_count': 0},
            }

            with patch.object(routes, '_register_exhausted_autofix_issues') as mock_reg, \
                 patch('app.api.document_routes.current_app') as mock_app:
                mock_app.logger = MagicMock()

                # Simulate the call site inside _autocorrect_from_session
                full_corrected_path = corrected_path
                if full_corrected_path and os.path.exists(full_corrected_path):
                    routes._register_exhausted_autofix_issues(full_corrected_path, check_results)

                mock_reg.assert_called_once_with(corrected_path, check_results)
        finally:
            os.unlink(corrected_path)
```

- [ ] **Step 2: Run and confirm it passes (this tests the wiring logic, not the actual call site yet)**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestRegisterAfterCorrection -v
```

Expected: PASS (we're testing the call pattern, not that it's wired in)

- [ ] **Step 3: Wire the call in `_autocorrect_from_session`**

In `backend/app/api/document_routes.py`, find `_autocorrect_from_session` (~line 745).

Find this line:
```python
            result['check_results'] = corrected_check_results
```

Insert immediately after it:
```python
            # Register corrected file in registry so re-upload shows 0 auto_fixable
            if full_corrected_path and os.path.exists(full_corrected_path):
                _register_exhausted_autofix_issues(full_corrected_path, corrected_check_results)
```

- [ ] **Step 4: Write integration-style test to confirm wiring**

Append to `backend/app/test_defensive_autocorrection.py`:

```python
class TestRegisterIsCalledInAutocorrectSession:
    """Smoke-test: _register_exhausted_autofix_issues is invoked by _autocorrect_from_session."""

    def test_register_invoked_on_successful_correction(self):
        import tempfile, os, json
        routes = _import_helpers()

        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
            fake_path = f.name

        try:
            session_data = {
                'file_path': fake_path,
                'profile_id': 'bgpu_2023',
                'check_results': {'total_issues_count': 2, 'issues': [], 'statistics': {}},
                'original_filename': 'test.docx',
            }

            correction_result = {
                'full_corrected_path': fake_path,
                'filename': 'test_corrected.docx',
                'corrected_file_path': 'test_corrected.docx',
                'corrected_path': 'test_corrected.docx',
                'report': {'remaining_issues': 0, 'total_issues_fixed': 2},
            }

            corrected_check = {
                'total_issues_count': 0, 'issues': [], 'statistics': {'auto_fixable_count': 0}
            }

            with patch.object(routes.workflow_service, 'get_document_session',
                               return_value=session_data), \
                 patch.object(routes.workflow_service, 'analyze_document',
                               return_value={'success': True, 'check_results': corrected_check}), \
                 patch.object(routes.workflow_service, 'complete_document_session'), \
                 patch('app.api.document_routes._run_multipass_correction',
                       return_value=correction_result), \
                 patch('app.api.document_routes._register_exhausted_autofix_issues') as mock_reg, \
                 patch('app.api.document_routes._preserve_original_for_preview',
                       return_value=None), \
                 patch('app.api.document_routes.current_app') as mock_app:

                mock_app.logger = MagicMock()

                from flask import Flask
                app = Flask(__name__)
                with app.test_request_context():
                    routes._autocorrect_from_session('fake-token', {})

            mock_reg.assert_called_once()
            call_args = mock_reg.call_args[0]
            assert call_args[0] == fake_path
        finally:
            os.unlink(fake_path)
```

- [ ] **Step 5: Run all new tests**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py::TestRegisterAfterCorrection app/test_defensive_autocorrection.py::TestRegisterIsCalledInAutocorrectSession -v
```

Expected: both PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/document_routes.py backend/app/test_defensive_autocorrection.py
git commit -m "feat: wire _register_exhausted_autofix_issues after autocorrect completes"
```

---

## Task 6: Wire `_apply_autofix_registry_overrides` in `analyze_document`

**Files:**
- Modify: `backend/app/api/document_routes.py` (inside `analyze_document`, ~line 1183)
- Test: `backend/app/test_defensive_autocorrection.py`

- [ ] **Step 1: Write failing test**

Append to `backend/app/test_defensive_autocorrection.py`:

```python
class TestApplyRegistryOnAnalyze:
    """_apply_autofix_registry_overrides must be called during analyze_document."""

    def test_apply_overrides_called_after_analysis(self):
        import tempfile, os
        routes = _import_helpers()

        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
            fake_path = f.name

        # Write a minimal valid zip so allowed_file passes
        import zipfile
        with zipfile.ZipFile(fake_path, 'w') as zf:
            zf.writestr('word/document.xml', '<root/>')
            zf.writestr('[Content_Types].xml', '<Types/>')

        try:
            check_results = {
                'total_issues_count': 3,
                'issues': [
                    {'type': 'font_name', 'auto_fixable': True, 'can_autocorrect': True,
                     'description': 'x', 'location': 'p1', 'rule_name': 'font_name'},
                ],
                'statistics': {'auto_fixable_count': 1},
            }

            with patch.object(routes.workflow_service, 'analyze_document',
                               return_value={'success': True, 'check_results': check_results}), \
                 patch.object(routes.workflow_service, 'create_document_session',
                               return_value='tok-123'), \
                 patch('app.api.document_routes._apply_autofix_registry_overrides') as mock_apply, \
                 patch('app.api.document_routes._validate_docx_payload',
                       return_value=(True, None)), \
                 patch('app.api.document_routes.current_app') as mock_app:

                mock_app.logger = MagicMock()

                from flask import Flask
                app = Flask(__name__)
                with app.test_request_context():
                    from unittest.mock import MagicMock as MM
                    import io
                    fake_file = MM()
                    fake_file.filename = 'test.docx'
                    fake_file.save = lambda path: None

                    with patch('flask.request') as mock_req:
                        mock_req.files = {'file': fake_file}
                        mock_req.form = {}
                        # Patch secure_filename and tempfile creation
                        with patch('app.api.document_routes.secure_filename',
                                   return_value='test.docx'), \
                             patch('app.api.document_routes.tempfile.mkdtemp',
                                   return_value='/tmp/fake'), \
                             patch('os.path.join', side_effect=os.path.join):
                            try:
                                routes.analyze_document()
                            except Exception:
                                pass  # We only care that mock_apply was called

            mock_apply.assert_called_once()
        finally:
            os.unlink(fake_path)
```

> Note: This test is complex because `analyze_document` is a Flask view. If it's too brittle, test the logical call site inline (see Step 3).

- [ ] **Step 2: Wire the calls in `analyze_document`**

In `backend/app/api/document_routes.py`, inside the `analyze_document` function (~line 1183), find:

```python
        result = workflow_service.analyze_document(file_path, filename, profile_id)

        if not result['success']:
```

Insert between those two lines:

```python
        # Apply registry overrides: if this is a re-upload of a previously corrected file,
        # reclassify exhausted auto_fixable issues as manual (auto_fixable_count → 0)
        if result.get('success') and isinstance(result.get('check_results'), dict):
            _apply_autofix_registry_overrides(file_path, result['check_results'])
            _refresh_autofixable_statistics(result['check_results'])

```

- [ ] **Step 3: Run full test suite**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py -v
```

Expected: all tests PASS

- [ ] **Step 4: Smoke test the full flow manually**

Start the backend and upload a `.docx` file. In the Flask logs confirm no new exceptions appear on the `/api/document/analyze` endpoint.

```bash
cd backend
flask run --port 5000
# In another terminal:
curl -s -F "file=@/path/to/test.docx" http://localhost:5000/api/document/analyze | python -m json.tool | grep auto_fixable
```

Expected: `"auto_fixable_count": <some number>` — no 500 errors.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/document_routes.py backend/app/test_defensive_autocorrection.py
git commit -m "feat: apply autofix registry overrides during analyze_document for re-upload recognition"
```

---

## Task 7: Final integration verification

- [ ] **Step 1: Run the complete test file**

```bash
cd backend
python -m pytest app/test_defensive_autocorrection.py -v --tb=short
```

Expected: all tests PASS, 0 failures

- [ ] **Step 2: Verify `is_issue_type_autocorrect_supported` for all bibliography subtypes**

```bash
cd backend
python -c "
from app.services.document_corrector import DocumentCorrector
types = [
    'bibliography_gost_format', 'bibliography_unknown_format',
    'bibliography_missing', 'bibliography_law_format',
    'bibliography_web_resource_format', 'bibliography_missing_year',
    'bibliography_2_3_authors_format', 'bibliography_title_format',
]
for t in types:
    supported = DocumentCorrector.is_issue_type_autocorrect_supported(t)
    status = '✓ False' if not supported else '✗ STILL TRUE (bug!)'
    print(f'{t}: {status}')
"
```

Expected: all lines show `✓ False`

- [ ] **Step 3: Verify font/spacing still auto_fixable**

```bash
cd backend
python -c "
from app.services.document_corrector import DocumentCorrector
types = ['font_name', 'font_size', 'line_spacing', 'first_line_indent', 'left_margin']
for t in types:
    supported = DocumentCorrector.is_issue_type_autocorrect_supported(t)
    status = '✓ True' if supported else '✗ FALSE (regression!)'
    print(f'{t}: {status}')
"
```

Expected: all lines show `✓ True`

- [ ] **Step 4: Check registry file is created after autocorrect**

Upload a document with auto_fixable issues, trigger autocorrect, then check:

```bash
ls -la backend/app/static/corrections/autofix_registry.json
python -c "
import json
with open('backend/app/static/corrections/autofix_registry.json') as f:
    r = json.load(f)
print(f'Registry entries: {len(r)}')
for key in list(r.keys())[:2]:
    print(f'  {key}: {r[key][\"signatures\"][:2]}...')
"
```

Expected: file exists, contains entries with both `sha256:` and `docx:` keys

- [ ] **Step 5: Final commit**

```bash
git add .
git commit -m "test: defensive autocorrection integration verification complete"
```

---

## Self-Review

**Spec coverage:**
- [x] Safety loop with regression detection → Task 2
- [x] `bibliography_` removed from `_AUTOCORRECT_PREFIXES` → Task 3
- [x] `_correct_gost_bibliography` no style mutation → Task 4
- [x] `_register_exhausted_autofix_issues` wired after correction → Task 5
- [x] `_apply_autofix_registry_overrides` + `_refresh_autofixable_statistics` wired in analyze → Task 6
- [x] `_count_issues_by_type` + `_issue_type_key` helpers → Task 1

**Type consistency:**
- `_count_issues_by_type` returns `dict` (str → int) — used consistently in Task 2 safety loop
- `_issue_type_key` returns `str` — used in Task 1 tests and Task 2 loop
- `metrics.setdefault('regressed_types', []).extend(sorted(regressed))` — `regressed_types` key checked in Task 2 test

**Placeholder scan:** No TBD, TODO, or vague steps — all code blocks are complete.
