"""Local, offline reports. No file browser, network requests or GPU changes."""

from datetime import datetime, timezone
import json
from pathlib import Path

_TEMPLATE = Path(__file__).resolve().parents[2] / "Report" / "index.html"
_MARKER = '<script id="inventory" type="application/json">null</script>'


def write_report(preflight, directory):
    if preflight.get("kind") != "static_inventory":
        raise ValueError("仅可写入预检记录。")
    template = _TEMPLATE.read_text(encoding="utf-8")
    if template.count(_MARKER) != 1:
        raise ValueError("报告模板的预检数据入口缺失或重复。")
    raw = json.dumps(preflight, indent=2, ensure_ascii=False, allow_nan=False)
    embedded = raw.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    page = template.replace(_MARKER, _MARKER.replace(">null<", ">" + embedded + "<"))
    folder = Path(directory) / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "preflight.json").write_text(raw + "\n", encoding="utf-8")
    (folder / "index.html").write_text(page, encoding="utf-8")
    return (folder / "index.html").resolve()
