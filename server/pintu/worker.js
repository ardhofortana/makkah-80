// Pintu antara server GPU dan bucket R2 makkah-80. Dipasang di Cloudflare Workers dengan binding R2 "BUCKET".
// Server membuat token acak sendiri dan mendaftarkan HANYA sha256-nya (POST /daftar). Pintu terkunci sampai pemimpin
// build menaruh _izin/<sha256> di bucket lewat API Cloudflare. Server lalu boleh: ambil tugas (tugas/<nama>/), ambil berkas
// (berkas/), dan menulis HANYA ke hasil/ dan berkas/bake/. Ia tidak bisa menulis tugas atau izin.
// Tautan unduh untuk pemilik: GET /unduh/<rahasia>/<nama berkas>. Bucket hanya menyimpan _unduh/<sha256 rahasia> berisi folder
// yang boleh dibaca dan batas waktunya (admin.py tautan). Mendukung Range, jadi bisa dilanjutkan dan dipecah aplikasi pengunduh.
const teks = (s, k = 200) => new Response(s, { status: k, headers: { 'content-type': 'text/plain; charset=utf-8' } });
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
const bersih = p => /^[A-Za-z0-9._\/-]{1,300}$/.test(p) && !p.includes('..') && !p.includes('//') && !p.startsWith('/');
const bolehTulis = p => bersih(p) && (p.startsWith('hasil/') || p.startsWith('berkas/bake/'));

const sidik = async t => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)));
const jenis = { mp4: 'video/mp4', mov: 'video/quicktime', wav: 'audio/wav' };

async function unduh(req, B, rahasia, berkas) {
  const t = await B.get('_unduh/' + await sidik(rahasia));
  if (!t) return teks('tautan tidak dikenal', 404);
  const { folder, sampai } = await t.json();
  if (!(Date.now() < Date.parse(sampai))) return teks('tautan sudah kedaluwarsa', 410);
  const info = await B.head(folder + berkas);
  if (!info) return teks('tidak ada', 404);
  const n = info.size, hd = new Headers({ etag: info.httpEtag, 'accept-ranges': 'bytes', 'cache-control': 'private, no-store',
    'content-type': jenis[berkas.split('.').pop()] || 'application/octet-stream', 'content-disposition': `attachment; filename="${berkas}"` });
  const r = /^bytes=(\d*)-(\d*)$/.exec(req.headers.get('range') || '');
  let a = 0, b = n - 1, k = 200;
  if (r && (r[1] || r[2])) {
    if (r[1]) { a = Number(r[1]); if (r[2]) b = Math.min(Number(r[2]), n - 1); } else a = Math.max(0, n - Number(r[2]));
    if (a > b) return new Response(null, { status: 416, headers: { 'content-range': `bytes */${n}` } });
    k = 206; hd.set('content-range', `bytes ${a}-${b}/${n}`);
  }
  hd.set('content-length', String(b - a + 1));
  if (req.method === 'HEAD') return new Response(null, { status: k, headers: hd });
  const o = await B.get(folder + berkas, { range: { offset: a, length: b - a + 1 } });
  return new Response(o.body, { status: k, headers: hd });
}

export default {
  async fetch(req, env) {
    const u = new URL(req.url), jalur = decodeURIComponent(u.pathname.slice(1)), B = env.BUCKET;
    if (req.method === 'POST' && jalur === 'daftar') {
      if (Number(req.headers.get('content-length') || 9999) > 1000) return teks('terlalu besar', 413);
      let d; try { d = await req.json(); } catch { return teks('json rusak', 400); }
      if (!/^[0-9a-f]{64}$/.test(d.hash || '') || !/^[a-z0-9-]{3,40}$/.test(d.nama || '')) return teks('isian salah', 400);
      if (await B.head('_izin/' + d.hash)) return teks('sudah diizinkan');
      const antri = await B.list({ prefix: '_daftar/', limit: 20 });
      if (antri.objects.length >= 20) return teks('antrian daftar penuh', 429);
      await B.put('_daftar/' + d.hash, JSON.stringify({ nama: d.nama, info: String(d.info || '').slice(0, 200),
        ip: req.headers.get('cf-connecting-ip'), waktu: new Date().toISOString() }));
      return teks('terdaftar, menunggu izin', 202);
    }
    const un = /^unduh\/([A-Za-z0-9_-]{40,100})\/([A-Za-z0-9._-]{1,100})$/.exec(jalur);
    if (un && (req.method === 'GET' || req.method === 'HEAD')) return unduh(req, B, un[1], un[2]);
    const tok = (req.headers.get('authorization') || '').replace(/^Bearer /, '');
    if (tok.length < 40) return teks('terkunci', 401);
    const h = await sidik(tok);
    const izin = await B.get('_izin/' + h);
    if (!izin) return teks('belum diizinkan', 403);
    const nama = (await izin.json()).nama;

    if (req.method === 'GET' && jalur === 'tugas') {             // tugas berikutnya sesudah ?sesudah=<nama berkas>
      const pre = `tugas/${nama}/`, ses = u.searchParams.get('sesudah') || '';
      const l = await B.list({ prefix: pre, startAfter: ses ? pre + ses : undefined, limit: 1 });
      if (!l.objects.length) return new Response(null, { status: 204 });
      const o = await B.get(l.objects[0].key);
      return new Response(o.body, { headers: { 'x-tugas': l.objects[0].key.slice(pre.length) } });
    }
    if (req.method === 'GET' && jalur.startsWith('berkas/') && bersih(jalur)) {
      const o = await B.get(jalur, { range: req.headers });
      if (!o) return teks('tidak ada', 404);
      const hd = new Headers({ etag: o.httpEtag, 'accept-ranges': 'bytes' });
      const r = req.headers.has('range') && o.range;
      if (r) hd.set('content-range', `bytes ${o.range.offset}-${o.range.offset + o.range.length - 1}/${o.size}`);
      return new Response(o.body, { status: r ? 206 : 200, headers: hd });
    }
    if (!bolehTulis(jalur)) return teks('jalur tidak boleh', 403);
    const q = u.searchParams;
    if (req.method === 'POST' && q.has('mulai')) return teks((await B.createMultipartUpload(jalur)).uploadId);
    if (req.method === 'PUT' && q.has('id')) {
      const p = await B.resumeMultipartUpload(jalur, q.get('id')).uploadPart(Number(q.get('bagian')), req.body);
      return Response.json(p);
    }
    if (req.method === 'POST' && q.has('selesai')) {
      const o = await B.resumeMultipartUpload(jalur, q.get('id')).complete(await req.json());
      return teks(`ok ${o.size}`);
    }
    if (req.method === 'PUT') { const o = await B.put(jalur, req.body); return teks(`ok ${o.size}`); }
    return teks('tidak dikenal', 405);
  },
};
