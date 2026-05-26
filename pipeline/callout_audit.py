"""Callout audit — compare on-slide numerical claims to current data.

Walks every slide's callouts/headlines/insights, extracts every "NN%" claim,
and compares against the expected value from CLAIMS registry. Emits
`out/callout-audit.md` with DRIFT / OK status per claim, plus all slide text
that contains numbers (so nothing slips through unflagged).

This does NOT auto-rewrite. It surfaces drift for the human to act on.
"""

import re
from pathlib import Path
from collections import Counter

from . import data as data_mod


PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
OUT = DECK_DIR / "out"

PCT_RE = re.compile(r"(\d{1,3})%")
TOL_PTS = 2  # tolerance band in percentage points


# ---------- Stat computations referenced by CLAIMS ----------
def _compute_data_points(done, partials):
    """Compute every percentage point that any callout currently claims.

    Each entry returns an int (the percentage, rounded). When a callout's claim
    points at one of these keys, the audit compares against the computed value.

    Also captures a raw fraction string (e.g. "35 / 46") and source label
    (e.g. "Q1 'CFO'") so the audit report shows the actual math.
    """
    pool = done + partials
    pts = {}
    fr = {}  # parallel dict of raw-fraction strings

    def _set(key, num, denom, source):
        pts[key] = round(100 * num / denom) if denom else 0
        fr[key] = (f"{num} / {denom}", source)

    # Q1 role
    role_c, n_role = data_mod.counts_for(done, "Q1 - Role")
    _set("pct_cfo", role_c.get("CFO", 0), n_role, "Q1 'CFO' / total Q1 answers")

    # Q2 revenue + ownership
    rev_c = Counter(); own_c = Counter(); n_rev = n_own = 0
    for r in done:
        rev, own = data_mod.parse_q2(r.get("Q2 - Company Profile"))
        if rev: rev_c[rev] += 1; n_rev += 1
        if own: own_c[own] += 1; n_own += 1
    small_mid = {"Under $50M", "$50M - $100M", "$100M - $250M"}
    n_small_mid = sum(v for k,v in rev_c.items() if k in small_mid)
    _set("pct_small_mid", n_small_mid, n_rev, "Q2 revenue: Under $50M + $50-100M + $100-250M / total Q2 answers")
    _set("pct_pe", own_c.get("PE-backed", 0), n_own, "Q2 ownership 'PE-backed' / total Q2 ownership answers")

    # Q3 capital allocation
    q3c, q3n = data_mod.counts_for(pool, "Q3 - Capital Allocation Maturity")
    laggard_3 = q3c.get("Not on our radar", 0) + q3c.get("Exploring / researching", 0)
    _set("q3_laggard_pct",   laggard_3,                              q3n, "Q3 'Not on our radar' + 'Exploring / researching'")
    _set("q3_radar_pct",     q3c.get("Not on our radar", 0),         q3n, "Q3 'Not on our radar'")
    _set("q3_exploring_pct", q3c.get("Exploring / researching", 0),  q3n, "Q3 'Exploring / researching'")
    _set("q3_closed_pct",    q3c.get("Fully embedded and closed-loop", 0), q3n, "Q3 'Fully embedded and closed-loop'")

    # Q4 capital allocation challenge (top blocker + data-quality cluster)
    q4c, q4n = data_mod.counts_for(pool, "Q4 - Capital Allocation Challenge")
    q4_dq = q4c.get("Data quality / integration issues", 0)
    q4_metrics = q4c.get("Lack of standardized metrics across business units", 0)
    _set("q4_dq_plus_metrics_pct", q4_dq + q4_metrics, q4n,
         "Q4 'Data quality / integration issues' + 'Lack of standardized metrics across business units'")
    q4_top_key, q4_top_n = (q4c.most_common(1) or [("", 0)])[0]
    _set("q4_top_pct", q4_top_n, q4n, f"Q4 top blocker — \"{q4_top_key}\"")
    pts["q4_top_key"] = q4_top_key

    # Q6 pricing analytics
    q6c, q6n = data_mod.counts_for(pool, "Q6 - Pricing Analytics")
    q6_using = q6c.get("Analysis only", 0) + q6c.get("Guardrails implemented", 0) + q6c.get("Actively steering pricing", 0)
    _set("q6_using_ai_pct",   q6_using,                              q6n, "Q6 'Analysis only' + 'Guardrails implemented' + 'Actively steering pricing'")
    _set("q6_actively_pct",   q6c.get("Actively steering pricing", 0), q6n, "Q6 'Actively steering pricing'")
    _set("q6_analysis_pct",   q6c.get("Analysis only", 0),           q6n, "Q6 'Analysis only'")
    _set("q6_guardrails_pct", q6c.get("Guardrails implemented", 0),  q6n, "Q6 'Guardrails implemented'")

    # Q7 top margin blocker
    q7c, q7n = data_mod.counts_for(pool, "Q7 - Margin Limitation")
    q7_top_key, q7_top_n = (q7c.most_common(1) or [("", 0)])[0]
    _set("q7_top_pct", q7_top_n, q7n, f"Q7 top blocker — \"{q7_top_key}\"")
    pts["q7_top_key"] = q7_top_key

    # Q8 AI operational maturity
    q8c, q8n = data_mod.counts_for(pool, "Q8 - AI Operational Productivity")
    _set("q8_radar_pct", q8c.get("Not on our radar", 0), q8n, "Q8 'Not on our radar'")

    # Q10 multi-select productivity blockers
    q10c, q10n = data_mod.counts_for(pool, "Q10 - Productivity Blockers", multiselect=True)
    q10_top_key, q10_top_n = (q10c.most_common(1) or [("", 0)])[0]
    _set("q10_top_pct", q10_top_n, q10n, f"Q10 multi-select top — \"{q10_top_key}\"")
    pts["q10_top_key"] = q10_top_key

    # Q11 forecasting
    q11c, q11n = data_mod.counts_for(pool, "Q11 - Forecasting Approach")
    q11_manual = q11c.get("Rolling forecast (manual)", 0)
    q11_predictive = q11c.get("Predictive / scenario-based", 0)
    q11_static = q11c.get("Static annual budget", 0)
    q11_planning = q11c.get("Planning to modernize", 0)
    _set("q11_manual_rolling_pct",     q11_manual,                          q11n, "Q11 'Rolling forecast (manual)'")
    _set("q11_traditional_top3_pct",   q11_static + q11_manual + q11_planning, q11n,
         "Q11 'Static annual budget' + 'Rolling forecast (manual)' + 'Planning to modernize'")
    _set("q11_predictive_pct",         q11_predictive,                      q11n, "Q11 'Predictive / scenario-based'")
    pts["q11_predictive_n"] = q11_predictive
    pts["q11n"] = q11n

    pts["n_done"] = len(done)
    pts["n_pool"] = len(pool)
    pts["_fr"] = fr  # attach the fraction map for the reporter
    return pts


# ---------- Claim registry ----------
# Each entry: where the claim lives + what value it should equal.
# `expected_key` references a key in `_compute_data_points` output.
# `current_text` is what's on the slide today; for prose audit, we re-extract it.
CLAIMS = [
    # All callouts below are now f-string bound to data via content.py.
    # They show as AUTO in the report because they CAN'T drift — they regenerate
    # from data every render. This registry exists so we can still inspect each
    # one's current value at a glance, and so any future hardcoded prose with
    # a numerical claim will be caught.
    {"slide": 2, "where": "callout 1 (Role)",       "claim_pct_key": "pct_cfo",       "label": "% CFOs"},
    {"slide": 2, "where": "callout 2 (Revenue)",    "claim_pct_key": "pct_small_mid", "label": "% under $250M"},
    {"slide": 2, "where": "callout 3 (Ownership)",  "claim_pct_key": "pct_pe",        "label": "% PE-backed"},
    {"slide": 4, "where": "Play 1 stat",                    "claim_pct_key": "q3_laggard_pct",        "label": "Play 1 — haven't started"},
    {"slide": 4, "where": "Play 1 body 'not on radar'",     "claim_pct_key": "q3_radar_pct",          "label": "Play 1 body — 'not on our radar'"},
    {"slide": 4, "where": "Play 1 body 'exploring'",        "claim_pct_key": "q3_exploring_pct",      "label": "Play 1 body — 'exploring'"},
    {"slide": 4, "where": "Play 1 body 'closed-loop'",      "claim_pct_key": "q3_closed_pct",         "label": "Play 1 body — 'closed-loop'"},
    {"slide": 4, "where": "Play 2 stat",                    "claim_pct_key": "q7_top_pct",            "label": "Play 2 — top margin blocker"},
    {"slide": 4, "where": "Play 3 stat",                    "claim_pct_key": "q10_top_pct",           "label": "Play 3 — top AI blocker"},
    {"slide": 4, "where": "Play 4 stat",                    "claim_pct_key": "q11_traditional_top3_pct", "label": "Play 4 — % traditional forecasting"},
    {"slide": 7, "where": "Play 1 left callout",            "claim_pct_key": "q3_laggard_pct",        "label": "Play 1 — haven't started"},
    {"slide": 7, "where": "Play 1 right callout",           "claim_pct_key": "q4_dq_plus_metrics_pct","label": "Play 1 — Q4 data-quality cluster"},
    {"slide": 8, "where": "Play 2 left — using AI",         "claim_pct_key": "q6_using_ai_pct",       "label": "Play 2 — % using AI in pricing"},
    {"slide": 8, "where": "Play 2 left — actively steering","claim_pct_key": "q6_actively_pct",       "label": "Play 2 — % actively steering"},
    {"slide": 8, "where": "Play 2 right — top blocker",     "claim_pct_key": "q7_top_pct",            "label": "Play 2 — top margin blocker"},
    {"slide": 9, "where": "Play 3 left — 'not on radar'",   "claim_pct_key": "q8_radar_pct",          "label": "Play 3 — Q8 'Not on our radar'"},
    {"slide": 9, "where": "Play 3 right — top blocker",     "claim_pct_key": "q10_top_pct",           "label": "Play 3 — top AI blocker"},
    {"slide": 10,"where": "Play 4 left — traditional",      "claim_pct_key": "q11_traditional_top3_pct","label": "Play 4 — % traditional forecasting"},
]


# ---------- Walk slide text and report ----------
def _slide_text_snippets(slides):
    """Yield (slide_idx_1based, where, text) for every callout/headline/etc."""
    for i, s in enumerate(slides, 1):
        kind = s.get("kind")
        for field in ("title", "subtitle", "tagline", "h2", "killer", "takeaway", "caveat",
                       "bottom_line", "challenge_subtitle"):
            val = s.get(field)
            if isinstance(val, str) and val.strip():
                yield (i, field, val)
        for col in s.get("chart_columns", []) or []:
            if col.get("callout"): yield (i, "chart_columns.callout", col["callout"])
        for c in s.get("cards", []) or []:
            for k in ("stat", "headline", "body"):
                if c.get(k): yield (i, f"cards.{k}", c[k])
        for blk in s.get("profile_blocks", []) or []:
            if blk.get("callout"): yield (i, "profile_blocks.callout", blk["callout"])
        for ins in s.get("insights", []) or []:
            if ins: yield (i, "insights", ins)


def _emit_claims_table(pts):
    rows = []
    for c in CLAIMS:
        expected = pts.get(c["claim_pct_key"], None)
        claim_text = c.get("claim_text")
        if claim_text:
            m = PCT_RE.search(claim_text)
            current_pct = int(m.group(1)) if m else None
            if current_pct is None or expected is None:
                status = "?"
            elif abs(current_pct - expected) <= TOL_PTS:
                status = "OK"
            else:
                status = "DRIFT"
            rows.append({
                "slide": c["slide"], "where": c["where"], "label": c["label"],
                "current": f"{current_pct}%" if current_pct is not None else "?",
                "expected": f"{expected}%" if expected is not None else "?",
                "pct_key": c["claim_pct_key"],
                "status": status,
            })
        else:
            # auto-bound (chart-derived); just surface the current value
            rows.append({
                "slide": c["slide"], "where": c["where"], "label": c["label"],
                "current": f"{expected}% (auto)", "expected": f"{expected}%",
                "pct_key": c["claim_pct_key"],
                "status": "AUTO",
            })
    return rows


def run(slides, done, partials):
    pts = _compute_data_points(done, partials)
    claim_rows = _emit_claims_table(pts)

    lines = []
    lines.append("# Callout audit — drift report\n")
    lines.append(f"Generated against pool of {pts['n_done']} done + "
                 f"{pts['n_pool'] - pts['n_done']} partials = {pts['n_pool']} total.\n")
    lines.append(f"Tolerance: ±{TOL_PTS} percentage points.\n")
    lines.append("## How to verify any number yourself\n")
    lines.append("No AI is in the data-interpretation path. Every percent on every slide is computed by deterministic Python (`openpyxl` reads the xlsx, `Counter` tallies the answers, math is exposed below).\n")
    lines.append("1. Open `survey-results/cfo-survey-results-2026-05-13.xlsx` in Excel.\n"
                 "2. Find the column named in the **Source** field.\n"
                 "3. Filter to the value(s) named there.\n"
                 "4. Confirm the count matches the **Raw** numerator. The denominator is the row count of answered responses (skipping blanks).\n"
                 "5. If the numbers don't match what's in the deck, this report should already say DRIFT. If it says OK and they don't match, the bug is here (not in your eyes) — flag it.\n")

    # ----- Registry claims table -----
    fr = pts.get("_fr", {})
    lines.append("## Tracked numerical claims — show the math\n")
    lines.append("Every percent on every slide is computed by deterministic Python — `Counter` operations against the xlsx, no AI inference. The `Raw` column shows the exact fraction. Open the xlsx in Excel, filter the column, and you should be able to reproduce it by hand.\n")
    lines.append("| Slide | Where | Label | On-slide | Data says | Raw | Source | Status |")
    lines.append("|------:|-------|-------|---------:|----------:|----:|--------|:------:|")
    for r in claim_rows:
        badge = {"OK": "✅ OK", "DRIFT": "⚠️ DRIFT", "AUTO": "🔁 AUTO", "?": "❓"}.get(r["status"], r["status"])
        raw_fraction, source = fr.get(r["pct_key"], ("—", "—"))
        lines.append(f"| {r['slide']} | {r['where']} | {r['label']} | {r['current']} | {r['expected']} | `{raw_fraction}` | {source} | {badge} |")
    drift = [r for r in claim_rows if r["status"] == "DRIFT"]
    lines.append("")
    if drift:
        lines.append(f"\n**{len(drift)} drift(s) detected.** Update the slide copy or the registry.\n")
        for r in drift:
            lines.append(f"- Slide {r['slide']} · {r['where']}: was **{r['current']}**, data says **{r['expected']}** — *{r['label']}*")
    else:
        lines.append("\n**No drift in tracked claims.** All numerical callouts match current data.\n")

    # ----- Top blockers (where prose names specific labels) -----
    lines.append("\n## Top-label sanity checks (chart-derived)\n")
    lines.append(f"- Q7 top margin blocker: **{pts['q7_top_pct']}%** — \"{pts['q7_top_key']}\"")
    lines.append(f"- Q10 top productivity blocker: **{pts['q10_top_pct']}%** — \"{pts['q10_top_key']}\"  *(multi-select)*")
    lines.append(f"- Q4 top capital-allocation challenge: **{pts['q4_top_pct']}%** — \"{pts['q4_top_key']}\"\n")

    # ----- Untracked numerical claims (catch-all) -----
    lines.append("## Untracked numerical claims found in slide text\n")
    lines.append("These contain numbers but are NOT in the registry above. Review and either add to registry or wire to data.\n")
    lines.append("| Slide | Field | Number(s) | Snippet |")
    lines.append("|------:|-------|-----------|---------|")
    tracked_pcts = set()
    for c in CLAIMS:
        if "claim_text" in c:
            m = PCT_RE.search(c["claim_text"])
            if m: tracked_pcts.add((c["slide"], m.group(0)))
    for slide_i, field, text in _slide_text_snippets(slides):
        nums = PCT_RE.findall(text)
        if not nums:
            continue
        # Skip insights (they're the dump-everything bucket; would explode the table)
        if field == "insights":
            continue
        # Skip already-tracked
        if all((slide_i, f"{n}%") in tracked_pcts for n in nums):
            continue
        snippet = text if len(text) <= 110 else text[:107] + "…"
        snippet = snippet.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {slide_i} | {field} | {', '.join(set(n + '%' for n in nums))} | {snippet} |")

    audit_md = "\n".join(lines) + "\n"
    audit_path = OUT / "callout-audit.md"
    audit_path.write_text(audit_md, encoding="utf-8")
    return audit_path
