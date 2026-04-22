# Diagnostic Script Design

**Date:** 2026-04-22  
**Topic:** `backend/diagnose.py` — transparent validation/correction debugger

## Goal

A single CLI script that runs a .docx file through the full validation → correction → re-validation pipeline and produces a structured text report. The user pastes or shares this report so the developer can immediately see what failed and where, without guessing.

## Non-Goals

- No changes to `ValidationEngine`, `DocumentCorrector`, or any existing service
- No Flask app context required
- Does not modify the original file

## Architecture

**File:** `backend/diagnose.py`  
**Run from:** `backend/` directory  
**Command:** `python diagnose.py document.docx [> dump.txt]`

```
diagnose.py
  ├─ sys.path setup (import app.* without Flask)
  ├─ MemoryHandler (capture all logging output)
  ├─ Section 1: Pre-correction validation
  │    └─ ValidationEngine.validate_document()
  ├─ Section 2: Correction log
  │    └─ DocumentCorrector on a temp copy of the file
  ├─ Section 3: Post-correction validation
  │    └─ ValidationEngine.validate_document() on corrected copy
  └─ Section 4: Diff summary (fixed / new / remaining)
```

## Output Format

```
=== DIAGNOSTIC REPORT ===
File: document.docx  |  Size: X MB  |  Date: YYYY-MM-DD HH:MM:SS

=== [1] PRE-CORRECTION VALIDATION ===
TOTAL: N issues  (CRITICAL: X | WARNING: Y | INFO: Z)
[CRITICAL] <issue_code> — <location>
  actual: <value>  |  expected: <value>
...

=== [2] CORRECTION LOG ===
Pass N/M:
  ✓ <action> fixed  @ <location>  (<old> → <new>)
  ✗ <action> FAILED @ <location>  — <error>
  <traceback if present>
...

=== [3] POST-CORRECTION VALIDATION ===
TOTAL: N issues remaining  (CRITICAL: X | WARNING: Y | INFO: Z)
...

=== [4] DIFF SUMMARY ===
Fixed:     N issues
New bugs:  N (issues introduced by correction)
Remaining: N issues

NOT FIXED:
  <issue_code> @ <location> — reason from section [2]
```

## Key Implementation Details

- **Temp file:** `shutil.copy` to `tempfile.mkdtemp()` before running corrector; cleaned up after
- **Logging capture:** `logging.handlers.MemoryHandler` flushed to a list, printed in section [2]
- **No dry-run needed:** corrector runs on temp copy, original is safe
- **Tracebacks:** `traceback.format_exc()` captured around corrector call and printed inline
- **Exit code:** 0 if no CRITICAL issues remain, 1 otherwise (useful for scripting)

## Files Touched

| File | Change |
|------|--------|
| `backend/diagnose.py` | New file (created) |

No other files are modified.
