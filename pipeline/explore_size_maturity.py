"""One-off exploration: does company size correlate with maturity per play?

Slices the survey data by revenue band × maturity bucket for each of the four plays.
Prints multiple cuts so we can spot signal vs noise before committing to slide design.

Run: .venv/bin/python -m pipeline.explore_size_maturity
"""

from collections import Counter, defaultdict
from . import data as data_mod


# Bucketing spec (mirrors charts.render_maturity)
MATURITY = {
    "Play 1 — Capital Allocation": {
        "col": "Q3 - Capital Allocation Maturity",
        "laggard": ["Not on our radar", "Exploring / researching"],
        "middle":  ["Planning to implement", "Piloted in one area"],
        "leader":  ["Implemented for major investments", "Fully embedded and closed-loop"],
    },
    "Play 2 — Pricing":              {
        "col": "Q6 - Pricing Analytics",
        "laggard": ["Not yet", "Considering it"],
        "middle":  ["Analysis only"],
        "leader":  ["Guardrails implemented", "Actively steering pricing"],
    },
    "Play 3 — AI for Ops":           {
        "col": "Q8 - AI Operational Productivity",
        "laggard": ["Not on our radar", "Exploring opportunities"],
        "middle":  ["Planning specific initiatives", "Small pilots"],
        "leader":  ["Department-level impact", "Company-wide operating model shift"],
    },
    "Play 4 — Forecasting":          {
        "col": "Q11 - Forecasting Approach",
        "laggard": ["Static annual budget", "Rolling forecast (manual)"],
        "middle":  ["Planning to modernize"],
        "leader":  ["System-driven rolling forecast", "Predictive / scenario-based"],
    },
}

REV_ORDER = ["Under $50M", "$50M - $100M", "$100M - $250M",
             "$250M - $500M", "$500M - $1B", "Over $1B"]

# Practical grouping for small-N world: two buckets
SMALL = {"Under $50M", "$50M - $100M", "$100M - $250M"}
LARGE = {"$250M - $500M", "$500M - $1B", "Over $1B"}


def classify(value, spec):
    if value in spec["laggard"]: return "laggard"
    if value in spec["middle"]:  return "middle"
    if value in spec["leader"]:  return "leader"
    return None


def main():
    done, partials = data_mod.load_data()
    pool = done + partials
    print(f"\nLoaded {len(done)} done + {len(partials)} partials = {len(pool)} total records")

    # Attach revenue to each record from Q2 parse
    rev_per_rec = []
    for r in pool:
        rev, _own = data_mod.parse_q2(r.get("Q2 - Company Profile"))
        rev_per_rec.append(rev)

    # Overall revenue distribution in pool (across all records)
    rev_counter = Counter([r for r in rev_per_rec if r])
    print("\n=== Revenue band counts in pool (where reported) ===")
    for band in REV_ORDER:
        print(f"  {band:18s}: {rev_counter.get(band, 0)}")
    print(f"  TOTAL with revenue: {sum(rev_counter.values())}")

    # ----- CUT A: maturity bucket counts per revenue band, per play -----
    print("\n=== CUT A — Maturity × Revenue band, per play (counts) ===")
    for play_name, spec in MATURITY.items():
        col = spec["col"]
        # cell[band][bucket] = count
        cell = defaultdict(lambda: Counter())
        ans_per_band = Counter()
        for r, rev in zip(pool, rev_per_rec):
            ans = r.get(col)
            if not ans or not rev:
                continue
            bucket = classify(str(ans).strip(), spec)
            if bucket is None:
                continue
            cell[rev][bucket] += 1
            ans_per_band[rev] += 1

        print(f"\n  --- {play_name} (col={col}) ---")
        print(f"  {'Band':18s}  {'n':>4s}  {'lag':>5s} {'mid':>5s} {'lead':>5s}   {'lag%':>5s} {'mid%':>5s} {'lead%':>5s}")
        for band in REV_ORDER:
            n = ans_per_band.get(band, 0)
            if n == 0:
                continue
            lag = cell[band].get("laggard", 0)
            mid = cell[band].get("middle", 0)
            lead = cell[band].get("leader", 0)
            print(f"  {band:18s}  {n:>4d}  {lag:>5d} {mid:>5d} {lead:>5d}   "
                  f"{100*lag/n:>4.0f}% {100*mid/n:>4.0f}% {100*lead/n:>4.0f}%")

    # ----- CUT B: collapse to SMALL vs LARGE (under $250M vs $250M+) -----
    print("\n\n=== CUT B — Maturity × SMALL (<$250M) vs LARGE (≥$250M), per play ===")
    for play_name, spec in MATURITY.items():
        col = spec["col"]
        small_c = Counter()
        large_c = Counter()
        small_n = large_n = 0
        for r, rev in zip(pool, rev_per_rec):
            ans = r.get(col)
            if not ans or not rev:
                continue
            bucket = classify(str(ans).strip(), spec)
            if bucket is None:
                continue
            if rev in SMALL:
                small_c[bucket] += 1; small_n += 1
            elif rev in LARGE:
                large_c[bucket] += 1; large_n += 1

        print(f"\n  --- {play_name} ---")
        print(f"  SMALL (<$250M, n={small_n}):")
        for b in ("laggard", "middle", "leader"):
            print(f"    {b:8s}: {small_c[b]:>2d}  ({100*small_c[b]/small_n if small_n else 0:>4.0f}%)")
        print(f"  LARGE (≥$250M, n={large_n}):")
        for b in ("laggard", "middle", "leader"):
            print(f"    {b:8s}: {large_c[b]:>2d}  ({100*large_c[b]/large_n if large_n else 0:>4.0f}%)")

        # Headline delta — leader rate, large minus small
        if small_n and large_n:
            small_lead_pct = 100 * small_c["leader"] / small_n
            large_lead_pct = 100 * large_c["leader"] / large_n
            small_lag_pct = 100 * small_c["laggard"] / small_n
            large_lag_pct = 100 * large_c["laggard"] / large_n
            print(f"  Δ leader%: SMALL {small_lead_pct:.0f}% vs LARGE {large_lead_pct:.0f}%  "
                  f"(LARGE - SMALL = {large_lead_pct - small_lead_pct:+.0f} pts)")
            print(f"  Δ laggard%: SMALL {small_lag_pct:.0f}% vs LARGE {large_lag_pct:.0f}%  "
                  f"(LARGE - SMALL = {large_lag_pct - small_lag_pct:+.0f} pts)")


if __name__ == "__main__":
    main()
