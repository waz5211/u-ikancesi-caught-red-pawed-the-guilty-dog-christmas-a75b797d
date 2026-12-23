#!/usr/bin/env python3
"""Caught Red-Pawed: a guilty dog beside a ruined Christmas dinner.

Pure standard library. Renders at 2x and box-downscales for anti-aliasing,
then writes a PNG with zlib/struct. No third-party packages.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
RW, RH = W * SS, H * SS
buf = bytearray(RW * RH * 3)

# palette
INK = (74, 42, 28)
CREAM = (255, 243, 214)
WALL_T = (250, 226, 182)
WALL_B = (238, 196, 143)
FLOOR_T = (166, 106, 62)
FLOOR_B = (122, 72, 40)
RED = (201, 48, 49)
DARKRED = (150, 30, 38)
GREEN = (38, 122, 74)
DGREEN = (24, 88, 54)
LGREEN = (72, 160, 96)
GOLD = (245, 184, 65)
BROWN = (176, 116, 64)
DBROWN = (122, 72, 38)
TAN = (232, 190, 132)
LTAN = (248, 222, 178)
WHITE = (255, 252, 246)
PINK = (244, 150, 150)
GREY = (128, 130, 140)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(x, y, color, a=255):
    if 0 <= x < RW and 0 <= y < RH:
        i = (y * RW + x) * 3
        if a >= 255:
            buf[i], buf[i + 1], buf[i + 2] = color
        elif a > 0:
            t = a / 255.0
            buf[i] = clamp(buf[i] * (1 - t) + color[0] * t)
            buf[i + 1] = clamp(buf[i + 1] * (1 - t) + color[1] * t)
            buf[i + 2] = clamp(buf[i + 2] * (1 - t) + color[2] * t)


def S(v):
    return v * SS


def rect(x, y, w, h, color, a=255):
    x0, y0, x1, y1 = int(S(x)), int(S(y)), int(S(x + w)), int(S(y + h))
    x0, x1 = max(0, x0), min(RW, x1)
    if x1 <= x0:
        return
    if a >= 255:
        row = bytes(color) * (x1 - x0)
        for yy in range(max(0, y0), min(RH, y1)):
            base = (yy * RW + x0) * 3
            buf[base:base + len(row)] = row
    else:
        for yy in range(max(0, y0), min(RH, y1)):
            for xx in range(x0, x1):
                blend(xx, yy, color, a)


def ellipse(cx, cy, rx, ry, color, a=255, rot=0.0):
    if rot == 0.0 and a >= 255:
        # fast path: one slice assignment per scan row
        y0, y1 = int(S(cy - ry)), int(S(cy + ry)) + 1
        for yy in range(max(0, y0), min(RH, y1)):
            py = (yy / SS - cy) / ry
            if abs(py) >= 1.0:
                continue
            half = rx * math.sqrt(1.0 - py * py)
            x0 = max(0, int(S(cx - half)))
            x1 = min(RW, int(S(cx + half)) + 1)
            if x1 > x0:
                base = (yy * RW + x0) * 3
                buf[base:base + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
        return
    cr, sr = math.cos(rot), math.sin(rot)
    R = max(rx, ry)
    x0, x1 = int(S(cx - R - 2)), int(S(cx + R + 2))
    y0, y1 = int(S(cy - R - 2)), int(S(cy + R + 2))
    for yy in range(max(0, y0), min(RH, y1)):
        py = yy / SS - cy
        for xx in range(max(0, x0), min(RW, x1)):
            px = xx / SS - cx
            u = px * cr + py * sr
            v = -px * sr + py * cr
            if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                blend(xx, yy, color, a)


def circle(cx, cy, r, color, a=255):
    ellipse(cx, cy, r, r, color, a)


def poly(points, color, a=255):
    ys = [p[1] for p in points]
    y0, y1 = int(S(min(ys))), int(S(max(ys)) + 1)
    n = len(points)
    for yy in range(max(0, y0), min(RH, y1)):
        py = yy / SS
        nodes = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= py < yy2) or (yy2 <= py < yy1):
                nodes.append(x1 + (py - yy1) / (yy2 - yy1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            x0 = max(0, int(S(nodes[i])))
            x1 = min(RW, int(S(nodes[i + 1])) + 1)
            if a >= 255 and x1 > x0:
                base = (yy * RW + x0) * 3
                buf[base:base + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
            else:
                for xx in range(x0, x1):
                    blend(xx, yy, color, a)


def line(x1, y1, x2, y2, w, color, a=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist * SS * 0.55))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, color, a)


def outline_poly(points, w, color=INK):
    for i in range(len(points)):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % len(points)]
        line(x1, y1, x2, y2, w, color)


def outline_ellipse(cx, cy, rx, ry, w, color=INK, rot=0.0, a0=0.0, a1=2 * math.pi):
    steps = max(24, int(max(rx, ry) * SS * 1.2))
    cr, sr = math.cos(rot), math.sin(rot)
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        u, v = rx * math.cos(t), ry * math.sin(t)
        p = (cx + u * cr - v * sr, cy + u * sr + v * cr)
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, color)
        prev = p


def blob(cx, cy, r, color, seed=1, a=255):
    pts = []
    for i in range(14):
        t = i / 14 * 2 * math.pi
        rr = r * (0.72 + 0.38 * abs(math.sin(seed * 3.1 + i * 2.7)))
        pts.append((cx + rr * math.cos(t) * 1.35, cy + rr * math.sin(t) * 0.55))
    poly(pts, color, a)


def star(cx, cy, r, color):
    pts = []
    for i in range(10):
        t = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(t), cy + rr * math.sin(t)))
    poly(pts, color)
    outline_poly(pts, 3, (160, 105, 20))


# 5x7 bitmap font (only glyphs we need)
FONT = {
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text(s, cx, cy, px, color):
    # proportional advance: narrow glyphs (I, ., !, space) take less room
    adv = {"I": 3.6, ".": 3.2, "!": 3.2, " ": 4.2}
    w = sum(adv.get(ch, 6.0) for ch in s) * px - px
    x = cx - w / 2
    y = cy - 3.5 * px
    for ch in s:
        glyph = FONT[ch]
        shift = (adv.get(ch, 6.0) - 5.0) / 2 * px
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    rect(x + shift + c * px, y + r * px, px + 0.6, px + 0.6, color)
        x += adv.get(ch, 6.0) * px


def gradient_bg():
    for yy in range(RH):
        t = yy / RH
        if t < 0.72:
            k = t / 0.72
            col = tuple(clamp(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * k) for i in range(3))
        else:
            k = (t - 0.72) / 0.28
            col = tuple(clamp(FLOOR_T[i] + (FLOOR_B[i] - FLOOR_T[i]) * k) for i in range(3))
        base = yy * RW * 3
        row = bytes(col) * RW
        buf[base:base + RW * 3] = row
    # floor boards
    for i, y in enumerate(range(760, 1024, 44)):
        line(0, y, 1024, y, 3, (96, 54, 30), 160)
    for x in range(-200, 1200, 170):
        line(x, 737, x - 90, 1024, 3, (96, 54, 30), 110)
    rect(0, 730, 1024, 10, (120, 74, 42))
    # wallpaper dots
    for yy in range(46, 720, 74):
        for xx in range(38 + (yy // 74 % 2) * 37, 1024, 74):
            circle(xx, yy, 5, (255, 240, 205), 90)


def garland():
    # swag of greenery + baubles across the top
    for swag in range(3):
        x0 = swag * 342
        prev = None
        for i in range(41):
            t = i / 40
            x = x0 + t * 342
            y = 6 + math.sin(t * math.pi) * 64
            if prev:
                line(prev[0], prev[1], x, y, 17, DGREEN)
                line(prev[0], prev[1] - 4, x, y - 4, 8, LGREEN)
            prev = (x, y)
        for i in range(1, 8):
            t = i / 8
            x = x0 + t * 342
            y = 16 + math.sin(t * math.pi) * 64
            col = [RED, GOLD, (80, 140, 220), PINK][(i + swag) % 4]
            circle(x, y + 8, 11, col)
            circle(x - 4, y + 4, 3.5, WHITE, 220)


def christmas_tree():
    cx = 148
    # trunk + pot
    rect(cx - 16, 640, 32, 70, DBROWN)
    poly([(cx - 52, 700), (cx + 52, 700), (cx + 40, 768), (cx - 40, 768)], RED)
    outline_poly([(cx - 52, 700), (cx + 52, 700), (cx + 40, 768), (cx - 40, 768)], 5)
    rect(cx - 58, 688, 116, 20, DARKRED)
    # layered foliage (one layer knocked askew)
    layers = [(150, 300, 250), (235, 380, 320), (330, 465, 385), (435, 560, 455), (545, 665, 520)]
    for idx, (top, bot, half) in enumerate(layers):
        shift = 16 if idx == 3 else 0  # the bumped layer
        pts = [(cx + shift, top)]
        steps = 7
        for i in range(steps + 1):  # right scalloped edge
            t = i / steps
            pts.append((cx + shift + half * 0.52 * t + (14 if i % 2 else -4), top + (bot - top) * t))
        for i in range(steps, -1, -1):
            t = i / steps
            pts.append((cx + shift - half * 0.52 * t - (14 if i % 2 else -4), top + (bot - top) * t))
        poly(pts, GREEN if idx % 2 == 0 else DGREEN)
        outline_poly(pts, 4, (18, 66, 40))
    # tinsel arcs
    for (y, half, col) in [(360, 105, GOLD), (455, 140, RED), (555, 175, GOLD), (640, 205, (90, 150, 230))]:
        prev = None
        for i in range(31):
            t = i / 30
            x = cx - half + 2 * half * t
            yy = y + math.sin(t * math.pi * 3) * 16
            if prev:
                line(prev[0], prev[1], x, yy, 6, col)
            prev = (x, yy)
    # baubles
    spots = [(120, 330), (185, 395), (95, 450), (210, 480), (140, 530), (60, 575),
             (245, 575), (110, 625), (205, 640), (160, 440), (80, 660), (270, 650)]
    for i, (x, y) in enumerate(spots):
        col = [RED, GOLD, (80, 140, 220), PINK][i % 4]
        circle(x, y, 14, col)
        outline_ellipse(x, y, 14, 14, 3, INK)
        circle(x - 5, y - 5, 4, WHITE, 230)
    star(cx, 128, 40, GOLD)
    # presents at base
    for (x, y, w, h, col) in [(28, 762, 92, 66, (80, 140, 220)), (128, 782, 78, 52, RED), (216, 766, 64, 58, GREEN)]:
        rect(x, y, w, h, col)
        rect(x + w / 2 - 7, y, 14, h, GOLD)
        rect(x, y + h / 2 - 6, w, 12, GOLD)
        outline_poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], 4)
        ellipse(x + w / 2 - 14, y - 6, 15, 9, GOLD, rot=-0.5)
        ellipse(x + w / 2 + 14, y - 6, 15, 9, GOLD, rot=0.5)


def cat_behind_tree():
    # the real culprit? peeking out, smug
    cx, cy = 332, 612
    # tail curling out from behind the tree
    prev = None
    for i in range(25):
        t = i / 24
        x = cx + 40 + math.sin(t * 2.4) * 36
        y = cy + 128 - t * 150
        if prev:
            line(prev[0], prev[1], x, y, 17, GREY)
        prev = (x, y)
    circle(prev[0], prev[1], 11, (90, 92, 104))
    # small sitting body so the head is not floating
    ellipse(cx, cy + 82, 44, 56, GREY)
    outline_ellipse(cx, cy + 82, 44, 56, 4.5)
    ellipse(cx, cy + 96, 26, 36, (196, 198, 206))
    for s in (-1, 1):
        ellipse(cx + s * 30, cy + 136, 22, 12, GREY)
        outline_ellipse(cx + s * 30, cy + 136, 22, 12, 3.5)
    # a drumstick bone the cat is pointedly NOT holding
    bone(cx + 66, cy + 132, 58, 0.35, 0.8)
    # ears + head
    poly([(cx - 38, cy - 26), (cx - 30, cy - 72), (cx - 4, cy - 44)], GREY)
    poly([(cx + 38, cy - 26), (cx + 30, cy - 72), (cx + 4, cy - 44)], GREY)
    poly([(cx - 31, cy - 38), (cx - 27, cy - 60), (cx - 13, cy - 44)], PINK)
    poly([(cx + 31, cy - 38), (cx + 27, cy - 60), (cx + 13, cy - 44)], PINK)
    ellipse(cx, cy, 46, 40, GREY)
    outline_ellipse(cx, cy, 46, 40, 4)
    # smug half-closed eyes, tiny grin
    line(cx - 30, cy - 6, cx - 10, cy - 2, 5, INK)
    line(cx + 10, cy - 2, cx + 30, cy - 6, 5, INK)
    circle(cx - 20, cy + 3, 4, INK)
    circle(cx + 20, cy + 3, 4, INK)
    poly([(cx - 6, cy + 10), (cx + 6, cy + 10), (cx, cy + 17)], PINK)
    outline_ellipse(cx - 9, cy + 16, 10, 7, 3.5, INK, a0=0.2, a1=2.6)
    outline_ellipse(cx + 9, cy + 16, 10, 7, 3.5, INK, a0=0.5, a1=2.9)
    for s in (-1, 1):
        for k in range(3):
            line(cx + s * 26, cy + 8 + k * 7, cx + s * 56, cy + 2 + k * 9, 2.5, (70, 70, 80))


def overturned_table():
    # table flipped on its side, right of frame: top facing us, legs in the air
    # legs first (behind the top), feet up
    for (x1, y1, x2, y2) in [(752, 512, 716, 352), (952, 442, 936, 282)]:
        line(x1, y1, x2, y2, 34, INK)
        line(x1, y1, x2, y2, 26, DBROWN)
        ellipse(x2, y2, 20, 14, DBROWN)
        outline_ellipse(x2, y2, 20, 14, 4.5)
    # tabletop slab with a darker underside edge
    top = [(692, 512), (986, 424), (1014, 502), (722, 596)]
    poly(top, (204, 140, 84))
    edge = [(722, 596), (1014, 502), (1018, 534), (728, 630)]
    poly(edge, (150, 94, 50))
    outline_poly(top, 6)
    outline_poly(edge, 5)
    # wood grain on the top
    for k in range(3):
        line(716, 534 + k * 22, 992, 452 + k * 22, 3.5, (168, 108, 60), 170)
    # white cloth sliding off the near edge, scalloped hem, gravy spots
    cloth = [(726, 566), (884, 516), (906, 596), (862, 572), (828, 640),
             (792, 600), (756, 652), (736, 606)]
    poly(cloth, WHITE)
    outline_poly(cloth, 4, (170, 150, 130))
    for (x, y) in [(782, 562), (838, 548), (806, 600)]:
        circle(x, y, 8, (168, 26, 44), 210)
    blob(762, 592, 15, (128, 78, 36), seed=13)
    # a plate sliding down the tilted top
    ellipse(812, 492, 52, 20, WHITE, rot=-0.28)
    outline_ellipse(812, 492, 52, 20, 4, (150, 155, 165), rot=-0.28)
    ellipse(812, 490, 32, 12, (226, 232, 240), rot=-0.28)
    # candle toppled on the top, flame still lit sideways
    line(930, 470, 972, 452, 20, (250, 240, 220))
    line(930, 470, 972, 452, 20, INK, 0)
    ellipse(986, 444, 17, 9, GOLD, rot=-0.4)
    ellipse(988, 445, 9, 5, (255, 240, 180), rot=-0.4)
    # wine glass in mid-air, red splash arc
    line(848, 330, 884, 384, 5, (120, 140, 150))
    ellipse(840, 310, 26, 30, (210, 230, 240), 170, rot=-0.5)
    outline_ellipse(840, 310, 26, 30, 3.5, (120, 140, 150), rot=-0.5)
    blob(912, 356, 20, DARKRED, seed=4, a=220)
    for (x, y, r) in [(884, 334, 6), (936, 330, 5), (950, 372, 7), (898, 388, 4)]:
        circle(x, y, r, DARKRED, 220)


def bone(cx, cy, length, rot, scale=1.0):
    cr, sr = math.cos(rot), math.sin(rot)
    def pt(u, v):
        return (cx + (u * cr - v * sr) * scale, cy + (u * sr + v * cr) * scale)
    p1, p2 = pt(-length / 2, 0), pt(length / 2, 0)
    line(p1[0], p1[1], p2[0], p2[1], 17 * scale, WHITE)
    for (u, v) in [(-length / 2, -11), (-length / 2, 11), (length / 2, -11), (length / 2, 11)]:
        x, y = pt(u, v)
        circle(x, y, 13 * scale, WHITE)
    # outline hint
    line(p1[0], p1[1] - 8 * scale, p2[0], p2[1] - 8 * scale, 3, (170, 150, 130))


def ruined_dinner_foreground(phase=0):
    if phase == 0:
        # big rug (drawn under the dog)
        ellipse(512, 905, 470, 118, (164, 44, 52))
        ellipse(512, 905, 425, 100, (186, 60, 64))
        outline_ellipse(512, 905, 470, 118, 5, (110, 26, 34))
        outline_ellipse(512, 905, 385, 84, 4, GOLD)
        return
    # phase 1: the wreckage itself, in front of the dog's feet
    # gravy splats
    blob(430, 880, 58, (128, 78, 36), seed=2)
    blob(660, 920, 44, (128, 78, 36), seed=7)
    blob(300, 930, 34, (140, 86, 40), seed=5)
    # overturned platter with picked-clean turkey carcass, front-left
    ellipse(252, 896, 132, 42, (205, 212, 220))
    ellipse(252, 888, 116, 36, (232, 238, 244))
    outline_ellipse(252, 892, 132, 42, 5, (120, 130, 142))
    # carcass: rib arcs + drumstick bones sticking out
    ellipse(252, 858, 80, 44, (214, 150, 92))
    outline_ellipse(252, 858, 80, 44, 5)
    for i in range(5):
        x = 206 + i * 23
        outline_ellipse(x, 856, 13, 31, 5, (150, 92, 48), a0=math.pi * 0.95, a1=math.pi * 2.05)
    bone(356, 838, 96, -0.45)
    bone(158, 832, 84, 0.7)
    # cranberry sauce splat + berries
    blob(560, 958, 36, (168, 26, 44), seed=9)
    for (x, y) in [(520, 940), (600, 945), (575, 975), (540, 968)]:
        circle(x, y, 8, RED)
        circle(x - 3, y - 3, 2.5, WHITE, 220)
    # scattered peas, carrots, sprouts
    peas = [(250, 905), (285, 935), (470, 930), (505, 905), (700, 880), (745, 915),
            (640, 965), (415, 955), (205, 870), (790, 950), (330, 975), (610, 890)]
    for (x, y) in peas:
        circle(x, y, 9, (86, 168, 74))
        circle(x - 3, y - 3, 3, (170, 230, 150))
    for (x, y, r) in [(480, 965, 0.4), (720, 945, -0.3), (235, 955, 0.9)]:
        poly([(x, y), (x + 52 * math.cos(r), y + 52 * math.sin(r)),
              (x + 8 * math.cos(r + 1.4), y + 8 * math.sin(r + 1.4))], (240, 130, 44))
    # broken plate shards
    for pts in [[(640, 845), (700, 838), (672, 872)], [(712, 858), (758, 850), (735, 882)],
                [(180, 845), (228, 838), (205, 868)]]:
        poly(pts, WHITE)
        outline_poly(pts, 3.5, (150, 155, 165))
        line(pts[0][0] + 8, pts[0][1] + 6, pts[2][0], pts[2][1] - 6, 3, (90, 140, 220))
    # mince pie, squashed, with paw print in it
    ellipse(820, 905, 56, 26, (206, 150, 84))
    outline_ellipse(820, 905, 56, 26, 4)
    ellipse(820, 898, 40, 17, (226, 176, 106))
    ellipse(820, 900, 13, 9, (150, 100, 52))
    for dx in (-20, -7, 7, 20):
        ellipse(820 + dx, 884, 6, 8, (150, 100, 52))
    # torn Christmas cracker + paper crown that landed on the rug
    poly([(648, 862), (716, 842), (724, 866), (656, 888)], RED)
    outline_poly([(648, 862), (716, 842), (724, 866), (656, 888)], 4)
    poly([(648, 862), (622, 850), (630, 876), (656, 888)], GOLD)
    poly([(716, 842), (742, 830), (736, 858), (724, 866)], GOLD)
    crown = [(438, 952), (438, 916), (460, 938), (480, 910), (500, 938), (520, 916), (520, 952)]
    poly(crown, (245, 205, 80))
    outline_poly(crown, 4, (170, 125, 30))
    # gravy paw prints trailing from platter to the dog (the evidence!)
    for (x, y, r) in [(400, 928, 0.3), (468, 896, -0.2), (428, 862, 0.15)]:
        ellipse(x, y, 15, 11, (128, 78, 36), 235, rot=r)
        for k, dx in enumerate((-18, -6, 6, 18)):
            ellipse(x + dx, y - 17 - (6 if k in (1, 2) else 0), 6, 8, (128, 78, 36), 235, rot=r)


def dog():
    cx = 520
    # tail, thumping guiltily (motion arcs)
    for r in (58, 82):
        outline_ellipse(cx + 205, 745, r, r * 0.72, 5, (150, 110, 80), a0=-0.9, a1=0.7)
    prev = None
    for i in range(21):
        t = i / 20
        x = cx + 150 + t * 105
        y = 800 - math.sin(t * math.pi) * 95 + t * 18
        if prev:
            line(prev[0], prev[1], x, y, 40 - t * 16, BROWN)
        prev = (x, y)
    circle(prev[0], prev[1], 15, LTAN)
    # haunches + body (sitting, leaning back innocently)
    ellipse(cx - 128, 800, 92, 78, BROWN, rot=0.35)
    ellipse(cx + 128, 800, 92, 78, BROWN, rot=-0.35)
    outline_ellipse(cx - 128, 800, 92, 78, 6, INK, rot=0.35, a0=1.6, a1=4.4)
    outline_ellipse(cx + 128, 800, 92, 78, 6, INK, rot=-0.35, a0=-1.3, a1=1.6)
    ellipse(cx, 700, 158, 178, BROWN)
    outline_ellipse(cx, 700, 158, 178, 7, INK, a0=0.15, a1=math.pi - 0.15)
    # cream belly (very round, recently fed)
    ellipse(cx, 735, 104, 128, LTAN)
    outline_ellipse(cx, 735, 104, 128, 4, (196, 150, 96))
    # back feet splayed
    for s in (-1, 1):
        ellipse(cx + s * 168, 862, 62, 30, TAN, rot=s * -0.18)
        outline_ellipse(cx + s * 168, 862, 62, 30, 5, INK, rot=s * -0.18)
        for k in range(3):
            line(cx + s * (196 + k * 4), 846 + k * 13, cx + s * 218, 850 + k * 13, 4, INK)
    # raised front paws: "wasn't me!" surrender pose
    for s in (-1, 1):
        # upper arm, flung wide and high
        line(cx + s * 118, 645, cx + s * 228, 512, 66, INK)
        line(cx + s * 118, 645, cx + s * 228, 512, 56, BROWN)
        # paw pad facing viewer
        px, py = cx + s * 244, 478
        ellipse(px, py, 47, 54, TAN, rot=s * 0.25)
        outline_ellipse(px, py, 47, 54, 6, INK, rot=s * 0.25)
        ellipse(px, py + 16, 21, 16, PINK, rot=s * 0.25)
        for k, dx in enumerate((-30, -10, 10, 30)):
            ellipse(px + dx, py - 30 - (8 if k in (1, 2) else 0), 10, 13, PINK)
    # gravy drip on left paw
    blob(cx - 244, 528, 16, (128, 78, 36), seed=3)
    ellipse(cx - 252, 554, 6, 13, (128, 78, 36))

    # ---- head ----
    hx, hy = cx - 6, 408
    # floppy ears (one flipped inside-out)
    ellipse(hx - 138, hy + 28, 56, 118, DBROWN, rot=0.32)
    outline_ellipse(hx - 138, hy + 28, 56, 118, 6, INK, rot=0.32)
    ellipse(hx + 142, hy + 6, 54, 104, PINK, rot=-0.55)   # flipped ear, pink side out
    outline_ellipse(hx + 142, hy + 6, 54, 104, 6, INK, rot=-0.55)
    ellipse(hx + 132, hy + 66, 40, 58, DBROWN, rot=-0.4)
    # skull
    ellipse(hx, hy, 152, 138, BROWN)
    outline_ellipse(hx, hy, 152, 138, 7, INK)
    # lighter face blaze
    ellipse(hx, hy + 42, 104, 96, TAN)
    # spot over one eye
    ellipse(hx - 74, hy - 52, 56, 52, DBROWN, rot=0.4)
    # muzzle
    ellipse(hx, hy + 78, 88, 58, LTAN)
    outline_ellipse(hx, hy + 78, 88, 58, 5, INK, a0=0.1, a1=math.pi - 0.1)
    # gravy + cranberry all over the muzzle (caught red-pawed, red-muzzled)
    blob(hx - 58, hy + 92, 22, (128, 78, 36), seed=6)
    blob(hx + 62, hy + 84, 18, (168, 26, 44), seed=8)
    blob(hx - 14, hy + 126, 19, (128, 78, 36), seed=11)
    ellipse(hx - 34, hy + 136, 7, 15, (128, 78, 36))
    ellipse(hx + 48, hy + 122, 6, 12, (168, 26, 44))
    circle(hx - 76, hy + 66, 6, (128, 78, 36))
    circle(hx + 80, hy + 58, 5, (168, 26, 44))
    # nose
    ellipse(hx, hy + 52, 34, 24, (52, 34, 30))
    ellipse(hx - 11, hy + 44, 11, 7, (150, 120, 110))
    # wobbly guilty mouth, tongue just peeking
    prev = None
    for i in range(31):
        t = i / 30
        x = hx - 52 + t * 104
        y = hy + 104 + math.sin(t * math.pi * 4) * 5 + math.sin(t * math.pi) * 8
        if prev:
            line(prev[0], prev[1], x, y, 5.5, INK)
        prev = (x, y)
    ellipse(hx + 30, hy + 122, 17, 22, PINK, rot=0.25)
    outline_ellipse(hx + 30, hy + 122, 17, 22, 4, INK, rot=0.25, a0=0, a1=math.pi)
    line(hx + 30, hy + 108, hx + 32, hy + 132, 3.5, (200, 105, 115))
    # HUGE innocent eyes, looking up and sideways (away from the evidence)
    for s in (-1, 1):
        ex, ey = hx + s * 68, hy - 28
        ellipse(ex, ey, 40, 48, WHITE)
        outline_ellipse(ex, ey, 40, 48, 5.5, INK)
        # iris pushed up-left: who, me?
        circle(ex - 13, ey - 17, 21, (94, 58, 32))
        circle(ex - 13, ey - 17, 12.5, (30, 20, 16))
        circle(ex - 20, ey - 26, 7, WHITE)
        circle(ex - 4, ey - 8, 3.5, WHITE, 230)
        # raised worried brows
        outline_ellipse(ex, ey - 34, 38, 26, 7, INK, a0=math.pi * 1.12, a1=math.pi * 1.88)
    # blush
    ellipse(hx - 112, hy + 52, 24, 14, PINK, 150)
    ellipse(hx + 112, hy + 52, 24, 14, PINK, 150)
    # sweat drop of pure innocence
    ellipse(hx + 128, hy - 96, 13, 20, (120, 190, 235))
    poly([(hx + 117, hy - 104), (hx + 139, hy - 104), (hx + 128, hy - 132)], (120, 190, 235))
    circle(hx + 123, hy - 92, 4, WHITE, 220)
    # crooked Santa hat, cone flopped sideways, pompom swinging clear
    cone = [(hx + 104, hy - 92), (hx + 52, hy - 178), (hx - 38, hy - 222),
            (hx - 128, hy - 238), (hx - 196, hy - 196), (hx - 150, hy - 140),
            (hx - 84, hy - 104)]
    poly(cone, RED)
    outline_poly(cone, 5)
    # shading fold on the cone
    line(hx + 30, hy - 150, hx - 96, hy - 196, 9, DARKRED, 160)
    circle(hx - 202, hy - 188, 31, WHITE)
    outline_ellipse(hx - 202, hy - 188, 31, 31, 4, (190, 175, 160))
    circle(hx - 214, hy - 200, 9, (238, 230, 218))
    # fluffy brim, slipped askew but clear of the brows
    ellipse(hx - 12, hy - 116, 112, 26, WHITE, rot=0.16)
    outline_ellipse(hx - 12, hy - 116, 112, 26, 5, (190, 175, 160), rot=0.16)
    # collar with bell + a cranberry stuck to it
    outline_ellipse(cx, 562, 96, 44, 26, RED, a0=0.25, a1=math.pi - 0.25)
    circle(cx, 606, 21, GOLD)
    outline_ellipse(cx, 606, 21, 21, 4, (160, 105, 20))
    line(cx - 14, 612, cx + 14, 612, 4, (160, 105, 20))
    circle(cx, 619, 4.5, (120, 78, 14))
    circle(cx + 62, 588, 10, RED)
    circle(cx + 58, 584, 3, WHITE, 220)


def speech_bubble():
    # bubble top-right of the dog's head, tail pointing at him
    bx, by, bw, bh = 618, 108, 378, 128
    # tail
    poly([(700, 228), (742, 224), (668, 300)], WHITE)
    line(700, 228, 668, 300, 5, INK)
    line(742, 224, 668, 300, 5, INK)
    # rounded rect body
    r = 34
    rect(bx + r, by, bw - 2 * r, bh, WHITE)
    rect(bx, by + r, bw, bh - 2 * r, WHITE)
    for (x, y) in [(bx + r, by + r), (bx + bw - r, by + r), (bx + r, by + bh - r), (bx + bw - r, by + bh - r)]:
        circle(x, y, r, WHITE)
    # outline
    line(bx + r, by, bx + bw - r, by, 6, INK)
    line(bx + r, by + bh, bx + bw - r, by + bh, 6, INK)
    line(bx, by + r, bx, by + bh - r, 6, INK)
    line(bx + bw, by + r, bx + bw, by + bh - r, 6, INK)
    for (x, y, a0) in [(bx + r, by + r, math.pi), (bx + bw - r, by + r, -math.pi / 2),
                       (bx + bw - r, by + bh - r, 0), (bx + r, by + bh - r, math.pi / 2)]:
        outline_ellipse(x, y, r, r, 6, INK, a0=a0, a1=a0 + math.pi / 2)
    text("IT WAS", bx + bw / 2, by + 40, 7.2, INK)
    text("THE CAT.", bx + bw / 2, by + 94, 7.2, DARKRED)


def picture_frame():
    # crooked family portrait on the wall, knocked by the chaos
    pts = [(392, 118), (548, 96), (566, 216), (410, 240)]
    poly(pts, (150, 100, 52))
    outline_poly(pts, 5, INK)
    inner = [(408, 132), (534, 114), (548, 204), (422, 224)]
    poly(inner, (190, 216, 228))
    # tiny dog + cat portrait inside
    circle(462, 168, 26, BROWN)
    ellipse(438, 158, 10, 20, DBROWN, rot=0.4)
    ellipse(486, 158, 10, 20, DBROWN, rot=-0.4)
    circle(453, 164, 4, INK)
    circle(471, 164, 4, INK)
    ellipse(462, 180, 9, 6, (52, 34, 30))
    circle(512, 182, 17, GREY)
    poly([(500, 172), (502, 154), (512, 166)], GREY)
    poly([(524, 172), (522, 154), (512, 166)], GREY)
    circle(506, 180, 3, INK)
    circle(518, 180, 3, INK)


def render():
    gradient_bg()
    garland()
    picture_frame()
    christmas_tree()
    cat_behind_tree()
    overturned_table()
    ruined_dinner_foreground(phase=0)
    dog()
    ruined_dinner_foreground(phase=1)
    speech_bubble()
    # soft vignette
    for yy in range(0, RH, 2):
        for xx in range(0, RW, 2):
            dx = (xx / RW - 0.5) * 2
            dy = (yy / RH - 0.5) * 2
            d = dx * dx + dy * dy
            if d > 0.85:
                a = min(70, int((d - 0.85) * 130))
                for oy in (0, 1):
                    for ox in (0, 1):
                        blend(xx + ox, yy + oy, (60, 30, 18), a)


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = (y * W + x) * 3
            for c in range(3):
                s = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * RW + x * SS) * 3 + c
                    for dx in range(SS):
                        s += buf[base + dx * 3]
                out[i + c] = s // (SS * SS)
    return bytes(out)


def write_png(path, pixels):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    pixels = downscale()
    try:
        os.makedirs("/output", exist_ok=True)
        size = write_png("/output/entry.png", pixels)
        print(f"wrote /output/entry.png ({W}x{H}, {size} bytes)")
    except OSError:
        size = write_png("entry.png", pixels)
        print(f"wrote ./entry.png ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
