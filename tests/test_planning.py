"""Keep the published plan executable without touching a remote issue tracker."""

from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class PlanningTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        shutil.copyfile(ROOT / "saki.py", self.root / "saki.py")
        for name in ("tools", "Lab/Plugins/SakiProbe/Content/Python"):
            shutil.copytree(ROOT / name, self.root / name, ignore=shutil.ignore_patterns("__pycache__"))
        self.tasks = self.root / ".scratch/renderer/issues"
        self.decisions = self.root / ".scratch/decisions/issues"
        self.tasks.mkdir(parents=True)
        self.decisions.mkdir(parents=True)
        self.decision = self.decisions / "01-platform.md"
        self.decision.write_text(
            "# Platform\n\nType: task\nStatus: open\nBlocked by: -\n\n## Question\n\nSupported?", encoding="utf-8")
        self.first = self.tasks / "01-host.md"
        self.second = self.tasks / "02-real.md"
        self.task(self.first, "Host")
        self.task(self.second, "Runtime", parent="01", decision="01")

    def task(self, path, name, parent="-", decision="-", status="ready-for-agent", evidence=""):
        path.write_text(
            f"# {name}\n\nStatus: {status}\nBlocked by: {parent}\nRequires decision: {decision}\n\n"
            f"## Acceptance criteria\n\n- [{'x' if status == 'done' else ' '}] Output\n\n{evidence}",
            encoding="utf-8")

    def queue(self, code=0):
        proc = subprocess.run([sys.executable, "-B", str(self.root / "saki.py"), "next"],
                              cwd=self.root, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(proc.returncode, code, proc.stderr)
        return proc.stdout

    def test_ready_work_needs_both_completions(self):
        start = self.queue()
        self.assertIn("Host", start)
        self.assertIn("Platform", start)
        self.assertNotIn("Runtime", start)
        self.task(self.first, "Host", status="done", evidence="## Evidence\n\nReport")
        self.assertNotIn("Runtime", self.queue())
        self.decision.write_text(
            "# Platform\n\nType: task\nStatus: resolved\nBlocked by: -\n\n## Answer\n\nSupported.",
            encoding="utf-8")
        self.assertIn("Runtime", self.queue())

    def test_rejects_missing_dependency_and_forward_edge(self):
        for parent in ("99", "02", "01"):
            with self.subTest(parent=parent):
                self.task(self.first, "Host", parent=parent)
                self.assertEqual(self.queue(2), "")

    def test_status_cannot_close_without_evidence(self):
        self.task(self.first, "Host", status="done")
        self.queue(2)

    def test_unresolved_decision_cannot_close_work(self):
        self.task(self.first, "Host", decision="01", status="done", evidence="## Evidence\n\nReport")
        self.queue(2)

    def test_needs_info_is_not_ready(self):
        self.task(self.first, "Host", status="needs-info")
        self.assertNotIn("Host", self.queue())

    def test_duplicate_ids_are_rejected(self):
        self.task(self.tasks / "01-other.md", "Other")
        self.queue(2)


class CheckoutTests(unittest.TestCase):
    def test_published_ticket_graph(self):
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "saki.py"), "next"],
                              cwd=ROOT, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_local_markdown_targets_exist_with_exact_case(self):
        docs = list(ROOT.glob("*.md"))
        for folder in ("docs", ".agents", ".scratch"):
            docs.extend((ROOT / folder).rglob("*.md"))
        self.assertTrue(docs)
        for file in docs:
            content = file.read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)\n]+)\)", content):
                ref = urlsplit(link)
                if ref.scheme or not ref.path:
                    continue
                with self.subTest(file=file.relative_to(ROOT), link=link):
                    target = file.parent
                    for part in Path(unquote(ref.path)).parts:
                        if part == "..":
                            target = target.parent
                        else:
                            self.assertIn(part, {p.name for p in target.iterdir()})
                            target = target / part
                    self.assertTrue(target.resolve().is_relative_to(ROOT))

    def test_optional_dependencies_are_ignored(self):
        if not shutil.which("git") or not (ROOT / ".git").exists():
            self.skipTest("Git checkout unavailable")
        samples = [
            "Lab/Plugins/DLSS/DLSS.uplugin", "Lab/Content/Character.uasset",
            "Lab/Plugins/SakiProbe/Binaries/Win64/feature.dll", "Lab/Saved/Saki/example/preflight.json",
            "Artifacts/example/index.html", "Local/system.json", "Local/character.abc",
        ]
        result = subprocess.run(["git", "check-ignore", "--no-index", *samples], cwd=ROOT,
                                capture_output=True, encoding="utf-8", timeout=8)
        self.assertEqual(set(result.stdout.splitlines()), set(samples), result.stderr)
