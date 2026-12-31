"""Render the current scene and its camera cuts from a trusted copy, without saving it."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import setup_device


def stamp(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def dump(path, fields):
    with path.open("x", encoding="utf-8") as f:
        json.dump(fields, f, ensure_ascii=False, allow_nan=False, indent=2)


def matrix(m):
    return [list(row) for row in m]


def preview(s):
    im = s.render.image_settings
    im.media_type = "IMAGE"
    im.file_format = "PNG"
    im.color_mode = "RGB"
    im.color_depth = "8"
    im.compression = 22


def run():
    output = Path(sys.argv[sys.argv.index("--") + 1])
    job = json.loads((output / "job.json").read_text(encoding="utf-8"))
    s = bpy.context.scene
    r = s.render
    if not bpy.app.background or not s.camera or s.camera.type != "CAMERA":
        raise ValueError("Provide a saved scene with an active camera.")
    if r.use_multiview or r.use_border or r.pixel_aspect_x != r.pixel_aspect_y:
        raise ValueError("A single, uncropped square-pixel view is required.")
    if r.film_transparent:
        raise ValueError("This review export needs an opaque background. Keep the alpha master in a separate scene.")
    enabled = [layer for layer in s.view_layers if layer.use]
    if len(enabled) != 1 or enabled[0].material_override:
        raise ValueError("Use one enabled view layer with no material override.")
    layer = enabled[0]
    markers = sorted((m for m in s.timeline_markers if m.camera), key=lambda m: m.frame)
    if len({m.frame for m in markers}) != len(markers):
        raise ValueError("Two camera markers at the same frame are ambiguous.")
    if job["first"] < s.frame_start or job["last"] > s.frame_end:
        raise ValueError(f"Frame range must be within {s.frame_start}..{s.frame_end}.")
    if markers and markers[0].frame > job["first"]:
        raise ValueError("Add a camera marker at the start of the shot sequence.")
    w = job["width"]
    h = 2 * round(w * r.resolution_y / (2 * r.resolution_x))
    if h < 8 or h > 8192 or w*h > 16777216:
        raise ValueError("Reduce the preview width or check the aspect ratio.")
    setup_device(s, job["device"])
    r.use_sequencer = r.use_compositing = r.use_stamp = False
    for option in r.bl_rna.properties:
        if option.identifier.startswith("use_stamp_") and option.type == "BOOLEAN":
            setattr(r, option.identifier, False)
    r.use_persistent_data = r.use_file_extension = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    s.cycles.use_adaptive_sampling = s.cycles.use_animated_seed = False
    s.cycles.time_limit = layer.samples = 0
    s.cycles.use_denoising = True
    s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    if hasattr(layer, "cycles"):
        layer.cycles.use_denoising = True
    if job["layers"]:
        layer.use_pass_z = layer.use_pass_normal = layer.use_pass_diffuse_color = True
        layer.use_pass_glossy_direct = layer.use_pass_glossy_indirect = True
        layer.use_pass_vector = not r.use_motion_blur
        if hasattr(layer.cycles, "use_pass_volume_direct"):
            layer.cycles.use_pass_volume_direct = layer.cycles.use_pass_volume_indirect = True
    rate = (Fraction(r.fps) / Fraction(r.fps_base)).limit_denominator(1001)
    dump(output / "scene.json", {
        "blender": bpy.app.version_string, "fps": [rate.numerator, rate.denominator],
        "scene": s.name, "engine": r.engine, "resolution": [w, h], "viewLayer": layer.name,
        "cameraMarkers": [[m.frame, m.camera.name] for m in markers],
        "fileDependencies": {"libraries": len(bpy.data.libraries),
                             "unpackedImages": sum(i.source in ("FILE", "MOVIE", "SEQUENCE", "TILED")
                                                   and not i.packed_files
                                                   for i in bpy.data.images if i.users)},
        "sequencer": False, "compositor": False, "motionBlur": r.use_motion_blur,
        "viewTransform": s.view_settings.view_transform, "look": s.view_settings.look,
        "filterRequest": s.cycles.denoiser, "maxBounces": s.cycles.max_bounces,
    })
    with (output / "receipts.jsonl").open("x", encoding="utf-8") as receipts:
        for frame in job["pending"]:
            s.frame_set(frame)
            if markers:
                s.camera = next(m.camera for m in reversed(markers) if m.frame <= frame)
            bpy.context.view_layer.update()
            label = f"F{frame:06d}"
            camera = s.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
            if camera.data.type not in ("PERSP", "ORTHO") or camera.data.dof.focus_object:
                focus = None
            else:
                focus = camera.data.dof.focus_distance if camera.data.dof.use_dof else None
            info = {
                "pass": label, "frame": frame, "camera": camera.name, "lens": camera.data.lens,
                "sensorWidth": camera.data.sensor_width, "type": camera.data.type,
                "world": matrix(camera.matrix_world), "focusDistance": focus,
                "aperture": camera.data.dof.aperture_fstop if camera.data.dof.use_dof else None,
                "seed": s.cycles.seed, "exposure": s.view_settings.exposure,
                "samples": job["samples"], "filterRequest": s.cycles.denoiser,
            }
            s.cycles.samples = job["samples"]
            if job["layers"]:
                im = r.image_settings
                im.media_type = "MULTI_LAYER_IMAGE"
                im.file_format = "OPEN_EXR_MULTILAYER"
                im.color_depth = "32"
                im.exr_codec = "ZIP"
                r.filepath = str(output / (label + ".exr"))
            else:
                preview(s)
                r.filepath = str(output / (label + ".png"))
            print("SAKI_BEGIN_" + label, flush=True)
            status = bpy.ops.render.render(write_still=True)
            if "FINISHED" not in status:
                raise RuntimeError("Render did not finish: " + label)
            if job["layers"]:
                info["exrSha256"] = stamp(output / (label + ".exr"))
                preview(s)
                bpy.data.images["Render Result"].save_render(str(output / (label + ".png")), scene=s)
            info["sha256"] = stamp(output / (label + ".png"))
            print("SAKI_END_" + label, flush=True)
            receipts.write(json.dumps(info, ensure_ascii=False, allow_nan=False) + "\n")
            receipts.flush()


if __name__ == "__main__":
    run()
