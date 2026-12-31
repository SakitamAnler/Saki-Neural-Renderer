"""Run production commands on a disposable checkout. No DCC or graphics hardware required."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.production import CATALOG, stages
from tools.studio import check_log
from tools.sync_workflow import PAGE, updated

ROOT = Path(__file__).resolve().parents[1]


class ProductionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "本地 制作"
        self.root.mkdir()
        for name in ("tools", "Pipeline", "skills/saki/scripts", "Lab/Plugins/SakiProbe/Content/Python"):
            shutil.copytree(ROOT / name, self.root / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(ROOT / "saki.py", self.root / "saki.py")

    def call(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", "saki.py", *map(str, args)], cwd=self.root,
                                capture_output=True, encoding="utf-8", timeout=16, check=False)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_job_paths_and_profiles(self):
        data = json.loads(self.call("plan", "--kind", "scene", "--delivery", "film", "--json"))
        ids = [item["id"] for item in data["steps"]]
        self.assertNotIn("rig", ids)
        self.assertNotIn("groom", ids)
        self.assertIn("transfer", ids)
        self.assertNotIn("fg", ids)
        self.assertFalse((self.root / "Local").exists())
        for bad in ["../test", "NUL", "a/x", "A:folder"]:
            self.call("plan", "--create", bad, code=2)
        self.call("plan", "--kind", "prop", "--hair", "groom", code=2)
        self.call("plan", "--delivery", "film", "--effect", "fg", code=2)
        self.call("plan", "--delivery", "realtime", "--effect", "optix", code=2)
        self.call("plan", "--create", "trial")
        self.call("plan", "--create", "trial", code=2)
        self.assertTrue((self.root / "Local/jobs/trial/制作单.md").exists())

    def test_corrections_invalidate_downstream_and_preserve_history(self):
        self.call("plan", "--create", "desk", "--kind", "prop", "--delivery", "still")
        a, b = self.root / "镜头记录.txt", self.root / "model.txt"
        a.write_bytes(b"angle one")
        b.write_bytes(b"model")
        def review(stage, path, *extra, code=0):
            self.call("review", "desk", stage, "--files", path, "--note", "核对剪影", *extra, code=code)
        def states():
            rows = json.loads(self.call("status", "desk", "--json"))
            return [row["status"] for row in rows[:3]]
        self.assertEqual(states(), ["ready","waiting","waiting"])
        review("prop", b, code=2)
        review("brief", "missing.txt", code=2)
        review("brief", a)
        review("prop", b)
        self.assertEqual(states(), ["reviewed","reviewed","ready"])
        a.write_bytes(b"angle two")
        self.assertEqual(states(), ["stale","stale","waiting"])
        review("brief", a)
        self.assertEqual(states(), ["reviewed","stale","waiting"])
        review("prop", b, "--redo")
        self.assertEqual(states(), ["reviewed","redo","waiting"])
        review("prop", b)
        self.assertEqual(states(), ["reviewed","reviewed","ready"])
        b.unlink()
        self.assertEqual(states(), ["reviewed","stale","waiting"])
        self.assertEqual(len(list((self.root / "Local/jobs/desk/reviews").glob("*.json"))), 5)

    def test_input_errors_before_blender_launch(self):
        self.call("inspect", "--source", "nonexistent.blend", code=2)
        self.call("sample", "--blender", "missing/blender", code=2)
        self.call("sample", "--samples", 15, "--final-samples", 8, code=2)
        self.call("sample", "--scalp", "scalp", code=2)
        self.assertFalse((self.root / "Artifacts").exists())

    def test_workflow_paths_are_complete(self):
        reachable = set()
        for delivery, options in CATALOG["effects"].items():
            for effect in options:
                for kind in CATALOG["kind"]:
                    for hair in CATALOG["hair"] if kind == "character" else ["none"]:
                        for rig in [True, False]:
                            ids = stages(kind, delivery, hair, rig, effect)
                            self.assertEqual(len(ids), len(set(ids)))
                            self.assertEqual(ids[-2:], [delivery, "archive"])
                            self.assertEqual("transfer" in ids, delivery != "still")
                            self.assertEqual("rig" in ids, rig)
                            self.assertEqual("groom" in ids, hair == "groom")
                            if effect != "native":
                                self.assertGreater(ids.index(effect), ids.index("light"))
                            reachable.update(ids)
        self.assertEqual(reachable, CATALOG["stages"].keys())
        self.assertEqual(PAGE.read_text(encoding="utf-8"), updated(), "Run python tools/sync_workflow.py")


class TraceTests(unittest.TestCase):
    LOG = """SAKI_BEGIN_filtered
| Use Denoising True
| Path tracing on: test (OptiX) [test]
| Hardware Ray-Tracing: On
| Denoising on: test (OptiX) [test]
| Type: OptiX
| Denoiser   0.01   0.01
| Rendered 12 samples in 0.4 seconds
| Total render time: 0.50
SAKI_END_filtered
"""

    def test_optix_evidence_is_local_to_the_requested_pass(self):
        shot = {"pass": "filtered", "filterRequest": "OPTIX", "samples": 12}
        self.assertEqual(check_log(self.LOG, shot, "optix")["filterSeconds"], .01)
        self.assertEqual(check_log(self.LOG, shot, "optix")["hardwareRayTracing"], "On")
        self.assertEqual(check_log(self.LOG, shot, "optix")["samples"], 12)
        with self.assertRaises(ValueError):
            check_log(self.LOG.replace("12 samples", "2 samples"), shot, "optix")
        for old in ["Type: OptiX", "Denoising on:", "Hardware Ray-Tracing: On",
                    "Denoiser   0.01", "Total render time:", "SAKI_END_filtered"]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_log(self.LOG.replace(old, "") + "\n| " + old, shot, "optix")
        with self.assertRaises(ValueError):
            check_log(self.LOG * 2, shot, "optix")

    def test_raw_cannot_inherit_denoising(self):
        with self.assertRaises(ValueError):
            check_log(self.LOG.replace("True", "False"), {"pass":"filtered","filterRequest":"OFF","samples":12}, "optix")
