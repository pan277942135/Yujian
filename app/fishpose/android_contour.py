"""Diagnostic port of FishContourGeometry (Moore, RDP, cyclic Bézier)."""

import hashlib

import numpy as np

DIRS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))


def trace(a):
    h, w = a.shape
    y, x = divmod(int(a.argmax()), w)
    back = 6
    first = None
    seen = set()
    pts = []
    for _ in range(max(16, 2 * w * h)):
        for k in range(1, 9):
            d = (back + k) % 8
            dx, dy = DIRS[d]
            u, v = x + dx, y + dy
            if 0 <= u < w and 0 <= v < h and a[v, u]:
                break
        else:
            return pts + [(x, y)], "ISOLATED_PIXEL" if not pts else "NO_NEIGHBOR"
        edge = ((y * w + x) << 3) | d
        if edge in seen:
            if edge == first and len(pts) >= 3:
                return pts, "RETURNED_TO_START"
            return pts if edge == first else pts + [(x, y)], "REPEATED_STATE"
        if not pts:
            first = edge
        seen.add(edge)
        pts.append((x, y))
        x, y, back = u, v, (d + 4) % 8
    return pts, "MAX_STEPS"


def _smooth(p, n):
    if len(p) >= 4:
        for _ in range(n):
            p = 0.2 * np.roll(p, 1, 0) + 0.6 * p + 0.2 * np.roll(p, -1, 0)
    return p


def trusted(pts, w, h):
    p = _smooth(np.asarray(pts, np.float32), 3)
    keep = {0, len(p) - 1}
    stack = [(0, len(p) - 1)]
    while stack:
        i, j = stack.pop()
        if j - i <= 1:
            continue
        delta = p[j] - p[i]
        length = np.hypot(*delta)
        v = p[i + 1 : j]
        proj = p[i]
        if length:
            t = np.sum((v - p[i]) * delta, axis=1) / (length * length)
            proj = p[i] + t[:, None] * delta
        distance = np.hypot(*(v - proj).T)
        k = int(distance.argmax())
        if distance[k] > np.float32(2.2):
            pivot = i + k + 1
            keep.add(pivot)
            stack.extend([(i, pivot), (pivot, j)])
    if len(keep) < 3:
        return None
    p = _smooth(p[sorted(keep)], 2)
    q = np.roll(p, -1, 0)
    dims = np.array([w, h], np.float32)
    segments = np.column_stack(
        [
            np.clip(v / dims, 0, 1)
            for v in (
                p,
                q,
                p + (q - np.roll(p, 1, 0)) / 6,
                q - (np.roll(p, -2, 0) - p) / 6,
            )
        ]
    )
    if not np.isfinite(segments).all():
        return None
    data = ";".join(
        ",".join(format(int(x), "x") for x in row)
        + f":{i == 0}:{i == len(p) - 1}".lower()
        for i, row in enumerate(segments.view(np.uint32))
    )
    return {
        "contourContentSha256": hashlib.sha256(data.encode()).hexdigest(),
        "segmentCount": len(p),
        "contourAlgorithmVersion": "FISH_CONTOUR_MOORE_LCC_v1",
    }
