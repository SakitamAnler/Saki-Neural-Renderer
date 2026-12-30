"""Saki Neural Renderer command line, using only Python 3.11+ and the standard library."""

import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
LAB = ROOT / "Lab"
sys.path.insert(0, str(LAB / "Plugins/SakiProbe/Content/Python"))
from saki_probe.inventory import inspect_files
from saki_probe.policy import preflight, ROUTES, TARGETS
from saki_probe.report import write_report


def studio_cli():
    from tools.studio import run
    parser = argparse.ArgumentParser(description="Saki | Blender 工程检查、样片与渲染")
    parser.add_argument("command", choices=["sample", "inspect", "render"])
    parser.add_argument("--blender", type=Path, help="可信的 Blender 5.3 程序")
    parser.add_argument("--engine", help=argparse.SUPPRESS)
    if sys.argv[1] != "sample":
        parser.add_argument("--source", type=Path, required=True, help="本地 .blend 源文件")
    parser.add_argument("--scalp", help="可选的发根承载网格名")
    parser.add_argument("--guides", help="对应的 Curve 或 Curves 对象名")
    if sys.argv[1] == "inspect":
        parser.add_argument("--views", action="store_true", help="生成六个等比例视角的白模检查页")
        for key, title in [("only", "仅检查"), ("omit", "在两侧排除"), ("peel", "另拍隐藏该部件的对照")]:
            parser.add_argument("--"+key, action="append", default=[], help=title+"，可重复指定完整集合名或对象名")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--samples", type=int, default=8, help="同采样对照")
    parser.add_argument("--final-samples", type=int, default=96, help="高采样版本")
    parser.add_argument("--device", choices=["cpu", "optix"], default="cpu")
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    if args.command == "inspect" and not args.views and (args.open or args.only or args.omit or args.peel):
        parser.error("请用 inspect --views 启用白模检查与分层对照。")
    output = run(args)
    print(output)
    if args.open:
        import webbrowser
        if not webbrowser.open(output.as_uri()):
            print("请在浏览器中打开上面的文件。", file=sys.stderr)
            return 1
    return 0


# Keep the implementation with the installable skill. Only these entry points run.
SKILL_COMMANDS = {
    "evidence": "saki-nvidia/scripts/evidence.py",
    "groom": "saki-groom/scripts/groom.py",
}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        if sys.argv[1:2] and sys.argv[1] in SKILL_COMMANDS:
            from runpy import run_path
            entry = ROOT / "skills" / SKILL_COMMANDS[sys.argv[1]]
            return run_path(str(entry))["main"](sys.argv[2:])
        if sys.argv[1:2] == ["stabilize"]:
            from tools.stabilize import cli
            return cli()
        if sys.argv[1:2] == ["compare"]:
            from tools.compare import cli
            return cli()
        if sys.argv[1:2] == ["film"]:
            from tools.film import cli
            return cli()
        if sys.argv[1:2] == ["sdk"]:
            from tools.sdk import cli
            return cli()
        if sys.argv[1:2] and sys.argv[1] in {"plan", "status", "review"}:
            from tools.production import cli
            return cli(sys.argv[1])
        if sys.argv[1:2] and sys.argv[1] in {"sample", "inspect", "render"}:
            return studio_cli()
    except (OSError, ValueError) as e:
        print(f"Saki  /  {e}", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description="Saki | 资产制作、渲染与 UE 预检",
        epilog="制作单用 plan、status、review。发束用 groom。Blender 用 sample、inspect、render、film。同帧对照用 compare，防闪试验用 stabilize。Streamline 压缩包用 sdk，运行日志用 evidence。加 --help 查看选项。")
    parser.add_argument("command", choices=["doctor", "report", "check", "next"])
    parser.add_argument("--engine", type=Path, default=os.environ.get("SAKI_ENGINE"))
    parser.add_argument("--project", type=Path, default=LAB / "SakiLab.uproject")
    parser.add_argument("--target", choices=TARGETS, default="editor")
    parser.add_argument("--effect", choices=[r[0] for r in ROUTES], default="dlaa")
    parser.add_argument("--no-gpu", action="store_true", help="跳过本机 nvidia-smi 设备查询")
    parser.add_argument("--json", action="store_true", help="doctor 输出完整 JSON")
    parser.add_argument("--open", action="store_true", help="report 生成后在本机浏览器打开")
    parser.add_argument("--workflow", action="store_true", help="配合 report --open，直接进入制作流程")
    args = parser.parse_args()
    if args.workflow and not args.open:
        parser.error("--workflow 需要配合 report --open。")
    if args.open and args.command != "report":
        parser.error("--open 仅适用于 report。")
    if args.json and args.command != "doctor":
        parser.error("--json 仅适用于 doctor。")
    if args.command == "check":
        import unittest
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
        if not suite.countTestCases():
            parser.error("没有发现可运行的测试。")
        return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1
    if args.command == "next":
        from tools.queue_reader import next_tasks
        try:
            for item in next_tasks(ROOT):
                print(item)
        except (ValueError, OSError) as e:
            print(f"Saki  /  {e}", file=sys.stderr)
            return 2
        return 0
    if not args.engine:
        parser.error("请传入 --engine 或设置 SAKI_ENGINE。")
    try:
        observed = inspect_files(args.engine, args.project, probe_gpu=not args.no_gpu)
        result = preflight(observed, args.target, args.effect)
        if args.command == "report":
            page = write_report(result, ROOT / "Artifacts")
            print(page)
            if args.open:
                import webbrowser
                if not webbrowser.open(page.as_uri() + ("#workflow" if args.workflow else "")):
                    print("未能自动打开，请手动打开上面的文件。", file=sys.stderr)
                    return 1
        elif args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            selected = next(i for i in result["routes"] if i["key"] == args.effect)
            engine = observed["engine"]
            print(f"Saki  /  UE {engine['version']}  ·  CL {engine['changelist'] or '未知'}  ·  {result['targetName']}")
            print("设备清单  " + ("、".join(g["name"] for g in observed["gpus"]) or "未知或跳过"))
            print("描述文件  " + ("、".join(d["name"] for d in observed["descriptors"]) or "未发现候选"))
            print(f"{selected['name']}  ·  {selected['decision']}  ·  {selected['next']}")
            print("静态预检完成。未启动渲染，未验证功能支持、执行或呈现。")
            for warning in result["warnings"]:
                print("注意  " + warning)
    except (ValueError, OSError) as e:
        print(f"Saki  /  {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
