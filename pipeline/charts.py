"""Chart rendering for the CFO Playbook deck.

Ported from survey-results/build_deck.py with one change: charts output SVG
instead of PNG so they embed cleanly in the HTML deck and scale without loss.

Brand constants mirror altus-nova-brand-style-guide.md.
"""

import math
import re
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib import rcParams
from matplotlib.patches import Rectangle

from . import data as data_mod


# ---------- PATHS ----------
PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
ASSETS = DECK_DIR / "assets"
OUT = DECK_DIR / "out"
CHARTS = OUT / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)
FONT_OSWALD = ASSETS / "fonts" / "Oswald.ttf"


# ---------- BRAND COLORS (Altus Nova) ----------
C_PRIMARY = "#03bcf9"
C_DARK = "#414772"
C_TEAL = "#44bdac"
C_LAVENDER = "#a89cc8"
C_DEEP = "#2f6685"
C_OLIVE = "#657228"
C_BODY = "#4d4d4d"
C_MUTED = "#808080"
C_LIGHTGREY = "#f2f2f2"
C_BORDER = "#aeb2d1"
C_WHITE = "#ffffff"
# Slide background color (--c-paper in style.css). Used as SVG facecolor so charts
# blend seamlessly with the slide. Pure white still used for pie wedge separators
# and centered % labels where contrast matters.
C_PAPER = "#fcfcfd"
PALETTE = [C_PRIMARY, C_DARK, C_TEAL, C_LAVENDER, C_DEEP, C_OLIVE]


# ---------- FONTS ----------
if FONT_OSWALD.exists():
    fm.fontManager.addfont(str(FONT_OSWALD))
TITLE_FONT = "Oswald"
BODY_FONT = "Helvetica Neue"

rcParams["font.family"] = BODY_FONT
rcParams["font.size"] = 10
rcParams["axes.edgecolor"] = C_BORDER
rcParams["axes.linewidth"] = 0.8
rcParams["axes.labelcolor"] = C_BODY
rcParams["xtick.color"] = C_BODY
rcParams["ytick.color"] = C_BODY
rcParams["text.color"] = C_BODY
rcParams["grid.color"] = C_LIGHTGREY
rcParams["grid.linewidth"] = 0.8
rcParams["svg.fonttype"] = "none"  # keep text as text in SVG, not paths


# ---------- HELPERS ----------
def _style_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(C_BORDER)
    ax.spines["bottom"].set_color(C_BORDER)
    ax.tick_params(axis="both", length=0)


def _title(ax, text, subtext=None):
    ax.set_title(text, fontname=TITLE_FONT, fontsize=18, fontweight="medium",
                 color=C_DARK, loc="left", pad=36)
    if subtext:
        ax.text(0, 1.06, subtext, transform=ax.transAxes, fontsize=10, color=C_MUTED,
                ha="left", va="bottom")


def _annotate_hint(fig, text):
    """Bottom-right italic hint (e.g., multi-select note). No 'n=X' on the slide face."""
    cleaned = re.sub(r"n\s*=\s*[^·()]+(·\s*)?", "", text).strip()
    if cleaned:
        fig.text(0.99, 0.01, cleaned, ha="right", va="bottom",
                 fontsize=8, color=C_MUTED, family=BODY_FONT, style="italic")


def _save_svg(fig, out_path):
    """Save matplotlib figure as SVG with tight bbox + slide-paper face.

    facecolor is C_PAPER (not pure white) so the chart blends with the slide
    background (--c-paper #fcfcfd) and doesn't sit on a visible white rectangle.
    """
    fig.savefig(out_path, format="svg", bbox_inches="tight", facecolor=C_PAPER)
    plt.close(fig)


# ---------- CHART RENDERERS ----------
def pie_chart(counts, n, title, subtext, out_path, figsize=(4.5, 4.5), order=None):
    fig, ax = plt.subplots(figsize=figsize)
    if order:
        items = [(k, counts.get(k, 0)) for k in order if counts.get(k, 0) > 0]
    else:
        items = counts.most_common()
    values = [v for _, v in items]
    labels = [k for k, _ in items]
    colors = PALETTE[: len(values)]
    wedges, _ = ax.pie(
        values, colors=colors, startangle=90, counterclock=False,
        wedgeprops=dict(linewidth=1.5, edgecolor=C_WHITE),
    )
    total = sum(values)
    for w, v, lab in zip(wedges, values, labels):
        pct = 100 * v / total
        ang = (w.theta1 + w.theta2) / 2
        rad = math.radians(ang)
        cx, cy = math.cos(rad), math.sin(rad)
        ax.text(0.62 * cx, 0.62 * cy, f"{pct:.0f}%", ha="center", va="center",
                fontsize=11, fontweight="bold", color=C_WHITE, family=BODY_FONT)
        ax.text(1.12 * cx, 1.12 * cy, lab,
                ha="center" if abs(cx) < 0.3 else ("left" if cx > 0 else "right"),
                va="center", fontsize=9, color=C_BODY, family=BODY_FONT, wrap=True)
    ax.set_title(title, fontname=TITLE_FONT, fontsize=14, color=C_DARK, pad=18)
    if subtext:
        ax.text(0.5, -0.08, subtext, transform=ax.transAxes, ha="center", fontsize=9,
                color=C_MUTED, style="italic")
    fig.tight_layout()
    _save_svg(fig, out_path)


def ranked_bar(counts, n, title, out_path, subtext=None, figsize=(9, 5),
               highlight_top=False, label_maxlen=60):
    items = counts.most_common()
    labels = [k if len(k) <= label_maxlen else k[:label_maxlen - 1] + "…" for k, _ in items]
    values = [v for _, v in items]
    pcts = [100 * v / n for v in values]

    fig, ax = plt.subplots(figsize=figsize)
    # All bars dark blue. Cyan is reserved for the "Operationalized" bucket on
    # maturity charts; using it as a "biggest item" highlight here would create
    # a false semantic association. `highlight_top` left as an opt-in if a future
    # chart genuinely needs visual emphasis on the top item — default off.
    colors = [C_PRIMARY if (i == 0 and highlight_top) else C_DARK for i in range(len(items))]
    y = list(range(len(labels)))[::-1]
    ax.barh(y, pcts, color=colors, height=0.7)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10, family=BODY_FONT, color=C_BODY)
    ax.set_xlim(0, max(pcts) * 1.25)
    ax.tick_params(axis="x", labelsize=8, colors=C_MUTED)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x)}%"))
    ax.grid(axis="x", linestyle="-", alpha=0.6, zorder=0)
    ax.set_axisbelow(True)
    _style_axes(ax)
    for yi, pct in zip(y, pcts):
        ax.text(pct + 0.8, yi, f"{pct:.0f}%", va="center",
                fontsize=10, color=C_BODY, family=BODY_FONT, fontweight="bold")
    _title(ax, title, subtext)
    fig.tight_layout()
    _save_svg(fig, out_path)


def ladder_bar(counts, n, title, stage_order, out_path, subtext=None,
               figsize=(9, 4.5), label_maxlen=45, bucket_spec=None):
    """Bar chart preserving maturity stage order (laggard at top).

    Coloring:
      - If `bucket_spec` is given (shape: {"laggard": [...], "middle": [...],
        "leader": [...]}) — each bar is colored by its maturity bucket, matching
        the slide-5 maturity legend exactly:
          Foundational/laggard → C_DARK (dark blue)
          Developing/middle    → C_BORDER (lavender-grey)
          Operationalized/leader → C_PRIMARY (cyan / light blue)
      - Otherwise (default) — mode bar is highlighted cyan, others dark blue.
        Used for non-maturity ladder questions (e.g. Q5 profitability visibility).
    """
    items = [(s, counts.get(s, 0)) for s in stage_order]
    labels = [s if len(s) <= label_maxlen else s[:label_maxlen - 1] + "…" for s, _ in items]
    values = [v for _, v in items]
    pcts = [100 * v / n if n else 0 for v in values]

    fig, ax = plt.subplots(figsize=figsize)
    if bucket_spec is not None:
        # Bucket-coloring: lookup each stage in the bucket_spec.
        # Validate: every stage_order entry must be in exactly one bucket.
        bucket_color_for = {}
        for k in bucket_spec.get("laggard", []):  bucket_color_for[k] = C_DARK
        for k in bucket_spec.get("middle", []):   bucket_color_for[k] = C_BORDER
        for k in bucket_spec.get("leader", []):   bucket_color_for[k] = C_PRIMARY
        missing = [s for s in stage_order if s not in bucket_color_for]
        if missing:
            raise ValueError(
                f"ladder_bar bucket_spec missing buckets for stages: {missing}. "
                f"Every entry in stage_order must appear in laggard/middle/leader."
            )
        colors = [bucket_color_for[s] for s in stage_order]
    else:
        # Default: all bars dark blue. Cyan is reserved for the "Operationalized"
        # bucket on maturity charts — using it as a "biggest item" highlight here
        # would create a false semantic association.
        colors = [C_DARK] * len(items)
    y = list(range(len(labels)))[::-1]
    ax.barh(y, pcts, color=colors, height=0.7)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10, family=BODY_FONT, color=C_BODY)
    ax.set_xlim(0, max(pcts + [1]) * 1.25)
    ax.tick_params(axis="x", labelsize=8, colors=C_MUTED)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x)}%"))
    ax.grid(axis="x", linestyle="-", alpha=0.6, zorder=0)
    ax.set_axisbelow(True)
    _style_axes(ax)
    for yi, pct in zip(y, pcts):
        ax.text(pct + 0.8, yi, f"{pct:.0f}%", va="center",
                fontsize=10, color=C_BODY, family=BODY_FONT, fontweight="bold")
    _title(ax, title, subtext)
    fig.tight_layout()
    _save_svg(fig, out_path)


def multi_select_bar(counts, n, title, out_path, subtext=None, figsize=(9, 4.5),
                     label_maxlen=60):
    """Multi-select: % of respondents who selected each option (sums >100%)."""
    items = counts.most_common()
    labels = [k if len(k) <= label_maxlen else k[:label_maxlen - 1] + "…" for k, _ in items]
    values = [v for _, v in items]
    pcts = [100 * v / n for v in values]

    fig, ax = plt.subplots(figsize=figsize)
    # All bars dark blue (see ranked_bar / ladder_bar — cyan is reserved for the
    # Operationalized bucket on maturity charts).
    colors = [C_DARK] * len(items)
    y = list(range(len(labels)))[::-1]
    ax.barh(y, pcts, color=colors, height=0.7)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10, family=BODY_FONT, color=C_BODY)
    ax.set_xlim(0, max(pcts) * 1.25)
    ax.tick_params(axis="x", labelsize=8, colors=C_MUTED)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x)}%"))
    ax.grid(axis="x", linestyle="-", alpha=0.6, zorder=0)
    ax.set_axisbelow(True)
    _style_axes(ax)
    for yi, pct in zip(y, pcts):
        ax.text(pct + 0.8, yi, f"{pct:.0f}%", va="center",
                fontsize=10, color=C_BODY, family=BODY_FONT, fontweight="bold")
    _title(ax, title, subtext)
    _annotate_hint(fig, "(Multi-select — percentages sum above 100%)")
    fig.tight_layout()
    _save_svg(fig, out_path)


def single_pie(counts, title, out_path, subtext=None, order=None, figsize=(4.5, 4.5), palette=None):
    """One pie. Used for profile-block (pie + callout as a coupled unit).

    Locks coordinate system so every pie SVG renders with the same circle size.
    matplotlib's bbox_inches="tight" used to crop differently per pie depending on
    label extents, producing visually different pie sizes across slide-2 blocks.
    Now we set fixed axes limits + save WITHOUT tight crop so each SVG has the
    same coordinate space.
    """
    if order:
        items = [(k, counts.get(k, 0)) for k in order if counts.get(k, 0) > 0]
    else:
        items = counts.most_common()
    values = [v for _, v in items]
    labels = [k for k, _ in items]
    PIE_PALETTE = palette if palette else [C_DARK, C_PRIMARY, C_TEAL, C_LAVENDER, C_DEEP, C_OLIVE]
    colors = PIE_PALETTE[: len(values)]
    total = sum(values)

    fig, ax = plt.subplots(figsize=figsize)
    wedges, _ = ax.pie(
        values, colors=colors, startangle=90, counterclock=False,
        wedgeprops=dict(linewidth=1.5, edgecolor=C_PAPER),
    )
    for w, v, lab in zip(wedges, values, labels):
        pct = 100 * v / total
        ang = (w.theta1 + w.theta2) / 2
        rad = math.radians(ang)
        cx, cy = math.cos(rad), math.sin(rad)
        if pct >= 8:
            ax.text(0.62 * cx, 0.62 * cy, f"{pct:.0f}%", ha="center", va="center",
                    fontsize=11, fontweight="bold", color=C_WHITE, family=BODY_FONT)
        short_lab = lab if len(lab) <= 22 else lab[:21] + "…"
        ax.text(1.18 * cx, 1.18 * cy,
                f"{short_lab}\n{pct:.0f}%" if pct < 8 else short_lab,
                ha="center" if abs(cx) < 0.3 else ("left" if cx > 0 else "right"),
                va="center", fontsize=8.5, color=C_BODY, family=BODY_FONT)
    ax.set_title(title, fontname=TITLE_FONT, fontsize=14, color=C_DARK, pad=20)
    if subtext:
        ax.text(0.5, -0.08, subtext, transform=ax.transAxes, ha="center",
                fontsize=8.5, color=C_MUTED, style="italic")
    # Lock to a fixed square coordinate window so every pie SVG is the same size.
    # Tightened from ±1.7 to ±1.55 to scale the pie ~10% larger relative to the canvas.
    ax.set_xlim(-1.55, 1.55)
    ax.set_ylim(-1.55, 1.55)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    # DO NOT tight_layout — it resizes axes per-figure based on label extent,
    # which is exactly what made the Role pie larger than the others.
    # Pin axes to a fixed fraction of the figure so every pie renders identically.
    ax.set_position([0.05, 0.05, 0.9, 0.85])
    fig.savefig(out_path, format="svg", facecolor=C_PAPER)
    plt.close(fig)


def three_pies(data, out_path, figsize=(14, 5)):
    """Respondent profile: 3 pies (role / revenue / ownership)."""
    fig, axes = plt.subplots(1, 3, figsize=figsize)
    for ax, (counts, n, title, subtext, order) in zip(axes, data):
        if order:
            items = [(k, counts.get(k, 0)) for k in order if counts.get(k, 0) > 0]
        else:
            items = counts.most_common()
        values = [v for _, v in items]
        labels = [k for k, _ in items]
        PIE_PALETTE = [C_DARK, C_PRIMARY, C_TEAL, C_LAVENDER, C_DEEP, C_OLIVE]
        colors = PIE_PALETTE[: len(values)]
        total = sum(values)
        wedges, _ = ax.pie(
            values, colors=colors, startangle=90, counterclock=False,
            wedgeprops=dict(linewidth=1.5, edgecolor=C_WHITE),
        )
        for w, v, lab in zip(wedges, values, labels):
            pct = 100 * v / total
            ang = (w.theta1 + w.theta2) / 2
            rad = math.radians(ang)
            cx, cy = math.cos(rad), math.sin(rad)
            if pct >= 8:
                ax.text(0.62 * cx, 0.62 * cy, f"{pct:.0f}%", ha="center", va="center",
                        fontsize=11, fontweight="bold", color=C_WHITE, family=BODY_FONT)
            short_lab = lab if len(lab) <= 22 else lab[:21] + "…"
            ax.text(1.18 * cx, 1.18 * cy,
                    f"{short_lab}\n{pct:.0f}%" if pct < 8 else short_lab,
                    ha="center" if abs(cx) < 0.3 else ("left" if cx > 0 else "right"),
                    va="center", fontsize=8.5, color=C_BODY, family=BODY_FONT)
        ax.set_title(title, fontname=TITLE_FONT, fontsize=14, color=C_DARK, pad=20)
        if subtext:
            ax.text(0.5, -0.08, subtext, transform=ax.transAxes, ha="center",
                    fontsize=8.5, color=C_MUTED, style="italic")
    fig.tight_layout()
    _save_svg(fig, out_path)


MATURITY_FOR_APPENDIX = None  # set after generate_charts loads the spec


# ---------- MATURITY BUCKET SPEC (single source of truth) ----------
# Used by:
#   - slide 5 (render_maturity stacked chart, via paths["maturity_spec"])
#   - slide 6 (methodology table, via content.py reading paths["maturity_spec"])
#   - slides 7-10 (per-play ladder bars colored by bucket — see ladder_bar)
#
# Bucket → color (matches slide 5 legend exactly):
#   laggard / Foundational   → C_DARK    (dark blue)
#   middle  / Developing     → C_BORDER  (lavender-grey)
#   leader  / Operationalized → C_PRIMARY (cyan / light blue)
#
# GUARD: every Likert option that appears in `stage_order` for a maturity
# question MUST appear in exactly one bucket here. ladder_bar will raise
# if a stage is unmapped.
MATURITY_SPEC = {
    "Play 1 · Capital Allocation": {
        "laggard": ["Not on our radar", "Exploring / researching"],
        "middle": ["Planning to implement", "Piloted in one area"],
        "leader": ["Implemented for major investments", "Fully embedded and closed-loop"],
        "col": "Q3 - Capital Allocation Maturity",
        "qref": "Q3",
        "question": "Where are you on implementing a structured, data-backed capital allocation process?",
    },
    "Play 2 · Pricing (behavior)": {
        "laggard": ["Not yet", "Considering it"],
        "middle": ["Analysis only"],
        "leader": ["Guardrails implemented", "Actively steering pricing"],
        "col": "Q6 - Pricing Analytics",
        "qref": "Q6",
        "question": "Have you used analytics or AI to guide pricing or discounting decisions?",
    },
    "Play 3 · AI for Ops": {
        "laggard": ["Not on our radar", "Exploring opportunities"],
        "middle": ["Planning specific initiatives", "Small pilots"],
        "leader": ["Department-level impact", "Company-wide operating model shift"],
        "col": "Q8 - AI Operational Productivity",
        "qref": "Q8",
        "question": "Have you used data-driven AI to reduce operational friction or increase revenue per employee?",
    },
    "Play 4 · Forecasting": {
        "laggard": ["Static annual budget", "Rolling forecast (manual)"],
        "middle": ["Planning to modernize"],
        "leader": ["System-driven rolling forecast", "Predictive / scenario-based"],
        "col": "Q11 - Forecasting Approach",
        "qref": "Q11",
        "question": "How do you forecast today?",
    },
}


SMALL_BANDS = {"Under $50M", "$50M - $100M", "$100M - $250M"}
LARGE_BANDS = {"$250M - $500M", "$500M - $1B", "Over $1B"}


def _maturity_by_size(pool, maturity_spec):
    """Bucket maturity per play by SMALL (<$250M) vs LARGE (≥$250M) cohort.

    Returns a list of dicts, one per play, each with small_n / large_n and
    laggard/middle/leader percentages for each cohort.
    """
    rows = []
    for play, spec in maturity_spec.items():
        col = spec["col"]
        small = {"lag": 0, "mid": 0, "lead": 0, "n": 0}
        large = {"lag": 0, "mid": 0, "lead": 0, "n": 0}
        for r in pool:
            v = r.get(col)
            if not v: continue
            v = str(v).strip()
            if v in spec["laggard"]:   bucket = "lag"
            elif v in spec["middle"]:  bucket = "mid"
            elif v in spec["leader"]:  bucket = "lead"
            else: continue
            rev, _ = data_mod.parse_q2(r.get("Q2 - Company Profile"))
            if rev in SMALL_BANDS:
                small[bucket] += 1; small["n"] += 1
            elif rev in LARGE_BANDS:
                large[bucket] += 1; large["n"] += 1
        rows.append({
            "play": play,
            "small_n": small["n"], "large_n": large["n"],
            "small_lag_pct":  round(100 * small["lag"]  / small["n"]) if small["n"] else 0,
            "small_mid_pct":  round(100 * small["mid"]  / small["n"]) if small["n"] else 0,
            "small_lead_pct": round(100 * small["lead"] / small["n"]) if small["n"] else 0,
            "large_lag_pct":  round(100 * large["lag"]  / large["n"]) if large["n"] else 0,
            "large_mid_pct":  round(100 * large["mid"]  / large["n"]) if large["n"] else 0,
            "large_lead_pct": round(100 * large["lead"] / large["n"]) if large["n"] else 0,
        })
    return rows


def render_maturity_by_size(rows, out_path,
                            bucket_labels=("Foundational", "Developing", "Operationalized")):
    """One chart per play (2x2 grid), each with two stacked bars (SMALL / LARGE)."""
    # Wider + taller now that the chart owns its own slide.
    fig, axes = plt.subplots(2, 2, figsize=(16, 7.5))
    axes = axes.flatten()
    for ax, row in zip(axes, rows):
        play = row["play"]
        labels = [f"SMALL  <$250M\n n={row['small_n']}",
                  f"LARGE  ≥$250M\n n={row['large_n']}"]
        lags  = [row["small_lag_pct"],  row["large_lag_pct"]]
        mids  = [row["small_mid_pct"],  row["large_mid_pct"]]
        leads = [row["small_lead_pct"], row["large_lead_pct"]]
        y = [1, 0]
        ax.barh(y, lags, color=C_DARK, height=0.55)
        ax.barh(y, mids, left=lags, color=C_BORDER, height=0.55)
        ax.barh(y, leads, left=[lags[i]+mids[i] for i in range(2)], color=C_PRIMARY, height=0.55)
        for i, yi in enumerate(y):
            lag, mid, lead = lags[i], mids[i], leads[i]
            if lag >= 8:
                ax.text(lag/2, yi, f"{lag}%", ha="center", va="center",
                        fontsize=9, color=C_WHITE, fontweight="bold", family=BODY_FONT)
            if mid >= 8:
                ax.text(lag + mid/2, yi, f"{mid}%", ha="center", va="center",
                        fontsize=9, color=C_WHITE, fontweight="bold", family=BODY_FONT)
            if lead >= 8:
                ax.text(lag + mid + lead/2, yi, f"{lead}%", ha="center", va="center",
                        fontsize=9, color=C_WHITE, fontweight="bold", family=BODY_FONT)
        ax.set_yticks(y)
        ax.set_yticklabels(labels, fontsize=8.5, family=BODY_FONT, color=C_BODY)
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 50, 100])
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x)}%"))
        ax.tick_params(axis="x", labelsize=7, colors=C_MUTED)
        _style_axes(ax)
        ax.grid(False)
        ax.set_title(play, fontname=TITLE_FONT, fontsize=12, color=C_DARK,
                     loc="left", pad=8)
        # Delta annotation — only call out when there's a real swing
        delta_lead = leads[1] - leads[0]
        delta_lag  = lags[1] - lags[0]
        if abs(delta_lead) >= 10 or abs(delta_lag) >= 10:
            annotation = f"LARGE leader: {leads[1]}%  vs SMALL: {leads[0]}%  (Δ {delta_lead:+}pt)"
            ax.text(0.99, -0.32, annotation, transform=ax.transAxes, ha="right", va="top",
                    fontsize=8, color=C_PRIMARY, family=BODY_FONT, fontweight="bold")
        else:
            ax.text(0.99, -0.32, f"no meaningful size signal  (Δ {delta_lead:+}pt)",
                    transform=ax.transAxes, ha="right", va="top",
                    fontsize=8, color=C_MUTED, family=BODY_FONT, style="italic")
    # Shared legend below the grid
    legend_handles = [
        plt.Rectangle((0,0),1,1, facecolor=C_DARK),
        plt.Rectangle((0,0),1,1, facecolor=C_BORDER),
        plt.Rectangle((0,0),1,1, facecolor=C_PRIMARY),
    ]
    fig.legend(legend_handles, list(bucket_labels), loc="lower center",
               ncol=3, frameon=False, fontsize=10, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    _save_svg(fig, out_path)


def render_maturity(done, maturity, out_path, bucket_labels=("Laggard", "Middle", "Leader")):
    """Stacked horizontal bars per play. `bucket_labels` controls legend reframing.

    `maturity` is a dict: { play_name: {"laggard": [...likert...], "middle": [...], "leader": [...], "col": "Q3..."} }
    `bucket_labels` defaults to legacy ("Laggard", "Middle", "Leader"). Apr 29 directive
    is to replace with risk-appropriate language — pass e.g. ("Foundational", "Developing",
    "Operationalized") to apply the reframe.
    """
    play_names = list(maturity.keys())
    rows = []
    for play, spec in maturity.items():
        col = spec["col"]
        c = Counter()
        n = 0
        for r in done:
            v = r.get(col)
            if v in (None, ""):
                continue
            n += 1
            c[str(v).strip()] += 1
        lagg = sum(c.get(k, 0) for k in spec["laggard"])
        mid = sum(c.get(k, 0) for k in spec["middle"])
        lead = sum(c.get(k, 0) for k in spec["leader"])
        mapped = lagg + mid + lead
        if mapped < n:
            mid += (n - mapped)
        rows.append((play, n, lagg, mid, lead))

    fig, ax = plt.subplots(figsize=(12, 4.0))  # bumped 2026-05-13 — user wanted chart ~20% bigger
    y = list(range(len(play_names)))[::-1]
    for i, (_, n, lagg, mid, lead) in enumerate(rows):
        pct_l = 100 * lagg / n if n else 0
        pct_m = 100 * mid / n if n else 0
        pct_lead = 100 * lead / n if n else 0
        yi = y[i]
        ax.barh(yi, pct_l, color=C_DARK, height=0.55)
        ax.barh(yi, pct_m, left=pct_l, color=C_BORDER, height=0.55)
        ax.barh(yi, pct_lead, left=pct_l + pct_m, color=C_PRIMARY, height=0.55)
        if pct_l >= 7:
            ax.text(pct_l / 2, yi, f"{pct_l:.0f}%", ha="center", va="center",
                    fontsize=10, color=C_WHITE, fontweight="bold", family=BODY_FONT)
        if pct_m >= 7:
            ax.text(pct_l + pct_m / 2, yi, f"{pct_m:.0f}%", ha="center", va="center",
                    fontsize=10, color=C_WHITE, fontweight="bold", family=BODY_FONT)
        if pct_lead >= 7:
            ax.text(pct_l + pct_m + pct_lead / 2, yi, f"{pct_lead:.0f}%", ha="center", va="center",
                    fontsize=10, color=C_WHITE, fontweight="bold", family=BODY_FONT)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=11, family=BODY_FONT, color=C_DARK)
    ax.set_xlim(0, 100)
    ax.tick_params(axis="x", labelsize=8, colors=C_MUTED)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x)}%"))
    _style_axes(ax)
    ax.grid(False)
    legend_items = [
        (C_DARK, bucket_labels[0]),
        (C_BORDER, bucket_labels[1]),
        (C_PRIMARY, bucket_labels[2]),
    ]
    legend_y = -0.18
    x_cursor = 0.0
    for color, label in legend_items:
        rect = Rectangle((x_cursor, legend_y), 0.014, 0.028, transform=ax.transAxes,
                         facecolor=color, edgecolor="none", clip_on=False)
        ax.add_patch(rect)
        ax.text(x_cursor + 0.020, legend_y + 0.014, label, color=C_BODY, fontsize=9,
                transform=ax.transAxes, family=BODY_FONT, va="center")
        x_cursor += 0.028 + 0.007 * len(label) + 0.04
    fig.tight_layout()
    _save_svg(fig, out_path)
    return rows  # (play, n, lagg, mid, lead) tuples so the slide can quote numbers


# ---------- CHART ORCHESTRATION ----------
def generate_charts(done, partials_only):
    """Generate all SVG charts. Returns dict of name -> Path."""
    pool = done + partials_only
    paths = {}

    # ===== Respondent profile: 3 pies =====
    role_counts_d, n_role_d = data_mod.counts_for(done, "Q1 - Role")
    rev_counts_d = Counter()
    own_counts_d = Counter()
    n_rev_d = n_own_d = 0
    for r in done:
        rev, own = data_mod.parse_q2(r.get("Q2 - Company Profile"))
        if rev:
            rev_counts_d[rev] += 1
            n_rev_d += 1
        if own:
            own_counts_d[own] += 1
            n_own_d += 1
    # Keep $ on revenue per user 2026-05-14. En-dashes for tight visual rhythm.
    rev_label_map = {
        "Under $50M": "Under $50M", "$50M - $100M": "$50 – $100M",
        "$100M - $250M": "$100 – $250M", "$250M - $500M": "$250 – $500M",
        "$500M - $1B": "$500M – $1B", "Over $1B": "Over $1B",
    }
    rev_counts_d = Counter({rev_label_map.get(k, k): v for k, v in rev_counts_d.items()})
    rev_order = ["Under $50M", "$50 – $100M", "$100 – $250M", "$250 – $500M", "$500M – $1B", "Over $1B"]
    # Shorter label so it doesn't get clipped on the left side of the Role pie.
    role_label_map = {"Other senior finance leader": "Other Sr Finance"}
    own_label_map = {"Private (not PE-backed)": "Private (non-PE)"}
    role_counts_d = Counter({role_label_map.get(k, k): v for k, v in role_counts_d.items()})
    own_counts_d = Counter({own_label_map.get(k, k): v for k, v in own_counts_d.items()})
    role_order = ["CFO", "Other Sr Finance", "Controller", "VP Finance", "Head of FP&A"]
    own_order = ["Private (non-PE)", "PE-backed", "Public"]
    # ----- PROFILE BLOCKS — pie + callout coupled together -----
    # Each block is rendered as a single unit (pie above, callout below) in HTML.
    # Pie + callout share the same Counter, so they can NEVER be out of sync.
    #
    # GUARD: anyone editing must update the whole block. Don't split callouts
    # into a separate parallel list.
    n_done = len(done)

    # Block 1: Role → CFO callout
    p_role = CHARTS / "s3_pie_role.svg"
    single_pie(role_counts_d, "Role", p_role, order=role_order)
    cfo_pct = round(100 * role_counts_d.get("CFO", 0) / n_role_d) if n_role_d else 0
    block_role = {
        "pie": p_role,
        "title": "Role",
        "callout": f"{cfo_pct}% of respondents are CFOs",
        "data_source": "Q1 - Role",
        "n": n_role_d,
        "value_used": role_counts_d.get("CFO", 0),
        "value_total": n_role_d,
    }

    # Block 2: Revenue → small-mid callout
    p_rev = CHARTS / "s3_pie_revenue.svg"
    single_pie(rev_counts_d, "Revenue Band", p_rev, order=rev_order)
    # Match post-rev_label_map values (with `$` and en-dashes).
    small_mid_buckets = {"Under $50M", "$50 – $100M", "$100 – $250M"}
    n_small_mid = sum(v for k, v in rev_counts_d.items() if k in small_mid_buckets)
    pct_small_mid = round(100 * n_small_mid / n_rev_d) if n_rev_d else 0
    block_revenue = {
        "pie": p_rev,
        "title": "Revenue Band",
        "callout": f"{pct_small_mid}% are under $250M",
        "data_source": "Q2 - Company Profile (revenue)",
        "n": n_rev_d,
        "value_used": n_small_mid,
        "value_total": n_rev_d,
    }

    # Block 3: Ownership → PE callout.
    # Include a "No answer" slice for respondents who skipped ownership on Q2,
    # so the pie reflects the full respondent pool (n_done) not just answered (n_own_d).
    p_own = CHARTS / "s3_pie_ownership.svg"
    own_counts_full = Counter(own_counts_d)
    n_no_answer = n_done - n_own_d
    if n_no_answer > 0:
        own_counts_full["No answer"] = n_no_answer
    # Build order + matching palette only for slices that have data,
    # so "No answer" always gets the muted grey regardless of which
    # categorical slices happen to be empty.
    own_color_map = {
        "Private (non-PE)": C_DARK,
        "PE-backed": C_PRIMARY,
        "Public": C_TEAL,
        "No answer": C_BORDER,
    }
    own_order_full = [k for k in (own_order + ["No answer"]) if own_counts_full.get(k, 0) > 0]
    own_palette = [own_color_map[k] for k in own_order_full]
    single_pie(own_counts_full, "Ownership", p_own, order=own_order_full, palette=own_palette)
    n_pe = own_counts_d.get("PE-backed", 0)
    pct_pe = round(100 * n_pe / n_own_d) if n_own_d else 0
    block_ownership = {
        "pie": p_own,
        "title": "Ownership",
        "callout": f"{pct_pe}% are PE-backed",
        "data_source": "Q2 - Company Profile (ownership)",
        "n": n_own_d,
        "value_used": n_pe,
        "value_total": n_own_d,
    }

    paths["profile_blocks"] = [block_role, block_revenue, block_ownership]
    paths["profile_ownership_missing"] = n_done - n_own_d

    # ----- QA log: print pie / callout coupling for every render -----
    print()
    print("  QA — Slide 2 (Who responded) — pie/callout alignment check:")
    print(f"  {'─' * 78}")
    for i, blk in enumerate(paths["profile_blocks"], 1):
        print(f"  [{i}] {blk['title']:14s} → {blk['callout']:38s} "
              f"({blk['value_used']}/{blk['value_total']} from {blk['data_source']})")
    print(f"  {'─' * 78}")

    # ===== Play 1: Capital Allocation =====
    q3_order = ["Not on our radar", "Exploring / researching", "Planning to implement",
                "Piloted in one area", "Implemented for major investments",
                "Fully embedded and closed-loop"]
    q3c, q3n = data_mod.counts_for(pool, "Q3 - Capital Allocation Maturity")
    p = CHARTS / "s4_q3_cap_alloc_maturity.svg"
    ladder_bar(q3c, q3n, "Capital allocation maturity", q3_order, p,
               subtext="Q3 — where respondents stand on structured, data-backed capital allocation",
               bucket_spec=MATURITY_SPEC["Play 1 · Capital Allocation"])
    paths["q3"] = p

    q4c, q4n = data_mod.counts_for(pool, "Q4 - Capital Allocation Challenge")
    q4c_clean = Counter()
    for k, v in q4c.items():
        if k.startswith("Other:"):
            q4c_clean["Other (free text)"] += v
        else:
            q4c_clean[k] = v
    p = CHARTS / "s4_q4_cap_alloc_challenge.svg"
    ranked_bar(q4c_clean, q4n, "Biggest challenge in data-driven capital allocation", p,
               subtext="Q4 — the top barrier is a non-answer: it simply hasn't been a priority")
    paths["q4"] = p

    # ===== Play 2: Pricing & Profitability =====
    q5_order = ["No visibility", "Planning to build this", "Partial / delayed",
                "Mostly available", "Fully real-time and actionable"]
    q5c, q5n = data_mod.counts_for(pool, "Q5 - Profitability Visibility")
    p = CHARTS / "s5_q5_profit_visibility.svg"
    ladder_bar(q5c, q5n, "Customer/SKU-level profitability visibility", q5_order, p,
               subtext="Q5 — most respondents have usable visibility")
    paths["q5"] = p

    q6_order = ["Not yet", "Considering it", "Analysis only",
                "Guardrails implemented", "Actively steering pricing"]
    q6c, q6n = data_mod.counts_for(pool, "Q6 - Pricing Analytics")
    p = CHARTS / "s5_q6_pricing_analytics.svg"
    ladder_bar(q6c, q6n, "Pricing analytics maturity", q6_order, p,
               subtext="Q6 — visibility exists, but pricing action lags",
               bucket_spec=MATURITY_SPEC["Play 2 · Pricing (behavior)"])
    paths["q6"] = p

    q7c, q7n = data_mod.counts_for(pool, "Q7 - Margin Limitation")
    q7c_clean = Counter()
    for k, v in q7c.items():
        if k.startswith("Other:"):
            q7c_clean["Other (free text)"] += v
        else:
            q7c_clean[k] = v
    p = CHARTS / "s5_q7_margin_limitation.svg"
    ranked_bar(q7c_clean, q7n, "Top margin limitation", p,
               subtext="Q7 — most blockers are behavioral, not technical")
    paths["q7"] = p

    # ===== Play 3: AI =====
    q8_order = ["Not on our radar", "Exploring opportunities", "Planning specific initiatives",
                "Small pilots", "Department-level impact", "Company-wide operating model shift"]
    q8c, q8n = data_mod.counts_for(pool, "Q8 - AI Operational Productivity")
    p = CHARTS / "s6_q8_ai_maturity.svg"
    ladder_bar(q8c, q8n, "AI operational maturity", q8_order, p,
               subtext="Q8 — where AI sits in operations today",
               bucket_spec=MATURITY_SPEC["Play 3 · AI for Ops"])
    paths["q8"] = p

    q9c, q9n = data_mod.counts_for(pool, "Q9 - AI Impact Areas", multiselect=True)
    p = CHARTS / "s6_q9_ai_impact.svg"
    multi_select_bar(q9c, q9n, "Where CFOs expect AI to lift operations", p,
                     subtext="Q9 — customer service + headcount avoidance dominate")
    paths["q9"] = p

    # Q10 is MULTI-SELECT. Was rendering as single-select (wrong percentages, wrong bar type)
    # before 2026-05-13 fix. Canonical pptx shows 41% "lack of clear ownership" highlighted.
    q10c, q10n = data_mod.counts_for(pool, "Q10 - Productivity Blockers", multiselect=True)
    p = CHARTS / "s6_q10_blockers.svg"
    multi_select_bar(q10c, q10n, "What's slowing operational productivity", p,
                     subtext="Q10 — organizational gaps (ownership, culture) outrank technical ones")
    paths["q10"] = p

    # ===== Play 4: Forecasting =====
    q11_order = ["Static annual budget", "Rolling forecast (manual)", "Planning to modernize",
                 "System-driven rolling forecast", "Predictive / scenario-based"]
    q11c, q11n = data_mod.counts_for(pool, "Q11 - Forecasting Approach")
    p = CHARTS / "s7_q11_forecast_approach.svg"
    ladder_bar(q11c, q11n, "Forecasting approach", q11_order, p,
               subtext="Q11 — only 1 of 38 is predictive / scenario-based",
               bucket_spec=MATURITY_SPEC["Play 4 · Forecasting"])
    paths["q11"] = p

    q13c, q13n = data_mod.counts_for(pool, "Q13 - Forecasting Gap", multiselect=True)
    p = CHARTS / "s7_q13_forecast_gap.svg"
    multi_select_bar(q13c, q13n, "Biggest gap in current forecasting", p,
                     subtext="Q13 — fragmented data + missing modeling tools")
    paths["q13"] = p

    # ===== Slide 9: Maturity distribution (the Slide-Jason-flagged slide) =====
    # Bucket spec lives at module top (MATURITY_SPEC) — single source for slides 5/6/7-10.
    p = CHARTS / "s9_maturity_distribution.svg"
    # Apr 29 reframe: placeholder until Jason picks. Bucket logic unchanged.
    bucket_rows = render_maturity(
        done, MATURITY_SPEC, p,
        bucket_labels=("Foundational", "Developing", "Operationalized"),
    )
    paths["maturity"] = p
    paths["maturity_rows"] = bucket_rows
    paths["maturity_spec"] = MATURITY_SPEC

    # ===== Slide 10: 5th play =====
    q15c, q15n = data_mod.counts_for(pool, "Q15 - Underutilized Area", multiselect=True)
    p = CHARTS / "s10_q15_underutilized.svg"
    multi_select_bar(q15c, q15n, "Most underutilized finance capability", p,
                     subtext="Q15 — what the field sees as the 5th play")
    paths["q15"] = p

    # ===== APPENDIX: Maturity × company size =====
    # Per Apr 29 Jason directive, but with the honest headline our data supports:
    # forecasting is the only play with a clear size signal.
    appendix_rows = _maturity_by_size(done + partials_only, MATURITY_SPEC)
    p = CHARTS / "appendix_maturity_by_size.svg"
    render_maturity_by_size(appendix_rows, p)
    paths["appendix_maturity_by_size"] = p
    paths["appendix_rows"] = appendix_rows

    # ===== Slide 11: Engagement =====
    q16c, q16n = data_mod.counts_for(pool, "Q16 - Peer Insights Interest")
    p = CHARTS / "s11_q16_benchmark.svg"
    ranked_bar(q16c, q16n, "Interest in the benchmark report", p,
               subtext="Q16 — 74% want it; 79% with 'tell me more'")
    paths["q16"] = p

    q17c, q17n = data_mod.counts_for(pool, "Q17 - Panel Interest")
    p = CHARTS / "s11_q17_panel.svg"
    ranked_bar(q17c, q17n, "Panel participation interest", p,
               subtext="Q17 — 44% open to attending or paneling")
    paths["q17"] = p

    return paths
