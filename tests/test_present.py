import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "saki-nvidia"
summarize = runpy.run_path(str(SKILL / "scripts" / "evidence.py"))["summarize"]
fixture = (SKILL / "examples" / "session.txt").read_text(encoding="utf-8").splitlines()
feature, warm, first, second, background = fixture[1:]


class PresentEvidence(unittest.TestCase):
    def test_counts_exclude_warmup_and_unfocused(self):
        result = summarize(fixture)
        self.assertTrue(result["sr_and_fg_observed"])
        self.assertEqual(result["background_single_present_windows"], 1)
        self.assertEqual(len(result["foreground_segments"]), 1)
        segment = result["foreground_segments"][0]
        self.assertEqual((segment["ticks"], segment["present_count"]), (61, 122))
        self.assertEqual(segment["engine_hz_median"], 30.5)
        self.assertIn("dlss_5_neural_rendering", result["not_evaluated"])

    def test_mode_request_alone_is_insufficient(self):
        for a, b in (("focus=1", "focus=0"), ("FG=17", "FG=0"), ("slHz=60", "slHz=0"),
                     ("presents=2", "presents=1"), ("SR=1", "SR=0"), ("pct=66", "pct=50"),
                     ("frames=60", "frames=59"), ("Tick=91", "Tick=97")):
            with self.subTest(field=a):
                self.assertFalse(summarize([feature, first, second.replace(a, b)])["sr_and_fg_observed"])
        self.assertFalse(summarize([feature, first, second + " uniform=0"])["sr_and_fg_observed"])

    def test_cannot_merge_views_or_runs(self):
        self.assertFalse(summarize([first, second])["sr_and_fg_observed"])
        self.assertFalse(summarize([feature, first, feature, second])["sr_and_fg_observed"])
        same_size = feature.replace("1280x720", "1920x1080")
        self.assertFalse(summarize([same_size, first, second])["sr_and_fg_observed"])
        with self.assertRaises(ValueError):
            summarize([feature, first, first])
        with self.assertRaises(ValueError):
            summarize([feature, second, first])

    def test_malformed_or_poisoned_rows_are_not_forwarded(self):
        for row in ("LogReply: Display: Tick=b", second + " frames=50",
                    second.replace("60.00", "NaN"), second.replace("ticks=30", "ticks=-3")):
            result = summarize(["private file name", feature, first, row, second])
            self.assertEqual(result["invalid_windows"], 1)
            self.assertNotIn("private", json.dumps(result))
            self.assertFalse(result["sr_and_fg_observed"])

    def test_cli_does_not_overwrite_and_marks_synthetic_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "new" / "result.json"
            cmd = [sys.executable, "-B", str(ROOT / "saki.py"), "evidence"]
            sample = [*cmd, "--demo", "--out", str(output), "--require-pair"]
            first_run = subprocess.run(sample, cwd=tmp, capture_output=True)
            self.assertEqual(first_run.returncode, 0, first_run.stderr)
            self.assertEqual(json.loads(output.read_bytes())["input_kind"], "synthetic")
            self.assertNotEqual(subprocess.run(sample, capture_output=True).returncode, 0)
            # Reading a report back as input cannot manufacture engine evidence.
            absent = subprocess.run([*cmd, "--log", str(output), "--require-pair"], capture_output=True)
            self.assertEqual(absent.returncode, 1)
