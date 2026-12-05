#!/usr/bin/env python3
"""make.fun bounty entry: "Sum up 4 December's world news in one image".

Renders a deterministic 1024x1024 PNG poster using ONLY the Python standard
library (zlib for PNG compression, struct/binascii for chunk framing).
No external images, no external fonts: text uses an embedded 5x7 bitmap
font, icons are drawn with primitive shapes.

Output: /output/entry.png (created if missing) plus a preview copy
entry.png next to this script. Running the program twice produces
byte-identical output (no timestamps, no randomness, fixed zlib level).
"""

import binascii
import os
import struct
import sys
import zlib

WIDTH = 1024
HEIGHT = 1024

# ---------------------------------------------------------------- palette --
NAVY = (15, 32, 56)        # header band / headline text
WHITE = (255, 255, 255)
GOLD = (201, 162, 39)      # header rule
INK = (26, 26, 26)         # headline text on light rows
GREY = (51, 58, 69)        # summary text
ROW_BG = (242, 245, 249)   # story row background
ACCENTS = [
    (176, 58, 46),         # 1 Russia / nuclear blast - red
    (202, 111, 30),        # 2 Papua / unrest        - orange
    (31, 97, 141),         # 3 USA / F-16           - blue
    (30, 132, 73),         # 4 Gaza / force         - green
]

# ------------------------------------------------------------- 5x7 font ---
# Each glyph: 7 rows of 5 bits, '1' = pixel on. ASCII uppercase + digits
# + space , ; - . only the characters actually used in the poster.
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'D': ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'J': ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'Q': ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'V': ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    'W': ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    'X': ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    'Y': ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '2': ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    '3': ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '5': ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    '6': ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    '7': ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    '8': ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    '9': ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    ' ': ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    ',': ["00000", "00000", "00000", "00000", "01100", "00100", "01000"],
    ';': ["00000", "01100", "01100", "00000", "01100", "00100", "01000"],
    '-': ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    '.': ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
}

CHAR_W = 5
CHAR_H = 7
CHAR_ADV = 6  # advance per character, in font units


def text_width(text, scale):
    return len(text) * CHAR_ADV * scale - scale  # no trailing gap


# ------------------------------------------------------------------ canvas --
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.w, x1)
        y1 = min(self.h, y1)
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def line(self, x0, y0, x1, y1, color, thick=1):
        """Bresenham line with square brush of width `thick`."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        r = thick // 2
        while True:
            for ox in range(-r, r + 1):
                for oy in range(-r, r + 1):
                    self.set(x0 + ox, y0 + oy, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def fill_circle(self, cx, cy, r, color):
        for dy in range(-r, r + 1):
            half = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - half, cy + dy, cx + half + 1, cy + dy + 1, color)

    def fill_semicircle_up(self, cx, cy, r, color):
        """Filled upper half of a circle centred at (cx, cy)."""
        for dy in range(-r, 1):
            half = int((r * r - dy * dy) ** 0.5)
            self.fill_rect(cx - half, cy + dy, cx + half + 1, cy + dy + 1, color)

    def draw_char(self, x, y, ch, scale, color):
        glyph = FONT[ch]
        for row in range(CHAR_H):
            bits = glyph[row]
            for col in range(CHAR_W):
                if bits[col] == '1':
                    self.fill_rect(x + col * scale, y + row * scale,
                                   x + (col + 1) * scale, y + (row + 1) * scale,
                                   color)

    def draw_text(self, x, y, text, scale, color):
        cx = x
        for ch in text:
            if ch not in FONT:
                raise ValueError("unsupported character in poster text: %r" % ch)
            self.draw_char(cx, y, ch, scale, color)
            cx += CHAR_ADV * scale
        return cx


def wrap_text(text, scale, max_width):
    """Greedy word wrap; returns a list of lines fitting max_width px."""
    words = text.split(' ')
    lines = []
    cur = ''
    for word in words:
        trial = word if not cur else cur + ' ' + word
        if text_width(trial, scale) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------ icons ---
def draw_mine(c, cx, cy, color):
    """Sea mine: spiked circle (story 1)."""
    c.fill_circle(cx, cy, 15, color)
    for k in range(8):
        ang = k * 3.141592653589793 / 4.0
        x0 = int(cx + 15 * _cos(ang))
        y0 = int(cy + 15 * _sin(ang))
        x1 = int(cx + 25 * _cos(ang))
        y1 = int(cy + 25 * _sin(ang))
        c.line(x0, y0, x1, y1, color, thick=4)
    c.fill_circle(cx, cy, 4, WHITE)


def draw_blast(c, cx, cy, color):
    """Explosion starburst (story 2)."""
    for k in range(8):
        ang = k * 3.141592653589793 / 4.0
        x1 = int(cx + 24 * _cos(ang))
        y1 = int(cy + 24 * _sin(ang))
        c.line(cx, cy, x1, y1, color, thick=5)
    c.fill_circle(cx, cy, 9, color)


def draw_dome(c, cx, cy, color):
    """Capitol dome: dome + columns + base (story 3)."""
    c.fill_semicircle_up(cx, cy, 20, color)
    c.fill_rect(cx - 3, cy - 30, cx + 4, cy - 18, color)   # finial
    for dx in (-15, -5, 5):
        c.fill_rect(cx + dx, cy + 2, cx + dx + 6, cy + 16, color)
    c.fill_rect(cx - 22, cy + 16, cx + 23, cy + 22, color)  # base


def draw_waves(c, cx, cy, color):
    """Three flood waves (story 4)."""
    pattern = [0, 4, 8, 4, 0, -4, -8, -4]
    for row in range(3):
        yb = cy - 14 + row * 14
        prev = None
        for i in range(13):
            x = cx - 24 + i * 4
            y = yb + pattern[i % 8]
            if prev is not None:
                c.line(prev[0], prev[1], x, y, color, thick=4)
            prev = (x, y)


def draw_flame(c, cx, cy, color):
    """Flame: droplet of two stacked circles (story 2)."""
    c.fill_circle(cx, cy + 10, 13, color)
    c.fill_circle(cx, cy - 6, 8, color)


def draw_jet(c, cx, cy, color):
    """Jet, top view: fuselage, swept wings, tail (story 3)."""
    c.line(cx, cy - 24, cx, cy + 22, color, thick=6)        # fuselage
    c.line(cx - 24, cy + 8, cx + 24, cy + 8, color, thick=5)   # main wings
    c.line(cx - 12, cy + 18, cx + 12, cy + 18, color, thick=4)  # tail wings
    c.fill_circle(cx, cy - 24, 4, color)  # nose


def _cos(a):
    # cos via table-free Taylor-free approximation is overkill; use math.
    import math
    return math.cos(a)


def _sin(a):
    import math
    return math.sin(a)


# ------------------------------------------------------------------- poster --
STORIES = [
    {
        "num": "1",
        "headline": "RUSSIAN NUCLEAR BLAST KILLS 5",
        "summary": "FIRE AT THE FEDERAL NUCLEAR CENTRE IN SAROV KILLED 5 STAFF; RADIATION LEVELS NORMAL",
        "icon": draw_blast,
    },
    {
        "num": "2",
        "headline": "PAPUA UNREST TOLL HITS 62",
        "summary": "AT LEAST 62 DEAD IN DAYS OF UNREST ACROSS INDONESIAS PAPUA REGION; 11,111 DISPLACED",
        "icon": draw_flame,
    },
    {
        "num": "3",
        "headline": "US F-16 DOWN OVER HORMUZ",
        "summary": "JET WENT DOWN OVER THE STRAIT OF HORMUZ; PILOT RESCUED BY DRONE BOAT, IN GREAT SHAPE",
        "icon": draw_jet,
    },
    {
        "num": "4",
        "headline": "GAZA FORCE MAY ENTER IN A MONTH",
        "summary": "INTERNATIONAL STABILISATION FORCE COULD ENTER GAZA WITHIN 30-60 DAYS, STARTING IN RAFAH",
        "icon": draw_dome,
    },
]


def render():
    c = Canvas(WIDTH, HEIGHT, WHITE)

    # ---- header band ------------------------------------------------------
    c.fill_rect(0, 0, WIDTH, 200, NAVY)
    date = "FRIDAY 4 DECEMBER 2026"
    c.draw_text((WIDTH - text_width(date, 5)) // 2, 48, date, 5, WHITE)
    c.fill_rect((WIDTH - 560) // 2, 112, (WIDTH + 560) // 2, 117, GOLD)
    sub = "WORLD NEWS IN ONE IMAGE"
    c.draw_text((WIDTH - text_width(sub, 4)) // 2, 136, sub, 4, WHITE)

    # ---- story rows -------------------------------------------------------
    row_y = 216
    row_h = 196
    gap = 8
    text_x = 122
    text_w = 780  # leaves room for the icon at the right edge
    for i, s in enumerate(STORIES):
        y0 = row_y + i * (row_h + gap)
        accent = ACCENTS[i]
        c.fill_rect(24, y0, 1000, y0 + row_h, ROW_BG)
        c.fill_rect(24, y0, 36, y0 + row_h, accent)
        # number badge
        bx, by = 78, y0 + 56
        c.fill_circle(bx, by, 30, accent)
        num = s["num"]
        c.draw_text(bx - text_width(num, 4) // 2, by - 14, num, 4, WHITE)
        # headline + summary
        c.draw_text(text_x, y0 + 26, s["headline"], 4, INK)
        lines = wrap_text(s["summary"], 3, text_w)
        ly = y0 + 78
        for line in lines:
            c.draw_text(text_x, ly, line, 3, GREY)
            ly += 30
        # icon, right edge, vertically centred on the row
        s["icon"](c, 958, y0 + row_h // 2, accent)

    return c


# ---------------------------------------------------------------------- PNG --
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(canvas):
    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(canvas.h):
        raw.append(0)  # filter: None
        start = y * canvas.w * 3
        raw += canvas.px[start:start + canvas.w * 3]
    idat = zlib.compress(bytes(raw), 9)  # fixed level -> deterministic
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", idat)
    png += _chunk(b"IEND", b"")
    return png


def main():
    png = encode_png(render())
    out_dir = "/output"
    os.makedirs(out_dir, exist_ok=True)
    main_path = os.path.join(out_dir, "entry.png")
    with open(main_path, "wb") as f:
        f.write(png)
    # preview copy next to this script
    here = os.path.dirname(os.path.abspath(__file__))
    preview_path = os.path.join(here, "entry.png")
    with open(preview_path, "wb") as f:
        f.write(png)
    print("wrote %s (%d bytes)" % (main_path, len(png)))
    print("wrote %s (%d bytes)" % (preview_path, len(png)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
