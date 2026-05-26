"""Render the deck as HTML.

Entry point: `python -m pipeline.render_html` (run from deck-pipeline/).

Pipeline:
    1. Load data (xlsx today, Supabase tomorrow)
    2. Generate SVG charts
    3. Build slide content (text, callouts, insights)
    4. Render Jinja2 template -> out/deck.html

Audience view:   open out/deck.html
Presenter view:  open out/deck.html?notes=1  (off-canvas insights visible)

Print to PDF:    Cmd+P from Chrome. CSS @print rules clean the output.
"""

import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import charts, content, data, callout_audit


def _slugify(s):
    """Stable slide key — lowercase, hyphenated, alnum only. Used to identify
    insights-followup slides for the curator-notes editor."""
    s = (s or "slide").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "slide"


PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
TEMPLATES = DECK_DIR / "templates"
OUT = DECK_DIR / "out"
OUT.mkdir(parents=True, exist_ok=True)


def _relpath(p):
    """Filter: convert absolute paths to paths relative to out/deck.html."""
    if p is None:
        return ""
    p = Path(p)
    try:
        return str(p.relative_to(DECK_DIR))
    except ValueError:
        return str(p)


def render():
    print("→ Loading data...")
    done, partials = data.load_data()
    print(f"  {len(done)} completed, {len(partials)} partials")

    print("→ Generating charts...")
    paths = charts.generate_charts(done, partials)
    svg_count = sum(1 for v in paths.values() if hasattr(v, "exists"))
    print(f"  {svg_count} SVGs written to out/charts/")

    print("→ Building slide content...")
    slides = content.build_content(done, partials, paths)
    print(f"  {len(slides)} slides")

    print("→ Rendering HTML...")
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=select_autoescape(["html", "j2"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["relpath"] = _relpath
    tmpl = env.get_template("deck.html.j2")

    # Single file, two views via URL toggle (?notes=1).
    # Insights followups are full slides that exist in the DOM but are CSS-hidden
    # in audience view. Numbering keeps content slides aligned across both views:
    #   audience: 1, 2, 3, ..., 11
    #   notes:    1, 1b, 2, 2b, 3, 3b, ..., 11, 11b
    # Denominator stays as content-slide count in both views.
    interleaved = []
    content_num = 0
    total_content = sum(1 for s in slides)
    for s in slides:
        content_num += 1
        interleaved.append({**s, "display_number": str(content_num),
                            "is_insights_followup": False})
        if s.get("insights") or s.get("data_bindings"):
            label = s.get("h2") or s.get("tag") or s.get("title") or f"slide {content_num}"
            interleaved.append({
                "kind": "insights-followup",
                "source_label": label,
                "note_key": _slugify(label),
                "insights": s.get("insights") or [],
                "data_bindings": s.get("data_bindings") or [],
                "display_number": f"{content_num}b",
                "is_insights_followup": True,
            })

    html = tmpl.render(slides=interleaved, total_content=total_content)
    out_path = OUT / "deck.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"  → {out_path}  ({total_content} content slides + "
          f"{len(interleaved) - total_content} insight slides)")

    audit_path = callout_audit.run(slides, done, partials)
    print(f"  → {audit_path}")

    print()
    print("Audience view (insights hidden):")
    print(f"  open {out_path}")
    print("Notes view (insights visible as 'Nb' slides):")
    print(f"  open '{out_path}?notes=1'")
    print("Callout audit report:")
    print(f"  open {audit_path}")
    return out_path


if __name__ == "__main__":
    render()
