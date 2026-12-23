// Gateway between a GPU server and an R2 bucket. Runs on Cloudflare Workers with an R2 binding called "BUCKET".
// The server makes its own random token and registers ONLY its sha256 (POST /register). The gateway stays locked until you put
// _allow/<sha256> in the bucket through the Cloudflare API (admin.py allow). The server may then fetch its jobs (jobs/<name>/) and files
// (files/), and write ONLY to results/ and files/bake/. It cannot write jobs or permissions.
// Download links: GET /download/<secret>/<file name>. The bucket only stores _download/<sha256 of the secret> with the folder that
// may be read and the time limit (admin.py link). Range is supported, so download apps can resume and split the file.
const text = (s, k = 200) => new Response(s, { status: k, headers: { 'content-type': 'text/plain; charset=utf-8' } });
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
const clean = p => /^[A-Za-z0-9._\/-]{1,300}$/.test(p) && !p.includes('..') && !p.includes('//') && !p.startsWith('/');
const mayWrite = p => clean(p) && (p.startsWith('results/') || p.startsWith('files/bake/'));

const digest = async t => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)));
const types = { mp4: 'video/mp4', mov: 'video/quicktime', wav: 'audio/wav' };

async function download(req, B, secret, file) {
  const t = await B.get('_download/' + await digest(secret));
  if (!t) return text('unknown link', 404);
  const { folder, until } = await t.json();
  if (!(Date.now() < Date.parse(until))) return text('link has expired', 410);
  const info = await B.head(folder + file);
  if (!info) return text('not found', 404);
  const n = info.size, hd = new Headers({ etag: info.httpEtag, 'accept-ranges': 'bytes', 'cache-control': 'private, no-store',
    'content-type': types[file.split('.').pop()] || 'application/octet-stream', 'content-disposition': `attachment; filename="${file}"` });
  const r = /^bytes=(\d*)-(\d*)$/.exec(req.headers.get('range') || '');
  let a = 0, b = n - 1, k = 200;
  if (r && (r[1] || r[2])) {
    if (r[1]) { a = Number(r[1]); if (r[2]) b = Math.min(Number(r[2]), n - 1); } else a = Math.max(0, n - Number(r[2]));
    if (a > b) return new Response(null, { status: 416, headers: { 'content-range': `bytes */${n}` } });
    k = 206; hd.set('content-range', `bytes ${a}-${b}/${n}`);
  }
  hd.set('content-length', String(b - a + 1));
  if (req.method === 'HEAD') return new Response(null, { status: k, headers: hd });
  const o = await B.get(folder + file, { range: { offset: a, length: b - a + 1 } });
  return new Response(o.body, { status: k, headers: hd });
}

export default {
  async fetch(req, env) {
    const u = new URL(req.url), path = decodeURIComponent(u.pathname.slice(1)), B = env.BUCKET;
    if (req.method === 'POST' && path === 'register') {
      if (Number(req.headers.get('content-length') || 9999) > 1000) return text('too large', 413);
      let d; try { d = await req.json(); } catch { return text('broken json', 400); }
      if (!/^[0-9a-f]{64}$/.test(d.hash || '') || !/^[a-z0-9-]{3,40}$/.test(d.name || '')) return text('invalid fields', 400);
      if (await B.head('_allow/' + d.hash)) return text('already allowed');
      const queue = await B.list({ prefix: '_register/', limit: 20 });
      if (queue.objects.length >= 20) return text('registration queue is full', 429);
      await B.put('_register/' + d.hash, JSON.stringify({ name: d.name, info: String(d.info || '').slice(0, 200),
        ip: req.headers.get('cf-connecting-ip'), time: new Date().toISOString() }));
      return text('registered, waiting for permission', 202);
    }
    const dl = /^download\/([A-Za-z0-9_-]{40,100})\/([A-Za-z0-9._-]{1,100})$/.exec(path);
    if (dl && (req.method === 'GET' || req.method === 'HEAD')) return download(req, B, dl[1], dl[2]);
    const tok = (req.headers.get('authorization') || '').replace(/^Bearer /, '');
    if (tok.length < 40) return text('locked', 401);
    const h = await digest(tok);
    const allow = await B.get('_allow/' + h);
    if (!allow) return text('not allowed yet', 403);
    const name = (await allow.json()).name;

    if (req.method === 'GET' && path === 'job') {               // next job after ?after=<file name>
      const pre = `jobs/${name}/`, after = u.searchParams.get('after') || '';
      const l = await B.list({ prefix: pre, startAfter: after ? pre + after : undefined, limit: 1 });
      if (!l.objects.length) return new Response(null, { status: 204 });
      const o = await B.get(l.objects[0].key);
      return new Response(o.body, { headers: { 'x-job': l.objects[0].key.slice(pre.length) } });
    }
    if (req.method === 'GET' && path.startsWith('files/') && clean(path)) {
      const o = await B.get(path, { range: req.headers });
      if (!o) return text('not found', 404);
      const hd = new Headers({ etag: o.httpEtag, 'accept-ranges': 'bytes' });
      const r = req.headers.has('range') && o.range;
      if (r) hd.set('content-range', `bytes ${o.range.offset}-${o.range.offset + o.range.length - 1}/${o.size}`);
      return new Response(o.body, { status: r ? 206 : 200, headers: hd });
    }
    if (!mayWrite(path)) return text('path not allowed', 403);
    const q = u.searchParams;
    if (req.method === 'POST' && q.has('start')) return text((await B.createMultipartUpload(path)).uploadId);
    if (req.method === 'PUT' && q.has('id')) {
      const p = await B.resumeMultipartUpload(path, q.get('id')).uploadPart(Number(q.get('part')), req.body);
      return Response.json(p);
    }
    if (req.method === 'POST' && q.has('finish')) {
      const o = await B.resumeMultipartUpload(path, q.get('id')).complete(await req.json());
      return text(`ok ${o.size}`);
    }
    if (req.method === 'PUT') { const o = await B.put(path, req.body); return text(`ok ${o.size}`); }
    return text('unknown request', 405);
  },
};
