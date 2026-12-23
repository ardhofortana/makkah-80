#!/usr/bin/env python3
"""Sewa dan matikan VM GPU CloudRift dari sesi cloud (API key disuntikkan proxy sesi; tidak ada kunci di sini).
  cloudrift.py saldo                          # saldo akun dan biaya berjalan
  cloudrift.py daftar                         # VM yang menyala
  cloudrift.py pilihan                        # RTX 4090/5090 yang tersedia
  cloudrift.py sewa TIPE NAMA [--ya]          # sewa 1 VM; cloud-init memasang worker.py yang mendaftar ke PINTU. Tanpa --ya: hanya cek
  cloudrift.py ulang ID                       # reboot keras: tugas yang sedang jalan berhenti, berkas tetap, pekerja lanjut ke tugas berikutnya
  cloudrift.py matikan ID                     # hentikan VM (semua berkasnya hilang)
PINTU=https://... (alamat Worker) wajib untuk sewa. VM baru muncul di `gateway/admin.py daftar` dan harus diizinkan dengan kodenya."""
import json, os, sys, time, urllib.error, urllib.request
def api(jalur, data, v='2026-10-12'):
    r = urllib.request.Request('https://api.cloudrift.ai/api/v1/' + jalur, data=json.dumps({'version': v, 'data': data}).encode(),
                               headers={'content-type': 'application/json', 'user-agent': 'makkah-80/1'})
    try:
        with urllib.request.urlopen(r, timeout=60) as f: return json.loads(f.read() or b'{}').get('data')
    except urllib.error.HTTPError as e:
        b = e.read()[:400].decode(errors='replace')
        if 'unsupported version' in b and v != '~upcoming': return api(jalur, data, '~upcoming')    # versi API berbeda per jalur
        sys.exit(f'{jalur}: {e.code} {b}')
def menyala():
    st = ['Initializing', 'Active', 'Deactivating']
    return api('instances/list', {'selector': {'ByStatus': {'statuses': st}}}, '~upcoming')['instances']
def tipe():
    out = {}
    for t in api('instance-types/list', {'selector': {'ByServiceAndLocation': {'services': ['vm']}}})['instance_types']:
        for v in t['variants']: out[v['name']] = dict(v, gpu=t['brand_short'])
    return out
def citra():
    for g in api('recipes/list', {})['groups']:
        for r in g['recipes']:
            vm = (r.get('details') or {}).get('VirtualMachine')
            if vm and r['name'].startswith('Ubuntu 24.04') and 'nvidia-driver' in (r.get('tags') or []) and 'CUDA 13' in r['name']: return vm['image_url']
    sys.exit('citra Ubuntu 24.04 + driver NVIDIA tidak ditemukan')
# Dijalankan cloud-init sebagai root; pekerjaannya milik riftuser supaya jalur ~/makkah sama dengan server/README.md.
AWAL = r'''U=riftuser; id $U >/dev/null 2>&1 || U=$(getent passwd 1000 | cut -d: -f1); H=$(getent passwd $U | cut -d: -f6)
cat > /usr/local/bin/makkah-pekerja <<'SKRIP'
#!/bin/bash
mkdir -p ~/makkah; cd ~/makkah
until [ -d makkah-80/.git ]; do git clone -q --single-branch https://github.com/ardhofortana/makkah-80 || sleep 20; done
while :; do python3 makkah-80/server/worker.py jalan @NAMA@; sleep 30; done
SKRIP
chmod 755 /usr/local/bin/makkah-pekerja
printf '[Unit]\nAfter=network-online.target\nWants=network-online.target\n[Service]\nUser=%s\nEnvironment=PINTU=@PINTU@\nExecStart=/usr/local/bin/makkah-pekerja\nRestart=always\n[Install]\nWantedBy=multi-user.target\n' "$U" > /etc/systemd/system/makkah-pekerja.service
systemctl daemon-reload && systemctl enable --now makkah-pekerja'''
a = sys.argv[1:] or ['']
if a[0] == 'saldo': d = api('account/info', {}); print({k: d[k] for k in ('balance', 'pending', 'current_cost_per_hour')})
elif a[0] == 'daftar':
    for i in menyala(): print(i['id'], i['instance_name'], i['status'], i['created_at'][:19], [m.get('state') for m in i['virtual_machines']])
elif a[0] == 'pilihan':
    for n, v in tipe().items():
        if v.get('available_nodes') and v['gpu'] in ('RTX 4090', 'RTX 5090'): print(n, f"{v['gpu_count']} GPU", f"{v['cpu_count']} CPU", f"${v['cost_per_hour'] / 100:.2f}/jam", v['available_nodes_per_dc'])
elif a[0] == 'sewa':
    v = tipe().get(a[1]) or sys.exit('tipe tidak dikenal'); dc = max(v['available_nodes_per_dc'], key=v['available_nodes_per_dc'].get)
    ip = (v['ip_availability_per_dc'].get(dc) or {}).get('public_ips', False)
    cmd = AWAL.replace('@NAMA@', a[2]).replace('@PINTU@', os.environ['PINTU'])
    kunci = [k['public_key'] for k in api('ssh-keys/list', {})['keys']]     # kunci pemilik akun, supaya ia tetap bisa masuk
    print(f"{a[1]} di {dc}: ${v['cost_per_hour'] / 100:.2f}/jam, {len(kunci)} kunci SSH, IP publik {ip}")
    if '--ya' in a:
        d = api('instances/rent', {'config': {'VirtualMachine': {'cloudinit_commands': cmd, 'image_url': citra(), 'ssh_key': {'PublicKeys': kunci}}},
                                   'selector': {'ByInstanceTypeAndLocation': {'datacenters': [dc], 'instance_type': a[1]}}, 'with_public_ip': ip})
        print('id', d['instance_ids'])
    else: print('citra', citra().rsplit('/', 1)[1]); print('belum disewa (tambahkan --ya)')
elif a[0] == 'ulang':
    if a[1] not in [i['id'] for i in menyala()]: sys.exit('tidak ada VM menyala dengan id itu')
    print(api('instances/reset', {'selector': {'ById': [a[1]]}}, '~upcoming'))
elif a[0] == 'matikan':
    if a[1] not in [i['id'] for i in menyala()]: sys.exit('tidak ada VM menyala dengan id itu')
    print('dimatikan', [t.get('id', t) if isinstance(t, dict) else t for t in api('instances/terminate', {'selector': {'ById': [a[1]]}})['terminated']])
    for _ in range(12):
        time.sleep(5); sisa = [i['status'] for i in menyala() if i['id'] == a[1]]
        if not sisa or sisa == ['Deactivating']: print('terkonfirmasi:', sisa or 'tidak ada di daftar'); break
    else: sys.exit(f'BELUM MATI: status {sisa}; coba lagi atau matikan di dashboard')
else: sys.exit(__doc__)
