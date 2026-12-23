"""Buat efek suara dengan ElevenLabs ke audio/sounds/<id>_<varian>.mp3 (yang sudah ada dilewati).
  python3 audio/generate_effects.py            # hanya hitung perkiraan kredit
  python3 audio/generate_effects.py --ya       # buat (N=4 sekaligus); berhenti bila kredit tidak cukup atau habis
  python3 audio/generate_effects.py --ya --contoh  # versi 0 saja tiap bunyi yang belum ada
  python3 audio/generate_effects.py --ya --satu  # satu berkas terpendek saja
"""
import json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from effects import EFEK
FORMAT = os.environ.get('FORMAT', 'mp3_44100_192')
API, PER_DTK = 'https://api.elevenlabs.io/v1', 10        # kredit per detik, diukur 22 Des 2026 (header Character-Cost)

def minta(jalur, data=None):
    r = urllib.request.Request(API + jalur, None if data is None else json.dumps(data).encode(), {'content-type': 'application/json'})
    return urllib.request.urlopen(r, timeout=180).read()

O = os.path.join(D, 'sounds'); os.makedirs(O, exist_ok=True)
perlu = [(i, v, *EFEK[i]) for i in EFEK for v in range(EFEK[i][2]) if not os.path.exists(f'{O}/{i}_{v}.mp3')]
total = sum(q[3] for q in perlu) * PER_DTK
try:
    s = json.loads(minta('/user/subscription')); sisa = s['character_limit'] - s['character_count']
except urllib.error.HTTPError as e:                       # key tanpa izin User (Read): tetap jalan, berhenti bila kredit habis
    if b'user_read' not in e.read(): raise
    sisa = None
print(f'{len(perlu)} berkas perlu dibuat, {sum(q[3] for q in perlu):.0f} dtk, perkiraan {total:.0f} kredit; sisa kredit {"tidak terbaca" if sisa is None else sisa}')

habis = []
def buat(q):
    i, v, teks, dur, _, loop = q
    if habis: return
    for ulang in range(8):
        try:
            b = minta('/sound-generation?output_format=' + FORMAT, dict(text=teks, duration_seconds=dur, prompt_influence=0.45, loop=loop, model_id='eleven_text_to_sound_v2')); break
        except urllib.error.HTTPError as e:
            pesan = e.read()[:300].decode(errors='replace')
            if e.code not in (429, 500, 502, 503) or ulang == 7: habis.append(f'{i}_{v}: {e.code} {pesan}'); return
            time.sleep(3 + 3 * ulang)
        except OSError:
            if ulang == 7: habis.append(f'{i}_{v}: jaringan'); return
            time.sleep(3)
    open(f'{O}/{i}_{v}.mp3.tmp', 'wb').write(b); os.replace(f'{O}/{i}_{v}.mp3.tmp', f'{O}/{i}_{v}.mp3'); print('jadi', i, v, len(b), flush=True)

if '--ya' in sys.argv:
    if sisa is not None and total > sisa: sys.exit('Kredit tidak cukup; tidak ada yang dibuat.')
    if '--contoh' in sys.argv: perlu = [q for q in perlu if q[1] == 0]                # satu versi tiap bunyi baru, untuk dicek dulu
    if '--satu' in sys.argv: perlu = [min(perlu, key=lambda q: q[3])]          # uji izin dan mutu dengan satu berkas terpendek
    with ThreadPoolExecutor(int(os.environ.get('N', 4))) as ex: list(ex.map(buat, perlu))
    if habis: sys.exit('berhenti: ' + habis[0])
