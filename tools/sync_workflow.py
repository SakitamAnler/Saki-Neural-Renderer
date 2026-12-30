"""Rebuild just the data block in the offline page after editing Pipeline/workflow.json."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "Lab/Plugins/SakiProbe/Content/Report/index.html"
BEGIN = '<script id="workflow" type="application/json">'


def updated():
    data = json.loads((ROOT / "Pipeline/workflow.json").read_text(encoding="utf-8"))
    body = PAGE.read_text(encoding="utf-8")
    if body.count(BEGIN) != 1:
        raise ValueError("Missing workflow block")
    before, rest = body.split(BEGIN)
    _, after = rest.split("</script>", 1)
    block = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return before + BEGIN + block + "</script>" + after


if __name__ == "__main__":
    PAGE.write_text(updated(), encoding="utf-8", newline="\n")
