# CFO Playbook Deck Pipeline

Python pipeline that renders the CFO Playbook survey findings into an HTML slide deck, hosted on Cloudflare Pages. Includes a KV-backed durable-insights editor on the "notes view" b-slides so reviewers can leave persistent comments per slide.

**Live deck:** `https://cfo-playbook-deck.pages.dev/` — HTTP Basic Auth (ask repo owner for password).

**Companion repos:**
- Survey frontend (where respondents fill out the form): `github.com/bentonperet/cfo-survey-app`

---

## Quickstart

```bash
# 1) Install
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# (optional, for screenshot tests)
.venv/bin/playwright install chromium

# 2) Pull the latest data
#    a. Open the Google Sheet (link in HANDOFF-TO-ALTUS-NOVA.md)
#    b. File > Download > Microsoft Excel (.xlsx)
#    c. Save as survey-results/cfo-survey-results-YYYY-MM-DD.xlsx
#    d. Update DEFAULT_XLSX in pipeline/data.py to point at it

# 3) Render & deploy (Cloudflare wrangler must be installed + logged in)
.venv/bin/python -m pipeline.deploy
```

`deploy` runs render → build_dist → `wrangler pages deploy dist/`. Curator notes in KV survive every redeploy.

---

## Repo layout

```
deck-pipeline/
├── pipeline/                       # All Python modules
│   ├── data.py                     # Load xlsx → (done, partials_only)
│   ├── charts.py                   # matplotlib → SVG (brand-palette)
│   ├── content.py                  # Slide content + computed callouts
│   ├── render_html.py              # Jinja2 → out/deck.html
│   ├── build_dist.py               # Path rewrite + copy into dist/
│   ├── deploy.py                   # wrangler wrapper (--bootstrap / --teardown)
│   ├── serve.py                    # Local dev server (localhost:8765, /api/notes parity)
│   ├── backup_notes.py             # Snapshot KV to _notes-backups/
│   ├── screenshot.py               # Headless Chrome → out/screenshots/
│   └── callout_audit.py            # QA report at out/callout-audit.md
├── templates/deck.html.j2          # Slide template
├── assets/                         # CSS, JS, fonts, logos
├── functions/                      # Cloudflare Pages Functions
│   ├── _middleware.ts              # HTTP Basic Auth (stopgap; swap for CF Access)
│   └── api/notes.ts                # KV-backed curator-notes API
├── wrangler.toml                   # Cloudflare project config (KV binding)
├── requirements.txt                # Python deps
├── HANDOFF-TO-ALTUS-NOVA.md        # Full operations runbook (read this!)
└── README.md                       # This file
```

Files that are gitignored (do not commit):
- `survey-results/cfo-survey-results-*.xlsx` — respondent PII, pull from Sheet
- `out/`, `dist/`, `.venv/`, `.wrangler/` — regenerated artifacts
- `_notes-backups/` — local snapshot folder (KV is source of truth)
- `pipeline/curator-notes.json` — local-only notes store; production lives in KV

---

## Pipeline architecture

The pipeline is decomposed so a future Supabase migration only touches `data.py`. Everything downstream consumes `(done, partials_only)` — agnostic to source.

```
xlsx ──data.py──> (done, partials_only) ──charts.py──> SVGs
                                          └─content.py─> slide dicts
                                                         │
                                          render_html.py ┤
                                                         ↓
                                                    out/deck.html
                                                         ↓
                                          build_dist.py ─→ dist/
                                                         ↓
                                          wrangler pages deploy
                                                         ↓
                                              cfo-playbook-deck.pages.dev
```

Curator notes flow separately, in real time, via the Pages Function:

```
Browser ─POST /api/notes─> functions/api/notes.ts ─→ Cloudflare KV (key="all")
Browser ─GET /api/notes──> functions/api/notes.ts ─→ Cloudflare KV (key="all")
```

KV is independent of every other resource. Pipeline redeploys don't touch it.

---

## Common commands

| Goal | Command |
|------|---------|
| Render only (no deploy) | `python -m pipeline.render_html` |
| Build dist/ only | `python -m pipeline.build_dist` |
| Full render + build + deploy | `python -m pipeline.deploy` |
| Deploy current dist/ without rebuilding | `python -m pipeline.deploy --skip-build` |
| Generate per-slide screenshots | `python -m pipeline.screenshot` |
| Snapshot curator notes to disk | `python -m pipeline.backup_notes` |
| Run local edit server | `python -m pipeline.serve` then open `http://localhost:8765/out/deck.html?notes=1` |
| Generate QA audit | (auto, written to `out/callout-audit.md` on every render) |
| One-time CF setup (already done once) | `python -m pipeline.deploy --bootstrap` |
| **Destructive** — delete CF Pages + KV | `python -m pipeline.deploy --teardown` |

---

## Important: respondent privacy

Survey respondents include real CFO names, emails, and company affiliations. The xlsx exports are gitignored intentionally.

**Before sharing this repo:**
- Verify no xlsx files are committed (`git ls-files | grep xlsx` should be empty).
- Verify no notes backups containing review feedback are committed (`git ls-files | grep _notes-backups`).
- Sheet access is granted via direct email share by the Sheet owner, not via this repo.

---

## Where to go next

For ongoing operations, credentials, failure modes, and recovery procedures: **read `HANDOFF-TO-ALTUS-NOVA.md`.** That document is the authoritative runbook.
