"""Verify one exported artifact on disk, without starting Blender or an engine."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(items):
    data = {}
    for k, v in items:
        need(k not in data, f"重复的 JSON 字段 {k}")
        data[k] = v
    return data


def read(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig"),
        object_pairs_hook=unique,
        parse_constant=lambda t: need(False, "无效数值 " + t),
    )


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def match(path, expected):
    need(digest(path) == expected, f"{path.name} 与本次报告的 SHA-256 不一致")


def positive(x):
    return type(x) is int and x > 0


def pixel_size(size):
    return isinstance(size, list) and len(size) == 2 and all(positive(n) for n in size)


def png(path):
    with path.open("rb") as f:
        h = f.read(24)
        need(
            len(h) == 24 and h[:8] == b"\x89PNG\r\n\x1a\n" and h[12:16] == b"IHDR",
            f"{path.name} 的 PNG 头不完整",
        )
        f.seek(-12, 2)
        need(f.read() == b"\0\0\0\0IEND\xaeB\x60\x82", f"{path.name} 被截断")
    return list(struct.unpack(">II", h[16:]))


def shot(folder, d):
    rows = {r["pass"]: r for r in d["shots"]}
    mode = d.get(
        "mode",
        "sample"
        if "clay" in rows or (folder / "SM_SakiCamera.fbx").is_file()
        else "render",
    )
    expected = {"raw", "filtered", "beauty"}
    if mode == "sample":
        expected.add("clay")
    need(
        mode in {"sample", "render"}
        and len(rows) == len(d["shots"])
        and set(rows) == expected,
        "渲染阶段与样件或实拍记录不符",
    )
    for name, row in rows.items():
        file = folder / (name + ".png")
        match(file, row["sha256"])
        need(png(file) == d["resolution"], "成图尺寸不一致")
        obs = row["observed"]
        need(
            obs["samples"] == row["samples"]
            and positive(row["samples"])
            and obs["pathTracingOn"],
            "样本或渲染设备记录不符",
        )
        if d["deviceRequest"] == "optix":
            need(
                "(OptiX)" in obs["pathTracingOn"]
                and obs.get("hardwareRayTracing") == "On",
                "缺少硬件追踪记录",
            )
        else:
            need(
                d["deviceRequest"] == "cpu" and "(CPU)" in obs["pathTracingOn"],
                "渲染设备不符",
            )
        if name == "raw":
            need(
                not obs.get("filterReported")
                and not obs.get("denoisingOn")
                and obs.get("filterSeconds") is None,
                "原始图出现降噪记录",
            )
        else:
            want = {"OPENIMAGEDENOISE": "OpenImageDenoise", "OPTIX": "OptiX"}.get(
                row["filterRequest"]
            )
            elapsed = obs.get("filterSeconds")
            backend = "(OptiX)" if d["deviceRequest"] == "optix" else "(CPU)"
            need(
                backend in (obs.get("denoisingOn") or "")
                and want == ("OptiX" if backend == "(OptiX)" else "OpenImageDenoise"),
                "设备与降噪器不匹配",
            )
            need(
                want
                and obs.get("filterReported") == want
                and obs.get("denoisingOn")
                and type(elapsed) in (int, float)
                and math.isfinite(elapsed)
                and (elapsed > 0 if want == "OptiX" else elapsed >= 0),
                "降噪器、耗时或设备缺少实测记录",
            )
    a, b = rows["raw"], rows["filtered"]
    need(
        a["samples"] == b["samples"]
        and a["filterRequest"] == "OFF"
        and b["filterRequest"] != "OFF"
        and a["observed"]["pathTracingOn"] == b["observed"]["pathTracingOn"],
        "降噪对照的设备、采样或开关失配",
    )
    need(
        read(folder / "asset.json")["blendSha256"] == d["blendSha256"], "来自不同源模型"
    )
    return {
        "size": d["resolution"],
        "passes": list(rows),
        "paired_samples": a["samples"],
    }, ["未重跑相机、设备与 Cycles 日志"]


def asset(folder, d):
    sha = d.get("blendSha256")
    need(
        isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha),
        "资产记录中的源工程摘要无效",
    )
    need(
        isinstance(d["scene"], str)
        and d["scene"]
        and type(d["frame"]) is int
        and type(d["unitScale"]) in (int, float)
        and math.isfinite(d["unitScale"])
        and d["unitScale"] > 0,
        "场景、帧号或单位无效",
    )
    names = set()
    for group, fields in [
        ("meshObjects", ("triangles", "vertices")),
        ("curves", ("nonemptyCurves",)),
        ("armatures", ("bones",)),
    ]:
        need(isinstance(d[group], list), "缺少对象列表 " + group)
        for row in d[group]:
            need(
                isinstance(row["name"], str)
                and row["name"].strip()
                and row["name"] not in names,
                "重复或无效的对象名",
            )
            names.add(row["name"])
            need(
                all(type(row[k]) is int and row[k] >= 0 for k in fields),
                "对象统计无效 " + row["name"],
            )
    total = sum(m["triangles"] for m in d["meshObjects"])
    need(
        type(d["triangles"]) is int and total == d["triangles"],
        "三角面总数与各网格之和不符",
    )
    notes = ["核对清单内部与摘要格式，未重新打开源工程"]
    if not names:
        notes.append("当前视图层没有可见网格、曲线或骨架")
    if not d.get("camera"):
        notes.append("当前场景没有活动相机")
    return {"objects": len(names), "triangles": total, "source_sha256": sha}, notes


def views(folder, d):
    axes = {
        "front": (0, -1, 0),
        "quarter": (0.72, -1, 0.1),
        "side": (1, 0, 0),
        "back": (0, 1, 0),
        "top": (0, -0.56, 1),
        "low": (-0.7, -1, -0.48),
    }
    labels = set(axes)
    scale = d["orthoScale"]
    need(
        set(d["directions"]) == labels
        and type(scale) in (int, float)
        and math.isfinite(scale)
        and scale > 0,
        "白模角度或比例不完整",
    )
    for label, reference in axes.items():
        direction = d["directions"][label]
        need(
            isinstance(direction, list)
            and len(direction) == 3
            and all(type(x) in (int, float) and math.isfinite(x) for x in direction)
            and math.hypot(*direction) > 0
            and math.isfinite(math.hypot(*direction))
            and math.dist(
                [x / math.hypot(*direction) for x in direction],
                [x / math.hypot(*reference) for x in reference],
            )
            < 1e-5,
            "白模机位方向不符 " + label,
        )
    groups = ["full", "under"] if d["peeled"] else ["full"]
    sizes = [png(folder / f"{k}-{a}.png") for a in labels for k in groups]
    need(all(s == sizes[0] for s in sizes), "视图画幅不同")
    return {"views": len(sizes), "size": sizes[0], "paired": len(groups) == 2}, [
        "仅核对 PNG 结构和尺寸，轮廓、穿插与遮挡要看画面"
    ]


def groom(folder, d):
    check = {"strands": 0, "guides": 0, "render_points": 0, "guide_points": 0}
    path = folder / "groom.payload"
    match(path, d["payload_sha256"])
    need(1 <= len(d["zones"]) <= 8 and d["payload_unit"] == "cm", "分组数或单位错误")
    pending = []
    with path.open("rb") as f:
        need(
            struct.unpack("<ii", f.read(8)) == (20261229, len(d["zones"]) * 2),
            "毛发文件头与分组不符",
        )
        for i, r in enumerate(d["zones"]):
            k = r["samples"]
            need(r["group"] == i and positive(k) and 3 <= k <= 255, "分区或采样无效")
            need(r["guides"] <= r["strands"], "导向线过多")
            for j, (name, key) in enumerate(
                [("strands", "render_points"), ("guides", "guide_points")]
            ):
                n = r[name]
                need(
                    positive(n)
                    and n * k <= 10000000
                    and struct.unpack("<4i", f.read(16)) == (i, j, n, k),
                    "发丝、导向线或点数与数据不符",
                )
                check[name] += n
                check[key] += n * k
                f.seek(n * (7 * k + 2) * 4, 1)
            if not r["proxy_count"]:
                pending.append(i)
                need(r["remaining_hits"] is None, "没有碰撞代理却标记已检查")
            else:
                need(r["remaining_hits"] == 0, "仍有静态接触")
            need(0 <= r["max_root_drift_mm"] <= 0.001, "锁定发根发生额外移动")
        need(
            f.tell() == path.stat().st_size and check == d["totals"],
            "发束总计或数据长度不符",
        )
    if "alembic_readback" in d:
        expected = "OK render={} guides={} points={}".format(
            check["strands"],
            check["guides"],
            check["render_points"] + check["guide_points"],
        )
        need(
            d["alembic_readback"] == expected
            and (folder / "Groom.abc").stat().st_size > 0,
            "Alembic 扩展文件或计数有误",
        )
    if d.get("blender_reopened"):
        need((folder / "Groom.blend").stat().st_size > 0, "缺少已重开的 Blender 副本")
        if "blend_sha256" in d:
            match(folder / "Groom.blend", d["blend_sha256"])
    if "study" in d:
        study = d["study"]
        need(
            d.get("blender_reopened")
            and sha256_string(d.get("blend_sha256"))
            and study["from_payload"] == d["payload_sha256"]
            and study["collections"] == ["Cards", "Guides", "Strands"]
            and study["frames"] == [1, 120],
            "试拍工程与发束或分层约定不符",
        )
        match(folder / "Study.blend", study["sha256"])
    if "ue_import" in d:
        ue = d["ue_import"]
        need(
            not ue.get("failed") and ue.get("groups_checked") == len(d["zones"]),
            "UE 导入失败或分区不齐",
        )
        imported = read(folder / "ue-groups.json")
        groups = imported["groups"]
        for zone, entry in zip(d["zones"], groups, strict=True):
            pad = entry["end_pad"]
            need(
                (pad == 0 or (pad == 1 and imported["triangle_strips"] > 0))
                and entry["group_index"] == zone["group"]
                and entry["num_curves"] == zone["strands"]
                and entry["num_guides"] == zone["guides"]
                and entry["num_curve_vertices"]
                == zone["strands"] * (zone["samples"] + pad)
                and entry["num_guide_vertices"] == zone["guides"] * zone["samples"],
                "UE 曲线数和末端采样不符",
            )
        need(
            ue["render_end_padding_zones"] == sum(g["end_pad"] for g in groups),
            "UE 末端补点组数不符",
        )
    return {
        **check,
        "groups_without_proxy": pending,
        "import_report": "ue_import" in d,
    }, ["数目与静态代理不能证明皮肤绑定、动态避让或引擎画质"]


def performance_identity(d):
    need(
        d.get("source")
        in (
            "user",
            "authored-demo",
            "engine-sample-audio",
            "engine-sample-mono",
            "synthetic",
        )
        and d.get("near_eye_actor_side") in ("R", "L")
        and type(d.get("flip_x")) is bool,
        "表演来源、近眼或水平方向约定无效",
    )
    return d["source"], d["near_eye_actor_side"], d["flip_x"]


def transfer(folder, d):
    performance_identity(d)
    dest = folder / "performance.blend"
    match(dest, d["blend_sha256"])
    need(
        isinstance(d["take_sha256"], str)
        and re.fullmatch("[0-9a-f]{64}", d["take_sha256"]),
        "来源表演摘要无效",
    )
    need(
        all(
            type(d[k]) in (int, float) and math.isfinite(d[k]) and d[k] > 0
            for k in ["fps", "source_fps"]
        )
        and positive(d["source_frames"])
        and all(type(d[k]) is int for k in ["start", "end", "feather"]),
        "移植时间基准错误",
    )
    count = d["end"] - d["start"] + 1
    need(
        count == max(1, round(d["source_frames"] * d["fps"] / d["source_fps"]))
        and 0 <= 2 * d["feather"] < count,
        "移植时间范围或帧率不符",
    )
    need(
        type(d["max_reopen_error"]) in (int, float)
        and 0 <= d["max_reopen_error"] <= 1e-5,
        "保存后曲线误差过大",
    )
    seen = set()
    clipped = 0
    for b in d["bindings"]:
        key = b["object"], b["key"]
        need(
            b["from"]
            in ("NearLid", "FarLid", "SightX", "SightZ", "Brow", "Lips", "Smile")
            and key not in seen
            and all(isinstance(x, str) and x for x in key),
            "重复或无效的表情映射",
        )
        need(
            type(b["clipped"]) is int
            and 0 <= b["clipped"] <= count
            and all(
                type(b[k]) in (int, float) and math.isfinite(b[k])
                for k in ("minimum", "maximum")
            )
            and b["minimum"] <= b["maximum"],
            "形态键范围错误",
        )
        clipped += b["clipped"]
        seen.add(key)
    need(seen, "没有绑定目标")
    notes = ["核对副本哈希与移植记录，未重新进入 Blender。需另看睫毛、眼睑和嘴唇联动"]
    if clipped:
        notes.append("存在被目标滑块截断的值，请检查倍率和形态键范围")
    return {"frames": count, "bindings": len(seen), "clipped_values": clipped}, notes


def performance(folder, d):
    need(d.get("schema") == "saki.performance/1", "来源表演记录类型不符")
    performance_identity(d)
    path = folder / "performance.bin"
    match(path, d["sha256"])
    names = ["NearLid", "FarLid", "SightX", "SightZ", "Brow", "Lips", "Smile"]
    n, rate = d["frames"], d["fps"]
    need(
        positive(n)
        and 0 < rate <= 480
        and math.isclose(n / rate, d["duration_seconds"]),
        "表演时间基准错误",
    )
    with (
        path.open("rb") as f,
        (folder / "controls.csv").open(encoding="utf-8-sig", newline="") as fp,
    ):
        tag, size, fps, ch = struct.unpack("<4sIfI", f.read(16))
        need(
            tag == b"SKA1"
            and size == n
            and ch == 7
            and math.isclose(fps, rate, rel_tol=1e-6),
            "表演头部或帧率不符",
        )
        reader = csv.reader(fp)
        need(
            d["targets"] == names and next(reader, []) == ["sample", "seconds", *names],
            "七通道顺序不符",
        )
        limits = [[float("inf"), -float("inf")] for _ in names]
        for i, row in zip(range(n), reader, strict=True):
            need(
                len(row) == 9
                and int(row[0]) == i + 1
                and abs(float(row[1]) - i / rate) < 1e-7,
                "CSV 时间轴不是连续等间距采样",
            )
            for j, (a, b) in enumerate(
                zip(struct.unpack("<7f", f.read(28)), row[2:], strict=True)
            ):
                need(
                    math.isfinite(a) and abs(a - float(b)) < 2e-6,
                    f"第 {i + 1} 帧与运行时数据不符",
                )
                limits[j] = [min(a, limits[j][0]), max(a, limits[j][1])]
        need(not f.read(1), "表演数据尾部有多余内容")
        for name, values in zip(names, limits, strict=True):
            need(
                all(
                    abs(x - y) < 2e-6
                    for x, y in zip(d["range"][name], values, strict=True)
                ),
                "通道范围不符",
            )
    return {
        "frames": n,
        "fps": rate,
        "source": d["source"],
        "actor_near_eye": d["near_eye_actor_side"],
    }, ["仍需在目标绑定上验左右眼、嘴角和表情"]


def present(folder, d):
    n = d["accepted_windows"]
    need(
        positive(n)
        and 0 <= d["sr_size_and_flag_windows"] <= n
        and d["invalid_windows"] == 0,
        "无有效测量或存在无效窗口",
    )
    need(d["input_kind"] in ("synthetic", "user_log"), "缺少测量来源")
    segments = d["foreground_segments"]
    matched = d["sr_size_and_flag_windows"]
    bg = d["background_windows"]
    need(
        0 <= d["background_single_present_windows"] <= bg <= n
        and sum(row["windows"] for row in segments) <= n - bg
        and all(
            type(row["sr_matches"]) is bool and positive(row["windows"])
            for row in segments
        )
        and sum(row["windows"] for row in segments if row["sr_matches"]) <= matched
        and sum(row["windows"] for row in segments if not row["sr_matches"])
        <= n - matched,
        "有效窗口与分段总量不符",
    )
    need(
        not matched
        or any(
            pixel_size(p["input"])
            and pixel_size(p["output"])
            and all(a < b for a, b in zip(p["input"], p["output"], strict=True))
            for p in d["size_pairs"]
        ),
        "缺少支持超分的尺寸记录",
    )
    last = -1
    for row in segments:
        need(
            last < row["first_tick"] < row["last_tick"]
            and row["last_tick"] - row["first_tick"] < row["ticks"],
            "前台区间重叠或存在缺口",
        )
        last = row["last_tick"]
        need(
            row["windows"] >= 2
            and row["ticks"] >= 5 * row["windows"]
            and 2 <= row["multiplier"] <= 6
            and row["present_count"] == row["ticks"] * row["multiplier"],
            "前台呈现计数不符",
        )
    need(
        d["sr_and_fg_observed"] == any(s["sr_matches"] for s in segments),
        "联合观察与前台区间矛盾",
    )
    if "capture" in d:
        proof = d["capture"]
        need(
            d["input_kind"] == "user_log"
            and matched == n
            and len(d["size_pairs"]) == 1
            and proof["schema"] == "saki.capture/1"
            and proof["method"] == "ue_trace_utc_png_sha256",
            "原图记录缺少单局超分证据",
        )
        frames = proof["frames"]
        need(
            isinstance(frames, dict)
            and 0 < len(frames) <= 100000
            and all(
                re.fullmatch(r"0|[1-9][0-9]{0,11}", k) and sha256_string(v)
                for k, v in frames.items()
            ),
            "原图绑定记录格式错误",
        )
        indices = sorted(map(int, frames))
        need(indices[-1] - indices[0] + 1 == len(frames), "绑定的帧号不连续")
    return {
        "input": d["input_kind"],
        "windows": n,
        "foreground_segments": len(segments),
        "joint_observation_in_report": d["sr_and_fg_observed"],
    }, ["仅检查统计自洽，未重读原始日志或证明屏幕扫描、DLSS 5 与图像质量"]


def webp(path):
    """Read RIFF chunk sizes and animation timing without loading all frames."""
    width = height = duration = count = 0
    loop = None
    end = path.stat().st_size
    with path.open("rb") as f:
        tag, n, form = struct.unpack("<4sI4s", f.read(12))
        need((tag, form, n + 8) == (b"RIFF", b"WEBP", end), "WebP 文件长度错误")
        while f.tell() < end:
            kind, size = struct.unpack("<4sI", f.read(8))
            nxt = f.tell() + size + (size & 1)
            need(nxt <= end, "WebP 数据块被截断")
            data = f.read(min(size, 16))

            def u24(start, data=data):
                need(start + 3 <= len(data), "WebP 缺字段")
                return int.from_bytes(data[start : start + 3], "little")

            if kind == b"VP8X":
                width, height = u24(4) + 1, u24(7) + 1
            elif kind == b"ANIM":
                need(len(data) >= 6, "缺少循环数据")
                loop = int.from_bytes(data[4:6], "little")
            elif kind == b"ANMF":
                need(size > 16 and u24(12) > 0, "无效的 WebP 帧时长")
                duration += u24(12)
                count += 1
            elif kind == b"VP8 " and not width:
                need(data[3:6] == b"\x9d\x01\x2a", "静态图帧头错误")
                width, height = (v & 16383 for v in struct.unpack("<HH", data[6:10]))
            elif kind == b"VP8L" and not width:
                bits = int.from_bytes(data[1:5], "little")
                width, height = 1 + (bits & 16383), 1 + ((bits >> 14) & 16383)
            f.seek(nxt)
    need(width and height, "WebP 缺少尺寸")
    return [width, height], count, duration, loop


def presentation_clock(lines, frames, fps):
    """Check integer presentation timestamps, independent of the header's average fps."""
    config = re.compile(rb"config in time_base:\s*(\d+)/(\d+)")
    sample = re.compile(rb"\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s")
    base = None
    seen = 0
    previous = -1
    for line in lines:
        if b"Parsed_showinfo_" not in line:
            continue
        if m := config.search(line):
            num, den = map(int, m.groups())
            need(num > 0 and den >= fps * num, "视频时间基准不足以表示帧率")
            need(base is None or base == (num, den), "视频中途改变时间基准")
            base = num, den
        elif m := sample.search(line):
            index, pts = map(int, m.groups())
            need(
                base and index == seen and pts > previous,
                f"第 {seen + 1} 帧时间戳缺失、重复或倒序",
            )
            # A file time base may only approximate the intended integer fps.
            error = abs(pts * base[0] * fps - index * base[1])
            need(2 * error <= base[0] * fps, f"第 {seen + 1} 帧播放时间偏离固定帧率")
            previous = pts
            seen += 1
    need(seen == frames and base is not None, "FFmpeg 未提供完整的逐帧时间戳")
    return {"timestamps": seen, "time_base": list(base)}


def decode(path, w, h, n, fps, ffmpeg):
    if not ffmpeg:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            try:
                from imageio_ffmpeg import get_ffmpeg_exe
            except ImportError as e:
                raise ValueError(
                    "用 --ffmpeg 指定本机 FFmpeg 或安装 imageio-ffmpeg"
                ) from e
            ffmpeg = get_ffmpeg_exe()
    cmd = [
        str(ffmpeg),
        "-hide_banner",
        "-nostdin",
        "-xerror",
        "-nostats",
        "-threads",
        "3",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-vf",
        "scale=128:54:flags=area,format=gray,showinfo=checksum=0",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    with tempfile.TemporaryFile() as log:
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log) as proc:
            first = prev = None
            actual = 0
            peak = 0.0
            where = 0
            while frame := proc.stdout.read(128 * 54):
                if len(frame) != 128 * 54:
                    proc.kill()
                    raise ValueError("FFmpeg 输出了残帧")
                if prev is not None:
                    diff = delta(prev, frame)
                    if diff > peak:
                        peak, where = diff, actual
                else:
                    first = frame
                prev = frame
                actual += 1
        log.seek(0)
        stream = log.read(64000).decode("utf-8", "replace").split("Stream mapping:")[0]
        need(not proc.returncode and actual == n and actual > 0, "解码失败或帧数不符")
        need(
            "Audio:" not in stream
            and "Video: h264" in stream
            and re.search(rf"\b{w}x{h}\b", stream)
            and re.search(rf"(?<![.\d]){fps}(?:\.0+)? fps\b", stream),
            "音轨、编码、帧率或尺寸不符",
        )
        log.seek(0)
        clock = presentation_clock(log, actual, fps)
    return {
        **clock,
        "decoded": actual,
        "peak_output_frame_one_based": where + 1,
        "peak_delta": round(peak, 3),
        "loop_delta": round(delta(prev, first), 3),
    }


def delta(a, b):
    return sum(abs(x - y) for x, y in zip(a, b, strict=True)) / len(a)


def plate_motion(spread, timeline):
    """Recompute peak travel, acceleration and landing from the saved camera projections."""
    tracks = spread["anchor_tracks"]
    first = next(
        (i for i, (kind, _) in enumerate(timeline, 1) if kind == "spread"), None
    )
    n = sum(kind == "spread" for kind, _ in timeline)
    need(
        n >= 4 and positive(tracks["first_output"]) and tracks["first_output"] == first,
        "速度图与分层时间表不一致",
    )

    def pair(v):
        return (
            isinstance(v, list)
            and len(v) == 2
            and all(type(x) in (int, float) and math.isfinite(x) for x in v)
        )

    need(
        pair(tracks["target"])
        and all(
            isinstance(items, list) and len(items) == 3
            for items in (tracks["names"], tracks["xy"], spread["screen_motion"])
        )
        and all(isinstance(label, str) and label.strip() for label in tracks["names"]),
        "缺少三层锚点或展板名",
    )
    speed = [0.0] * n
    for path, recorded in zip(tracks["xy"], spread["screen_motion"], strict=True):
        need(len(path) == n and all(map(pair, path)), "展板轨迹长度或坐标错误")
        vx, vy = [], []
        for k, (a, b) in enumerate(itertools.pairwise(path), 1):
            speed[k] = max(speed[k], math.dist(a, b))
            vx.append(b[0] - a[0])
            vy.append(b[1] - a[1])
        for label in ("peak_px_frame", "peak_acceleration"):
            need(pair(recorded[label]), "缺少速度或加速度峰值")
            for axis, want in zip((vx, vy), recorded[label], strict=True):
                values = (
                    axis
                    if label == "peak_px_frame"
                    else [b - a for a, b in itertools.pairwise(axis)]
                )
                # Each recorded coordinate was rounded to five fractional pixels.
                need(
                    abs(max(map(abs, values)) - want) < 0.00003,
                    "展板移动峰值与屏幕轨迹不符",
                )
    error = max(
        math.dist(p, tracks["target"])
        for p in (tracks["xy"][0][0], tracks["xy"][2][-1])
    )
    need(
        abs(error - spread["anchor_error_px"]) < 0.00003, "重新计算的归位误差与记录不符"
    )
    return {
        "open_peak_frame": first + max(range(1, n // 2), key=speed.__getitem__),
        "close_peak_frame": first + max(range(n // 2, n), key=speed.__getitem__),
    }


def movie(folder, d):
    n = d["frames"]
    fps = d["fps"]
    need(positive(n) and positive(fps) and pixel_size(d["size"]), "缺少时间基准或画幅")
    for ext in ("mp4", "webp"):
        file = folder / ("portrait." + ext)
        match(file, d[ext]["sha256"])
        need(file.stat().st_size == d[ext]["bytes"], "交付文件大小不同")
    for name in ("index.html", "portrait-still.webp", "timeline.json"):
        need((folder / name).stat().st_size > 0, f"缺少 {name}")
        if "companions" in d:
            match(folder / name, d["companions"][name])
    v = d["mp4"]
    need(v["decoded"] == n and v["silent"] is True, "母版帧数或音轨声明不符")
    w = d["webp"]
    size, count, duration, loop = webp(folder / "portrait.webp")
    need(
        (size, count, duration, loop) == (w["size"], w["decoded"], w["ms"], 0)
        and 1 < count <= n
        and abs(duration - 1000 * n / fps) <= 0.5,
        "动图尺寸、时长、帧数或循环标志不符",
    )
    need(
        webp(folder / "portrait-still.webp")[:2] == (d["size"], 0),
        "无字剧照尺寸或格式错误",
    )
    timeline = read(folder / "timeline.json")
    need(
        len(timeline) == n
        and all(
            key in {"intro", "main", "spread", "return"} and type(i) is int
            for key, i in timeline
        ),
        "时间表和视频不符",
    )
    raw = [i for key, i in timeline if key == "main"]
    need(
        raw and all(b == a + 1 for a, b in itertools.pairwise(raw)), "主镜头缺帧或倒序"
    )
    blocks = []
    for label, i in timeline:
        if not blocks or blocks[-1] != label:
            blocks.append(label)
    expected = (["intro"] if "intro" in blocks else []) + ["main"]
    if "spread" in d:
        expected += ["spread", "main"]
        ids = [i for label, i in timeline if label == "spread"]
        need(ids == list(range(1, len(ids) + 1)), "分层展示必须从第 1 帧连续播放")
        # A spread may occupy the final shared source frame.
        if blocks[-1] == "spread":
            expected.pop()
    if "return" in blocks:
        expected.append("return")
        need(
            "intro" in blocks and timeline[-1][1] + 1 == timeline[0][1],
            "回环序列与开场断开",
        )
    need(
        blocks == expected
        and all(
            b == a + 1 for (x, a), (y, b) in itertools.pairwise(timeline) if x == y
        ),
        "时间表片段顺序或帧序错误",
    )
    need(d["chapters"] and d["chapters"][0]["start"] == 0, "影片缺少首章")
    previous = -1
    for section in d["chapters"]:
        need(previous < section["start"] <= section["show"] < n, "章节跳转越界")
        previous = section["show"]
    notes = []
    peaks = {}
    if "spread" in d:
        spread = d["spread"]
        if "anchor_tracks" in spread:
            peaks = plate_motion(spread, timeline)
        else:
            notes.append("旧版缺少逐帧锚点，未复算展板速度")
        need(spread["intersections"] == spread["clipped"] == 0, "检查插片碰撞与裁切")
        if "anchor_error_px" in spread:
            need(0 <= spread["anchor_error_px"] <= 1, "检查插片归位")
        else:
            notes.append("旧版分层记录缺少归位像素误差，归位未复验")
    if "source_blend_sha256" in d:
        need(sha256_string(d["source_blend_sha256"]), "成片的源工程摘要无效")
    if "guide_plate" in d:
        guide = d["guide_plate"]
        need(
            "spread" in d
            and guide["type"] == "blender-curves"
            and type(guide["frame"]) is int
            and guide["frame"] in raw
            and any(
                left == ["main", guide["frame"]] and right == ["spread", 1]
                for left, right in itertools.pairwise(timeline)
            ),
            "导向线来源帧与展开时间不符",
        )
    if "companions" not in d:
        notes.append("旧版未登记网页、时间表和剧照的哈希")
    return {
        "frames": n,
        "fps": fps,
        "size": d["size"],
        "webp_ms": duration,
        "webp_frames": count,
        **peaks,
    }, notes + [
        "WebP 校验文件与时长，未重新判读画面。最大变化候选需结合切镜、闪烁和遮挡回看"
    ]


def sha256_string(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)


def position_delta(f0, f1, count, k, peak_index=None):
    """Independent streaming calculation, using centimetres from each binary."""
    maximum = 0.0
    roots = 0.0
    changed = 0
    indexed_peak = 0.0
    for base in range(0, count, 256):
        n = min(256, count - base)
        length = 12 * k * n
        left, right = f0.read(length), f1.read(length)
        need(len(left) == len(right) == length, "发束位置数据被截断")
        a = struct.iter_unpack("<fff", left)
        b = struct.iter_unpack("<fff", right)
        for index in range(base, base + n):
            moved = False
            for j in range(k):
                delta = math.dist(next(a), next(b)) * 10.0
                need(math.isfinite(delta), "发束位置不是有限数值")
                if not j:
                    roots = max(roots, delta)
                if delta > 0:
                    moved = True
                maximum = max(maximum, delta)
                if index == peak_index:
                    indexed_peak = max(indexed_peak, delta)
            changed += moved
    if peak_index is not None:
        need(
            type(peak_index) is int
            and 0 <= peak_index < count
            and math.isclose(indexed_peak, maximum, abs_tol=1e-8, rel_tol=1e-6),
            "标注的最大位移发束与实测不符",
        )
    for stream in (f0, f1):
        stream.seek(count * (4 * k + 2) * 4, 1)
    return changed, roots, maximum


def compare_grooms(folder, d, reference):
    need(
        not (folder / "groom.payload").samefile(reference / "groom.payload"),
        "修前与修后须来自两份独立文件",
    )
    old = read(reference / "inspection.json")
    need(
        old["schema"] == d["schema"]
        and sha256_string(d.get("compared_with"))
        and old["payload_sha256"] == d["compared_with"],
        "给出的修前目录与 --compare 记录不同",
    )
    match(reference / "groom.payload", d["compared_with"])
    need(
        len(old["zones"]) == len(d["zones"]) and old["payload_unit"] == "cm",
        "两版分组或单位不符",
    )
    sums = {"strands": 0, "guides": 0}
    maximum = 0.0
    with (
        (reference / "groom.payload").open("rb") as before,
        (folder / "groom.payload").open("rb") as after,
    ):
        need(before.read(8) == after.read(8), "文件头不一致")
        for a, b in zip(old["zones"], d["zones"], strict=True):
            need(
                sha256_string(b["baseline_sha256"])
                and all(
                    a[k] == b[k]
                    for k in (
                        "baseline_sha256",
                        "group",
                        "name",
                        "strands",
                        "guides",
                        "samples",
                    )
                ),
                "各组的曲线来源不一致",
            )
            for key in sums:
                need(before.read(16) == after.read(16), "曲线头不一致")
                recorded = b["comparison"][key]
                need(type(recorded.get("index")) is int, "最大位移发束编号缺失")
                changed, roots, peak = position_delta(
                    before, after, b[key], b["samples"], recorded["index"]
                )
                need(
                    changed == recorded["changed"]
                    and roots <= 0.001
                    and math.isclose(
                        roots, recorded["root_delta_mm"], abs_tol=1e-7, rel_tol=1e-6
                    )
                    and math.isclose(
                        peak, recorded["peak_mm"], abs_tol=1e-6, rel_tol=1e-6
                    ),
                    "实际位移、锁根或改动数量与分区记录不符",
                )
                maximum = max(maximum, peak)
                sums[key] += changed
        need(
            before.tell() == (reference / "groom.payload").stat().st_size,
            "修前文件末尾有误",
        )
    return {"changed": sums, "peak_mm": round(maximum, 6)}


def compare_reference(handler, folder, data, reference):
    if handler is groom:
        return compare_grooms(folder, data, reference)
    if handler in (asset, shot):
        match(reference, data["blendSha256"])
        return {"source_sha256_matched": True}
    if handler is movie:
        need("source_blend_sha256" in data, "仅单一 Blender 主镜头工程可用 --against")
        match(reference, data["source_blend_sha256"])
        return {"source_sha256_matched": True}
    if handler is transfer:
        info = read(reference / "report.json")
        performance(reference, info)
        need(
            performance_identity(info) == performance_identity(data)
            and info["sha256"] == data["take_sha256"]
            and info["frames"] == data["source_frames"]
            and info["fps"] == data["source_fps"],
            "移植记录与输入表演不同",
        )
        return {"take_matched": True}
    if handler is present:
        need("capture" in data, "统计没有绑定原图，请先从同一局生成 --captures 报告")
        wanted = data["capture"]["frames"]
        found = {}
        for path in reference.iterdir():
            stem = re.fullmatch(r"F([0-9]{1,12})\.png", path.name)
            if not stem:
                continue
            key = str(int(stem[1]))
            if key not in wanted:
                continue
            need(key not in found, f"PNG 帧号 {key} 有重名")
            found[key] = path
        need(found.keys() == wanted.keys(), "缺少记录中的某些原始帧")
        for key, path in found.items():
            match(path, wanted[key])
            need(png(path) == data["size_pairs"][0]["output"], "PNG 与输出画幅不符")
        return {"capture_hashes_matched": len(found)}
    raise ValueError("此类报告没有 --against 输入，请只传 --source")


HANDLERS = {
    "saki.shape-take/1": transfer,
    "saki.asset/1": asset,
    "saki.shot/1": shot,
    "saki.views/1": views,
    "saki.groom-counts/1": groom,
    "saki.performance/1": performance,
    "saki.present/1": present,
    "saki.review/1": movie,
}


def verify(source, *, deep=False, ffmpeg=None, against=None):
    path = source.resolve()
    if path.is_dir():
        candidates = [
            path / name
            for name in (
                "verification.json",
                "render.json",
                "views.json",
                "report.json",
                "inspection.json",
                "transfer.json",
            )
            if (path / name).is_file()
        ]
        if not candidates and (path / "asset.json").is_file():
            candidates.append(path / "asset.json")
        need(
            len(candidates) == 1,
            "请指向单一交付目录，或指定本次 JSON 报告。单独安装请先运行 --demo。",
        )
        path = candidates[0]
    d = read(path)
    need(
        isinstance(d, dict) and d.get("schema") in HANDLERS,
        "无法识别报告类型，请指定交付生成的 JSON",
    )
    handler = HANDLERS[d["schema"]]
    details, notes = handler(path.parent, d)
    if against is not None:
        details["cross_check"] = compare_reference(
            handler, path.parent, d, against.resolve()
        )
        if handler is asset:
            notes[0] = "核对清单及原工程文件摘要，没有在 Blender 中重新加载场景"
    if deep:
        need(handler is movie, "--decode 只适用于 test-movie-gen 的完整输出")
        details.update(
            decode(
                path.parent / "portrait.mp4", *d["size"], d["frames"], d["fps"], ffmpeg
            )
        )
    elif handler is movie:
        notes.append("仅校验 MP4 文件哈希。加 --decode 可独立解码")
    return {
        "schema": "saki.verification/1",
        "checked": d["schema"],
        "report_sha256": digest(path),
        "status": "consistent",
        "observed": details,
        "limits": notes,
    }


def demo():
    """Positive and negative cases exercise the actual reader in a temporary folder."""
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        take = struct.pack("<4sIfI7f", b"SKA1", 1, 24.0, 7, *([0.0] * 7))
        (root / "performance.bin").write_bytes(take)
        channels = ["NearLid", "FarLid", "SightX", "SightZ", "Brow", "Lips", "Smile"]
        data = {
            "schema": "saki.performance/1",
            "source": "synthetic",
            "frames": 1,
            "fps": 24,
            "duration_seconds": 1 / 24,
            "targets": channels,
            "range": {n: [0.0, 0.0] for n in channels},
            "near_eye_actor_side": "R",
            "flip_x": False,
            "sha256": hashlib.sha256(take).hexdigest(),
        }
        (root / "report.json").write_text(json.dumps(data), encoding="utf-8")
        (root / "controls.csv").write_text(
            "sample,seconds," + ",".join(channels) + "\n1,0" + ",0" * 7 + "\n",
            encoding="utf-8",
        )
        verify(root)
        (root / "performance.bin").write_bytes(take[:-1] + b"\1")
        try:
            verify(root)
        except ValueError as e:
            need("SHA-256" in str(e), str(e))
            return {
                "schema": "saki.verification/1",
                "checked": "synthetic",
                "status": "self_test",
                "observed": {"valid_accepted": True, "one_byte_change_rejected": True},
            }
        raise ValueError("自测未识别字节变化")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="复查一份交付文件和它的生成记录")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", type=Path, help="同一轮输出目录或报告文件")
    src.add_argument(
        "--demo", action="store_true", help="自测正常文件和改坏一字节的文件"
    )
    p.add_argument("--decode", action="store_true", help="另用 FFmpeg 逐帧解码 MP4")
    p.add_argument(
        "--against", type=Path, help="可选原工程、修前发束、表演输入或原始截图目录"
    )
    p.add_argument("--ffmpeg", type=Path)
    p.add_argument("--out", type=Path, help="可选新 JSON 文件")
    p.add_argument("--engine", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.demo and args.against:
        p.error("--against 需搭配 --source")
    if (args.ffmpeg and not args.decode) or (args.demo and args.decode):
        p.error("--decode 仅配合影片 --source，指定 --ffmpeg 时须同时使用 --decode")
    try:
        report = (
            demo()
            if args.demo
            else verify(
                args.source, deep=args.decode, ffmpeg=args.ffmpeg, against=args.against
            )
        )
        text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("x", encoding="utf-8") as f:
                f.write(text + "\n")
        print(text)
        return 0
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OverflowError,
        struct.error,
        csv.Error,
    ) as exc:
        print(
            f"未通过复验 / {exc}。保留原文件，先核对同一轮的报告与输出。",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
