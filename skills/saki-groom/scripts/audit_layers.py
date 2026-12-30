"""Read the active Blender scene or a UE map in an unattended process. Never saves assets."""

import argparse
import json
import os
import sys
from pathlib import Path


def compare(report, previous, patterns):
    objects = report["objects"]

    def marked(k, v):
        return any(
            token.casefold() in " ".join([k, *v["labels"]]).casefold()
            for token in patterns
        )

    if not all(isinstance(token, str) and token.strip() for token in patterns):
        raise ValueError("检查对象名称时需要非空标记")
    findings = []
    if previous is not None:
        if (previous.get("schema"), previous.get("host")) != (
            report["schema"],
            report["host"],
        ):
            raise ValueError("请在同一软件内比较相同格式的清单")
        old = previous["objects"]
        report["removed"] = sorted(old.keys() - objects.keys())
        report["added"] = sorted(objects.keys() - old.keys())
        report["changed"] = sorted(
            k for k in objects.keys() & old.keys() if objects[k] != old[k]
        )
        findings.extend(report["added"] + report["changed"])
        findings.extend(k for k in report["removed"] if not marked(k, old[k]))
    report["matched"] = sorted(k for k, v in objects.items() if marked(k, v))
    # A hit asks for review. No geometry is deleted here.
    report["review"] = sorted(set(findings + report["matched"]))
    return report


def collect_blender(bpy):
    if not bpy.app.background:
        raise RuntimeError("Run in a separate Blender background process")
    rows = {}
    scene = bpy.context.scene
    for o in scene.objects:
        if o.type not in {"CURVES", "CURVE", "MESH"}:
            continue
        row = {
            "type": o.type,
            "labels": [o.data.name, o.parent_bone],
            "hide_render": o.hide_render,
            "parent": o.parent.name if o.parent else "",
            "materials": [s.name for s in o.material_slots],
        }
        if o.type == "CURVES":
            row.update(strands=len(o.data.curves), points=len(o.data.points))
        elif o.type == "CURVE":
            row.update(splines=len(o.data.splines), shape_keys=bool(o.data.shape_keys))
        else:
            row.update(vertices=len(o.data.vertices), faces=len(o.data.polygons))
        rows[o.name] = row
    return rows


def collect_ue(ue, level):
    if "-run=pythonscript" not in ue.SystemLibrary.get_command_line().lower():
        raise RuntimeError(
            "Use UnrealEditor-Cmd -run=pythonscript in a closed project copy"
        )
    if not level.startswith("/Game/") or ".." in level:
        raise ValueError("Expected a /Game/... level path")
    editor = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    if not editor.load_level(level):
        raise RuntimeError("Cannot open requested level")
    w = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if w.get_path_name().split(".", 1)[0] != level:
        raise RuntimeError("Unexpected map")
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    rows = {}
    for actor in actors.get_all_level_actors():
        geo = actor.get_components_by_class(ue.StaticMeshComponent)
        groom_cls = getattr(ue, "GroomComponent", None)
        hair = actor.get_components_by_class(groom_cls) if groom_cls else []
        sk = actor.get_components_by_class(ue.SkeletalMeshComponent)
        if not (geo or hair or sk):
            continue
        tags = sorted(map(str, actor.tags))
        label = actor.get_actor_label()
        meshes = sorted(c.static_mesh.get_name() for c in geo if c.static_mesh)
        grooms = []
        for c in hair:
            asset = c.get_editor_property("groom_asset")
            if asset:
                grooms.append(asset.get_name())
        rows[actor.get_name()] = {
            "type": actor.get_class().get_name(),
            "labels": [label, *tags, *meshes, *sorted(grooms)],
            "groom_components": len(hair),
            "skeletal_components": len(sk),
        }
    return rows


def main():
    if os.environ.get("SAKI_LAYER_AUDIT"):
        import unreal as ue

        options = json.loads(os.environ["SAKI_LAYER_AUDIT"])
        host = "Unreal"
        rows = collect_ue(ue, options["level"])
    else:
        import bpy

        parser = argparse.ArgumentParser(
            description="记录 Blender 曲线、Groom 和网格的构成"
        )
        parser.add_argument("--out", required=True)
        parser.add_argument("--match", action="append", default=[])
        parser.add_argument("--baseline")
        parser.add_argument("--strict", action="store_true")
        options = vars(parser.parse_args(sys.argv[sys.argv.index("--") + 1 :]))
        host = "Blender"
        rows = collect_blender(bpy)
    prev = options.get("baseline")
    baseline = json.loads(Path(prev).read_text(encoding="utf-8-sig")) if prev else None
    report = compare(
        {"schema": "saki.layers/1", "host": host, "objects": rows},
        baseline,
        options.get("match", []),
    )
    out = Path(options["out"])
    out.parent.mkdir(exist_ok=True, parents=True)
    with out.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    line = f"SAKI_LAYERS {host} objects={len(rows)} matches={len(report['matched'])} review={len(report['review'])}"
    if host == "Unreal":
        ue.log(line)
    else:
        print(line)
    if options.get("strict") and report["review"]:
        raise RuntimeError("Review the unexpected objects listed in the audit report")


if __name__ == "__main__":
    main()
