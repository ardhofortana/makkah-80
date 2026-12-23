"""Generate the sound effects with ElevenLabs into audio/sounds/<id>_<take>.mp3 (existing files are skipped).
  python3 audio/generate_effects.py                 # only estimate the credits
  python3 audio/generate_effects.py --yes           # generate (N=4 at a time); stops when there are not enough credits or they run out
  python3 audio/generate_effects.py --yes --sample  # only take 0 of every missing sound
  python3 audio/generate_effects.py --yes --one     # only the one shortest file
API key: ELEVENLABS_API_KEY, or a proxy that adds it (as for the film); it is never stored here.
"""
import json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from effects import EFFECTS
FORMAT = os.environ.get('FORMAT', 'mp3_44100_192')
API, PER_SECOND = 'https://api.elevenlabs.io/v1', 10        # credits per second, measured 22 Dec 2026 (header Character-Cost)

def call(path, data=None):
    r = urllib.request.Request(API + path, None if data is None else json.dumps(data).encode(), {'content-type': 'application/json', **({'xi-api-key': os.environ['ELEVENLABS_API_KEY']} if os.environ.get('ELEVENLABS_API_KEY') else {})})
    return urllib.request.urlopen(r, timeout=180).read()

O = os.path.join(D, 'sounds'); os.makedirs(O, exist_ok=True)
todo = [(i, v, *EFFECTS[i]) for i in EFFECTS for v in range(EFFECTS[i][2]) if not os.path.exists(f'{O}/{i}_{v}.mp3')]
total = sum(q[3] for q in todo) * PER_SECOND
try:
    s = json.loads(call('/user/subscription')); left = s['character_limit'] - s['character_count']
except urllib.error.HTTPError as e:                       # key without the User (Read) permission: carry on, stop when the credits run out
    if b'user_read' not in e.read(): raise
    left = None
print(f'{len(todo)} files to generate, {sum(q[3] for q in todo):.0f} s, estimate {total:.0f} credits; credits left {"not readable" if left is None else left}')

stopped = []
def make(q):
    i, v, text, dur, _, loop = q
    if stopped: return
    for attempt in range(8):
        try:
            b = call('/sound-generation?output_format=' + FORMAT, dict(text=text, duration_seconds=dur, prompt_influence=0.45, loop=loop, model_id='eleven_text_to_sound_v2')); break
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode(errors='replace')
            if e.code not in (429, 500, 502, 503) or attempt == 7: stopped.append(f'{i}_{v}: {e.code} {msg}'); return
            time.sleep(3 + 3 * attempt)
        except OSError:
            if attempt == 7: stopped.append(f'{i}_{v}: network'); return
            time.sleep(3)
    open(f'{O}/{i}_{v}.mp3.tmp', 'wb').write(b); os.replace(f'{O}/{i}_{v}.mp3.tmp', f'{O}/{i}_{v}.mp3'); print('done', i, v, len(b), flush=True)

if '--yes' in sys.argv:
    if left is not None and total > left: sys.exit('Not enough credits; nothing was generated.')
    if '--sample' in sys.argv: todo = [q for q in todo if q[1] == 0]                # one take of every new sound, to check first
    if '--one' in sys.argv: todo = [min(todo, key=lambda q: q[3])]          # test the permission and quality with one shortest file
    with ThreadPoolExecutor(int(os.environ.get('N', 4))) as ex: list(ex.map(make, todo))
    if stopped: sys.exit('stopped: ' + stopped[0])
