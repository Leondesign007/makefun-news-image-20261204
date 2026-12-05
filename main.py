#!/usr/bin/env python3
"""Friday 4 December 2026: world news in one image.

Pure Python 3.13 standard library only. Renders a 1024x1024 PNG using a
hand-built 5x7 bitmap font and icons drawn from primitive shapes.
Deterministic: running it twice produces byte-identical output.
"""

import math
import struct
import zlib

W, H = 1024, 1024

# Colours as (R, G, B).
BG = (13, 22, 38)
PANEL = (18, 30, 52)
WHITE = (255, 255, 255)
GREY = (199, 210, 224)
AMBER = (255, 176, 32)
ORANGE = (255, 122, 69)
BLUE = (88, 166, 255)
GREEN = (62, 207, 142)

# 5x7 bitmap font, composed here. Each glyph is 7 rows of 5 cells.
# Only the characters the poster uses are needed: A-Z, 0-9, space , ; - .
FONT = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ",": (".....", ".....", ".....", ".....", ".....", "..##.", "..#.."),
    ";": (".....", "..#..", ".....", ".....", ".....", "..##.", "..#.."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".....", "..##."),
}


class Canvas:
    """An RGB pixel buffer with primitive drawing operations."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg)) * (w * h)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def fill_rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            if 0 <= yy < self.h:
                x0 = max(x, 0)
                x1 = min(x + w, self.w)
                if x0 < x1:
                    i = (yy * self.w + x0) * 3
                    self.px[i:i + (x1 - x0) * 3] = bytes(c) * (x1 - x0)

    def fill_circle(self, cx, cy, r, c, y0=None, y1=None):
        for yy in range(cy - r, cy + r + 1):
            if y0 is not None and yy < y0:
                continue
            if y1 is not None and yy > y1:
                continue
            dx = int(math.isqrt(max(0, r * r - (yy - cy) * (yy - cy))))
            self.fill_rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def line(self, x0, y0, x1, y1, c, w=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.fill_rect(x0 - w // 2, y0 - w // 2, w, w, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def fill_triangle(self, p0, p1, p2, c):
        def edge_xs(xa, ya, xb, yb, y):
            if ya == yb:
                return [xa, xb] if y == ya else []
            if min(ya, yb) <= y <= max(ya, yb):
                return [xa + (xb - xa) * (y - ya) / (yb - ya)]
            return []

        ys = [p[1] for p in (p0, p1, p2)]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            for (xa, ya), (xb, yb) in ((p0, p1), (p1, p2), (p0, p2)):
                xs += edge_xs(xa, ya, xb, yb, y)
            if len(xs) >= 2:
                xa, xb = int(min(xs)), int(max(xs))
                self.fill_rect(xa, y, xb - xa + 1, 1, c)


def text_w(s, scale):
    return len(s) * 6 * scale


def draw_text(cv, x, y, s, scale, color):
    cx = x
    for ch in s:
        glyph = FONT.get(ch)
        if glyph is None:
            raise ValueError("unsupported character: %r" % ch)
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "#":
                    cv.fill_rect(cx + col * scale, y + row * scale,
                                 scale, scale, color)
        cx += 6 * scale


def _chunk(typ, data):
    return (struct.pack(">I", len(data)) + typ + data +
            struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF))


def write_png(cv, path):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) +
           _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def wrap(text, width):
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            if not line:
                line = word
            elif len(line) + 1 + len(word) <= width:
                line += " " + word
            else:
                lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines


def draw_icon_blast(cv, cx, cy, c):
    for k in range(8):
        a = math.radians(k * 45)
        x0 = cx + int(30 * math.cos(a))
        y0 = cy + int(30 * math.sin(a))
        x1 = cx + int(56 * math.cos(a))
        y1 = cy + int(56 * math.sin(a))
        px, py = -math.sin(a), math.cos(a)
        cv.fill_triangle((x1, y1),
                         (int(x0 + 9 * px), int(y0 + 9 * py)),
                         (int(x0 - 9 * px), int(y0 - 9 * py)), c)
    cv.fill_circle(cx, cy, 30, c)
    cv.fill_circle(cx, cy, 17, BG)
    cv.fill_circle(cx, cy, 8, c)


def draw_icon_pin(cv, cx, cy, c):
    cv.fill_circle(cx, cy - 8, 26, c)
    cv.fill_triangle((cx - 23, cy + 6), (cx + 23, cy + 6), (cx, cy + 52), c)
    cv.fill_circle(cx, cy - 8, 10, BG)


def draw_icon_jet(cv, cx, cy, c):
    cv.fill_triangle((cx, cy - 54), (cx - 13, cy + 26), (cx + 13, cy + 26), c)
    cv.fill_triangle((cx - 6, cy - 6), (cx - 54, cy + 34), (cx - 6, cy + 26), c)
    cv.fill_triangle((cx + 6, cy - 6), (cx + 54, cy + 34), (cx + 6, cy + 26), c)
    cv.fill_triangle((cx - 12, cy + 26), (cx - 26, cy + 48), (cx - 4, cy + 30), c)
    cv.fill_triangle((cx + 12, cy + 26), (cx + 26, cy + 48), (cx + 4, cy + 30), c)
    cv.fill_circle(cx, cy - 22, 5, BG)


def draw_icon_dome(cv, cx, cy, c):
    cv.fill_circle(cx, cy + 8, 40, c, y0=cy - 32, y1=cy + 8)
    cv.fill_rect(cx - 40, cy + 8, 80, 42, c)
    cv.fill_rect(cx - 8, cy + 22, 16, 28, BG)
    cv.line(cx, cy - 32, cx, cy - 56, c, 4)
    cv.fill_triangle((cx, cy - 56), (cx, cy - 44), (cx + 22, cy - 50), c)


STORIES = [
    ("RUSSIAN NUCLEAR BLAST KILLS 5",
     "FIRE AND BLAST AT THE FEDERAL NUCLEAR CENTER IN SAROV KILLED FIVE "
     "STAFF. RADIATION LEVELS NORMAL; NO THREAT TO THE PUBLIC.",
     ORANGE, draw_icon_blast),
    ("PAPUA UNREST TOLL 62",
     "UNREST IN PAPUA, INDONESIA, KILLED 62, INCLUDING 39 IN WAMENA; "
     "69 INJURED AND 11,111 DISPLACED.",
     AMBER, draw_icon_pin),
    ("US F-16 DOWN OVER HORMUZ",
     "A US F-16 WENT DOWN OVER THE STRAIT OF HORMUZ; THE PILOT WAS "
     "RESCUED BY A DRONE BOAT AND IS IN GREAT SHAPE. CAUSE UNCLEAR.",
     BLUE, draw_icon_jet),
    ("GAZA FORCE IN 30-60 DAYS",
     "AN INTERNATIONAL STABILISATION FORCE COULD ENTER GAZA WITHIN 30 TO "
     "60 DAYS, STARTING IN RAFAH.",
     GREEN, draw_icon_dome),
]


def main():
    cv = Canvas(W, H, BG)
    h1 = "FRIDAY 4 DECEMBER 2026"
    h2 = "WORLD NEWS IN ONE IMAGE"
    draw_text(cv, (W - text_w(h1, 5)) // 2, 30, h1, 5, WHITE)
    draw_text(cv, (W - text_w(h2, 4)) // 2, 82, h2, 4, AMBER)
    cv.fill_rect(48, 132, W - 96, 3, AMBER)
    y = 160
    for headline, summary, color, icon in STORIES:
        cv.fill_rect(48, y, W - 96, 188, PANEL)
        cv.fill_rect(48, y, 8, 188, color)
        icon(cv, 128, y + 94, color)
        draw_text(cv, 212, y + 22, headline, 4, WHITE)
        ly = y + 66
        for line in wrap(summary, 42):
            draw_text(cv, 212, ly, line, 3, GREY)
            ly += 27
        y += 188 + 12
    cv.fill_rect(48, 976, W - 96, 4, AMBER)
    write_png(cv, "entry.png")


if __name__ == "__main__":
    main()
