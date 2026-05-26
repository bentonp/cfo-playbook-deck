// Cloudflare Pages Function — KV-backed curator notes.
//
// GET  /api/notes        → returns the whole store: { key: { text, updatedAt } }
// POST /api/notes        → body { key, text } → writes (or deletes if empty) and returns { ok, key, updatedAt }
//
// KV binding: NOTES (configured in the Pages project settings or wrangler.toml).
// Single store key "all" holds the full JSON object — simpler than per-slide keys
// and fits comfortably in KV value size limits (~25MB; we'll never approach this).

interface Env {
  NOTES: KVNamespace;
}

const STORE_KEY = "all";

type NoteEntry = { text: string; updatedAt: string };
type Store = Record<string, NoteEntry>;

async function readStore(env: Env): Promise<Store> {
  const raw = await env.NOTES.get(STORE_KEY);
  if (!raw) return {};
  try {
    return JSON.parse(raw) as Store;
  } catch {
    return {};
  }
}

async function writeStore(env: Env, store: Store): Promise<void> {
  await env.NOTES.put(STORE_KEY, JSON.stringify(store));
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
    },
  });
}

export const onRequestGet: PagesFunction<Env> = async ({ env }) => {
  const store = await readStore(env);
  return json(store);
};

export const onRequestPost: PagesFunction<Env> = async ({ env, request }) => {
  let payload: { key?: unknown; text?: unknown };
  try {
    payload = await request.json();
  } catch {
    return json({ error: "Bad JSON" }, 400);
  }
  const { key, text } = payload;
  if (typeof key !== "string" || !key) {
    return json({ error: "Missing 'key'" }, 400);
  }
  if (typeof text !== "string") {
    return json({ error: "'text' must be a string" }, 400);
  }

  const store = await readStore(env);
  const updatedAt = new Date().toISOString();
  if (text.trim()) {
    store[key] = { text, updatedAt };
  } else {
    delete store[key];
  }
  await writeStore(env, store);
  return json({ ok: true, key, updatedAt });
};
