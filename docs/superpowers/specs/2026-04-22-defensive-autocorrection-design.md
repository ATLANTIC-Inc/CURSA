# Defensive Autocorrection — Design Spec

**Date:** 2026-04-22  
**Status:** Approved  
**Scope:** Backend only — `document_routes.py`, `document_corrector.py`

---

## Problem Statement

When the system finds N issues (M marked `auto_fixable`) and the user triggers autocorrection:

1. **In-session result** may show wrong counts — corrector creates new violations while fixing others (e.g. `bibliography_missing +1`, `Пробел между инициалами +2`)
2. **Re-upload of corrected file** shows N issues and M auto_fixable again — registry functions `_register_exhausted_autofix_issues` and `_apply_autofix_registry_overrides` are defined but never called
3. **Quality gate fires fallback** too often because the corrector is not defensive about regressions

**Required guarantee:** After autocorrection, the corrected `.docx` file must genuinely have K = N − M remaining issues when re-validated. Re-uploading the corrected file must show K total and 0 auto_fixable.

---

## Architecture

Three independent change layers:

```
[1] SAFETY LOOP
    Per correction pass: track issues by type before → apply → re-validate →
    if regressions detected for type T: exclude T from next pass

[2] BIBLIOGRAPHY CORRECTOR FIX
    _correct_gost_bibliography: fix formatting only (alignment, font, spacing)
    Never mutate run text — prevents Пробел между инициалами / Порядок фамилии regressions
    Remove 'bibliography_' from _AUTOCORRECT_PREFIXES (blanket prefix is wrong)
    Add only provably-safe subtypes to explicit whitelist

[3] REGISTRY WIRING
    After correction  → _register_exhausted_autofix_issues(corrected_path, results)
    During analyze    → _apply_autofix_registry_overrides(file_path, results)
```

---

## Components

### 1. Safety loop — `_force_autofixable_issues_to_zero` (document_routes.py)

Add `_count_issues_by_type(check_results) -> dict[str, int]` helper that counts issues grouped by `type` or `rule_name` field.

In each iteration of `_force_autofixable_issues_to_zero`:
```python
before_by_type = _count_issues_by_type(current_results)
# ... apply correction ...
after_by_type  = _count_issues_by_type(refreshed)
regressed = {t for t in after_by_type if after_by_type[t] > before_by_type.get(t, 0)}
if regressed:
    # remove regressed types from pending_autofixable for next iteration
    pending_autofixable = [e for e in pending_autofixable
                           if _issue_type_key(e) not in regressed]
```

`_issue_type_key(issue)` returns `issue.get('type') or issue.get('rule_name', '')`.

If `regressed` is non-empty on first iteration and the complete pass is worse than the original, stop — do not apply further corrections of those types.

### 2. Bibliography corrector fix — `document_corrector.py`

**`_AUTOCORRECT_PREFIXES`**: remove `'bibliography_'`.

**`_AUTOCORRECT_EXACT`** (new set, merges with existing `_AUTOCORRECT_EXACT`):
```python
_AUTOCORRECT_EXACT = {
    ...existing...,
    'bibliography_format',   # alignment + font only, no text mutation
}
```

Subtypes that stay `auto_fixable=False` (corrector cannot safely fix content):
- `bibliography_gost_format`
- `bibliography_unknown_format`
- `bibliography_missing`
- `bibliography_law_format`
- `bibliography_web_resource_format`
- `bibliography_2_3_authors_format`
- `bibliography_missing_year`
- `bibliography_title_format`

**`_correct_gost_bibliography`**: add guard — never call `paragraph.text = ...` or mutate any `run.text`. Only set `pf.alignment`, `pf.first_line_indent`, `pf.left_indent`, `run.font.name`, `run.font.size`. Add comment explaining why text mutation is prohibited.

### 3. Registry wiring — `document_routes.py`

**In `_autocorrect_from_session`**, after `result['check_results'] = corrected_check_results`:
```python
if full_corrected_path and os.path.exists(full_corrected_path):
    _register_exhausted_autofix_issues(full_corrected_path, corrected_check_results)
```

**In `analyze_document`**, after `result = workflow_service.analyze_document(...)` and before creating the session token:
```python
if result.get('success') and result.get('check_results'):
    _apply_autofix_registry_overrides(file_path, result['check_results'])
    _refresh_autofixable_statistics(result['check_results'])
```

---

## Data Flow

### New file upload
```
POST /api/document/analyze
  → analyze_document(file_path)
  → _apply_autofix_registry_overrides(file_path, check_results)   # NEW
  → _refresh_autofixable_statistics(check_results)                # NEW
  → return {total_issues_count: N, auto_fixable_count: M}
```

### Autocorrect (in session)
```
POST /api/document/autocorrect
  → multipass correction
  → _force_autofixable_issues_to_zero(corrected_path, results)
      per iteration:
        before_by_type = count issues by type
        apply correction
        re-analyze
        after_by_type  = count issues by type
        regressed_types → excluded from next pass        # NEW
  → _mark_remaining_autofixable_as_manual(results)
  → _register_exhausted_autofix_issues(corrected_path, results)   # NEW
  → return {total_issues_count: K, auto_fixable_count: 0}
```

### Re-upload of corrected file
```
POST /api/document/analyze  (corrected file)
  → analyze_document(file_path)          → K issues found, X auto_fixable
  → _apply_autofix_registry_overrides    → matching signatures → reclassify to manual
  → _refresh_autofixable_statistics      → auto_fixable_count = 0
  → return {total_issues_count: K, auto_fixable_count: 0}
```

---

## Error Handling

| Situation | Behaviour |
|-----------|-----------|
| Registry file missing/corrupt | `_load_autofix_registry` returns `{}`, analysis continues normally |
| Registry write fails | Warning logged, no exception, correction result still returned |
| Regression on first pass, all types regress | Stop correction; `quality_gate_passed` remains `true` if `after <= before` |
| File corrected → opened in Word → resaved | SHA256 changes but content fingerprint stable; registry lookup uses both keys |
| 0 auto_fixable initially | `_force_autofixable_issues_to_zero` returns immediately; `_register_exhausted_autofix_issues` writes empty signatures (no-op) |
| Rollback not possible at file level | Safety loop prevents applying regressive types in subsequent passes; final `total_issues_count` reflects true file state |

---

## Test Cases

### Integration

| ID | Setup | Action | Expected |
|----|-------|--------|----------|
| T1 | N=18, M=6 (font, margins, spacing) | autocorrect | `total=12, auto_fixable=0`; corrected file physically fixed |
| T2 | Corrected file from T1 | analyze (re-upload) | `total=12, auto_fixable=0` |
| T3 | File where bibliography corrector creates +5 regressions | autocorrect | `after_total <= before_total`; no `bibliography_missing` created |
| T4 | T1 corrected file opened in Word, resaved without changes | analyze | `auto_fixable=0` (content fingerprint match) |
| T5 | N=5, M=0 | autocorrect | no degradation; registry not polluted |
| T6 | N=12, M=3; corrector creates +25 on first pass | autocorrect | quality gate does NOT fall back; regression types excluded; `after <= before` |

### Unit

| Target | What |
|--------|------|
| `_apply_autofix_registry_overrides` | File in registry → issues with matching signatures reclassified; unmatched issues unchanged |
| `_register_exhausted_autofix_issues` | Saves both `sha256:` and `docx:` keys; existing entry overwritten |
| `_count_issues_by_type` | Correct grouping by `type` field with fallback to `rule_name` |
| `_correct_gost_bibliography` | Does not mutate `run.text`; only sets formatting properties |
| Safety loop | Regressed types excluded from pass N+1; non-regressed types continue |

---

## Out of Scope

- Fixing GOST content validation for bibliography (author format, year, etc.) — this is a separate validator improvement task
- Frontend changes — display already reads `total_issues_count` and `auto_fixable_count` correctly
- Full coverage of all `bibliography_*` subtypes with a content-aware corrector
