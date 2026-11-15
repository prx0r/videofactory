#!/usr/bin/env python3
"""Autonomous audio completion supervisor (idempotent, resumable).

Fixes the 2026-11-14 stall: the old parallel driver gave up on big units after
~3 minutes (GAVEUP groups=369 missing_audio=337). This driver instead:
  - skips any unit already published to R2 (size-verified),
  - renders missing groups (render_chapter is content-hash cache-safe, no
    external wall clock; per-call hangs are handled inside render_chapter),
  - assembles, publishes with byte verify, then deletes the unit work dir,
  - keeps a per-unit disk guard so large paratrishika units always fit,
  - runs multiple passes; exits 0 only when everything is published, else 1
    (systemd Restart=on-failure resumes later).
Single instance via flock. Progress in /tmp/vf_audio_heartbeat.json and
ops/audio/status.json; done marker /tmp/vf_audio_ALL_DONE.

Usage:
  python3 complete.py            # run until done (autonomous)
  python3 complete.py --status   # print status JSON, no work
  python3 complete.py --once     # single pass (no sleeps)
"""
import fcntl
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "core"))
sys.path.insert(0, os.path.join(ROOT, "core", "builders"))
sys.path.insert(0, os.path.join(ROOT, "core", "contract"))

import lane_api as _api  # noqa: E402

RENDER = os.path.join(ROOT, "core", "builders", "render_chapter.py")
ASSEMBLE = os.path.join(ROOT, "core", "builders", "assemble_chapter.py")
TTS = os.path.join(ROOT, "core", "builders", "tts_line.py")
LOG_PATH = "/tmp/vf_audio_supervisor.log"
HB_PATH = "/tmp/vf_audio_heartbeat.json"
DONE_PATH = "/tmp/vf_audio_ALL_DONE"
LOCK_PATH = "/tmp/vf_audio.lock"
STATUS_PATH = os.path.join(ROOT, "ops", "audio", "status.json")

MIN_FREE_GB = 1.5          # floor before trimming stale caches (units fit under ~2G)
MAX_PASSES = 4             # passes over the pending set
PER_UNIT_RETRIES = 3       # resume same unit (cache hot) before moving on
IDLE_SLEEP_S = 120         # wait between passes when a pass made no progress
UNIT_MIN_BYTES = 100_000   # a real chapter mp3 is far larger than this

# Priority order (handover 2026-11-14): nibbana tail, para, tibetan, deathworks,
# then the heavy paratrishika lane last.
QUEUE = [
    ("nibbana", "n10"),
    ("paramarthasara", "p02"), ("paramarthasara", "p03"),
    ("paramarthasara", "p04"), ("paramarthasara", "p05"),
    ("paramarthasara", "p06"), ("paramarthasara", "p07"),
    ("tibetan-dead", "d01"), ("tibetan-dead", "d02"),
    ("tibetan-dead", "d03"), ("tibetan-dead", "d04"),
    ("tibetan-dead", "d05"),
    ("deathworks", "w01"), ("deathworks", "w02"), ("deathworks", "w03"),
    ("deathworks", "w04"), ("deathworks", "w05"),
] + [("paratrishika", "v%02d" % i) for i in range(1, 37)]


def _log(msg):
    line = "%s %s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), msg)
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def _free_gb(path="/"):
    try:
        s = os.statvfs(path)
        return s.f_bavail * s.f_frsize / (1024 ** 3)
    except OSError:
        return 0.0


def _sh(cmd, env=None, timeout=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, env=env,
                           timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT"


def _r2_size(key):
    rc, out = _sh(["rclone", "lsl", "r2:svread-audio/%s" % key], timeout=90)
    if rc != 0:
        return 0
    try:
        return int(out.split()[0])
    except (ValueError, IndexError):
        return 0


def _published(key):
    return _r2_size(key) > 1000


def _publish(mp3, key):
    local = os.path.getsize(mp3)
    rc, out = _sh(["rclone", "copyto", mp3, "r2:svread-audio/%s" % key,
                   "--local-no-check-updated", "--transfers", "1"], timeout=1800)
    if rc != 0:
        _log("  publish FAILED rc=%s %s" % (rc, out[-300:]))
        return False
    remote = _r2_size(key)
    if local == remote:
        return True
    _log("  publish size mismatch local=%s remote=%s" % (local, remote))
    return False


def _env_for(lane, renders):
    cfg = json.load(open(os.path.join(ROOT, "projects", lane, "project.json"),
                         encoding="utf-8"))
    env = dict(os.environ)
    env["VF_PROJECT"] = lane
    env["VF_SERIES"] = cfg.get("series", lane)
    env["VF_REPO"] = os.path.expanduser(cfg.get("repo", "~/tantrasara"))
    env["VF_RENDERS"] = renders
    env["VF_TTS"] = TTS
    env["VF_R2"] = cfg.get("r2", "r2:svread-audio/%s" % lane)
    return env, cfg


def _resolve(lane, unit):
    """Return (storyboard_path, stem, repo, renders)."""
    cfg = json.load(open(os.path.join(ROOT, "projects", lane, "project.json"),
                         encoding="utf-8"))
    repo = os.path.expanduser(cfg.get("repo", "~/tantrasara"))
    renders = os.path.expanduser(cfg.get("renders", "~/vol/%s/renders" % lane))
    mod = _api.load_lane(lane)
    digits = re.sub(r"\D", "", unit).zfill(2)
    cands = []
    for c in dict.fromkeys([unit, digits]):
        cands += mod.paths(repo, c).get("storyboards", [])
    sb = next((c for c in cands if os.path.exists(c)), None)
    if not sb:
        raise FileNotFoundError("unit %s/%s: no storyboard" % (lane, unit))
    base = os.path.basename(sb)
    if base.startswith("storyboard_"):
        base = base[len("storyboard_"):]
    return sb, os.path.splitext(base)[0], repo, renders


def _work_sizes(renders_root, keep):
    """Yield (path, bytes) for _work unit dirs other than keep."""
    base = os.path.join(renders_root, "_work")
    out = []
    for d in glob.glob(os.path.join(base, "*")):
        if os.path.realpath(d) == os.path.realpath(keep):
            continue
        if not os.path.isdir(d):
            continue
        tot = 0
        for r, _, fs in os.walk(d):
            for f in fs:
                try:
                    tot += os.path.getsize(os.path.join(r, f))
                except OSError:
                    pass
        out.append((d, tot))
    return sorted(out, key=lambda x: x[1], reverse=True)


def _disk_guard(keep_workdir):
    """Ensure MIN_FREE_GB free by deleting other lanes' work caches."""
    free = _free_gb("/")
    if free >= MIN_FREE_GB:
        return True
    _log("disk guard: free=%.2fG < %.1fG, cleaning stale work caches" %
         (free, MIN_FREE_GB))
    # sweep any lane's _work dirs except keep_workdir
    targets = []
    for lane_dir in glob.glob(os.path.join(os.path.expanduser("~/vol"), "*", "renders")):
        targets += _work_sizes(lane_dir, keep_workdir)
    for d, sz in targets:
        if _free_gb("/") >= MIN_FREE_GB:
            break
        shutil.rmtree(d, ignore_errors=True)
        _log("  freed %.0fM: %s" % (sz / 1e6, d))
    free = _free_gb("/")
    _log("disk guard: free now %.2fG" % free)
    return free >= MIN_FREE_GB


def _warn_competitors():
    """BARS 36: name any stale detached driver from an earlier session.

    Does not kill (that is an explicit operator action); it logs offenders so
    a competing pool/sentinel is visible instead of silently starving us.
    """
    pats = ("parallel_pool", "disk_sentinel", "overnight_reporter", "MASTER_QUEUE")
    me = str(os.getpid())
    try:
        out = subprocess.run(["ps", "-eo", "pid=,cmd="], capture_output=True,
                             text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return
    hits = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        pid, _, cmd = line.partition(" ")
        if pid == me or "complete.py" in cmd:
            continue
        if any(p in cmd for p in pats):
            hits.append(line[:160])
    if hits:
        _log("WARNING: stale driver(s) from an earlier session (BARS 36):")
        for h in hits[:10]:
            _log("  competitor| " + h)


def _write_hb(state):
    state = dict(state, ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 free_gb=round(_free_gb("/"), 2))
    for path in (HB_PATH, STATUS_PATH):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=1)
        except OSError:
            pass


def _process(lane, unit):
    sb, stem, repo, renders = _resolve(lane, unit)
    key = "%s/%s_audio.mp3" % (lane, stem)
    if _published(key):
        return "already"
    work = os.path.join(renders, "_work", stem)
    _log("START %s/%s (%s) free=%.2fG" % (lane, unit, sb, _free_gb("/")))
    if not _disk_guard(work):
        _log("  SKIP %s/%s: not enough disk" % (lane, unit))
        return "nodisk"
    os.makedirs(work, exist_ok=True)
    env, _ = _env_for(lane, work)
    rc, out = _sh([sys.executable, RENDER, sb], env=env)
    try:  # keep the full render transcript for diagnosis of any failures
        open(os.path.join(work, "render.log"), "w", encoding="utf-8").write(out)
    except OSError:
        pass
    fail = [ln for ln in out.splitlines() if ln.startswith("FAIL")]
    for ln in fail[:8]:
        _log("  render| " + ln[:220])
    mp3 = os.path.join(work, "%s.mp3" % stem)
    rc2, out2 = _sh([sys.executable, ASSEMBLE, sb, mp3], env=env)
    for ln in out2.strip().splitlines()[-4:]:
        _log("  assemble| " + ln)
    if os.path.exists(mp3) and os.path.getsize(mp3) > UNIT_MIN_BYTES:
        if _publish(mp3, key):
            shutil.rmtree(work, ignore_errors=True)
            _log("PUBLISHED %s/%s -> %s" % (lane, unit, key))
            return "published"
        return "publishfail"
    _log("INCOMPLETE %s/%s (render rc=%s assemble rc=%s, cache kept)" %
         (lane, unit, rc, rc2))
    return "incomplete"


def _status():
    out = {"done": os.path.exists(DONE_PATH),
           "heartbeat": None, "pending": []}
    try:
        out["heartbeat"] = json.load(open(HB_PATH, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    for lane, unit in QUEUE:
        try:
            sb, stem, _, _ = _resolve(lane, unit)
        except (OSError, ValueError, FileNotFoundError):
            out["pending"].append({"lane": lane, "unit": unit, "state": "no-storyboard"})
            continue
        key = "%s/%s_audio.mp3" % (lane, stem)
        out["pending"].append({"lane": lane, "unit": unit, "stem": stem,
                               "published": _published(key)})
    return out


def main():
    if "--status" in sys.argv:
        print(json.dumps(_status(), indent=2))
        return 0
    once = "--once" in sys.argv
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]

    lock = open(LOCK_PATH, "a+")
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another audio supervisor is running", flush=True)
        return 0

    if os.path.exists(DONE_PATH) and not only:
        _log("already ALL DONE")
        return 0

    _warn_competitors()

    pending = list(QUEUE)
    if only:
        lane, _, unit = only.partition(":")
        pending = [x for x in pending if x[0] == lane and (not unit or x[1] == unit)]
        if not pending:
            _log("--only %s matched nothing in queue" % only)
            return 2
        once = True
    confirmed = set()   # units verified published this run
    _log("supervisor start: %d units, free=%.2fG" % (len(pending), _free_gb("/")))
    for p in range(MAX_PASSES):
        progressed = False
        for lane, unit in list(pending):
            # Depth-first: exhaust per-unit retries (cache stays hot, only this
            # unit's work dir exists) before moving on. This keeps disk flat and
            # lets transient Fish 429/5xx self-heal instead of shedding the unit.
            for attempt in range(PER_UNIT_RETRIES):
                _write_hb({"state": "running", "lane": lane, "unit": unit,
                           "pass": p, "attempt": attempt, "pending": len(pending)})
                try:
                    state = _process(lane, unit)
                except Exception as e:  # never die on one unit
                    _log("ERROR %s/%s: %s" % (lane, unit, str(e)[:300]))
                    state = "error"
                if state in ("already", "published"):
                    progressed = True
                    confirmed.add((lane, unit))
                    break
                if attempt < PER_UNIT_RETRIES - 1:
                    wait = 10 * (attempt + 1)
                    _log("  retry %s/%s in %ss (%s)" % (lane, unit, wait, state))
                    time.sleep(wait)
            _write_hb({"state": "running", "lane": lane, "unit": unit,
                       "pass": p, "pending": len(pending)})
        # authoritative: anything not confirmed published this run is pending
        pending = [u for u in pending if u not in confirmed]
        if not pending:
            if only:
                _write_hb({"state": "done", "pending": 0})
                _log("UNIT DONE (--only); global queue untouched")
                return 0
            try:
                open(DONE_PATH, "w").write(time.strftime("%FT%TZ", time.gmtime()) + "\n")
            except OSError:
                pass
            _write_hb({"state": "done", "pending": 0})
            _log("QUEUE ALL DONE")
            return 0
        if once:
            break
        if not progressed:
            _log("pass %d: no progress, sleeping %ss" % (p, IDLE_SLEEP_S))
            time.sleep(IDLE_SLEEP_S)

    _write_hb({"state": "blocked", "pending": len(pending),
               "units": ["%s/%s" % (l, u) for l, u in pending]})
    _log("supervisor exiting: %d units unpublished (cache kept); systemd will retry"
         % len(pending))
    return 1


if __name__ == "__main__":
    sys.exit(main())
