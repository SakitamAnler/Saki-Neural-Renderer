import hashlib
import json
import os
import runpy
import struct
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/saki-nvidia"
N = runpy.run_path(str(SKILL / "scripts/evidence.py"))
VERIFY = runpy.run_path(str(ROOT / "skills/saki-verify/scripts/verify.py"))["verify"]
FEATURE, WARM, FIRST, SECOND, BACKGROUND = (
    (SKILL / "examples/session.txt").read_text(encoding="utf8").splitlines()[1:]
)


class Capture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="capture ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.log = self.root / "game.log"
        self.photo = self.root / "F034.png"
        self.photo.write_bytes(
            b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"
            + struct.pack(">II", 1920, 1080)
            + b"\0\0\0\0IEND\xaeB\x60\x82"
        )
        self.utc = datetime(2026, 1, 1, tzinfo=UTC).timestamp()
        self.touch()
        self.line = '[2026.01.01-00.00.00:000][  3]Log: Tracing Screenshot "F034" taken with size: 1920 x 1080'
        self.rows = [FEATURE, WARM, FIRST, self.line, SECOND, BACKGROUND]

    def touch(self, offset=0):
        os.utime(self.photo, (self.utc, self.utc + offset))

    def bind(self, rows):
        self.log.write_text("\n".join(rows), encoding="utf8")
        data = N["summarize"](rows)
        data.update(input_kind="user_log")
        data["capture"] = N["bind_frames"](self.log, self.root, [34, 34], data)
        return data

    def test_hash_matches_original_but_refuses_replacement(self):
        data = self.bind(self.rows)
        self.assertEqual(
            data["capture"]["frames"]["34"],
            hashlib.sha256(self.photo.read_bytes()).hexdigest(),
        )
        report = self.root / "proof.json"
        report.write_text(json.dumps(data), encoding="utf8")
        out = VERIFY(report, against=self.root)
        self.assertEqual(out["observed"]["cross_check"]["capture_hashes_matched"], 1)
        self.photo.write_bytes(self.photo.read_bytes() + b"?")
        with self.assertRaises(ValueError):
            VERIFY(report, against=self.root)

    def test_must_be_bracketed_by_same_session_and_contiguous_ticks(self):
        invalid = [
            self.rows[:4],
            [FEATURE, self.line, FIRST, SECOND],
            [FEATURE, FIRST, self.line, SECOND.replace("Tick=91", "Tick=9000")],
            [FEATURE, FIRST, self.line, FEATURE, SECOND],
            [FEATURE, FIRST, self.line, self.line, SECOND],
            [FEATURE, FIRST, self.line.replace("1080", "720"), SECOND],
        ]
        for rows in invalid:
            with self.subTest(end=rows[-1][:50]), self.assertRaises(ValueError):
                self.bind(rows)

    def test_no_gap_or_recreated_feature_between_bracketed_photos(self):
        extra = self.root / "F035.png"
        extra.write_bytes(self.photo.read_bytes())
        os.utime(extra, (self.utc, self.utc))

        def pair(tick, feature):
            rows = (
                self.rows[:-1]
                + ([FEATURE] if feature else [])
                + [
                    SECOND.replace("Tick=91", f"Tick={tick}"),
                    self.line.replace("034", "035"),
                    SECOND.replace("Tick=91", f"Tick={tick + 30}"),
                ]
            )
            self.log.write_text("\n".join(rows), encoding="utf8")
            return N["bind_frames"](self.log, self.root, [34, 35], N["summarize"](rows))

        self.assertEqual(len(pair(121, False)["frames"]), 2)
        with self.assertRaises(ValueError):
            pair(900, False)
        with self.assertRaises(ValueError):
            pair(121, True)

    def test_foreground_flags_fit_non_sr_window_count(self):
        data = N["summarize"](self.rows)
        data.update(input_kind="synthetic", sr_and_fg_observed=False)
        self.assertEqual(data["accepted_windows"], data["sr_size_and_flag_windows"])
        data["foreground_segments"][0]["sr_matches"] = False
        report = self.root / "bad.json"
        report.write_text(json.dumps(data), encoding="utf8")
        with self.assertRaises(ValueError):
            VERIFY(report)

    def test_stale_or_incomplete_files_and_false_claims(self):
        self.touch(11)
        with self.assertRaises(ValueError):
            self.bind(self.rows)
        self.touch()
        d = self.bind(self.rows)
        path = self.root / "session.json"
        for patch in (
            {"input_kind": "synthetic"},
            {"invalid_windows": 1},
            {"sr_and_fg_observed": False},
        ):
            path.write_text(json.dumps({**d, **patch}), encoding="utf8")
            with self.assertRaises(ValueError):
                VERIFY(path)
        self.photo.write_bytes(self.photo.read_bytes()[:-12])
        self.touch()
        with self.assertRaises(ValueError):
            self.bind(self.rows)
