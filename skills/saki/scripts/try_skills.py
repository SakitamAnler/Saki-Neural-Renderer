"""Run the public exercises from a checkout or a separate six-skill installation."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ENTRIES = {
    "saki": "studio",
    "saki-groom": "groom",
    "saki-nvidia": "evidence",
    "saki-performance": "performance",
    "saki-verify": "verify",
    "test-movie-gen": "reveal",
}


def preflight(parser, root, hair, blender):
    req = {}
    if hair:
        req["saki-groom"] = ["numpy", "scipy"]
    if blender:
        req["test-movie-gen"] = ["PIL", "numpy", "imageio_ffmpeg"]
    if not req:
        return
    # Match the isolated interpreter used below, including the absence of PYTHONPATH.
    names = sorted({key for libs in req.values() for key in libs})
    probe = subprocess.run(
        [
            sys.executable,
            "-E",
            "-B",
            "-c",
            "import sys,importlib.util; print(' '.join(n for n in sys.argv[1:] if importlib.util.find_spec(n) is None))",
            *names,
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    missing = set(probe.stdout.split()) & set(names)
    if missing:
        files = " ".join(
            f'-r "{root / s / "scripts/requirements.txt"}"'
            for s, libs in req.items()
            if missing.intersection(libs)
        )
        parser.error(
            f"Missing {', '.join(sorted(missing))}. Install in a virtual environment with python -m pip install {files}"
        )


def review_page(out, summary):
    modes = {
        "gaze": (
            "01",
            "眼神与眨眼",
            "拖到第一次闭眼的位置，看近眼和远眼何时合拢。这里使用编排的曲线。",
        ),
        "after": (
            "02",
            "发根与发尖",
            "点“定位最大改动”，看内层发束。换到侧面，确认发根没有滑动。",
        ),
        "camera": (
            "03",
            "材质与降噪",
            "四张图来自同一台相机。比较镜圈刻字和玻璃上的反光。",
        ),
        "views": ("04", "六个方向", "从正面转到侧面，再检查机身底部与取景窗的比例。"),
    }
    films = ""
    for directory, title, note in [
        ("silk", "SILK", "刚生成的三束头发 · 发片、导向与发丝"),
        ("movie", "CAMERA", "刚生成的相机 · 形体、材质与布光"),
    ]:
        if (out / directory / "index.html").is_file():
            films += f'<a class="film" href="{directory}/index.html"><img alt="" src="{directory}/portrait-still.webp"><span><strong>{title}</strong><small>{note}</small></span><b aria-hidden="true">▶</b></a>'
    cards = ""
    for directory, (num, title, hint) in modes.items():
        if (out / directory / "index.html").is_file():
            cards += f'<a class="study" href="{directory}/index.html"><span>{num}</span><strong>{title} ↗</strong><small>{hint}</small></a>'
    rows = "".join(
        f'<li><a href="{step["step"]}.txt">{step["step"]}</a></li>'
        for step in summary["steps"]
    )
    template = Path(__file__).with_name("workshop.html").read_text(encoding="utf-8")
    for key, value in [
        ("FILMS", films),
        ("CARDS", cards),
        ("STEPS", rows),
        ("COUNT", str(len(summary["steps"]))),
    ]:
        template = template.replace(f"<!--{key}-->", value)
    (out / "index.html").write_text(template, encoding="utf-8")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--skills",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Root containing six skill folders, e.g. .agents/skills",
    )
    p.add_argument("--out", type=Path, required=True, help="New local exercise folder")
    p.add_argument(
        "--blender",
        type=Path,
        help="Also render a camera, six views and a short film with Blender 5.3",
    )
    p.add_argument(
        "--hair",
        action="store_true",
        help="Also generate and compare three locks with NumPy + SciPy",
    )
    args = p.parse_args()
    root = args.skills.resolve()
    out = args.out.resolve()
    blender = args.blender.resolve() if args.blender else None
    if blender and not blender.is_file():
        p.error("Provide an existing --blender executable")
    files = {
        name: root / name / "scripts" / (cmd + ".py") for name, cmd in ENTRIES.items()
    }
    for name, file in files.items():
        if not (file.is_file() and (root / name / "SKILL.md").is_file()):
            p.error(f"Missing {name} in {root}")
        if out.is_relative_to(root / name):
            p.error("Keep new output outside the installed skills")
    if out.exists():
        p.error("Use a new --out directory")
    preflight(p, root, args.hair, blender)
    out.mkdir(parents=True)
    results = []

    def run(name, *arguments):
        step = f"{len(results) + 1:02d}-{name}"
        log = out / (step + ".txt")
        print(step, *arguments, flush=True)
        with log.open("xb") as f:
            result = subprocess.run(
                [
                    sys.executable,
                    "-E",
                    "-B",
                    "-X",
                    "utf8",
                    str(files[name]),
                    *map(str, arguments),
                ],
                cwd=out,
                stdout=f,
                stderr=subprocess.STDOUT,
                check=False,
            )
        results.append({"step": step, "exit": result.returncode})
        if result.returncode:
            raise SystemExit(f"Failed step {step}. See {log}")

    run("saki", "--help")
    run("saki-groom", "--case")
    run("saki-performance", "--demo", "--out", "gaze")
    run("saki-nvidia", "--demo", "--require-pair", "--out", "synthetic.json")
    run("saki-verify", "--demo")
    run("saki-verify", "--source", "synthetic.json")
    run("saki-verify", "--source", "gaze")
    run("test-movie-gen", "--demo", "--plan-only")
    run(
        "test-movie-gen",
        "--recipe",
        root / "test-movie-gen/examples/reply.json",
        "--plan-only",
    )
    if args.hair:
        run("saki-groom", "--demo", "--out", "before")
        run(
            "saki-groom",
            "--source",
            root / "saki-groom/examples/fringe-retouch.json",
            "--compare",
            "before",
            "--out",
            "after",
            *(["--blender", blender, "--stage"] if blender else []),
        )
        run("saki-verify", "--source", "after", "--against", "before")
    if blender:
        run(
            "saki",
            "sample",
            "--out",
            "camera",
            "--width",
            512,
            "--samples",
            4,
            "--final-samples",
            16,
            "--blender",
            blender,
        )
        project = Path("camera/camera.blend")
        run("saki-verify", "--source", "camera", "--against", project)
        run(
            "saki",
            "inspect",
            "--source",
            project,
            "--views",
            "--out",
            "views",
            "--width",
            384,
            "--blender",
            blender,
        )
        run("saki-verify", "--source", "views")
        run("saki-verify", "--source", "views/asset.json", "--against", project)
        run(
            "test-movie-gen",
            "--source",
            project,
            "--blender",
            blender,
            "--title",
            "CAMERA",
            "--width",
            512,
            "--frames",
            72,
            "--samples",
            5,
            "--threads",
            4,
            "--out",
            "movie",
        )
        run("saki-verify", "--source", "movie", "--decode", "--against", project)
        if args.hair:
            study = Path("after/Study.blend")
            run(
                "test-movie-gen",
                "--source",
                study,
                "--blender",
                blender,
                "--hair-pair",
                "Cards",
                "Strands",
                "--guide-collection",
                "Guides",
                "--title",
                "SILK",
                "--width",
                512,
                "--samples",
                6,
                "--stack-samples",
                4,
                "--threads",
                4,
                "--out",
                "silk",
            )
            run("saki-verify", "--source", "silk", "--decode", "--against", study)
    summary = {
        "steps": results,
        "blender_rendered": bool(blender),
        "fringe_generated": args.hair,
        "fringe_filmed": bool(args.hair and blender),
        "presentation": "synthetic",
        "performance": "authored-demo",
        "visual_approval": False,
    }
    (out / "exercise.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    review_page(out, summary)
    print(f"{len(results)} checks. Open {out / 'index.html'} for visual inspection.")


if __name__ == "__main__":
    main()
