"""Run the compiled CPU pass on small deterministic pixel streams. No production footage."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools import stabilize

TEST_W, TEST_H = 74, 66
PIXELS = TEST_W * TEST_H
EXE = os.environ.get("SAKI_TEMPORAL")
FF = os.environ.get("SAKI_TEST_FFMPEG")


def pair(control, changed):
    row = bytes([control]*3+[255])*TEST_W + bytes([changed]*3+[255])*TEST_W
    return row*TEST_H


def process(data, count, cuts="1", strength=100, mode=1):
    return subprocess.run([EXE, str(TEST_W), str(TEST_H), str(count), cuts, str(strength), str(mode)],
                          input=data, capture_output=True, env=dict(os.environ, OMP_NUM_THREADS="2"))


class InputChecks(unittest.TestCase):
    def test_no_duplicate_paths_or_inputs_and_limit_strength(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)/"a.mp4"
            base.write_bytes(b"content")
            opts = argparse.Namespace(base=base, candidate=base, amount=100,
                                      processor=base, ffmpeg=base)
            with self.assertRaisesRegex(ValueError, "同一文件"):
                stabilize.run(opts)
            opts.candidate = Path(d)/"b.mp4"
            shutil.copyfile(base, opts.candidate)
            with self.assertRaisesRegex(ValueError, "字节相同"):
                stabilize.run(opts)
            opts.amount = 101
            with self.assertRaisesRegex(ValueError, "处理强度"):
                stabilize.run(opts)


@unittest.skipUnless(EXE, "Set SAKI_TEMPORAL to a compiled CPU reference executable")
class Temporal(unittest.TestCase):
    def test_constant_tint_and_amount(self):
        data = pair(80, 140)*5
        for mode in (0, 1):
            for amount in (50, 100):
                out = process(data, 5, strength=amount, mode=mode)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(out.stdout, bytes([80+60*amount//100]*3+[255])*(5*PIXELS))

    def test_fast_source_motion_and_edge_values_unchanged_when_delta_zero(self):
        frames = [0, 110, 220, 20, 255, 120]
        data = b"".join(pair(i, i) for i in frames)
        out = process(data, 6)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout, b"".join(bytes([i]*3+[255])*PIXELS for i in frames))

    def test_history_cannot_cross_cuts(self):
        # Small jumps distinguish an explicit history barrier from a confidence cutoff.
        values = [93, 93, 98, 100, 100, 100]
        data = b"".join(pair(90, i) for i in values)
        clean = process(data, 6, "1,3,4")
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertEqual(clean.stdout, process(data, 6, mode=0).stdout)
        self.assertNotEqual(clean.stdout, process(data, 6).stdout)

    def test_common_alternation_attenuated_and_single_frame_not_fabricated(self):
        data = (pair(100, 103)+pair(100, 111))*5
        out = process(data, 10)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(len(out.stdout), PIXELS*4*10)
        sample = out.stdout[4*(10*TEST_W+10)::PIXELS*4][2:-2]
        self.assertLess(max(sample)-min(sample), 3)
        singleton = pair(10, 240)
        self.assertEqual(process(singleton, 1).stdout, bytes([240]*3+[255])*PIXELS)

    def test_bad_input_fails_loudly(self):
        for raw, count, cuts in [(pair(5, 6)[:-1], 1, "1"), (pair(5, 7)*2, 1, "1"),
                                 (b"", 1, "2"), (pair(20, 21), 1, "1,1")]:
            self.assertNotEqual(process(raw, count, cuts).returncode, 0)

    @unittest.skipUnless(FF, "Set SAKI_TEST_FFMPEG for an actual encode / decode")
    def test_video_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            paths = []
            for i, color in enumerate(("gray", "silver")):
                dest = folder / f"source{i}.mp4"
                subprocess.run([FF, "-loglevel", "error", "-nostdin", "-f", "lavfi", "-i",
                                f"color={color}:size=128x96:rate=24:duration=0.25",
                                "-vf", "format=yuv420p,setparams=range=tv:color_primaries=bt709:"
                                       "color_trc=bt709:colorspace=bt709",
                                "-c:v", "libx264", str(dest)], check=True)
                paths.append(dest)
            clip = stabilize.compare.decode(FF, paths[0], folder/"input.log")
            opts = argparse.Namespace(ffmpeg=FF, processor=EXE, amount=100, control=False)
            final = stabilize.process(opts, paths, folder, clip, [1, 3])
            self.assertGreater(final.stat().st_size, 0)
            self.assertEqual(clip.frames, 6)
