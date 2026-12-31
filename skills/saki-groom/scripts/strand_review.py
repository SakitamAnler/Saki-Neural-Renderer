"""Audit the serialized curves, then expose a bounded selection in a standalone viewer."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import numpy as np


def pairs(folder, info):
    """Never infer curve order from scene names or nearest neighbours."""
    path = folder / "groom.payload"
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != info["payload_sha256"]:
            raise ValueError("发束数据和检查记录来自不同版本")
    raw = np.memmap(path, dtype="u1", mode="r")
    if len(raw) < 8 or struct.unpack_from("<ii", raw) != (
        20261229,
        2 * len(info["zones"]),
    ):
        raise ValueError("文件头与分组不符")
    offset = 8
    result = []
    for index, row in enumerate(info["zones"]):
        group = []
        for kind, name in enumerate(("strands", "guides")):
            n, k = row[name], row["samples"]
            if (
                row["group"] != index
                or offset + 16 > len(raw)
                or struct.unpack_from("<4i", raw, offset) != (index, kind, n, k)
            ):
                raise ValueError("分组、点数或导向线顺序有误")
            offset += 16
            block = n * (7 * k + 2) * 4
            if offset + block > len(raw):
                raise ValueError("发束数据截断")
            group.append(np.ndarray((n, k, 3), dtype="<f4", buffer=raw, offset=offset))
            offset += block
        result.append(group)
    if offset != len(raw):
        raise ValueError("末尾有未声明的发束")
    return result


def compare_points(a, b):
    peak = np.zeros(len(a), dtype="f4")
    drift = 0.0
    for start in range(0, len(a), 2048):
        step = slice(start, start + 2048)
        d = np.linalg.norm(a[step] - b[step], axis=-1) * 10.0
        peak[step] = np.max(d, axis=-1)
        drift = max(drift, float(d[:, 0].max()))
    return {
        "changed": int((peak > 0).sum()),
        "root_delta_mm": round(drift, 7),
        "peak_mm": round(float(peak.max()), 6),
        "index": int(peak.argmax()),
    }, peak


def prepare(folder, current, baseline=None):
    groups = pairs(folder, current)
    old = None
    if baseline:
        info = json.loads(
            (baseline / "inspection.json").read_text(encoding="utf-8-sig")
        )
        if info.get("schema") != "saki.groom-counts/1" or len(info["zones"]) != len(
            groups
        ):
            raise ValueError("参照版本缺少相同的发束分组")
        for row, prev in zip(current["zones"], info["zones"], strict=True):
            if not prev.get("baseline_sha256") or any(
                row[k] != prev.get(k)
                for k in ("name", "samples", "guides", "strands", "baseline_sha256")
            ):
                raise ValueError(
                    "母线、密度或随机种子不同。请用同一份未返修输入重做参照，避免错配。"
                )
        old = pairs(baseline, info)
    result = []
    for i, g in enumerate(groups):
        row = current["zones"][i]
        summary = {}
        sets = []
        for j, kind in enumerate(("strands", "guides")):
            curves = g[j]
            # Bound HTML size, retain the curve with the largest observed displacement.
            count = min(
                len(curves),
                max(6, int((20800 if not j else 5200) / len(groups) / curves.shape[1])),
            )
            ids = np.linspace(0, len(curves) - 1, count, dtype=int)
            if old:
                change, peak = compare_points(curves, old[i][j])
                if change["root_delta_mm"] > 0.001:
                    raise ValueError(
                        f"{row['name']} 根部移动超过 0.001 mm，请检查锁点与版本"
                    )
                summary[kind] = change
                moved = np.where(peak > 0)[0]
                if len(moved) and count > 1:
                    keep = moved[
                        np.argsort(-peak[moved], kind="stable")[: max(1, count // 4)]
                    ]
                    ids = np.unique(np.r_[ids, keep])

            def positions(arr, ids=ids):
                return (arr[ids].astype(float) * 10).round(5).tolist()

            sets.append(
                {
                    "after": positions(curves),
                    "before": positions(old[i][j]) if old else None,
                    "ids": ids.tolist(),
                }
            )
        if old:
            row["comparison"] = summary
        result.append(
            {
                "name": row["name"],
                "sets": sets,
                "info": summary,
                "tested": row["remaining_hits"] is not None,
                "n": row["strands"],
                "g": row["guides"],
            }
        )
    template = Path(__file__).with_name("strands.html").read_text(encoding="utf-8")
    data = json.dumps(
        result, ensure_ascii=True, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")
    with (folder / "index.html").open("x", encoding="utf-8") as dest:
        dest.write(template.replace("__STRANDS__", data))
    if old:
        current["compared_with"] = info["payload_sha256"]
