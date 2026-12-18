#!/usr/bin/env python3
"""Sofa Fluff Denial -- an editorial cartoon drawn entirely by code.

A golden retriever sits proudly on the sofa in front of a cushion that has
just detonated into a fluff geyser, wearing the unbothered face of a dog who
has never seen that cushion in his life.

Everything here is the Python standard library: polygons and strokes are
scanline-filled into a 2x supersampled RGB raster, box-filtered down to
1024x1024, then written as a PNG by hand (zlib + struct).  No image files,
fonts or third-party packages are read at run time.
"""

import math
import os
import struct
import zlib

SIZE = 1024
AA = 2                      # supersampling factor
INK = (52, 36, 28)
WALL = (246, 234, 219)
WALL_DOT = (233, 216, 197)
FLOOR = (214, 166, 118)
FLOOR_LINE = (188, 139, 94)
BASEBOARD = (170, 122, 84)
SOFA = (77, 124, 122)
SOFA_DARK = (58, 97, 96)
SOFA_LIGHT = (101, 148, 146)
PIPING = (240, 227, 205)
FLUFF = (250, 246, 238)
FLUFF_SHADE = (225, 216, 201)
DOG = (231, 178, 90)
DOG_DARK = (205, 148, 60)
DOG_LIGHT = (246, 208, 143)
MUZZLE = (248, 219, 168)
NOSE = (56, 39, 30)
TONGUE = (212, 110, 122)
WHITE = (253, 251, 247)
RED = (196, 64, 56)
PAWPRINT = (150, 109, 78)


# --------------------------------------------------------------------------
# raster
# --------------------------------------------------------------------------
class Canvas:
    """A plain RGB raster with even-odd scanline polygon filling."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.data = bytearray(width * height * 3)

    def fill(self, rgb):
        row = bytes(rgb) * self.width
        for y in range(self.height):
            start = y * self.width * 3
            self.data[start:start + len(row)] = row

    def polygon(self, points, rgb, alpha=None):
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(self.height - 1, int(math.ceil(max(ys))))
        count = len(points)
        for y in range(y_lo, y_hi + 1):
            scan = y + 0.5
            crossings = []
            for i in range(count):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % count]
                if (y1 <= scan < y2) or (y2 <= scan < y1):
                    crossings.append(x1 + (scan - y1) * (x2 - x1) / (y2 - y1))
            crossings.sort()
            for k in range(0, len(crossings) - 1, 2):
                xa = max(0, int(math.ceil(crossings[k] - 0.5)))
                xb = min(self.width - 1, int(math.floor(crossings[k + 1] - 0.5)))
                if xb < xa:
                    continue
                start = 3 * (y * self.width + xa)
                self.data[start:start + 3 * (xb - xa + 1)] = bytes(rgb) * (xb - xa + 1)

    def ellipse(self, cx, cy, rx, ry, rgb, segments=64):
        pts = []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polygon(pts, rgb)

    def disc(self, cx, cy, r, rgb, segments=28):
        self.ellipse(cx, cy, r, r, rgb, segments)

    def stroke(self, points, width, rgb, closed=False):
        half = width / 2.0
        pts = list(points) + ([points[0]] if closed else [])
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            dx, dy = x2 - x1, y2 - y1
            seg = math.hypot(dx, dy)
            if seg == 0:
                continue
            nx, ny = -dy / seg * half, dx / seg * half
            self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], rgb)
        for x, y in pts:
            self.disc(x, y, half, rgb, 20)

    def downscale(self, factor):
        out = Canvas(self.width // factor, self.height // factor)
        src, dst = self.data, out.data
        stride = self.width * 3
        ow = out.width
        area = factor * factor
        for oy in range(out.height):
            top = oy * factor
            for ox in range(ow):
                base = top * stride + ox * factor * 3
                r = g = b = 0
                for dy in range(factor):
                    p = base + dy * stride
                    for _ in range(factor):
                        r += src[p]
                        g += src[p + 1]
                        b += src[p + 2]
                        p += 3
                q = 3 * (oy * ow + ox)
                dst[q] = r // area
                dst[q + 1] = g // area
                dst[q + 2] = b // area
        return out

    def to_png(self):
        stride = self.width * 3
        raw = bytearray()
        for y in range(self.height):
            raw.append(0)
            raw += self.data[y * stride:(y + 1) * stride]

        def chunk(tag, payload):
            return (struct.pack('>I', len(payload)) + tag + payload +
                    struct.pack('>I', zlib.crc32(tag + payload) & 0xFFFFFFFF))

        header = struct.pack('>IIBBBBB', self.width, self.height, 8, 2, 0, 0, 0)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) +
                chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))


# --------------------------------------------------------------------------
# scene helpers, in 1024-unit design space
# --------------------------------------------------------------------------
class Scene:
    def __init__(self):
        self.canvas = Canvas(SIZE * AA, SIZE * AA)

    def poly(self, points, rgb):
        self.canvas.polygon([(x * AA, y * AA) for x, y in points], rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        self.canvas.ellipse(cx * AA, cy * AA, rx * AA, ry * AA, rgb)

    def disc(self, cx, cy, r, rgb):
        self.canvas.disc(cx * AA, cy * AA, r * AA, rgb)

    def stroke(self, points, width, rgb, closed=False):
        self.canvas.stroke([(x * AA, y * AA) for x, y in points], width * AA, rgb, closed)

    def rect(self, x0, y0, x1, y1, rgb):
        self.canvas.polygon([(x0 * AA, y0 * AA), (x1 * AA, y0 * AA),
                             (x1 * AA, y1 * AA), (x0 * AA, y1 * AA)], rgb)

    def rounded(self, x0, y0, x1, y1, r, rgb, segments=10):
        pts = []
        corners = [((x1 - r, y0 + r), -90), ((x1 - r, y1 - r), 0),
                   ((x0 + r, y1 - r), 90), ((x0 + r, y0 + r), 180)]
        for (cx, cy), start in corners:
            for i in range(segments + 1):
                a = math.radians(start + 90.0 * i / segments)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, rgb)

    def chain(self, spine, radii, rgb):
        """A soft capsule chain: overlapping discs along a spine."""
        for (x, y), r in zip(spine, radii):
            self.disc(x, y, r, rgb)

    def chain_inked(self, spine, radii, rgb, ink=INK, grow=5):
        self.chain(spine, [r + grow for r in radii], ink)
        self.chain(spine, radii, rgb)


def bezier(p0, p1, p2, p3, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def scale_about(points, center, factor):
    cx, cy = center
    return [(cx + (x - cx) * factor, cy + (y - cy) * factor) for x, y in points]


# --------------------------------------------------------------------------
# the room
# --------------------------------------------------------------------------
def draw_room(s):
    s.rect(0, 0, SIZE, 905, WALL)
    # wallpaper dots
    for row in range(4, 15):
        for col in range(3, 17):
            x = col * 64 + (32 if row % 2 else 0)
            y = row * 56
            if y < 600:
                s.disc(x, y, 3.2, WALL_DOT)

    s.rect(0, 905, SIZE, SIZE, FLOOR)
    for y in (952, 1000):
        s.stroke([(0, y), (SIZE, y)], 3, FLOOR_LINE)
    for x in (170, 520, 880):
        s.stroke([(x, 905), (x - 30, 952)], 3, FLOOR_LINE)
        s.stroke([(x + 60, 952), (x + 20, 1000)], 3, FLOOR_LINE)
    s.rect(0, 878, SIZE, 905, BASEBOARD)
    s.stroke([(0, 878), (SIZE, 878)], 5, INK)

    # the framed "no paws on the sofa" sign
    s.rounded(646, 92, 906, 286, 16, INK)
    s.rounded(658, 104, 894, 274, 10, PIPING)
    s.rounded(664, 110, 888, 268, 8, (250, 243, 231))
    # paw
    pad = (776, 208)
    s.ellipse(pad[0], pad[1], 30, 25, INK)
    for tx, ty in ((740, 168), (764, 156), (790, 156), (814, 168)):
        s.disc(tx, ty, 11, INK)
    # the red slash over it
    s.stroke([(716, 258), (838, 140)], 9, RED)
    s.ellipse(776, 198, 70, 70, RED)
    s.ellipse(776, 198, 62, 62, (250, 243, 231))
    s.ellipse(776, 198, 55, 55, RED)
    s.ellipse(776, 198, 48, 48, (250, 243, 231))
    # re-draw the paw inside the ring
    s.ellipse(pad[0], 202, 26, 21, INK)
    for tx, ty in ((744, 170), (764, 162), (788, 162), (808, 170)):
        s.disc(tx, ty, 9, INK)
    s.stroke([(722, 254), (832, 146)], 9, RED)


def draw_sofa_back(s):
    # backrest
    s.rounded(140, 540, 884, 726, 42, INK)
    s.rounded(148, 548, 876, 720, 36, SOFA)
    s.rounded(164, 562, 860, 700, 28, SOFA_LIGHT)
    # seams between back cushions
    s.stroke([(512, 566), (512, 700)], 4, SOFA)
    s.stroke([(330, 566), (330, 700)], 4, SOFA)
    s.stroke([(694, 566), (694, 700)], 4, SOFA)


def draw_sofa_seat(s):
    s.rounded(176, 722, 848, 856, 26, INK)
    s.rounded(184, 730, 840, 852, 20, SOFA_LIGHT)
    s.stroke([(196, 838), (828, 838)], 7, PIPING)
    s.rect(160, 836, 864, 896, INK)
    s.rect(166, 838, 858, 890, SOFA_DARK)
    s.stroke([(176, 862), (848, 862)], 4, SOFA)


def draw_arms(s):
    for x0, x1 in ((104, 236), (788, 920)):
        s.rounded(x0, 620, x1, 870, 34, INK)
        s.rounded(x0 + 8, 628, x1 - 8, 864, 28, SOFA)
        s.ellipse((x0 + x1) / 2, 632, (x1 - x0) / 2 - 8, 26, SOFA_LIGHT)
        s.stroke([(x0 + 14, 700), (x0 + 14, 840)], 6, SOFA_DARK)


# --------------------------------------------------------------------------
# the crime scene
# --------------------------------------------------------------------------
def draw_burst_cushion(s):
    # a cushion leaning on the left arm, torn open on its right shoulder
    outline = bezier((188, 806), (176, 700), (250, 648), (352, 676), 24) + \
              bezier((352, 676), (398, 700), (392, 764), (356, 812), 20) + \
              bezier((356, 812), (300, 838), (216, 838), (188, 806), 20)
    s.poly(outline, INK)
    body = scale_about(outline, (290, 750), 0.955)
    s.poly(body, SOFA_LIGHT)
    # seam stitching along the bottom
    s.stroke(bezier((212, 818), (280, 844), (330, 826), (366, 796), 14), 3, SOFA_DARK)

    # the gash: jagged dark opening aimed up at the dog
    gash = [(300, 690), (330, 668), (318, 700), (356, 686), (338, 716),
            (378, 710), (346, 742), (376, 752), (330, 760), (300, 742),
            (282, 712)]
    s.poly(gash, INK)
    inner = scale_about(gash, (330, 715), 0.72)
    s.poly(inner, (34, 26, 22))
    # torn fabric teeth in cream
    teeth = [(296, 684), (314, 672), (318, 696), (340, 682), (336, 710),
             (362, 706), (340, 734), (362, 744), (322, 748), (300, 730)]
    s.poly(teeth, PIPING)


def draw_fluff(s):
    plume = [
        (338, 646, 66), (300, 566, 74), (352, 482, 78), (286, 420, 66),
        (372, 382, 58), (250, 356, 48), (430, 330, 42), (196, 470, 52),
        (170, 560, 40), (452, 524, 46), (486, 442, 36), (238, 640, 44),
        (430, 600, 40), (392, 560, 50),
    ]
    for x, y, r in plume:
        s.disc(x, y + 9, r, FLUFF_SHADE)
    for x, y, r in plume:
        s.disc(x, y, r, FLUFF)
    # highlight puffs
    for x, y, r in plume[::2]:
        s.disc(x - 8, y - 8, r * 0.55, (255, 252, 246))

    # wispy strands so the plume reads as torn stuffing, not clouds
    wisps = [(214, 520, -40), (262, 392, -70), (330, 300, -80), (420, 300, -100),
             (452, 392, -120), (474, 560, -140), (206, 620, -20), (390, 620, -150)]
    for wx, wy, ang in wisps:
        tip = (wx + 46 * math.cos(math.radians(ang)), wy + 46 * math.sin(math.radians(ang)))
        mid = ((wx + tip[0]) / 2 + 8, (wy + tip[1]) / 2 - 8)
        s.stroke([(wx, wy), mid, tip], 5, FLUFF)
        s.stroke([(wx, wy), (mid[0] + 6, mid[1] + 10), (tip[0] + 10, tip[1] + 14)], 3, FLUFF)

    # drifting tufts
    for tx, ty, tr in ((140, 300, 16), (500, 296, 12), (740, 232, 14),
                      (880, 430, 12), (548, 232, 8), (150, 830, 13),
                      (470, 916, 10), (820, 930, 12)):
        s.disc(tx - tr * 0.8, ty, tr * 0.7, FLUFF_SHADE)
        s.disc(tx + tr * 0.8, ty, tr * 0.7, FLUFF_SHADE)
        s.disc(tx, ty - tr * 0.5, tr * 0.75, FLUFF_SHADE)
        s.disc(tx - tr * 0.8, ty - 3, tr * 0.62, FLUFF)
        s.disc(tx + tr * 0.8, ty - 3, tr * 0.62, FLUFF)
        s.disc(tx, ty - tr * 0.55, tr * 0.66, FLUFF)


# --------------------------------------------------------------------------
# the suspect
# --------------------------------------------------------------------------
def draw_dog(s):
    # tail, sweeping out to the right
    tail = bezier((756, 792), (836, 800), (886, 748), (900, 690), 18)
    radii = [34 - 22 * i / (len(tail) - 1) for i in range(len(tail))]
    s.chain_inked(tail, radii, DOG)

    # haunches and body
    s.ellipse(612, 792, 176, 104, INK)
    s.ellipse(612, 790, 168, 96, DOG_DARK)
    s.ellipse(612, 700, 138, 156, INK)
    s.ellipse(612, 698, 130, 148, DOG)
    s.ellipse(612, 716, 92, 112, DOG_LIGHT)

    # chest fur
    s.ellipse(612, 742, 64, 52, MUZZLE)

    # front legs
    for x in (552, 672):
        s.rounded(x - 32, 700, x + 32, 838, 26, INK)
        s.rounded(x - 26, 704, x + 26, 834, 22, DOG)
    # paws
    for x in (552, 672):
        s.ellipse(x, 838, 40, 26, INK)
        s.ellipse(x, 836, 34, 20, DOG_LIGHT)
        for toe in (-14, 0, 14):
            s.stroke([(x + toe, 826), (x + toe, 838)], 3, DOG_DARK)

    # ears behind the skull, hanging from cheek height
    for side, droop in ((-1, 0), (1, 6)):
        spine = bezier((612 + side * 84, 438), (612 + side * 132, 480),
                       (612 + side * 140, 528), (612 + side * 128, 574 + droop), 14)
        radii = [40 - 16 * i / (len(spine) - 1) for i in range(len(spine))]
        s.chain_inked(spine, radii, DOG_DARK)

    # skull
    s.ellipse(612, 468, 118, 106, INK)
    s.ellipse(612, 466, 110, 98, DOG)
    s.ellipse(612, 452, 88, 72, DOG_LIGHT)

    # ears, inner
    for side, droop in ((-1, 0), (1, 6)):
        spine = bezier((612 + side * 90, 452), (612 + side * 118, 486),
                       (612 + side * 124, 524), (612 + side * 114, 556 + droop), 12)
        radii = [26 - 10 * i / (len(spine) - 1) for i in range(len(spine))]
        s.chain(spine, radii, DOG)

    # muzzle
    s.ellipse(612, 522, 70, 52, INK)
    s.ellipse(612, 520, 63, 45, MUZZLE)
    # nose
    s.ellipse(612, 496, 27, 20, INK)
    s.ellipse(612, 494, 22, 15, NOSE)
    s.ellipse(606, 489, 7, 4, (120, 96, 86))
    # mouth
    s.stroke([(612, 510), (612, 528)], 4, INK)
    s.stroke(bezier((612, 528), (590, 548), (566, 544), (552, 532), 10), 4, INK)
    s.stroke(bezier((612, 528), (634, 548), (658, 544), (672, 532), 10), 4, INK)
    # tongue
    s.ellipse(612, 543, 16, 11, TONGUE)

    # eyes, glancing up at the floating tuft
    for ex in (578, 648):
        s.ellipse(ex, 460, 32, 35, INK)
        s.ellipse(ex, 460, 26, 29, WHITE)
        s.disc(ex - 8, 455, 13, NOSE)
        s.disc(ex - 12, 450, 4, WHITE)
    # eyebrows: one calm, one very raised
    s.stroke(bezier((548, 418), (566, 410), (592, 410), (604, 418), 8), 7, INK)
    s.stroke(bezier((636, 404), (654, 396), (680, 396), (692, 404), 8), 7, INK)

    # a halo: the look of a dog with absolutely nothing to confess
    s.ellipse(612, 322, 52, 20, INK)
    s.ellipse(612, 322, 44, 13, (255, 236, 170))
    s.ellipse(612, 322, 38, 8, (255, 249, 219))

    # head tuft
    s.disc(596, 372, 12, DOG)
    s.disc(612, 364, 14, DOG)
    s.disc(630, 372, 12, DOG)

    # evidence on the suspect: fluff on the head and muzzle
    for tx, ty, tr in ((622, 356, 10), (600, 352, 8), (588, 512, 7), (660, 470, 6)):
        s.disc(tx, ty, tr, FLUFF)


def draw_pawprints(s):
    def print_at(x, y, scale, color):
        s.ellipse(x, y, 14 * scale, 11 * scale, color)
        for dx, dy in ((-12, -14), (0, -18), (12, -14)):
            s.disc(x + dx * scale, y + dy * scale, 5 * scale, color)

    print_at(412, 870, 0.8, PAWPRINT)
    print_at(700, 944, 1.1, PAWPRINT)
    print_at(858, 962, 1.0, PAWPRINT)
    print_at(932, 990, 0.9, PAWPRINT)


def draw_foreground(s):
    # a floaty tuft right in front of the nose, the object of the stare
    for tx, ty, tr in ((700, 330, 14),):
        s.disc(tx - tr * 0.8, ty, tr * 0.7, FLUFF_SHADE)
        s.disc(tx + tr * 0.8, ty, tr * 0.7, FLUFF_SHADE)
        s.disc(tx, ty - tr * 0.5, tr * 0.75, FLUFF_SHADE)
        s.disc(tx - tr * 0.8, ty - 3, tr * 0.62, FLUFF)
        s.disc(tx + tr * 0.8, ty - 3, tr * 0.62, FLUFF)
        s.disc(tx, ty - tr * 0.55, tr * 0.66, FLUFF)


def compose():
    s = Scene()
    draw_room(s)
    draw_sofa_back(s)
    draw_burst_cushion(s)
    draw_fluff(s)
    draw_sofa_seat(s)
    draw_dog(s)
    draw_arms(s)
    draw_pawprints(s)
    draw_foreground(s)
    return s.canvas.downscale(AA)


def main():
    png = compose().to_png()
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, 'entry.png')
    with open(path, 'wb') as fh:
        fh.write(png)
    print('entry.png: %d bytes, %dx%d' % (len(png), SIZE, SIZE))


if __name__ == '__main__':
    main()
