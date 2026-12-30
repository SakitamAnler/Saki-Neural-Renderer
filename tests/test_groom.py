import contextlib
import copy
import importlib.util
import io
import json
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "saki-groom"
SCRIPTS = SKILL / "scripts"
groom = runpy.run_path(str(SCRIPTS / "groom.py"))
match = runpy.run_path(str(SCRIPTS / "ue_check.py"))["match"]
compare = runpy.run_path(str(SCRIPTS / "audit_layers.py"))["compare"]
available = all(importlib.util.find_spec(k) for k in ("numpy", "scipy"))
sample = json.loads((SKILL / "examples" / "fringe.json").read_text(encoding="utf8"))


class ContactSelection(unittest.TestCase):
    def test_ragged_ends_and_invalid_ids(self):
        check = runpy.run_path(str(SCRIPTS / "check_contact.py"))
        ids = check["selection"]("0:2,3,1", 4)
        self.assertEqual(ids, [0, 1, 3])
        offsets = [0, 3, 10, 14, 20]
        self.assertEqual(
            list(check["segments"](offsets, ids, 1)), [(0, 1, 1), (1, 5, 8), (3, 4, 18)]
        )
        with self.assertRaises(ValueError):
            list(check["segments"](offsets, ids, 3))
        for key in ("0:5", "3:2", "-1", "foo"):
            with self.assertRaises(ValueError):
                check["selection"](key, 4)


class GroomRecord(unittest.TestCase):
    def test_counts_and_impossible_guides(self):
        rows = json.loads(
            (SKILL / "examples" / "feixue.json").read_text(encoding="utf8")
        )["zones"]
        self.assertEqual(
            groom["counts"](rows),
            {
                "strands": 78422,
                "guides": 3439,
                "guide_points": 263669,
                "render_points": 5822934,
            },
        )
        for corrupt in [
            {"group": 1},
            {"strands": True},
            {"guides": 20000},
            {"samples": 0},
        ]:
            with self.assertRaises(ValueError):
                groom["counts"]([{**rows[0], **corrupt}])

    def test_ue_end_points_are_not_more_hair(self):
        z = {"group": 0, "strands": 320, "guides": 16, "samples": 55}
        self.assertEqual(match(z, [0, 320, 16, 17600, 880], 0), 0)
        self.assertEqual(match(z, [0, 320, 16, 17920, 880], 1), 1)
        for bad, mode in [
            ([0, 320, 16, 17920, 880], 0),
            ([0, 320, 16, 17919, 880], 1),
            ([0, 321, 16, 17920, 880], 1),
            ([0, 320, 16, 17920, 896], 1),
            ([1, 320, 16, 17920, 880], 1),
            ([0, 320, 17, 17600, 880], 0),
        ]:
            with self.assertRaises(ValueError):
                match(z, bad, mode)

    def test_map_audit_is_scoped_to_layer_and_host(self):
        old = {
            "schema": "saki.layers/1",
            "host": "Unreal",
            "objects": {
                "skeletal": {"labels": ["Face"]},
                "item": {"labels": ["SM_Flyaway_001"]},
                "main": {"labels": ["Groom"], "groom_components": 1},
            },
        }

        def apply(rows):
            return compare({**old, "objects": rows}, old, ["Flyaway"])

        clean = old["objects"].copy()
        self.assertEqual(apply(clean)["review"], ["item"])
        clean.pop("item")
        self.assertEqual(apply(clean)["review"], [])
        clean["new"] = {"labels": ["sm_FLYAWAY_bad"]}
        clean.pop("skeletal")
        clean["main"] = {"labels": ["Groom"], "groom_components": 0}
        self.assertEqual(apply(clean)["review"], ["main", "new", "skeletal"])
        with self.assertRaises(ValueError):
            compare({**old, "host": "Blender"}, old, ["hair"])

    def test_reject_existing_directory_and_invalid_combos(self):
        with tempfile.TemporaryDirectory() as path:
            f = Path(path) / "groom.payload"
            f.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                groom["main"](["--demo", "--out", path])
            self.assertEqual(f.read_bytes(), b"keep")
            with (
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                groom["main"](["--demo", "--out", path, "--ue-cmd", "editor"])


@unittest.skipUnless(available, "Optional NumPy and SciPy environment")
class GroomGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCRIPTS))
        try:
            import fibres
            import mesh_flow
            import numpy as np

            cls.np, cls.f, cls.m = np, fibres, mesh_flow
        finally:
            sys.path.pop(0)

    def test_proxy_detects_segment_with_both_endpoints_outside(self):
        np = self.np
        points = np.array(
            [
                [
                    [-6.0, 0, 0],
                    [-5.0, 0, 0],
                    [-4.0, 0, 0],
                    [-3.0, 0, 0],
                    [-2.0, 0, 0],
                    [2.0, 0, 0],
                    [3.0, 0, 0],
                    [4.0, 0, 0],
                ]
            ]
        )
        shell = self.f.collider(
            {"center_mm": [0, 0, 0], "radii_mm": [1, 1, 1], "outward": [0, 1, 0]}
        )
        p, hits, move = self.f.clear(points, [shell])
        self.assertEqual(hits, 1)
        self.assertGreater(move, 1.0)
        np.testing.assert_array_equal(points[:, :2], p[:, :2])
        self.assertGreaterEqual(self.f.contact_measure(p, shell)[1].min(), 1.0)
        with self.assertRaisesRegex(ValueError, "固定根段"):
            self.f.clear(points[:, 4:], [shell])

    def test_density_can_reintroduce_contact(self):
        with tempfile.TemporaryDirectory() as work:
            report = groom["build"](sample, SKILL / "examples", Path(work))
            self.assertEqual(
                report["totals"],
                {
                    "strands": 960,
                    "guides": 48,
                    "render_points": 52800,
                    "guide_points": 2640,
                },
            )
            self.assertEqual(report["payload_unit"], "cm")
            right = report["zones"][-1]
            self.assertEqual(right["guide_segment_hits_before"], 0)
            self.assertGreater(right["render_segment_hits_before"], 0)
            self.assertTrue(
                all(
                    r["remaining_hits"] == 0 and r["max_root_drift_mm"] < 0.001
                    for r in report["zones"]
                )
            )
            self.assertEqual(
                (Path(work) / "groom.payload").stat().st_size,
                8 + 16 * 6 + 28 * 55440 + 8 * 1008,
            )
            with tempfile.TemporaryDirectory() as work2:
                self.assertEqual(
                    groom["build"](sample, SKILL / "examples", Path(work2)), report
                )

    def test_hand_guides_colour_uv_and_taper(self):
        np = self.np
        z = copy.deepcopy(sample["zones"][0])
        z.pop("example_lock")
        z.pop("colliders")
        z.update(
            guides_mm=[[[1, 3, 8], [1, 3, 4], [1, 3, 0]]],
            root_uv=[[0.1, 0.95]],
            normal=[0, -1, 0],
            guide_stride=1,
            copies=3,
        )
        report, ((hair, widths, uv, dye), (guide, _, uv0, _)) = self.f.zone(
            z, Path.cwd(), 0
        )
        self.assertIsNone(report["remaining_hits"])
        np.testing.assert_allclose(uv, np.repeat(uv0, 3, axis=0))
        np.testing.assert_allclose(hair[:, :2], np.repeat(guide[:, :2], 3, axis=0))
        self.assertTrue(np.all(widths[:, -1] < widths[:, 0]) and widths.min() > 0)
        self.assertTrue(0.0 <= dye.min() <= dye.max() <= 1.0)
        for error in [
            {"normal": [0, 0, 0]},
            {"width_mm": 0},
            {"root_uv": []},
            {"seed": -9},
            {"copies": 0},
            {"guides_mm": [[[0.0, 0.0, 0.0]] * 3]},
        ]:
            with self.assertRaises(ValueError):
                self.f.zone({**z, **error}, Path.cwd(), 0)

    def test_split_uv_edges_and_disconnected_locks(self):
        np = self.np
        p, faces, uv, weight = self.f.sample_mesh(sample["zones"][0]["example_lock"])
        corners = faces.ravel()
        split = np.arange(len(corners)).reshape(-1, 3)
        args = p[corners], split, uv[corners], weight[corners]
        lines, _, _, branches = self.m.trace(*args, 24, 55)
        self.assertEqual(lines.shape, (24, 55, 3))
        self.assertEqual(max(branches), 1)
        with self.assertRaisesRegex(ValueError, "连通"):
            self.m.trace(
                np.vstack((p, p + 80)),
                np.vstack((faces, faces + len(p))),
                np.vstack((uv, uv)),
                np.tile(weight, 2),
                8,
                32,
            )
        with self.assertRaisesRegex(ValueError, "span"):
            self.m.trace(*args, 24, 55, span=[0.8, 0.2])
        with self.assertRaisesRegex(ValueError, "根尖"):
            self.m.trace(p, faces, uv, np.zeros_like(weight), 24, 55)

    def test_local_brush_and_explicit_tip_selection(self):
        np = self.np
        trial = json.loads(
            (SKILL / "examples" / "fringe-retouch.json").read_text(encoding="utf8")
        )
        change = trial["zones"][0].pop("retouch")
        self.assertEqual(trial, sample)
        z = sample["zones"][0]
        _, old = self.f.zone(z, Path.cwd(), 0)
        report, new = self.f.zone({**z, "retouch": change}, Path.cwd(), 0)
        brush = report["retouch"]
        self.assertEqual(report["remaining_hits"], 0)
        self.assertEqual(brush["sources_moved"], 12)
        self.assertEqual(brush["render"]["moved"], 60)
        self.assertEqual(brush["guides"]["moved"], 3)
        self.assertEqual(brush["tip_clearance"]["strand_count"], 20)
        self.assertEqual(brush["tip_clearance"]["guide_count"], 1)
        for (before, *a), (after, *b), owners in zip(
            old, new, [np.repeat(np.arange(64), 5), np.arange(2, 64, 4)], strict=True
        ):
            np.testing.assert_array_equal(before[:, :3], after[:, :3])
            for src, dest in zip(a, b, strict=True):
                np.testing.assert_array_equal(src, dest)
            outside = (owners < 8) | (owners > 19)
            np.testing.assert_array_equal(before[outside], after[outside])
            mask = (owners >= 12) & (owners < 16)
            np.testing.assert_array_equal(before[~mask, -10:], after[~mask, -10:])
            np.testing.assert_allclose((after - before)[mask, -1, 1], 0.22, atol=2.0e-6)
            self.assertTrue(
                (np.diff((after - before)[mask, -10:, 1], axis=1) > 0).all()
            )

    def test_reject_unbound_or_unsafe_brush(self):
        np = self.np
        points = np.zeros((3, 12, 3))
        points[:, :, 2] = np.arange(12)
        line = points[1:2].copy()

        def trial(**kwargs):
            spec = {
                "max_move_mm": 0.9,
                "pin_root": 2,
                "pin_tip": 3,
                "strokes": [
                    {"sources": [1], "span": [1, 3, 5, 8], "offset_mm": [0, 0.2, 0]}
                ],
                **kwargs,
            }
            shift, pins = self.f.brush(spec, 3, 12)
            return self.f.propagate(points, line, [0, 1, 2], [1], shift, **pins)

        valid = trial()
        self.assertEqual(valid[2]["guides"]["moved"], 1)
        for bad in [
            {"pin_root": 3},
            {"pin_tip": 5},
            {"max_move_mm": 0.1},
            {"max_move_mm": True},
            {"pin_tip": 2, "tip_clearance": {"sources": [1], "offset_mm": [0, 0.1, 0]}},
            {"tip_clearance": {"sources": [0], "offset_mm": [0, 0.1, 0]}},
            {"tip_clearance": {"sources": [1, 1], "offset_mm": [0, 0.1, 0]}},
            {"tip_clearance": {"sources": [1], "offset_mm": [0, float("nan"), 0]}},
            {
                "strokes": [
                    {"sources": [1], "span": [2, 5, 3, 9], "offset_mm": [0, 1, 0]}
                ]
            },
            {
                "strokes": [
                    {"sources": [0], "span": [2, 3, 6, 9], "offset_mm": [0, 0.2, 0]}
                ]
            },
            {
                "strokes": [
                    {"sources": [1], "span": [2, 3, 6, 9], "offset_mm": [0, 0, -1]}
                ],
                "max_move_mm": 2,
            },
        ]:
            with self.subTest(spec=bad), self.assertRaises(ValueError):
                trial(**bad)
        delta = np.zeros_like(points)
        delta[1, 3, 0] = 0.3
        for rp, gp in [
            ([0, 0, 1], [1]),
            ([0, 1, 2.0], [1]),
            ([0, 1, 2], [-1]),
            ([0, 1, 2], [1, 1]),
        ]:
            with self.assertRaises(ValueError):
                self.f.propagate(points, line, rp, gp, delta, max_move_mm=0.5)
        np.testing.assert_array_equal(line, points[1:2])
