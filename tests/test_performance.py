import copy
import json
import runpy
import struct
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/saki-performance"
P = runpy.run_path(str(SKILL / "scripts/performance.py"))
B = runpy.run_path(str(SKILL / "scripts/transfer.py"))
V = runpy.run_path(str(ROOT / "skills/saki-verify/scripts/verify.py"))


class Performance(unittest.TestCase):
    def setUp(self):
        self.frame = dict.fromkeys(P["REQUIRED"], 0.0)
        folder = tempfile.TemporaryDirectory(prefix="take ")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "检查"

    def test_eye_sides_and_horizontal_direction_are_independent(self):
        row = {
            **self.frame,
            "eyeBlinkR": 0.8,
            "eyeLookRightR": 0.4,
            "eyeLookRightL": 0.6,
        }
        self.assertEqual(P["channel_values"](row, "R")[:3], (0.8, 0.0, -0.5))
        self.assertEqual(P["channel_values"](row, "L", True)[:3], (0.0, 0.8, 0.5))
        self.assertEqual(len(self.frame), 23)
        self.assertEqual(P["TARGETS"], B["CHANNELS"])

    def test_closed_lips_various_samples_and_bounds(self):
        row = {
            **self.frame,
            "jawOpen": 1,
            "mouthLipsTogetherUL": 1,
            "mouthLipsTogetherUR": 1,
        }
        self.assertEqual(P["channel_values"](row)[5], 0.0)
        data = P["convert"]([{**row, "eyeBlinkR": 3}], self.folder, "user", fps=30)
        self.assertEqual(data["clipped_frames"]["NearLid"], 1)
        self.assertEqual(data["range"]["NearLid"], [1.03, 1.03])
        self.assertEqual(V["verify"](self.folder)["status"], "consistent")

    def test_demo_roundtrip_and_rejection_of_damaged_values(self):
        data = P["convert"](P["demo"](), self.folder, "authored-demo")
        self.assertEqual((data["fps"], data["frames"]), (24, 96))
        self.assertTrue((self.folder / "index.html").is_file())
        self.assertNotIn(
            "__SAKI_CURVES__", (self.folder / "index.html").read_text(encoding="utf8")
        )
        V["verify"](self.folder)
        info, rows = B["take"](self.folder)
        self.assertEqual(info["source"], "authored-demo")
        self.assertNotEqual(rows[24][0], rows[24][1])
        binfile = self.folder / "performance.bin"
        binary = binfile.read_bytes()
        self.assertEqual(struct.unpack("<4sIfI", binary[:16]), (b"SKA1", 96, 24.0, 7))
        binfile.write_bytes(binary[:-1] + bytes([binary[-1] ^ 1]))
        for handler in (B["take"], V["verify"]):
            with self.assertRaises(ValueError):
                handler(self.folder)
        binfile.write_bytes(binary)
        table = self.folder / "controls.csv"
        table.write_text(
            table.read_text(encoding="utf8").replace("1,0.00000000,", "1,1.00000000,"),
            encoding="utf8",
        )
        with self.assertRaises(ValueError):
            V["verify"](self.folder)
        with self.assertRaises(FileExistsError):
            P["convert"](P["demo"](), self.folder, "authored-demo")

    def test_transfer_identity_rejects_claims_not_supported_by_take(self):
        report = P["convert"](P["demo"](), self.folder, "authored-demo")
        checksum = report["sha256"]
        receipt = {
            "source": report["source"],
            "near_eye_actor_side": "R",
            "flip_x": False,
            "take_sha256": checksum,
            "source_frames": 96,
            "source_fps": 24,
        }

        def check(data):
            return V["compare_reference"](V["transfer"], None, data, self.folder)

        self.assertTrue(check(receipt)["take_matched"])
        for edit in [
            {"source": "engine-sample-mono"},
            {"near_eye_actor_side": "L"},
            {"flip_x": True},
        ]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                check({**receipt, **edit})
        for edit in [
            {"schema": "other/1"},
            {"near_eye_actor_side": "X"},
            {"flip_x": 1},
        ]:
            (self.folder / "report.json").write_text(
                json.dumps({**report, **edit}), encoding="utf8"
            )
            for read in (B["take"], V["verify"]):
                with (
                    self.subTest(edit=edit, reader=read),
                    self.assertRaises(ValueError),
                ):
                    read(self.folder)
            with self.assertRaises(ValueError):
                check(receipt)

    def test_pin_and_overshooting_original_curve(self):
        from types import SimpleNamespace as Obj

        keys = Obj(use_relative=True, library=None)
        face = Obj(
            name="Head", show_only_shape_key=True, data=Obj(users=1, shape_keys=keys)
        )
        with self.assertRaisesRegex(ValueError, "Unpin"):
            list(
                B["resolve"](
                    Obj(objects={"Head": face}), [{"object": "Head", "key": "Blink"}]
                )
            )
        w = B["pair_weights"](0, 15, 4)
        self.assertEqual(B["fade_value"](0.8, 1.4, w, 0, 1), (1, 1))
        self.assertEqual(B["fade_value"](1.2, 1.4, w, 0, 1), (1, 1))
        self.assertEqual(B["fade_value"](0.2, 0, 1, 0, 1), (0.2, 0))
        with self.assertRaises(ValueError):
            B["fade_value"](0.8, float("nan"), w, 0, 1)

    def test_drift_duplicates_missing_channels_and_timestamps(self):
        frame = self.frame
        for row in [
            {},
            {**frame, "CTRL_expressions_eyeBlinkL": 0.0},
            {**frame, "time_ms": 12.0},
            {**frame, "jawOpen": float("inf")},
            {**frame, "eyeBlinkR": True},
        ]:
            with self.subTest(keys=list(row)[-1:]), self.assertRaises(ValueError):
                P["normalize"]([row], 30)
        with self.assertRaises(ValueError):
            P["normalize"]([frame, {**frame, "extra": 0}], 24)
        with self.assertRaises(ValueError):
            P["normalize"](P["demo"](), 30)
        with self.assertRaises(ValueError):
            P["normalize"]([frame])
        with self.assertRaises(ValueError):
            P["unique_fields"]([("fps", 24), ("fps", 24)])
        prefixed = {"CTRL_expressions_" + k: v for k, v in frame.items()}
        self.assertEqual(P["normalize"]([prefixed], 30), (30, [frame]))

    def test_mapping_one_to_many_not_many_to_one(self):
        mapping = json.loads(
            (SKILL / "examples/shape-keys.json").read_text(encoding="utf8")
        )
        self.assertEqual(len(B["parse_map"](mapping, "R")), 9)
        with self.assertRaises(ValueError):
            B["parse_map"](mapping, "L")
        for changes in (
            {"from": "Unknown"},
            {"object": ""},
            {"key": "Blink.L"},
            {"offset": float("nan")},
        ):
            bad = copy.deepcopy(mapping)
            bad["bindings"][0].update(changes)
            with self.assertRaises(ValueError):
                B["parse_map"](bad, "R")

    def test_frame_rate_conversion_preserves_time_and_last_sample(self):
        rows = [(n,) for n in range(100)]
        at24 = list(B["resample"](rows, 30, 24, 80))
        self.assertEqual(at24[24], (30.0,))
        self.assertEqual(at24[-1], (98.75,))
        at60 = list(B["resample"](rows, 30, 60, 200))
        self.assertEqual(at60[-1], (99.0,))
        w = [B["pair_weights"](i, 12, 4) for i in range(12)]
        self.assertEqual(w, w[::-1])
        self.assertEqual(w.count(1.0), 4)
        self.assertLess(w[0], w[1])
