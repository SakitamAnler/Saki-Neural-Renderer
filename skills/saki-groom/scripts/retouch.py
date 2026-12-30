"""Transfer a local rest-shape edit by generator ancestry, never by nearest roots."""

from __future__ import annotations

import numpy as np


def _vec_len(v):
    return np.linalg.norm(v, axis=-1)


def _count(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"整数需要落在 {minimum} 到 {maximum} 之间")
    return value


def _limit(value):
    if type(value) not in (int, float) or not 0 < value < float("inf"):
        raise ValueError("用 max_move_mm 指定本次允许的最大位移，单位为毫米")
    return float(value)


def _mapping(ids, length, n):
    if isinstance(ids, (list, tuple)) and any(type(x) is not int for x in ids):
        raise ValueError("母线编号应为整数")
    ids = np.asarray(ids)
    if (
        ids.shape != (length,)
        or ids.dtype.kind not in "iu"
        or not len(ids)
        or ids.min() < 0
        or ids.max() >= n
    ):
        raise ValueError("母线编号越界或数量不符，不能推断绑定")
    return ids.astype(np.intp, copy=False)


def _selection(ids, n):
    if not isinstance(ids, list) or not ids:
        raise ValueError("请显式给出一组母线编号")
    ids = _mapping(ids, len(ids), n)
    if len(np.unique(ids)) != len(ids):
        raise ValueError("同一笔不能重复指定母线")
    return ids


def _vector(value):
    if (
        not isinstance(value, list)
        or len(value) != 3
        or any(type(x) not in (float, int) for x in value)
    ):
        raise ValueError("offset_mm 需要三个有限数值")
    shift = np.asarray(value, dtype=float)
    if not np.isfinite(shift).all() or not shift.any():
        raise ValueError("offset_mm 需要非零的有限位移")
    return shift


def _ramp(v):
    t = np.clip(v, 0.0, 1.0)
    return t * t * t * (10.0 - 15.0 * t + 6.0 * t * t)


def _apply(points, parents, shifts, pins, limit):
    points = np.asarray(points)
    steps = shifts.shape[1]
    if (
        points.ndim != 3
        or points.shape[1:] != (steps, 3)
        or points.dtype not in (np.dtype("float32"), np.dtype("float64"))
        or not np.isfinite(points).all()
    ):
        raise ValueError("需要有限的三维浮点坐标，且渲染线和导向线采样一致")
    ids = parents
    if len(ids) != len(points):
        raise ValueError("发丝和母线编号数不同")
    out = points.copy()
    moved = 0
    maximum = longest = 0.0
    root, tip = pins
    for begin in range(0, len(points), 2048):
        batch = slice(begin, begin + 2048)
        old, new = points[batch], out[batch]
        delta = shifts[ids[batch]]
        changed = np.any(delta != 0, axis=-1)
        if not changed.any():
            continue
        new[changed] = old[changed] + delta[changed]
        if not np.isfinite(new).all():
            raise ValueError("修正后出现无效坐标")
        locked = ~changed[:, -tip:].any(axis=1)
        if not np.array_equal(new[:, :root], old[:, :root]) or not np.array_equal(
            new[locked, -tip:], old[locked, -tip:]
        ):
            raise ValueError("固定段发生变化")
        distance = _vec_len(new - old)
        maximum = max(maximum, float(distance.max()))
        moved += np.count_nonzero(distance.any(1))
        prev, after = [np.diff(v.astype(float), axis=1) for v in (old, new)]
        altered = changed[:, 1:] | changed[:, :-1]
        if np.any((np.sum(prev * after, axis=-1) <= 0) & altered) or np.any(
            (_vec_len(after) < 1.0e-6) & altered
        ):
            raise ValueError("修正后出现折返或重合，请减小位移或延长过渡段")
        arc = abs(_vec_len(prev).sum(1) - _vec_len(after).sum(1))
        longest = max(longest, float(arc.max()))
    if maximum > limit + 1.0e-5:
        raise ValueError("实际位移超限")
    return out, {
        "moved": int(moved),
        "max_move_mm": round(maximum, 6),
        "max_length_change_mm": round(longest, 6),
    }


def propagate(
    points,
    guides,
    render_parent,
    guide_parent,
    delta_mm,
    *,
    max_move_mm,
    pin_root=2,
    pin_tip=2,
    tip_clearance=None,
):
    """Use the exact parent IDs from the generator. Inputs and deltas are in mm."""
    shifts = np.asarray(delta_mm, dtype=float)
    limit = _limit(max_move_mm)
    if (
        shifts.ndim != 3
        or shifts.shape[2] != 3
        or not shifts.shape[0]
        or not np.isfinite(shifts).all()
    ):
        raise ValueError("每条母线的每个点都需要三维位移")
    n, steps, _ = shifts.shape
    _count(pin_root, 1, steps - 2)
    _count(pin_tip, 1, steps - pin_root - 1)
    if shifts[:, :pin_root].any() or shifts[:, -pin_tip:].any():
        raise ValueError("改动触及锁定的发根或发尖")
    if np.ndim(points) != 3 or np.ndim(guides) != 3:
        raise ValueError("渲染线和导向线应分别为三维数组")
    rp = _mapping(render_parent, len(points), n)
    gp = _mapping(guide_parent, len(guides), n)
    if len(np.unique(gp)) != len(gp) or len(np.unique(rp)) != n:
        raise ValueError("导向映射重复或母线缺少对应发丝")
    override = {}
    body_changed = np.any(shifts, axis=(1, 2))
    if body_changed.any() and not body_changed[gp].any():
        raise ValueError("选区没有对应导向线，请复核母线和采样")
    if tip_clearance is not None:
        # A tip correction must be separately scoped. Keep ordinary strokes locked.
        if not isinstance(tip_clearance, dict) or set(tip_clearance) != {
            "sources",
            "offset_mm",
        }:
            raise ValueError("tip_clearance 需要 sources 和 offset_mm")
        selected = _selection(tip_clearance["sources"], n)
        shift = _vector(tip_clearance["offset_mm"])
        guide_hits = int(np.isin(gp, selected).sum())
        if pin_tip < 3 or not guide_hits:
            raise ValueError("发尖避让需要至少三个过渡点和选区内的导向线")
        shifts = shifts.copy()
        weight = _ramp(np.arange(1, pin_tip + 1, dtype=float) / pin_tip)
        shifts[selected, -pin_tip:] = weight[:, None] * shift
        override["tip_clearance"] = {
            "sources": selected.tolist(),
            "offset_mm": shift.tolist(),
            "guide_count": guide_hits,
            "strand_count": int(np.isin(rp, selected).sum()),
            "start_point": steps - pin_tip,
        }
    if _vec_len(shifts).max() > limit:
        raise ValueError("叠加后的位移超限，请缩小选区或减小力度")
    pins = pin_root, pin_tip
    new_p, pstats = _apply(points, rp, shifts, pins, limit)
    new_g, gstats = _apply(guides, gp, shifts, pins, limit)
    if not pstats["moved"] or not gstats["moved"]:
        raise ValueError("没有同时移动渲染发丝和对应导向线，请检查选区和采样")
    return (
        new_p,
        new_g,
        {
            "source_lines": n,
            "sources_moved": int(np.count_nonzero(np.any(shifts, axis=(1, 2)))),
            "pinned_root_points": pin_root,
            "pinned_tip_points": pin_tip,
            "limit_mm": limit,
            "render": pstats,
            "guides": gstats,
            **override,
        },
    )


def brush(spec, source_count, steps):
    """Translate a finite set of known mother lines along a feathered span."""
    if (
        not isinstance(spec, dict)
        or set(spec)
        - {"pin_root", "pin_tip", "max_move_mm", "strokes", "tip_clearance"}
        or not isinstance(spec.get("strokes", []), list)
        or not (spec.get("strokes") or spec.get("tip_clearance"))
    ):
        raise ValueError("retouch 需要 strokes、位移上限和可选的两端锁定点数")
    delta = np.zeros((source_count, steps, 3), dtype=float)
    k = np.arange(steps, dtype=float)

    for stroke in spec.get("strokes", []):
        if not isinstance(stroke, dict) or set(stroke) != {
            "sources",
            "span",
            "offset_mm",
        }:
            raise ValueError("每笔只指定 sources、span、offset_mm")
        ids = _selection(stroke["sources"], source_count)
        span = stroke["span"]
        if not isinstance(span, list) or len(span) != 4:
            raise ValueError("span 需要四个根到尖采样点号")
        a, b, c, d = (_count(v, 0, steps - 1) for v in span)
        if not (a < b <= c < d):
            raise ValueError("span 需要先渐入，再保持，最后渐出")
        shift = _vector(stroke["offset_mm"])
        w = _ramp((k - a) / (b - a)) * _ramp((d - k) / (d - c))
        delta[ids] += w[:, None] * shift
    pins = {
        "max_move_mm": _limit(spec.get("max_move_mm")),
        "pin_root": spec.get("pin_root", 2),
        "pin_tip": spec.get("pin_tip", 2),
    }
    if "tip_clearance" in spec:
        pins["tip_clearance"] = spec["tip_clearance"]
    return delta, pins
