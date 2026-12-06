# Baseline test report (ENG-000)

**خلاصهٔ فارسی:** تست‌ها روی یک clone تازه از commit 702dc09 با محیط تمیز اجرا شدند: ۱۷۰ تست پاس. این تست‌ها ساختگی‌اند و همان نویسندهٔ کد نوشته است؛ اعتبار بازار را نشان نمی‌دهند.

| Item | Value |
|---|---|
| commit | 702dc09c9ea72bce8469d0c7d5c6e1a6b767c926 |
| run time | 2026-12-06 00:26:47 UTC (clone date printed by the command) |
| machine | the owner's Mac; commands written by the AI, run and pasted by the owner |
| Python | 3.13.7 |
| procedure | git clone of the public repository into a temporary folder; python3 -m venv; pip install -r requirements-lock.txt; python -m pytest -q; temporary folder removed |
| installed packages | 39; sorted freeze compared with the sorted lock file (case-folded): no difference; freeze sha256 prefix 8d8417dd39d0eeda |
| result | 170 passed in 34.45 s (wall time 34.9 s) |

## Comparison with other reports
- Owner terminal, 2026-12-01 (roadmap): 170 passed. Recorded as carried, not re-seen.
- Earlier local runs in the project virtual environment: 170 passed in 3.50 s and 4.85 s. The 34 s of this run was not investigated.

## Limits
- The tests are synthetic and were written by the same author as the code; they are not independent evidence of correct market behaviour.
- Warnings-as-errors, coverage, property tests and mutation tests were not run.
- Behaviour with pandas 3 was not tested; requirements.txt pins pandas below 3.
- No workflow runs these tests; this report is a one-time manual run.
- Individual test names were not collected in this run.
