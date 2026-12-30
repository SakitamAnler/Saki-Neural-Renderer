"""Read versioned decision and implementation files without claiming work."""

from dataclasses import dataclass
import re

TRIAGE = {"needs-triage", "needs-info", "ready-for-agent", "ready-for-human", "wontfix", "done"}


@dataclass(frozen=True)
class Ticket:
    title: str
    status: str
    parents: tuple
    decisions: tuple
    path: str
    kind: str = ""


def _parse(path, decision, root):
    body = path.read_text(encoding="utf-8")
    header = body.split("\n## ", 1)[0]
    name = path.name

    def field(key):
        found = re.findall(rf"^{key}: ([^\r\n]+)$", header, re.M)
        if len(found) != 1:
            raise ValueError(f"{name} 缺少或重复字段 {key}")
        return found[0].strip()

    def refs(key):
        value = field(key)
        if value == "-":
            return ()
        if not re.fullmatch(r"\d{2}(?:, *\d{2})*", value):
            raise ValueError(f"{name} 引用格式错误 {value}")
        return tuple(v.strip() for v in value.split(","))

    title = header.split("\n", 1)[0]
    if not title.startswith("# ") or not title[2:].strip():
        raise ValueError(f"{name} 缺少标题")
    status = field("Status")
    if decision:
        kind = field("Type")
        if kind not in {"research", "grilling", "prototype", "task"} or status not in {"open", "claimed", "resolved"}:
            raise ValueError(f"{name} 决策类型或状态错误")
        if status == "resolved" and not _section(body, "Answer"):
            raise ValueError(f"{name} 缺少决策依据")
    else:
        kind = ""
        if status not in TRIAGE:
            raise ValueError(f"{name} 状态错误")
        criteria = _section(body, "Acceptance criteria")
        if not re.search(r"^- \[[xX ]\] .+", criteria, re.M):
            raise ValueError(f"{name} 缺少验收项")
        if status == "done" and ("- [ ]" in criteria or not _section(body, "Evidence")):
            raise ValueError(f"{name} 未完成验收或缺少证据")
    return Ticket(title[2:], status, refs("Blocked by"), () if decision else refs("Requires decision"),
                  path.relative_to(root).as_posix(), kind)


def _section(body, heading):
    part = body.partition("\n## " + heading + "\n")[2]
    return part.split("\n## ", 1)[0].strip()


def _read(root, slug):
    decision = slug == "decisions"
    result = {}
    for path in sorted((root / ".scratch" / slug / "issues").glob("*.md")):
        match = re.fullmatch(r"([0-9]{2})-[a-z0-9-]+\.md", path.name)
        if not match or match[1] in result:
            raise ValueError(f"文件名或编号冲突 {path.name}")
        result[match[1]] = _parse(path, decision, root)
    if not result:
        raise ValueError(f"缺少清单 {slug}")
    done = "resolved" if decision else "done"
    for num, item in result.items():
        for other in item.parents:
            if other not in result or other >= num:
                raise ValueError(f"{item.title} 的依赖 {other} 缺失或不在前面")
            if item.status == done and result[other].status != done:
                raise ValueError(f"{item.title} 不能先于 {other} 关闭")
    return result


def next_tasks(root):
    decisions = _read(root, "decisions")
    tickets = _read(root, "renderer")
    ready, open_questions = [], []
    for item in tickets.values():
        if set(item.decisions) - decisions.keys():
            raise ValueError(f"{item.title} 引用了未知决策")
        solved = all(decisions[n].status == "resolved" for n in item.decisions)
        if item.status == "done" and not solved:
            raise ValueError(f"{item.title} 依赖的决策尚未解决")
        if item.status == "ready-for-agent" and solved and all(tickets[n].status == "done" for n in item.parents):
            ready.append(f"  {item.title}\n    {item.path}")
    for item in decisions.values():
        if item.status == "open" and all(decisions[n].status == "resolved" for n in item.parents):
            open_questions.append(f"  [{item.kind}] {item.title}\n    {item.path}")
    return ["可推进的实现", *(ready or ["  暂无，请检查依赖和分流状态。"]),
            "待核实的问题", *(open_questions or ["  暂无未认领且无前置的问题。"])]
