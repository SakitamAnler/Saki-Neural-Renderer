"""Trace mesh isocontours, transport ordered samples through branches, resample by arclength.

Internal distances are millimetres. The flow attribute increases from root to tip.
The wrap search uses the short, directly computed correlation of two contour rings.
"""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree


def unit(v):
    return v / np.clip(np.linalg.norm(v, axis=-1, keepdims=True), 1.0e-7, None)


class Surface:
    def __init__(self, p, f, uv, flow):
        self.uv = uv
        self.p = p
        self.f = f
        self.d = flow
        self.s = self.d[self.f]
        self.smin = self.s.min(1)
        self.smax = self.s.max(1)
        self.slo = self.d.min()
        self.shi = self.d.max()
        self.jt, inv = np.unique(np.round(p, 4), axis=0, return_inverse=True)
        self.weld = inv.ravel()
        t = self.weld[f]

        edges = np.sort(np.stack([t, np.roll(t, 1, 1)], axis=-1), axis=-1)
        self.edges, iv = np.unique(edges.reshape(-1, 2), axis=0, return_inverse=True)
        self.ek = iv.reshape(-1, 3)

        tri = p[f]
        self.nrm = unit(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]))

    def section(self, s):
        # Join actual mesh edges, including UV cuts. Never rely on nearest neighbouring strands here.
        a = np.where((self.smin < s) & (self.smax >= s))[0]
        t = self.s[a]
        wt = (t >= s) != (np.roll(t, 1, 1) >= s)
        k = np.nonzero(wt)[1]
        ids = np.repeat(a, 2)
        f = self.f[ids, k]
        g = self.f[ids, (k - 1) % 3]
        t = ((s - self.d[f]) / (self.d[g] - self.d[f]))[:, None]
        xyz = self.p[f] + t * (self.p[g] - self.p[f])
        uv = self.uv[f] + t * (self.uv[g] - self.uv[f])
        e = self.ek[ids, k]
        # build undirected chain graph, then enumerate disjoint loops and open sections
        to = {}
        for j, l in enumerate(e.tolist()):
            to.setdefault(l, []).append(j)
        options = [v[0] for v in to.values() if len(v) == 1] + list(range(len(e)))
        seen = set()
        out = []
        for k in options:
            if k // 2 in seen:
                continue
            i = k
            route = []
            closed = False
            while True:
                route.append(i)
                seen.add(i // 2)
                j = i ^ 1
                if e[j] == e[k]:
                    closed = True
                    break
                nxt = next((b for b in to[e[j]] if b // 2 not in seen), None)
                if nxt is None:
                    break
                i = nxt
            r = np.array(route)
            u = xyz[r]
            w = xyz[r ^ 1]
            ln = np.linalg.norm(w - u, axis=1)
            if ln.sum() < 0.0001:
                continue
            out.append(
                Ring(
                    s,
                    u,
                    w,
                    uv[r],
                    uv[r ^ 1],
                    ln,
                    ids[r],
                    self.nrm[ids[r]],
                    closed,
                    e[r],
                    e[r ^ 1],
                )
            )
        return sorted(out, key=lambda a: -a.length)


class Ring:
    def __init__(self, s, u, w, p, q, ln, faces, nrm, closed, head, tail):
        self.s = s
        self.u = u
        self.w = w
        self.uv = p
        self.uv2 = q
        self.nrm = nrm
        self.ln = ln
        self.length = sum(ln)
        self.arc = np.cumsum(np.r_[0, ln])
        self.centroid = np.sum(((u + w) * 0.5) * ln[:, None], axis=0) / self.length
        self.faces = faces
        self.closed = closed
        self.head = head
        self.tail = tail

    def sample(self, a):
        a = np.asarray(a)
        a = a % self.length if self.closed else np.clip(a, 0.0, self.length)
        k = np.clip(np.searchsorted(self.arc, a, side="right") - 1, 0, len(self.ln) - 1)
        b = ((a - self.arc[k]) / np.maximum(self.ln[k], 1.0e-8))[..., None]
        return (
            self.u[k] + b * (self.w[k] - self.u[k]),
            self.uv[k] + b * (self.uv2[k] - self.uv[k]),
            self.nrm[k],
        )


def fixed(r, n=64):
    return r.sample((np.arange(n) + 0.5) * r.length / n)[0]


def distance(p):
    return np.linalg.norm(p, axis=-1)


def connect(levels):
    for j, rr in enumerate(levels):
        for a in rr:
            a.row = j
            a.children = []
            a.parent = None
            a.cloud = fixed(a, 48)
            a.tangent = unit(a.w - a.u)
            a.neighbors = set(a.head) | set(a.tail)
        if not j:
            continue
        prev = levels[j - 1]
        nn = cKDTree(np.vstack([b.cloud for b in prev]))
        for child in rr:
            qs = child.cloud
            _d, ix = nn.query(qs)
            votes = np.bincount(ix // 48, minlength=len(prev))
            score = []
            for k, b in enumerate(prev):
                edges = len(child.neighbors & b.neighbors)
                # overlap across triangle boundaries, spatial distances for true splits
                r = distance(qs[:, None] - b.cloud[None])
                dist = np.mean(r.min(1)) + 0.085 * np.mean(r.min(0))
                common = edges / max(1, min(len(child.neighbors), len(b.neighbors)))
                scale = min(b.length, child.length) / max(b.length, child.length)
                score.append(
                    dist * 0.80
                    + 0.2 * distance(child.centroid - b.centroid)
                    - (0.22 * votes[k] + 5 * min(common, 0.7) + 1.6 * scale)
                )
            p = prev[int(np.argmin(score))]
            child.parent = p
            p.children.append(child)
    for rr in levels[::-1]:
        for a in rr:
            # Keep long branches distinct even when their root cuts are tiny
            a.mass = max(a.length, sum(b.mass for b in a.children))

            a.minimum = max(1, sum(child.minimum for child in a.children))


def balanced(n, aa):
    minimum = np.array([a.minimum for a in aa])
    n -= int(minimum.sum())
    if n < 0:
        raise ValueError("有分支未分到母线。增加 count，或把极细分支分开处理。")
    w = np.array([a.mass for a in aa])
    x = w * n / w.sum()
    counts = x.astype(int)
    counts[np.argsort(counts - x)[: n - counts.sum()]] += 1
    return counts + minimum


def assign(roots, count):
    def visit(n, a, start):
        a.start = start
        a.count = n
        a.ids = np.arange(start, start + n)
        if a.children:
            nu = balanced(n, a.children)
            for k, b in zip(nu, a.children):
                visit(k, b, start)
                start += k

    k = 0
    for n, a in zip(balanced(count, roots), roots):
        visit(n, a, k)
        k += n


def orient(r):
    return np.cross(r.u - r.centroid, r.w - r.centroid).sum(0)


def advance(a, b):
    # map arclength on child b back to parent a. Both loops may use either winding.
    if a.closed and b.closed:
        ac = a.cloud - a.centroid
        bc = b.cloud - b.centroid
        dr = 1 if np.sum(orient(a) * orient(b)) >= 0 else -1
        if dr == -1:
            bc = bc[::-1]
        corr = np.fft.irfft(
            (np.fft.rfft(ac, axis=0) * np.conj(np.fft.rfft(bc, axis=0))).sum(1)
        )
        j = int(corr.argmax())
        L = len(corr)
        lo = corr[(j - 1) % L]
        hi = corr[(j + 1) % L]
        shift = j + 0.5 * (hi - lo) / max(1.0e-10, 2 * corr[j] - hi - lo)
        return (b.phase * dr + shift / L) % 1
    if not a.closed and not b.closed:
        d1 = distance(a.cloud - b.cloud).sum()
        d2 = distance(a.cloud - b.cloud[::-1]).sum()
        if (
            max(distance(a.u[0] - b.u[0]), distance(a.w[-1] - b.w[-1]))
            <= max(a.length, b.length) * 0.26
            or d1 < 0.6 * d2
        ):
            return b.phase if d1 <= d2 else 1.0 - b.phase
    return None


def realize(a, points, normals, phase_seen, relax=1.0):
    n = a.count
    ids = a.ids
    if n <= 0:
        return
    children = [b for b in a.children if b.count > 0]
    grid = (0.5 + np.arange(n)) / n
    if len(children) == 0:
        phase = grid
    else:
        phase = None
        if len(children) == 1:
            b = children[0]
            if max(b.length / a.length, a.length / b.length) < 1.65 or b.length < 6:
                phase = advance(a, b)
        if phase is None:
            # topology change. Transfer based on local surface points and normals.
            N = min(2304, max(64, int(a.length / 0.22)))
            q = (np.arange(N) + 0.5) / N
            p, _, nr = a.sample(q * a.length)
            weight = min(a.length / 48.0, 2.4)
            tree = cKDTree(np.hstack((p, weight * nr)))
            pos = points[ids, a.row + 1]
            nor = normals[ids, a.row + 1]
            _, nn = tree.query(np.hstack((pos, weight * nor)))
            phase = q[nn]
            # Monotone mass transfer without crushing an entire lock to a single point
            order = phase.argsort(kind="stable")
            target = grid
            if a.closed:
                target = target + np.mean(phase[order] - target)
            phase[order] += np.clip(target - phase[order], -0.27, 0.27) * relax
            phase = phase % 1 if a.closed else np.clip(phase, 0, 1)
        elif len(children) == 1 and n > 3:
            order = phase.argsort()
            adj = grid + np.mean(phase[order] - grid) if a.closed else grid
            phase[order] += (adj - phase[order]) * 0.09
            if a.closed:
                phase %= 1.0
    a.phase = phase
    v, uv, nr = a.sample(phase * a.length)
    points[ids, a.row] = v
    normals[ids, a.row] = nr
    phase_seen[ids, a.row] = uv


def reparam(points, L, steps=None):
    # exact arc length evaluation
    step = distance(np.diff(points, axis=1))
    ar = np.cumsum(np.pad(step, ((0, 0), (1, 0))), axis=1)
    total = ar[:, -1]
    frac = ar / np.maximum(total[:, None], 0.00001)
    i = np.arange(len(points))[:, None]
    if steps is None:
        steps = np.linspace(0, 1, L)[None, :] + i * 0
    j = np.clip(
        np.searchsorted((frac + i * 2.0).ravel(), steps + i * 2.0)
        - i * frac.shape[1]
        - 1,
        0,
        frac.shape[1] - 2,
    )
    t = ((steps - frac[i, j]) / np.maximum(frac[i, j + 1] - frac[i, j], 1.0e-7))[
        ..., None
    ]

    def evaluate(a):
        return a[i, j] + t * (a[i, j + 1] - a[i, j])

    return evaluate, total


def trace(p, f, uv, flow, count, length, slices=49, relax=0.8, blur=1.25, span=None):
    """Return centre lines, surface normals, root UV and per-section counts for one lock."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    if (
        p.ndim != 2
        or p.shape[1] != 3
        or uv.shape != (len(p), 2)
        or flow.shape != (len(p),)
    ):
        raise ValueError("需要 p_mm[N,3]、uv[N,2] 和 flow[N]")
    if (
        f.ndim != 2
        or f.shape[1] != 3
        or not len(f)
        or f.dtype.kind not in "iu"
        or f.min() < 0
        or f.max() >= len(p)
    ):
        raise ValueError("f 必须为有效的三角面整数索引")
    if not all(np.isfinite(t).all() for t in (p, uv, flow)) or np.ptp(flow) < 1e-7:
        raise ValueError("根尖方向为空或包含无效数值")
    surf = Surface(p, f, uv, flow)
    adj = coo_matrix(
        (np.ones(len(surf.edges)), surf.edges.T), shape=(len(surf.jt),) * 2
    )
    if connected_components(adj, directed=False, return_labels=False) != 1:
        raise ValueError("每个输入只放一束连通网格。分开不相连的发片，移除孤立顶点。")
    if span is None:
        samples = np.linspace(surf.slo, surf.shi, slices + 2)[1:-1]
    else:
        start, stop = span
        if not surf.slo < start < stop < surf.shi:
            raise ValueError("span 需要落在根尖权重的开区间内")
        samples = np.linspace(start, stop, slices)
    levels = [surf.section(j) for j in samples]
    if not all(levels):
        raise ValueError("存在空截面，检查网格和根尖权重")
    connect(levels)
    assign(levels[0], count)
    if any(not r.count for level in levels for r in level):
        raise ValueError("有分支未分到母线。增加 count，或把极细分支分开处理。")
    raw = np.full((count, slices, 3), np.nan)
    normals = np.zeros_like(raw)
    tex = np.zeros((count, slices, 2))
    for rr in levels[::-1]:
        for ring in rr:
            realize(ring, raw, normals, tex, relax)
    tips = np.isfinite(raw[:, :, 0]).sum(1)
    good = tips > max(4, int(0.15 * slices))
    if not good.any():
        raise ValueError("所有分支都过早中断，检查 flow 是否沿束增长或分开处理短发")
    rows = np.flatnonzero(good)[:, None]
    cols = np.minimum(np.arange(slices)[None, :], tips[good, None] - 1)
    raw = raw[rows, cols]
    normals = normals[rows, cols]
    xyz = gaussian_filter1d(raw, blur, axis=1, mode="nearest")
    xyz[:, 0] = raw[:, 0]
    xyz[:, -1] = raw[:, -1]
    normals = unit(gaussian_filter1d(normals, blur + 0.42, axis=1, mode="nearest"))
    fn, total = reparam(xyz, length)
    if np.any(total < 0.01) or not np.isfinite(total).all():
        raise ValueError("母线长度无效")
    return fn(xyz), unit(fn(normals)), tex[good, 0], [len(level) for level in levels]
