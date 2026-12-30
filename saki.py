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


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Saki | UE 只读预检与项目路线")
    parser.add_argument("command", choices=["doctor", "report", "check", "next"])
    parser.add_argument("--engine", type=Path, default=os.environ.get("SAKI_ENGINE"))
    parser.add_argument("--project", type=Path, default=LAB / "SakiLab.uproject")
    parser.add_argument("--target", choices=TARGETS, default="editor")
    parser.add_argument("--effect", choices=[r[0] for r in ROUTES], default="dlaa")
    parser.add_argument("--no-gpu", action="store_true", help="跳过本机 nvidia-smi 设备查询")
    parser.add_argument("--json", action="store_true", help="doctor 输出完整 JSON")
    parser.add_argument("--open", action="store_true", help="report 生成后在本机浏览器打开")
    args = parser.parse_args()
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
                if not webbrowser.open(page.as_uri()):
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
