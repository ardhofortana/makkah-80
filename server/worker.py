#!/usr/bin/env python3
"""Worker on the GPU server: fetch jobs from the R2 gateway (server/gateway/worker.js), run them, send results and logs.
Python standard library only. The token is made here and never shown; only its sha256 is registered.

  python3 worker.py run [name]                # register, wait for permission, then do the jobs one by one
  python3 worker.py send FILE results/x.jpg   # upload (files > 60 MB go in parts of 50 MB)
  python3 worker.py fetch files/x.tar FILE
Set GATEWAY=https://... (address of your Cloudflare Worker). A job is a bash script at jobs/<name>/<order>.sh; its log goes to
results/<name>/<order>.log every minute, the state to results/<name>/status.txt. A job sees WORKER (path of this file) and WORKER_NAME.
"""
import hashlib, json, os, re, secrets, socket, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
GATEWAY = os.environ.get('GATEWAY') or sys.exit('set GATEWAY=https://... (address of the Cloudflare Worker)')
HOME = os.path.expanduser('~/makkah'); os.makedirs(HOME, exist_ok=True)
FTOK, FLAST = f'{HOME}/.gateway_token', f'{HOME}/.last_job'

def token():
    if not os.path.exists(FTOK):
        fd = os.open(FTOK, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, secrets.token_urlsafe(48).encode()); os.close(fd)
    return open(FTOK).read().strip()

def request(method, key, data=None, headers=None, tries=5, limit=600):
    """(code, body, headers). Network errors and 5xx are tried again; 4xx is returned as it is."""
    for i in range(tries):
        r = urllib.request.Request(f'{GATEWAY}/{key}', data=data, method=method, headers={'authorization': 'Bearer ' + token(),
                                   'user-agent': 'makkah-80-worker/1', **(headers or {})})
        try:
            with urllib.request.urlopen(r, timeout=limit) as f: return f.status, f.read(), f.headers
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429: return e.code, e.read(), e.headers
            error = f'HTTP {e.code}'
        except OSError as e: error = str(e)
        time.sleep(min(60, 3 * 2 ** i))
    raise RuntimeError(f'{method} {key.split("?")[0]}: {error}')

def send(path, key, part=50 << 20):
    n = os.path.getsize(path); j = urllib.parse.quote(key)
    with open(path, 'rb') as f:
        if n <= 60 << 20: k, body, _ = request('PUT', j, f.read())
        else:
            k, body, _ = request('POST', j + '?start=1', b'')
            if k != 200: raise RuntimeError(f'{key}: {k} {body[:200]!r}')
            id_ = urllib.parse.quote(body.decode(), safe=''); parts = []
            for no in range(1, 10001):
                d = f.read(part)
                if not d: break
                k, body, _ = request('PUT', f'{j}?id={id_}&part={no}', d)
                if k != 200: raise RuntimeError(f'{key} part {no}: {k} {body[:200]!r}')
                parts.append(json.loads(body))
            k, body, _ = request('POST', f'{j}?finish=1&id={id_}', json.dumps(parts).encode())
    if k != 200 or body.decode() != f'ok {n}': raise RuntimeError(f'{key}: {k} {body[:200]!r}, local size {n}')
    print(f'sent {key} ({n / 1e6:.1f} MB)', flush=True)

def fetch(key, path, part=50 << 20):
    pos, total = 0, None
    with open(path + '.partial', 'wb') as f:
        while total is None or pos < total:
            k, body, h = request('GET', urllib.parse.quote(key), headers={'range': f'bytes={pos}-{pos + part - 1}'})
            if k == 200: total = len(body)
            elif k == 206: total = int(h['content-range'].split('/')[1])
            else: raise RuntimeError(f'{key}: {k} {body[:200]!r}')
            f.write(body); pos += len(body)
    os.replace(path + '.partial', path); print(f'fetched {key} ({total / 1e6:.1f} MB)', flush=True)

def sh(c):
    try: return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception as e: return str(e)

def status(name, s):
    gpu = sh('nvidia-smi --query-gpu=name,utilization.gpu,memory.used --format=csv,noheader')
    t = f'{time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())} UTC\n{s}\nGPU {gpu}\n{sh("free -g | sed -n 2p")}\n{sh("df -h ~ | tail -1")}\n'
    try: request('PUT', f'results/{name}/status.txt', t.encode(), tries=2, limit=30)
    except Exception as e: print('status:', e, flush=True)

def run_jobs(name):
    h = hashlib.sha256(token().encode()).hexdigest(); print(f'worker {name}, code {h[:8]}', flush=True)
    info = sh('nvidia-smi --query-gpu=name --format=csv,noheader') + ' | ' + sh('uptime -p')
    k, body, _ = request('POST', 'register', json.dumps(dict(hash=h, name=name, info=info)).encode(), {'content-type': 'application/json'})
    print(body.decode(), flush=True); idle = 0
    while True:
        last = open(FLAST).read().strip() if os.path.exists(FLAST) else ''
        try: k, body, hd = request('GET', 'job?after=' + urllib.parse.quote(last))
        except RuntimeError as e: print(e, flush=True); time.sleep(60); continue
        if k != 200:
            if k not in (204, 403): print('job:', k, body[:200], flush=True)
            if k == 204 and idle % 15 == 0: status(name, f'waiting for a job (last: {last or "-"})')
            idle += 1; time.sleep(20); continue
        t = hd['x-job']; idle = 0
        if not re.fullmatch(r'[A-Za-z0-9._-]+', t): raise SystemExit(f'odd job name: {t!r}')
        f, log = f'{HOME}/job_{t}', f'{HOME}/job_{t}.log'
        open(f, 'wb').write(body); open(FLAST, 'w').write(t); print('start', t, flush=True); t0 = time.time()
        env = dict(os.environ, WORKER=os.path.abspath(__file__), GATEWAY=GATEWAY, WORKER_NAME=name)
        with open(log, 'wb') as lf: p = subprocess.Popen(['bash', f], stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=HOME)
        while True:
            try: code = p.wait(60)
            except subprocess.TimeoutExpired: code = None
            body = open(log, 'rb').read()[-400000:]
            s = f'{t}: ' + ('running' if code is None else f'DONE code {code}') + f', {time.time() - t0:.0f} s'
            try: request('PUT', f'results/{name}/{t}.log', body or b'(empty)', tries=2, limit=60)
            except Exception as e: print('log:', e, flush=True)
            status(name, s)
            if code is not None: print(s, flush=True); break

if __name__ == '__main__':
    a = sys.argv[1:] or ['run']
    if a[0] == 'run': run_jobs(re.sub(r'[^a-z0-9-]', '-', (a[1] if len(a) > 1 else socket.gethostname()).lower()))
    elif a[0] == 'send': send(a[1], a[2])
    elif a[0] == 'fetch': fetch(a[1], a[2])
    else: raise SystemExit(__doc__)
