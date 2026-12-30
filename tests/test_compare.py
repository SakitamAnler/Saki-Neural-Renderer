from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import compare as cmp


def evidence(count=4, timebase=1000, step=40):
    prefix = "[Parsed_showinfo_0 @ 000001] "
    yield prefix + f"config in time_base: 1/{timebase}, frame_rate: 25/1"
    for n in range(count):
        yield (prefix + f"n: {n} pts: {n*step}  pts_time:{n/25} duration: {step} duration_time:0.04 "
               "fmt:yuv420p cl:left sar:1/1 s:896x392 i:P iskey:0 type:P")
        yield prefix + "color_range:tv color_space:bt709 color_primaries:bt709 color_trc:bt709"


class Compare(unittest.TestCase):
    def test_require_equal_cfr_but_allow_equivalent_timebases(self):
        a = cmp.parse_log(evidence())
        b = cmp.parse_log(evidence(timebase=25000, step=1000))
        cmp.agree(a, b)
        self.assertEqual(a.frames, 4)
        self.assertEqual(a.rate, "25")
        for bad in (replace(a, frames=3), replace(a, rate="24"), replace(a, height=240)):
            with self.assertRaises(ValueError):
                cmp.agree(bad, b)

    def test_reject_discontinuities_restarts_and_colour_drift(self):
        text = "\n".join(evidence())
        changes = [
            ("pts: 40 ", "pts: 41 "),
            ("duration: 40 ", "duration: 31 "),
            ("pts: 0 ", "pts: -20 "),
            ("n: 2 ", "n: 1 "),
            ("color_trc:bt709", "color_trc:smpte2084"),
            ("color_range:tv", "color_range:pc"),
            ("1/1000", "1/0"),
            ("896x392", "894x392"),
            ("fmt:yuv420p ", "fmt:yuv420p10le "),
            ("sar:1/1", "sar:2/1"),
            (" i:P", " i:T"),
        ]
        for old, new in changes:
            with self.subTest(tag=new):
                self.assertIn(old, text)
                with self.assertRaises(ValueError):
                    cmp.parse_log(text.replace(old, new, 1).splitlines())
        with self.assertRaises(ValueError):
            cmp.parse_log(list(evidence()) * 2)
        with self.assertRaises(ValueError):
            cmp.parse_log(list(evidence())[:-1])
        with self.assertRaises(ValueError):
            cmp.parse_log([*evidence(), "displaymatrix: rotation of 90 degrees"])

    def test_cut_syntax(self):
        self.assertEqual(cmp.cuts_list("1,20", 20), [1, 20])
        for value in ("0,4", "2,6", "1,1", "1,21", "1,5,2", "1,", "1;-3"):
            with self.assertRaises(ValueError):
                cmp.cuts_list(value, 20)

    def test_identical_frames_static_tint_and_flash(self):
        def pt(a, b):
            return [a*257], [b*257]
        quiet = pt(120, 120)
        tinted = pt(120, 140)
        self.assertEqual(cmp.score(quiet, quiet, quiet)["added"], 0)
        sun = cmp.score(tinted, tinted, tinted)
        self.assertEqual(sun["added"], 0)
        self.assertEqual(sun["strength"], 20)
        flash = cmp.score(quiet, tinted, quiet)
        self.assertEqual(flash["added"], 20)
        self.assertEqual(flash["candidate"], 20)
        shared = cmp.score(quiet, pt(123, 123), quiet)
        self.assertEqual(shared["base"], 3)
        self.assertEqual(shared["added"], 0)
        for changing in [pt(124, 120), pt(50, 120), pt(250, 250)]:
            self.assertEqual(cmp.score(quiet, changing, quiet), {"points": 0})
        self.assertEqual(cmp.score(pt(0, 0), pt(0, 0), pt(0, 0)), {"points": 0})

    def test_no_history_across_cuts_or_missing_data(self):
        with TemporaryDirectory() as t:
            a = Path(t)/"base"
            b = Path(t)/"candidate"
            a.write_bytes(bytes([120, 120])*cmp.WIDTH*6)
            b.write_bytes(bytes([110, 110])*cmp.WIDTH*3 + bytes([170, 170])*cmp.WIDTH*3)
            self.assertGreater(cmp.inspect_frames(a, b, 6, [1])["total"]["added"], 0)
            shot = cmp.inspect_frames(a, b, 6, [1, 4])
            self.assertEqual(shot["total"]["validFrames"], 2)
            self.assertEqual(shot["total"]["added"], 0)
            self.assertNotIn("peak", shot["total"])
            self.assertTrue(all("peak" not in item for item in shot["shots"]))
            self.assertIn(cmp.inspect_frames(a, b, 6, [1])["total"]["peak"], [3, 4])
            empty = cmp.inspect_frames(a, b, 6, [1, 3, 5])
            self.assertEqual(empty["total"], {"validFrames": 0, "points": 0})
            b.write_bytes(b.read_bytes()[:-2])
            with self.assertRaises(ValueError):
                cmp.inspect_frames(a, b, 6, [1])
