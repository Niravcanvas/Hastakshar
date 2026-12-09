#!/usr/bin/env python3
"""Draw the crayon wordmark as plain SVG paths. Deterministic, stdlib only."""

from __future__ import annotations

import math
import random
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "apps/web/public/brand"

THREADS = ["#524CE3", "#9554D2", "#D24E91", "#E8B616", "#009A9A"]


def fmt(v: float) -> str:
    return str(int(round(v)))


def resample(pts, step):
    out = [pts[0]]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x2 - x1, y2 - y1) / step))
        out += [(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(1, n + 1)]
    return out


def ellipse(cx, cy, rx, ry, a0=0, a1=360, n=36):
    return [
        (cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
         cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
        for i in range(n + 1)
    ]


def curve(p0, p1, p2, p3, n=20):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append(tuple(
            u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d
            for a, b, c, d in zip(p0, p1, p2, p3)
        ))
    return out


class Art:
    def __init__(self, name):
        self.rng = random.Random(zlib.crc32(name.encode()))
        self.layers: dict[tuple, list[str]] = {}

    def add(self, color, width, opacity, d):
        self.layers.setdefault((color, width, opacity), []).append(d)

    def wobble(self, pts, amp, step=11):
        r = self.rng
        pts = resample(pts, step)
        dx = dy = 0.0
        out = []
        for x, y in pts:
            dx = dx * 0.55 + r.uniform(-amp, amp)
            dy = dy * 0.55 + r.uniform(-amp, amp)
            out.append((x + dx, y + dy))
        return out

    def path(self, pts):
        return "M" + "L".join(f"{fmt(x)} {fmt(y)}" for x, y in pts)

    def stroke(self, pts, color, w):
        """One shape outline as three uneven crayon passes."""
        self.add(color, w, 0.82, self.path(self.wobble(pts, 0.9)))
        self.add(color, round(w * 0.55, 1), 0.55, self.path(self.wobble(pts, 1.8, 14)))
        self.add(color, 1.2, 0.5, self.path(self.wobble(pts, 2.6, 17)))
        for x, y in resample(pts, 15):
            if self.rng.random() < 0.5:
                x += self.rng.uniform(-w, w)
                y += self.rng.uniform(-w, w)
                self.add(color, 1.4, 0.45, f"M{fmt(x)} {fmt(y)}h1")

    def svg(self, w=400, h=300):
        body = "".join(
            f'<path d="{"".join(ds)}" fill="none" stroke="{c}" stroke-width="{sw}" '
            f'stroke-opacity="{op}" stroke-linecap="round" stroke-linejoin="round"/>'
            for (c, sw, op), ds in self.layers.items()
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}">{body}</svg>\n'
        )


# ---- wordmark -------------------------------------------------------------
# Letter skeletons on a 100-unit grid: ascender 12, x-height 42, baseline 92.

def _bowl(cx):
    return ellipse(cx, 67, 19, 25, 0, 360, 28)


LETTERS = {
    "h": (44, [[(5, 12), (5, 92)], [(5, 60)] + curve((5, 60), (14, 36), (44, 36), (42, 64)) + [(42, 92)]]),
    "a": (44, [_bowl(21), [(40, 44), (40, 86), (45, 92)]]),
    "s": (36, [curve((33, 48), (18, 36), (0, 46), (6, 57)) + curve((6, 57), (10, 66), (36, 66), (34, 79))
               + curve((34, 79), (32, 96), (10, 96), (2, 86))]),
    "t": (32, [[(12, 22), (12, 76)] + curve((12, 76), (12, 94), (22, 96), (31, 86)), [(1, 44), (29, 43)]]),
    "k": (38, [[(5, 12), (5, 92)], [(34, 43), (7, 70)], [(17, 62), (37, 92)]]),
    "r": (30, [[(5, 43), (5, 92)], [(5, 62)] + curve((5, 62), (10, 44), (20, 39), (30, 44))]),
}


def wordmark(name, colors):
    a = Art(name)
    x = 10
    for i, ch in enumerate("hastakshar"):
        width, strokes = LETTERS[ch]
        for s in strokes:
            a.stroke([(px + x, py + 4) for px, py in s], colors[i % len(colors)], 7.5)
        x += width + 13
    return a.svg(x, 110)


def main():
    BRAND.mkdir(parents=True, exist_ok=True)
    (BRAND / "wordmark-crayon.svg").write_text(wordmark("ink", ["#100F0D"]))
    (BRAND / "wordmark-crayon-threads.svg").write_text(wordmark("threads", THREADS))


if __name__ == "__main__":
    main()
