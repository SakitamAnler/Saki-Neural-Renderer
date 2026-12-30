"""Run through the real Unreal Editor. Require auto-registration, never install the menu here."""

import json
from pathlib import Path

import unreal
from saki_probe import editor


def run():
    if Path(unreal.Paths.get_project_file_path()).name != "SakiLab.uproject":
        raise RuntimeError("Expected the isolated SakiLab host.")
    if not unreal.ToolMenus.get().find_menu(editor.MENU):
        raise RuntimeError("Saki did not register a menu at editor startup.")
    page = editor.export_report()
    report = json.loads(page.with_name("preflight.json").read_text(encoding="utf-8"))
    if not page.is_file() or report["kind"] != "static_inventory":
        raise RuntimeError("No report was written.")
    if not any(d["name"] == "SakiProbe" for d in report["inventory"]["descriptors"]):
        raise RuntimeError("Inspector missed its own descriptor.")
    if any(r["execution"] != "not_measured" for r in report["routes"]):
        raise RuntimeError("Invalid rendering claim in a static inventory.")
    unreal.log("SAKI_SMOKE_PASS")


run()
