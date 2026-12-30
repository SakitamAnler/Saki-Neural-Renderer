"""Groom CLI. The case record can be audited without NumPy, Blender or the engine."""

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parent / "examples"


def counts(zones):
    totals = {"strands": 0, "guides": 0, "render_points": 0, "guide_points": 0}
    if not isinstance(zones, list) or not 1 <= len(zones) <= 8:
        raise ValueError("需要 1 到 8 个分区")
    for i, row in enumerate(zones):
        if not isinstance(row, dict) or row.get("group") != i:
            raise ValueError("组编号必须从 0 连续排列")
        if not all(
            type(row.get(k)) is int and row[k] > 0
            for k in ("strands", "guides", "samples")
        ):
            raise ValueError("检查每组渲染曲线、导向线与采样点数")
        if row["guides"] > row["strands"] or not 3 <= row["samples"] <= 255:
            raise ValueError("组内导向数量或点数无效")
        for k, target in (("strands", "render_points"), ("guides", "guide_points")):
            totals[k] += row[k]
            totals[target] += row[k] * row["samples"]
    return totals


def build(recipe, base, work):
    # Resolve only the sibling implementation in an installed skill.
    sys.path.insert(0, str(HERE))
    try:
        import numpy as np
        from fibres import zone
    except ImportError as exc:
        raise ValueError(
            "制作发束需要 NumPy、SciPy。请在选定的 Python 环境安装 requirements.txt"
        ) from exc
    finally:
        sys.path.pop(0)
    if not isinstance(recipe, dict) or recipe.get("schema") != "saki.groom/1":
        raise ValueError("输入应为 saki.groom/1")
    zones = recipe["zones"]
    if not isinstance(zones, list) or not 1 <= len(zones) <= 8:
        raise ValueError("需要 1 到 8 个分区")
    records = []
    payload = work / "groom.payload"
    digest = hashlib.sha256()
    with payload.open("xb") as file:

        def put(data):
            file.write(data)
            digest.update(data)

        put(struct.pack("<ii", 20261229, 2 * len(zones)))
        for number, spec in enumerate(zones):
            if (
                not isinstance(spec, dict)
                or not isinstance(spec.get("name"), str)
                or not spec["name"].strip()
            ):
                raise ValueError("每个分区都需要 name")
            if sum(k in spec for k in ("mesh", "example_lock", "guides_mm")) != 1:
                raise ValueError("为每组选择一种发束输入")
            if any(r["name"] == spec["name"] for r in records):
                raise ValueError("请使用不同的分区名称")
            record, blocks = zone(spec, base, number)
            records.append(record)
            for guide, (points, width, uv, color) in enumerate(blocks):
                put(struct.pack("<4i", number, guide, *points.shape[:2]))
                for channel in (points * 0.1, width * 0.1, uv, color):
                    values = np.ascontiguousarray(channel, dtype="<f4")
                    if not np.isfinite(values).all():
                        raise ValueError("发束含无效坐标或颜色")
                    put(values.tobytes())
    return {
        "schema": "saki.groom-counts/1",
        "zones": records,
        "totals": counts(records),
        "payload_sha256": digest.hexdigest(),
        "payload_unit": "cm",
    }


def run(argv, work):
    result = subprocess.run(
        argv,
        check=False,
        cwd=work,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        raise ValueError(
            f"外部工具退出 {result.returncode}\n{(result.stdout + result.stderr)[-1200:]}"
        )
    return result.stdout


def verify_import(editor, work, n):
    # Avoid legacy 8.3 TEMP aliases. Unreal resolves /Game/ using the full project path.
    parent = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Saki" / "Import"
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="Strands", dir=parent.resolve()) as folder:
        root = Path(folder)
        (root / "Content").mkdir()
        project = Path(shutil.copy2(EXAMPLES / "SakiStrands.uproject", root))
        script = Path(shutil.copy2(HERE / "ue_check.py", root))
        cmd = [
            str(editor.resolve()),
            str(project),
            "-run=pythonscript",
            f"-script={script.as_posix()}",
            "-nullrhi",
            "-unattended",
            "-NoSound",
            "-NoLiveCoding",
            "-NoSourceControl",
            "-NoCrashDialog",
            "-stdout",
            "-FullStdOutLogOutput",
            f"-abslog={root / 'run.log'}",
        ]
        try:
            result = subprocess.run(
                cmd,
                check=False,
                cwd=editor.resolve().parent,
                env={**os.environ, "SAKI_GROOM_DIR": str(work)},
                capture_output=True,
                timeout=480,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("UE 导入超时。检查编辑器能否单独启动。") from exc
        text = result.stdout
        if (root / "run.log").exists():
            text = (root / "run.log").read_text(encoding="utf-8", errors="replace")
        if result.returncode or f"SAKI_GROOM_PASS groups={n}" not in text:
            errors = [
                s[-230:]
                for s in text.splitlines()
                if "Error:" in s or "SAKI_GROUP" in s
            ]
            raise ValueError("UE 临时导入未通过\n" + "\n".join(errors[:10]))
        imported = json.loads((work / "ue-groups.json").read_text(encoding="utf-8"))
        if len(imported["groups"]) != n:
            raise ValueError("UE 导入清单不完整")
        return {
            "groups_checked": n,
            "render_end_padding_zones": sum(
                row["end_pad"] for row in imported["groups"]
            ),
            "rhi": "null",
        }


def main(argv=None):
    p = argparse.ArgumentParser(description="从发束网格或母线制作分组 Groom。")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument(
        "--case", action="store_true", help="核对绯雪的已公开数量，不生成角色资产"
    )
    src.add_argument("--demo", action="store_true", help="练习三束刘海")
    src.add_argument("--source", type=Path, help="分区 JSON，路径相对清单目录")
    p.add_argument("--out", type=Path, help="新目录，拒绝覆盖")
    p.add_argument("--writer", type=Path, help="自行编译的 saki-abc 可执行文件")
    p.add_argument("--blender", type=Path, help="Blender 可执行文件的完整路径")
    p.add_argument(
        "--ue-cmd", type=Path, help="可选。用 UnrealEditor-Cmd 在临时空白工程回查 Groom"
    )
    p.add_argument("--engine", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.case:
        if args.out or args.writer or args.blender or args.ue_cmd:
            p.error("--case 仅读取已公布的分组计数")
        info = json.loads((EXAMPLES / "feixue.json").read_text(encoding="utf-8"))
        print(json.dumps(counts(info["zones"]), indent=2))
        return 0
    if not args.out:
        p.error("制作发束时指定 --out 新目录")
    source = EXAMPLES / "fringe.json" if args.demo else args.source.resolve()
    recipe = json.loads(source.read_text(encoding="utf-8-sig"))
    if args.ue_cmd and not args.writer:
        p.error("--ue-cmd 需要 --writer 生成 Alembic")
    for tool in (args.writer, args.blender, args.ue_cmd):
        if tool and not tool.is_file():
            p.error(f"找不到指定的程序 {tool}")
    work = args.out.resolve()
    work.mkdir(parents=True, exist_ok=False)
    try:
        report = build(recipe, source.parent, work)
    except (IndexError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError(f"输入字段不完整或类型错误 {exc}") from exc
    if args.writer:
        actual = run([str(args.writer.resolve()), "groom.payload", "Groom.abc"], work)
        summary = actual.strip().splitlines()[-1] if actual.strip() else ""
        t = report["totals"]
        want = f"OK render={t['strands']} guides={t['guides']} points={t['guide_points'] + t['render_points']}"
        if summary != want or not (work / "Groom.abc").stat().st_size:
            raise ValueError("Alembic 回读与发束清单不一致")
        report["alembic_readback"] = summary
    if args.blender:
        actual = run(
            [
                str(args.blender.resolve()),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "-P",
                str(HERE / "blender_io.py"),
                "--",
                "build",
                str(work),
            ],
            work,
        )
        if "SAKI_CURVES_OK" not in actual or not (work / "Groom.blend").stat().st_size:
            raise ValueError("Blender 没有返回重开检查结果")
        report["blender_reopened"] = True
    (work / "inspection.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if args.ue_cmd:
        try:
            report["ue_import"] = verify_import(args.ue_cmd, work, len(report["zones"]))
        except (ValueError, OSError):
            report["ue_import"] = {"failed": True}
            (work / "inspection.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            raise
        (work / "inspection.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print("SAKI_GROOM_PASS", report["ue_import"])
    print(json.dumps(report["totals"], indent=2))
    print(work / "inspection.json")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"groom / {exc}", file=sys.stderr)
        sys.exit(2)
