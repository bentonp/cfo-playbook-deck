"""Deep exploratory analysis — tortures the survey data for insights beyond the
existing read. Tests 8 hypotheses a CFO audience would care about.

Run: .venv/bin/python -m pipeline.explore_deep
"""

from collections import Counter, defaultdict
from . import data as data_mod


# --- Ladders for each play (low → high) ---
LADDERS = {
    "Q3": ["Not on our radar", "Exploring / researching", "Planning to implement",
           "Piloted in one area", "Implemented for major investments",
           "Fully embedded and closed-loop"],
    "Q5": ["No visibility", "Planning to build this", "Partial / delayed",
           "Mostly available", "Fully real-time and actionable"],
    "Q6": ["Not yet", "Considering it", "Analysis only",
           "Guardrails implemented", "Actively steering pricing"],
    "Q8": ["Not on our radar", "Exploring opportunities", "Planning specific initiatives",
           "Small pilots", "Department-level impact", "Company-wide operating model shift"],
    "Q11": ["Static annual budget", "Rolling forecast (manual)", "Planning to modernize",
            "System-driven rolling forecast", "Predictive / scenario-based"],
}
PLAY_COLS = {
    "Q3":  "Q3 - Capital Allocation Maturity",
    "Q5":  "Q5 - Profitability Visibility",
    "Q6":  "Q6 - Pricing Analytics",
    "Q8":  "Q8 - AI Operational Productivity",
    "Q11": "Q11 - Forecasting Approach",
}


def ladder_score(q, val):
    """0 = laggard, 1 = top of ladder. None if unanswered/unmapped."""
    ladder = LADDERS[q]
    if val is None or str(val).strip() == "":
        return None
    v = str(val).strip()
    if v not in ladder: return None
    return ladder.index(v) / (len(ladder) - 1)


def hr(title=""):
    print()
    print("=" * 80)
    if title: print(f"  {title}")
    print("=" * 80)


def main():
    done, partials = data_mod.load_data()
    pool = done + partials
    print(f"Pool: {len(pool)} records ({len(done)} done + {len(partials)} partial)")

    # ===== H1: Are CFOs generalists or specialists? Within-respondent variance =====
    hr("H1 — Within-respondent variance: are CFOs generalists or specialists?")
    """If maturity is a general 'discipline' trait, a CFO's scores across plays will
    cluster. If plays are independent, variance will be high. Tells us whether the
    white paper should sell 'rigor as a meta-skill' or 'pick your specialty.'"""
    per_resp_scores = []
    for r in pool:
        scores = []
        for q in ("Q3", "Q6", "Q8", "Q11"):
            s = ladder_score(q, r.get(PLAY_COLS[q]))
            if s is not None: scores.append(s)
        if len(scores) >= 3:
            avg = sum(scores) / len(scores)
            spread = max(scores) - min(scores)
            per_resp_scores.append((avg, spread, scores))
    if per_resp_scores:
        avg_avg = sum(x[0] for x in per_resp_scores) / len(per_resp_scores)
        avg_spread = sum(x[1] for x in per_resp_scores) / len(per_resp_scores)
        high_spread = sum(1 for x in per_resp_scores if x[1] >= 0.6)
        low_spread = sum(1 for x in per_resp_scores if x[1] <= 0.2)
        print(f"  {len(per_resp_scores)} respondents have ≥3 ladder answers")
        print(f"  Avg maturity (across 4 plays, 0=laggard 1=leader): {avg_avg:.2f}")
        print(f"  Avg within-respondent spread (max - min):          {avg_spread:.2f}")
        print(f"  High-spread respondents (spread ≥ 0.6):            {high_spread} of {len(per_resp_scores)}")
        print(f"  Low-spread respondents (spread ≤ 0.2):             {low_spread} of {len(per_resp_scores)}")
        print(f"  → Story: {'specialists dominate' if avg_spread > 0.35 else 'generalists dominate'}")

    # ===== H2: Visibility → action conversion (Q5 → Q6) =====
    hr("H2 — The 'knowing-doing gap' for pricing")
    """Q5 = do you SEE profitability? Q6 = do you ACT on pricing? Pairs reveal
    CFOs with the data but not the behavior."""
    has_visibility_acting = 0
    has_visibility_not_acting = 0
    no_visibility_acting = 0
    no_visibility_not_acting = 0
    for r in pool:
        q5 = ladder_score("Q5", r.get(PLAY_COLS["Q5"]))
        q6 = ladder_score("Q6", r.get(PLAY_COLS["Q6"]))
        if q5 is None or q6 is None: continue
        sees = q5 >= 0.75   # "Mostly available" or "Fully real-time"
        acts = q6 >= 0.75   # "Guardrails implemented" or "Actively steering"
        if sees and acts:           has_visibility_acting += 1
        elif sees and not acts:     has_visibility_not_acting += 1
        elif not sees and acts:     no_visibility_acting += 1
        else:                       no_visibility_not_acting += 1
    total = has_visibility_acting + has_visibility_not_acting + no_visibility_acting + no_visibility_not_acting
    print(f"  Cross-tab Q5 visibility × Q6 pricing-action (n={total}):")
    print(f"    Sees & acts:        {has_visibility_acting:>3}  ({100*has_visibility_acting/total:.0f}%)  ← have both")
    print(f"    Sees, doesn't act:  {has_visibility_not_acting:>3}  ({100*has_visibility_not_acting/total:.0f}%)  ← KNOWING-DOING GAP")
    print(f"    Acts blindly:       {no_visibility_acting:>3}  ({100*no_visibility_acting/total:.0f}%)")
    print(f"    Neither:            {no_visibility_not_acting:>3}  ({100*no_visibility_not_acting/total:.0f}%)")

    # ===== H3: Are blockers consistent ACROSS plays per respondent? =====
    hr("H3 — Is there a meta-blocker across plays?")
    """Q4, Q7, Q10, Q13 all ask 'what's stopping you'. If the same theme recurs
    in a respondent's answers across plays, there's a meta-blocker."""
    BLOCKER_THEMES = {
        "ownership":   ["ownership", "champion"],
        "data":        ["data quality", "data sources", "fragmented data"],
        "metrics":     ["standardized metrics", "metrics"],
        "culture":     ["culture", "change management"],
        "tools":       ["tooling", "tools", "missing modeling"],
        "exec":        ["executive alignment", "exec alignment", "leadership"],
        "haven't focused": ["haven't focused", "haven’t focused", "we haven't focused"],
        "compensation": ["compensation"],
        "governance":  ["governance", "compliance"],
    }
    def classify_blocker(text):
        if not text: return None
        t = str(text).lower()
        themes = set()
        for theme, keywords in BLOCKER_THEMES.items():
            if any(k in t for k in keywords):
                themes.add(theme)
        return themes or {"other"}
    blocker_cols = [
        ("Q4 - Capital Allocation Challenge", False),
        ("Q7 - Margin Limitation",            False),
        ("Q10 - Productivity Blockers",       True),
        ("Q13 - Forecasting Gap",             True),
    ]
    theme_per_resp = defaultdict(Counter)
    for i, r in enumerate(pool):
        for col, multi in blocker_cols:
            v = r.get(col)
            if not v: continue
            if multi:
                for opt in str(v).split(";"):
                    themes = classify_blocker(opt)
                    for t in themes:
                        theme_per_resp[i][t] += 1
            else:
                themes = classify_blocker(v)
                for t in themes:
                    theme_per_resp[i][t] += 1
    # How many respondents have the SAME theme appear in 3+ play-blocker answers?
    recurring = Counter()
    for resp, cnt in theme_per_resp.items():
        for theme, n in cnt.items():
            if n >= 3:
                recurring[theme] += 1
    print(f"  Themes mentioned by a single respondent in 3+ play-blockers:")
    for theme, n in recurring.most_common():
        pct = 100 * n / len(pool)
        print(f"    {theme:18s}: {n} respondents ({pct:.0f}% of pool)")
    # Aggregate across all respondents
    agg_themes = Counter()
    for resp, cnt in theme_per_resp.items():
        for theme, n in cnt.items():
            agg_themes[theme] += n
    print(f"\n  Total mentions across all blocker questions (all respondents):")
    for theme, n in agg_themes.most_common():
        print(f"    {theme:18s}: {n} mentions")

    # ===== H4: PE vs non-PE — does it actually move maturity by play? =====
    hr("H4 — PE-backed vs non-PE: do they cluster differently per play?")
    """Jason's hypothesis was PE = Play 3. Test it for all 4 plays."""
    def own(r):
        _, o = data_mod.parse_q2(r.get("Q2 - Company Profile"))
        return o
    for q in ("Q3", "Q6", "Q8", "Q11"):
        pe_scores = []; nonpe_scores = []; pub_scores = []
        for r in pool:
            s = ladder_score(q, r.get(PLAY_COLS[q]))
            o = own(r)
            if s is None or o is None: continue
            if o == "PE-backed": pe_scores.append(s)
            elif o == "Private (not PE-backed)": nonpe_scores.append(s)
            elif o == "Public": pub_scores.append(s)
        if pe_scores and nonpe_scores:
            pe_avg = sum(pe_scores) / len(pe_scores)
            np_avg = sum(nonpe_scores) / len(nonpe_scores)
            pub_avg = sum(pub_scores) / len(pub_scores) if pub_scores else None
            delta = pe_avg - np_avg
            label = "Play 1 Capital Alloc" if q=="Q3" else \
                    "Play 2 Pricing" if q=="Q6" else \
                    "Play 3 AI for Ops" if q=="Q8" else \
                    "Play 4 Forecasting"
            print(f"  {label:24s}: PE avg={pe_avg:.2f} (n={len(pe_scores)})  "
                  f"non-PE avg={np_avg:.2f} (n={len(nonpe_scores)})  "
                  f"Δ={delta:+.2f}"
                  + (f"  Public n={len(pub_scores)} avg={pub_avg:.2f}" if pub_scores else ""))

    # ===== H5: Q12 Forecast usage — do CFOs ACTUALLY use forecasts? =====
    hr("H5 — Q12: Is forecasting actually being used for decisions?")
    c, n = data_mod.counts_for(pool, "Q12 - Forecast Usage")
    for k, v in c.most_common():
        print(f"  {100*v/n:>4.0f}%  {v:>2d}  {k}")
    print(f"  base n={n}")

    # ===== H6: Engagement (Q16 / Q17) by maturity =====
    hr("H6 — Who actually wants the benchmark? Engagement × maturity")
    """If laggards want it more, ANT can sell it as 'where to start.' If leaders
    want it, sell it as 'how to validate you're ahead.'"""
    for engagement_col, label in [("Q16 - Peer Insights Interest", "Q16 Peer benchmark"),
                                   ("Q17 - Panel Interest", "Q17 Panel participation")]:
        scores_by_interest = defaultdict(list)
        for r in pool:
            interest = r.get(engagement_col)
            if not interest: continue
            interest = str(interest).strip()
            # Use Q3+Q6+Q8+Q11 avg as maturity proxy
            scores = []
            for q in ("Q3","Q6","Q8","Q11"):
                s = ladder_score(q, r.get(PLAY_COLS[q]))
                if s is not None: scores.append(s)
            if not scores: continue
            avg = sum(scores) / len(scores)
            scores_by_interest[interest].append(avg)
        print(f"  {label}:")
        for k, arr in sorted(scores_by_interest.items(), key=lambda x: -len(x[1])):
            mavg = sum(arr)/len(arr) if arr else 0
            print(f"    {k:36s}  n={len(arr):>2d}  avg maturity={mavg:.2f}")

    # ===== H7: Role differences — CFO vs Other =====
    hr("H7 — Do CFOs answer differently than 'Other senior finance leaders'?")
    for q in ("Q3", "Q6", "Q8", "Q11"):
        by_role = defaultdict(list)
        for r in pool:
            role = r.get("Q1 - Role")
            s = ladder_score(q, r.get(PLAY_COLS[q]))
            if not role or s is None: continue
            by_role[role].append(s)
        label = "Play 1 Capital" if q=="Q3" else "Play 2 Pricing" if q=="Q6" else \
                "Play 3 AI Ops" if q=="Q8" else "Play 4 Forecasting"
        print(f"  {label}:")
        for role, arr in sorted(by_role.items(), key=lambda x: -len(x[1])):
            if len(arr) < 3: continue
            print(f"    {role:32s}  n={len(arr):>2d}  avg={sum(arr)/len(arr):.2f}")

    # ===== H8: Q9 AI impact areas (multi-select) — where do CFOs see AI delivering? =====
    hr("H8 — Where do CFOs see AI delivering operational value? (Q9 multi-select)")
    c, n = data_mod.counts_for(pool, "Q9 - AI Impact Areas", multiselect=True)
    print(f"  base n={n} respondents (multi-select)")
    for k, v in c.most_common():
        print(f"    {100*v/n:>4.0f}%  {v:>2d}  {k}")

    # ===== H9: Q14 free-text themes — what do CFOs say is the 5th play? =====
    hr("H9 — Q14 free-text 'missing play / other initiative' answers")
    seen = []
    for r in pool:
        v = r.get("Q14 - Missing Play (Other Initiative)")
        if v and str(v).strip():
            seen.append(str(v).strip())
    print(f"  {len(seen)} respondents wrote something in Q14:")
    for i, t in enumerate(seen, 1):
        snippet = t if len(t) < 110 else t[:107] + "…"
        print(f"  [{i:>2}] {snippet}")


if __name__ == "__main__":
    main()
