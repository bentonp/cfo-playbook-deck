"""Data loading for the CFO Playbook survey.

Today: reads the xlsx snapshot exported from the consolidated Google Sheet
    https://docs.google.com/spreadsheets/d/1GD4lbtQj2sIyhtF8BhqzKgxKrVRsBvxUt2DypqjRdnk
(owned by benton@crossvine.ai; post-2026-05-25 single-tab schema).

To refresh the deck after new responses land:
    1. File > Download > Microsoft Excel (.xlsx) from the sheet above.
    2. Save as `survey-results/cfo-survey-results-<YYYY-MM-DD>.xlsx`.
    3. Update DEFAULT_XLSX below (or pass an explicit path to load_data).
    4. Run `python -m pipeline.deploy`.

Tomorrow: same interface, swap source to Supabase. The rest of the pipeline
imports `load_data()` and `counts_for()` — nothing downstream cares about the source.
"""

import re
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


# Resolve repo paths relative to this file so the pipeline runs from any cwd.
PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent


def _find_latest_xlsx():
    """Find the most recent xlsx export. Looks in two locations:

    1. `<repo>/data/cfo-survey-results-*.xlsx` — the convention for fresh
       clones of the public repo. The `data/` folder is gitignored.
    2. `<repo>/../cfo-survey-results-*.xlsx` — the vault structure where the
       xlsx sits next to deck-pipeline/ inside survey-results/.

    Returns the most recently modified file, or None if no candidates.
    """
    candidates = []
    for d in [DECK_DIR / "data", DECK_DIR.parent]:
        if d.is_dir():
            candidates.extend(d.glob("cfo-survey-results-*.xlsx"))
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def load_data(xlsx_path: Path = None):
    """Returns (done, partials_only) lists of dicts.

    Post-2026-05-25 consolidation: a single 'Sheet1' tab with unified schema
    holds every respondent. Rows are discriminated by the `status` column.
    Return signature is unchanged so downstream modules need no edits.

    If `xlsx_path` is None, autodiscovers the most recent
    `cfo-survey-results-*.xlsx` in either `<repo>/data/` or `<repo>/../`.
    """
    if xlsx_path is None:
        xlsx_path = _find_latest_xlsx()
        if xlsx_path is None:
            raise FileNotFoundError(
                "No cfo-survey-results-*.xlsx found. Download an xlsx export "
                "from the Google Sheet (see README) and place it in either "
                f"{DECK_DIR / 'data'} or {DECK_DIR.parent}."
            )
    wb = load_workbook(xlsx_path, data_only=True)
    ws = wb["Sheet1"]
    headers = [c.value for c in ws[1]]
    rows = [
        dict(zip(headers, row))
        for row in ws.iter_rows(min_row=2, values_only=True)
        if any(v not in (None, "") for v in row)
    ]
    done = [r for r in rows if r.get("status") == "completed"]
    partials_only = [r for r in rows if r.get("status") == "partial"]
    return done, partials_only


def parse_q2(v):
    """Q2 is stored as 'Revenue: $X; Ownership: Y'. Returns (revenue, ownership)."""
    if not v:
        return None, None
    s = str(v)
    rev = re.search(r"Revenue:\s*([^;]+)", s)
    own = re.search(r"Ownership:\s*([^;]+)", s)
    return (
        rev.group(1).strip() if rev else None,
        own.group(1).strip() if own else None,
    )


def counts_for(pool, key, multiselect=False):
    """Tally the values of `key` across `pool`. Returns (Counter, n).

    n = respondents who answered. For multiselect, n is respondents not selections.
    """
    c = Counter()
    n = 0
    for r in pool:
        v = r.get(key)
        if v in (None, ""):
            continue
        n += 1
        if multiselect:
            for opt in str(v).split(";"):
                opt = opt.strip()
                if opt:
                    c[opt] += 1
        else:
            c[str(v).strip()] += 1
    return c, n
