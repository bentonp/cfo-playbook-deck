**Created:** 2026-05-13
**Updated:** 2026-05-13
**Status:** **SHELVED.** Decision 2026-05-13 (Benton): stay on Google Sheets. Supabase + point-in-time backup are not worth the complexity for current scale and use cases. Replace with a simpler backup mechanism (TBD). Keeping this doc as a reference if the math changes later (e.g., N > 500, multi-source surveys, ad-hoc SQL pressure from Jason).

# Supabase Handoff — Shelved

This documents the migration path from Google Sheet / xlsx to Supabase that we discussed but **decided not to pursue right now**. Pipeline reads xlsx today and will continue to.

Today's flow (KISS):
```
Google Sheet → manual xlsx export → pipeline/data.py → charts + content → deck.html
```

Target flow (future):
```
Google Sheet → Apps Script trigger → Supabase responses table → pipeline/data.py → charts + content → deck.html
```

The pipeline-first architecture means **only `pipeline/data.py` changes** — every downstream piece (charts.py, content.py, render_html.py, templates) is data-source agnostic.

---

## Trigger conditions — when to flip the switch

Any one of these:
- N ≥ 200 completed responses (statistical power for segment cuts becomes meaningful)
- Jason or Keith asking for an ad-hoc cut that's tedious in a spreadsheet (e.g., "show me only PE-backed >$100M who picked Q15 option X")
- SEI or VCFO event tranche adds >100 responses in a single push
- More than one analyst editing the sheet concurrently (sheet integrity risk)

Until then: spreadsheet is fine. Don't migrate prematurely.

---

## Target schema

Three tables in a `cfo_survey` schema (new Crossvine Supabase project, NOT PGCIS-shared).

### `responses`
Append-only. One row per (session, question) answer.

| column | type | notes |
|--------|------|-------|
| id | uuid | primary key |
| session_id | text | from form |
| question_id | text | Q1–Q17 (stable codes) |
| answer_value | text | for multiselect: serialized JSON array |
| status | text | `'completed'` or `'partial'` |
| answered_at | timestamptz | from form submit time |
| superseded_at | timestamptz | NULL = current answer; set when respondent re-answers |
| data_quality_flags | jsonb | `["empty_row", "test_response", ...]` |
| imported_from | text | `'sheet'`, `'manual_xlsx'`, `'apps_script'` |
| imported_at | timestamptz | now() at import time |

### `respondents`
One row per session_id. Computed/derived.

| column | type | notes |
|--------|------|-------|
| session_id | text | primary key |
| name | text | |
| email | text | |
| company | text | |
| role | text | from Q1 (normalized via `roles` lookup) |
| revenue_band | text | from Q2 (normalized) |
| ownership | text | from Q2b (normalized) |
| status | text | `'completed'` / `'partial'` |
| first_seen_at | timestamptz | |
| last_seen_at | timestamptz | |

### `snapshots`
Point-in-time backups per import run.

| column | type | notes |
|--------|------|-------|
| id | uuid | |
| ran_at | timestamptz | |
| source | text | `'sheet_daily_cron'`, `'manual_xlsx'`, etc. |
| row_count | integer | completed |
| partial_count | integer | |
| xlsx_blob | bytea | full xlsx export |
| responses_json | jsonb | full responses table dump |

---

## Migration steps (when triggered)

1. **Provision Supabase project.** New Crossvine-owned project (clean billing). Region us-east-1. Credentials → 1Password (Ado account).
2. **Apply migrations.** `responses`, `respondents`, `snapshots`. Index `session_id`, `question_id`, `status`, `answered_at`.
3. **Build importer.** Pulls live sheet via Sheets API (`gsheets_get_values`), upserts into `responses` by `(session_id, question_id)`. Sets `superseded_at` on prior version when a new value arrives. Daily cron.
4. **Reconcile against current xlsx.** First run: import `cfo-survey-results-2026-04-20.xlsx` as snapshot #1 (`source='manual_xlsx'`). Then import live sheet. Diff completed-row counts.
5. **Swap `pipeline/data.py`.** Replace `load_data()` with a Postgres query. Same return signature: `(done, partials_only)` lists of dicts. **Nothing downstream changes.**
6. **Reconciliation gate.** Re-run pipeline. Compare deck output to last known-good deck. Headline numbers should match within ±1pt. If not, investigate (likely blank-row stripping or partial-vs-completed inclusion rules).
7. **Snapshot cron.** After each importer run, write a `snapshots` row. 30-day retention hot; older → cold storage (Drive folder).

---

## What stays the same

- `pipeline/charts.py` — unchanged
- `pipeline/content.py` — unchanged
- `pipeline/render_html.py` — unchanged
- All Apr 29 wording locks
- The deck still rebuilds in ~5 seconds via `python -m pipeline.render_html`

Pipeline-first architecture is what makes this swap cheap. Don't pay the cost until the trigger fires.
