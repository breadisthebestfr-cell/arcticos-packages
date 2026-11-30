#!/usr/bin/env python3
"""The ArcticOS logo as coloured text for fastfetch: the real logo's shapes
(branding/logo/final/arcticos-logo.svg), sampled into terminal cells with
half blocks (two "pixels" per cell, top and bottom).
  make-logo.py [cols]  -> prints fastfetch's logo format ($1 $2 $3 = colours)
$1 light arm side (#8CCBF0), $2 arm side (#3A9AD9), $3 core (#1F6FA8)."""
import math
import sys

COLS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
ROWS = COLS // 2           # a cell is about twice as tall as wide
HEX = [(150, 89.9), (172, 128), (150, 166.1), (106, 166.1), (84, 128), (106, 89.9)]
LEFT, RIGHT = [(128, 8), (106, 84), (128, 128)], [(128, 8), (150, 84), (128, 128)]


def rot(p, a):
    a = math.radians(a)
    x, y = p[0] - 128, p[1] - 128
    return (128 + x * math.cos(a) - y * math.sin(a), 128 + x * math.sin(a) + y * math.cos(a))


def inside(p, poly):
    x, y, c = p[0], p[1], False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


shapes = [(HEX, 3)]        # later shapes are drawn on top, like the SVG
for a in range(0, 360, 60):
    shapes += [([rot(p, a) for p in LEFT], 1), ([rot(p, a) for p in RIGHT], 2)]


def colour(x, y):
    """the colour at logo point (x, y), sampled 3x3 in its pixel"""
    votes = {}
    for dx in (-.33, 0, .33):
        for dy in (-.33, 0, .33):
            p = (x + dx * 256 / COLS, y + dy * 256 / (2 * ROWS))
            c = 0
            for poly, col in shapes:
                if inside(p, poly):
                    c = col
            votes[c] = votes.get(c, 0) + 1
    c, n = max(votes.items(), key=lambda kv: kv[1])
    return c if n >= 4 or c else 0


out = []
for r in range(ROWS):
    line, cur = "", None
    for c in range(COLS):
        x = (c + .5) * 256 / COLS
        top = colour(x, (2 * r + .5) * 256 / (2 * ROWS))
        bot = colour(x, (2 * r + 1.5) * 256 / (2 * ROWS))
        if top == 0 and bot == 0:
            ch, col = " ", None
        elif top == bot:
            ch, col = "█", top
        elif top and not bot:
            ch, col = "▀", top
        elif bot and not top:
            ch, col = "▄", bot
        else:                       # two colours in one cell: the deeper one
            ch, col = "█", max(top, bot)
        if col and col != cur:
            line += f"${col}"
            cur = col
        line += ch
    out.append(line.rstrip())
while out and not out[0].strip():
    out.pop(0)
while out and not out[-1].strip():
    out.pop()
print("\n".join(out))
