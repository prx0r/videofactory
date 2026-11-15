# ops/audio — canonical audio completion

One driver, one queue. `complete.py` is the **only** supported audio runner.
The `/tmp/parallel_pool.sh`, `/tmp/disk_sentinel.sh`, `/tmp/MASTER_QUEUE*.sh`,
`watchdog.sh` and `overnight_reporter.sh` from earlier sessions are **retired**
and must not be started (see BARS 34–36 and `AUDIO-REGISTRY.md` postmortem).

## Run it

```bash
sudo systemctl start vf-audio.service     # autonomous, Restart=on-failure
systemctl status vf-audio.service
python3 ops/audio/complete.py --status    # board: pending vs published
python3 ops/audio/complete.py --only paratrishika:v07   # one unit
```

MCP (HTTP service): `vf_audio(project, unit)` launches, `vf_audio_status()`
reports. Both are documented in the server docstring.

## What it does (per unit)

`render_chapter` → `assemble_chapter` → `rclone copyto` → byte-verify size →
delete work dir. Idempotent (skips units already on R2), resumable (content-hash
cache), depth-first with `PER_UNIT_RETRIES` before moving on.

Lease order (paratrishika last):

```
nibbana/n10
paramarthasara/p02..p07
tibetan-dead/d01..d05
deathworks/w01..w05
paratrishika/v01..v36          # last
```

## Invariants (regression-tested)

- Free-space math is **GB** (`statvfs`), never GB compared to an MB literal.
  The 2026-11-15 stall came from `/tmp/disk_sentinel.sh` doing
  `int($4/1048576)` (GB) `< 900` (MB) and SIGKILLing a render every 30–60s.
- A resumable unit is **never wall-clock-capped**; it is retried, not shed.
- One driver owns the queue (flock); nothing from a prior session may linger.
- Free-tier Fish is retried with backoff in `core/builders/tts_line.py`
  (429/5xx/timeout), so transient errors do not block a chapter.

`tests/test_audio_supervisor.py` (run by `check.py`) enforces the queue order,
the GB math, and bans the GB-vs-MB pattern in-repo.
