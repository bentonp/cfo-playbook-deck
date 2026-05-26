"""Build a deploy-ready static directory for Cloudflare Pages.

Pipeline (run from deck-pipeline/):
    1. python -m pipeline.render_html   # produces out/deck.html + out/charts/
    2. python -m pipeline.build_dist    # copies into dist/ with rewritten paths
    3. python -m pipeline.deploy        # wrangler pages deploy dist/

The dist/ layout is:
    dist/
      index.html              redirect → deck.html?notes=1
      deck.html               main slide deck (paths rewritten to root-absolute)
      assets/                 CSS, JS, fonts, logos (copy of ../assets/)
      charts/                 SVG charts (copy of out/charts/)
      _redirects              Cloudflare Pages routing rules
      functions/api/notes.ts  KV-backed save endpoint (Pages Function)

All paths in deck.html are rewritten so the same file works from /:
    ../assets/X     → /assets/X
    ../out/charts/Y → /charts/Y
"""

import re
import shutil
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
OUT = DECK_DIR / "out"
ASSETS = DECK_DIR / "assets"
FUNCTIONS_SRC = DECK_DIR / "functions"  # canonical Pages Function source
DIST = DECK_DIR / "dist"


def build():
    if not (OUT / "deck.html").exists():
        raise SystemExit("Run `python -m pipeline.render_html` first.")

    # Fresh dist/
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    # 1) deck.html — rewrite paths to root-absolute
    deck_src = (OUT / "deck.html").read_text(encoding="utf-8")
    deck_dst = deck_src
    deck_dst = deck_dst.replace('"../assets/', '"/assets/')
    deck_dst = deck_dst.replace("'../assets/", "'/assets/")
    deck_dst = deck_dst.replace('"../out/charts/', '"/charts/')
    deck_dst = deck_dst.replace("'../out/charts/", "'/charts/")
    # Hide the dashed presenter-view outline and the floating "PRESENTER VIEW"
    # banner on the deployed site — they were dev aids, not Jason-friendly.
    # (Audience view + notes view both stay; this just kills the chrome.)
    deck_dst = re.sub(
        r"(<head>)",
        r'\1\n<style>body.presenter-view .slide{outline:none!important;}'
        r'body.presenter-view::after{display:none!important;}</style>',
        deck_dst,
        count=1,
    )
    (DIST / "deck.html").write_text(deck_dst, encoding="utf-8")

    # 2) Static asset trees
    shutil.copytree(ASSETS, DIST / "assets")
    shutil.copytree(OUT / "charts", DIST / "charts")

    # 3) index.html — root redirects straight into notes view
    (DIST / "index.html").write_text(
        '<!doctype html><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="0; url=/deck.html?notes=1">'
        '<title>CFO Playbook — loading…</title>'
        '<p>Loading deck… <a href="/deck.html?notes=1">click here</a> '
        'if it does not redirect.</p>\n',
        encoding="utf-8",
    )

    # 4) _redirects — belt-and-braces for the root → deck route
    (DIST / "_redirects").write_text(
        "/ /deck.html?notes=1 302\n",
        encoding="utf-8",
    )

    # 5) Pages Function — copy from canonical source
    if FUNCTIONS_SRC.exists():
        shutil.copytree(FUNCTIONS_SRC, DIST / "functions")

    print(f"Built dist/ at {DIST}")
    print("  pages:", len(list(DIST.rglob("*.html"))), "html,",
          len(list((DIST / "charts").glob("*.svg"))), "svgs,",
          len(list(DIST.rglob("*.ts"))), "functions")


if __name__ == "__main__":
    build()
