"""The public edit should run on another machine, with no access to the hero assets."""

import copy
import hashlib
import importlib.util
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/test-movie-gen"
SCRIPT = SKILL / "scripts"
VERIFY = runpy.run_path(str(ROOT / "skills/saki-verify/scripts/verify.py"))["verify"]
MEDIA = all(importlib.util.find_spec(n) for n in ("numpy", "PIL", "imageio_ffmpeg"))
sys.path.insert(0, str(SCRIPT))
try:
    import motion
    import reveal
    import shot_plan as timeline

    if MEDIA:
        from letter_plate import homography
        from PIL import Image
        from shot_edit import _durations, check_material
finally:
    sys.path.pop(0)


class MovieTiming(unittest.TestCase):
    def setUp(self):
        self.p = timeline.read(SKILL / "examples/reply.json")

    def test_final_pacing_and_continuous_return(self):
        items = list(timeline.timeline(timeline.validate(self.p)))
        self.assertEqual(len(items), 409)
        self.assertEqual(items[:1], [("intro", 344)])
        self.assertEqual(items[68:70], [("main", 68), ("spread", 1)])
        self.assertEqual(items[184:186], [("spread", 116), ("main", 69)])
        self.assertEqual([n for k, n in items if k == "main"], list(range(34, 284)))
        self.assertEqual(items[-1], ("return", 343))
        self.assertEqual(timeline.source_indices(self.p, 68), [0])
        self.assertEqual(timeline.source_indices(self.p, 69), [1])
        self.assertEqual(timeline.source_indices(self.p, 226), [4, 5])
        self.assertEqual(self.p["opening"], "NEURALRENDERER")

    def test_short_demo_or_high_rate_can_still_land_before_the_spread(self):
        for fps in (12, 24, 30, 60, 120):
            for n in (24, 32, 48, 168):
                with self.subTest(fps=fps, n=n):
                    args = reveal.parser().parse_args(
                        ["--demo", "--frames", str(n), "--fps", str(fps)]
                    )
                    _, p = reveal.plan_for(args)
                    self.assertLessEqual(p["intro"]["join"] + 1, p["spread"]["frame"])
                    self.assertGreater(len(list(timeline.timeline(p))), n)

    def test_critical_damping_retarget_and_hold(self):
        x, v = motion.advance(0.0, 0.0, 1.0, 0.10)
        self.assertGreater(v, 0)
        next_x, next_v = motion.advance(x, v, -1.0, 1e-8)
        self.assertAlmostEqual(next_x, x, places=6)
        self.assertAlmostEqual(next_v, v, places=4)
        self.assertEqual(motion.advance(x, v, 0.8, 0.0), (x, v))
        for fps in (24, 30, 60):
            n = round(fps * 116 / 24)
            seq = motion.choreography(n, fps)
            m = motion.measure(seq, fps)
            self.assertGreater(m["hold_frames"] / fps, 1.25)
            self.assertLess(m["end_speed"], 0.01)
            self.assertLessEqual(m["peak_travel"], 1.000001)
            self.assertEqual(seq[0][:2], (0.0, 0.0))
            self.assertEqual(seq[-1][:2], (0.0, 0.0))
            cue = [motion.cue(i / 100, 0.45) for i in range(101)]
            self.assertEqual(cue, sorted(cue))
            self.assertEqual((cue[0], cue[-1]), (0.0, 1.0))

    def test_scene_aspect_and_no_duplicate_dof_pass(self):
        args = reveal.parser().parse_args(["--source", "scene.blend", "--width", "576"])
        reveal.inherit_camera(
            args,
            {"first": 21, "last": 94, "aspect": 1.6, "fps": 23.976, "has_focus": False},
        )
        _, p = reveal.plan_for(args)
        self.assertEqual(p["size"], [576, 360])
        self.assertEqual(p["fps"], 24)
        self.assertEqual(p["caption_layout"], "corner")
        self.assertEqual(
            [part["id"] for part in p["passes"]], ["form", "surface", "finish"]
        )
        self.assertEqual(len(list(timeline.timeline(p))), 74)
        self.assertEqual(next(iter(timeline.timeline(p))), ("main", 21))

    def test_short_user_films_close_without_retiming_or_stealing_the_finish(self):
        base = ["--source", "camera.blend", "--frames", "48"]
        plan = reveal.plan_for(reveal.parser().parse_args(base))[1]
        self.assertGreaterEqual(plan["close_frames"], 2)
        self.assertLess(plan["close_frames"], 48 - plan["passes"][-2]["frames"][1])
        clean = reveal.plan_for(
            reveal.parser().parse_args([*base, "--close-frames", "0"])
        )[1]
        self.assertEqual(clean["close_frames"], 0)
        self.assertEqual(list(timeline.timeline(plan)), list(timeline.timeline(clean)))
        for invalid in ("-1", "1", "50"):
            with self.assertRaises(ValueError):
                reveal.plan_for(
                    reveal.parser().parse_args([*base, "--close-frames", invalid])
                )
        plan["passes"][0]["id"] = "Study-Guides"
        with self.assertRaises(ValueError):
            timeline.validate(plan)

    def test_guide_plate_always_checks_both_cameras_even_during_cuts(self):
        grid = [[int(i == j) for i in range(4)] for j in range(4)]
        parts = [
            {"id": k, "blend": "study.blend", "transition": "cut", "frames": [12, 24]}
            for k in ("a", "study-guides", "b")
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = {"world": grid, "projection": grid, "frame": 15}
            for part in parts:
                path = timeline.source(root, root, part, 15).with_suffix(".json")
                path.parent.mkdir()
                path.write_text(json.dumps(data), encoding="utf-8")
            reveal.verify_guide_plate(*parts, 15, root, root)
            path.write_text(
                json.dumps(dict(data, projection=[[3] * 4] * 4)), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "projection"):
                reveal.verify_guide_plate(*parts, 15, root, root)

    def test_an_empty_or_hidden_guide_cannot_be_a_plate(self):
        from types import SimpleNamespace as Obj

        check = runpy.run_path(str(SCRIPT / "inspect_source.py"))["check_guide"]
        curve = Obj(type="CURVES", hide_render=False, visible_camera=True)
        points = [
            Obj(position=(0, 0, 0), radius=0.1),
            Obj(position=(0, 0, 1), radius=0.01),
        ]
        obj = Obj(data=Obj(points=points, curves=[Obj(points=points)]))
        curve.evaluated_get = lambda _: obj
        group = Obj(name="Guides", hide_render=False, objects=[curve])
        node = Obj(
            collection=group,
            exclude=False,
            children=[],
            holdout=False,
            indirect_only=False,
        )
        check(node, "Guides", None, 6)
        for target, prop, value in (
            (node, "exclude", True),
            (group, "hide_render", True),
            (curve, "visible_camera", False),
            (obj.data, "points", []),
            (points[1], "position", (0, 0, 0)),
        ):
            original = getattr(target, prop)
            setattr(target, prop, value)
            with self.assertRaisesRegex(ValueError, "frame 6"):
                check(node, "Guides", None, 6)
            setattr(target, prop, original)

    def test_independent_guides_are_only_visible_in_the_middle_plate(self):
        base = ["--source", "study.blend", "--hair-pair", "Cards", "Strands"]
        guide = ["--guide-collection", "Guides"]
        p = reveal.plan_for(reveal.parser().parse_args(base + guide))[1]
        self.assertEqual(p["sets"], ["Cards", "Strands", "Guides"])
        self.assertEqual(p["spread"]["guide"], "Guides")
        self.assertTrue(all("Guides" not in x["show"] for x in p["passes"]))
        p["spread"]["guide"] = "Strands"
        with self.assertRaises(ValueError):
            timeline.validate(p)
        for flags in (
            ["--demo", *guide],
            base + guide + ["--no-spread"],
            base + ["--guide-collection", "Cards"],
        ):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                reveal.plan_for(reveal.parser().parse_args(flags))

    def test_camera_probe_checks_only_effective_range(self):
        from types import SimpleNamespace as Obj

        inspect = runpy.run_path(
            str(ROOT / "skills/test-movie-gen/scripts/inspect_source.py")
        )
        still = Obj(data=Obj(dof=Obj(use_dof=False)))
        focus = Obj(data=Obj(dof=Obj(use_dof=True)))
        scene = Obj(timeline_markers=[Obj(camera=focus, frame=301)])
        dof = inspect["uses_dof"]
        self.assertFalse(dof(scene, still, 1, 120, None))
        self.assertFalse(dof(scene, still, 181, 120, None))
        self.assertTrue(dof(scene, still, 182, 120, None))
        self.assertFalse(dof(scene, still, 182, 120, "Locked"))
        self.assertTrue(dof(scene, focus, 10, 18, "Locked"))

    def test_hair_collections_must_switch_independently(self):
        from types import SimpleNamespace as Obj

        class Geometry:
            type = "CURVES"
            hide_render = False
            name = "Locks"

        def group(name, *members, children=()):
            col = Obj(
                name=name,
                hide_render=False,
                objects=list(members),
                all_objects=list(members),
                children_recursive=[c.collection for c in children],
            )
            return Obj(collection=col, exclude=False, children=children)

        probe = runpy.run_path(
            str(ROOT / "skills/test-movie-gen/scripts/inspect_source.py")
        )
        unique = probe["check_pair"]
        a, b = Geometry(), Geometry()
        cards, locks = group("Cards", a), group("Groom", b)
        names = ["Cards", "Groom"]
        root = group("Base", children=(cards, locks))
        unique(root, names)
        guides = Geometry()
        third = group("Guides", guides)
        triple = group("Base", children=(cards, locks, third))
        unique(triple, [*names, "Guides"])
        guides.type = "MESH"
        with self.assertRaisesRegex(ValueError, "curves"):
            unique(triple, [*names, "Guides"])
        with self.assertRaisesRegex(ValueError, "share object"):
            unique(group("Base", children=(cards, group("Groom", a))), names)
        with self.assertRaisesRegex(ValueError, "visible link"):
            unique(group("Base", b, children=(cards, locks)), names)
        locks.exclude = True
        with self.assertRaisesRegex(ValueError, "renderable"):
            unique(root, names)

    def test_bad_ids_timing_and_marketing_are_rejected(self):
        for key, value in [
            ("id", "../outside"),
            ("id", "STACK"),
            ("id", "CON"),
            ("id", "01-CARDS"),
            ("frames", [82, 89]),
            ("frames", [60, 73]),
            ("frames", [83, 115]),
            ("transition", "auto"),
            ("caption", "DLSS SR"),
            ("images", "a/{frame.name}.png"),
        ]:
            p = copy.deepcopy(self.p)
            p["passes"][1][key] = value
            with self.subTest(field=key, value=value), self.assertRaises(ValueError):
                timeline.validate(p)
        for key, x in [
            ("caption_layout", "bad"),
            ("opening", "DLSS5"),
            ("fps", True),
            ("size", [161, 90]),
        ]:
            with self.assertRaises(ValueError):
                timeline.validate({**self.p, key: x})
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "broken.json"
            for text in ['{"fps":24,"fps":30}', '{"width":1e900}', '{"width":NaN}']:
                src.write_text(text, encoding="utf8")
                with self.assertRaises(ValueError):
                    timeline.read(src)

    def test_decode_checks_timestamps_even_when_the_average_fps_matches(self):
        clock = runpy.run_path(str(ROOT / "skills/saki-verify/scripts/verify.py"))[
            "presentation_clock"
        ]

        def lines(times):
            yield b"[Parsed_showinfo_2] config in time_base: 1/1000, frame_rate: 24/1"
            for i, value in enumerate(times):
                yield f"[Parsed_showinfo_2] n:  {i} pts:    {value} pts_time:...".encode()

        self.assertEqual(clock(lines([0, 42, 83, 125]), 4, 24)["timestamps"], 4)
        for samples in (
            [0, 43, 83, 125],
            [0, 42, 42, 125],
            [0, 42, 83],
            [0, 80, 70, 125],
        ):
            with self.subTest(times=samples), self.assertRaises(ValueError):
                clock(lines(samples), 4, 24)

    def test_review_recomputes_both_speed_peaks_from_projected_positions(self):
        verify_motion = runpy.run_path(
            str(ROOT / "skills/saki-verify/scripts/verify.py")
        )["plate_motion"]
        timeline = [["main", 9]] + [["spread", i] for i in range(1, 9)]
        path = [[x, 0.0] for x in [0, 1, 4, 5, 5, 5, 3, 0]]
        tracks = {
            "names": ["Cards", "Wire", "Strands"],
            "target": [0, 0],
            "xy": [copy.deepcopy(path) for _ in range(3)],
            "first_output": 2,
        }
        peaks = {"peak_px_frame": [3, 0], "peak_acceleration": [2, 0]}
        spread = {
            "anchor_tracks": tracks,
            "anchor_error_px": 0,
            "screen_motion": [peaks] * 3,
        }
        self.assertEqual(
            verify_motion(spread, timeline),
            {"open_peak_frame": 4, "close_peak_frame": 9},
        )
        for key, bad in (
            ("xy", [path, path]),
            ("first_output", 1),
            ("target", [0.003, 0.0]),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_motion(
                    {**spread, "anchor_tracks": {**tracks, key: bad}}, timeline
                )
        tracks["xy"][1][4][0] = 10.5
        with self.assertRaisesRegex(ValueError, "峰值"):
            verify_motion(spread, timeline)

    def test_camera_contract_catches_shift_and_wrong_frame(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            p = timeline.default_plan("actor.blend", 1, 45, 24, [320, 180])
            grid = [[1 if col == row else 0 for col in range(4)] for row in range(4)]
            count = 0
            for first, last in zip(p["passes"], p["passes"][1:]):
                for n in range(last["frames"][0], first["frames"][1] + 1):
                    count += 1
                    for part in (first, last):
                        path = timeline.source(root, root, part, n).with_suffix(".json")
                        path.parent.mkdir(exist_ok=True)
                        data = {"world": grid, "projection": grid, "frame": n}
                        path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(reveal.verify_cameras(p, root, root), count)
            for field, value in [
                ("projection", [[2] * 4] * 4),
                ("world", [[1]]),
                ("frame", n + 1),
            ]:
                path.write_text(json.dumps({**data, field: value}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    reveal.verify_cameras(p, root, root)

    def test_capture_label_requires_all_real_sized_hashes(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            media = root / "frame.png"
            media.write_bytes(b"test")
            report = root / "present.json"
            proof = {
                "schema": "saki.capture/1",
                "method": "ue_trace_utc_png_sha256",
                "frames": {"42": hashlib.sha256(media.read_bytes()).hexdigest()},
            }
            base = {
                "schema": "saki.present/1",
                "input_kind": "user_log",
                "accepted_windows": 3,
                "sr_size_and_flag_windows": 3,
                "invalid_windows": 0,
                "size_pairs": [{"input": [128, 72], "output": [192, 108]}],
                "capture": proof,
            }
            for extra in [
                {"input_kind": "synthetic"},
                {"invalid_windows": 1},
                {"accepted_windows": 4},
                {"capture": {}},
                {"size_pairs": [{"input": [192, 108], "output": [192, 108]}]},
            ]:
                report.write_text(json.dumps({**base, **extra}), encoding="utf-8")
                self.assertFalse(timeline.sr_tag(report, [192, 108], {42: media}))
            report.write_text(json.dumps(base), encoding="utf-8")
            self.assertTrue(timeline.sr_tag(report, [192, 108], {42: media}))
            self.assertFalse(timeline.sr_tag(report, [192, 108], {43: media}))
            self.assertFalse(timeline.sr_tag(report, [192, 108], {}))
            media.write_bytes(b"other")
            self.assertFalse(timeline.sr_tag(report, [192, 108], {42: media}))


@unittest.skipUnless(MEDIA, "install the movie requirements for real encoding")
class PublishedCut(unittest.TestCase):
    def test_generated_project_cannot_be_swapped_on_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blend = root / "windbell.blend"
            plan = {"passes": [{"id": "form", "blend": blend.name}]}
            blend.write_bytes(b"source")
            original = reveal.bind_projects(root, plan, root)
            self.assertEqual(original, reveal.bind_projects(root, plan, root))
            blend.write_bytes(b"different")
            with self.assertRaisesRegex(ValueError, "source changed"):
                reveal.bind_projects(root, plan, root)
            (root / "projects.json").unlink()
            (root / "form").mkdir()
            with self.assertRaisesRegex(ValueError, "original project"):
                reveal.bind_projects(root, plan, root)

    def test_timing_accumulates_no_rounding_error(self):
        for rate in (12, 24, 25, 30, 48, 60, 120):
            self.assertEqual(sum(_durations(409, rate)), round(409000 / rate))

    def test_titles_require_an_invertible_plane(self):
        with self.assertRaises((ValueError, ArithmeticError)):
            homography([[0.0, 0.0]] * 4)

    def test_isolated_offline_pair_with_space_and_unicode(self):
        with tempfile.TemporaryDirectory(prefix="movie ") as t:
            root = Path(t)
            copy_to = root / "演示 skill"
            shutil.copytree(SKILL, copy_to)
            recipe = timeline.read(copy_to / "examples/pair.json")
            recipe["size"] = [256, 144]
            recipe["fps"] = 12
            recipe["poster"] = 20
            args = ["--recipe", "cut.json", "--no-spread", "--out", "成片 A"]
            for i, part in enumerate(recipe["passes"]):
                part["frames"] = [[1, 14], [10, 24]][i]
                for n in range(part["frames"][0], part["frames"][1] + 1):
                    file = timeline.source(root, root, part, n)
                    file.parent.mkdir(exist_ok=True)
                    Image.new("RGB", recipe["size"], (8 * n, 80 * i, 35 + n)).save(file)
            (root / "cut.json").write_text(json.dumps(recipe), encoding="utf-8")
            cmd = [
                sys.executable,
                "-E",
                "-B",
                "-X",
                "utf8",
                str(copy_to / "scripts/reveal.py"),
                *args,
            ]
            run = subprocess.run(
                cmd, cwd=root, capture_output=True, check=False, timeout=90
            )
            self.assertEqual(run.returncode, 0, run.stderr[-500:])
            output = root / "成片 A"
            deep = VERIFY(output, deep=True)
            self.assertEqual(deep["observed"]["decoded"], 24)
            self.assertEqual(deep["observed"]["webp_ms"], 2000)
            first = (output / "portrait.mp4").read_bytes()
            self.assertNotEqual(
                subprocess.run(
                    cmd, cwd=root, capture_output=True, check=False, timeout=30
                ).returncode,
                0,
            )
            self.assertEqual(first, (output / "portrait.mp4").read_bytes())
            (output / "index.html").write_text("different", encoding="utf-8")
            with self.assertRaises(ValueError):
                VERIFY(output)
            file.write_bytes(file.read_bytes()[:-12])
            with self.assertRaises((ValueError, OSError)):
                check_material(root, recipe, root)
