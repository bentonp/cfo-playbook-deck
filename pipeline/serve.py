"""Local edit server for the deck — serves files and accepts curator-note saves.

Run from deck-pipeline/:
    python -m pipeline.serve

Then open:
    http://localhost:8765/out/deck.html?notes=1

In notes view, each 'b' slide has a "Durable insights" column with an Edit
button. Edits POST to /api/notes and write back to pipeline/curator-notes.json
on disk — that JSON is the source of truth. Commit it to lock the change in.

Stdlib only — no Flask, no FastAPI. Easy to migrate later: swap the POST
handler for a GitHub Contents API call from the browser.
"""

import json
import os
import sys
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
NOTES_PATH = PIPELINE_DIR / "curator-notes.json"

PORT = int(os.environ.get("DECK_SERVE_PORT", "8765"))


def _load_notes():
    if not NOTES_PATH.exists():
        return {}
    try:
        return json.loads(NOTES_PATH.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        return {}


def _save_notes(store):
    NOTES_PATH.write_text(
        json.dumps(store, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


class Handler(SimpleHTTPRequestHandler):
    # Serve files relative to deck-pipeline/, so /out/deck.html works and the
    # JS can fetch ../pipeline/curator-notes.json the same way it does locally.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DECK_DIR), **kwargs)

    def end_headers(self):
        # Disable caching so edits and re-renders show up immediately.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        # /api/notes GETs return the store as JSON — matches the Cloudflare
        # Pages Function contract so curator-notes.js code is identical in
        # both environments.
        if self.path == "/api/notes":
            body = json.dumps(_load_notes()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/notes":
            self.send_error(404, "Not Found")
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self.send_error(400, "Bad JSON")
            return

        key = payload.get("key")
        text = payload.get("text", "")
        if not key or not isinstance(key, str):
            self.send_error(400, "Missing 'key'")
            return
        if not isinstance(text, str):
            self.send_error(400, "'text' must be a string")
            return

        store = _load_notes()
        updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if text.strip():
            store[key] = {"text": text, "updatedAt": updated_at}
        else:
            # Empty save = clear the note.
            store.pop(key, None)
        _save_notes(store)

        body = json.dumps({"ok": True, "key": key, "updatedAt": updated_at}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Quieter log line — single tidy entry per request.
        sys.stderr.write("[serve] %s - %s\n" % (self.address_string(), fmt % args))


def main():
    addr = ("127.0.0.1", PORT)
    server = ThreadingHTTPServer(addr, Handler)
    url = f"http://localhost:{PORT}/out/deck.html?notes=1"
    print(f"Deck edit server on {url}")
    print(f"Notes file: {NOTES_PATH}")
    print("Ctrl-C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
        server.server_close()


if __name__ == "__main__":
    main()
