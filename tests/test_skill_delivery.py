"""Verify the six packages as installed, then try false receipts from independent readers."""

import hashlib
import importlib.util
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
SMOKE = runpy.run_path(str(ROOT / "tools/try_skills.py"))
V = runpy.run_path(str(SKILLS / "saki-verify/scripts/verify.py"))
SCIENTIFIC = all(importlib.util.find_spec(n) for n in ("numpy", "scipy"))


class Installation(unittest.TestCase):
    def test_enumeration_prompt_and_skill_local_links(self):
        names = {s.parent.name for s in SKILLS.glob("*/SKILL.md")}
        self.assertEqual(names, set(SMOKE["ENTRIES"]))
        self.assertIn("test-movie-gen", names)
        for name in names:
            with self.subTest(skill=name):
                root = SKILLS / name
                md = (root / "SKILL.md").read_text(encoding="utf8")
                self.assertIn(f"name: {name}\n", md)
                meta = (root / "agents/openai.yaml").read_text(encoding="utf8")
                self.assertIn(f'display_name: "{name}"', meta)
                self.assertIn("$" + name, meta)
                for doc in root.rglob("*.md"):
                    for link in re.findall(
                        r"\]\(([^)]+)\)", doc.read_text(encoding="utf8")
                    ):
                        if link.startswith(("https://", "http://", "#")):
                            continue
                        path = (doc.parent / unquote(link.split("#")[0])).resolve()
                        self.assertTrue(
                            path.is_relative_to(root.resolve()) and path.exists(),
                            (name, doc.name, link),
                        )

    def test_directory_only_install_no_repo_or_global_pythonpath(self):
        with tempfile.TemporaryDirectory(prefix="start clean ") as t:
            path = Path(t) / "离线安装"
            path.mkdir()
            names = SMOKE["ENTRIES"]
            for name in names:
                shutil.copytree(
                    SKILLS / name,
                    path / "installed" / name,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                )
            run = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(path / "installed/saki/scripts/try_skills.py"),
                    "--out",
                    "work",
                ],
                cwd=path,
                env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONPATH": ""},
                timeout=90,
                capture_output=True,
                check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr[-600:])
            self.assertIn("离线安装", run.stdout.decode("utf8"))
            summary = json.loads(
                (path / "work/exercise.json").read_text(encoding="utf8")
            )
            self.assertEqual(len(summary["steps"]), 9)
            self.assertFalse(summary["blender_rendered"])
            self.assertFalse(summary["fringe_filmed"])
            page = (path / "work/index.html").read_text(encoding="utf8")
            self.assertIn("9 步", page)
            self.assertNotIn("silk/index.html", page)
            for href in re.findall('href="([^"]+)"', page):
                self.assertTrue((path / "work" / href).is_file(), href)
            self.assertFalse(summary["visual_approval"])
            self.assertTrue((path / "work/gaze/index.html").is_file())
            self.assertFalse(list((path / "installed").rglob("__pycache__")))


class Receipts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.h = (
            b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"
            + struct.pack(">II", 512, 320)
            + b"\0\0\0\0IEND\xaeB\x60\x82"
        )
        self.scene = self.root / "model.blend"
        self.scene.write_bytes(b"source identity")
        self.asset = {
            "schema": "saki.asset/1",
            "scene": "Model",
            "unitScale": 1.0,
            "frame": 1,
            "camera": "Camera",
            "meshObjects": [{"name": "Mesh", "vertices": 3, "triangles": 1}],
            "triangles": 1,
            "curves": [],
            "armatures": [],
            "blendSha256": V["digest"](self.scene),
        }
        self.save("asset.json", self.asset)

    def save(self, name, data):
        (self.root / name).write_text(json.dumps(data), encoding="utf8")

    def test_default_inspect_and_mixed_revisions(self):
        self.assertEqual(
            V["verify"](self.root, against=self.scene)["observed"]["triangles"], 1
        )
        self.scene.write_bytes(b"newer")
        with self.assertRaises(ValueError):
            V["verify"](self.root, against=self.scene)
        for changed in [
            {"triangles": 2},
            {"blendSha256": "x" * 64},
            {"unitScale": False},
        ]:
            self.save("asset.json", {**self.asset, **changed})
            with self.assertRaises(ValueError):
                V["verify"](self.root)

    def test_matching_directions_not_just_six_labels(self):
        axes = {
            "front": [0, -1, 0],
            "quarter": [0.72, -1, 0.1],
            "side": [1, 0, 0],
            "back": [0, 1, 0],
            "top": [0, -0.56, 1],
            "low": [-0.7, -1, -0.48],
        }
        for label in axes:
            for name in ("full", "under"):
                (self.root / f"{name}-{label}.png").write_bytes(self.h)
        data = {
            "schema": "saki.views/1",
            "directions": axes,
            "orthoScale": 2.0,
            "peeled": ["Coat"],
        }
        self.save("views.json", data)
        self.assertEqual(V["verify"](self.root)["observed"]["views"], 12)
        for bad in [[0, 0, 0], [1, 0], [0, 1, 0], [1, 0, 0]]:
            self.save("views.json", {**data, "directions": {**axes, "front": bad}})
            with self.assertRaises(ValueError):
                V["verify"](self.root)
        self.save("views.json", data)
        self.save("report.json", {})
        with self.assertRaises(ValueError):
            V["verify"](self.root)

    def test_three_shot_render_and_observed_hardware_filter_time(self):
        rows = []
        for name in ("raw", "filtered", "beauty"):
            (self.root / (name + ".png")).write_bytes(self.h)
            obs = {
                "pathTracingOn": "GPU (OptiX)",
                "hardwareRayTracing": "On",
                "samples": 8,
            }
            if name != "raw":
                obs.update(
                    denoisingOn="GPU (OptiX)",
                    filterReported="OptiX",
                    filterSeconds=0.123,
                )
            rows.append(
                {
                    "pass": name,
                    "sha256": hashlib.sha256(self.h).hexdigest(),
                    "samples": 8,
                    "observed": obs,
                    "filterRequest": "OFF" if name == "raw" else "OPTIX",
                }
            )
        report = {
            "schema": "saki.shot/1",
            "mode": "render",
            "resolution": [512, 320],
            "deviceRequest": "optix",
            "shots": rows,
            "blendSha256": self.asset["blendSha256"],
        }
        self.save("render.json", report)
        self.assertEqual(
            V["verify"](self.root, against=self.scene)["observed"]["paired_samples"], 8
        )
        for changed in [
            {"filterSeconds": 0},
            {"filterSeconds": None},
            {"filterReported": None},
            {"denoisingOn": "CPU"},
        ]:
            original = rows[1]["observed"]
            rows[1]["observed"] = {**original, **changed}
            self.save("render.json", report)
            with self.assertRaises(ValueError):
                V["verify"](self.root)
            rows[1]["observed"] = original

    @unittest.skipUnless(SCIENTIFIC, "requires the groom packages")
    def test_fringe_change_is_local_and_verifiable_from_both_payloads(self):
        root = SKILLS / "saki-groom"

        def run(*args):
            return subprocess.run(
                [
                    sys.executable,
                    "-E",
                    "-B",
                    "-X",
                    "utf8",
                    str(root / "scripts/groom.py"),
                    *args,
                ],
                cwd=self.root,
                capture_output=True,
                check=False,
                timeout=90,
            )

        for args in (
            ["--demo", "--out", "before"],
            [
                "--source",
                str(root / "examples/fringe-retouch.json"),
                "--compare",
                "before",
                "--out",
                "after",
            ],
        ):
            r = run(*args)
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
        new = self.root / "after"
        old = self.root / "before"
        result = V["verify"](new, against=old)["observed"]["cross_check"]
        self.assertEqual(result["changed"], {"strands": 60, "guides": 3})
        self.assertAlmostEqual(result["peak_mm"], 0.444, places=3)
        self.assertIn("Fringe_Left", (new / "index.html").read_text(encoding="utf8"))
        d = V["read"](new / "inspection.json")
        with self.assertRaisesRegex(ValueError, "独立"):
            V["verify"](new, against=new)
        stage = new / "Study.blend"
        stage.write_bytes(b"example-handoff")
        stage_info = {
            "sha256": hashlib.sha256(stage.read_bytes()).hexdigest(),
            "from_payload": d["payload_sha256"],
            "collections": ["Cards", "Guides", "Strands"],
            "frames": [1, 120],
        }
        blend = new / "Groom.blend"
        blend.write_bytes(b"curve-project")
        sample = {
            **d,
            "study": stage_info,
            "blender_reopened": True,
            "blend_sha256": hashlib.sha256(blend.read_bytes()).hexdigest(),
        }
        self.save("after/inspection.json", sample)
        V["verify"](new, against=old)
        stage.write_bytes(b"swapped")
        with self.assertRaises(ValueError):
            V["verify"](new, against=old)
        curve = d["zones"][0]["comparison"]["strands"]
        saved = curve["index"]
        for bad_index in [999999, 0, None]:
            curve["index"] = bad_index
            self.save("after/inspection.json", d)
            with self.subTest(index=bad_index), self.assertRaises(ValueError):
                V["verify"](new, against=old)
        curve["index"] = saved
        d["zones"][0]["comparison"]["strands"]["changed"] = 0
        self.save("after/inspection.json", d)
        with self.assertRaises(ValueError):
            V["verify"](new, against=old)
        recipe = V["read"](root / "examples/fringe-retouch.json")
        recipe["zones"][0]["example_lock"]["bend"] += 0.2
        self.save("wrong.json", recipe)
        self.assertNotEqual(
            run(
                "--source", "wrong.json", "--compare", "before", "--out", "other"
            ).returncode,
            0,
        )

    def test_independent_delta_uses_centimetres_and_excludes_nonposition_data(self):
        import io

        def block(values):
            return io.BytesIO(struct.pack("<9f", *values) + b"\0" * 56)

        left = block([0] * 9)
        right = block([0.1, 0, 0, 0, 0, 0, 0, 0.2, 0])
        moved, roots, peak = V["position_delta"](left, right, 1, 3)
        self.assertEqual(moved, 1)
        self.assertAlmostEqual(roots, 1.0)
        self.assertAlmostEqual(peak, 2.0)
        self.assertEqual(left.tell(), 92)
