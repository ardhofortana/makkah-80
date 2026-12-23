# Rendering on a GPU server

The film was rendered on a rented server with one NVIDIA RTX 4090 (24 GB) and Ubuntu 24.04. This folder holds everything that ran there, and a small gateway that lets you control such a server without logging in.

| File | Task |
|---|---|
| `setup.sh` | Installs Blender, Python packages and physika, then tests them |
| `gpu_check.py` | Called by `setup.sh`: makes Cycles use OptiX |
| `still_film.sh` | Final-quality stills at any second of the film |
| `render_film.sh` | The whole film, or a range of frames |
| `upload_segments.py` | Joins finished frames into 2-second segments, called by `render_film.sh` |
| `worker.py`, `gateway/` | Optional: run jobs on the server from anywhere |
| `prepare.sh` | Optional: first job on a new server |
| `cloudrift.py` | Optional: rent and stop servers at [CloudRift](https://www.cloudrift.ai) |

## 1. The server

- Ubuntu 24.04 with the NVIDIA driver installed. 22.04 does not work: physika needs glibc 2.38.
- A virtual machine, not a container.
- 200 to 300 GB of free disk for the final 4K render. Ours had 10 CPU cores and 35 GB of memory.

Rental is billed by the hour ($0.39 for an RTX 4090 in December 2026), so stop the server when you are done.

## 2. Install

Clone the repository into `~/makkah/makkah-80` and run the setup as a normal user with `sudo` rights, not as root. Use `tmux`, so it goes on when your connection drops.

```bash
cd ~/makkah/makkah-80
bash server/setup.sh
```

It installs the latest Blender 5.3 (checksum verified), a Python environment, physika 0.2.1 and two reference repositories, and writes `~/makkah/env.sh`, which the render scripts load. Then it tests all of it. This took 13 minutes. The report is in `~/makkah/setup_report.txt`, the logs in `~/makkah/logs/`. Running it again skips what is already there.

| Variable | Default | Meaning |
|---|---|---|
| `WORK` | `~/makkah` | Working folder |
| `BLENDER_VERSION` | latest 5.3 | For example `5.3.1` |
| `PHYSIKA_VERSION` | `0.2.1` | Version on PyPI |
| `SKIP_TESTS` | `0` | `1`: install only |
| `ALLOW_NO_GPU` | `0` | `1`: run on a machine without a GPU, to try the script |
| `BENCH_W`, `BENCH_SPP`, `LOOK_W`, `LOOK_SPP` | `3840`, `64`, `1920`, `32` | Size and samples of the two render tests |

## 3. Render stills

```bash
TIMES=0.5,28.7,78.5 bash server/still_film.sh
```

This renders 3840 px stills with 256 samples into `~/makkah/still_film/jpg/`. Smaller and faster: `W=1920 SPP=64`.

**The first build takes long.** The simulations are not in the repository, so the first scene build runs them: about 55 minutes for the collapsing houses, 30 for the clothing, 8 for the cloth on the Ka'bah. The results are kept in `cache/bake/` and used again.

The terrain and map come from the branch `arsip-media`. Without that branch they are downloaded again. OpenStreetMap changes, so today's city may then differ a little from the film.

## 4. Render the film

A preview at 1280 px with 64 samples:

```bash
bash server/render_film.sh
```

The final film, 80 seconds in 4K, then the closing orbit:

```bash
export W=3840 SPP=128 VIDEO=0 SEND_TO=- OUT=~/makkah/final
RANGE=1-1921 bash server/render_film.sh
. ~/makkah/env.sh; $BLENDER -b cache/film.blend --python source/extend_ending.py -- --out cache/film85.blend
BLEND=cache/film85.blend RANGE=1922-2041 bash server/render_film.sh
```

`SEND_TO=-` writes the 2-second segments into `OUT`. Join them and add the sound (see `audio/`):

```bash
SEG=~/makkah/final FOLEY=foley.wav OUT=~/makkah/cut bash pipeline/final_cut.sh
```

- **Resume:** run the same command again. Finished frames are skipped, and if Blender stops halfway the script restarts it up to two times by itself.
- **Compositing** (denoise, haze, grade) runs on the CPU while the GPU renders. `NW` sets the number of compositing processes.
- **`NP=2`** starts two render processes on one GPU, because part of every frame is spent on the CPU.
- **Report:** `OUT/report.txt` has times and memory, `OUT/log/` all logs.

## 5. Measured

| What | On one RTX 4090 |
|---|---|
| Setup and tests | 13 minutes |
| Light starter scene, 3840 × 1608, 64 samples | 10.8 s per frame |
| Preview of the film, 1280 px | 5.5 s per frame, 4.6 GB of GPU memory at most |
| First 10 seconds in 4K, with dust | 39 s per frame, 5.1 GB |
| Final film in 4K, 128 samples | about 24 s per finished frame, under 14 hours in total |

Tested with Ubuntu 24.04.1, driver 580.159.03, Blender 5.3.1 and Python 3.12.3. More numbers are in [docs/PRODUCTION.md](../docs/PRODUCTION.md).

## Optional: jobs without logging in

Neither side needs to reach the other directly. Both talk to a private storage bucket (Cloudflare R2):

```
you  -- admin.py -->  R2 bucket  <-- gateway/worker.js <--  worker.py on the server
```

`worker.py` makes its own random token and registers only the hash of it. The gateway stays locked for that server until you allow it. After that the server can read its jobs and files, and write only results.

| Key in the bucket | Contents | The server may |
|---|---|---|
| `jobs/<name>/<order>.sh` | Bash scripts, run in alphabetical order | read its own |
| `files/` | Files for the server | read |
| `files/bake/` | Simulation results, to use on the next server | read, write |
| `results/` | Logs every minute, status, images, segments | write |

### Deploy it with your own account

1. In Cloudflare, create an R2 bucket called `makkah-80`, and an API token that may edit R2 storage.
2. Deploy `gateway/worker.js` as a Worker with an R2 binding named `BUCKET`. With Wrangler, put this in `gateway/wrangler.toml` and run `npx wrangler deploy` in that folder:

   ```toml
   name = "makkah-gateway"
   main = "worker.js"
   compatibility_date = "2026-12-01"

   [[r2_buckets]]
   binding = "BUCKET"
   bucket_name = "makkah-80"
   ```

   We deployed ours through the Cloudflare API, so this Wrangler file is not tested.
3. On the server, start the worker. It prints a code of 8 characters:

   ```bash
   GATEWAY=https://your-worker-address python3 server/worker.py run gpu-1
   ```
4. On your own computer, check that the code is the same, allow it, and send jobs:

   ```bash
   export CF_ACCOUNT_ID=... CF_API_TOKEN=...
   python3 server/gateway/admin.py list
   python3 server/gateway/admin.py allow CODE
   python3 server/gateway/admin.py job gpu-1 01.sh my_job.sh
   python3 server/gateway/admin.py ls results/
   ```

A job is a normal script, for example `cd ~/makkah/makkah-80 && TIMES=10,40 bash server/still_film.sh`. Inside a job, `$WORKER` is the path of `worker.py` (to send and fetch files) and `$WORKER_NAME` the name of the server. With `SEND_TO=results/final`, `render_film.sh` uploads each segment as soon as it is ready, so a stopped server loses at most a few seconds of film.

`prepare.sh` is meant as the first job on a new server. It runs `setup.sh` and fetches simulation results from `files/bake/` in your bucket. If they are not there, it says so, and the scene build simulates them.

`admin.py link results/final/ 2` makes a download link that works for two days, `admin.py close` ends all links, and `admin.py revoke CODE` locks a server out. Keep the address of your Worker, the links and the tokens out of the repository.

### Rent a server from the command line

`cloudrift.py` uses the CloudRift API with your own key in `CLOUDRIFT_API_KEY`. Renting costs money until you stop the server.

```bash
python3 server/cloudrift.py options
GATEWAY=https://your-worker-address python3 server/cloudrift.py rent TYPE gpu-1          # only shows the price
GATEWAY=https://your-worker-address python3 server/cloudrift.py rent TYPE gpu-1 --yes    # rents it
python3 server/cloudrift.py list
python3 server/cloudrift.py stop ID                                                      # deletes the server and its files
```

A new server clones the repository, starts `worker.py` by itself and then waits until you allow its code.
