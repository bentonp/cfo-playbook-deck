# Handoff to Altus Nova — CFO Playbook deck operations

**Audience:** Altus Nova engineer / ops person taking over ongoing operation of the CFO Playbook hosted deck.

**Assumes:** You're a competent engineer (Python, basic web hosting, Google Apps Script familiarity), but unfamiliar with this codebase.

**Last verified working:** 2026-05-26 by Benton Peret.

---

## What this is

A finance-survey findings deck for Altus Nova clients, rendered from survey response data into an HTML slide deck and hosted on Cloudflare Pages. Reviewers can leave persistent notes per slide. The deck refreshes by re-running a small Python pipeline against an updated Excel export.

**Live URL:** `https://cfo-playbook-deck.pages.dev/`
**Auth (HTTP Basic):** password `austinhasbats` (any username accepted)
**Default view:** notes mode (audience view + "b" slides with off-canvas insights, data bindings, and durable curator notes)

---

## End-to-end data flow

```
                                                                           
   Live survey            Apps Script           Google Sheet      Export xlsx
   (GH Pages) ──submit──> (web app)──appendRow──>(single Sheet1)──manually──>
                                                                           
                                                                           
   xlsx file ──data.py──> (done,partials) ──charts+content──> deck.html ──wrangler──>
                                                                                    
   ──> Cloudflare Pages (deck.pages.dev)
       │  
       └─ Curator notes via /api/notes Pages Function ──> Cloudflare KV
```

**Manual step:** the xlsx export and pipeline run are not automated. Whenever you want the deck to reflect new survey responses, someone has to (a) export the xlsx, (b) drop it in the right folder, (c) run one command.

---

## Repositories and accounts

| Component | Repo / URL | Owner |
|-----------|-----------|-------|
| Deck pipeline (this folder) | Lives inside Benton's private vault at `Salesvine-Vault/1 CLIENTS/ANT/1 projects/ANT CFO White Paper/survey-results/deck-pipeline/`. For handoff: pull to a new repo. | Benton currently; transferring to ANT |
| Survey frontend | `github.com/bentonperet/cfo-survey-app` (public) | Benton; ANT can fork |
| Live survey | `https://bentonperet.github.io/cfo-survey-app/` | Benton |
| altusnova.com survey deployment | mirror of survey frontend | Sam Bogart |
| blueyeti.us survey deployment | stale Feb 14 build (writes to orphaned old sheet) | Frederick DeWorken |
| Google Sheet (source of truth) | `https://docs.google.com/spreadsheets/d/1GD4lbtQj2sIyhtF8BhqzKgxKrVRsBvxUt2DypqjRdnk/edit` | benton@crossvine.ai |
| Apps Script | bound to the Sheet above (`Extensions > Apps Script`) | benton@crossvine.ai |
| Cloudflare Pages project | `cfo-playbook-deck` (`*.pages.dev`) | benperet@gmail.com Cloudflare account, ID `e83aeba67add41c61970638c6a9d0019` |
| Cloudflare KV | namespace `cfo-playbook-deck-notes`, id `d50b84cb8a1740dca04b91bd47efcce5`, binding `NOTES` | same |

**Credentials Altus Nova will need:**
1. Google Sheet edit + Apps Script edit access on `benton@crossvine.ai`'s sheet (share with their email).
2. Cloudflare account access — either transfer the project to an ANT-owned account, or add their email as a Member on the existing account.
3. Survey frontend repo — they can fork or have Benton transfer ownership.
4. The shared deck password (`austinhasbats`) and the Apps Script webhook token (`cfo-survey-2026-ax7k9m`).

---

## The Sheet (source of truth as of 2026-05-25)

Single tab named `Sheet1`. Columns in order:
1. `session_id` — unique per browser session
2. `first_seen` — ISO 8601 UTC, when the respondent first opened the survey
3. `last_updated` — ISO 8601 UTC, last write for this session
4. `completed_at` — ISO 8601 UTC, when they hit Submit (blank for partials)
5. `status` — `completed` or `partial`
6. `name`, `email`, `company`, `lang` — identity fields (blank for partials)
7. `Q1 - Role` through `Q17 - Panel Interest` — answers, free text or semicolon-joined for multi-select

The prior 2-tab structure (`Sheet1` + `Partial Responses`) was consolidated on 2026-05-25. The old sheet `1c_LzuCr1...` is orphaned. Do not read or write to it.

---

## Apps Script

Source-of-truth lives in two places that should stay in sync:
- Repo: `survey-app/google-apps-script.js` (in the survey frontend repo, but currently the vault copy is what's authoritative — clean this up if ANT takes over)
- Live: bound to the Sheet via `Extensions > Apps Script`

Web app URL (current): `https://script.google.com/macros/s/AKfycbwna5TIZZ9t9obr6e47kdDXqVMum1Yw6-QbCpx7YBQ_c9sVZ7JerGrv_v285O8s_uQD/exec`

Webhook token (server-side validated): `cfo-survey-2026-ax7k9m`

Accepts four payload shapes — see the file header comment for details. Transitional design: it accepts both the new submission shape from `cfo-survey-app` (post-2026-05-25) AND the legacy shape still served by stale deployments (`blueyeti.us`). When all clients are upgraded, the legacy branch can be deleted.

**Deployment quirks (learned the hard way):**
- Always pick "Web app" explicitly from the gear icon. Drive 404s the POST otherwise.
- Always set "Who has access" to "Anyone" (not "Anyone with Google account").
- Editing "Who has access" on an existing deployment doesn't always propagate — create a NEW deployment instead.
- Run any function manually once to trigger OAuth consent.
- The frontend uses `fetch(... { mode: 'no-cors' })` which blinds the client to failures — the only reliable success signal is a row actually landing in the Sheet.

**Security additions:** CSP, honeypot, server-side `sanitize()` (strips `= + - @ \t \r` to block formula injection), shared token, regex email validation. Don't break these.

---

## Deck pipeline

### Setup (first time only)

```bash
cd <path-to>/deck-pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt    # openpyxl, jinja2, matplotlib, playwright
# Optional, for screenshots:
playwright install chromium

npm install -g wrangler            # Cloudflare CLI
wrangler login                     # browser oauth, one-time
```

### Refresh the deck after new survey responses

```bash
# 1. Open https://docs.google.com/spreadsheets/d/1GD4lbtQj2sIyhtF8BhqzKgxKrVRsBvxUt2DypqjRdnk/edit
# 2. File > Download > Microsoft Excel (.xlsx)
# 3. Save as survey-results/cfo-survey-results-YYYY-MM-DD.xlsx
# 4. Update DEFAULT_XLSX in pipeline/data.py to point at the new file
# 5. Run:

cd <path-to>/deck-pipeline
.venv/bin/python -m pipeline.deploy
```

`deploy.py` is a wrapper that does: `render_html` → `build_dist` → `wrangler pages deploy dist/`. ~30 seconds total.

Curator notes in KV are **not** affected by redeploys.

### Other commands

| Command | What it does |
|---------|--------------|
| `python -m pipeline.render_html` | Renders `out/deck.html` only (does not build dist or deploy) |
| `python -m pipeline.build_dist` | Copies out/ + assets + functions into `dist/` (deploy-ready) |
| `python -m pipeline.deploy --skip-build` | Just deploys whatever's already in `dist/` |
| `python -m pipeline.deploy --bootstrap` | One-time KV namespace + Pages project setup (already done) |
| `python -m pipeline.deploy --teardown` | DELETES the Pages project and KV namespace (asks for YES confirmation) |
| `python -m pipeline.screenshot` | Generates `out/screenshots/slide-NN.png` for every slide via headless Chrome — useful for QA |
| `python -m pipeline.serve` | Runs a local HTTP server on `localhost:8765` with the same `/api/notes` endpoint as production. Useful for editing notes locally before deploying. |

---

## Cloudflare resources

```
Pages project:   cfo-playbook-deck
KV namespace:    cfo-playbook-deck-notes (id d50b84cb8a1740dca04b91bd47efcce5, binding NOTES)
Pages secret:    DECK_PASSWORD = "austinhasbats" (set via `wrangler pages secret put`)
Functions:       functions/_middleware.ts (basic auth), functions/api/notes.ts (KV read/write)
```

**Auth model:** HTTP Basic Auth. Any username, password must match `DECK_PASSWORD`. To rotate:

```bash
echo "NEW_PASSWORD" | wrangler pages secret put DECK_PASSWORD --project-name cfo-playbook-deck
```

If/when ANT wants email-based magic-link auth instead, switch to Cloudflare Access: delete `functions/_middleware.ts`, then configure an Access application in the Zero Trust dashboard against `cfo-playbook-deck.pages.dev` with an Allow policy listing the reviewers' emails. ~5 min in the dashboard.

---

## Curator notes (the durable insights editor)

Each "b" slide in notes view has a 3-column layout: off-canvas insights | data bindings | **durable insights** (editable). The editable column persists across page loads.

- Storage: single Cloudflare KV value at key `"all"`, JSON object of shape `{ slideKey: { text, updatedAt } }`.
- Slide keys: stable, slugified from each slide's `h2` (e.g. `who-responded`, `capital-allocation`).
- API: `GET /api/notes` returns the whole store; `POST /api/notes` with `{key, text}` writes (or deletes if text is empty).
- Plain text. Bullets via `-`, line breaks via Enter.

To export all notes (for backup or migration):
```bash
curl -u 'x:austinhasbats' https://cfo-playbook-deck.pages.dev/api/notes > notes-backup.json
```

To bulk-overwrite notes (e.g., from a backup):
```bash
# write per-key — there's no bulk-restore endpoint; loop through the backup JSON
for key in $(jq -r 'keys[]' notes-backup.json); do
  text=$(jq -r ".[\"$key\"].text" notes-backup.json)
  curl -u 'x:austinhasbats' -X POST -H 'Content-Type: application/json' \
    -d "$(jq -n --arg k "$key" --arg t "$text" '{key:$k, text:$t}')" \
    https://cfo-playbook-deck.pages.dev/api/notes
done
```

---

## Expected failure modes and recovery

### "I exported a new xlsx but the deck didn't update"

- Did you update `DEFAULT_XLSX` in `pipeline/data.py` to the new filename? Most common cause.
- Did you actually run `python -m pipeline.deploy` (not just `render_html`)?
- Browser cache. Cloudflare Pages serves with `cache-control: max-age=0` but some intermediaries cache. Hard-refresh (Cmd-Shift-R) or open in incognito.

### "Slide stats are wrong / show 0%"

The pipeline's QA log prints computed stats at render time. Compare to the slide. If they disagree, there's a bug in `content.py` or `charts.py` — most likely a string-bucket mismatch (we hit one on 2026-05-26 where revenue-band callout was using bucket names without `$` while data had `$`). Read the audit log:
```
.venv/bin/python -m pipeline.render_html 2>&1 | grep -A 10 'computed stats'
```

### "Deploy fails: wrangler.toml errors"

`wrangler.toml` has a `[[kv_namespaces]]` block managed by `deploy.py` between sentinel comments. Don't hand-edit it; if corrupted, regenerate via `python -m pipeline.deploy --bootstrap`.

### "Survey submissions aren't landing in the sheet"

1. Open the live survey in a real browser (`bentonperet.github.io/cfo-survey-app/`), submit a test row.
2. Check the sheet. If the row landed → webhook is fine, problem is downstream.
3. If not → Apps Script deployment is broken. Re-deploy from `Extensions > Apps Script > Deploy > Manage deployments > New version`. Make sure access is "Anyone".

### "Curator notes disappeared"

KV is durable; data doesn't just vanish. Check `curl -u 'x:austinhasbats' https://cfo-playbook-deck.pages.dev/api/notes` to see what's in KV. If it's `{}` someone called `--teardown` and the namespace was rebuilt empty — restore from a backup JSON.

### "Auth changed / locked out"

Rotate password: `echo "newpass" | wrangler pages secret put DECK_PASSWORD --project-name cfo-playbook-deck`. Or delete `functions/_middleware.ts` entirely and redeploy to remove auth (then add Cloudflare Access if you want a different auth model).

---

## What's NOT in this handoff (yet)

Three things will likely come up but aren't built:

1. **Date-range filter** for the room view at events (Jason's May 18 ask — see `NEXT-STEPS.md` Workstream D). URL param like `?today` or `?from=&to=` filters the deck to a date window. Requires either client-side JS filtering on response timestamps, or a real backend (Supabase). Not built. Jason's deadline: June 20 (VCFO @ Chasey event).

2. **Real-time individual respondent results** (Jason's May 18 ask — Workstream E). After someone submits the survey, send them a personalized report showing their quartile placement vs. the superset. Requires backend + new delivery channel. Not built.

3. **Auto-refresh on new submission.** Today the pipeline runs manually. If you want new submissions to appear in the deck without a human running a command, you'd need either (a) a scheduled GitHub Action that exports + re-deploys daily, or (b) a Cloudflare cron / webhook trigger. Not built.

If Altus Nova wants any of these, they're scoped in `NEXT-STEPS.md`.

---

## Known issues at handoff

1. **`blueyeti.us` still runs a Feb 14 build** that writes to the orphaned old sheet. Frederick DeWorken needs to pull the latest survey frontend and redeploy. Until then, traffic from that domain is lost. Apps Script transitional design accepts both shapes so the form doesn't break, but the rows land in the wrong sheet.
2. **Vault's `survey-app/app.js` is stale** — `SHEETS_WEBHOOK_URL` line 41 points at the old Apps Script URL. The live GH Pages survey has the right URL. Don't use the vault copy as a reference.
3. **One known content-edit request from Jason** (in the curator notes on the "Market maturity" slide): rename "Forecasting" to "Predictive Decisioning" (or the reverse) for consistency between the maturity slide and the TL;DR slide.
4. **2026-05-26 fix:** the slide-2 "X% are under $250M" callout was reading 0% due to a string-bucket key mismatch (rev_label_map adds `$` prefix; the small_mid_buckets set didn't). Fixed in `charts.py` line 560.

---

## Contact

For questions about decisions, history, or anything not covered here: Benton Peret (benton@crossvine.ai).

For deck content / framing decisions: Jason Parrish (jason.parrish@altusnova.com).
