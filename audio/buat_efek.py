"""Buat efek suara dengan ElevenLabs ke audio/efek/<id>_<varian>.mp3 (yang sudah ada dilewati).
  python3 audio/buat_efek.py            # hanya hitung perkiraan kredit
  python3 audio/buat_efek.py --ya       # buat; berhenti bila sisa kredit tidak cukup
"""
import json, os, sys, urllib.request
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from efek import EFEK
API, PER_DTK = 'https://api.elevenlabs.io/v1', 40        # kredit per detik (bila durasi ditentukan)

def minta(jalur, data=None):
    r = urllib.request.Request(API + jalur, None if data is None else json.dumps(data).encode(), {'content-type': 'application/json'})
    return urllib.request.urlopen(r, timeout=180).read()

O = os.path.join(D, 'efek'); os.makedirs(O, exist_ok=True)
perlu = [(i, v, *EFEK[i]) for i in EFEK for v in range(EFEK[i][2]) if not os.path.exists(f'{O}/{i}_{v}.mp3')]
s = json.loads(minta('/user/subscription')); sisa = s['character_limit'] - s['character_count']
total = sum(q[3] for q in perlu) * PER_DTK
print(f'{len(perlu)} berkas perlu dibuat, {sum(q[3] for q in perlu):.0f} dtk, perkiraan {total:.0f} kredit; sisa kredit {sisa}')
if '--ya' in sys.argv:
    if total > sisa: sys.exit('Kredit tidak cukup; tidak ada yang dibuat.')
    for i, v, teks, dur, _, loop in perlu:
        b = minta('/sound-generation?output_format=mp3_44100_192', dict(text=teks, duration_seconds=dur, prompt_influence=0.45, loop=loop,
                                                                      model_id='eleven_text_to_sound_v2'))
        open(f'{O}/{i}_{v}.mp3.tmp', 'wb').write(b); os.replace(f'{O}/{i}_{v}.mp3.tmp', f'{O}/{i}_{v}.mp3'); print('jadi', i, v, len(b), flush=True)
