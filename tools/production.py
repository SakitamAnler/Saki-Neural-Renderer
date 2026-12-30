"""Generate local shot plans. Record human reviews separately from render telemetry."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from uuid import uuid4

from .studio import fingerprint

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "Pipeline/workflow.json").read_text(encoding="utf-8"))


def stages(kind, delivery, hair, rig, effect):
    if hair != "none" and kind != "character":
        raise ValueError("毛发选项用于角色。独立道具或场景无需角色前置。")
    if effect not in CATALOG["effects"][delivery]:
        raise ValueError(f"{delivery} 可计划的路径为 " + ", ".join(CATALOG["effects"][delivery]))
    steps = ["brief", kind, "mesh"]
    if hair != "none":
        steps.append("mesh-hair" if hair == "mesh" else hair)
    steps.append("surface")
    if rig:
        steps.append("rig")
    if delivery != "still":
        steps.append("transfer")
    steps.append("light")
    if effect != "native":
        steps.append(effect)
    return steps + [delivery, "archive"]


def plan(args):
    config = {k: getattr(args, k) for k in ["kind", "delivery", "hair", "rig", "effect"]}
    ids = stages(**config)
    return {"schema": "saki.job/1", "options": config,
            "steps": [{"id": key, **CATALOG["stages"][key]} for key in ids]}


def job_dir(name):
    if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", name) or
            re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", name)):
        raise ValueError("制作单名称请使用 1 至 48 位英文或数字，可带短横线和下划线。")
    local = ROOT / "Local/jobs"
    path = local / name
    if path.resolve().parent != local or (local / name / "reviews").resolve().parent != path:
        raise ValueError("制作单目录包含外部链接。")
    return path


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def create(folder, data):
    if folder.exists():
        raise ValueError("同名制作单已存在，请用 status 查看进度或选择新名称。")
    (folder / "reviews").mkdir(parents=True, exist_ok=False)
    save(folder / "job.json", data)
    lines = ["# " + folder.name, "", "阶段验收按本机记录复核。未确认的 NVIDIA 能力保留为待定。"]
    for i, row in enumerate(data["steps"], 1):
        lines += ["", f"## {i:02}  {row['title']}  ·  {row['id']}", "", row["action"],
                  "", "**交接**  " + row["out"], "", "**返工**  " + row["redo"]]
    (folder / "制作单.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


def read(folder):
    data = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    if data.get("schema") != "saki.job/1":
        raise ValueError("无法识别制作单。")
    ids = [stage["id"] for stage in data["steps"]]
    if ids != stages(**data["options"]):
        raise ValueError("制作单阶段与选项不一致。请用新名称重新建立制作单。")
    return data


def evidence(paths):
    items = []
    for raw in paths:
        path = Path(raw).expanduser().resolve()
        if not path.is_file() or path.stat().st_size <= 0:
            raise ValueError(f"需要现有的非空文件。请检查 {path.name}")
        items.append({"file": str(path), "sha256": fingerprint(path)})
    return items


def check(folder, data):
    reviews = {}
    for path in sorted((folder / "reviews").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        reviews[record["stage"]] = record
    state = []
    previous = fingerprint(folder / "job.json")
    for step in data["steps"]:
        record = reviews.get(step["id"])
        status = "ready" if previous else "waiting"
        if record:
            if previous != record["parent"] or not previous:
                status = "stale"
            elif record["decision"] == "redo":
                status = "redo"
            else:
                try:
                    unchanged = bool(record["files"]) and all(
                        fingerprint(Path(item["file"])) == item["sha256"] for item in record["files"])
                except OSError:
                    unchanged = False
                status = "reviewed" if unchanged else "stale"
        state.append({"id": step["id"], "title": step["title"], "status": status,
                      "note": record["note"] if record else "", "parent": previous})
        previous = record["id"] if status == "reviewed" else None
    return state


def record_review(args, folder, data):
    entry = next((s for s in check(folder, data) if s["id"] == args.stage), None)
    if not entry or not entry["parent"]:
        raise ValueError("该阶段不在制作单中，或之前的交接项仍待复核。")
    if not args.note.strip():
        raise ValueError("需要填写本次审看结论。")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    record = {"id": uuid4().hex, "time": stamp, "stage": args.stage, "parent": entry["parent"],
              "decision": "redo" if args.redo else "reviewed",
              "note": args.note.strip(), "files": evidence(args.files)}
    save(folder / "reviews" / f"{stamp}-{record['id']}.json", record)


def cli(command):
    parser = argparse.ArgumentParser(description="Saki | 本地制作单与人工交接记录")
    parser.add_argument("command", choices=["plan", "status", "review"])
    parser.add_argument("--engine", help=argparse.SUPPRESS)
    parser.add_argument("--json", action="store_true")
    if command == "plan":
        parser.add_argument("--kind", choices=CATALOG["kind"], default="character")
        parser.add_argument("--delivery", choices=CATALOG["delivery"], default="realtime")
        parser.add_argument("--hair", choices=CATALOG["hair"], default="none")
        parser.add_argument("--rig", action="store_true", help="加入绑定与运动验收")
        parser.add_argument("--effect", choices=CATALOG["names"], default="native")
        parser.add_argument("--create", metavar="NAME", help="另存到 Local/jobs，默认只预览")
    else:
        parser.add_argument("name", help="已创建的制作单名称")
        if command == "review":
            parser.add_argument("stage", help="制作单中的阶段 ID")
            parser.add_argument("--files", nargs="+", required=True, help="检查过的本地文件")
            parser.add_argument("--note", required=True, help="写明具体位置与审看结论")
            parser.add_argument("--redo", action="store_true", help="退回该阶段并提示复查后续")
    args = parser.parse_args()
    if command == "plan":
        data = plan(args)
        if args.create:
            folder = job_dir(args.create)
            create(folder, data)
            if not args.json:
                print(folder / "制作单.md")
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print("制作计划  /  " + " · ".join([CATALOG["kind"][args.kind],
                  CATALOG["delivery"][args.delivery], CATALOG["names"][args.effect]]))
            for row in data["steps"]:
                print(f"  {row['id']:<12} {row['title']}  /  {row['out']}")
            print("计划不启用功能，也不代表阶段已验收。")
        return 0
    folder = job_dir(args.name)
    try:
        data = read(folder)
        if command == "review":
            record_review(args, folder, data)
        state = check(folder, data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("制作单或复核记录已损坏，请先检查本地 JSON。") from exc
    if args.json:
        print(json.dumps(state, ensure_ascii=False, indent=2))
    else:
        print("本地审看记录  /  " + args.name + "  ·  人工记录不授予运行能力")
        names = {"ready":"可开始", "waiting":"待前置", "stale":"需复查", "reviewed":"已审看", "redo":"返工中"}
        for row in state:
            print(f"  {names[row['status']]}  {row['id']:<12} {row['title']}  {row['note']}")
    return 0
