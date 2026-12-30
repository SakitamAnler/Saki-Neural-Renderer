"""Exercise the public CLI against disposable, deliberately small project trees."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = Path("Lab/Plugins/SakiProbe/Content")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8-sig")


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.base = Path(self.workspace.name) / "机位 A's test"
        self.engine = self.base / "Host" / "Engine"
        self.project = self.base / "Author" / "Private.uproject"
        (self.engine / "Plugins").mkdir(parents=True)
        write(self.engine / "Build/Build.version", {
            "MajorVersion": 5, "MinorVersion": 9, "PatchVersion": 0, "Changelist": 456})
        self.spec = {"FileVersion": 3, "EngineAssociation": "5.9"}
        write(self.project, self.spec)
        self.settings = self.project.parent / "Config/DefaultEngine.ini"
        self.settings.parent.mkdir()
        self.settings.write_text(
            "[/Script/WindowsTargetPlatform.WindowsTargetSettings]\n"
            "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12\n"
            "[SystemSettings]\nr.RayTracing=1\nr.ScreenPercentage=100\n"
            "[Private]\nPassword=never_collect_this\nr.RayTracing=0\n", encoding="utf-8")

    def plugin(self, name, project=False):
        parent = self.project.parent if project else self.engine
        file = parent / "Plugins" / name / (name + ".uplugin")
        write(file, {"FileVersion": 3, "VersionName": "1.0"})
        return file

    def call(self, *args, code=0, executable=None):
        proc = subprocess.run(
            [sys.executable, "-B", str(executable or ROOT / "saki.py"), *map(str, args)],
            cwd=self.base, capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(proc.returncode, code, proc.stderr or proc.stdout)
        return proc

    def doctor(self, *args):
        text = self.call("doctor", "--engine", self.engine.parent, "--project", self.project,
                         "--json", "--no-gpu", *args).stdout
        self.assertNotIn("never_collect_this", text)
        self.assertNotIn("Private.uproject", text)
        self.assertNotIn("机位", json.dumps(json.loads(text)["inventory"], ensure_ascii=False))
        return json.loads(text)

    @staticmethod
    def routes(data):
        return {item["key"]: item for item in data["routes"]}

    def test_stock_plugins_and_ray_tracing_are_not_dlss(self):
        for name in ("Reflex", "NIS", "NeuralRendering", "HairStrands"):
            self.plugin(name)
        data = self.doctor()
        self.assertEqual(data["kind"], "static_inventory")
        self.assertFalse(data["inventory"]["gpuQueried"])
        self.assertEqual(data["inventory"]["engine"]["changelist"], "456")
        self.assertEqual(data["inventory"]["settings"],
                         {"graphicsRhi": "dx12", "rayTracing": "1", "screenPercentage": "100"})
        for feature in ("dlaa", "sr", "rr", "fg", "nr"):
            item = self.routes(data)[feature]
            self.assertEqual(item["discovery"], "not_seen")
            self.assertEqual(item["support"], "unknown")
            self.assertEqual(item["execution"], "not_measured")
            self.assertEqual(item["presentation"], "not_measured")

    def test_descriptor_and_requested_enable_do_not_prove_execution(self):
        self.plugin("DLSS")
        write(self.project, {**self.spec, "Plugins": [{"Name": "DLSS", "Enabled": True}]})
        dlaa = self.routes(self.doctor())["dlaa"]
        self.assertEqual(dlaa["discovery"], "found")
        self.assertEqual(dlaa["decision"], "check_runtime")
        self.assertEqual(dlaa["execution"], "not_measured")
        self.assertEqual(dlaa["support"], "unknown")
        self.assertEqual(dlaa["presentation"], "not_measured")

    def test_explicit_disable_and_duplicate_origins(self):
        self.plugin("DLSS")
        self.plugin("DLSS", project=True)
        write(self.project, {**self.spec, "Plugins": [{"Name": "DLSS", "Enabled": False}]})
        data = self.doctor()
        self.assertIn("duplicate_descriptors", data["inventory"]["notices"])
        self.assertEqual(self.routes(data)["dlaa"]["decision"], "declared_disabled")

    def test_requested_plugin_without_files_does_not_pass(self):
        write(self.project, {**self.spec, "Plugins": [{"Name": "DLSS", "Enabled": True}]})
        self.assertEqual(self.routes(self.doctor())["sr"]["decision"], "no_candidate")

    def test_editor_and_standalone_are_separate(self):
        self.plugin("StreamlineDLSSG")
        self.plugin("DLSSNR")
        self.assertEqual(self.routes(self.doctor())["fg"]["decision"], "requires_presentation")
        data = self.doctor("--target", "standalone", "--effect", "fg")
        self.assertEqual(data["focus"], "fg")
        self.assertEqual(self.routes(data)["fg"]["decision"], "check_runtime")
        self.assertEqual(self.routes(data)["nr"]["decision"], "access_unverified")

    def test_bad_plugin_metadata_and_external_roots_are_reported(self):
        self.plugin("DLSS").write_text("not json", encoding="utf-8")
        write(self.project, {**self.spec, "AdditionalPluginDirectories": ["../other"]})
        data = self.doctor()
        self.assertIn("invalid_descriptor", data["inventory"]["notices"])
        self.assertIn("additional_roots", data["inventory"]["notices"])
        self.assertEqual(self.routes(data)["dlaa"]["discovery"], "partial")

    def test_different_engine_requires_review(self):
        self.plugin("DLSS")
        write(self.project, {**self.spec, "EngineAssociation": "5.8"})
        self.assertEqual(self.routes(self.doctor())["sr"]["decision"], "check_host")

    def test_invalid_inputs_fail_without_success_data(self):
        for path in (self.base / "absent", self.engine):
            write(self.project, {"Plugins": [None]})
            result = self.call("doctor", "--engine", path, "--project", self.project, "--json", code=2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)

    def test_does_not_run_target_code_or_change_files(self):
        hook = self.project.parent / "Content/Python/init_unreal.py"
        hook.parent.mkdir(parents=True)
        hook.write_text("raise RuntimeError('target code must never execute')", encoding="utf-8")
        def snapshot():
            return {p.relative_to(self.base): (p.read_bytes(), p.stat().st_mtime_ns)
                    for p in self.base.rglob("*") if p.is_file()}
        before = snapshot()
        self.doctor()
        self.assertEqual(before, snapshot())

    def test_report_is_self_contained_and_two_runs_are_distinct(self):
        install = self.base / "App"
        shutil.copytree(ROOT / PLUGIN, install / PLUGIN, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(ROOT / "saki.py", install / "saki.py")
        pages = []
        for _ in range(2):
            result = self.call("report", "--engine", self.engine, "--project", self.project,
                               "--no-gpu", "--effect", "rr", executable=install / "saki.py")
            file = Path(result.stdout.strip())
            self.assertTrue(file.is_relative_to((install / "Artifacts").resolve()))
            record = json.loads(file.with_name("preflight.json").read_text(encoding="utf-8"))
            self.assertEqual(record["focus"], "rr")
            raw = file.read_text(encoding="utf-8")
            body = raw.partition('<script id="inventory" type="application/json">')[2].partition("</script>")[0]
            self.assertEqual(json.loads(body), record)
            self.assertNotIn("never_collect_this", raw)
            pages.append(file)
        self.assertNotEqual(*pages)
        self.assertTrue(pages[0].exists())
