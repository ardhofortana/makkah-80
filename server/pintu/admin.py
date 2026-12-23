#!/usr/bin/env python3
"""Sisi pemimpin build: kelola bucket R2 makkah-80 lewat API Cloudflare (kredensial disuntikkan proxy sesi; butuh CF_ID).
  admin.py daftar | izin KODE8 | cabut KODE8 | tugas NAMA URUT.sh SKRIP | ls AWALAN | ambil KUNCI BERKAS | taruh BERKAS KUNCI | hapus KUNCI
  admin.py tautan FOLDER/ HARI   # tautan unduh sementara; cetak jalur /unduh/<rahasia>/ (jangan masukkan ke repo)
  admin.py tutup                 # cabut semua tautan unduh"""
import json, os, sys, urllib.parse, urllib.request
A = f'https://api.cloudflare.com/client/v4/accounts/{os.environ["CF_ID"]}/r2/buckets/makkah-80/objects'
def api(cara, kunci='', data=None, q=''):
    r = urllib.request.Request(A + ('/' + urllib.parse.quote(kunci, safe='') if kunci else '') + q, data=data, method=cara,
                               headers={'content-type': 'application/octet-stream', 'user-agent': 'makkah-80/1'})
    with urllib.request.urlopen(r, timeout=300) as f: return f.read()
def ls(awal): return json.loads(api('GET', q='?per_page=1000&prefix=' + urllib.parse.quote(awal)))['result'] or []
a = sys.argv[1:]
if a[0] == 'daftar':
    for p in ('_daftar/', '_izin/'):
        for o in ls(p): print(p, o['key'][len(p):][:8], api('GET', o['key']).decode())
elif a[0] == 'izin':
    c = [o['key'] for o in ls('_daftar/') if o['key'].startswith('_daftar/' + a[1])]; assert len(a[1]) >= 8 and len(c) == 1, c
    api('PUT', c[0].replace('_daftar/', '_izin/'), api('GET', c[0])); api('DELETE', c[0]); print('diizinkan', a[1])
elif a[0] == 'cabut':
    for o in ls('_izin/' + a[1]): api('DELETE', o['key']); print('dicabut', a[1])
elif a[0] == 'tugas': api('PUT', f'tugas/{a[1]}/{a[2]}', open(a[3], 'rb').read()); print('tugas', a[1], a[2])
elif a[0] == 'ls':
    for o in ls(a[1] if len(a) > 1 else ''): print(f"{o['size'] / 1e6:9.2f} MB {o['last_modified'][:19]} {o['key']}")
elif a[0] == 'ambil': d = api('GET', a[1]); open(a[2], 'wb').write(d); print(a[2], len(d))
elif a[0] == 'taruh': api('PUT', a[2], open(a[1], 'rb').read()); print('ok', a[2])
elif a[0] == 'hapus': api('DELETE', a[1]); print('dihapus', a[1])
elif a[0] == 'tautan':
    import datetime, hashlib, secrets
    assert a[1].startswith('hasil/') and a[1].endswith('/'), 'hanya folder di hasil/'
    r = secrets.token_urlsafe(32); s = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=float(a[2]))
    api('PUT', '_unduh/' + hashlib.sha256(r.encode()).hexdigest(), json.dumps(dict(folder=a[1], sampai=s.isoformat(timespec='seconds').replace('+00:00', 'Z'))).encode())
    print(f'/unduh/{r}/', 'sampai', s.isoformat(timespec='minutes'))
elif a[0] == 'tutup':
    for o in ls('_unduh/'): api('DELETE', o['key']); print('ditutup', o['key'][7:15])
