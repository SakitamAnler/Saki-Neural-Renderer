import contextlib
from pathlib import Path
import tempfile
import unittest
import zipfile

from tools.sdk import inspect_sdk


class SdkInventory(unittest.TestCase):
    @contextlib.contextmanager
    def sample(self, files):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.zip"
            with zipfile.ZipFile(path, "w") as z:
                for key, value in files.items():
                    z.writestr("kit/" + key, value)
            yield path

    def test_interface_does_not_mean_runtime(self):
        with self.sample({"include/sl_core_types.h": "constexpr Feature kFeatureDLSS_NR = 1004;",
                          "bin/x64/sl.dlss.dll": "stub", "bin/x64/sl.dlss_nr.dll": "",
                          "bin/x64/development/sl.dlss_nr.dll": "stub",
                          "bin/arm64/sl.dlss_nr.dll": "stub"}) as path:
            report = inspect_sdk(path)
            self.assertEqual(report["headerFeatureDLSS_NR"], 1004)
            self.assertEqual(report["folders"]["production"]["nr"]["missing"], ["sl.dlss_nr.dll"])
            self.assertEqual(report["folders"]["production"]["sr"]["missing"], ["nvngx_dlss.dll"])
            self.assertEqual(report["folders"]["development"]["nr"]["present"], ["sl.dlss_nr.dll"])
            self.assertEqual(len(report["additionalNRNames"]), 1)
            self.assertFalse(report["runtimeVerified"] or report["accessVerified"])
            self.assertIsNone(report["knownRelease"])
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_declared_only_in_comment(self):
        with self.sample({"include/sl_core_types.h": "// kFeatureDLSS_NR = 1004;"}) as path:
            self.assertIsNone(inspect_sdk(path)["headerFeatureDLSS_NR"])

    def test_reject_ambiguous_archives(self):
        for docs in [{"sdk.h": ""}, {"include/sl_core_types.h": "", "include/SL_Core_Types.h": ""},
                     {"include/sl_core_types.h": "", "../bin/sl.dlss.dll": "stub"}]:
            with self.subTest(docs=docs), self.sample(docs) as path:
                with self.assertRaises(ValueError):
                    inspect_sdk(path)
