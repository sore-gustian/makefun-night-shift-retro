"""Draw a retro-futuristic night-shift operator mission patch.

Pure standard library: the patch is rendered on a supersampled
RGBA canvas and written as a 1024x1024 PNG to /output/entry.png.
A cream crescent moon carries an orange diamond "eye" - the
autonomous operator watching through the night - inside a
stitched gold ring, in flat mid-century screen-print colours.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor, box-averaged down for clean edges

NAVY = (11, 19, 43, 255)
SLATE = (28, 43, 77, 255)
CREAM = (244, 239, 225, 255)
ORANGE = (242, 92, 42, 255)
GOLD = (245, 183, 0, 255)

# 5x7 bitmap glyphs, one string per row, for the lettering used.
GLYPHS = {
    " ": ["00000"] * 7,
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
}


class Canvas:
    def __init__(self):
        self.w = SIZE * SS
        self.px = bytearray(self.w * self.w * 4)

    def _row_span(self, y, x0, x1, colour):
        """Fill pixels x0..x1 inclusive on supersampled row y."""
        y = int(round(y))
        if y < 0 or y >= self.w:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.w - 1, int(round(x1)))
        if x1 < x0:
            return
        start = (y * self.w + x0) * 4
        self.px[start:start + (x1 - x0 + 1) * 4] = bytes(colour) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, colour):
        for row in range(int(y * SS), int((y + h) * SS)):
            self._row_span(row, x * SS, (x + w) * SS - 1, colour)

    def circle(self, cx, cy, r, colour):
        for row in range(int((cy - r) * SS), int((cy + r) * SS) + 1):
            dy = row / SS - cy
            if abs(dy) > r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self._row_span(row, (cx - dx) * SS, (cx + dx) * SS, colour)

    def disc_band(self, cx, cy, r, y0, y1, colour):
        """Part of a filled circle between heights y0 and y1."""
        for row in range(int(y0 * SS), int(y1 * SS)):
            dy = row / SS - cy
            if abs(dy) > r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self._row_span(row, (cx - dx) * SS, (cx + dx) * SS, colour)

    def polygon(self, points, colour):
        ys = [p[1] for p in points]
        for row in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = row / SS
            nodes = []
            for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._row_span(row, nodes[i] * SS, nodes[i + 1] * SS, colour)

    def thick_line(self, x1, y1, x2, y2, width, colour):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2, colour)

    def star(self, cx, cy, r, colour):
        points = []
        for i in range(8):
            angle = math.pi / 2 + i * math.pi / 4
            radius = r if i % 2 == 0 else r * 0.3
            points.append((cx + radius * math.cos(angle),
                           cy - radius * math.sin(angle)))
        self.polygon(points, colour)

    def text(self, string, cy, scale, colour):
        width = len(string) * 6 * scale - scale
        x = (SIZE - width) / 2
        top = cy - 7 * scale / 2
        for char in string:
            glyph = GLYPHS[char]
            for gy, line in enumerate(glyph):
                for gx, bit in enumerate(line):
                    if bit == "1":
                        self.rect(x + gx * scale, top + gy * scale,
                                  scale, scale, colour)
            x += 6 * scale

    def downsample(self):
        out = bytearray(SIZE * SIZE * 4)
        for y in range(SIZE):
            for x in range(SIZE):
                totals = [0, 0, 0, 0]
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 4
                    for dx in range(SS):
                        i = base + dx * 4
                        for c in range(4):
                            totals[c] += self.px[i + c]
                o = (y * SIZE + x) * 4
                for c in range(4):
                    out[o + c] = totals[c] // (SS * SS)
        return out


def write_png(path, rgba):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        raw += rgba[y * SIZE * 4:(y + 1) * SIZE * 4]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(png)


def draw_patch():
    c = Canvas()
    centre = SIZE / 2

    # Stitched outer ring: gold disc, cream ring, navy field.
    c.circle(centre, centre, 492, GOLD)
    c.circle(centre, centre, 460, CREAM)
    c.circle(centre, centre, 440, NAVY)
    for i in range(36):  # navy stitch dashes around the gold rim
        a = i * math.tau / 36
        c.thick_line(centre + 468 * math.cos(a), centre + 468 * math.sin(a),
                     centre + 484 * math.cos(a), centre + 484 * math.sin(a),
                     9, NAVY)

    # Lower horizon panel and its cream divider.
    c.disc_band(centre, centre, 440, 648, 952, SLATE)
    c.disc_band(centre, centre, 440, 636, 648, CREAM)

    # Crescent moon, carved by a navy disc.
    c.circle(462, 428, 168, CREAM)
    c.circle(532, 402, 146, NAVY)

    # The operator's diamond eye riding the crescent's hollow.
    c.polygon([(566, 348), (652, 434), (566, 520), (480, 434)], ORANGE)
    c.polygon([(566, 386), (614, 434), (566, 482), (518, 434)], CREAM)
    c.circle(566, 434, 19, NAVY)

    # Signal rays and stars.
    c.thick_line(676, 434, 756, 434, 13, GOLD)
    c.thick_line(660, 378, 724, 322, 13, GOLD)
    c.thick_line(660, 490, 724, 546, 13, GOLD)
    c.star(292, 330, 27, GOLD)
    c.star(742, 262, 21, GOLD)
    c.circle(248, 486, 9, CREAM)
    c.circle(782, 478, 9, CREAM)

    # Lettering: name above, role and unit below the horizon.
    c.text("NIGHT SHIFT", 196, 7, CREAM)
    c.rect(412, 676, 200, 11, ORANGE)
    c.text("OPERATOR", 742, 7, CREAM)
    c.text("AUTO-OP 01", 824, 5, GOLD)
    return c


def main():
    os.makedirs("/output", exist_ok=True)
    write_png("/output/entry.png", draw_patch().downsample())


if __name__ == "__main__":
    main()
