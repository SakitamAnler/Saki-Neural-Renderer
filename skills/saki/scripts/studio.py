"""Headless Blender entry points. Each job has a new local folder and an auditable log."""

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "blender"


def fingerprint(path):
    digest = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def locate(explicit):
    if explicit or os.getenv("SAKI_BLENDER"):
        candidates = [Path(explicit or os.environ["SAKI_BLENDER"])]
    else:
        candidates = []
        if os.name == "nt":
            import winreg

            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(
                        hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
                    ) as base:
                        for i in range(winreg.QueryInfoKey(base)[0]):
                            try:
                                with winreg.OpenKey(
                                    base, winreg.EnumKey(base, i)
                                ) as app:
                                    if (
                                        winreg.QueryValueEx(app, "DisplayName")[0]
                                        == "Blender"
                                    ):
                                        folder = winreg.QueryValueEx(
                                            app, "InstallLocation"
                                        )[0]
                                        if folder and Path(folder).is_absolute():
                                            candidates.append(
                                                Path(folder) / "blender.exe"
                                            )
                            except OSError:
                                pass
                except OSError:
                    pass
        if sys.platform == "darwin":
            candidates.append(Path("/Applications/Blender.app/Contents/MacOS/Blender"))
        found = shutil.which("blender")
        if found:
            candidates.append(Path(found))
    for path in candidates:
        if path.is_file():
            return path.resolve()
    raise ValueError("未找到 Blender，请用 --blender 指定可信的 Blender 可执行文件。")


def _process(blender, folder, script, args, blend=None, debug=False):
    command = [
        str(blender),
        "--background",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        "6",
    ]
    if debug:
        command.append("--debug-cycles")
    if blend:
        command.append(str(blend))
    command.extend(
        [
            "--python-exit-code",
            "3",
            "-P",
            str(SCRIPTS / (script + ".py")),
            "--",
            *map(str, args),
        ]
    )
    log = folder / (script + ".log")
    with log.open("xb") as f:
        run = subprocess.run(
            command,
            cwd=folder,
            check=False,
            stdout=f,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if run.returncode:
        note = "请确认已保存相机、只启用一个视图层、所选设备可用。" if debug else ""
        raise ValueError(f"Blender 退出码 {run.returncode}。{note}详见 {log}")
    return log


def _one(block, pattern):
    matches = re.findall(pattern, block, re.IGNORECASE | re.MULTILINE)
    return matches[0].strip() if len(matches) == 1 else ""


def check_log(block, shot, device):
    """Accept only the diagnostic evidence bounded by this pass's two markers."""
    label = shot["pass"]
    start, end = "SAKI_BEGIN_" + label, "SAKI_END_" + label
    lines = block.splitlines()
    if (
        lines.count(start) != 1
        or lines.count(end) != 1
        or lines.index(end) < lines.index(start)
    ):
        raise ValueError(f"{label} 缺少唯一的开始和结束标记。")
    part = "\n".join(lines[lines.index(start) + 1 : lines.index(end)])
    if re.search(r"^SAKI_(?:END|BEGIN)_", part, re.MULTILINE):
        raise ValueError(f"{label} 混入其它渲染段。")
    render = _one(part, r"\|\s*Path tracing on:\s*([^\r\n]+)")
    denoise = _one(part, r"\|\s*Denoising on:\s*([^\r\n]+)")
    kind = _one(part, r"\|\s*Type:\s*(OptiX|OpenImageDenoise|OpenImageDenoise GPU)\s*$")
    timing = _one(part, r"\|\s*Denoiser\s+([0-9.]+)\s+[0-9.]+\s*$")
    finished = _one(part, r"\|\s*Total render time:\s*([0-9.]+)\s*$")
    actual_samples = _one(
        part, r"^[ \t]*\|[ \t]*Rendered ([0-9]+) samples? in [0-9.e+-]+ seconds[ \t]*$"
    )
    hardware = _one(part, r"\|[ \t]*Hardware Ray-Tracing:[ \t]*(On|Off)[ \t]*$")
    enabled = shot["filterRequest"] != "OFF"
    # Cycles may reuse its kernels. The per-pass Denoiser section still reports
    # the actual enabled flag even if the kernel feature list was not printed.
    features = re.findall(
        r"\|[ \t]*Use Denoising (True|False)[ \t]*$", part, re.MULTILINE
    )
    summaries = re.findall(
        r"\|[ \t]*Denoiser:[ \t]*\n[ \t]*\|[ \t]*Use:[ \t]*(True|False)[ \t]*$",
        part,
        re.MULTILINE,
    )
    flags = features + summaries
    if (
        not finished
        or not render
        or not flags
        or len(features) > 1
        or len(summaries) > 1
        or any(value != str(enabled) for value in flags)
    ):
        raise ValueError(f"{label} 缺少 Cycles 执行记录，请核对 shot.log。")
    if not actual_samples or int(actual_samples) != shot.get("samples"):
        raise ValueError(f"{label} 实际采样数与请求不符或缺失。")
    if device == "optix":
        if "(OptiX)" not in render or hardware != "On":
            raise ValueError(f"{label} 没有确认 OptiX 硬件追踪。")
        if enabled and (
            "(OptiX)" not in denoise
            or kind != "OptiX"
            or not timing
            or float(timing) <= 0
        ):
            raise ValueError(f"{label} 缺少 OptiX 降噪的设备、类型或实际耗时。")
    elif (
        device != "cpu"
        or "(CPU)" not in render
        or (
            enabled
            and ("(CPU)" not in denoise or kind != "OpenImageDenoise" or not timing)
        )
    ):
        raise ValueError(f"{label} 未确认 CPU 运行路径。")
    if not enabled and (kind or timing or denoise):
        raise ValueError("未降噪的基线存在降噪记录。")
    return {
        "pathTracingOn": render.split(" [")[0],
        "denoisingOn": denoise.split(" [")[0],
        "hardwareRayTracing": hardware or None,
        "samples": int(actual_samples),
        "filterReported": kind,
        "filterSeconds": float(timing) if timing else None,
        "renderSeconds": float(finished),
    }


def check_outputs(folder, records):
    low = {}
    log = (folder / "shot.log").read_text(encoding="utf-8", errors="replace")
    for shot in records["shots"]:
        label = shot["pass"]
        path = folder / (label + ".png")
        with path.open("rb") as f:
            head = f.read(24)
        if (
            len(head) != 24
            or head[:8] != b"\x89PNG\r\n\x1a\n"
            or list(struct.unpack(">II", head[16:24])) != records["resolution"]
        ):
            raise ValueError(f"{label} 文件尺寸与本次渲染不符。")
        shot["sha256"] = fingerprint(path)
        shot["observed"] = check_log(log, shot, records["deviceRequest"])
        low[label] = shot
    a, b = low["raw"], low["filtered"]
    if (
        a["samples"] != b["samples"]
        or a["filterRequest"] != "OFF"
        or b["filterRequest"] == "OFF"
        or a["observed"]["pathTracingOn"] != b["observed"]["pathTracingOn"]
    ):
        raise ValueError("两次拍摄的采样或设备不一致。")
    records["sameFileBytes"] = a["sha256"] == b["sha256"]


def run(args, *, base=None):
    sample = args.command == "sample"
    if not sample:
        source = args.source.expanduser().resolve()
        if not source.is_file() or source.suffix.lower() != ".blend":
            raise ValueError("请指定已保存的本地 .blend 文件。")
    if bool(args.scalp) != bool(args.guides):
        raise ValueError("--scalp 与 --guides 需要同时指定。")
    if (
        not 128 <= args.width <= 4096
        or not 1 <= args.samples < args.final_samples <= 4096
    ):
        raise ValueError(
            "宽度应在 128 到 4096 之间，采样应满足 1 ≤ 对照 < 出图 ≤ 4096。"
        )
    blender = locate(args.blender)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    folder = (
        args.out.resolve()
        if getattr(args, "out", None)
        else (base or Path.cwd()) / "Artifacts" / (args.command + "-" + stamp)
    )
    folder.mkdir(parents=True, exist_ok=False)
    if sample:
        source = folder / "camera.blend"
        _process(blender, folder, "rangefinder", [source])
    original = fingerprint(source)
    audit = folder / "asset.json"
    names = [args.scalp, args.guides] if args.scalp else []
    _process(blender, folder, "inspect_asset", [audit, *names], source)
    summary = json.loads(audit.read_text(encoding="utf-8"))
    summary["blendSha256"] = original
    audit.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if sample:
        _process(blender, folder, "export_prop", [folder / "SM_SakiCamera.fbx"], source)
    if args.command == "inspect":
        if args.views:
            opts = {
                "size": args.width,
                "only": args.only,
                "omit": args.omit,
                "peel": args.peel,
            }
            (folder / "views-request.json").write_text(
                json.dumps(opts), encoding="utf-8"
            )
            _process(blender, folder, "views", [folder], source)
            body = (HERE / "views.html").read_text(encoding="utf-8")
            audit = folder / "index.html"
            audit.write_text(
                body.replace("__PEEL__", "true" if args.peel else "false"),
                encoding="utf-8",
            )
        if original != fingerprint(source):
            raise ValueError("检查时源工程发生变化，请重新确认版本。")
        return audit
    _process(
        blender,
        folder,
        "shot",
        [
            folder,
            args.device,
            args.width,
            args.samples,
            args.final_samples,
            args.command,
        ],
        source,
        debug=True,
    )
    if original != fingerprint(source):
        raise ValueError("渲染期间源工程发生变化，对照已中止。")
    return review_render(folder, original)


def review_render(folder, original):
    records = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
    records["blendSha256"] = original
    check_outputs(folder, records)
    (folder / "render.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    template = (HERE / "review.html").read_text(encoding="utf-8")
    data = (
        json.dumps(records, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    page = folder / "index.html"
    page.write_text(template.replace("__SHOT_RECORD__", data), encoding="utf-8")
    return page


def main(argv=None, *, base=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Saki | Blender 工程检查、样片与渲染")
    parser.add_argument("command", choices=["sample", "inspect", "render"])
    parser.add_argument("--blender", type=Path, help="可信的 Blender 5.3 程序")
    parser.add_argument("--engine", help=argparse.SUPPRESS)
    parser.add_argument("--source", type=Path, help="本地 .blend 源文件")
    parser.add_argument("--scalp", help="可选的发根承载网格名")
    parser.add_argument("--guides", help="对应的 Curve 或 Curves 对象名")
    parser.add_argument(
        "--views", action="store_true", help="生成六个等比例视角的白模检查页"
    )
    for key, title in [
        ("only", "仅检查"),
        ("omit", "在两侧排除"),
        ("peel", "另拍隐藏该部件的对照"),
    ]:
        parser.add_argument(
            "--" + key,
            action="append",
            default=[],
            help=title + "，可重复指定完整集合名或对象名",
        )
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--samples", type=int, default=8, help="同采样对照")
    parser.add_argument("--final-samples", type=int, default=96, help="高采样版本")
    parser.add_argument("--device", choices=["cpu", "optix"], default="cpu")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--out", type=Path, help="可选独立输出目录，拒绝覆盖已有目录")
    args = parser.parse_args(argv)
    if args.command == "sample" and args.source:
        parser.error("sample 使用自建的相机，请用 render 拍自己的模型")
    if args.command != "sample" and not args.source:
        parser.error("指定 --source 项目.blend")
    if args.command != "inspect" and (
        args.views or args.only or args.omit or args.peel
    ):
        parser.error("分层选项只用于 inspect --views")
    if (
        args.command == "inspect"
        and not args.views
        and (args.open or args.only or args.omit or args.peel)
    ):
        parser.error("请用 inspect --views 启用白模检查与分层对照。")
    output = run(args, base=base)
    print(output)
    if args.open:
        import webbrowser

        if not webbrowser.open(output.as_uri()):
            print("请在浏览器中打开上面的文件。", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        sys.exit(f"studio / {exc}")
