"""Snapshot the curator-notes KV store to a timestamped JSON file on disk.

Usage:
    python -m pipeline.backup_notes              # default location
    python -m pipeline.backup_notes --out path/to/file.json

Reads from Cloudflare KV directly via `wrangler kv key get`. Doesn't depend
on the deck password — uses the wrangler OAuth session (`wrangler login`).

Run this before any risky operation (deploy --teardown, KV rebind, schema
change, manual sheet edits). The backup is a complete restore source: each
entry has its own text + updatedAt, and the full store sits under one KV
value at key `"all"` (matching what functions/api/notes.ts reads/writes).

Backup files land in `_notes-backups/` (gitignored). Move one out manually
if you want it committed.
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
WRANGLER_TOML = DECK_DIR / "wrangler.toml"
DEFAULT_BACKUP_DIR = DECK_DIR / "_notes-backups"

STORE_KEY = "all"  # must match functions/api/notes.ts STORE_KEY
KV_BINDING = "NOTES"


def _kv_id_from_wrangler_toml() -> str:
    """Read the NOTES namespace id from wrangler.toml. Source of truth."""
    text = WRANGLER_TOML.read_text(encoding="utf-8")
    # Match the [[kv_namespaces]] block whose binding == "NOTES".
    block_re = re.compile(
        r'\[\[kv_namespaces\]\][^\[]*?binding\s*=\s*"NOTES"[^\[]*?id\s*=\s*"([0-9a-f]+)"',
        re.MULTILINE,
    )
    m = block_re.search(text)
    if not m:
        raise SystemExit(
            "Could not find a [[kv_namespaces]] block with binding='NOTES' in wrangler.toml. "
            "Run `python -m pipeline.deploy --bootstrap` first."
        )
    return m.group(1)


def fetch_notes() -> dict:
    """Pull the current notes store from Cloudflare KV."""
    kv_id = _kv_id_from_wrangler_toml()
    res = subprocess.run(
        ["wrangler", "kv", "key", "get", STORE_KEY,
         "--namespace-id", kv_id, "--remote"],
        cwd=DECK_DIR, text=True, capture_output=True,
    )
    if res.returncode != 0:
        # wrangler returns non-zero if the key doesn't exist yet.
        if "key not found" in (res.stderr or "").lower() or "not found" in (res.stdout or "").lower():
            return {}
        sys.stderr.write(res.stderr or "")
        raise SystemExit(f"wrangler kv key get failed (exit {res.returncode}).")
    # wrangler emits a leading "Proxy" or " Resource location:" header, then the value.
    # We expect the value to be a JSON object on its own line(s).
    body = res.stdout
    # Trim any "Resource location:" preamble — find the first '{'.
    idx = body.find("{")
    if idx < 0:
        return {}
    try:
        return json.loads(body[idx:])
    except json.JSONDecodeError as e:
        raise SystemExit(f"KV value isn't valid JSON: {e}\nRaw:\n{body}")


def write_backup(store: dict, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(store, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None,
                    help="Explicit output path. Default: _notes-backups/curator-notes-<UTC-timestamp>.json")
    args = ap.parse_args()

    store = fetch_notes()
    n_notes = len(store)
    if args.out is None:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%SZ")
        out = DEFAULT_BACKUP_DIR / f"curator-notes-{ts}.json"
    else:
        out = args.out
    write_backup(store, out)
    print(f"Backed up {n_notes} note(s) to {out}")
    if n_notes:
        print("Keys:")
        for k in store:
            print(f"  - {k}")


if __name__ == "__main__":
    main()
