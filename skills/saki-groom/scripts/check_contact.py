"""In Blender, test evaluated Hair Curves against a moving surface in world mm.

Usage and scope: ../references/forelock.md. Only reads the open scene.
"""

import argparse
import json
import math
import sys
from pathlib import Path


def selection(text, count):
    if text is None:
        return range(count)
    ids = set()
    for part in text.split(","):
        a, sep, b = part.partition(":")
        first = int(a)
        last = int(b) if sep else first + 1
        if not 0 <= first < last <= count:
            raise ValueError(f"曲线区间超出 0 至 {count - 1}")
        ids.update(range(first, last))
    return sorted(ids)


def segments(offsets, selected, tips):
    for i in selected:
        start, stop = map(int, offsets[i : i + 2])
        if start + 1 >= stop or (tips and tips > stop - start - 1):
            raise ValueError(f"第 {i} 根曲线没有足够的线段")
        for j in range(max(start, stop - 1 - tips) if tips else start, stop - 1):
            yield i, j - start, j


def xyz(obj, data, attr, mm):
    import numpy as np

    points = np.empty((len(data), 3), "f4")
    data.foreach_get(attr, points.ravel())
    transform = np.asarray(obj.matrix_world)
    points = (points @ transform[:3, :3].T + transform[:3, 3]) * mm
    if not len(points) or not np.isfinite(points).all():
        raise ValueError("缺少有效坐标")
    return points


def mesh_tree(obj, slots, mm):
    from mathutils.bvhtree import BVHTree

    mesh = obj.data
    if slots and not set(slots) <= {p.material_index for p in mesh.polygons}:
        raise ValueError("指定的材质槽不存在或没有面")
    points = xyz(obj, mesh.vertices, "co", mm)
    mesh.calc_loop_triangles()
    faces = [
        tuple(t.vertices)
        for t in mesh.loop_triangles
        if not slots or t.material_index in slots
    ]
    if not faces:
        raise ValueError("检测区域没有三角面")
    return BVHTree.FromPolygons(points.tolist(), faces, all_triangles=True)


def inspect_frame(hair, mesh, args, mm, topology):
    import numpy as np

    data = hair.data
    offsets = np.empty(len(data.curve_offset_data), "i4")
    data.curve_offset_data.foreach_get("value", offsets)
    if (
        not len(data.curves)
        or len(offsets) != len(data.curves) + 1
        or not np.array_equal(offsets, topology)
    ):
        raise ValueError("求值后曲线拓扑改变，无法追踪原曲线编号")
    sel = selection(args.curves, len(data.curves))
    ids, local, idx = np.array(list(segments(offsets, sel, args.tips)), dtype=int).T
    pos = xyz(hair, data.attributes["position"].data, "vector", mm)
    radius = data.attributes.get("radius")
    if not radius or radius.domain != "POINT" or radius.data_type != "FLOAT":
        raise ValueError("需要逐点浮点 radius，不能将未知直径视为零")
    r = np.empty(len(pos), "f4")
    radius.data.foreach_get("value", r)
    if not np.isfinite(r).all() or np.any(r < 0):
        raise ValueError("半径无效")
    # Largest singular value accounts for anisotropic object scale and shear.
    scale = np.linalg.norm(np.asarray(hair.matrix_world)[:3, :3], ord=2)
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("毛发变换无效")
    extent = np.maximum(r[idx], r[idx + 1]).astype(float) * mm * scale
    a = pos[idx]
    step = pos[idx + 1] - a
    length = np.linalg.norm(step, axis=1)
    if np.any(length < 1e-7):
        raise ValueError("存在长度为零的待测线段")
    tree = mesh_tree(mesh, args.slot, mm)
    nearest = tree.find_nearest
    midpoint = a + step * 0.5
    lower = (
        np.fromiter((nearest(q)[3] for q in midpoint), float) - length * 0.5 - extent
    )
    hits = 0
    example = None
    for k in np.flatnonzero(lower <= args.margin_mm + 0.001):
        if tree.ray_cast(a[k], step[k] / length[k], float(length[k]))[2] is not None:
            hits += 1
            if example is None:
                example = [int(ids[k]), int(local[k])]
            lower[k] = min(lower[k], -extent[k])
            continue
        for n in (8, 32, 128):
            distances = (nearest(a[k] + step[k] * ((u + 0.5) / n))[3] for u in range(n))
            lower[k] = min(distances) - 0.5 * length[k] / n - extent[k]
            if lower[k] > args.margin_mm + 0.001:
                break
    worst = lower.argmin()
    return {
        "segments": len(idx),
        "curves": len(sel),
        "hits": hits,
        "first_crossing": example,
        "review_segments": int((lower <= args.margin_mm).sum()),
        "min_bound_mm": round(float(lower[worst]), 7),
        "closest": [int(ids[worst]), int(local[worst])],
    }


def main(argv):
    import bpy
    import numpy as np

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hair", required=True)
    p.add_argument("--mesh", required=True)
    p.add_argument("--slot", type=int, action="append")
    p.add_argument("--curves", help="0:12,30,45:50 以零起算，不含上限")
    p.add_argument("--tips", type=int)
    p.add_argument("--frames", type=int, nargs=2, required=True)
    p.add_argument("--margin-mm", type=float, default=0.0)
    p.add_argument("--mm-per-unit", type=float)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    scene = bpy.context.scene
    hair, mesh = scene.objects[args.hair], scene.objects[args.mesh]
    if hair.type != "CURVES" or mesh.type != "MESH":
        p.error("需要 Hair Curves 和 Mesh 对象")
    mm = args.mm_per_unit
    if mm is None:
        if scene.unit_settings.system == "NONE":
            p.error("场景没有单位，请传入 --mm-per-unit")
        mm = scene.unit_settings.scale_length * 1000
    first, last = args.frames
    if (
        not math.isfinite(mm)
        or mm <= 0
        or not math.isfinite(args.margin_mm)
        or args.margin_mm < 0
    ):
        p.error("单位或余量无效")
    if not scene.frame_start <= first <= last <= scene.frame_end or (
        args.tips is not None and args.tips < 1
    ):
        p.error("帧号或发尖段数无效")
    if args.out.exists():
        p.error("请另选报告路径")
    topology = np.empty(len(hair.data.curve_offset_data), "i4")
    hair.data.curve_offset_data.foreach_get("value", topology)
    original = (scene.frame_current, scene.frame_subframe)
    frames = {}
    try:
        for index in range(first, last + 1):
            scene.frame_set(index)
            dg = bpy.context.evaluated_depsgraph_get()
            result = inspect_frame(
                hair.evaluated_get(dg), mesh.evaluated_get(dg), args, mm, topology
            )
            frames[index] = result
            if index in (first, last) or index % 50 == 0:
                print(index, result, flush=True)
    finally:
        scene.frame_set(original[0], subframe=original[1])
    crossings = [k for k, v in frames.items() if v["hits"]]
    review = [k for k, v in frames.items() if v["review_segments"]]
    report = {
        "schema": "saki.contact/1",
        "blender": bpy.app.version_string,
        "hair": args.hair,
        "mesh": args.mesh,
        "slots": args.slot,
        "curves": args.curves,
        "tips": args.tips,
        "mm_per_unit": mm,
        "margin_mm": args.margin_mm,
        "crossings": crossings,
        "review": review,
        "frames": frames,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, ensure_ascii=False, allow_nan=False)
    print(
        f"{len(frames)} frames, {len(crossings)} crossing frames, {len(review)} to review",
        flush=True,
    )
    if review:
        raise RuntimeError("余量不足或线段穿面，查看报告并复核选区")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :])
