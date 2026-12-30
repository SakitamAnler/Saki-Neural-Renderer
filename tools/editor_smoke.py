"""Run through the real Unreal Editor. Require auto-registration, never install the menu here."""

import json
import os
from pathlib import Path
import re
from uuid import uuid4

import unreal
from saki_probe import editor


def inspect_handoff(directory, output):
    base = Path(__file__).resolve().parents[1] / "Artifacts"
    location = Path(directory).resolve()
    if (location.parent != base or not re.fullmatch(r"sample-[0-9]+T[0-9]+Z", location.name)):
        raise ValueError("Unexpected sample directory.")
    fbx = location / "SM_SakiCamera.fbx"
    if not fbx.is_file() or fbx.resolve().parent != location:
        raise ValueError("Missing local FBX.")
    info = json.loads(fbx.with_suffix(".json").read_text(encoding="utf-8"))
    if info["schema"] != "saki.static-prop/1":
        raise ValueError("Unexpected handoff.")
    job = unreal.AssetImportTask()
    job.filename = fbx.as_posix()
    job.destination_path = "/Game/SakiScratch/R" + uuid4().hex
    job.automated, job.replace_existing, job.save = True, False, False
    options = unreal.FbxImportUI()
    options.set_editor_property("automated_import_should_detect_type", False)
    options.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_textures", False)
    options.set_editor_property("import_materials", False)
    options.static_mesh_import_data.set_editor_property("generate_lightmap_u_vs", False)
    job.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([job])
    meshes = [item for item in job.get_objects() if isinstance(item, unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError("Expected one imported StaticMesh, found " + str(len(meshes)))
    mesh = meshes[0]
    half = mesh.get_bounds().box_extent
    actual = [2*half.x, 2*half.y, 2*half.z]
    materials = [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")]
    subsystem = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    uv_count = subsystem.get_num_uv_channels(mesh, 0)
    evidence = {"schema": "saki.handoff/1", "sample": location.name, "sizeCm": actual,
                "materialSlots": materials, "uvChannels": uv_count, "expected": info,
                "rhi": "NullRHI", "rendered": False, "savedToContent": False}
    record = output / "handoff.json"
    record.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    unreal.log("SAKI_HANDOFF " + str(record))
    # Tolerance 0.1 mm covers the tiny bevels in this 14 cm sample only.
    if any(abs(a - b) > .01 for a, b in zip(actual, info["sizeCm"], strict=True)):
        raise RuntimeError("Unexpected dimensions in centimetres: " + str(actual))
    if materials != [name.replace(" ", "_") for name in info["materials"]] or not uv_count:
        raise RuntimeError("Material slot or UV channel mismatch: " + str(materials))
    unreal.log("SAKI_HANDOFF_PASS")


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
    if os.getenv("SAKI_SAMPLE_DIR"):
        inspect_handoff(os.environ["SAKI_SAMPLE_DIR"], page.parent)
    unreal.log("SAKI_SMOKE_PASS")


run()
