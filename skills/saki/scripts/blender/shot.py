"""Render a saved camera in a disposable Blender process. Never save the source."""

import json
from pathlib import Path
import sys

import bpy


def setup_device(s, backend):
    s.render.engine = "CYCLES"
    if backend == "cpu":
        s.cycles.device = "CPU"
        s.cycles.denoiser = "OPENIMAGEDENOISE"
        s.cycles.denoising_use_gpu = False
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    if not any(d.use for d in prefs.devices):
        raise RuntimeError("No OptiX device. For a separate CPU run request --device cpu.")
    s.cycles.device = "GPU"
    s.cycles.denoiser = "OPTIX"
    s.cycles.denoising_use_gpu = True


def run():
    directory, backend, width, low, high, sample = sys.argv[sys.argv.index("--")+1:]
    output = Path(directory)
    s = bpy.context.scene
    if not bpy.app.background or not s.camera or s.camera.type != 'CAMERA':
        raise ValueError("A saved scene with an active camera is required.")
    if s.render.use_multiview or s.render.use_border:
        raise ValueError("Choose a single full-frame camera in a copy of this file.")
    # Bypass scene-side file outputs, editor sequences and camera motion for stills.
    s.render.use_compositing = False
    s.render.use_sequencer = False
    s.render.use_stamp = False
    # Blender also writes EXIF/text metadata with the overlay off.
    for option in s.render.bl_rna.properties:
        if option.identifier.startswith("use_stamp_") and option.type == "BOOLEAN":
            setattr(s.render, option.identifier, False)
    s.render.use_file_extension = True
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.color_depth = "8"
    s.render.resolution_percentage = 100
    w = int(width)
    h = round(w * s.render.resolution_y / s.render.resolution_x)
    if not 8 <= h <= 8192 or w*h > 16777216:
        raise ValueError("Use a smaller preview width for this aspect ratio.")
    s.render.resolution_x, s.render.resolution_y = w, h
    setup_device(s, backend)
    if len([layer for layer in s.view_layers if layer.use]) != 1:
        raise ValueError("Review a single enabled view layer in a copy of the file.")
    layer = next(layer for layer in s.view_layers if layer.use)
    if layer.material_override is not None:
        raise ValueError("Remove material overrides in a working copy before comparing.")
    layer.samples = 0
    if hasattr(layer, "cycles"):
        layer.cycles.use_denoising = True
    s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    s.cycles.use_adaptive_sampling = False
    s.cycles.use_animated_seed = False
    s.cycles.time_limit = 0
    s.cycles.seed = 7
    result = {
        "schema": "saki.shot/1", "mode": sample, "blender": bpy.app.version_string,
        "deviceRequest": backend, "resolution": [w, h], "scene": s.name,
        "camera": s.camera.name, "frame": s.frame_current, "viewLayer": layer.name,
        "engine": s.render.engine, "maxBounces": s.cycles.max_bounces,
        "diffuseBounces": s.cycles.diffuse_bounces, "glossyBounces": s.cycles.glossy_bounces,
        "transmissionBounces": s.cycles.transmission_bounces,
        "focalLengthMm": s.camera.data.lens, "depthOfField": s.camera.data.dof.use_dof,
        "cameraWorld": [list(row) for row in s.camera.matrix_world],
        "view": s.view_settings.view_transform, "look": s.view_settings.look,
        "exposure": s.view_settings.exposure, "seed": s.cycles.seed, "shots": [],
    }

    def frame(label, samples, denoise):
        print("SAKI_BEGIN_" + label, flush=True)
        s.cycles.samples = int(samples)
        s.cycles.use_denoising = denoise
        s.render.filepath = str(output / (label + ".png"))
        status = bpy.ops.render.render(write_still=True)
        if "FINISHED" not in status or not Path(s.render.filepath).is_file():
            raise RuntimeError("Render did not finish: " + label)
        result["shots"].append({"pass": label, "samples": s.cycles.samples,
                                "filterRequest": s.cycles.denoiser if denoise else "OFF"})
        print("SAKI_END_" + label, flush=True)

    if sample == "sample":
        clay = bpy.data.materials.new("Inspection clay")
        if clay.node_tree is None:
            clay.use_nodes = True
        bsdf = clay.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (.28, .32, .34, 1)
        bsdf.inputs["Roughness"].default_value = .47
        layer.material_override = clay
        frame("clay", 12, True)
        layer.material_override = None
    frame("raw", low, False)
    frame("filtered", low, True)
    frame("beauty", high, True)
    with (output / "settings.json").open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    run()
