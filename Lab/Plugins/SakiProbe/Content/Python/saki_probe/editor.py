"""UE editor adapter. The command line and the editor share the same inventory rules."""

from pathlib import Path
import webbrowser
import unreal

from .inventory import inspect_files
from .policy import preflight
from .report import write_report

MENU = "LevelEditor.MainMenu.SakiProbe"
COMMAND = "import saki_probe.editor as saki_editor; saki_editor.open_report()"
_installed = False


def _absolute(path):
    return Path(unreal.Paths.convert_relative_path_to_full(path)).resolve()


def export_report():
    engine = _absolute(unreal.Paths.engine_dir())
    project = _absolute(unreal.Paths.get_project_file_path())
    saved = _absolute(unreal.Paths.project_saved_dir()) / "Saki"
    result = preflight(inspect_files(engine, project))
    page = write_report(result, saved)
    unreal.log("SAKI_REPORT " + str(page))
    return page


def open_report():
    try:
        page = export_report()
        if not webbrowser.open(page.as_uri() + "#workflow"):
            unreal.log_warning("Open the report manually: " + str(page))
    except (ValueError, OSError) as exc:
        unreal.log_error("SAKI_REPORT_FAILED " + str(exc))


def install():
    global _installed
    if _installed:
        return
    menus = unreal.ToolMenus.get()
    root = menus.extend_menu("LevelEditor.MainMenu")
    panel = root.add_sub_menu("SakiProbe", "MainMenu", "SakiProbe", "Saki", "Saki Neural Renderer")
    panel.add_section("Diagnostics", "诊断")
    entry = unreal.ToolMenuEntry(name="SakiReport", type=unreal.MultiBlockType.MENU_ENTRY)
    entry.set_label("打开制作流程与 UE 预检")
    entry.set_tool_tip("读取当前工程声明并在 Saved/Saki 输出本地报告。不会开启或安装插件。")
    entry.set_string_command(unreal.ToolMenuStringCommandType.PYTHON, custom_type="", string=COMMAND)
    panel.add_menu_entry("Diagnostics", entry)
    menus.refresh_all_widgets()
    _installed = True
    unreal.log("SAKI_MENU_READY")
