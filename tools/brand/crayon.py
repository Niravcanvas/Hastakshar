#!/usr/bin/env python3
"""Draw the crayon-style brand art as plain SVG paths. Deterministic, stdlib only."""

from __future__ import annotations

import math
import random
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "apps/web/public/illustrations"
BRAND = ROOT / "apps/web/public/brand"

INK = "#423F3B"
# name: (soft fill, solid stroke)
C = {
    "indigo": ("#A9B4FA", "#524CE3"),
    "lac": ("#CDB0F0", "#9554D2"),
    "rose": ("#F5A9C8", "#D24E91"),
    "turmeric": ("#F4D683", "#E8B616"),
    "neem": ("#8FD8D7", "#009A9A"),
    "stone": ("#E4E3E0", "#77746F"),
}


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


def rect(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]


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

    def stroke(self, pts, color=INK, w=4.0):
        """One shape outline as three uneven crayon passes."""
        self.add(color, w, 0.82, self.path(self.wobble(pts, 0.9)))
        self.add(color, round(w * 0.55, 1), 0.55, self.path(self.wobble(pts, 1.8, 14)))
        self.add(color, 1.2, 0.5, self.path(self.wobble(pts, 2.6, 17)))
        for x, y in resample(pts, 15):
            if self.rng.random() < 0.5:
                x += self.rng.uniform(-w, w)
                y += self.rng.uniform(-w, w)
                self.add(color, 1.4, 0.45, f"M{fmt(x)} {fmt(y)}h1")

    def fill(self, poly, color, angle=-35, gap=6.0, w=6.0, opacity=0.6):
        """Pastel hatching that strays slightly past the outline."""
        a = math.radians(angle)
        ca, sa = math.cos(a), math.sin(a)
        rot = [(x * ca + y * sa, -x * sa + y * ca) for x, y in poly]
        y = min(p[1] for p in rot) + gap / 2
        top = max(p[1] for p in rot)
        flip = False
        while y < top:
            xs = sorted(
                x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                for (x1, y1), (x2, y2) in zip(rot, rot[1:] + rot[:1])
                if (y1 <= y < y2) or (y2 <= y < y1)
            )
            for left, right in zip(xs[::2], xs[1::2]):
                left += self.rng.uniform(-3, 4)
                right += self.rng.uniform(-4, 3)
                if right - left < 2:
                    continue
                ends = [(left, y + self.rng.uniform(-2, 2)), (right, y + self.rng.uniform(-2, 2))]
                if flip:
                    ends.reverse()
                flip = not flip
                back = [(px * ca - py * sa, px * sa + py * ca) for px, py in ends]
                self.add(color, w, opacity, self.path(self.wobble(back, 0.8, 24)))
            y += gap * self.rng.uniform(0.85, 1.15)

    def shape(self, poly, thread, outline=INK, w=4.0, **kw):
        self.fill(poly, C[thread][0], **kw)
        self.stroke(poly, outline, w)

    def line(self, *pts, color=INK, w=4.0):
        self.stroke(list(pts), color, w)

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


def S(name):
    return C[name][1]


# ---- illustrations --------------------------------------------------------

def loom(a):
    a.line((80, 50), (80, 255), w=7)
    a.line((320, 50), (320, 255), w=7)
    a.line((62, 62), (338, 62), w=7)
    a.line((62, 238), (338, 238), w=7)
    a.shape(rect(105, 160, 190, 70), "indigo", S("indigo"))
    a.shape(rect(105, 135, 190, 25), "turmeric", S("turmeric"))
    for i, x in enumerate(range(112, 296, 18)):
        a.line((x, 66), (x, 134), color=S(["lac", "rose", "neem"][i % 3]), w=2.5)
    a.shape(ellipse(210, 120, 48, 10), "rose", w=3)


def thread_spools(a):
    for x, y, t in [(75, 95, "rose"), (165, 120, "indigo"), (255, 85, "turmeric")]:
        a.shape(rect(x, y + 14, 70, 108), t, S(t), angle=4, gap=5)
        a.shape(ellipse(x + 35, y + 10, 46, 13), "stone")
        a.shape(ellipse(x + 35, y + 128, 46, 13), "stone")
        for k in range(4):
            a.line((x + 4, y + 40 + k * 20), (x + 66, y + 34 + k * 20), color=S(t), w=2)
    a.stroke(curve((325, 150), (390, 190), (290, 270), (370, 265)), S("turmeric"), 3)


def _hand(a, flip):
    """Arm, palm and four fingers reaching down onto the cloth."""
    def m(pts):
        return [(400 - x, y) if flip else (x, y) for x, y in pts]
    sleeve = [(8, 70), (48, 45), (92, 98), (60, 128), (8, 70)]
    a.shape(m(sleeve), "indigo" if not flip else "neem", S("indigo" if not flip else "neem"))
    palm = ([(60, 128), (92, 98), (128, 108), (146, 128)]
            + [(150, 176), (141, 182), (133, 176), (130, 142)]
            + [(128, 184), (118, 188), (112, 182), (111, 146)]
            + [(106, 180), (96, 182), (91, 175), (93, 144)]
            + [(84, 164), (74, 164), (70, 156), (60, 128)])
    a.shape(m(palm), "rose")


def hands_weaving(a):
    a.shape(rect(55, 185, 290, 85), "turmeric", S("turmeric"), angle=40)
    for x in range(70, 340, 18):
        a.line((x, 130), (x, 185), color=S("lac"), w=2.5)
    for y in (205, 228, 250):
        a.line((60, y), (340, y), color=S("rose"), w=3)
    _hand(a, False)
    _hand(a, True)


def folded_cloth(a):
    for i, t in enumerate(["indigo", "turmeric", "rose", "neem"]):
        y = 205 - i * 40
        top = [(80 + i * 8, y), (310 - i * 6, y - 8), (325 - i * 6, y + 12),
               (318 - i * 6, y + 34), (88 + i * 8, y + 40), (74 + i * 8, y + 20)]
        a.shape(top + top[:1], t, S(t), angle=-8 + i * 5)
        a.line((88 + i * 8, y + 18), (318 - i * 6, y + 10), color=S(t), w=2)
    for x in range(95, 305, 14):
        a.line((x, 246), (x - 2, 262), color=S("indigo"), w=2)


def dye_pots(a):
    for cx, cy, t, k in [(105, 185, "indigo", 1.0), (210, 195, "rose", 0.85), (305, 188, "turmeric", 0.95)]:
        body = [(cx - 42 * k, cy - 55 * k), (cx + 42 * k, cy - 55 * k), (cx + 55 * k, cy - 15 * k),
                (cx + 42 * k, cy + 48 * k), (cx - 42 * k, cy + 48 * k), (cx - 55 * k, cy - 15 * k)]
        a.shape(body + body[:1], "stone")
        a.shape(ellipse(cx, cy - 55 * k, 42 * k, 12 * k), t, S(t), gap=4)
        a.stroke(curve((cx + 20, cy - 55 * k), (cx + 34, cy - 40), (cx + 26, cy - 20), (cx + 30, cy - 5)), S(t), 5)
    a.line((150, 60), (120, 130), w=6)
    a.stroke(curve((152, 62), (200, 40), (190, 110), (225, 105)), S("indigo"), 5)
    a.line((40, 250), (365, 248), w=3)


def oil_lamp(a):
    bowl = curve((100, 175), (125, 255), (265, 255), (290, 175))
    bowl += [(335, 160), (290, 175)] + curve((290, 175), (240, 195), (150, 195), (100, 175))
    a.shape(bowl, "turmeric")
    flame = curve((312, 158), (270, 120), (310, 105), (318, 55)) + curve((318, 55), (335, 100), (360, 130), (312, 158))
    a.shape(flame, "rose", S("rose"), gap=4)
    a.shape(ellipse(315, 135, 9, 17), "turmeric", S("turmeric"), gap=3)
    for ang in range(200, 341, 28):
        r = math.radians(ang)
        a.line((318 + 55 * math.cos(r), 105 + 55 * math.sin(r)),
               (318 + 74 * math.cos(r), 105 + 74 * math.sin(r)), color=S("turmeric"), w=3)
    a.shape(rect(160, 232, 70, 18), "lac")


def village(a):
    a.shape(ellipse(330, 60, 30, 30), "turmeric", S("turmeric"))
    for x, y, w, t in [(45, 150, 100, "rose"), (165, 125, 120, "indigo"), (300, 165, 70, "neem")]:
        h = 235 - y
        a.shape(rect(x, y, w, h), "stone")
        roof = [(x - 14, y), (x + w / 2, y - 52), (x + w + 14, y), (x - 14, y)]
        a.shape(roof, t, S(t))
        a.shape(rect(x + w / 2 - 14, 235 - 46, 28, 46), t, S(t), gap=4)
    a.stroke(curve((10, 240), (100, 225), (260, 255), (390, 235)), S("neem"), 5)


def phone_speaking(a):
    a.shape(rect(105, 55, 110, 200), "indigo", angle=60, opacity=0.35)
    a.line((140, 72), (180, 72), w=5)
    a.shape(ellipse(160, 225, 13, 13), "rose")
    for i, h in enumerate([34, 52, 70, 52, 34]):
        t = ["indigo", "lac", "rose", "turmeric", "neem"][i]
        a.line((132 + i * 14, 150 - h / 2), (132 + i * 14, 150 + h / 2), color=S(t), w=8)
    bubble = ellipse(295, 100, 70, 45)
    a.shape(bubble, "turmeric")
    a.line((250, 135), (228, 165), (275, 143))
    for x in (265, 295, 325):
        a.line((x, 100), (x + 2, 101), w=9)


def qr_tag(a):
    tag = [(110, 90), (195, 40), (290, 90), (290, 260), (110, 260), (110, 90)]
    a.shape(tag, "turmeric", angle=25, opacity=0.4)
    a.stroke(ellipse(195, 78, 11, 11), INK, 4)
    a.stroke(curve((195, 68), (190, 20), (260, 10), (330, 55)), S("rose"), 4)
    for x, y in [(140, 120), (218, 120), (140, 195)]:
        a.stroke(rect(x, y, 42, 42), INK, 5)
        a.shape(rect(x + 13, y + 13, 16, 16), "indigo", w=3, gap=3)
    for x, y in [(200, 128), (200, 185), (225, 195), (250, 205), (215, 225), (245, 232), (200, 232), (255, 180)]:
        a.shape(rect(x, y, 9, 9), "indigo", w=3, gap=3)


def seal_signature(a):
    pts = []
    for i in range(33):
        r = 82 if i % 2 else 68
        t = math.tau * i / 32
        pts.append((200 + r * math.cos(t), 125 + r * math.sin(t)))
    a.shape(pts, "lac", S("lac"))
    a.shape(ellipse(200, 125, 45, 45), "stone")
    a.line((178, 127), (194, 143), (224, 108), color=INK, w=8)
    for pts2, t in [([(170, 195), (140, 275), (170, 258), (192, 280), (205, 205)], "rose"),
                    ([(230, 195), (262, 275), (232, 258), (210, 280), (196, 205)], "indigo")]:
        a.shape(pts2 + pts2[:1], t, S(t))


def camera_saree(a):
    a.line((20, 45), (185, 45), w=7)
    saree = ([(40, 48), (165, 48)] + curve((165, 48), (150, 130), (185, 190), (170, 262))
             + [(35, 262)] + curve((35, 262), (55, 190), (25, 120), (40, 48)))
    a.shape(saree, "rose", S("rose"))
    for x in (68, 100, 132):
        a.stroke(curve((x, 52), (x - 12, 120), (x + 14, 180), (x, 232)), S("rose"), 2.5)
    a.shape([(36, 232), (172, 232), (170, 262), (35, 262), (36, 232)], "turmeric", S("turmeric"), gap=4)
    for x in range(48, 170, 17):
        a.line((x, 266), (x, 282), color=S("turmeric"), w=3)
    a.shape(rect(190, 135, 190, 125), "stone")
    a.shape(rect(232, 112, 58, 23), "indigo")
    a.shape(ellipse(284, 198, 48, 48), "indigo", gap=5)
    a.shape(ellipse(284, 198, 25, 25), "neem", gap=4)
    a.shape(ellipse(354, 157, 10, 10), "turmeric", gap=3)


def price_tag(a):
    tag = [(60, 150), (150, 70), (335, 70), (335, 230), (150, 230), (60, 150)]
    a.shape(tag, "neem", S("neem"))
    a.stroke(ellipse(115, 150, 14, 14), INK, 4)
    a.stroke(curve((101, 150), (40, 140), (20, 60), (110, 35)), S("lac"), 4)
    a.line((200, 110), (275, 110), w=7)
    a.line((200, 135), (275, 135), w=7)
    a.stroke(curve((215, 110), (265, 108), (260, 165), (205, 160)), INK, 7)
    a.line((205, 160), (260, 205), w=7)


def parcel(a):
    front = rect(85, 130, 160, 125)
    side = [(245, 130), (320, 95), (320, 215), (245, 255), (245, 130)]
    top = [(85, 130), (160, 95), (320, 95), (245, 130), (85, 130)]
    a.shape(front, "turmeric")
    a.shape(side, "turmeric", angle=50, gap=4)
    a.shape(top, "turmeric", angle=10, opacity=0.4)
    a.line((165, 130), (165, 255), color=S("rose"), w=9)
    a.line((165, 130), (240, 95), color=S("rose"), w=9)
    a.stroke(ellipse(180, 82, 30, 16), S("rose"), 5)
    a.stroke(ellipse(228, 80, 28, 15), S("rose"), 5)


def empty_basket(a):
    body = [(90, 140), (310, 140), (275, 255), (125, 255), (90, 140)]
    a.shape(body, "turmeric", opacity=0.45)
    a.shape(ellipse(200, 140, 112, 24), "stone")
    for y in (170, 200, 230):
        inset = (y - 140) * 0.3
        a.stroke(curve((90 + inset, y), (150, y + 14), (250, y + 14), (310 - inset, y)), S("turmeric"), 4)
    for x in range(120, 300, 32):
        a.line((x, 163), (200 + (x - 200) * 0.75, 252), color=S("turmeric"), w=3)
    a.stroke(ellipse(200, 140, 100, 95, 180, 360), INK, 6)


def microphone(a):
    capsule = ellipse(200, 90, 42, 42, 180, 360) + ellipse(200, 150, 42, 42, 0, 180) + [(158, 90)]
    a.shape(capsule, "rose", S("rose"), gap=5)
    for y in (95, 117, 139):
        a.line((172, y), (228, y), color=INK, w=3)
    a.stroke(ellipse(200, 150, 70, 62, 0, 180), INK, 6)
    a.line((200, 213), (200, 252), w=6)
    a.line((158, 256), (244, 254), w=7)
    for k, t in enumerate(["lac", "indigo"]):
        r = 100 + k * 32
        a.stroke(ellipse(200, 120, r, r * 0.8, -28, 28), S(t), 4)
        a.stroke(ellipse(200, 120, r, r * 0.8, 152, 208), S(t), 4)


def haggling_handshake(a):
    left = [(25, 110), (90, 95), (165, 130), (215, 128), (245, 150), (232, 165), (195, 150),
            (232, 182), (215, 195), (175, 170), (130, 205), (80, 185), (25, 200), (25, 110)]
    right = [(375, 105), (305, 95), (240, 118), (180, 125), (150, 155), (170, 172), (200, 150),
             (230, 185), (255, 205), (300, 180), (375, 195), (375, 105)]
    a.shape(right, "lac")
    a.shape(left, "rose")
    a.shape(rect(18, 100, 42, 108), "indigo", S("indigo"))
    a.shape(rect(342, 96, 42, 108), "neem", S("neem"))
    for x in (178, 195, 212):
        a.line((x, 172), (x + 18, 196), w=4)
    for p, q in [((200, 75), (200, 45)), ((165, 82), (148, 58)), ((235, 82), (252, 58))]:
        a.line(p, q, color=S("turmeric"), w=5)


def sun_over_field(a):
    a.shape(ellipse(200, 125, 52, 52), "turmeric", S("turmeric"), gap=5)
    for ang in range(180, 361, 30):
        r = math.radians(ang)
        a.line((200 + 68 * math.cos(r), 125 + 68 * math.sin(r)),
               (200 + 95 * math.cos(r), 125 + 95 * math.sin(r)), color=S("turmeric"), w=5)
    hill = curve((20, 195), (100, 140), (220, 215), (380, 165)) + [(380, 268), (20, 268), (20, 195)]
    a.shape(hill, "neem", S("neem"), angle=20)
    for x in range(60, 360, 55):
        a.line((x, 265), (200 + (x - 200) * 0.45, 205), color=S("neem"), w=3)


def needle_and_thread(a):
    a.line((95, 245), (292, 62), w=8)
    a.stroke(ellipse(282, 71, 20, 8, 0, 360), INK, 4)
    a.stroke(curve((282, 70), (380, 20), (380, 190), (260, 170))
             + curve((260, 170), (140, 150), (230, 290), (355, 250)), S("rose"), 5)
    cloth = [(30, 205), (165, 170), (190, 260), (55, 280), (30, 205)]
    a.shape(cloth, "indigo", S("indigo"), opacity=0.45)
    for k in range(4):
        a.line((62 + k * 28, 232 - k * 7), (74 + k * 28, 229 - k * 7), color=S("rose"), w=5)


def shopfront(a):
    a.shape(rect(75, 110, 250, 150), "stone")
    for i in range(5):
        x = 62 + i * 55.2
        t = ["rose", "turmeric"][i % 2]
        awn = [(x, 70), (x + 55, 70), (x + 55, 118)] + ellipse(x + 27.6, 118, 27.6, 17, 0, 180) + [(x, 70)]
        a.shape(awn, t, S(t))
    a.shape(rect(105, 165, 75, 95), "indigo")
    a.shape(rect(205, 165, 92, 60), "neem")
    a.line((251, 165), (251, 225), w=3)
    a.line((40, 262), (362, 262), w=4)


def lost_thread(a):
    a.shape(ellipse(105, 190, 58, 58), "lac", S("lac"))
    for ang in range(0, 180, 30):
        a.stroke(ellipse(105, 190, 56, 22 + ang / 6, ang, ang + 200), S("lac"), 3)
    a.stroke(
        curve((150, 225), (220, 300), (300, 215), (235, 170))
        + curve((235, 170), (180, 130), (250, 70), (285, 130))
        + curve((285, 130), (310, 180), (330, 190), (372, 120)),
        S("lac"), 4,
    )
    a.stroke(curve((178, 62), (180, 25), (235, 28), (228, 60)) + curve((228, 60), (222, 78), (206, 74), (206, 98)), INK, 7)
    a.line((206, 118), (207, 120), w=10)


ILLUSTRATIONS = [
    loom, thread_spools, hands_weaving, folded_cloth, dye_pots, oil_lamp, village,
    phone_speaking, qr_tag, seal_signature, camera_saree, price_tag, parcel, empty_basket,
    microphone, haggling_handshake, sun_over_field, needle_and_thread, shopfront, lost_thread,
]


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
    ART.mkdir(parents=True, exist_ok=True)
    BRAND.mkdir(parents=True, exist_ok=True)
    for draw in ILLUSTRATIONS:
        name = draw.__name__.replace("_", "-")
        art = Art(name)
        draw(art)
        (ART / f"{name}.svg").write_text(art.svg())
    (BRAND / "wordmark-crayon.svg").write_text(wordmark("ink", ["#100F0D"]))
    threads = [S(t) for t in ("indigo", "lac", "rose", "turmeric", "neem")]
    (BRAND / "wordmark-crayon-threads.svg").write_text(wordmark("threads", threads))
    for f in sorted(ART.glob("*.svg")) + sorted(BRAND.glob("wordmark-crayon*.svg")):
        print(f"{f.stat().st_size / 1024:6.1f} KB  {f.name}")


if __name__ == "__main__":
    main()
