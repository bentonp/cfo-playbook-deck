/* Curator notes — load + edit + save.

   Loads from `/api/notes` (the KV-backed Pages Function on Cloudflare, or
   pipeline/serve.py locally). Falls back to ../pipeline/curator-notes.json
   if no API endpoint is reachable (e.g. opening the HTML off file:// with no
   server). Save always POSTs to /api/notes — requires a running endpoint.

   Same shape works on Cloudflare, local Python server, and file:// (read-only). */

(function () {
  const API_URL = "/api/notes";
  const FALLBACK_URL = "../pipeline/curator-notes.json";

  // Render plain text as HTML. Preserves line breaks, leaves "-" bullets as-is.
  function renderText(text) {
    if (!text || !text.trim()) return null;
    const div = document.createElement("div");
    div.className = "curator-rendered";
    text.split("\n").forEach((line, i) => {
      const p = document.createElement("div");
      p.className = "curator-line";
      p.textContent = line;
      div.appendChild(p);
    });
    return div;
  }

  function showDisplay(col, text) {
    const display = col.querySelector('[data-role="display"]');
    display.innerHTML = "";
    const rendered = renderText(text);
    if (rendered) {
      display.appendChild(rendered);
    } else {
      const empty = document.createElement("div");
      empty.className = "curator-empty";
      empty.textContent = "No notes yet. Click Edit to add.";
      display.appendChild(empty);
    }
  }

  function attachHandlers(col, store) {
    const key = col.dataset.noteKey;
    const display = col.querySelector('[data-role="display"]');
    const editor = col.querySelector('[data-role="editor"]');
    const textarea = col.querySelector(".curator-textarea");
    const status = col.querySelector('[data-role="status"]');
    const editBtn = col.querySelector('[data-action="edit"]');
    const cancelBtn = col.querySelector('[data-action="cancel"]');
    const saveBtn = col.querySelector('[data-action="save"]');

    function enterEdit() {
      textarea.value = (store[key] && store[key].text) || "";
      display.hidden = true;
      editor.hidden = false;
      editBtn.hidden = true;
      status.textContent = "";
      textarea.focus();
    }
    function exitEdit() {
      display.hidden = false;
      editor.hidden = true;
      editBtn.hidden = false;
      status.textContent = "";
    }

    editBtn.addEventListener("click", enterEdit);
    cancelBtn.addEventListener("click", exitEdit);
    saveBtn.addEventListener("click", async () => {
      const text = textarea.value;
      saveBtn.disabled = true;
      status.textContent = "Saving…";
      try {
        const res = await fetch(API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ key, text }),
        });
        if (!res.ok) throw new Error("HTTP " + res.status);
        const data = await res.json();
        store[key] = { text, updatedAt: data.updatedAt };
        showDisplay(col, text);
        status.textContent = "Saved.";
        setTimeout(exitEdit, 600);
      } catch (err) {
        status.textContent =
          "Save failed: " + err.message +
          ". (Local: run `python -m pipeline.serve`. Hosted: check Access auth.)";
      } finally {
        saveBtn.disabled = false;
      }
    });
  }

  async function loadStore() {
    // Try API first (Cloudflare KV in prod; pipeline/serve.py locally).
    try {
      const res = await fetch(API_URL, { cache: "no-store" });
      if (res.ok) return await res.json();
    } catch (e) { /* fall through */ }
    // Fallback: read the on-disk JSON (read-only file:// or audience view).
    try {
      const res = await fetch(FALLBACK_URL, { cache: "no-store" });
      if (res.ok) return await res.json();
    } catch (e) { /* empty store */ }
    return {};
  }

  async function init() {
    const cols = document.querySelectorAll(".curator-col");
    if (!cols.length) return;
    const store = await loadStore();
    cols.forEach((col) => {
      const key = col.dataset.noteKey;
      const entry = store[key];
      showDisplay(col, entry && entry.text);
      attachHandlers(col, store);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
