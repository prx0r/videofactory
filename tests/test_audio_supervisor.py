"""Audio completion supervisor invariants (pure; no network, no renders).

Guards the 2026-11-15 stall class:
  - paratrishika stays last in the queue,
  - the queue covers exactly the agreed units,
  - free-space math is gigabytes (never GB compared against an MB literal),
  - the disk_sentinel GB-vs-MB comparison pattern never reappears in-repo.

Checked in by check.py via `unittest discover -s tests`.
"""
import importlib.util
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_complete():
    p = ROOT / "ops" / "audio" / "complete.py"
    spec = importlib.util.spec_from_file_location("vf_audio_complete", str(p))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


C = _load_complete()


class TestAudioQueue(unittest.TestCase):
    def test_paratrishika_last(self):
        lanes = [lane for lane, _ in C.QUEUE]
        self.assertEqual(lanes[-1], "paratrishika")
        first = lanes.index("paratrishika")
        self.assertTrue(all(lane == "paratrishika" for lane in lanes[first:]),
                        "paratrishika must be a contiguous suffix (run last)")

    def test_queue_coverage(self):
        q = set(C.QUEUE)
        self.assertEqual({u for (l, u) in q if l == "nibbana"}, {"n10"})
        self.assertEqual({u for (l, u) in q if l == "paramarthasara"},
                         {"p02", "p03", "p04", "p05", "p06", "p07"})
        self.assertEqual({u for (l, u) in q if l == "tibetan-dead"},
                         {"d01", "d02", "d03", "d04", "d05"})
        self.assertEqual({u for (l, u) in q if l == "deathworks"},
                         {"w01", "w02", "w03", "w04", "w05"})
        self.assertEqual(len([u for (l, u) in q if l == "paratrishika"]), 36)

    def test_free_gb_is_gigabytes(self):
        # statvfs-derived GB. If this ever returns a single-digit number for a
        # multi-GB disk, the disk_sentinel MB/GB unit bug is back.
        v = C._free_gb("/")
        self.assertIsInstance(v, float)
        self.assertGreater(v, 0.0)
        s = os.statvfs("/")
        expect = s.f_bavail * s.f_frsize / (1024 ** 3)
        self.assertAlmostEqual(v, expect, places=2)

    def test_min_free_is_gb_scale(self):
        # Guard threshold is a GB constant; the bug compared to 900/1500 (MB).
        self.assertGreater(C.MIN_FREE_GB, 0.0)
        self.assertLess(C.MIN_FREE_GB, 50.0)

    def test_no_gb_vs_mb_guard_pattern(self):
        # Forbid the exact disk_sentinel bug: dividing df's 1K-block field by
        # 1048576 (=> GB) and comparing to a small MB-ish literal, in a df guard.
        offenders = []
        for base in (ROOT / "ops", ROOT / "core"):
            for f in base.rglob("*"):
                if f.suffix not in (".sh", ".py"):
                    continue
                try:
                    txt = f.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if ("1048576" in txt and "df " in txt
                        and re.search(r"<\s*[0-9]{3,4}\b", txt)):
                    offenders.append(str(f.relative_to(ROOT)))
        self.assertEqual(offenders, [],
                         "GB-vs-MB disk guard pattern reappeared in %s" % offenders)

    def test_retries_configured(self):
        self.assertGreaterEqual(C.PER_UNIT_RETRIES, 1)
        self.assertGreaterEqual(C.MAX_PASSES, 1)


if __name__ == "__main__":
    unittest.main()
