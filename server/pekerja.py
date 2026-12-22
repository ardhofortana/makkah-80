#!/usr/bin/env python3
"""Pekerja di server GPU: ambil tugas dari pintu R2 (server/pintu/worker.js), jalankan, kirim hasil dan log.
Hanya pustaka standar Python. Token dibuat di sini dan tidak pernah ditampilkan; yang didaftarkan hanya sha256-nya.

  python3 pekerja.py jalan [nama]              # daftar, tunggu izin, lalu kerjakan tugas satu per satu
  python3 pekerja.py kirim BERKAS hasil/x.jpg  # unggah (berkas > 60 MB dipotong per 50 MB)
  python3 pekerja.py ambil berkas/x.tar BERKAS
Tugas = skrip bash di tugas/<nama>/<urut>.sh; log tiap menit ke hasil/<nama>/<urut>.log, keadaan ke hasil/<nama>/status.txt.
"""
import hashlib, json, os, re, secrets, socket, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
PINTU = os.environ.get('PINTU') or sys.exit('PINTU=https://... (alamat Worker) belum diisi')
RUMAH = os.path.expanduser('~/makkah'); os.makedirs(RUMAH, exist_ok=True)
FTOK, FAKHIR = f'{RUMAH}/.pintu_token', f'{RUMAH}/.tugas_terakhir'

def token():
    if not os.path.exists(FTOK):
        fd = os.open(FTOK, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, secrets.token_urlsafe(48).encode()); os.close(fd)
    return open(FTOK).read().strip()

def minta(cara, jalur, data=None, kepala=None, coba=5, batas=600):
    """(kode, isi, kepala). Galat jaringan dan 5xx dicoba lagi; 4xx dikembalikan apa adanya."""
    for i in range(coba):
        r = urllib.request.Request(f'{PINTU}/{jalur}', data=data, method=cara, headers={'authorization': 'Bearer ' + token(),
                                   'user-agent': 'makkah-80-pekerja/1', **(kepala or {})})
        try:
            with urllib.request.urlopen(r, timeout=batas) as f: return f.status, f.read(), f.headers
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429: return e.code, e.read(), e.headers
            galat = f'HTTP {e.code}'
        except OSError as e: galat = str(e)
        time.sleep(min(60, 3 * 2 ** i))
    raise RuntimeError(f'{cara} {jalur.split("?")[0]}: {galat}')

def kirim(berkas, jalur, bagian=50 << 20):
    n = os.path.getsize(berkas); j = urllib.parse.quote(jalur)
    with open(berkas, 'rb') as f:
        if n <= 60 << 20: k, isi, _ = minta('PUT', j, f.read())
        else:
            k, isi, _ = minta('POST', j + '?mulai=1', b'')
            if k != 200: raise RuntimeError(f'{jalur}: {k} {isi[:200]!r}')
            id_ = urllib.parse.quote(isi.decode(), safe=''); daftar = []
            for no in range(1, 10001):
                d = f.read(bagian)
                if not d: break
                k, isi, _ = minta('PUT', f'{j}?id={id_}&bagian={no}', d)
                if k != 200: raise RuntimeError(f'{jalur} bagian {no}: {k} {isi[:200]!r}')
                daftar.append(json.loads(isi))
            k, isi, _ = minta('POST', f'{j}?selesai=1&id={id_}', json.dumps(daftar).encode())
    if k != 200 or isi.decode() != f'ok {n}': raise RuntimeError(f'{jalur}: {k} {isi[:200]!r}, ukuran lokal {n}')
    print(f'terkirim {jalur} ({n / 1e6:.1f} MB)', flush=True)

def ambil(jalur, berkas, bagian=50 << 20):
    pos, total = 0, None
    with open(berkas + '.sebagian', 'wb') as f:
        while total is None or pos < total:
            k, isi, h = minta('GET', urllib.parse.quote(jalur), kepala={'range': f'bytes={pos}-{pos + bagian - 1}'})
            if k == 200: total = len(isi)
            elif k == 206: total = int(h['content-range'].split('/')[1])
            else: raise RuntimeError(f'{jalur}: {k} {isi[:200]!r}')
            f.write(isi); pos += len(isi)
    os.replace(berkas + '.sebagian', berkas); print(f'terambil {jalur} ({total / 1e6:.1f} MB)', flush=True)

def sh(c):
    try: return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception as e: return str(e)

def status(nama, s):
    gpu = sh('nvidia-smi --query-gpu=name,utilization.gpu,memory.used --format=csv,noheader')
    t = f'{time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())} UTC\n{s}\nGPU {gpu}\n{sh("free -g | sed -n 2p")}\n{sh("df -h ~ | tail -1")}\n'
    try: minta('PUT', f'hasil/{nama}/status.txt', t.encode(), coba=2, batas=30)
    except Exception as e: print('status:', e, flush=True)

def jalan(nama):
    h = hashlib.sha256(token().encode()).hexdigest(); print(f'pekerja {nama}, kode {h[:8]}', flush=True)
    info = sh('nvidia-smi --query-gpu=name --format=csv,noheader') + ' | ' + sh('uptime -p')
    k, isi, _ = minta('POST', 'daftar', json.dumps(dict(hash=h, nama=nama, info=info)).encode(), {'content-type': 'application/json'})
    print(isi.decode(), flush=True); diam = 0
    while True:
        akhir = open(FAKHIR).read().strip() if os.path.exists(FAKHIR) else ''
        try: k, isi, hd = minta('GET', 'tugas?sesudah=' + urllib.parse.quote(akhir))
        except RuntimeError as e: print(e, flush=True); time.sleep(60); continue
        if k != 200:
            if k not in (204, 403): print('tugas:', k, isi[:200], flush=True)
            if k == 204 and diam % 15 == 0: status(nama, f'menunggu tugas (terakhir: {akhir or "-"})')
            diam += 1; time.sleep(20); continue
        t = hd['x-tugas']; diam = 0
        if not re.fullmatch(r'[A-Za-z0-9._-]+', t): raise SystemExit(f'nama tugas aneh: {t!r}')
        f, log = f'{RUMAH}/tugas_{t}', f'{RUMAH}/tugas_{t}.log'
        open(f, 'wb').write(isi); open(FAKHIR, 'w').write(t); print('mulai', t, flush=True); t0 = time.time()
        env = dict(os.environ, PEKERJA=os.path.abspath(__file__), PINTU=PINTU, NAMA=nama)
        with open(log, 'wb') as lf: p = subprocess.Popen(['bash', f], stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=RUMAH)
        while True:
            try: kode = p.wait(60)
            except subprocess.TimeoutExpired: kode = None
            isi = open(log, 'rb').read()[-400000:]
            s = f'{t}: ' + ('berjalan' if kode is None else f'SELESAI kode {kode}') + f', {time.time() - t0:.0f} dtk'
            try: minta('PUT', f'hasil/{nama}/{t}.log', isi or b'(kosong)', coba=2, batas=60)
            except Exception as e: print('log:', e, flush=True)
            status(nama, s)
            if kode is not None: print(s, flush=True); break

if __name__ == '__main__':
    a = sys.argv[1:] or ['jalan']
    if a[0] == 'jalan': jalan(re.sub(r'[^a-z0-9-]', '-', (a[1] if len(a) > 1 else socket.gethostname()).lower()))
    elif a[0] == 'kirim': kirim(a[1], a[2])
    elif a[0] == 'ambil': ambil(a[1], a[2])
    else: raise SystemExit(__doc__)
