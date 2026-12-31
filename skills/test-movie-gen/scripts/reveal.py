"""Make a silent breakdown from a trusted scene or registered PNG sequences."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from shot_plan import (
    default_plan,
    intro_span,
    read,
    source,
    spread_default,
    timeline,
    validate,
)

HERE = Path(__file__).resolve().parent


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", help=argparse.SUPPRESS)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--demo",
        action="store_true",
        help="Build an original animated chime in Blender",
    )
    mode.add_argument("--source", type=Path, help="Trusted .blend with a camera")
    mode.add_argument(
        "--recipe", type=Path, help="Shot plan, relative paths start at the JSON"
    )
    p.add_argument("--out", type=Path, help="New folder (required except for checks)")
    p.add_argument("--blender", type=Path, help="Executable, or set SAKI_BLENDER")
    p.add_argument(
        "--device",
        choices=["cpu", "optix", "cuda", "hip", "metal", "oneapi"],
        default="cpu",
    )
    p.add_argument("--threads", type=int, default=6, help="Blender CPU threads")
    p.add_argument("--first", type=int, help="First frame in --source")
    p.add_argument(
        "--frames",
        type=int,
        help="Source frame count before the layer shot (up to 120 by default)",
    )
    p.add_argument(
        "--fps",
        type=int,
        help="Default to the nearest integer scene rate (24 for demo)",
    )
    p.add_argument(
        "--width",
        type=int,
        help="Master width for demo/source. Default width 896, preserve scene aspect",
    )
    p.add_argument("--height", type=int, help="Master height override for demo/source")
    p.add_argument(
        "--close-frames",
        type=int,
        help="Focus dissolve to frame one for --source. Use 0 for a clean ending.",
    )
    p.add_argument(
        "--camera", help="Override active camera and camera markers in --source"
    )
    p.add_argument(
        "--hair-pair",
        nargs=2,
        metavar=("CARDS", "GROOM"),
        help="Two independently switchable collections in --source",
    )
    p.add_argument(
        "--guide-collection",
        metavar="GUIDES",
        help="Render a third independent collection of guide curves on the middle plate",
    )
    spread = p.add_mutually_exclusive_group()
    spread.add_argument(
        "--spread",
        action="store_true",
        help="Insert a 3D three-plate shot (default with demo and hair pair)",
    )
    spread.add_argument(
        "--no-spread",
        action="store_true",
        help="Omit the plate shot, e.g. for PNG-only edits",
    )
    p.add_argument(
        "--title", help="Short opening title. Use A-Z for the drawn capitals"
    )
    p.add_argument("--lang", choices=("en", "zh"), default="en", help="Phase headings")
    p.add_argument(
        "--font", type=Path, help="Local fallback font for non-Latin headings"
    )
    p.add_argument(
        "--no-labels",
        action="store_true",
        help="Suppress the title, headings and plate labels",
    )
    p.add_argument("--samples", type=int, default=12, help="Cycles sample limit")
    p.add_argument(
        "--stack-samples", type=int, help="Cycles sample limit for the display only"
    )
    p.add_argument(
        "--web-width", type=int, default=1024, help="WebP width, never upscales"
    )
    p.add_argument("--quality", type=int, default=86, help="WebP quality, 1-100")
    p.add_argument(
        "--resume",
        action="store_true",
        help="Reuse complete frames for the same input and rendering settings",
    )
    check = p.add_mutually_exclusive_group()
    check.add_argument(
        "--plan-only",
        action="store_true",
        help="Print timing without requiring files or dependencies",
    )
    check.add_argument(
        "--validate-only",
        action="store_true",
        help="Check inputs and dependencies without rendering",
    )
    return p


def inherit_camera(args, info):
    if args.height is None:
        args.height = 2 * round((args.width or 896) / info["aspect"] / 2)
    if args.first is None:
        args.first = info["first"]
    if args.fps is None:
        args.fps = round(info["fps"])
    if args.frames is None:
        args.frames = min(120, max(24, info["last"] - args.first + 1))
    args.has_focus = info["has_focus"]


def probe(args):
    if args.source.suffix.lower() != ".blend" or not args.source.is_file():
        raise ValueError("--source needs an existing Blender .blend file")
    if not 1 <= args.threads <= 1024:
        raise ValueError("Check --threads (1 through 1024)")
    args.blender = locate(args.blender)
    with tempfile.TemporaryDirectory(prefix="saki-camera-") as folder:
        dest = Path(folder)
        run_blender(
            args,
            "inspect_source",
            dest,
            {
                "first": args.first,
                "frames": args.frames,
                "fps": args.fps,
                "camera": args.camera,
                "sets": list(args.hair_pair or [])
                + ([args.guide_collection] if args.guide_collection else []),
            },
            args.source.resolve(),
        )
        info = read(dest / "camera.json")
    inherit_camera(args, info)
    print(
        f"Camera {info['camera']} | source {info['fps']:.4g} fps | {info['first']}..{info['last']}"
    )
    if args.first < info["first"] or args.first + args.frames - 1 > info["last"]:
        print("The selected frame range extends beyond the scene timeline.")
    if abs(args.fps - info["fps"]) > 0.0001:
        print(
            "Output timing uses integer fps. Source animation is sampled once per scene frame."
        )


def plan_for(args):
    for opt, low, high in [
        ("quality", 1, 100),
        ("samples", 1, 65536),
        ("stack_samples", 1, 65536),
        ("threads", 1, 1024),
        ("web_width", 64, 16384),
        ("width", 64, 16384),
        ("height", 64, 16384),
        ("fps", 1, 120),
        ("frames", 24, 1048574),
    ]:
        value = getattr(args, opt)
        if value is not None and not low <= value <= high:
            raise ValueError(f"Check --{opt.replace('_', '-')} ({low} through {high})")
    if args.guide_collection is not None and (
        not args.hair_pair or args.no_spread or not args.guide_collection.strip()
    ):
        raise ValueError(
            "--guide-collection requires --hair-pair and an enabled spread"
        )
    if not args.source and (args.hair_pair or args.camera or args.first is not None):
        raise ValueError("--hair-pair, --camera and --first apply to --source only")
    if args.recipe:
        if any(v is not None for v in [args.frames, args.fps, args.width, args.height]):
            raise ValueError("Change size, fps and frame ranges in the recipe")
        root = args.recipe.resolve().parent
        plan = read(args.recipe)
        if not isinstance(plan, dict):
            raise ValueError("Use a JSON object")
    else:
        w = args.width or 896
        h = args.height or 2 * round(w * 27 / 128)
        n = args.frames or 120
        first = args.first if args.first is not None else 1
        root = (
            Path.cwd()
            if args.source
            else (args.out or Path.cwd()).resolve() / "work" / "demo"
        )
        file = args.source.resolve() if args.source else "windbell.blend"
        plan = default_plan(
            file,
            first,
            first + n - 1,
            args.fps or 24,
            [w, h],
            args.hair_pair,
            args.demo,
            args.camera,
            getattr(args, "has_focus", True),
        )
    if args.close_frames is not None and not args.source:
        raise ValueError("--close-frames applies only to --source")
    if args.source:
        length = plan["passes"][-1]["frames"][1] - plan["passes"][-2]["frames"][1]
        close = min(round(plan["fps"] * 0.5), int(length * 0.58))
        plan["close_frames"] = (
            args.close_frames
            if args.close_frames is not None
            else (close if close >= 2 else 0)
        )
    if args.title is not None:
        plan["opening"] = args.title.strip().upper()
    if args.demo:
        fps = plan["fps"]
        fade = max(4, round(0.40 * fps))
        # Keep a readable first phase, even when the shot is shorter than one second.
        room = spread_default(plan)["frame"] - first
        join = min(max(2, round(room * 0.48)), max(2, round(0.52 * fps)))
        plan["intro"] = {
            "images": "../finish/F{frame:06d}.png",
            "matte": "../mask/F{frame:06d}.png",
            "frames": [n + fade + 1, n + fade + max(12, round(2.15 * fps))],
            "join": join,
            "loop": {"first": n + 1, "overlap": 0, "title": fade},
            "stretch": 0.69,
            "exposure": 0.85,
        }
    if args.no_spread:
        plan.pop("spread", None)
    validate(plan)
    if (
        not args.no_spread
        and (args.spread or args.demo or args.hair_pair)
        and "spread" not in plan
    ):
        plan["spread"] = spread_default(plan)
    if args.guide_collection:
        plan["sets"].append(args.guide_collection)
        plan["spread"]["guide"] = args.guide_collection
    return root, validate(plan)


def locate(supplied):
    if supplied or os.getenv("SAKI_BLENDER"):
        options = [Path(supplied or os.environ["SAKI_BLENDER"])]
    else:
        options = []
        found = shutil.which("blender")
        if found:
            options.append(Path(found))
        if sys.platform == "darwin":
            options.append(Path("/Applications/Blender.app/Contents/MacOS/Blender"))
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
                                        path = Path(
                                            winreg.QueryValueEx(app, "InstallLocation")[
                                                0
                                            ]
                                        )
                                        if path.is_absolute():
                                            options.append(path / "blender.exe")
                            except OSError:
                                pass
                except OSError:
                    pass
    for path in options:
        if path.is_file():
            return path.resolve()
    raise ValueError(
        "没有找到 Blender。用 --blender 指定本机可执行文件，或设置 SAKI_BLENDER。"
    )


def run_blender(args, script, folder, job, source_file=None):
    from shot_edit import save_json

    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "job.json"
    save_json(file, job)
    cmd = [
        str(args.blender),
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        str(args.threads),
    ]
    if source_file:
        cmd.append(str(source_file))
    cmd.extend(
        [
            "--python-exit-code",
            "1",
            "-P",
            str(HERE / (script + ".py")),
            "--",
            str(folder if script == "stack_blender" else file),
        ]
    )
    log = folder / "run.log"
    if script == "inspect_source":
        print("Reading camera and active collections", flush=True)
    else:
        print("Rendering", folder.name, "|", log, flush=True)
    with log.open("wb") as stream:
        result = subprocess.run(
            cmd,
            cwd=folder,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if result.returncode:
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 1600))
            tail = stream.read().decode("utf-8", "replace")
        if script == "inspect_source":
            raise ValueError("Blender could not prepare this shot.\n" + tail)
        raise ValueError(f"Blender failed. See {log}\n{tail}")


def external_files(root, p):
    for part in p["passes"] + ([p["intro"]] if "intro" in p else []):
        for key in ("blend", "projection"):
            if key in part:
                yield root / part[key]
        if "sr_report" in part and (root / part["sr_report"]).is_file():
            yield root / part["sr_report"]
        a, b = part["frames"]
        frames = intro_span(part) if part is p.get("intro") else range(a, b + 1)
        for key in ("images", "matte"):
            if key in part:
                for f in frames:
                    yield root / part[key].format(frame=f)
    for plate in p.get("spread", {}).get("plates", []):
        yield root / plate["image"]


def identity(args, root, plan):
    """Identify explicitly named inputs and code. External .blend caches are not embedded."""
    from shot_edit import digest

    h = hashlib.sha256()

    def record(data):
        h.update(json.dumps(data, ensure_ascii=True, sort_keys=True).encode())

    record(
        {
            "plan": plan,
            "demo": args.demo,
            "device": args.device,
            "samples": args.samples,
            "stack": args.stack_samples,
            "labels": not args.no_labels,
        }
    )
    if args.blender:
        stat = args.blender.stat()
        record([str(args.blender), stat.st_size, stat.st_mtime_ns])
    for file in sorted(HERE.glob("*.py")):
        record([file.name, digest(file)])
    if not args.demo:
        for file in sorted(set(external_files(root, plan))):
            record([str(file.resolve()), digest(file)])
    return h.hexdigest()


def project_snapshot(root, plan):
    from shot_edit import digest

    projects = {
        (root / part["blend"]).resolve() for part in plan["passes"] if "blend" in part
    }
    return {str(p): digest(p) for p in sorted(projects)}


def bind_projects(root, plan, work):
    """Remember generated .blend files too, before the first pass can write any frames."""
    from shot_edit import save_json

    projects = project_snapshot(root, plan)
    record = work / "projects.json"
    if record.is_file():
        if read(record) != projects:
            raise ValueError(
                "Blender source changed since the first render. Choose a new output."
            )
    elif any((work / p["id"]).is_dir() for p in plan["passes"] if "blend" in p):
        raise ValueError(
            "Rendered frames lack original project record. Choose a new output."
        )
    else:
        save_json(record, projects)
    return projects


def prepare(out, code, resume):
    from shot_edit import save_json

    work = out / "work"
    job = work / "identity.json"
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        if not resume:
            raise ValueError("Choose an empty output or --resume for this exact run")
        if not job.is_file() or read(job) != {"job": code}:
            raise ValueError(
                "This output belongs to other inputs, settings or code. Choose a new folder."
            )
        if work.is_symlink():
            raise ValueError("Use a local working folder")
    else:
        work.mkdir(parents=True, exist_ok=True)
        save_json(job, {"job": code})
    return work


def phase(args, plan, root, work, part, *, wire=False, holdout=False):
    from shot_edit import check_png

    dest = work / ("wire" if wire else part["id"])
    job = {
        "pass": part,
        "sets": plan.get("sets", []),
        "device": args.device,
        "samples": args.samples,
        "wire": wire,
        "fps": plan["fps"],
        "size": plan["size"],
        "resume": args.resume,
    }
    if holdout:
        job.update(holdout=True, samples=min(args.samples, 8))
    if args.resume and dest.is_dir():
        a, b = part["frames"]
        for f in range(a, b + 1):
            pic = dest / f"F{f:06d}.png"
            record = pic.with_suffix(".json")
            if pic.is_file() and record.is_file():
                try:
                    check_png(pic, plan["size"])
                    info = read(record)
                    if info["frame"] != f or not info.get("world"):
                        raise ValueError("Wrong frame")
                except (OSError, ValueError, SyntaxError, TypeError, KeyError):
                    print("Re-rendering", pic.name)
                    record.unlink()
    run_blender(args, "render_blender", dest, job, (root / part["blend"]).resolve())


def verify_cameras(plan, root, cache):
    """Only registered dissolves require the same transform and projection at each frame."""
    checked = 0
    for left, right in zip(plan["passes"], plan["passes"][1:]):
        if (
            "blend" not in left
            or "blend" not in right
            or right.get("transition") == "cut"
        ):
            continue
        for f in range(right["frames"][0], left["frames"][1] + 1):
            a, b = (
                read(source(root, cache, part, f).with_suffix(".json"))
                for part in (left, right)
            )
            for field in ("world", "projection"):
                for record in (a, b):
                    matrix = record.get(field)
                    if (
                        record.get("frame") != f
                        or not isinstance(matrix, list)
                        or len(matrix) != 4
                        or any(
                            not isinstance(row, list)
                            or len(row) != 4
                            or any(type(v) not in (int, float) for v in row)
                            for row in matrix
                        )
                    ):
                        raise ValueError(f"Incomplete camera {field} at frame {f}")
                error = max(
                    abs(x - y)
                    for r, s in zip(a[field], b[field], strict=True)
                    for x, y in zip(r, s, strict=True)
                )
                if error > 1e-5:
                    raise ValueError(
                        f"Camera {field} disagrees at frame {f}. Match cameras or use cut."
                    )
            checked += 1
    return checked


def verify_guide_plate(a, guide, b, f, root, work):
    # A cut between live shots still needs one pose for the three simultaneous plates.
    parts = [dict(p, frames=[f, f], transition="match") for p in (a, guide, b)]
    if verify_cameras({"passes": parts}, root, work) != 2:
        raise ValueError("Cannot register all three plates at their shared frame")


def plates(args, plan, root, work):
    from PIL import Image, ImageFilter, ImageOps

    cfg = plan["spread"]
    if "plates" in cfg:
        return [
            dict(item, image=str((root / item["image"]).resolve()))
            for item in cfg["plates"]
        ]
    f = cfg["frame"]
    a, b = plan["passes"][:2]
    left, right = [source(root, work, part, f) for part in [a, b]]
    if "guide" in cfg:
        guide = dict(
            a, id="study-guides", frames=[f, f], show=[cfg["guide"]], look="studio"
        )
        phase(args, plan, root, work, guide)
        verify_guide_plate(a, guide, b, f, root, work)
        middle = source(root, work, guide, f)
        title = "GUIDES"
    elif "blend" in a:
        phase(args, plan, root, work, dict(a, frames=[f, f]), wire=True)
        middle = work / "wire" / f"F{f:06d}.png"
        title = "WIRE"
    else:
        # This is a contour diagnostic. It is never presented as real mesh edges or guides.
        middle = work / "edges.png"
        with Image.open(left) as img:
            lines = ImageOps.autocontrast(
                img.convert("L").filter(ImageFilter.FIND_EDGES)
            )
            ImageOps.colorize(lines, "#08172d", "#8acded").save(middle)
        title = "EDGES"

    def heading(part, fallback):
        word = part["caption"].upper()
        if len(word) <= 15 and all(c == " " or "A" <= c <= "Z" for c in word):
            return word
        return fallback

    return [
        {"title": heading(a, "BEFORE"), "image": str(left)},
        {"title": title, "image": str(middle)},
        {"title": heading(b, "AFTER"), "image": str(right)},
    ]


def stack(args, plan, root, work):
    from shot_edit import check_png

    cfg = plan["spread"]
    out = work / "stack"
    job = {
        "size": plan["size"],
        "fps": plan["fps"],
        "frames": cfg["frames"],
        "plates": plates(args, plan, root, work),
        "save": True,
        "labels": not args.no_labels,
        "registration": cfg.get("registration", [0.5, 0.5, 1.0]),
        "motion": {**plan.get("motion", {}), **cfg.get("motion", {})},
        "samples": args.stack_samples or args.samples,
        "resume": args.resume,
        "device": args.device,
    }

    def files():
        for i in range(1, cfg["frames"] + 1):
            yield out / f"F{i:04d}.png"

    if args.resume:
        for frame in files():
            if frame.is_file():
                try:
                    check_png(frame, plan["size"])
                except (OSError, ValueError, SyntaxError):
                    frame.unlink()
    run_blender(args, "stack_blender", out, job)
    for frame in files():
        check_png(frame, plan["size"])
    return out


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    if sys.version_info < (3, 11):  # noqa: UP036 - also installed as a standalone script
        raise ValueError("Use Python 3.11 or newer")
    if args.source and not args.plan_only:
        probe(args)
    root, plan = plan_for(args)
    uses_blender = bool("spread" in plan or any("blend" in p for p in plan["passes"]))
    count = sum(1 for _ in timeline(plan))
    print(
        f"{plan['size'][0]} x {plan['size'][1]} | {count} frames | {plan['fps']} fps | {count / plan['fps']:.3f} s"
    )
    if args.plan_only:
        print(
            "Timing only. Media, cameras, renderer and effects have not been checked."
        )
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return
    if not args.out and not args.validate_only:
        raise ValueError("Specify a new directory with --out")
    out = (args.out or Path.cwd()).resolve()
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        from PIL import features
        from shot_edit import Edit, check_material, export, save_json
    except ImportError as exc:
        raise ValueError(
            f'Install in a virtual environment: python -m pip install -r "{HERE / "requirements.txt"}"\n{exc}'
        ) from exc
    if not features.check("webp"):
        raise ValueError("Install Pillow with WebP support")
    if args.font and not args.no_labels:
        args.font = str(args.font.resolve())
        if not Path(args.font).is_file():
            raise ValueError("Check the local font path")
    if not args.no_labels:
        from shot_titles import Titles

        Titles(plan, [False] * len(plan["passes"]), args.lang, args.font)
    ffmpeg = get_ffmpeg_exe()
    args.blender = locate(args.blender) if uses_blender else None
    if not args.demo:
        check_material(root, plan, out / "work", skip_blender=True)
    if args.validate_only:
        print(
            "Inputs and executables checked. No frames were rendered. Only --source probes the active camera."
        )
        return
    code = identity(args, root, plan)
    work = prepare(out, code, args.resume)
    save_json(work / "plan.json", plan)
    prelude = plan.get("intro") if args.demo else None
    handle = prelude["frames"][1] - (args.frames or 120) if prelude else 0
    if args.demo and not (args.resume and (root / "windbell.blend").is_file()):
        run_blender(
            args,
            "make_chime",
            root,
            {
                "fps": plan["fps"],
                "frames": args.frames or 120,
                "handle": handle,
                "size": plan["size"],
            },
        )
    projects = bind_projects(root, plan, work)
    for part in plan["passes"]:
        if prelude and part is plan["passes"][-1]:
            first, tail = part["frames"]
            phase(args, plan, root, work, dict(part, frames=[first, tail + handle]))
            phase(
                args,
                plan,
                root,
                work,
                dict(
                    part,
                    frames=[tail + 1, tail + handle],
                    id="mask",
                    show=["Silk filaments", "Gilding"],
                ),
                holdout=True,
            )
        elif "blend" in part:
            phase(args, plan, root, work, part)
    check_material(root, plan, work)
    pairs = verify_cameras(plan, root, work)
    print(
        "Blender frame pairs with matching transforms and projection:",
        pairs,
        flush=True,
    )
    layers = stack(args, plan, root, work) if "spread" in plan else None

    def check_inputs():
        if project_snapshot(root, plan) != projects or code != identity(
            args, root, plan
        ):
            raise ValueError(
                "A source or script changed during rendering. Choose a new output."
            )

    check_inputs()
    edit = Edit(
        plan,
        root,
        work,
        layers,
        labels=not args.no_labels,
        lang=args.lang,
        font=args.font,
    )
    edit.check_inputs = check_inputs
    if len(projects) == 1 and all("blend" in part for part in plan["passes"]):
        edit.source_blend_sha256 = next(iter(projects.values()))
    summary = export(edit, out, ffmpeg, args.web_width, args.quality)
    print(
        f"Decoded {summary['mp4']['decoded']} frames | loop {summary['webp']['ms']} ms"
    )
    print(out / "index.html")


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        RuntimeError,
        OSError,
        SyntaxError,
        subprocess.SubprocessError,
    ) as exc:
        raise SystemExit(f"test-movie-gen: {exc}") from None
