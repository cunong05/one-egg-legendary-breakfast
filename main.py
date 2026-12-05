#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast.

A deterministic program (Python 3 stdlib only, no network) that paints a
single-egg breakfast plate and writes it to /output/entry.png:

  * one perfect sunny-side-up egg, the hero of the plate
  * two golden toast soldiers with melting butter
  * two crisp bacon rashers, roasted tomato halves, sauteed mushrooms
  * an avocado fan and a scatter of herbs, chilli and flaky salt
  * warm morning light on a wooden table, soft steam, and a caption line
    naming the dish for the judge

Gate: /output/entry.png must be a whole PNG, at most 1 MiB and at most
1024 x 1024 pixels. This program writes exactly 1024 x 1024.

Run:  python3 main.py            (writes $MAKEFUN_OUTPUT_DIR/entry.png,
                                  default /output)
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def C(r, g, b):
    """A colour as 3 bytes."""
    return bytes((r & 255, g & 255, b & 255))


def mix(c1, c2, t):
    """Linear blend of two colours given as (r, g, b) tuples."""
    return C(round(c1[0] + (c2[0] - c1[0]) * t),
             round(c1[1] + (c2[1] - c1[1]) * t),
             round(c1[2] + (c2[2] - c1[2]) * t))


def hline(y, x0, x1, c):
    """Fill pixels [x0, x1) on row y with colour bytes c."""
    if not (0 <= y < H):
        return
    x0 = max(0, int(x0))
    x1 = min(W, int(x1))
    if x1 <= x0:
        return
    i = (y * W + x0) * 3
    buf[i:(y * W + x1) * 3] = c * (x1 - x0)


def vline(x, y0, y1, c):
    for y in range(max(0, int(y0)), min(H, int(y1))):
        i = (y * W + max(0, int(x))) * 3
        buf[i:i + 3] = c


def rect(x0, y0, x1, y1, c):
    for y in range(max(0, int(y0)), min(H, int(y1))):
        hline(y, x0, x1, c)


def circle(cx, cy, r, c):
    r2 = r * r
    for y in range(max(0, cy - r), min(H, cy + r + 1)):
        dy = y - cy
        dx = int(math.sqrt(max(0, r2 - dy * dy)))
        hline(y, cx - dx, cx + dx + 1, c)


def ellipse(cx, cy, rx, ry, c):
    for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
        dy = (y - cy) / ry
        dx = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
        hline(y, cx - dx, cx + dx + 1, c)


def ring(cx, cy, r0, r1, c):
    """Filled annulus between radii r0 and r1."""
    for y in range(max(0, cy - r1), min(H, cy + r1 + 1)):
        dy = y - cy
        d1 = r1 * r1 - dy * dy
        if d1 < 0:
            continue
        dx1 = int(math.sqrt(d1))
        d0 = r0 * r0 - dy * dy
        if d0 <= 0:
            hline(y, cx - dx1, cx + dx1 + 1, c)
        else:
            dx0 = int(math.sqrt(d0))
            hline(y, cx - dx1, cx - dx0, c)
            hline(y, cx + dx0 + 1, cx + dx1 + 1, c)


def para(x0, y0, x1, y1, slant, c):
    """Parallelogram: rows from y0..y1, x range shifts by slant over the height."""
    for y in range(max(0, int(y0)), min(H, int(y1))):
        t = (y - y0) / max(1, (y1 - y0))
        shift = int(slant * t)
        hline(y, x0 + shift, x1 + shift, c)


# ------------------------------------------------------- deterministic rng
_seed = 20261205


def rnd():
    global _seed
    _seed = (1103515245 * _seed + 12345) & 0x7FFFFFFF
    return _seed


def speckle(cx, cy, rx, ry, n, colors):
    """Scatter n single pixels in an ellipse, for food texture."""
    for _ in range(n):
        a = (rnd() % 6283) / 1000.0
        rr = (rnd() % 1000) / 1000.0
        x = int(cx + math.cos(a) * rx * math.sqrt(rr))
        y = int(cy + math.sin(a) * ry * math.sqrt(rr))
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            buf[i:i + 3] = colors[rnd() % len(colors)]


# ------------------------------------------------------------------- font
# 5x7 bitmap font, rows as 5-char strings, '#' = ink.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    ',': ("00000", "00000", "00000", "00000", "00100", "00100", "01000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_text(text, x, y, scale, c):
    """Draw text with the 5x7 font; returns the width in pixels."""
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == '1':
                    rect(cx + col * scale, y + row * scale,
                         cx + (col + 1) * scale, y + (row + 1) * scale, c)
        cx += 6 * scale
    return cx - x - scale


# ------------------------------------------------------------------- scene
def draw_table():
    top = (146, 102, 62)
    bottom = (96, 62, 36)
    for y in range(H):
        t = y / (H - 1)
        hline(y, 0, W, mix(top, bottom, t))
    # (no radial glow: stepped ellipses band visibly against the gradient)
    # plank seams
    for x in (256, 512, 768):
        vline(x, 0, H, C(84, 54, 32))
        vline(x + 2, 0, H, C(118, 82, 50))
    # wood grain streaks (deterministic)
    for _ in range(240):
        y = rnd() % H
        x = rnd() % W
        ln = 30 + rnd() % 120
        t = y / (H - 1)
        base = mix(top, bottom, t)
        dark = (max(0, base[0] - 26), max(0, base[1] - 18), max(0, base[2] - 12))
        hline(y, x, x + ln, C(*dark))


def draw_plate():
    # soft shadow under the plate
    ellipse(532, 500, 348, 330, C(74, 48, 28))
    ellipse(528, 496, 342, 324, C(82, 54, 32))
    # rim and well
    circle(512, 472, 332, C(238, 234, 226))
    ring(512, 472, 324, 332, C(206, 176, 118))   # thin gold rim line
    circle(512, 472, 322, C(250, 248, 243))
    ring(512, 472, 288, 296, C(226, 221, 212))   # well groove
    circle(512, 472, 288, C(252, 250, 245))
    # light kiss on the rim, top-left
    for r, col in ((318, (255, 255, 250)), (310, (252, 250, 246))):
        for y in range(472 - r, 472 - r + 60):
            dy = y - 472
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            hline(y, 512 - dx, 512 - dx + 26, C(*col))


def draw_toast():
    # two golden soldiers, top-left of the plate, tucked beside the egg
    for (x0, y0, x1, y1, slant) in ((208, 236, 338, 366, 26),
                                    (254, 282, 384, 412, 26)):
        para(x0, y0, x1, y1, slant, C(176, 114, 54))          # crust
        para(x0 + 10, y0 + 10, x1 - 10, y1 - 10, slant, C(236, 196, 116))  # crumb
        # toast marks
        ellipse((x0 + x1) // 2 + slant // 2, (y0 + y1) // 2, 34, 20, C(214, 164, 84))
        ellipse((x0 + x1) // 2 + slant // 2, (y0 + y1) // 2, 22, 12, C(226, 182, 98))
    # melting butter pat on the front slice
    para(272, 312, 326, 348, 6, C(250, 208, 74))
    para(276, 316, 322, 330, 6, C(255, 228, 120))
    speckle(299, 330, 26, 14, 24, [C(250, 208, 74), C(255, 228, 120)])


def draw_bacon():
    # two wavy rashers down the right side of the plate
    for (x_base, y0, y1, phase) in ((668, 316, 516, 0.0), (716, 330, 530, 1.4)):
        for y in range(y0, y1):
            t = (y - y0) / (y1 - y0)
            wave = int(14 * math.sin(t * 9.0 + phase))
            hline(y, x_base + wave - 15, x_base + wave + 15, C(148, 58, 38))
            hline(y, x_base + wave - 5, x_base + wave + 5, C(214, 138, 96))
        # crisped edges
        for y in range(y0, y1, 7):
            t = (y - y0) / (y1 - y0)
            wave = int(14 * math.sin(t * 9.0 + phase))
            hline(y, x_base + wave - 15, x_base + wave - 12, C(96, 34, 22))
            hline(y, x_base + wave + 12, x_base + wave + 15, C(96, 34, 22))


def draw_tomato(cx, cy, r):
    circle(cx, cy, r, C(196, 52, 36))          # skin
    circle(cx, cy, r - 7, C(222, 84, 52))      # flesh
    circle(cx, cy, r - 18, C(238, 120, 78))    # juicy centre
    for (dx, dy) in ((-16, -8), (14, -12), (0, 16), (-6, 12), (16, 8)):
        ellipse(cx + dx, cy + dy, 7, 5, C(250, 170, 120))   # seed pockets
    ellipse(cx - r // 3, cy - r // 2, 16, 8, C(255, 200, 150))  # gloss


def draw_mushroom(cx, cy, r):
    ellipse(cx, cy + 8, 10, 14, C(214, 182, 132))   # stem
    ellipse(cx, cy, r, r // 2 + 4, C(186, 146, 96))   # cap
    ellipse(cx, cy - 4, r - 8, r // 2 - 2, C(206, 168, 116))
    ellipse(cx, cy + r // 3, r - 14, 5, C(120, 88, 58))  # gills
    ellipse(cx - r // 3, cy - r // 4, 10, 5, C(232, 198, 150))  # gloss


def draw_avocado():
    # a fan of four slices, top-right of the plate
    greens = [(96, 138, 52), (126, 164, 66), (156, 188, 84), (186, 208, 104)]
    for i, col in enumerate(greens):
        cx = 690 + i * 34
        cy = 300 + (i % 2) * 14
        ellipse(cx, cy, 30, 52, C(*col))
        ellipse(cx, cy, 18, 38, C(min(255, col[0] + 34), min(255, col[1] + 30),
                                   min(255, col[2] + 22)))


def draw_egg():
    ex, ey = 470, 430
    # crisped golden edge, then the white with a frilled outline
    ellipse(ex, ey, 166, 130, C(232, 204, 148))
    ellipse(ex, ey, 158, 122, C(253, 250, 240))
    for (bx, by, br) in ((606, 382, 46), (566, 540, 48),
                         (376, 356, 44), (612, 500, 40)):
        circle(bx, by, br, C(253, 250, 240))
    # the yolk: deep orange rim to a bright glossy centre
    for r, col in ((66, (216, 108, 16)), (58, (238, 138, 24)),
                   (48, (248, 164, 32)), (36, (252, 188, 54)),
                   (24, (255, 208, 88))):
        circle(ex, ey - 4, r, C(*col))
    # gloss on the yolk and the white
    ellipse(ex - 26, ey - 28, 26, 13, C(255, 236, 180))
    ellipse(ex - 22, ey - 26, 12, 6, C(255, 250, 220))
    ellipse(ex - 90, ey - 60, 34, 12, C(255, 255, 252))
    ellipse(ex + 70, ey + 44, 28, 10, C(250, 246, 236))
    speckle(ex, ey, 150, 110, 60, [C(250, 246, 236), C(244, 238, 226)])


def draw_garnish():
    # chopped herbs
    for (x, y) in ((392, 356), (540, 372), (586, 470), (430, 540), (508, 330),
                   (360, 640), (700, 640), (660, 700), (300, 320), (740, 420)):
        ellipse(x, y, 7, 3, C(56, 110, 44))
        ellipse(x + 3, y + 2, 5, 2, C(74, 134, 56))
    # chilli flakes
    for (x, y) in ((452, 470), (520, 500), (392, 452), (560, 420), (300, 700)):
        ellipse(x, y, 4, 3, C(178, 52, 28))
    # flaky salt
    for (x, y) in ((420, 400), (500, 452), (380, 500), (600, 440), (340, 580)):
        ellipse(x, y, 3, 2, C(255, 255, 250))


def draw_steam():
    # delicate wisps rising off the hot egg, thin so they read as steam
    for (x_base, phase) in ((440, 0.0), (488, 1.1), (534, 2.2)):
        for y in range(248, 312):
            t = (312 - y) / 64.0
            wave = int(7 * math.sin(t * 6.0 + phase))
            width = max(2, int(6 * (1.0 - t * 0.4)))
            hline(y, x_base + wave - width, x_base + wave + width,
                  C(238, 230, 218))


def draw_caption():
    rect(0, 946, W, H, C(46, 32, 22))
    hline(946, 0, W, C(200, 170, 110))
    hline(947, 0, W, C(200, 170, 110))
    text = "ONE EGG, ONE LEGENDARY BREAKFAST"
    width = len(text) * 6 * 3 - 3
    draw_text(text, (W - width) // 2, 974, 3, C(245, 234, 208))


def draw_scene():
    draw_table()
    draw_plate()
    draw_toast()
    draw_bacon()
    draw_tomato(348, 656, 54)
    draw_tomato(452, 700, 48)
    draw_mushroom(648, 636, 36)
    draw_mushroom(716, 596, 30)
    draw_mushroom(686, 706, 32)
    draw_avocado()
    draw_egg()
    draw_garnish()
    draw_steam()
    draw_caption()


# ---------------------------------------------------------------------- png
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(path):
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: None
        raw += buf[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", ihdr)
           + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(outdir, exist_ok=True)
    draw_scene()
    path = os.path.join(outdir, "entry.png")
    size = write_png(path)
    print(f"wrote {path} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
