"""Summarize one UE game session. No log text, paths or user IDs leave the reader."""

import argparse
import hashlib
import json
import math
import re
import statistics
import struct
import sys
from datetime import UTC, datetime
from pathlib import Path

FEATURE = re.compile(
    r"LogDLSSNGXRHI:\s+Creating\s+NGX DLSS Feature\s+"
    r"SrcRect=\[0x0->(\d+)x(\d+)\],\s+DestRect=\[0x0->(\d+)x(\d+)\]"
)
ROW = re.compile(r"(?:LogReply|LogSakiPresent):\s+(?:Display:\s+)?(Tick=\d+\s+.*)$")
FIELDS = [
    "Tick",
    "SR",
    "FG",
    "presents",
    "focus",
    "ticks",
    "fgTicks",
    "frames",
    "Reflex",
]
RATES = ["engineHz", "slHz", "pct"]


def read_row(text):
    pairs = re.findall(r"(\w+)=([^\s,]+)", text)
    parts = dict(pairs)
    if len(parts) != len(pairs):
        raise ValueError("Duplicate field")
    row = {key: int(parts[key]) for key in FIELDS}
    row.update({key: float(parts[key]) for key in RATES})
    row["uniform"] = int(parts.get("uniform", "1"))
    n = row["ticks"]
    if (
        not all(math.isfinite(x) and x >= 0 for x in row.values())
        or n < 1
        or row["fgTicks"] > n
        or row["presents"] > 6
        or row["frames"] > 6 * n
        or row["frames"] < 2 * row["fgTicks"]
        or row["focus"] not in (0, 1)
        or row["SR"] not in (0, 1)
    ):
        raise ValueError("Invalid counters")
    return row


def feature_size(m):
    sw, sh, w, h = map(int, m.groups())
    if not (0 < sw <= w and 0 < sh <= h):
        return None
    return {"input": [sw, sh], "output": [w, h]}


def sr_matches(feature, row):
    if not feature or not row["SR"]:
        return False
    # A temporal upscaler can round its input rectangle to a tile boundary.
    scale = row["pct"] / 100
    return 0 < scale < 1 and all(
        src < dst and abs(src - scale * dst) <= max(2, 0.012 * dst)
        for src, dst in zip(feature["input"], feature["output"])
    )


def summarize(lines):
    feature = None
    sizes = []
    sr = background = single = rejected = windows = 0
    previous = None
    run = []
    segments = []

    def close_run():
        if len(run) >= 2:
            n = sum(r["ticks"] for r in run)
            shown = sum(r["frames"] for r in run)
            segments.append(
                {
                    "first_tick": run[0]["Tick"],
                    "last_tick": run[-1]["Tick"],
                    "windows": len(run),
                    "ticks": n,
                    "present_count": shown,
                    "multiplier": run[0]["presents"],
                    "engine_hz_median": round(
                        statistics.median(r["engineHz"] for r in run), 2
                    ),
                    "streamline_hz_median": round(
                        statistics.median(r["slHz"] for r in run), 2
                    ),
                    "sr_matches": all(r["matched"] for r in run),
                    "reflex_mode_nonzero": all(r["Reflex"] > 0 for r in run),
                }
            )
        run.clear()

    for line in lines:
        if (
            "LogDLSSNGXRHI:" in line
            and "Creating" in line
            and "NGX DLSS Feature" in line
        ):
            close_run()
            m = FEATURE.search(line)
            feature = feature_size(m) if m else None
            if feature and feature not in sizes:
                sizes.append(feature)
            continue
        if "Tick=" not in line or not (
            "LogReply:" in line or "LogSakiPresent:" in line
        ):
            continue
        match = ROW.search(line)
        try:
            if not match:
                raise ValueError("Missing tick")
            r = read_row(match.group(1))
        except (KeyError, ValueError, OverflowError):
            rejected += 1
            close_run()
            continue
        if previous is not None:
            if r["Tick"] <= previous:
                raise ValueError("Tick 重置或重复。请每次只传一局的运行记录。")
            if r["Tick"] - previous != r["ticks"]:
                close_run()
        previous = r["Tick"]
        windows += 1
        n, k = r["ticks"], r["presents"]
        r["matched"] = sr_matches(feature, r)
        sr += int(r["matched"])
        if not r["focus"]:
            background += 1
            single += int(k == 1 and not r["fgTicks"] and r["frames"] == n)
        # Exclude warm-up, mixed windows, stale FPS values, and lost focus.
        steady = (
            r["uniform"] == 1
            and r["focus"]
            and r["FG"]
            and k >= 2
            and n >= 5
            and n == r["fgTicks"]
            and r["frames"] == k * n
            and r["engineHz"] > 0
            and abs(r["slHz"] / r["engineHz"] - k) <= 0.15 * k
        )
        if run and (
            run[-1]["presents"] != k
            or run[-1]["FG"] != r["FG"]
            or run[-1]["matched"] != r["matched"]
        ):
            close_run()
        if steady:
            run.append(r)
        else:
            close_run()
    close_run()
    return {
        "schema": "saki.present/1",
        "size_pairs": sizes,
        "accepted_windows": windows,
        "invalid_windows": rejected,
        "sr_size_and_flag_windows": sr,
        "background_windows": background,
        "background_single_present_windows": single,
        "foreground_segments": segments,
        "sr_and_fg_observed": any(s["sr_matches"] for s in segments),
        "not_evaluated": [
            "image_quality",
            "physical_display_scanout",
            "ray_reconstruction",
            "dlss_5_neural_rendering",
            "path_tracing",
        ],
    }


TRACE = re.compile(
    r'^\[(\d{4}\.\d\d\.\d\d-\d\d\.\d\d\.\d\d:\d{3})\].*?Tracing Screenshot "'
    r'(F(\d+))" taken with size:\s*(\d+)\s*x\s*(\d+)'
)


def bind_frames(log, directory, interval, report):
    """Link the original UE captures to a single session. This is not an image quality test."""
    start, end = interval
    if not (0 <= start <= end <= start + 99999):
        raise ValueError("请提供连续的起止帧号，最多十万帧。")
    if (
        len(report["size_pairs"]) != 1
        or not report["accepted_windows"]
        or report["sr_size_and_flag_windows"] != report["accepted_windows"]
        or report["invalid_windows"]
    ):
        raise ValueError(
            "该局无法确认同一组超分尺寸。请保留普通统计，或使用稳定的单局日志。"
        )
    target = report["size_pairs"][0]["output"]
    files = {}
    previous = None
    pending = False
    active = None
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            if (
                "LogDLSSNGXRHI:" in line
                and "Creating" in line
                and "NGX DLSS Feature" in line
            ):
                if pending:
                    raise ValueError("截图与计数之间重新创建了超分资源")
                match = FEATURE.search(line)
                active = feature_size(match) if match else None
                previous = None
                continue
            sample = ROW.search(line)
            if sample:
                row = read_row(sample.group(1))
                if pending and (
                    row["Tick"] - previous != row["ticks"]
                    or not sr_matches(active, row)
                ):
                    raise ValueError("截图所在的测量窗口不连续，无法关联超分")
                previous = row["Tick"] if sr_matches(active, row) else None
                # Stay inside the measured interval between screenshots, including
                # intermediate windows that contain no screenshot of their own.
                if len(files) == end - start + 1:
                    pending = False
                continue
            hit = TRACE.search(line)
            if not hit:
                continue
            time, stem, number, w, h = hit.groups()
            n = int(number)
            if not start <= n <= end:
                continue
            if (
                previous is None
                or n != start + len(files)
                or [int(w), int(h)] != target
            ):
                raise ValueError(f"{stem} 的顺序、测量区间或尺寸不匹配。")
            stamp = (
                datetime.strptime(time, "%Y.%m.%d-%H.%M.%S:%f")
                .replace(tzinfo=UTC)
                .timestamp()
            )
            path = directory / (stem + ".png")
            # Allow a two-second timestamp quantum and two seconds for a slow disk flush.
            if not -2 <= path.stat().st_mtime - stamp <= 4:
                raise ValueError(
                    f"{stem} 的写入时间不符。请从同次运行的原始截图目录生成报告。"
                )
            with path.open("rb") as png:
                head = png.read(24)
                if (
                    len(head) != 24
                    or head[:8] != b"\x89PNG\r\n\x1a\n"
                    or head[12:16] != b"IHDR"
                    or list(struct.unpack(">II", head[16:24])) != target
                ):
                    raise ValueError(f"{stem} 的 PNG 头部尺寸与记录不符。")
                png.seek(-12, 2)
                if png.read() != b"\0\0\0\0IEND\xaeB\x60\x82":
                    raise ValueError(f"{stem} 的 PNG 不完整")
                png.seek(0)
                sha = hashlib.sha256()
                for chunk in iter(lambda: png.read(1024 * 1024), b""):
                    sha.update(chunk)
            files[str(n)] = sha.hexdigest()
            pending = True
    if len(files) != end - start + 1 or pending:
        raise ValueError(
            "找不到完整的截图区间或末帧后的呈现记录。需带 UTC 时间的 UE 截图日志。"
        )
    return {
        "schema": "saki.capture/1",
        "frames": files,
        "method": "ue_trace_utc_png_sha256",
    }


def main(argv=None):
    p = argparse.ArgumentParser(
        description="检查 UE 日志里的 DLSS 输入尺寸与前台呈现计数。"
    )
    p.add_argument("--engine", help=argparse.SUPPRESS)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--log", type=Path, help="一局 UTF-8 日志，需含逐段呈现计数")
    src.add_argument("--demo", action="store_true", help="使用随附的合成记录练习读数")
    p.add_argument("--out", type=Path, help="另存统计 JSON，拒绝覆盖")
    p.add_argument(
        "--require-pair",
        action="store_true",
        help="没有连续的 SR 与 FG 联合观察时返回 1",
    )
    p.add_argument(
        "--captures",
        type=Path,
        help="同一局 UE 原始 F序号.png 所在目录，供影片署名核对",
    )
    p.add_argument(
        "--frames", type=int, nargs=2, metavar=("FIRST", "LAST"), help="含起止帧"
    )
    args = p.parse_args(argv)
    if bool(args.captures) != bool(args.frames) or (args.demo and args.captures):
        p.error("--captures 与 --frames 需搭配真实 --log 使用")
    path = (
        Path(__file__).resolve().parents[1] / "examples" / "session.txt"
        if args.demo
        else args.log
    )
    with path.open("r", encoding="utf-8-sig", errors="replace") as f:
        report = summarize(f)
    report["input_kind"] = "synthetic" if args.demo else "user_log"
    if args.captures:
        report["capture"] = bind_frames(path, args.captures, args.frames, report)
    body = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as f:
            f.write(body + "\n")
    print(body)
    return int(args.require_pair and not report["sr_and_fg_observed"])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        sys.exit(f"evidence / {exc}")
