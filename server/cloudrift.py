#!/usr/bin/env python3
"""Rent and stop GPU VMs at CloudRift through its API. This costs money: rent bills by the hour until you stop the VM.
  cloudrift.py balance                        # account balance and running cost
  cloudrift.py list                           # VMs that are on
  cloudrift.py options                        # available RTX 4090/5090 types
  cloudrift.py rent TYPE NAME [--yes]         # rent 1 VM; cloud-init installs worker.py, which registers at GATEWAY. Without --yes: only check
  cloudrift.py reboot ID                      # hard reboot: the running job stops, files stay, the worker goes on with the next job
  cloudrift.py stop ID                        # terminate the VM (all its files are lost)
API key: CLOUDRIFT_API_KEY, or a proxy that adds it (as for the film); it is never stored here.
GATEWAY=https://... (address of your Cloudflare Worker) is required for rent; REPO=https://... to let the VM clone your own fork.
A new VM shows up in `gateway/admin.py list` and must be allowed by its code."""
import json, os, sys, time, urllib.error, urllib.request
def api(path, data, v='2026-10-12'):
    r = urllib.request.Request('https://api.cloudrift.ai/api/v1/' + path, data=json.dumps({'version': v, 'data': data}).encode(),
                               headers={'content-type': 'application/json', 'user-agent': 'makkah-80/1', **({'x-api-key': os.environ['CLOUDRIFT_API_KEY']} if os.environ.get('CLOUDRIFT_API_KEY') else {})})
    try:
        with urllib.request.urlopen(r, timeout=60) as f: return json.loads(f.read() or b'{}').get('data')
    except urllib.error.HTTPError as e:
        b = e.read()[:400].decode(errors='replace')
        if 'unsupported version' in b and v != '~upcoming': return api(path, data, '~upcoming')    # the API version differs per path
        sys.exit(f'{path}: {e.code} {b}')
def running():
    st = ['Initializing', 'Active', 'Deactivating']
    return api('instances/list', {'selector': {'ByStatus': {'statuses': st}}}, '~upcoming')['instances']
def types():
    out = {}
    for t in api('instance-types/list', {'selector': {'ByServiceAndLocation': {'services': ['vm']}}})['instance_types']:
        for v in t['variants']: out[v['name']] = dict(v, gpu=t['brand_short'])
    return out
def image():
    for g in api('recipes/list', {})['groups']:
        for r in g['recipes']:
            vm = (r.get('details') or {}).get('VirtualMachine')
            if vm and r['name'].startswith('Ubuntu 24.04') and 'nvidia-driver' in (r.get('tags') or []) and 'CUDA 13' in r['name']: return vm['image_url']
    sys.exit('no Ubuntu 24.04 image with an NVIDIA driver found')
# Run by cloud-init as root; the work itself belongs to riftuser (CloudRift's default user), so everything is in its ~/makkah.
INIT = r'''U=riftuser; id $U >/dev/null 2>&1 || U=$(getent passwd 1000 | cut -d: -f1); H=$(getent passwd $U | cut -d: -f6)
cat > /usr/local/bin/makkah-worker <<'SCRIPT'
#!/bin/bash
mkdir -p ~/makkah; cd ~/makkah
until [ -d makkah-80/.git ]; do git clone -q --single-branch @REPO@ makkah-80 || sleep 20; done
while :; do python3 makkah-80/server/worker.py run @NAME@; sleep 30; done
SCRIPT
chmod 755 /usr/local/bin/makkah-worker
printf '[Unit]\nAfter=network-online.target\nWants=network-online.target\n[Service]\nUser=%s\nEnvironment=GATEWAY=@GATEWAY@\nExecStart=/usr/local/bin/makkah-worker\nRestart=always\n[Install]\nWantedBy=multi-user.target\n' "$U" > /etc/systemd/system/makkah-worker.service
systemctl daemon-reload && systemctl enable --now makkah-worker'''
a = sys.argv[1:] or ['']
if a[0] == 'balance': d = api('account/info', {}); print({k: d[k] for k in ('balance', 'pending', 'current_cost_per_hour')})
elif a[0] == 'list':
    for i in running(): print(i['id'], i['instance_name'], i['status'], i['created_at'][:19], [m.get('state') for m in i['virtual_machines']])
elif a[0] == 'options':
    for n, v in types().items():
        if v.get('available_nodes') and v['gpu'] in ('RTX 4090', 'RTX 5090'): print(n, f"{v['gpu_count']} GPU", f"{v['cpu_count']} CPU", f"${v['cost_per_hour'] / 100:.2f}/hour", v['available_nodes_per_dc'])
elif a[0] == 'rent':
    v = types().get(a[1]) or sys.exit('unknown type'); dc = max(v['available_nodes_per_dc'], key=v['available_nodes_per_dc'].get)
    ip = (v['ip_availability_per_dc'].get(dc) or {}).get('public_ips', False)
    cmd = INIT.replace('@NAME@', a[2]).replace('@GATEWAY@', os.environ['GATEWAY']).replace('@REPO@', os.environ.get('REPO', 'https://github.com/ardhofortana/makkah-80'))
    keys = [k['public_key'] for k in api('ssh-keys/list', {})['keys']]     # the keys of the account, so its owner can still log in
    print(f"{a[1]} in {dc}: ${v['cost_per_hour'] / 100:.2f}/hour, {len(keys)} SSH keys, public IP {ip}")
    if '--yes' in a:
        d = api('instances/rent', {'config': {'VirtualMachine': {'cloudinit_commands': cmd, 'image_url': image(), 'ssh_key': {'PublicKeys': keys}}},
                                   'selector': {'ByInstanceTypeAndLocation': {'datacenters': [dc], 'instance_type': a[1]}}, 'with_public_ip': ip})
        print('id', d['instance_ids'])
    else: print('image', image().rsplit('/', 1)[1]); print('not rented (add --yes)')
elif a[0] == 'reboot':
    if a[1] not in [i['id'] for i in running()]: sys.exit('no running VM with that id')
    print(api('instances/reset', {'selector': {'ById': [a[1]]}}, '~upcoming'))
elif a[0] == 'stop':
    if a[1] not in [i['id'] for i in running()]: sys.exit('no running VM with that id')
    print('stopped', [t.get('id', t) if isinstance(t, dict) else t for t in api('instances/terminate', {'selector': {'ById': [a[1]]}})['terminated']])
    for _ in range(12):
        time.sleep(5); left = [i['status'] for i in running() if i['id'] == a[1]]
        if not left or left == ['Deactivating']: print('confirmed:', left or 'no longer in the list'); break
    else: sys.exit(f'NOT STOPPED: status {left}; try again or stop it in the dashboard')
else: sys.exit(__doc__)
