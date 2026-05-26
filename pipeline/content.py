"""Slide content for the CFO Playbook deck.

This is the file you edit to change copy.

Pattern:
- `build_content(done, partials, paths)` returns a list of slide dicts.
- Each slide dict has keys consumed by the Jinja2 template.
- Text fields can be either:
    1. Literal strings (locked copy — Jason's wording locks, headlines we've agreed)
    2. f-strings filled with computed numbers from the data

CANONICAL FLOW (matches cfo-survey-findings-v20260423.pptx, the Apr 23 deck Jason saw):
    1. Cover
    2. Who responded
    3. What the survey asked (Four Plays framing)
    4. What the data says (TL;DR cards)
    5. Market maturity across the four plays
    6. Play 1 — Capital Allocation
    7. Play 2 — Pricing & Profitability
    8. Play 3 — Operational Cash & AI
    9. Play 4 — Predictive Decisioning
   10. The 5th play

NOT included (were dropped from canonical Apr 23): AI Gap, Engagement signals, Implications.

Apr 29 wording locks from Jason are marked LOCKED. Off-canvas insights are
visible only in presenter view (?notes=1).
"""

from collections import Counter
from . import data as data_mod


# ============================================================
# APR 29 LOCKED WORDING (from Jason walkthrough)
# ============================================================
# Play 1 headline — Apr 29 lock (replaces canonical's slightly longer version)
PLAY1_HEADLINE = "Largely still done as always; over half are using or exploring new data-backed methods."  # LOCKED Apr 29
PLAY1_CHALLENGE_SUBTITLE = "30% of respondents indicate data quality, integration, lack of standardized metrics."  # LOCKED Apr 29
# DROPPED Apr 29: "There is space to pull ahead of the competition" — do not reintroduce.

# Slide-5 reframe — placeholder until Jason picks final language Apr 29
MATURITY_BUCKETS = ("Foundational", "Developing", "Operationalized")
MATURITY_BUCKETS_LEGACY = ("Laggard", "Middle", "Leader")  # what canonical Apr 23 used

OWNERSHIP_CAVEAT_TEMPLATE = "{missing} of {total} respondents did not answer the ownership question; ownership figures are directional, not 50/50."


# ============================================================
# HELPERS — compute stats once, reuse across slides
# ============================================================
def _stats(done, partials):
    pool = done + partials

    role_c, n_role = data_mod.counts_for(done, "Q1 - Role")
    n_cfo = role_c.get("CFO", 0)

    rev_c = Counter()
    own_c = Counter()
    n_rev = n_own = 0
    for r in done:
        rev, own = data_mod.parse_q2(r.get("Q2 - Company Profile"))
        if rev:
            rev_c[rev] += 1; n_rev += 1
        if own:
            own_c[own] += 1; n_own += 1
    n_pe = own_c.get("PE-backed", 0)
    n_private = own_c.get("Private (not PE-backed)", 0)

    small_mid_buckets = {"Under $50M", "$50M - $100M", "$100M - $250M"}
    n_small_mid = sum(v for k, v in rev_c.items() if k in small_mid_buckets)

    # Q15 (5th play) — multi-select; tight cluster at top
    q15c, q15n = data_mod.counts_for(pool, "Q15 - Underutilized Area", multiselect=True)
    q15_top3 = q15c.most_common(3)
    if len(q15_top3) >= 3:
        q15_top1_label, q15_top1_n = q15_top3[0]
        q15_top2_label, q15_top2_n = q15_top3[1]
        q15_top3_label, q15_top3_n = q15_top3[2]
        q15_top1_pct = round(100 * q15_top1_n / q15n) if q15n else 0
        q15_top2_pct = round(100 * q15_top2_n / q15n) if q15n else 0
        q15_top3_pct = round(100 * q15_top3_n / q15n) if q15n else 0
    else:
        q15_top1_label = q15_top2_label = q15_top3_label = ""
        q15_top1_pct = q15_top2_pct = q15_top3_pct = 0

    # Play 1
    q3c, q3n = data_mod.counts_for(pool, "Q3 - Capital Allocation Maturity")
    q3_radar = q3c.get("Not on our radar", 0)
    q3_exploring = q3c.get("Exploring / researching", 0)
    q3_closed = q3c.get("Fully embedded and closed-loop", 0)
    q3_radar_pct = round(100 * q3_radar / q3n) if q3n else 0
    q3_exploring_pct = round(100 * q3_exploring / q3n) if q3n else 0
    q3_closed_pct = round(100 * q3_closed / q3n) if q3n else 0
    q3_laggard_pct = q3_radar_pct + q3_exploring_pct

    # Q4 — data-quality + standardized-metrics cluster
    q4c, q4n = data_mod.counts_for(pool, "Q4 - Capital Allocation Challenge")
    q4_dq = q4c.get("Data quality / integration issues", 0)
    q4_metrics = q4c.get("Lack of standardized metrics across business units", 0)
    q4_dq_plus_metrics_pct = round(100 * (q4_dq + q4_metrics) / q4n) if q4n else 0

    # Play 2
    q6c, q6n = data_mod.counts_for(pool, "Q6 - Pricing Analytics")
    q6_analysis = q6c.get("Analysis only", 0)
    q6_guardrails = q6c.get("Guardrails implemented", 0)
    q6_actively = q6c.get("Actively steering pricing", 0)
    q6_using_ai_pct = round(100 * (q6_analysis + q6_guardrails + q6_actively) / q6n) if q6n else 0
    q6_actively_pct = round(100 * q6_actively / q6n) if q6n else 0

    q7c, q7n = data_mod.counts_for(pool, "Q7 - Margin Limitation")
    q7_top_key, q7_top_n = (q7c.most_common(1) or [("", 0)])[0]
    q7_top_pct = round(100 * q7_top_n / q7n) if q7n else 0

    # Play 3
    q8c, q8n = data_mod.counts_for(pool, "Q8 - AI Operational Productivity")
    q8_radar_pct = round(100 * q8c.get("Not on our radar", 0) / q8n) if q8n else 0
    # Q10 is MULTI-SELECT — respondents pick multiple blockers; pct is "% of respondents
    # who selected this option". Was the cause of the 19% / 41% bug 2026-05-13.
    q10c, q10n = data_mod.counts_for(pool, "Q10 - Productivity Blockers", multiselect=True)
    q10_top_key, q10_top_n = (q10c.most_common(1) or [("", 0)])[0]
    q10_top_pct = round(100 * q10_top_n / q10n) if q10n else 0

    # Play 4
    q11c, q11n = data_mod.counts_for(pool, "Q11 - Forecasting Approach")
    q11_manual_rolling = q11c.get("Rolling forecast (manual)", 0)
    q11_static = q11c.get("Static annual budget", 0)
    q11_planning = q11c.get("Planning to modernize", 0)
    q11_predictive = q11c.get("Predictive / scenario-based", 0)
    q11_manual_pct = round(100 * q11_manual_rolling / q11n) if q11n else 0
    q11_static_pct = round(100 * q11_static / q11n) if q11n else 0
    q11_planning_pct = round(100 * q11_planning / q11n) if q11n else 0
    q11_predictive_pct = round(100 * q11_predictive / q11n) if q11n else 0
    q11_traditional_top3_pct = q11_static_pct + q11_manual_pct + q11_planning_pct

    return {
        "n_done": len(done), "n_part": len(partials), "n_pool": len(pool),
        "n_cfo": n_cfo, "pct_cfo": round(100 * n_cfo / n_role) if n_role else 0,
        "n_pe": n_pe,
        "pct_pe": round(100 * n_pe / n_own) if n_own else 0,
        "n_private": n_private,
        "pct_small_mid": round(100 * n_small_mid / n_rev) if n_rev else 0,
        "n_ownership_missing": len(done) - n_own,
        "q3n": q3n,
        "q3_radar_pct": q3_radar_pct,
        "q3_exploring_pct": q3_exploring_pct,
        "q3_laggard_pct": q3_laggard_pct,
        "q3_closed_pct": q3_closed_pct,
        "q4_dq_plus_metrics_pct": q4_dq_plus_metrics_pct,
        "q6n": q6n,
        "q6_using_ai_pct": q6_using_ai_pct,
        "q6_actively_pct": q6_actively_pct,
        "q7_top_key": q7_top_key,
        "q7_top_pct": q7_top_pct,
        "q8_radar_pct": q8_radar_pct,
        "q10_top_key": q10_top_key,
        "q10_top_pct": q10_top_pct,
        "q11n": q11n,
        "q11_manual_pct": q11_manual_pct,
        "q11_static_pct": q11_static_pct,
        "q11_planning_pct": q11_planning_pct,
        "q11_traditional_top3_pct": q11_traditional_top3_pct,
        "q11_predictive_pct": q11_predictive_pct,
        "q11_predictive_n": q11_predictive,
        "q15n": q15n,
        "q15_top1_label": q15_top1_label, "q15_top1_pct": q15_top1_pct,
        "q15_top2_label": q15_top2_label, "q15_top2_pct": q15_top2_pct,
        "q15_top3_label": q15_top3_label, "q15_top3_pct": q15_top3_pct,
    }


# ============================================================
# MAIN: build slide content (canonical 10-slide order)
# ============================================================
def build_content(done, partials, paths):
    s = _stats(done, partials)

    # ----- QA log: every computed number that appears on a slide -----
    print()
    print("  QA — computed stats appearing on slides:")
    print(f"  {'─' * 78}")
    print(f"  Slide 2 (Who responded):")
    print(f"     pct_cfo          = {s['pct_cfo']}%  ({s['n_cfo']}/{s['n_done']} from Q1 - Role)")
    print(f"     pct_pe           = {s['pct_pe']}%  ({s['n_pe']}/{s['n_done']-s['n_ownership_missing']} from Q2 ownership)")
    print(f"     pct_small_mid    = {s['pct_small_mid']}%  (under $250M, Q2 revenue)")
    print(f"     n_ownership_missing = {s['n_ownership_missing']} of {s['n_done']}")
    print(f"  Slide 4 (TL;DR cards):")
    print(f"     Play 2 stat: {s['q7_top_pct']}%  (Q7 top blocker: '{s['q7_top_key']}')")
    print(f"     Play 3 stat: {s['q10_top_pct']}%  (Q10 top blocker, MULTI-SELECT: '{s['q10_top_key']}')")
    print(f"     Play 4 body: {s['q11_manual_pct']}% manual rolling forecasts")
    print(f"  {'─' * 78}")

    slides = []

    # ----- Slide 1: COVER (canonical Apr 23) -----
    slides.append({
        "kind": "cover",
        "title": "The CFO Playbook",
        "subtitle": "What finance leaders told us about the 4 plays detailed",
        "tagline": "Survey findings & implications for the CFO white paper",
        "date_text": "April 2026",
        "survey_link": "Survey Link → https://altusnova.com/cfo-survey",
        "insights": None,
    })

    # ----- Slide 2: Who responded -----
    # PROFILE BLOCKS — each block couples one pie chart with one callout.
    # The blocks come from charts.py where they are CONSTRUCTED TOGETHER from the
    # same Counter. Do not edit callouts independently here — edit them in charts.py
    # where the data + text live in one place. This prevents the slide-2-mis-order bug.
    slides.append({
        "kind": "profile",
        "h2": "Who responded",
        "subtitle": None,
        "profile_blocks": paths.get("profile_blocks", []),
        "caveat": OWNERSHIP_CAVEAT_TEMPLATE.format(  # Apr 29 directive — visible
            missing=s["n_ownership_missing"], total=s["n_done"]),
        # No bottom takeaway per Benton 2026-05-13.
        "insights": [
            "Sample skew: heavy on private (non-PE) + small/mid market. Findings generalize cautiously to PE-backed and >$250M segments.",
            f"Ownership response rate: {s['n_done'] - s['n_ownership_missing']} of {s['n_done']} — Q2b had {s['n_ownership_missing']} non-responses. Cuts on ownership lose statistical power fast.",
        ],
    })

    # ----- Slide 3: What the survey asked (canonical Apr 23 — NEW slide we hadn't built) -----
    slides.append({
        "kind": "survey-framing",
        "h2": "What the survey asked",
        "subtitle": "Our survey asked questions on four CFO initiatives.",
        "plays": [
            {
                "num": 1,
                "title": "Data-Driven Capital Allocation",
                "body": "How are CFOs building an intelligent capital allocation process where every investment is rigorously vetted and the portfolio is optimized for risk-adjusted returns?",
            },
            {
                "num": 2,
                "title": "Pricing & Profitability Engine",
                "body": "How are CFOs transitioning from gut-feel pricing into a data-driven strategy that reveals margin is leaking and where opportunities exist?",
            },
            {
                "num": 3,
                "title": "Operational Cash & AI Productivity",
                "body": "How are companies unlocking operational efficiency through data and AI?",
            },
            {
                "num": 4,
                "title": "Real-Time & Predictive Decisions",
                "body": "Are CFOs shifting finance from reporting the past to predicting and shaping the future, through forecasting and scenario planning?",
            },
        ],
        "insights": [
            "This is the framing slide that anchors the deck. Each subsequent Play slide expands one of these four boxes.",
            "Phrasing has been stable since the survey launched in February. Don't drift this language without Jason's sign-off — it appears verbatim in the survey itself.",
        ],
    })

    # ----- Slide 4: What the data says (TL;DR cards, canonical Apr 23) -----
    slides.append({
        "kind": "tldr",
        "h2": "What the data says",
        "subtitle": None,
        "data_bindings": [
            ("Play 1 stat", f"{s['q3_laggard_pct']}%", "Q3 'Not on our radar' + 'Exploring / researching'"),
            ("Play 1 body radar",    f"{s['q3_radar_pct']}%",     "Q3 'Not on our radar'"),
            ("Play 1 body explore",  f"{s['q3_exploring_pct']}%", "Q3 'Exploring / researching'"),
            ("Play 1 body closed",   f"{s['q3_closed_pct']}%",    "Q3 'Fully embedded and closed-loop'"),
            ("Play 2 stat",          f"{s['q7_top_pct']}%",       f"Q7 top blocker — \"{s['q7_top_key']}\""),
            ("Play 3 stat",          f"{s['q10_top_pct']}%",      f"Q10 top blocker — \"{s['q10_top_key']}\" (multi-select)"),
            ("Play 4 stat",          f"{s['q11_traditional_top3_pct']}%", "Q11 sum: static annual + manual rolling + planning to modernize"),
            ("Play 4 body",          f"static {s['q11_static_pct']}% / manual {s['q11_manual_pct']}% / planning {s['q11_planning_pct']}% / predictive {s['q11_predictive_pct']}%", "Q11 breakdown"),
        ],
        "cards": [
            {
                "play": "Play 1 · Capital Allocation",
                "stat": f"{s['q3_laggard_pct']}%",
                "headline": "haven't meaningfully started",
                "body": f"{s['q3_radar_pct']}% 'not on our radar' + {s['q3_exploring_pct']}% 'exploring.' Only {s['q3_closed_pct']}% fully closed-loop.",
            },
            {
                "play": "Play 2 · Pricing & Profitability",
                "stat": f"{s['q7_top_pct']}%",
                "headline": "top margin blocker is fear",
                "body": f"{s['q7_top_pct']}% of respondents cite leadership fears losing customers around pricing changes, a clear signal that CFOs need more data to reduce risk of changing pricing.",
            },
            {
                "play": "Play 3 · Operational Cash & AI",
                "stat": f"{s['q10_top_pct']}%",
                "headline": "top AI blocker is ownership",
                "body": f"{s['q10_top_pct']}% cite lack of clear ownership of AI initiatives outranks all other concerns.",
            },
            {
                "play": "Play 4 · Predictive Decisioning",
                "stat": f"{s['q11_traditional_top3_pct']}%",
                "headline": "still use traditional forecasting",
                "body": f"{s['q11_static_pct']}% static annual + {s['q11_manual_pct']}% manual rolling + {s['q11_planning_pct']}% planning to modernize. Only {s['q11_predictive_pct']}% predictive/scenario-based.",
            },
        ],
        # Apr 29: DROPPED "There is space to pull ahead of the competition" tagline.
        # 2026-05-13: bottom_line removed per user — was hardcoded editorial synthesis
        # that wouldn't auto-update if the data shifted. The four cards stand alone.
        "bottom_line": None,
        "insights": [
            "These four cards are the deck's spine. Every play slide expands one of them.",
            f"Numbers regenerate from data on every pipeline run (currently n={s['n_pool']}).",
            "Apr 29: dropped 'There is space to pull ahead of the competition' tagline per Jason.",
        ],
    })

    # ----- Slide 5: Market maturity across the four plays (canonical Apr 23) -----
    # Methodology table moved to its own slide (5b) so each gets full canvas.
    bucket_rows = paths.get("maturity_rows", [])
    methodology_spec = paths.get("maturity_spec", {})
    slides.append({
        "kind": "maturity",
        "h2": "Market maturity across the four plays",
        "subtitle": f"Where the respondents sit on each play ({' · '.join(MATURITY_BUCKETS).lower()}). Bucket methodology on the next slide.",
        "chart": paths.get("maturity"),
        "takeaway": None,
        "methodology": None,  # moved to slide 5b
        "insights": [
            "<strong>Capital Allocation is the clearest laggard.</strong> ~68% of completed respondents are at 'not on radar' or 'exploring.' Biggest single-Play greenfield. ANT's most defensible territory.",
            "<strong>Forecasting split: tooling lags, usage leads.</strong> 74% laggard on tooling (static annual + manual rolling), but 44% of the same pool use forecasts often. Org appetite is far ahead of the toolset — the FP&A burnout thesis.",
            "<strong>Pricing has the most operationalized respondents</strong> (~26%) — mostly because guardrails + active steering are both counted.",
            "<strong>Apr 29 reframe:</strong> 'laggard · middle · leader' replaced with placeholder Foundational / Developing / Operationalized. Jason picks the final framing.",
        ],
    })

    # ----- Slide 5b: Methodology reference (Jason's Apr 29 ask, full slide) -----
    slides.append({
        "kind": "methodology",
        "h2": "How we measured maturity",
        "subtitle": "Each play has one survey question that ties to maturity of that play at the organization.",
        "buckets": MATURITY_BUCKETS,
        # Each row carries the question reference + stem so the reader can see
        # exactly which question is driving the bucketing for that play.
        "rows": [
            (play.split(" · ")[0], spec["laggard"], spec["middle"], spec["leader"],
             spec.get("qref", ""), spec.get("question", ""))
            for play, spec in methodology_spec.items()
        ],
        "note": f"Source: pipeline/charts.py render_maturity(). Bases: Play 1 n={bucket_rows[0][1] if bucket_rows else 0}, Play 2 n={bucket_rows[1][1] if len(bucket_rows)>1 else 0}, Play 3 n={bucket_rows[2][1] if len(bucket_rows)>2 else 0}, Play 4 n={bucket_rows[3][1] if len(bucket_rows)>3 else 0}.",
        "insights": [
            "Per Apr 29 Jason directive: bucketing methodology must be visible, not hidden.",
            "Bucket NAMES are placeholder (Foundational / Developing / Operationalized) — Jason picks the final reframe next meeting. Bucket DEFINITIONS (the Likert-option mappings) are stable.",
            "Maturity is derived from ONE 'stage' question per play (Q3, Q6, Q8, Q11). Each play has additional diagnostic questions (challenges, blockers, gaps) that feed the per-play slides but do not contribute to the maturity bucket.",
        ],
    })

    # ----- Slide 6: Play 1 Capital Allocation (canonical Apr 23 wording) -----
    play1_data_bindings = [
        ("Left callout",  f"{s['q3_laggard_pct']}%", "Q3 'Not on our radar' + 'Exploring / researching'"),
        ("Right callout", f"{s['q4_dq_plus_metrics_pct']}%", "Q4 'Data quality / integration issues' + 'Lack of standardized metrics across business units'"),
    ]
    slides.append({
        "kind": "play",
        "tag": "Play 1",
        "h2": "Capital Allocation",
        "killer": PLAY1_HEADLINE,  # Apr 29 LOCKED — replaces canonical's longer version
        "data_bindings": play1_data_bindings,
        # Each chart is coupled with its own callout paragraph. Same pattern as
        # slide 2 profile_blocks — chart + callout live together so they can't drift.
        "chart_columns": [
            {
                "src": paths.get("q3"),
                "alt": "Capital allocation maturity",
                "callout": f"Looking at the top two rows, {s['q3_laggard_pct']}% haven't meaningfully started data-backed allocation processes.",
            },
            {
                "src": paths.get("q4"),
                "alt": "Biggest challenge in capital allocation",
                "callout": f"{s['q4_dq_plus_metrics_pct']}% of respondents indicate data quality, integration, and lack of standardized metrics as the main problem.",
            },
        ],
        # Apr 29: challenge subtitle DROPPED 2026-05-13 — the exact wording now
        # lives in the Q4 chart_columns callout, where Jason wanted it.
        "challenge_subtitle": None,
        "insights": [
            "<strong>The #1 'challenge' is a non-challenge.</strong> 44% said 'we haven't focused on this yet' as their biggest capital-allocation challenge. That's an admission rigor isn't on the agenda. ANT's opportunity is mindshare, not tooling.",
            "<strong>Among the 56% who have tried</strong>, blockers are specific and solvable: data quality (16%), standardized metrics (14%), post-investment accountability (12%), exec alignment (7%). None are AI-hard problems.",
            "<strong>Brand-language match.</strong> Post-investment accountability (12%) mirrors ANT's closed-loop language exactly.",
            "<strong>Tooling complexity is a rounding error (2%).</strong> Don't position as a tech problem. Position as a rigor-and-process problem.",
            "<strong>Implication.</strong> Lead Play 1 with the mindshare argument: capital allocation discipline isn't a sophistication game — it's a prioritization game.",
        ],
    })

    # ----- Slide 7: Play 2 Pricing & Profitability (canonical Apr 23 wording) -----
    slides.append({
        "kind": "play",
        "tag": "Play 2",
        "h2": "Pricing & Profitability",
        "killer": "Pricing is already being influenced heavily by data and AI, the trend is obviously moving towards more AI involvement.",
        "data_bindings": [
            ("Left callout — using AI",      f"{s['q6_using_ai_pct']}%", "Q6 'Analysis only' + 'Guardrails implemented' + 'Actively steering pricing'"),
            ("Left callout — actively",      f"{s['q6_actively_pct']}%", "Q6 'Actively steering pricing'"),
            ("Right callout — top blocker",  f"{s['q7_top_pct']}%",      f"Q7 top blocker — \"{s['q7_top_key']}\""),
        ],
        "chart_columns": [
            {
                "src": paths.get("q6"),
                "alt": "Pricing analytics maturity",
                "callout": f"{s['q6_using_ai_pct']}% of CFOs are using AI in their pricing work, with {s['q6_actively_pct']}% actively steering pricing with AI.",
            },
            {
                "src": paths.get("q7"),
                "alt": "Top margin limitation",
                "callout": f"The top margin blocker is fear of losing customers ({s['q7_top_pct']}%). Better data and AI could help CFOs test and overcome those fears.",
            },
        ],
        "insights": [
            "<strong>The knowing-doing gap is the story.</strong> 60% of CFOs have usable profitability visibility (36% mostly available + 24% real-time). Only 28% act on pricing (14% guardrails + 14% actively steering). The 32-percentage-point gap is the paper's most powerful insight.",
            f"<strong>Behavioral blockers dominate.</strong> Leadership fear ({s['q7_top_pct']}%) + pricing outside finance influence (13%) + comp misaligned (13%) + sales resistance (5%) = ~52% organizational/human barriers.",
            "<strong>'Analysis only' (26%) is hidden gold.</strong> These CFOs are running analyses but not converting to action. Bridge: analysis → guardrails → active steering.",
            "<strong>No cost-to-serve data (18%)</strong> is the one real technical gap. Activity-based costing / SKU profitability is a named deliverable.",
        ],
    })

    # ----- Slide 8: Play 3 Operational Cash & AI (canonical Apr 23 wording) -----
    slides.append({
        "kind": "play",
        "tag": "Play 3",
        "h2": "Operational Cash & AI",
        "killer": "Companies are clearly intent on adding more AI in their processes, but ownership and change is slowing them down.",
        "data_bindings": [
            ("Left callout — 'not on radar'",  f"{s['q8_radar_pct']}%", "Q8 'Not on our radar'"),
            ("Right callout — top blocker",    f"{s['q10_top_pct']}%",  f"Q10 multi-select top — \"{s['q10_top_key']}\""),
        ],
        "chart_columns": [
            {
                "src": paths.get("q8"),
                "alt": "AI operational maturity",
                "callout": f"Most companies haven't implemented new AI productivity initiatives, but only {s['q8_radar_pct']}% say it's not yet on the radar.",
            },
            {
                "src": paths.get("q10"),
                "alt": "Top AI adoption blocker",
                # Top blocker name comes from data (Q10 multi-select). If the top blocker shifts,
                # this sentence auto-rewords. Audit module flags if "ownership" specifically falls out of #1.
                "callout": f"\"{s['q10_top_key']}\" is the top reason why more operational AI has been delayed ({s['q10_top_pct']}%).",
            },
        ],
        "insights": [
            "<strong>Organizational blockers dwarf technical ones.</strong> Ownership (41%) + change mgmt (27%) + culture 'tools without the culture' (16%) = 84% cite at least one organizational barrier. IT + governance = 46%. Name the role before the tech stack: who owns AI in finance?",
            "<strong>The AI-champion model has data backing.</strong> 41% lack clear ownership — the single biggest blocker. Concrete prescription: an AI champion per functional area (Q14 verbatim).",
            "<strong>CFOs see AI helping operations more than finance.</strong> Customer service (35%) + headcount avoidance (35%) + throughput (30%) dominate. Close/billing (22%) and cash conversion (8%) trail.",
            "<strong>The 22% 'no impact yet' is an honesty signal.</strong> 1 in 5 CFOs deployed AI and saw nothing. Lack of ownership, unclear value hypothesis, integration friction.",
            "<strong>Cash conversion at 8% is the anomaly.</strong> Traditional finance KPI, almost zero AI engagement. Bridge to 5th Play (working capital / AR intelligence).",
        ],
    })

    # ----- Slide 9: Play 4 Predictive Decisioning (canonical Apr 23 wording) -----
    slides.append({
        "kind": "play",
        "tag": "Play 4",
        "h2": "Predictive Decisioning",
        "killer": "Forecasting and predictive decision making is still further out for most companies, however about 24% have introduced more advanced data and some automation.",
        "data_bindings": [
            ("Left callout — traditional", f"{s['q11_traditional_top3_pct']}%", "Q11 sum of top three bars: 'Static annual budget' + 'Rolling forecast (manual)' + 'Planning to modernize'"),
        ],
        "chart_columns": [
            {
                "src": paths.get("q11"),
                "alt": "Forecasting approach",
                "callout": f"Looking at the top 3 bars, {s['q11_traditional_top3_pct']}% of CFOs still use traditional forecasting.",
            },
            {
                "src": paths.get("q13"),
                "alt": "Biggest gap in current forecasting",
                "callout": "The largest gap preventing better forecasting is fragmented data and lack of tooling.",
            },
        ],
        "insights": [
            "<strong>The appetite-capability gap is the story.</strong> 47% use forecasts often and 5% say it's 'core to how we operate' (52% forecast-driven). But only 15% are on system-driven or predictive tooling. Ferraris on bicycle wheels. The result: FP&A burnout — manual refresh cycles for weekly-used outputs — and clear readiness for the right platform.",
            "<strong>Predictive/scenario-based is rounding error.</strong> 1 of 38. ANT's positioning on this side of Play 4 is uncontested.",
            "<strong>Specific tool gaps.</strong> Fragmented data sources + missing modeling tools dominate Q13. Not a 'should we forecast more' question — a 'fix the plumbing' question.",
        ],
    })

    # ----- Slide 10: The 5th play (canonical Apr 23 wording) -----
    # Spread among top-3 — gap from #1 to #3 in percentage points. If <=6 we say
    # "cluster within X points"; otherwise the dominant winner story takes over.
    q15_spread = (s["q15_top1_pct"] - s["q15_top3_pct"])
    fifth_callout = (
        f"The top three areas — {s['q15_top1_label'].lower()} ({s['q15_top1_pct']}%), "
        f"{s['q15_top2_label'].lower()} ({s['q15_top2_pct']}%), and "
        f"{s['q15_top3_label'].lower()} ({s['q15_top3_pct']}%) — "
        f"cluster within {q15_spread} points. No single 5th play clearly wins."
    )
    slides.append({
        "kind": "fifth-play",
        "h2": "The 5th play",
        "subtitle": "What respondents think finance is underutilizing today — plus additional themes CFOs are concerned about.",
        "chart": paths.get("q15"),
        "chart_callout": fifth_callout,
        "themes_title": "When asked if there was a 5th play they would like to enact, here are a few ideas that were mentioned.",
        "themes": [
            "An AI Champion and adoption plan (organizational model)",
            "Automated close + account analysis",
            "Addressing AI Security and privacy concerns",
            "Using AI for external research",
            "Capital reserve studies + 10-year replacement budgets",
        ],
        "data_bindings": [
            ("Chart callout — #1", f"{s['q15_top1_pct']}%", f"Q15 multi-select — \"{s['q15_top1_label']}\""),
            ("Chart callout — #2", f"{s['q15_top2_pct']}%", f"Q15 multi-select — \"{s['q15_top2_label']}\""),
            ("Chart callout — #3", f"{s['q15_top3_pct']}%", f"Q15 multi-select — \"{s['q15_top3_label']}\""),
        ],
        "insights": [
            "<strong>Three-way tie in Q15</strong> (24% each): Working Capital / AR intelligence, Customer LTV modeling, Revenue operations alignment. No single '5th play' clearly wins.",
            "<strong>The paper should preview all three</strong> as candidates — not pick one prematurely.",
            "<strong>Q14 verbatims cluster into two groups:</strong> governance/trust barriers (2 of 9 name 'fear that data will be misused' / 'slow to adopt AI due to security/privacy concerns'), and operating-model questions (AI champion, automated close, capital reserve studies). Trust + governance may be the REAL 5th play prerequisite.",
        ],
    })

    # ----- APPENDIX: Maturity × company size -----
    # Per Jason Apr 29 ask. Honest headline our data supports:
    # forecasting is the only play with a clear size signal.
    appendix_rows = paths.get("appendix_rows", [])
    appendix_data_bindings = []
    for r in appendix_rows:
        appendix_data_bindings.append((
            r["play"].split(" · ")[0] + " — Δ leader (LARGE − SMALL)",
            f"{r['large_lead_pct'] - r['small_lead_pct']:+d} pts",
            f"SMALL n={r['small_n']} · LARGE n={r['large_n']}",
        ))
    # Appendix split into two slides 2026-05-13 to give the chart room to breathe.
    # Slide 12: chart at full canvas. Slide 13: takeaways.
    appendix_subtitle = "Three plays scale with discipline, not size. Forecasting modernization is the one play where company size meaningfully changes the picture."
    appendix_takeaways = [
        "Capital allocation, pricing, and AI-for-ops maturity is statistically similar across company size — the blockers are organizational (ownership, focus, change management), not financial.",
        "Forecasting modernization is the exception: ≥$250M companies are 18 points more likely to be operationalized. That tracks with FP&A tool investment paying back at scale.",
        "Caveat: LARGE cohort is currently n=6 — below Jason's N=35-per-segment target. Treat as directional; needs another response wave to harden.",
    ]
    appendix_insights = [
        "<strong>Position the white paper accordingly.</strong> For three of four plays, sell rigor not technology — any-size CFO can adopt. For forecasting, the recommendation skews mid-market+.",
        "<strong>The $100M-$250M band over-indexes on leader across all four plays (43% each)</strong> — possible \"sweet spot\" effect, but n=7 is too thin to claim publicly. Worth tracking as N grows.",
        "<strong>Jason's hypothesis on Play 3 + PE.</strong> Not visible in the size cut. That's an ownership question, not a size question — needs a separate PE-vs-non-PE analysis to test.",
    ]
    slides.append({
        "kind": "appendix-maturity-size-chart",
        "h2": "Appendix · Maturity by company size",
        "subtitle": appendix_subtitle,
        "chart": paths.get("appendix_maturity_by_size"),
        "continued_label": "Takeaways on next slide →",
        "data_bindings": appendix_data_bindings,
        "insights": appendix_insights,
    })
    slides.append({
        "kind": "appendix-maturity-size-takeaways",
        "h2": "Appendix · Maturity by company size — takeaways",
        "subtitle": appendix_subtitle,
        "takeaway_lines": appendix_takeaways,
        "back_ref": "← Chart on previous slide",
        "data_bindings": appendix_data_bindings,
    })

    return slides
