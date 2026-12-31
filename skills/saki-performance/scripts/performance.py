"""Map a MetaHuman Animator take to seven independent performance channels. Stdlib only."""

import argparse
import csv
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGETS = ("NearLid", "FarLid", "SightX", "SightZ", "Brow", "Lips", "Smile")
# The Reply setup uses actor right at camera left. Adapt to your own rig.
LIMITS = (
    (-0.08, 1.03),
    (-0.08, 1.03),
    (-1.1, 1.1),
    (-0.96, 0.81),
    (0.0, 1.0),
    (0.0, 1.45),
    (-0.4, 1.19),
)
STEMS = (
    "eyeBlink",
    "eyeLookLeft",
    "eyeLookRight",
    "eyeLookUp",
    "eyeLookDown",
    "browRaiseIn",
    "browRaiseOuter",
    "browDown",
    "mouthCornerPull",
    "mouthCornerDepress",
    "mouthLipsTogetherU",
)
REQUIRED = tuple(name + side for name in STEMS for side in "LR") + ("jawOpen",)


def demo():
    """A silent authored cue. No captured expression data is embedded here."""
    frames = []
    for i in range(96):
        t = i / 24

        def pulse(at, length, t=t):
            return math.exp(-(((t - at) / length) ** 2))

        x = dict.fromkeys(REQUIRED, 0.0)
        x["eyeBlinkR"] = pulse(1, 0.088)
        x["eyeBlinkL"] = pulse(1.035, 0.098)
        x["jawOpen"] = 0.2 * pulse(1.97, 0.47)
        for side in "LR":
            x["eyeLookLeft" + side] = 0.48 * pulse(1.77, 0.68)
            x["eyeLookUp" + side] = 0.23 * pulse(1.78, 0.66)
            x["browRaiseIn" + side] = 0.37 * pulse(1.89, 0.77)
            x["mouthCornerPull" + side] = 0.41 * pulse(2.75, 0.53)
        frames.append(x)
    return {"schema": "saki.mha/1", "fps": 24, "frames": frames}


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def unique_fields(items):
    fields = {}
    for key, value in items:
        if key in fields:
            raise ValueError(f"输入里有重名字段 {key!r}，请先核实原始通道")
        fields[key] = value
    return fields


def normalize(data, fps=None):
    if isinstance(data, list):
        data = {"schema": "saki.mha/1", "fps": fps, "frames": data}
    if not isinstance(data, dict) or data.get("schema") != "saki.mha/1":
        raise ValueError("需要 saki.mha/1 或带 --fps 的帧列表")
    if data.keys() - {"schema", "fps", "frames", "fixture"}:
        raise ValueError("仅接受固定帧率的 schema、fps、frames 和可选 fixture 字段")
    rate = data.get("fps")
    if not number(rate) or not 0.1 <= rate <= 480:
        raise ValueError("需要有效的源帧率。裸列表请指定 --fps")
    if fps is not None and (not number(fps) or abs(rate - fps) > 0.0001):
        raise ValueError("文件帧率和 --fps 不一致")
    frames = data.get("frames")
    if not isinstance(frames, list) or not 1 <= len(frames) <= 100000:
        raise ValueError("每段取 1 到 100000 帧")
    converted = []
    expected = None
    for index, row in enumerate(frames):
        if not isinstance(row, dict) or not all(
            isinstance(k, str) and number(v) for k, v in row.items()
        ):
            raise ValueError(f"第 {index + 1} 帧缺失或含无效数值")
        v = {k.removeprefix("CTRL_expressions_"): value for k, value in row.items()}
        if any(
            k.lower().replace("_", "")
            in {
                "time",
                "timestamp",
                "seconds",
                "times",
                "timems",
                "timecode",
                "frame",
                "frametime",
                "frameindex",
                "framenumber",
                "sample",
                "index",
                "fps",
                "timestamps",
                "timestampms",
            }
            for k in v
        ):
            raise ValueError(
                f"第 {index + 1} 帧包含时间字段。请先按固定帧率重采样，再移除时间列"
            )
        missing = sorted(set(REQUIRED) - v.keys())
        if missing:
            raise ValueError(f"第 {index + 1} 帧缺失 {', '.join(missing[:6])}")
        if len(v) != len(row) or (expected is not None and expected != v.keys()):
            raise ValueError(f"第 {index + 1} 帧有重名通道或通道集合不同")
        expected = v.keys()
        converted.append(v)
    return rate, converted


def channel_values(frame, near="R", flip_x=False):
    def pair(stem):
        return (frame[stem + "L"] + frame[stem + "R"]) * 0.5

    far = "L" if near == "R" else "R"
    return (
        frame["eyeBlink" + near],
        frame["eyeBlink" + far],
        (-1 if flip_x else 1) * (pair("eyeLookLeft") - pair("eyeLookRight")),
        pair("eyeLookUp") - pair("eyeLookDown"),
        0.16
        + 0.8 * pair("browRaiseIn")
        + 0.45 * pair("browRaiseOuter")
        - 0.44 * pair("browDown"),
        1.6 * frame["jawOpen"] * (1 - min(1, max(0, pair("mouthLipsTogetherU")))),
        1.45 * pair("mouthCornerPull") - 0.86 * pair("mouthCornerDepress"),
    )


def convert(data, out, kind, near="R", flip_x=False, fps=None):
    rate, frames = normalize(data, fps)
    result = []
    clipped = [0] * len(TARGETS)
    for frame in frames:
        vals = channel_values(frame, near, flip_x)
        if not all(map(math.isfinite, vals)):
            raise ValueError("计算结果超出数值范围")
        bounded = []
        for i, (v, (a, b)) in enumerate(zip(vals, LIMITS)):
            q = min(b, max(a, v))
            clipped[i] += int(q != v)
            bounded.append(q)
        result.append(bounded)
    # The compact binary keeps the input sample rate. The consumer interpolates by time.
    payload = struct.pack(
        "<4sIfI", b"SKA1", len(result), rate, len(TARGETS)
    ) + b"".join(struct.pack("<7f", *frame) for frame in result)
    info = {
        "schema": "saki.performance/1",
        "source": kind,
        "source_channels": len(frames[0]),
        "frames": len(frames),
        "fps": rate,
        "duration_seconds": len(frames) / rate,
        "near_eye_actor_side": near,
        "flip_x": flip_x,
        "targets": list(TARGETS),
        "range": {
            name: [min(values), max(values)]
            for name, values in zip(TARGETS, zip(*result))
        },
        "clipped_frames": dict(zip(TARGETS, clipped)),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    out.mkdir(parents=True, exist_ok=False)
    with (out / "performance.bin").open("xb") as fp:
        fp.write(payload)
    with (out / "controls.csv").open("x", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(("sample", "seconds", *TARGETS))
        for i, row in enumerate(result):
            writer.writerow((i + 1, f"{i / rate:.8f}", *(f"{x:.8f}" for x in row)))
    with (out / "report.json").open("x", encoding="utf-8") as fp:
        json.dump(info, fp, ensure_ascii=False, indent=2, allow_nan=False)
        fp.write("\n")
    # Allow offline inspection without a spreadsheet or a local server.
    template = (HERE / "curves.html").read_text(encoding="utf-8")
    payload = json.dumps(
        [info, result], allow_nan=False, ensure_ascii=True, separators=(",", ":")
    ).replace("<", "\\u003c")
    with (out / "index.html").open("x", encoding="utf-8") as fp:
        fp.write(template.replace("__SAKI_CURVES__", payload))
    return info


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="在独立目录中检验表演，输出七条角色控制曲线"
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="四秒手工练习，无需 UE")
    source.add_argument("--source", type=Path, help="saki.mha/1 或自备逐帧控制值列表")
    source.add_argument(
        "--solve-samples",
        action="store_true",
        help="使用 UE 本地的 MetaHuman Animator 音频和单目样本",
    )
    parser.add_argument("--ue-cmd", type=Path, help="UnrealEditor-Cmd 路径")
    parser.add_argument(
        "--near", choices=["R", "L"], default="R", help="近眼对应角色的哪一侧"
    )
    parser.add_argument(
        "--flip-x", action="store_true", help="目标绑定的水平正方向相反时启用"
    )
    parser.add_argument("--fps", type=float, help="输入为裸帧列表时的帧率")
    parser.add_argument("--out", type=Path, required=True, help="全新的本地输出目录")
    parser.add_argument("--engine", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if args.fps is not None and args.source is None:
        parser.error("--fps 只用于 --source")
    if args.solve_samples != bool(args.ue_cmd):
        parser.error("--solve-samples 和 --ue-cmd 必须同时使用")
    if args.solve_samples:
        from runpy import run_path

        if not args.ue_cmd.is_file():
            raise ValueError("需要指定本机 UnrealEditor-Cmd 的完整路径")
        out.mkdir(exist_ok=False, parents=True)
        run_path(str(HERE / "sample_host.py"))["solve"](args.ue_cmd, out)
        inputs = [
            (out / (name + ".json"), out / name, "engine-sample-" + name)
            for name in ("audio", "mono")
        ]
    else:
        inputs = [(args.source, out, "authored-demo" if args.demo else "user")]
    for path, dest, kind in inputs:
        data = (
            json.loads(
                path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_fields
            )
            if path
            else demo()
        )
        info = convert(data, dest, kind, args.near, args.flip_x, args.fps)
        print(
            f"{kind}  {info['frames']} frames at {info['fps']} fps  {info['source_channels']} -> {len(TARGETS)}"
        )
        print(dest / "index.html")
        print(dest / "report.json")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, OverflowError) as exc:
        print(f"performance / {exc}", file=sys.stderr)
        sys.exit(2)
