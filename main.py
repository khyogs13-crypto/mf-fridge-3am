#!/usr/bin/env python3
"""The Fridge at 3 A.M. - one image, drawn with the standard library only.

Story in one frame: the milk carton stands night guard on the top shelf,
flashlight in hand, and its beam catches the cake tiptoeing away on the
bottom shelf carrying a slice of itself in a little suitcase, frosting
footprints trailing behind it. A pickle in its jar throws its hands up.
"""
import math
import os
import struct
import zlib

SS = 2                      # supersample factor for smooth edges
W = H = 1024
CW, CH = W * SS, H * SS


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """Tiny RGB raster canvas: rects, ellipses, polygons, thick lines."""

    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def _set(self, x, y, c, alpha=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if alpha >= 1.0:
                self.px[i:i + 3] = bytes(c)
            else:
                for k in range(3):
                    self.px[i + k] = int(self.px[i + k] * (1 - alpha) + c[k] * alpha)

    def rect(self, x0, y0, x1, y1, c, alpha=1.0):
        x0, y0 = max(0, int(x0 * SS)), max(0, int(y0 * SS))
        x1, y1 = min(self.w, int(x1 * SS)), min(self.h, int(y1 * SS))
        row = bytes(c) * max(0, x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            if alpha >= 1.0:
                self.px[i:i + len(row)] = row
            else:
                for x in range(x0, x1):
                    self._set(x, y, c, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        steps = max(1, int(y1 - y0))
        for s in range(steps):
            self.rect(x0, y0 + s, x1, y0 + s + 1, mix(top, bottom, s / steps))

    def ellipse(self, cx, cy, rx, ry, c, alpha=1.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            for x in range(max(0, int(cx - dx)), min(self.w, int(cx + dx) + 1)):
                self._set(x, y, c, alpha)

    def circle(self, cx, cy, r, c, alpha=1.0):
        self.ellipse(cx, cy, r, r, c, alpha)

    def ring(self, cx, cy, r, width, c, alpha=1.0):
        steps = max(24, int(r * 6))
        for s in range(steps + 1):
            a = 2 * math.pi * s / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, c, alpha)

    def polygon(self, pts, c, alpha=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(self.h, int(max(ys)) + 1)):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                for x in range(max(0, int(nodes[i])), min(self.w, int(nodes[i + 1]) + 1)):
                    self._set(x, y, c, alpha)

    def line(self, x0, y0, x1, y1, width, c, alpha=1.0):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist * SS))
        for s in range(steps + 1):
            t = s / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, c, alpha)

    def rrect(self, x0, y0, x1, y1, r, c, alpha=1.0):
        self.rect(x0 + r, y0, x1 - r, y1, c, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, c, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, c, alpha)

    def downscale(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            for x in range(W):
                acc = [0, 0, 0]
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc[0] += self.px[i]
                        acc[1] += self.px[i + 1]
                        acc[2] += self.px[i + 2]
                o = (y * W + x) * 3
                n = SS * SS
                out[o:o + 3] = bytes((acc[0] // n, acc[1] // n, acc[2] // n))
        return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# Palette: cold fridge light against a dark kitchen.
INK = (24, 28, 48)
NIGHT = (13, 17, 38)
NIGHT2 = (24, 30, 58)
FRIDGE_EDGE = (148, 178, 205)
GLOW_TOP = (225, 246, 252)
GLOW_BOT = (168, 216, 232)
SHELF = (110, 158, 190)
SHELF_LIP = (210, 238, 248)
MILK = (250, 252, 255)
MILK_BLUE = (46, 110, 205)
CAKE = (244, 114, 152)
CAKE_DARK = (214, 74, 118)
CREAM = (255, 244, 226)
CHERRY = (205, 32, 54)
PICKLE = (86, 168, 74)
PICKLE_DARK = (52, 122, 52)
CHEESE = (250, 196, 58)
BEAM = (255, 236, 150)
SUITCASE = (146, 92, 52)
SUITCASE_DARK = (104, 62, 34)


def draw_kitchen(cv):
    cv.vgrad(0, 0, W, H, NIGHT, NIGHT2)
    # faint stars / window dots in the dark, kept very quiet
    for x, y, r in ((70, 90, 3), (940, 70, 3), (880, 150, 2), (120, 210, 2),
                    (960, 300, 2), (55, 420, 2)):
        cv.circle(x, y, r, (120, 140, 190), 0.7)
    # floor pool of spilled fridge light
    cv.ellipse(512, 972, 430, 46, (70, 110, 150), 0.55)
    cv.ellipse(512, 966, 330, 34, (120, 175, 205), 0.45)
    # wall clock, hands at three o'clock sharp
    cv.circle(76, 104, 56, INK)
    cv.circle(76, 104, 48, (238, 242, 248))
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        cv.circle(76 + 38 * math.sin(a), 104 - 38 * math.cos(a), 3.5, INK)
    cv.line(76, 104, 76, 72, 8, INK)            # minute hand up
    cv.line(76, 104, 106, 104, 9, INK)          # hour hand on 3
    cv.circle(76, 104, 7, CHERRY)


def draw_fridge(cv):
    # outer body with a soft halo, door swung open on the right
    cv.rrect(120, 66, 904, 952, 42, (90, 140, 180), 0.35)
    cv.rrect(140, 82, 884, 938, 36, FRIDGE_EDGE)
    cv.rrect(164, 106, 860, 914, 26, INK)
    cv.vgrad(176, 118, 848, 902, GLOW_TOP, GLOW_BOT)
    # cold light bulb glow at the top
    cv.ellipse(512, 150, 300, 66, (255, 255, 240), 0.55)
    cv.circle(512, 140, 17, (255, 250, 205))
    cv.ring(512, 140, 17, 5, (190, 200, 190))
    # open door slab on the right edge, with a handle
    cv.rrect(848, 118, 884, 902, 14, (196, 222, 238))
    cv.rrect(856, 430, 868, 590, 6, (110, 150, 180))
    # shelves: top (milk), middle (pickle jar), bottom (cake stage)
    for y in (392, 620, 856):
        cv.rect(176, y, 848, y + 14, SHELF)
        cv.rect(176, y, 848, y + 5, SHELF_LIP)
    # crisper drawer hint under the cake shelf
    cv.rrect(220, 876, 560, 902, 8, (150, 200, 220), 0.8)
    cv.rrect(352, 884, 428, 892, 4, SHELF)



def eye(cv, cx, cy, r, look_x=0, look_y=0, wide=1.0):
    cv.ellipse(cx, cy, r, r * wide, (255, 255, 255))
    cv.circle(cx + look_x, cy + look_y, r * 0.45, INK)
    cv.circle(cx + look_x + r * 0.16, cy + look_y - r * 0.16, r * 0.15,
              (255, 255, 255))


def draw_milk_guard(cv):
    # flashlight beam first, so it washes over the shelves behind the cake
    cv.polygon([(438, 288), (452, 322), (848, 852), (470, 852)], BEAM, 0.42)
    cv.polygon([(440, 296), (450, 316), (820, 852), (540, 852)], BEAM, 0.32)
    cv.ellipse(688, 848, 158, 20, BEAM, 0.55)
    # carton body on the top shelf (shelf top at y=392)
    cv.rrect(232, 196, 372, 392, 10, INK)
    cv.rrect(240, 204, 364, 392, 8, MILK)
    # gable roof
    cv.polygon([(240, 208), (302, 140), (364, 208)], INK)
    cv.polygon([(250, 204), (302, 150), (354, 204)], MILK_BLUE)
    cv.rect(292, 132, 312, 152, MILK_BLUE)
    # blue label band with a white drop
    cv.rect(240, 316, 364, 392, MILK_BLUE)
    cv.polygon([(302, 330), (322, 362), (282, 362)], MILK)
    cv.circle(302, 362, 20, MILK)
    # stern guard face: sunglasses, flat mouth, raised brow line
    cv.rrect(254, 232, 300, 264, 10, INK)
    cv.rrect(308, 232, 354, 264, 10, INK)
    cv.rect(296, 240, 312, 248, INK)
    cv.line(262, 240, 288, 256, 6, (150, 200, 240))   # lens glint
    cv.line(316, 240, 342, 256, 6, (150, 200, 240))
    cv.line(282, 296, 322, 296, 8, INK)               # unimpressed mouth
    # arm reaching out with the flashlight
    cv.line(360, 300, 424, 306, 22, MILK)
    cv.line(360, 300, 424, 306, 22, INK, 0.0)
    cv.circle(428, 306, 15, MILK)
    cv.polygon([(424, 288), (458, 282), (458, 330), (424, 324)], INK)
    cv.polygon([(430, 292), (452, 288), (452, 324), (430, 320)], (250, 190, 60))
    cv.circle(456, 306, 9, (255, 250, 205))
    # other arm planted on hip, badge on chest
    cv.line(244, 300, 206, 348, 20, MILK)
    cv.line(206, 348, 240, 366, 20, MILK)
    cv.circle(262, 344, 11, (250, 196, 58))
    cv.circle(262, 344, 5, (255, 236, 150))
    # little boots peeking under the carton
    cv.rrect(252, 384, 292, 400, 7, INK)
    cv.rrect(314, 384, 354, 400, 7, INK)



def draw_pickle_witness(cv):
    # glass jar on the middle shelf (shelf top at y=620), hands up inside
    cv.rrect(238, 452, 398, 620, 26, INK)
    cv.rrect(246, 460, 390, 620, 22, (196, 232, 226))
    cv.rect(246, 520, 390, 620, (150, 210, 190), 0.75)   # brine
    cv.rrect(232, 428, 404, 466, 12, (206, 64, 64))      # red lid, ajar
    cv.rrect(232, 428, 404, 442, 8, (232, 104, 104))
    # the pickle: long green body, shocked face, both arms raised
    cv.rrect(288, 486, 352, 616, 30, PICKLE_DARK)
    cv.rrect(294, 492, 346, 616, 26, PICKLE)
    for x, y in ((308, 540), (330, 566), (312, 592), (334, 612)):
        cv.circle(x, y, 5, PICKLE_DARK, 0.8)
    cv.line(296, 530, 258, 486, 15, PICKLE)              # arms up!
    cv.line(344, 530, 382, 486, 15, PICKLE)
    cv.circle(256, 484, 11, PICKLE)
    cv.circle(384, 484, 11, PICKLE)
    eye(cv, 310, 522, 11, look_x=3, look_y=2)
    eye(cv, 334, 522, 11, look_x=3, look_y=2)
    cv.ellipse(322, 552, 9, 13, INK)                     # O-shaped mouth
    # glass shine
    cv.line(266, 486, 266, 596, 10, (255, 255, 255), 0.45)
    # a second, smaller pickle peeking from behind
    cv.rrect(356, 540, 388, 618, 15, PICKLE_DARK)
    eye(cv, 372, 566, 7, look_x=2)


def draw_sleeping_eggs(cv):
    # egg carton on the middle shelf right side, lid open, eggs asleep
    cv.rrect(560, 566, 800, 620, 12, (222, 196, 160))
    cv.rrect(560, 566, 800, 586, 10, (240, 218, 182))
    for cx in (612, 680, 748):
        cv.ellipse(cx, 560, 30, 38, INK)
        cv.ellipse(cx, 558, 27, 35, (252, 246, 232))
        cv.line(cx - 15, 554, cx - 7, 560, 5, INK)       # closed, curved eyes
        cv.line(cx - 7, 560, cx + 1, 554, 5, INK)
        cv.line(cx + 5, 554, cx + 12, 560, 5, INK)
        cv.line(cx + 12, 560, cx + 19, 554, 5, INK)
        cv.ellipse(cx, 576, 6, 4, (244, 170, 150), 0.8)  # blush
    cv.rrect(552, 478, 808, 512, 12, (222, 196, 160))    # open lid behind
    cv.rrect(552, 478, 808, 494, 10, (240, 218, 182))



def draw_cake_escapee(cv):
    # frosting footprints trailing in from the left of the bottom shelf
    for i, (x, y) in enumerate(((262, 842), (322, 828), (382, 844),
                                 (442, 828), (500, 842))):
        cv.ellipse(x, y, 21, 10, CAKE, 0.95)
        cv.ellipse(x + 15, y - 9, 10, 7, CREAM, 0.95)
    # cake body: three pink layers on a plate
    cv.ellipse(652, 838, 196, 22, (240, 248, 252))
    cv.ellipse(652, 832, 196, 20, (196, 222, 238))
    # tiptoe legs under the plate, frozen mid-step
    cv.line(588, 830, 562, 852, 20, CAKE_DARK)
    cv.ellipse(550, 854, 26, 10, INK)
    cv.line(716, 830, 746, 848, 20, CAKE_DARK)
    cv.ellipse(760, 850, 26, 10, INK)
    cv.polygon([(492, 828), (500, 668), (804, 668), (812, 828)], INK)
    cv.polygon([(500, 820), (508, 676), (796, 676), (804, 820)], CAKE)
    cv.rect(504, 726, 800, 748, CREAM)
    cv.rect(502, 778, 802, 798, CREAM)
    # a wedge already missing from the top-right corner
    cv.polygon([(796, 676), (742, 676), (796, 730)], GLOW_BOT)
    # dripping cream frosting along the top
    cv.rrect(492, 636, 812, 692, 24, CREAM)
    for x, ln in ((530, 34), (590, 52), (656, 30), (716, 48), (772, 28)):
        cv.rrect(x - 15, 668, x + 15, 668 + ln, 14, CREAM)
    # sprinkles
    for x, y, c in ((540, 656, MILK_BLUE), (612, 648, CHERRY),
                    (682, 658, PICKLE), (742, 648, CHEESE),
                    (576, 704, CHERRY), (724, 706, MILK_BLUE)):
        cv.line(x - 9, y, x + 9, y - 6, 7, c)
    # one cherry left, wobbling on top
    cv.line(652, 636, 676, 600, 7, PICKLE_DARK)
    cv.circle(652, 622, 26, CHERRY)
    cv.circle(642, 612, 8, (255, 160, 170))
    # caught-in-the-light face: huge eyes looking back at the milk guard
    eye(cv, 596, 756, 30, look_x=-11, look_y=-8, wide=1.15)
    eye(cv, 692, 756, 30, look_x=-11, look_y=-8, wide=1.15)
    cv.line(562, 714, 618, 704, 9, INK)                  # worried brows
    cv.line(660, 704, 716, 714, 9, INK)
    cv.ellipse(644, 806, 15, 19, INK)                    # gasp
    cv.ellipse(540, 792, 17, 10, (244, 140, 160), 0.85)  # blush
    cv.ellipse(748, 792, 17, 10, (244, 140, 160), 0.85)
    # sweat drops flying off
    for x, y in ((486, 700), (822, 688), (806, 620)):
        cv.polygon([(x, y - 20), (x + 11, y + 8), (x - 11, y + 8)],
                   (120, 200, 245))
        cv.circle(x, y + 8, 11, (120, 200, 245))
    # one arm up in surrender, the other clutching the suitcase
    cv.line(510, 740, 448, 676, 22, CAKE_DARK)
    cv.circle(444, 670, 16, CAKE)
    cv.line(796, 752, 828, 788, 22, CAKE_DARK)
    # suitcase half out the door, the missing slice poking out of the top
    cv.polygon([(786, 724), (838, 668), (858, 732)], CAKE)
    cv.polygon([(786, 724), (838, 668), (850, 700), (800, 734)], CREAM)
    cv.circle(840, 674, 11, CHERRY)
    cv.rrect(788, 742, 902, 852, 14, SUITCASE_DARK)
    cv.rrect(796, 750, 894, 844, 12, SUITCASE)
    cv.rect(838, 750, 854, 844, SUITCASE_DARK)
    cv.rrect(820, 722, 872, 750, 10, SUITCASE_DARK)
    cv.rrect(828, 730, 864, 750, 8, GLOW_BOT)
    cv.circle(818, 798, 12, CHEESE)                      # travel sticker
    cv.circle(876, 820, 10, MILK_BLUE)



def draw_cheese_accomplice(cv):
    # small cheese wedge on the top shelf, pretending to sleep through it
    cv.polygon([(600, 392), (600, 292), (780, 392)], INK)
    cv.polygon([(608, 384), (608, 304), (764, 384)], CHEESE)
    for x, y, r in ((648, 356, 17), (700, 368, 12), (642, 322, 10)):
        cv.circle(x, y, r, (226, 158, 34))
    cv.line(622, 338, 642, 344, 6, INK)                  # squeezed-shut eye
    cv.line(626, 366, 648, 362, 6, INK)                  # innocent whistle


def render():
    cv = Canvas(CW, CH, NIGHT)
    draw_kitchen(cv)
    draw_fridge(cv)
    draw_milk_guard(cv)          # beam first, washing over the shelves
    draw_cheese_accomplice(cv)
    draw_pickle_witness(cv)
    draw_sleeping_eggs(cv)
    draw_cake_escapee(cv)
    # translucent wash so the beam visibly lands on the cake's face
    cv.polygon([(440, 296), (452, 322), (848, 852), (470, 852)], BEAM, 0.16)
    return cv.downscale()


def main():
    rgb = render()
    out_dir = "/output" if os.path.isdir("/output") else "output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, rgb)
    print(f"wrote {path}: {W}x{H} PNG, {size} bytes")


if __name__ == "__main__":
    main()
