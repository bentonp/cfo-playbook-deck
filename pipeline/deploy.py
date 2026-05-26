"""Deploy the deck to Cloudflare Pages.

Usage:
    python -m pipeline.deploy                # render → build_dist → deploy
    python -m pipeline.deploy --bootstrap    # one-time: create KV + Pages project
    python -m pipeline.deploy --teardown     # delete Pages project + KV (revert)

The deploy step shells out to `wrangler`. You must be logged in
(`wrangler login`) and have a Cloudflare account before running.

Project name: cfo-playbook-deck (matches wrangler.toml).
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
WRANGLER_TOML = DECK_DIR / "wrangler.toml"
DIST = DECK_DIR / "dist"

PROJECT_NAME = "cfo-playbook-deck"
KV_BINDING = "NOTES"
KV_TITLE = "cfo-playbook-deck-notes"


def run(cmd, *, capture=False, check=True, cwd=None):
    """Run a shell command, streaming or capturing output. Always logs the command."""
    if isinstance(cmd, str):
        printable = cmd
        args = shlex.split(cmd)
    else:
        args = list(cmd)
        printable = " ".join(shlex.quote(a) for a in args)
    print(f"$ {printable}")
    if capture:
        res = subprocess.run(args, cwd=cwd, check=check, text=True,
                              capture_output=True)
        if res.stdout:
            print(res.stdout)
        if res.stderr:
            print(res.stderr, file=sys.stderr)
        return res
    return subprocess.run(args, cwd=cwd, check=check)


def render_and_build():
    run([sys.executable, "-m", "pipeline.render_html"], cwd=DECK_DIR)
    run([sys.executable, "-m", "pipeline.build_dist"], cwd=DECK_DIR)


KV_BLOCK_HEADER = "# --- managed by deploy.py: KV binding for NOTES ---"


def find_kv_id():
    """Read the KV id from wrangler.toml's managed [[kv_namespaces]] block.

    Returns '' if no managed block is present (i.e. bootstrap hasn't run)."""
    text = WRANGLER_TOML.read_text(encoding="utf-8")
    if KV_BLOCK_HEADER not in text:
        return ""
    m = re.search(r'^id\s*=\s*"([^"]+)"', text, re.MULTILINE)
    return m.group(1) if m else ""


def write_kv_id(new_id):
    """Replace (or append) the managed [[kv_namespaces]] block in wrangler.toml."""
    text = WRANGLER_TOML.read_text(encoding="utf-8")
    block = (
        f"\n{KV_BLOCK_HEADER}\n"
        f"[[kv_namespaces]]\n"
        f'binding = "{KV_BINDING}"\n'
        f'id = "{new_id}"\n'
    )
    # Drop any prior managed block (idempotent).
    text = re.sub(
        rf"\n?{re.escape(KV_BLOCK_HEADER)}\n(?:.*\n)+?(?=\n|$)",
        "",
        text,
    )
    if not text.endswith("\n"):
        text += "\n"
    text += block
    WRANGLER_TOML.write_text(text, encoding="utf-8")
    print(f"  wrangler.toml: NOTES id → {new_id}")


def bootstrap():
    """One-time setup: KV namespace + Pages project."""
    # KV namespace — wrangler emits the id on stdout
    if not find_kv_id():
        res = run(["wrangler", "kv", "namespace", "create", KV_TITLE],
                  capture=True, cwd=DECK_DIR)
        # Output contains:  id = "abc123..." — grab the first one
        m = re.search(r'id\s*=\s*"([0-9a-f]+)"', res.stdout)
        if not m:
            raise SystemExit("Could not parse KV id from wrangler output. "
                             "Add it manually to wrangler.toml.")
        write_kv_id(m.group(1))
    else:
        print(f"  KV {KV_BINDING} already configured: {find_kv_id()}")

    # Pages project — idempotent: ignore "already exists" error
    res = run(["wrangler", "pages", "project", "create", PROJECT_NAME,
               "--production-branch", "main"],
              capture=True, check=False, cwd=DECK_DIR)
    if res.returncode != 0 and "already exists" not in (res.stderr or ""):
        print(res.stderr, file=sys.stderr)
        raise SystemExit("Pages project create failed.")
    print(f"  Pages project: {PROJECT_NAME}")


def deploy():
    if not DIST.exists():
        raise SystemExit("Run --build first (or just `python -m pipeline.deploy`).")
    run(["wrangler", "pages", "deploy", str(DIST),
         "--project-name", PROJECT_NAME,
         "--branch", "main"], cwd=DECK_DIR)


def teardown():
    print("This will DELETE the Pages project and KV namespace. Type YES to confirm.")
    if input("> ").strip() != "YES":
        print("Aborted.")
        return
    run(["wrangler", "pages", "project", "delete", PROJECT_NAME, "--yes"],
        check=False, cwd=DECK_DIR)
    kv_id = find_kv_id()
    if kv_id:
        run(["wrangler", "kv", "namespace", "delete", "--namespace-id", kv_id],
            check=False, cwd=DECK_DIR)
        write_kv_id("")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bootstrap", action="store_true",
                    help="One-time setup of KV + Pages project")
    ap.add_argument("--teardown", action="store_true",
                    help="Delete Pages project + KV (reversal)")
    ap.add_argument("--skip-build", action="store_true",
                    help="Deploy current dist/ without re-rendering")
    args = ap.parse_args()

    if args.teardown:
        teardown()
        return
    if args.bootstrap:
        bootstrap()
        return
    if not args.skip_build:
        render_and_build()
    deploy()


if __name__ == "__main__":
    main()
