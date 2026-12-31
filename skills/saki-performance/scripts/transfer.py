"""Apply a take to the relative shape keys of a trusted Blender scene, in a new file."""

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

CHANNELS = ("NearLid", "FarLid", "SightX", "SightZ", "Brow", "Lips", "Smile")


def unique(pairs):
    data = {}
    for k, v in pairs:
        if k in data:
            raise ValueError("Duplicate field: " + k)
        data[k] = v
    return data


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def take(folder):
    info = load(folder / "report.json")
    blob = (folder / "performance.bin").read_bytes()
    if (
        info.get("schema") != "saki.performance/1"
        or info.get("source")
        not in ("user", "authored-demo", "engine-sample-audio", "engine-sample-mono")
        or info.get("near_eye_actor_side") not in ("R", "L")
        or type(info.get("flip_x")) is not bool
        or info.get("targets") != list(CHANNELS)
        or hashlib.sha256(blob).hexdigest() != info.get("sha256")
        or len(blob) < 16
    ):
        raise ValueError("Require a matched report.json and performance.bin")
    magic, count, rate, n = struct.unpack_from("<4sIfI", blob)
    if (
        magic != b"SKA1"
        or not 1 <= count <= 100000
        or count != info["frames"]
        or n != 7
        or not finite(info["fps"])
        or not 0.1 <= info["fps"] <= 480
        or not math.isclose(rate, info["fps"], rel_tol=1e-6)
        or len(blob) != 16 + 28 * count
    ):
        raise ValueError("Bad dimensions or timebase")
    rows = list(struct.iter_unpack("<7f", blob[16:]))
    if not all(math.isfinite(x) for row in rows for x in row):
        raise ValueError("Non-finite control value")
    return info, rows


def parse_map(mapping, near):
    if (
        set(mapping) != {"schema", "near", "bindings"}
        or mapping["schema"] != "saki.shape-map/1"
    ):
        raise ValueError("Use saki.shape-map/1, near and bindings")
    if near not in ("L", "R") or mapping["near"] != near:
        raise ValueError("Near eye must agree with the take. Check actor left/right.")
    entries = mapping["bindings"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("No bindings")
    seen = set()
    for row in entries:
        if (
            not isinstance(row, dict)
            or set(row) - {"from", "object", "key", "scale", "offset"}
            or row.get("from") not in CHANNELS
        ):
            raise ValueError(f"Bad binding: {row}")
        dest = row.get("object"), row.get("key")
        if any(not isinstance(x, str) or not x.strip() for x in dest) or dest in seen:
            raise ValueError(f"Duplicate or missing destination: {dest}")
        seen.add(dest)
        if not finite(row.get("scale", 1)) or not finite(row.get("offset", 0)):
            raise ValueError(f"Invalid gain: {dest}")
    return entries


def resample(rows, source_rate, scene_rate, count):
    """Frame zero is aligned. Hold the last sample to the end of its presentation time."""
    for j in range(count):
        pos = min(len(rows) - 1, j * source_rate / scene_rate)
        a = int(pos)
        b = min(a + 1, len(rows) - 1)
        w = pos - a
        yield tuple(x + (y - x) * w for x, y in zip(rows[a], rows[b], strict=True))


def pair_weights(index, length, feather):
    if not feather:
        return 1.0
    t = min(index + 1, length - index, feather + 1) / (feather + 1)
    return t * t * (3.0 - 2.0 * t)


def fade_value(raw, previous, weight, lower, upper):
    if not (finite(raw) and finite(previous)):
        raise ValueError("Non-finite input or original curve")
    bounded = min(upper, max(lower, raw))
    mixed = bounded * weight + previous * (1 - weight)
    value = min(upper, max(lower, mixed))
    return value, int(raw != bounded or mixed != value)


def resolve(scene, entries):
    seen = set()
    for row in entries:
        obj = scene.objects.get(row["object"])
        keys = getattr(getattr(obj, "data", None), "shape_keys", None)
        if not keys or not keys.use_relative or keys.library or obj.data.users > 1:
            raise ValueError(
                f"Use local single-user geometry with relative shape keys: {row['object']}"
            )
        if obj.show_only_shape_key:
            raise ValueError(f"Unpin the active shape key before transfer: {obj.name}")
        block = keys.key_blocks.get(row["key"])
        if not block or block == keys.reference_key or block.mute:
            raise ValueError(
                f"Missing, muted or basis key: {row['object']} / {row['key']}"
            )
        path = block.path_from_id("value")
        signature = (keys.as_pointer(), path)
        if signature in seen:
            raise ValueError(f"Shared shape-key data: {row['object']}")
        seen.add(signature)
        anim = keys.animation_data
        if anim and (
            any(c.data_path == path for c in anim.drivers)
            or anim.nla_tracks
            or anim.action_blend_type != "REPLACE"
            or anim.action_influence != 1
        ):
            raise ValueError(f"Separate driven or NLA controls before mapping {path}")
        yield row, keys, block, path


def channels(keys):
    from bpy_extras.anim_utils import action_get_channelbag_for_slot

    anim = keys.animation_data
    if not anim or not anim.action:
        return None
    if (
        not anim.action_slot
        or len(anim.action.layers) != 1
        or len(anim.action.layers[0].strips) != 1
    ):
        raise ValueError("Use a single-layer action with an active slot")
    bag = action_get_channelbag_for_slot(anim.action, anim.action_slot)
    if not bag:
        raise ValueError("No channels for the active slot")
    return bag.fcurves


def fork(keys):
    anim = keys.animation_data
    if not anim or not anim.action:
        return None
    old = anim.action
    slot = anim.action_slot.identifier
    old.use_fake_user = True
    copy = old.copy()
    copy.name = "Saki Take | " + old.name
    anim.action = copy
    anim.action_slot = next(s for s in copy.slots if s.identifier == slot)
    return old.name


def apply(args):
    import bpy

    if not bpy.app.background or not bpy.data.filepath:
        raise ValueError("Open a trusted scene in background mode")
    if args.out.exists():
        raise ValueError("Choose a new --out folder")
    scene = bpy.context.scene
    info, source = take(args.take)
    entries = parse_map(load(args.map), info["near_eye_actor_side"])
    bindings = list(resolve(scene, entries))
    rate = scene.render.fps / scene.render.fps_base
    start = args.start if args.start is not None else scene.frame_start
    length = max(1, round(len(source) * rate / info["fps"]))
    end = start + length - 1
    if not scene.frame_start <= start <= end <= scene.frame_end or length > 100000:
        raise ValueError(
            f"Take {start}..{end} must fit scene {scene.frame_start}..{scene.frame_end} and <=100000 samples"
        )
    if args.feather < 0 or 2 * args.feather >= length:
        raise ValueError("Keep at least one full-strength frame")
    samples = list(resample(source, info["fps"], rate, length))
    originals = {}
    report = []
    expected = []
    for row, keys, block, path in bindings:
        if keys.name not in originals:
            channels(keys)
            originals[keys.name] = fork(keys)
        curves = channels(keys)
        curve = curves.find(path) if curves is not None else None
        if curve and (
            curve.modifiers or curve.mute or curve.lock or curve.sampled_points
        ):
            raise ValueError(
                f"Separate locked, muted, sampled or modified curve: {path}"
            )
        base = block.value
        if not curve:
            if not block.keyframe_insert(data_path="value", frame=start):
                raise ValueError(f"Cannot keyframe {path}")
            curve = channels(keys).find(path)

        def previous(f, curve=curve, base=base):
            return curve.evaluate(f) if curve.keyframe_points else base

        values = []
        clipped = 0
        channel = CHANNELS.index(row["from"])
        for j, sample in enumerate(samples):
            raw = sample[channel] * row.get("scale", 1) + row.get("offset", 0)
            value, hit = fade_value(
                raw,
                previous(start + j),
                pair_weights(j, length, args.feather),
                block.slider_min,
                block.slider_max,
            )
            clipped += hit
            values.append(value)
        guards = {
            frame: previous(frame)
            for frame in (start - 1, end + 1)
            if scene.frame_start <= frame <= scene.frame_end
        }
        points = curve.keyframe_points
        for i in range(len(points) - 1, -1, -1):
            if start <= points[i].co.x <= end:
                points.remove(points[i], fast=True)
        for f, x in guards.items():
            points.insert(f, x, options={"FAST"})
        for j, x in enumerate(values):
            point = points.insert(start + j, x, options={"FAST"})
            point.interpolation = "LINEAR"
        curve.update()
        expected.append((row, values))
        report.append(
            dict(row, clipped=clipped, minimum=min(values), maximum=max(values))
        )
    scene.frame_set(start)
    args.out.mkdir(parents=True, exist_ok=False)
    dest = args.out / "performance.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), relative_remap=True, copy=True)
    if not dest.is_file():
        raise ValueError("Save failed")
    bpy.ops.wm.open_mainfile(filepath=str(dest), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    error = 0.0
    for row, values in expected:
        keys = scene.objects[row["object"]].data.shape_keys
        block = keys.key_blocks[row["key"]]
        curve = channels(keys).find(block.path_from_id("value"))
        error = max(
            error, max(abs(curve.evaluate(start + j) - v) for j, v in enumerate(values))
        )
    if not math.isfinite(error) or error > 1e-5:
        raise ValueError("Saved curves did not reproduce the take")
    with dest.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    result = {
        "schema": "saki.shape-take/1",
        "source": info["source"],
        "near_eye_actor_side": info["near_eye_actor_side"],
        "flip_x": info["flip_x"],
        "take_sha256": info["sha256"],
        "blend_sha256": sha,
        "start": start,
        "end": end,
        "fps": rate,
        "source_fps": info["fps"],
        "source_frames": len(source),
        "feather": args.feather,
        "original_actions": originals,
        "bindings": report,
        "max_reopen_error": error,
    }
    (args.out / "transfer.json").write_text(
        json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2),
        encoding="utf-8",
    )
    print(
        f"Verified {len(bindings)} curves at frames {start}..{end}. Max error {error:.3g}",
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("take", "map", "out"):
        p.add_argument("--" + name, required=True, type=lambda s: Path(s).resolve())
    p.add_argument("--start", type=int)
    p.add_argument("--feather", type=int, default=0)
    apply(p.parse_args(sys.argv[sys.argv.index("--") + 1 :]))
