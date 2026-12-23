#!/usr/bin/env python3
"""Your side of the gateway: manage the R2 bucket through the Cloudflare API.
  admin.py list | allow CODE8 | revoke CODE8 | job NAME ORDER.sh SCRIPT | ls PREFIX | get KEY FILE | put FILE KEY | delete KEY
  admin.py link FOLDER/ DAYS     # temporary download link; prints the path /download/<secret>/ (never put it in the repo)
  admin.py close                 # revoke all download links
Needs CF_ACCOUNT_ID and CF_API_TOKEN (or a proxy that adds the token, as for the film); BUCKET if yours is not called makkah-80."""
import json, os, sys, urllib.parse, urllib.request
A = f'https://api.cloudflare.com/client/v4/accounts/{os.environ["CF_ACCOUNT_ID"]}/r2/buckets/{os.environ.get("BUCKET", "makkah-80")}/objects'
def api(method, key='', data=None, q=''):
    r = urllib.request.Request(A + ('/' + urllib.parse.quote(key, safe='') if key else '') + q, data=data, method=method,
                               headers={'content-type': 'application/octet-stream', 'user-agent': 'makkah-80/1', **({'authorization': 'Bearer ' + os.environ['CF_API_TOKEN']} if os.environ.get('CF_API_TOKEN') else {})})
    with urllib.request.urlopen(r, timeout=300) as f: return f.read()
def ls(prefix): return json.loads(api('GET', q='?per_page=1000&prefix=' + urllib.parse.quote(prefix)))['result'] or []
a = sys.argv[1:] or sys.exit(__doc__)
if a[0] == 'list':
    for p in ('_register/', '_allow/'):
        for o in ls(p): print(p, o['key'][len(p):][:8], api('GET', o['key']).decode())
elif a[0] == 'allow':
    c = [o['key'] for o in ls('_register/') if o['key'].startswith('_register/' + a[1])]; assert len(a[1]) >= 8 and len(c) == 1, c
    api('PUT', c[0].replace('_register/', '_allow/'), api('GET', c[0])); api('DELETE', c[0]); print('allowed', a[1])
elif a[0] == 'revoke':
    for o in ls('_allow/' + a[1]): api('DELETE', o['key']); print('revoked', a[1])
elif a[0] == 'job': api('PUT', f'jobs/{a[1]}/{a[2]}', open(a[3], 'rb').read()); print('job', a[1], a[2])
elif a[0] == 'ls':
    for o in ls(a[1] if len(a) > 1 else ''): print(f"{o['size'] / 1e6:9.2f} MB {o['last_modified'][:19]} {o['key']}")
elif a[0] == 'get': d = api('GET', a[1]); open(a[2], 'wb').write(d); print(a[2], len(d))
elif a[0] == 'put': api('PUT', a[2], open(a[1], 'rb').read()); print('ok', a[2])
elif a[0] == 'delete': api('DELETE', a[1]); print('deleted', a[1])
elif a[0] == 'link':
    import datetime, hashlib, secrets
    assert a[1].startswith('results/') and a[1].endswith('/'), 'only a folder below results/'
    r = secrets.token_urlsafe(32); s = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=float(a[2]))
    api('PUT', '_download/' + hashlib.sha256(r.encode()).hexdigest(), json.dumps(dict(folder=a[1], until=s.isoformat(timespec='seconds').replace('+00:00', 'Z'))).encode())
    print(f'/download/{r}/', 'until', s.isoformat(timespec='minutes'))
elif a[0] == 'close':
    for o in ls('_download/'): api('DELETE', o['key']); print('closed', o['key'][10:18])
