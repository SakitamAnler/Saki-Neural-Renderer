"""Offline inspection of matching SDR screen recordings. No interpolation or SDK detection."""
from __future__ import annotations

import argparse
from array import array
from collections import deque
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
import json
import re
import statistics
import sys
import subprocess
import tempfile

from tools import film, studio

# This is an inspection proxy, not a master or a motion estimator.
WIDTH = 160
MAX_FRAMES = 20000


@dataclass(frozen=True)
class Clip:
    width: int
    height: int
    frames: int
    rate: str
    colour: tuple


def cuts_list(text, length):
    if not re.fullmatch(r"1(?:,[0-9]+)*", text):
        raise ValueError("切镜点请从首帧 1 开始，以英文逗号分隔。")
    cuts = [int(i) for i in text.split(",")]
    if cuts != sorted(set(cuts)) or cuts[-1] > length:
        raise ValueError("切镜帧号重复、逆序或越界。")
    return cuts


def parse_log(lines, pair=False):
    """Inspect integer presentation timestamps. Never match by container duration alone."""
    source = re.compile(r"^\[Parsed_showinfo_\d+ @ [^]]+\]\s+")
    scale = rate = shape = colour = None
    count = colours = 0
    for line in lines:
        if "displaymatrix:" in line:
            raise ValueError("先将旋转信息烘焙为正向画面。")
        if not source.match(line):
            continue
        row = source.sub("", line).strip()
        if row.startswith("config in "):
            if scale:
                raise ValueError("片内视频格式发生变化。")
            m = re.search(r"time_base: (\d+/\d+), frame_rate: (\d+/\d+)", row)
            if not m or any(int(v) == 0 for part in m.groups() for v in part.split("/")):
                raise ValueError("无法读取固定帧率和时间基。")
            scale, rate = map(Fraction, m.groups())
        elif row.startswith("n:"):
            m = re.search(r"n:\s*(\d+)\s+pts:\s*(-?\d+)\s.*?duration:\s*(\d+)\s", row)
            view = re.search(r"fmt:(\S+).*?sar:(\S+)\s+s:(\d+)x(\d+)\s+i:(\S+)", row)
            if not scale or not m or not view:
                raise ValueError("缺少帧号、时长、尺寸或时间戳。请使用包含 showinfo 的新版 FFmpeg。")
            n, pts, duration = map(int, m.groups())
            if n != count or pts*scale*rate != n or duration*scale*rate != 1:
                raise ValueError(f"第 {count+1} 帧时间异常。需要从零开始、恒定帧率、逐帧连续的 MP4。")
            fmt, sar, w, h, interlace = view.groups()
            if fmt != "yuv420p" or sar not in {"0/1", "1/1"} or interlace != "P":
                raise ValueError("仅支持正向、逐行、方形像素的 8 位 yuv420p。")
            size = (int(w), int(h))
            if shape and shape != size:
                raise ValueError("片内尺寸不一致。")
            shape = size
            if not (16 <= shape[0] <= (8192 if pair else 4096) and 16 <= shape[1] <= 4096
                    and all(x % 2 == 0 for x in shape)):
                raise ValueError("输入的边长应为 16 到 4096 的偶数。")
            count += 1
        elif row.startswith("color_range:"):
            tags = tuple(re.findall(r"color_(?:range|space|primaries|trc):(\S+)", row))
            if colours >= count or tags != ("tv", "bt709", "bt709", "bt709"):
                raise ValueError("只接受标记完整的 SDR BT.709 限幅片源。HDR 或色彩标签缺失时请先核实来源。")
            colour = tags
            colours += 1
    if not shape or not rate or colours != count or not 1 <= count <= MAX_FRAMES:
        raise ValueError("帧数、颜色或时间记录不完整。每次最多检查 20000 帧。")
    return Clip(*shape, count, str(rate), colour)


def movie(path):
    return ["-protocol_whitelist", "file,pipe", "-f", "mov", "-noautorotate", "-i", str(path)]


def decode(ffmpeg, src, log, thumb=None):
    args = [ffmpeg, "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info", "-xerror",
            "-copyts", *movie(src), "-map", "0:v:0", "-an", "-sn", "-dn"]
    vf = "showinfo=checksum=0"
    if thumb:
        vf += f",scale={WIDTH}:'clip(round({WIDTH}*ih/iw),1,320)':flags=area:out_range=full,format=gray16le"
    dest = ["-f", "rawvideo", str(thumb)] if thumb else ["-f", "null", "-"]
    with log.open("xb") as f:
        code = subprocess.call([*args, "-vf", vf, "-fps_mode", "passthrough",
                                "-frames:v", str(MAX_FRAMES+1), "-n", *dest],
                               stdout=subprocess.DEVNULL, stderr=f)
    if code:
        raise ValueError(f"解码失败。请检查本地文件和 {log.name}。")
    with log.open(encoding="utf-8", errors="replace") as f:
        return parse_log(f, pair=thumb is None)


def agree(a, b):
    if a != b:
        raise ValueError("画面尺寸、帧数、帧率或色彩不同。不会自动拉伸、裁帧或补帧。")


def score(prev, curr, following):
    """Use the same pixels and same threshold for both sources, all units in luma levels from 0 to 255."""
    tested = energy = level = base = candidate = 0
    for a, b, c, d, e, f in zip(prev[0], curr[0], following[0], prev[1], curr[1], following[1]):
        if 8*257 <= b <= 243*257 and abs(b-a) <= 3*257 and abs(b-c) <= 3*257:
            tested += 1
            orig, variant = 2*b-a-c, 2*e-d-f
            base += abs(orig)
            candidate += abs(variant)
            energy += abs(variant-orig)
            level += abs(e-b)
    if not tested:
        return {"points": 0}
    return {"points": tested, "added": round(energy/(2*tested*257), 5),
            "base": round(base/(2*tested*257), 5), "candidate": round(candidate/(2*tested*257), 5),
            "strength": round(level/(tested*257), 5)}


def summarize(rows):
    valid = [r for r in rows if r.get("points")]
    out = {"validFrames": len(valid), "points": sum(r["points"] for r in valid)}
    if valid:
        for k in ("added", "base", "candidate", "strength"):
            out[k] = round(statistics.fmean(r[k] for r in valid), 5)
        peak = max(valid, key=lambda f: f["added"])
        if peak["added"] > 0:
            out["peak"] = peak["frame"]
    return out


def inspect_frames(a, b, count, cuts):
    size, remainder = divmod(a.stat().st_size, count)
    if remainder or size < WIDTH*2 or size % (2*WIDTH) or b.stat().st_size != size*count:
        raise ValueError("两路灰度检查帧的长度有误。")
    rows = [{"frame": n} for n in range(1, count+1)]
    boundaries = set(cuts)
    window = deque(maxlen=3)
    def read(f):
        buf = array("H")
        buf.frombytes(f.read(size))
        if sys.byteorder == "big":
            buf.byteswap()
        if len(buf)*2 != size:
            raise ValueError("检查帧缺失。")
        return buf

    with a.open("rb") as x, b.open("rb") as y:
        for n in range(1, count+1):
            if n in boundaries:
                window.clear()
            window.append((read(x), read(y)))
            if len(window) == 3:
                rows[n-2].update(score(*window))
    shots = [{"first": start, "last": end-1, **summarize(rows[start-1:end-1])}
             for start, end in zip(cuts, cuts[1:] + [count+1])]
    return {"width": WIDTH, "height": size//(2*WIDTH), "shots": shots, "total": summarize(rows),
            "frames": rows, "metric": "mean |d[t]-(d[t-1]+d[t+1])/2|, d=candidate-base. "
            "Rec.709 decoded full-range luma, area proxy, base 8..243, base steps <=3, "
            "mean of valid frame means. Cut pairs excluded. No motion compensation."}


def pair_encode(ffmpeg, sources, folder, clip):
    """One decoder and one clock for the wipe. Image assessment uses the two original decodes."""
    name = folder/"pair.mp4"
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror", "-n"]
    for src in sources:
        args.extend(movie(src))
    args.extend(["-filter_complex", ("[0:v:0][1:v:0]hstack=2,setparams=range=tv:"
                                      "color_primaries=bt709:color_trc=bt709:colorspace=bt709[v]"),
                 "-map", "[v]",
                 "-an", "-sn", "-dn", "-map_metadata", "-1", "-map_chapters", "-1",
                 "-c:v", "libx264", *film.X264_PROOF, "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p",
                 "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                 "-fps_mode", "passthrough", "-movflags", "+faststart", str(name)])
    with (folder/"encode.log").open("xb") as log:
        if subprocess.call(args, stdout=log, stderr=log) != 0:
            raise ValueError("生成同帧视频失败。请检查 encode.log 和 libx264 的可用性。")
    check = decode(ffmpeg, name, folder/"decode-pair.log")
    agree(Clip(clip.width*2, clip.height, clip.frames, clip.rate, clip.colour), check)
    return {"file": name.name, "sha256": studio.fingerprint(name), "frames": check.frames,
            "audio": False, "encodedForReview": True}


def run(args):
    src = [args.base.expanduser().resolve(), args.candidate.expanduser().resolve()]
    ff = args.ffmpeg.expanduser().resolve()
    if not ff.is_file() or any(not f.is_file() or f.suffix.lower() != ".mp4" for f in src):
        raise ValueError("请给出本地 FFmpeg 可执行文件和两个已有的 MP4 路径。")
    if src[0].samefile(src[1]):
        raise ValueError("两个输入指向同一文件。")
    hashes = [studio.fingerprint(f) for f in src]
    folder = studio.ROOT / "Artifacts" / ("compare-" + film.stamp())
    folder.mkdir(parents=True)
    print(folder, flush=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        thumbs = [Path(tmp)/"a.y", Path(tmp)/"b.y"]
        a, b = [decode(ff, f, folder/f"decode-{i}.log", thumbs[i]) for i, f in enumerate(src)]
        agree(a, b)
        cuts = cuts_list(args.cuts, a.frames)
        stats = inspect_frames(*thumbs, a.frames, cuts)
    movie_info = pair_encode(ff, src, folder, a)
    if any(studio.fingerprint(f) != digest for f, digest in zip(src, hashes)):
        raise ValueError("对照期间片源内容改变。")
    data = {"format": 1, "clip": asdict(a), "cuts": cuts, "movie": movie_info,
            "baseSha256": hashes[0], "candidateSha256": hashes[1], "sameBytes": hashes[0] == hashes[1],
            "stats": stats, "timelineVerified": True, "contentAlignment": "unverified",
            "renderFeatureStatus": "unknown", "visualJudgement": "pending"}
    film.save(folder/"compare.json", data)
    page = (studio.ROOT/"tools/compare.html").read_text(encoding="utf-8")
    minimal = {k: data[k] for k in ("clip", "sameBytes")}
    minimal.update({"rate": float(Fraction(a.rate)), "shots": stats["shots"], "total": stats["total"],
                    "proxy": [stats["width"], stats["height"]]})
    encoded = json.dumps(minimal, allow_nan=False).replace("<", "\\u003c")
    index = folder/"index.html"
    index.write_text(page.replace("/*COMPARE*/null", encoded), encoding="utf-8")
    return index


def cli():
    p = argparse.ArgumentParser(description="比较两段同机位、同帧、SDR BT.709 的 MP4，生成无声同帧滑动对照。")
    p.add_argument("command", choices=["compare"])
    p.add_argument("--base", required=True, type=Path, help="未经增强的基准 MP4")
    p.add_argument("--candidate", required=True, type=Path, help="待评估的 MP4")
    p.add_argument("--ffmpeg", required=True, type=Path, help="本机可信的 FFmpeg 可执行文件")
    p.add_argument("--cuts", default="1", help="镜头起始帧列表。从 1 起算，例如 1,49。多镜头必须填写全部切点。")
    print(run(p.parse_args()))
    return 0
