/**
 * VerdictIQ AI Worker — Cloudflare Workers AI for the VerdictIQ backend.
 *
 *   POST /rerank  { query, documents: string[], topK? }      → { results: [{ index, score }] }
 *   POST /embed   { texts: string[], model?: "small"|"m3" }    → { model, dims, vectors: number[][] }
 *   POST /chat    { messages: [{role, content}], maxTokens?, temperature? } → { model, text }
 *   GET  /health                                             → { ok: true }
 *
 * Called server-to-server by the FastAPI backend only. Every request (except /health) must carry
 * `x-vq-key` equal to the VQ_KEY secret. Inputs are capped so a single call can never spend much of
 * the account's free daily Workers AI allowance.
 */

const MODELS = {
  rerank: '@cf/baai/bge-reranker-base',
  embedSmall: '@cf/baai/bge-small-en-v1.5', // same model as VerdictIQ's Qdrant index (384-d)
  embedM3: '@cf/baai/bge-m3', // multilingual (Hindi and other Indian languages), 1024-d
  chat: '@cf/meta/llama-3.3-70b-instruct-fp8-fast',
};

const LIMITS = {
  rerankDocs: 50,
  embedTexts: 64,
  textChars: 4000,
  queryChars: 1000,
  chatMessages: 12,
  chatChars: 24000,
  maxTokens: 1500,
};

const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });

const clip = (s, n) => String(s ?? '').slice(0, n);

async function authorised(request, env) {
  if (!env.VQ_KEY) return false; // fail closed: the Worker must be configured with a key
  const given = request.headers.get('x-vq-key') || '';
  if (given.length !== env.VQ_KEY.length) return false;
  // constant-time comparison
  let diff = 0;
  for (let i = 0; i < given.length; i++) diff |= given.charCodeAt(i) ^ env.VQ_KEY.charCodeAt(i);
  return diff === 0;
}

async function rerank(env, body) {
  const query = clip(body.query, LIMITS.queryChars).trim();
  const docs = Array.isArray(body.documents) ? body.documents.slice(0, LIMITS.rerankDocs).map((d) => clip(d, LIMITS.textChars)) : [];
  if (!query || docs.length === 0) return json({ error: 'query and documents are required' }, 400);
  const topK = Math.min(Number(body.topK) || docs.length, docs.length);
  const out = await env.AI.run(MODELS.rerank, { query, contexts: docs.map((text) => ({ text })), top_k: topK });
  const results = (out?.response || []).map((r) => ({ index: r.id, score: r.score }));
  return json({ model: MODELS.rerank, results });
}

async function embed(env, body) {
  const texts = Array.isArray(body.texts) ? body.texts.slice(0, LIMITS.embedTexts).map((t) => clip(t, LIMITS.textChars)) : [];
  if (texts.length === 0) return json({ error: 'texts are required' }, 400);
  const model = body.model === 'm3' ? MODELS.embedM3 : MODELS.embedSmall;
  const out = await env.AI.run(model, { text: texts });
  const vectors = out?.data || [];
  return json({ model, dims: vectors[0]?.length || 0, vectors });
}

async function chat(env, body) {
  const messages = Array.isArray(body.messages)
    ? body.messages
        .slice(-LIMITS.chatMessages)
        .filter((m) => m && ['system', 'user', 'assistant'].includes(m.role))
        .map((m) => ({ role: m.role, content: clip(m.content, LIMITS.chatChars) }))
    : [];
  if (messages.length === 0) return json({ error: 'messages are required' }, 400);
  const maxTokens = Math.min(Math.max(Number(body.maxTokens) || 800, 16), LIMITS.maxTokens);
  const temperature = Math.min(Math.max(Number(body.temperature ?? 0.2), 0), 1);
  const out = await env.AI.run(MODELS.chat, { messages, max_tokens: maxTokens, temperature });
  const text = typeof out?.response === 'string' ? out.response : JSON.stringify(out?.response ?? '');
  return json({ model: MODELS.chat, text });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/health') return json({ ok: true, models: MODELS });
    if (request.method !== 'POST') return json({ error: 'method not allowed' }, 405);
    if (!(await authorised(request, env))) return json({ error: 'unauthorised' }, 401);

    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: 'invalid JSON body' }, 400);
    }

    try {
      if (url.pathname === '/rerank') return await rerank(env, body);
      if (url.pathname === '/embed') return await embed(env, body);
      if (url.pathname === '/chat') return await chat(env, body);
      return json({ error: 'not found' }, 404);
    } catch (err) {
      // Quota exhausted, model unavailable on this plan, or a transient AI error: say so plainly.
      return json({ error: 'ai_unavailable', detail: clip(err && err.message, 300) }, 503);
    }
  },
};
