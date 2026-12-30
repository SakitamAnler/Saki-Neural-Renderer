"""Export a static preview mesh from the sample. No bind pose or source mutations."""

import json
from pathlib import Path
import sys

import bpy


def export():
    if not bpy.app.background:
        raise RuntimeError("Background process required.")
    source = Path(bpy.data.filepath).resolve()
    destination = Path(sys.argv[-1]).resolve()
    if source.name != "camera.blend" or destination.exists() or destination.parent != source.parent:
        raise ValueError("Only the new, isolated camera sample can be exported.")
    s = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    parts = [ob for ob in s.objects if any(c.name.startswith(("01 ", "02 ", "03 ")) for c in ob.users_collection)]
    if not parts or any(ob.type not in {"MESH", "FONT"} for ob in parts):
        raise ValueError("Missing or invalid sample collection.")
    for ob in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = ob.data.name = "SM_SakiCamera"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # One preview material per finish. UVs here are local projections, never a bake atlas.
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=.16, correct_aspect=False, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.data.calc_loop_triangles()
    info = {"schema": "saki.static-prop/1", "objects": len(parts),
            "triangles": len(ob.data.loop_triangles), "uv": "box projection, overlaps allowed",
            "sizeCm": [round(float(d)*100, 4) for d in ob.dimensions],
            "materials": [m.name for m in ob.data.materials],
            "finish": "slot assignment only. Rebuild optical coating and shaders in target."}
    result = bpy.ops.export_scene.fbx(
        filepath=str(destination), use_selection=True, object_types={"MESH"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_anim=False,
        use_triangles=True, add_leaf_bones=False, axis_forward="-Y", axis_up="Z",
        mesh_smooth_type="FACE", path_mode="STRIP")
    if "FINISHED" not in result or not destination.is_file():
        raise RuntimeError("FBX export failed.")
    with destination.with_suffix(".json").open("x", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    print("SAKI_FBX", info["triangles"], info["sizeCm"])


if __name__ == "__main__":
    export()
