"""Build ordered guide/render pairs for one or more artist-defined hair zones.

All geometry is in millimetres until serialization. UE Alembic uses centimetres.
"""

import hashlib

import numpy as np
from mesh_flow import distance, reparam, trace, unit
from retouch import brush, propagate
from scipy.ndimage import gaussian_filter1d, maximum_filter1d


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"需要 {low} 到 {high} 之间的整数")
    return value


def vector(value, n, positive=False):
    a = np.asarray(value, float)
    if a.shape != (n,) or not np.isfinite(a).all() or (positive and np.any(a <= 0)):
        raise ValueError(f"无效的 {n} 维数值")
    return a


def contact_measure(p, shell):
    """Find each segment's exact nearest point in normalized ellipsoid space."""
    c, r, _axis = shell
    x = (p - c) / r
    a = x[:, :-1]
    v = np.diff(x, axis=1)
    t = np.clip(-np.sum(a * v, axis=2) / np.maximum(1e-12, np.sum(v * v, axis=2)), 0, 1)
    q = a + t[..., None] * v
    return q, np.sum(q * q, axis=2)


def collider(d):
    c = vector(d["center_mm"], 3)
    r = vector(d["radii_mm"], 3, True)
    axis = vector(d["outward"], 3)
    if distance(axis) < 1e-6:
        raise ValueError("outward 需要明确外推方向")
    return c, r, unit(axis)


def clear(p, shells, pins=2):
    """Sweep both endpoints past the shell and feather displacement along the lock."""
    if not shells:
        return p, 0, 0.0
    out = p.copy()
    t = np.arange(out.shape[1])
    hits = 0
    for step in range(9):
        active = 0
        for shell in shells:
            _c, r, axis = shell
            q, d = contact_measure(out, shell)
            bad = d < 1.0 - 1.0e-6
            if step == 0:
                hits += int(bad.sum())
            if not bad.any():
                continue
            active += 1
            if bad[:, : pins - 1].any():
                raise ValueError("固定根段位于碰撞体内部。先调整根部或代理面。")
            direction = axis / r
            aa = direction @ direction
            b = q @ direction
            move = np.where(
                bad,
                (-b + np.sqrt(np.maximum(0.0, b * b + aa * (1.0 - d)))) / aa + 0.025,
                0.0,
            )
            delta = np.zeros(out.shape[:2])
            delta[:, :-1] = move
            delta[:, 1:] = np.maximum(delta[:, 1:], move)
            soft = gaussian_filter1d(maximum_filter1d(delta, 7, axis=1), 2.2, axis=1)
            push = np.maximum(delta, soft) * smooth((t - pins + 1.0) / 4.0)
            out += push[..., None] * axis
        if not active:
            break
    if any((contact_measure(out, shell)[1] < 1.0 - 1e-6).any() for shell in shells):
        raise ValueError("仍有穿插，请检查 outward、根部固定段与代理面相互重叠")
    return out, hits, float(distance(out - p).max())


def basis(p, n):
    """Transport the transverse axis without flipping at a noisy surface normal."""
    tan = unit(np.gradient(p, axis=1))
    lateral = unit(np.cross(tan, n))
    for k in range(p.shape[1]):
        t = tan[:, k]
        if k == 0:
            v = unit(np.cross(t, np.eye(3)[np.abs(t).argmin(1)]))
        else:
            u = lateral[:, k - 1]
            v = unit(u - (u * t).sum(axis=1)[:, None] * t)
        a = lateral[:, k]
        a = np.where((a * v).sum(1)[:, None] < 0, -a, a)
        lateral[:, k] = (
            unit(v * 0.75 + a * 0.25)
            if k
            else np.where(distance(a)[:, None] < 0.1, v, a)
        )
    return lateral, unit(np.cross(lateral, tan))


def bundles(p, n, spec, rng):
    """Reproduce the slow cross-section variation, taper and tip trim used in the film."""
    count, samples = p.shape[:2]
    t = np.linspace(0.0, 1.0, samples)[None, :, None]
    lat, normal = basis(p, n)
    rand = lambda *size: rng.random(size)
    noise = lambda *size: rng.normal(size=size)
    spread = float(spec["spread_mm"])
    width = float(spec["width_mm"])
    taper = float(spec["taper"])
    color = vector(spec["color_linear"], 3)
    if not (
        0 <= spread <= 25
        and 0 < width <= 2
        and 0.02 <= taper <= 1
        and color.min() >= 0
        and color.max() <= 1
    ):
        raise ValueError("检查毛发直径、发散范围、收尖和线性颜色")
    for _ in range(integer(spec["copies"], 1, 64)):
        short = rand(count, 1, 1) < 0.019
        amp = spread * (0.4 + 0.86 * rand(count, 1, 1)) * (1.0 + 1.8 * short)
        wave = np.sin(
            t * (3.1 + rand(count, 1, 1) * 5.2) + noise(count, 1, 1) * 5.0
        ) * noise(count, 1, 1)
        envelope = smooth(t * 6.0) * (1.0 - 0.25 * t * t)
        offset = (
            (
                (noise(count, 1, 1) * 0.69 + 0.5 * wave) * lat
                + (noise(count, 1, 1) * 0.53 - 0.22 - 0.16 * wave) * normal
            )
            * amp
            * envelope
        )
        trim = rand(count, 1, 1) ** 2 * 0.028 + 0.005 * short
        index = t * (1.0 - trim * t**1.32) * (samples - 1)
        j = np.minimum(index[..., 0].astype(int), samples - 2)
        row = np.arange(count)[:, None]
        track = (
            p[row, j] + (index - j[..., None]) * (p[row, j + 1] - p[row, j]) + offset
        )
        track[:, :2] = p[:, :2]
        dye = (
            color
            * np.clip(0.984 + noise(count, 1, 1) * 0.064, 0.78, 1.19)
            * (1.0 + 0.024 * wave)
            * (0.895 + 0.105 * smooth(t * 4.0))
        )
        tip = np.clip((1.0 - t[..., 0]) / taper, 0.001, 1.0) ** 0.61
        w = (
            width
            * (0.065 + 0.935 * tip)
            * np.clip(1.0 + noise(count, 1) * 0.103, 0.74, 1.2)
            * (1.0 - short[..., 0] * 0.36)
        )
        yield track, w, np.clip(dye, 0.0, 1.0)


def sample_mesh(spec):
    """A small tapered lock with regular UVs. No character assets are required."""
    steps, lanes = 33, 16
    t = np.linspace(0, 1, steps)[:, None]
    u = np.arange(lanes)[None, :] / lanes
    bend = float(spec.get("bend", 0.0))
    radius = (1.0 - 0.92 * t**3) * (0.78 + 0.22 * np.sin(t * np.pi))
    x = 6 * radius * np.cos(2 * np.pi * u) + bend * t
    y = -6.0 - 22.0 * np.sin(t * 1.88) + 2.0 * radius * np.sin(2 * np.pi * u)
    z = 42.0 - 58.0 * t**1.28 + 0.0 * u
    points = np.stack((x, y, z), axis=-1).reshape(-1, 3)
    points += vector(spec["offset_mm"], 3)
    d = np.broadcast_to(t, (steps, lanes)).ravel()
    uv = np.c_[np.broadcast_to(u, (steps, lanes)).ravel(), d]
    faces = []
    for i in range(steps - 1):
        for k in range(lanes):
            a, b = i * lanes + k, i * lanes + (k + 1) % lanes
            faces.extend(((a, b, b + lanes), (a, b + lanes, a + lanes)))
    return points, np.array(faces), uv, d


def sources(spec, base, length):
    if "mesh" in spec or "example_lock" in spec:
        if "mesh" in spec:
            with np.load(base / spec["mesh"], allow_pickle=False) as raw:
                args = (
                    raw["p_mm"].astype(float),
                    raw["f"],
                    raw["uv"].astype(float),
                    raw["flow"].astype(float),
                )
        else:
            args = sample_mesh(spec["example_lock"])
        n = integer(spec["count"], 1, 50000)
        slices = integer(spec.get("slices", 49), 9, 240)
        if n * max(length, slices) > 2000000:
            raise ValueError("请把大束分开取样")
        span = vector(spec["span"], 2) if "span" in spec else None
        p, normal, uv, branch = trace(*args, n, length, slices, span=span)
        if len(p) < n and not spec.get("allow_short_drop", False):
            raise ValueError(
                f"有 {n - len(p)} 根过短母线。先复核 span 与 flow。确认可以舍弃后才启用 allow_short_drop。"
            )
        return (
            p,
            normal,
            uv,
            {"requested": n, "short_dropped": n - len(p), "max_sections": max(branch)},
        )
    raw = np.asarray(spec["guides_mm"], dtype=float)
    if (
        raw.ndim != 3
        or raw.shape[-1] != 3
        or raw.shape[1] < 3
        or raw.shape[0] < 1
        or not np.isfinite(raw).all()
    ):
        raise ValueError("guides_mm 应为等长的根到尖折线数组")
    if np.any(distance(np.diff(raw, axis=1)) < 1.0e-5):
        raise ValueError("检查重叠的导向控制点")
    if len(raw) * length > 2000000 or len(raw) > 50000:
        raise ValueError("请把大束分开取样")
    fn, _ = reparam(raw, length)
    p = fn(raw)
    uv = np.asarray(spec["root_uv"], dtype=float)
    hint = vector(spec["normal"], 3)
    if distance(hint) < 1e-6:
        raise ValueError("手绘导向线需要非零的参考法向量")
    normal = np.broadcast_to(unit(hint), p.shape)
    return (
        p,
        normal,
        uv,
        {"requested": len(p), "short_dropped": 0, "max_sections": None},
    )


def zone(spec, base, number):
    length = integer(spec["samples"], 8, 255)
    p, normal, uv, record = sources(spec, base, length)
    if uv.shape != (len(p), 2) or not np.isfinite(uv).all():
        raise ValueError("每根母线应有一对根 UV")
    step = integer(spec.get("guide_stride", 1), 1, len(p))
    idx = np.arange(step // 2, len(p), step)
    shells = [collider(d) for d in spec.get("colliders", [])]
    fixed, initial, max_move = clear(p, shells)
    copies = integer(spec["copies"], 1, 64)
    if len(p) * copies > 200000 or len(p) * copies * length > 10000000:
        raise ValueError("单组超过 20 万根或 1000 万点，请分批处理")
    rng = np.random.default_rng(integer(spec.get("seed", 931 + number), 0, 2**32 - 1))
    points = np.empty((len(p) * copies, length, 3), "f4")
    widths = np.empty(points.shape[:2], "f4")
    dyes = np.empty_like(points)
    total = 0
    for k, (track, w, dye) in enumerate(bundles(fixed, normal, spec, rng)):
        q, hits, delta = clear(track, shells)
        total += hits
        max_move = max(max_move, delta)
        points[k::copies] = q
        widths[k::copies] = w
        dyes[k::copies] = dye
    guides = fixed[idx].astype("f4")
    # Digests refer to the generated geometry before any local edit.
    basis=hashlib.sha256()
    for arr in (points,guides):
        basis.update(np.ascontiguousarray(arr,dtype="<f4"))
    record["baseline_sha256"]=basis.hexdigest()
    if "retouch" in spec:
        delta, limits = brush(spec["retouch"], len(p), length)
        points, guides, record["retouch"] = propagate(
            points, guides, np.repeat(np.arange(len(p)), copies), idx, delta, **limits
        )
    widths_g = np.full(guides.shape[:2], float(spec["width_mm"]), dtype="f4")
    dye_g = np.broadcast_to(vector(spec["color_linear"], 3), guides.shape)
    radius = float(distance(points[:, 0] - np.repeat(p[:, 0], copies, axis=0)).max())
    if radius > 0.001 or np.any(distance(np.diff(points, axis=1)) < 1.0e-6):
        raise ValueError("根部漂移或相邻控制点重合")
    remaining = sum(
        int((contact_measure(v, s)[1] < 1.0 - 1e-5).sum())
        for v in (points, guides)
        for s in shells
    )
    if remaining:
        raise ValueError("序列化前仍有碰撞")
    record.update(
        name=spec["name"],
        group=number,
        strands=len(points),
        guides=len(idx),
        samples=length,
        guide_segment_hits_before=initial,
        render_segment_hits_before=total,
        remaining_hits=remaining if shells else None,
        proxy_count=len(shells),
        max_pass_push_mm=round(max_move, 5),
        max_root_drift_mm=round(radius, 7),
        width_range_mm=[round(float(x), 5) for x in (widths.min(), widths.max())],
    )
    return record, (
        (points, widths, np.repeat(uv, copies, axis=0), dyes),
        (guides, widths_g, uv[idx], dye_g),
    )
