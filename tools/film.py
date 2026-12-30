"""Build an auditable, restartable Cycles image sequence from a saved scene."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from tools import studio

# Keep review and control encodes on one reproducible x264 path. In a repeated
# encode of identical frames some hardware-specific MB-tree decisions varied.
X264_PROOF = ("-x264-params", "mbtree=0:cpu-independent=1")


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def save(path, fields):
    with path.open("x", encoding="utf-8") as f:
        json.dump(fields, f, ensure_ascii=False, allow_nan=False, indent=2)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def identity(args, blender):
    source = args.source.expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".blend":
        raise ValueError("请提供本地已保存的 .blend 场景。")
    if args.start < 0 or args.end < args.start or args.end > 999999 or args.end - args.start >= 20000:
        raise ValueError("单次导出 1 至 20000 帧，帧号取 0 至 999999。")
    if args.width % 2 or not 128 <= args.width <= 4096 or not 1 <= args.samples <= 4096:
        raise ValueError("请用 128 至 4096 的偶数宽度和 1 至 4096 的采样数。")
    if args.ffmpeg and not args.ffmpeg.is_file():
        raise ValueError("--ffmpeg 需要指向本地可信程序。")
    return {
        "version": 1, "first": args.start, "last": args.end, "device": args.device,
        "width": args.width, "samples": args.samples, "layers": args.layers,
        "sourceSha256": studio.fingerprint(source), "blenderSha256": studio.fingerprint(blender),
        "worker": {n: studio.fingerprint(studio.SCRIPTS / n) for n in ("shot.py", "sequence.py")},
    }


def segments(log):
    """Stream one pass at a time. Incomplete trailing passes are not evidence."""
    label, lines, seen = "", [], set()
    with log.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            tag = line.strip()
            if tag.startswith("SAKI_BEGIN_"):
                if label or tag in seen:
                    raise ValueError(f"重复或交叉的帧标记 {tag}")
                seen.add(tag)
                label, lines = tag[11:], []
            if label:
                lines.append(line)
            if tag.startswith("SAKI_END_"):
                if not label or tag != "SAKI_END_" + label:
                    raise ValueError(f"帧的结束标记不匹配 {tag}")
                yield label, "".join(lines)
                label, lines = "", []


def verify_frame(path, shot, scene, spec, log):
    n = shot["frame"]
    label = f"F{n:06d}"
    if (shot["pass"] != label or shot["samples"] != spec["samples"]
            or shot["filterRequest"] != scene["filterRequest"]
            or shot["filterRequest"] != ("OPTIX" if spec["device"] == "optix" else "OPENIMAGEDENOISE")):
        raise ValueError(f"{label} 渲染请求和回执不一致。")
    markers = [camera for f, camera in scene["cameraMarkers"] if f <= n]
    if markers and markers[-1] != shot["camera"]:
        raise ValueError(f"{label} 镜头与时间标记不一致。")
    png = path / (label + ".png")
    with png.open("rb") as f:
        head = f.read(24)
    if (head[:8] != b"\x89PNG\r\n\x1a\n" or len(head) < 24 or
            list(struct.unpack(">II", head[16:24])) != scene["resolution"]
            or studio.fingerprint(png) != shot["sha256"]):
        raise ValueError(f"{label} 缺帧、尺寸错误或字节与回执不符。")
    if spec["layers"]:
        exr = path / (label + ".exr")
        with exr.open("rb") as f:
            if f.read(4) != b"v/1\x01" or studio.fingerprint(exr) != shot["exrSha256"]:
                raise ValueError(f"{label} EXR 与回执不符。")
    return {**shot, "observed": studio.check_log(log, shot, spec["device"]),
            "file": path.name + "/" + png.name}


def gather(folder, spec):
    kept, warnings, master = {}, [], None
    for path in sorted(folder.glob("take-*")):
        if not re.fullmatch(r"take-[0-9]{8}T[0-9]{12}Z", path.name) or not path.is_dir():
            continue
        try:
            job = load(path / "job.json")
            pending = job.pop("pending")
            if job != spec or not isinstance(pending, list) or pending != sorted(set(pending)):
                raise ValueError("任务参数不符。")
            scene = load(path / "scene.json")
            if scene["resolution"][0] != spec["width"] or scene["engine"] != "CYCLES":
                raise ValueError("场景输出与任务不符。")
            receipts = (path / "receipts.jsonl").read_text(encoding="utf-8").splitlines()
            if master is not None and (scene != master or any(scene["fileDependencies"].values())):
                raise ValueError("外部依赖或镜头与上次不同。请先打包依赖再重新导出。")
            for n, row, (label, block) in zip(pending, receipts, segments(path / "sequence.log")):
                shot = json.loads(row)
                if shot["frame"] != n or shot["pass"] != label or not spec["first"] <= n <= spec["last"]:
                    raise ValueError("帧顺序异常。")
                try:
                    kept[n] = verify_frame(path, shot, scene, spec, block)
                    master = scene
                except (OSError, ValueError) as exc:
                    warnings.append(f"{path.name}/{label}  {exc}")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            warnings.append(f"{path.name}  {exc}")
    return master, kept, warnings


def encode(ffmpeg, folder, paths, fps):
    """Read only the attested PNGs. With gaps, the caller never starts encoding."""
    total = len(paths)
    rate = f"{fps[0]}/{fps[1]}"
    dest = folder / "review.mp4"
    out = ["-an", "-vf", ("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                          "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"),
           "-c:v", "libx264", *X264_PROOF, "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-fps_mode", "passthrough", "-movflags", "+faststart", str(dest)]
    cmd = [str(ffmpeg.resolve()), "-hide_banner", "-loglevel", "error", "-nostdin", "-xerror", "-n"]
    with (folder / "encode.log").open("xb") as log:
        before = cmd + ["-f", "image2pipe", "-framerate", rate, "-c:v", "png", "-i", "pipe:0"]
        with subprocess.Popen(before + out, stdin=subprocess.PIPE, stdout=log, stderr=log) as proc:
            try:
                for path in paths:
                    proc.stdin.write(path.read_bytes())
                proc.stdin.close()
            except BrokenPipeError:
                pass
            if proc.wait() != 0:
                raise ValueError(f"编码失败，请检查 libx264 和 {log.name}")
        decoded = subprocess.run(cmd + ["-progress", "pipe:1", "-i", str(dest), "-map", "0:v:0",
                                        "-fps_mode", "passthrough", "-f", "null", "-"],
                                 stdout=subprocess.PIPE, stderr=log)
        rows = decoded.stdout.decode("ascii", "replace").splitlines()
        counts = [int(s[6:]) for s in rows if s.startswith("frame=")]
        if decoded.returncode or "progress=end" not in rows or not counts or counts[-1] != total:
            raise ValueError("导出的 MP4 未通过完整解码帧数检查。")
    return {"file": dest.name, "sha256": studio.fingerprint(dest), "decodedFrames": total,
            "fps": fps, "interpolation": False, "audio": False, "purpose": "review",
            "encoder": {"name": "libx264", "crf": 12, "preset": "medium", "options": X264_PROOF[1],
                        "ffmpegSha256": studio.fingerprint(ffmpeg)}}


def review(folder, spec, scene, frames, video, warnings):
    reports = folder / ("review-" + stamp())
    reports.mkdir()
    first, last = spec["first"], spec["last"]
    data = {"job": spec, "scene": scene, "frames": frames, "warnings": warnings,
            "complete": True, "inspection": "pending"}
    if video:
        data["movie"] = encode(video, reports, [folder / f["file"] for f in frames], scene["fps"])
    save(reports / "film.json", data)
    viewer = (studio.ROOT / "tools/film-review.html").read_text(encoding="utf-8")
    # Only generated frame names enter the page. Imported object names are data, never markup.
    mini = {"first": first, "last": last, "fps": scene["fps"], "video": bool(video),
            "frames": [[f["file"], f["camera"], f["lens"], f["focusDistance"],
                       f.get("aperture"), f.get("type", "PERSP")] for f in frames]}
    encoded = json.dumps(mini, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    (reports / "index.html").write_text(viewer.replace("/*FRAMES*/null", encoded), encoding="utf-8")
    return reports / "index.html"


def run(args):
    blender = studio.locate(args.blender)
    base = (studio.ROOT / "Artifacts").resolve()
    if args.resume:
        folder = args.resume.resolve()
        if folder.parent != base or not re.fullmatch(r"film-\d{8}T\d{12}Z", folder.name):
            raise ValueError("续拍需要指向原来的 Artifacts/film-* 目录。")
    else:
        folder = base / ("film-" + stamp())
    if getattr(args, "demo", False):
        args.source = folder / "focus.blend"
        if not args.resume:
            folder.mkdir(parents=True)
            studio._process(blender, folder, "rangefinder", [args.source, "--focus"])
    source = args.source.expanduser().resolve()
    job = identity(args, blender)
    if args.resume:
        if load(folder / "request.json") != job:
            raise ValueError("续拍须复用同一个已保存文件、渲染器、程序和参数。")
    else:
        if not getattr(args, "demo", False):
            folder.mkdir(parents=True)
        save(folder / "request.json", job)
    print(folder, flush=True)
    order = range(job["first"], job["last"]+1)
    scene, verified, issues = gather(folder, job)
    pending = [f for f in order if f not in verified]
    if args.resume and scene and any(scene["fileDependencies"].values()):
        raise ValueError("无法验证外部依赖是否变动。请在副本中打包所有素材并重新发起任务。")
    if pending:
        print(f"已验证 {len(verified)} 帧，将渲染 {len(pending)} 帧。", flush=True)
        take = folder / ("take-" + stamp())
        take.mkdir()
        save(take / "job.json", dict(job, pending=pending))
        studio._process(blender, take, "sequence", [take], source, debug=True)
        scene, verified, issues = gather(folder, job)
    if identity(args, blender) != job:
        raise ValueError("渲染期间输入或运行环境发生变化，停止出片。")
    missing = [f for f in order if f not in verified]
    if missing:
        detail = issues[-1] if issues else "缺少完整的 Cycles 日志或帧回执。"
        raise ValueError(f"仍有 {len(missing)} 帧未验证，首个为 {missing[0]}。{detail}")
    return review(folder, job, scene, [verified[i] for i in order], args.ffmpeg, issues)


def cli():
    p = argparse.ArgumentParser(description="按场景帧率和相机标记渲染，验证每一帧，生成本地审片页。")
    p.add_argument("command", choices=["film"])
    p.add_argument("--engine", help=argparse.SUPPRESS)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", type=Path, help="已保存且已打包依赖的本地 .blend 场景")
    source.add_argument("--demo", action="store_true", help="新建 R/01 移焦和弧线运镜示例，默认第 1 至 96 帧")
    p.add_argument("--start", type=int, help="首帧，含该帧")
    p.add_argument("--end", type=int, help="尾帧，含该帧")
    p.add_argument("--blender", type=Path, help="本机可信的 Blender 可执行文件")
    p.add_argument("--device", choices=["cpu", "optix"], default="cpu")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--layers", action="store_true", help="另存多层线性 EXR，会占用较多磁盘")
    p.add_argument("--ffmpeg", type=Path, help="给定本机 FFmpeg 程序时另存一条无声 H.264 对照视频")
    p.add_argument("--resume", type=Path, help="复核此前的 Artifacts/film-* 目录，补拍缺失或损坏的帧")
    args = p.parse_args()
    if args.demo:
        args.start = 1 if args.start is None else args.start
        args.end = 96 if args.end is None else args.end
        if not 1 <= args.start <= args.end <= 96:
            p.error("示例的首尾帧范围为 1 至 96。")
    elif args.start is None or args.end is None:
        p.error("提供 --source 时需同时指定 --start 和 --end。")
    print(run(args))
    return 0
