"""Exercise review, replay and bad-take isolation with a deterministic stand-in."""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import film

ROOT = Path(__file__).resolve().parents[1]
CAMERA = 'A </script><img src=x> "银"'
SUMMARY = """SAKI_BEGIN_{label}
| Path tracing on: example (OptiX) [test]
| Denoiser:
|    Use: True
| Hardware Ray-Tracing: On
| Denoising on: example (OptiX) [test]
| Type: OptiX
| Denoiser   0.01   0.01
| Rendered 8 samples in 0.25 seconds
| Total render time: 0.28
SAKI_END_{label}
"""


class FilmTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "tools").mkdir()
        shutil.copy(ROOT / "tools/film-review.html", self.root / "tools")
        self.engine = self.root / "blender"
        self.source = self.root / "雪廊 02.blend"
        self.engine.write_bytes(b"version A")
        self.source.write_bytes(b"scene A")
        self.args = argparse.Namespace(source=self.source, blender=self.engine, ffmpeg=None,
                                       start=92, end=94, samples=8, device="optix",
                                       width=128, layers=True, resume=None)
        self.calls = []
        for key, value in (("ROOT", self.root), ("locate", lambda _: self.engine),
                           ("_process", self.worker)):
            swap = patch.object(film.studio, key, value)
            swap.start()
            self.addCleanup(swap.stop)

    def worker(self, blender, take, step, args, source, debug):
        self.assertEqual((step, args, source, debug), ("sequence", [take], self.source, True))
        frames = film.load(take / "job.json")["pending"]
        self.calls.append(frames)
        film.save(take / "scene.json", {
            "resolution": [128, 64], "fps": [24, 1], "engine": "CYCLES",
            "fileDependencies": {"libraries": 0, "unpackedImages": 0},
            "cameraMarkers": [[1, CAMERA], [93, "B"]], "filterRequest": "OPTIX"
        })
        with (take / "receipts.jsonl").open("x", encoding="utf-8") as rows, (
                take / "sequence.log").open("x", encoding="utf-8") as log:
            for n in frames:
                label = f"F{n:06d}"
                image, layer = take / f"{label}.png", take / f"{label}.exr"
                image.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", 128, 64))
                layer.write_bytes(b"v/1\x01" + str(n).encode())
                shot = dict(frame=n, camera=CAMERA if n < 93 else "B", samples=8,
                            filterRequest="OPTIX", sha256=film.studio.fingerprint(image),
                            exrSha256=film.studio.fingerprint(layer), lens=85., focusDistance=77.)
                shot["pass"] = label
                rows.write(json.dumps(shot) + "\n")
                log.write(SUMMARY.format(label=label))

    def first(self):
        report = film.run(self.args)
        self.args.resume = report.parents[1]
        return report, next(self.args.resume.glob("take-*"))

    @unittest.skipUnless(os.environ.get("SAKI_TEST_FFMPEG"), "Set SAKI_TEST_FFMPEG for repeat encoding")
    def test_reencoding_same_frames_keeps_decoded_video(self):
        ff = Path(os.environ["SAKI_TEST_FFMPEG"]).resolve()
        source = self.root / "source"
        source.mkdir()
        subprocess.run([str(ff), "-nostdin", "-loglevel", "error", "-n", "-f", "lavfi",
                        "-i", "testsrc2=size=448x196:rate=24:duration=4", "-pix_fmt", "rgb24",
                        str(source / "frame%04d.png")], check=True)
        inputs = sorted(source.glob("frame*.png"))
        self.assertEqual(len(inputs), 96)
        results = []
        for name in ("first", "second"):
            dst = self.root / name
            dst.mkdir()
            info = film.encode(ff, dst, inputs, [24, 1])
            self.assertEqual(info["decodedFrames"], 96)
            results.append(subprocess.check_output([
                str(ff), "-nostdin", "-loglevel", "error", "-i", str(dst / info["file"]),
                "-map", "0:v:0", "-f", "framemd5", "-"]))
        self.assertEqual(*results)

    def test_replay_is_read_only_and_names_are_inert(self):
        first, take = self.first()
        src = first.read_text(encoding="utf-8")
        self.assertNotIn("</script><img", src)
        self.assertIn("\\u003c/script>", src)
        self.assertEqual(film.load(first.with_name("film.json"))["inspection"], "pending")
        second = film.run(self.args)
        self.assertNotEqual(first, second)
        self.assertEqual(self.calls, [[92, 93, 94]])
        self.assertEqual(film.load(second.with_name("film.json"))["frames"][1]["camera"], "B")
        self.assertEqual(self.source.read_bytes(), b"scene A")
        self.assertTrue((take / "F000094.png").is_file())

    def test_resume_only_renders_invalid_evidence(self):
        _, first = self.first()
        (first / "F000093.exr").write_bytes(b"changed")
        (first / "F000094.png").unlink()
        report = film.run(self.args)
        self.assertEqual(self.calls[-1], [93, 94])
        rows = film.load(report.with_name("film.json"))
        self.assertTrue(rows["warnings"])
        self.assertEqual(rows["frames"][0]["file"], first.name + "/F000092.png")
        self.assertNotEqual(rows["frames"][1]["file"], first.name + "/F000093.png")
        self.assertEqual((first / "F000093.exr").read_bytes(), b"changed")

    def test_interrupted_marker_never_counts_as_a_frame(self):
        _, take = self.first()
        log = take / "sequence.log"
        log.write_text(log.read_text().split("SAKI_END_F000094")[0])
        film.run(self.args)
        self.assertEqual(self.calls[-1], [94])

    def test_changes_are_not_merged(self):
        self.first()
        self.args.width = 130
        with self.assertRaises(ValueError):
            film.run(self.args)
        self.args.width = 128
        self.source.write_bytes(b"scene B")
        with self.assertRaises(ValueError):
            film.run(self.args)
        self.assertEqual(len(self.calls), 1)

    def test_mismatched_camera_and_contradictory_denoiser(self):
        _, take = self.first()
        log = take / "sequence.log"
        log.write_text(log.read_text().replace("| Denoiser:", "| Use Denoising False\n| Denoiser:", 1))
        rows = take / "receipts.jsonl"
        rows.write_text(rows.read_text().replace('"camera": "B"', '"camera": "C"', 1))
        film.run(self.args)
        self.assertEqual(self.calls[-1], [92, 93])

    def test_broken_take_cannot_fill_holes_in_other_scenes(self):
        _, take = self.first()
        spec = film.load(self.args.resume / "request.json")
        job = film.load(take / "job.json")
        job["device"] = "cpu"
        (take / "job.json").write_text(json.dumps(job))
        _, kept, errors = film.gather(self.args.resume, spec)
        self.assertFalse(kept)
        self.assertTrue(errors)
