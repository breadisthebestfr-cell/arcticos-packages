#!/usr/bin/env python3
"""ArcticOS: draws the panel background of the Plasma style "ArcticOS".

Plasma draws a panel from named pieces of widgets/panel-background.svg:
  center, top, bottom, left, right, topleft, topright, bottomleft, bottomright
  hint-top-margin / -bottom- / -left- / -right-   (space around the panel's contents)
The corners keep their size, the rest is stretched, so the corner pieces
make the rounding. Plasma 6.8 first looks for the same pieces with the
panel's side in front: "north-" (a panel at the top) and "south-" (at the
bottom), so the top bar and the dock can have different corners and glass:
  top bar (north-): 12 px corners, white 72 % glass   (design: Desktop 1 v2,
                    border-radius 12px, rgba(255,255,255,0.72))
  dock (south-):    16 px corners, white 60 % glass   (design: border-radius
                    24px, rgba(255,255,255,0.6); look round 3, owner
                    2026-11-30: the dock is thinner, 46 px on screen, and 24 px corners
                    on it made a pill, "a sausage": 16 px)
  anything else:    12 px corners, like the top bar
Both have the design's 1 px white edge (rgba(255,255,255,0.95)). KWin blurs
what is behind the panel in exactly this shape (Plasma takes the blur
outline from the picture), which is the frosting.

Three files, for Plasma's three cases:
  translucent/  KWin's blur is on (normal):  the design's glass
  widgets/      no blur (effects off):      much less see-through, still readable
  solid/        "opaque" panels:            solid Frost
Usage: make-panel.py <theme folder>      (only the Python standard library)
"""
import os
import sys

SNOW = "#FFFFFF"
FROST = "#F3F8FC"
LINE = "#E1EEF7"

# (prefix, corner radius, contents margins top/bottom, left/right)
PANELS = (("", 12, 2, 8), ("north-", 12, 2, 10), ("south-", 16, 6, 12))
# file -> (fill, opacity of the top bar, of the dock, edge colour, edge opacity)
VARIANTS = {
    "translucent/widgets/panel-background.svg": (SNOW, 0.72, 0.60, SNOW, 0.95),
    "widgets/panel-background.svg": (SNOW, 0.92, 0.90, SNOW, 1.0),
    "solid/widgets/panel-background.svg": (FROST, 1.0, 1.0, LINE, 1.0),
}


def pieces(prefix, f, fill, fill_op, edge, edge_op, mt, ml, ox, oy):
    """The 9 pieces + 4 margin hints of one rounded panel, drawn at (ox, oy)."""
    s = []
    fp = f'fill="{fill}" fill-opacity="{fill_op:g}"'
    bw = 1.0

    def add(name, body):
        s.append(f'<g id="{prefix}{name}">{body}</g>')

    def corner(name, c, a, b):
        body = (f'<path {fp} d="M{c[0]:g},{c[1]:g} L{a[0]:g},{a[1]:g} '
                f'A{f:g},{f:g} 0 0 1 {b[0]:g},{b[1]:g} Z"/>')
        # the 1 px edge: a filled ring between radius f and f - 1, not a
        # stroke. Qt counts a stroke's width into the piece's size (24.5 px
        # for a 24 px corner), so KSvg shrank the corner to fit and its inner
        # edges faded: the hairline seams of round 2.
        ri = f - bw
        a2 = (c[0] + (a[0] - c[0]) * ri / f, c[1] + (a[1] - c[1]) * ri / f)
        b2 = (c[0] + (b[0] - c[0]) * ri / f, c[1] + (b[1] - c[1]) * ri / f)
        body += (f'<path fill="{edge}" fill-opacity="{edge_op:g}" '
                 f'd="M{a[0]:g},{a[1]:g} A{f:g},{f:g} 0 0 1 {b[0]:g},{b[1]:g} '
                 f'L{b2[0]:g},{b2[1]:g} A{ri:g},{ri:g} 0 0 0 {a2[0]:g},{a2[1]:g} Z"/>')
        add(name, body)

    x, y = ox, oy
    corner("topleft", (x + f, y + f), (x, y + f), (x + f, y))
    corner("topright", (x + 2 * f, y + f), (x + 2 * f, y), (x + 3 * f, y + f))
    corner("bottomright", (x + 2 * f, y + 2 * f), (x + 3 * f, y + 2 * f), (x + 2 * f, y + 3 * f))
    corner("bottomleft", (x + f, y + 2 * f), (x + f, y + 3 * f), (x, y + 2 * f))
    ep = f'fill="{edge}" fill-opacity="{edge_op:g}"'
    for name, rx, ry, lx, ly, lw, lh in (
            ("top", x + f, y, x + f, y, f, bw),
            ("bottom", x + f, y + 2 * f, x + f, y + 3 * f - bw, f, bw),
            ("left", x, y + f, x, y + f, bw, f),
            ("right", x + 2 * f, y + f, x + 3 * f - bw, y + f, bw, f)):
        add(name, f'<rect {fp} x="{rx:g}" y="{ry:g}" width="{f:g}" height="{f:g}"/>'
                  f'<rect {ep} x="{lx:g}" y="{ly:g}" width="{lw:g}" height="{lh:g}"/>')
    add("center", f'<rect {fp} x="{x + f:g}" y="{y + f:g}" width="{f:g}" height="{f:g}"/>')
    # the mask (solid, the same shape): Plasma and KWin take the blur area
    # from it. Without it they use the see-through pieces themselves and leave
    # hairline seams where the pieces meet (seen in the VM, 2026-11-29).
    solid = 'fill="#000000"'
    y = oy + 3 * f + 20             # drawn below the pieces (no transform: KSvg reads plain positions)
    mask = {"topleft": f'<path {solid} d="M{x + f:g},{y + f:g} L{x:g},{y + f:g} A{f:g},{f:g} 0 0 1 {x + f:g},{y:g} Z"/>',
            "topright": f'<path {solid} d="M{x + 2 * f:g},{y + f:g} L{x + 2 * f:g},{y:g} A{f:g},{f:g} 0 0 1 {x + 3 * f:g},{y + f:g} Z"/>',
            "bottomright": f'<path {solid} d="M{x + 2 * f:g},{y + 2 * f:g} L{x + 3 * f:g},{y + 2 * f:g} A{f:g},{f:g} 0 0 1 {x + 2 * f:g},{y + 3 * f:g} Z"/>',
            "bottomleft": f'<path {solid} d="M{x + f:g},{y + 2 * f:g} L{x + f:g},{y + 3 * f:g} A{f:g},{f:g} 0 0 1 {x:g},{y + 2 * f:g} Z"/>'}
    for name, rx, ry in (("top", x + f, y), ("bottom", x + f, y + 2 * f), ("left", x, y + f),
                         ("right", x + 2 * f, y + f), ("center", x + f, y + f)):
        mask[name] = f'<rect {solid} x="{rx:g}" y="{ry:g}" width="{f:g}" height="{f:g}"/>'
    for name, body in mask.items():
        s.append(f'<g id="mask-{prefix}{name}">{body}</g>')
    y = oy
    # margin hints: only their height (top/bottom) or width (left/right) counts
    hy = y + 3 * f + 4
    inv = 'fill="#000000" fill-opacity="0"'
    add("hint-top-margin", f'<rect {inv} x="{x}" y="{hy}" width="4" height="{mt}"/>')
    add("hint-bottom-margin", f'<rect {inv} x="{x + 6}" y="{hy}" width="4" height="{mt}"/>')
    add("hint-left-margin", f'<rect {inv} x="{x + 12}" y="{hy}" width="{ml}" height="4"/>')
    add("hint-right-margin", f'<rect {inv} x="{x + 14 + ml}" y="{hy}" width="{ml}" height="4"/>')
    return s


def main(theme):
    for rel, (fill, op_top, op_dock, edge, edge_op) in VARIANTS.items():
        body, ox = [], 0
        for prefix, f, mt, ml in PANELS:
            op = op_dock if prefix == "south-" else op_top
            body += pieces(prefix, f, fill, op, edge, edge_op, mt, ml, ox, 0)
            ox += 3 * f + 2 * ml + 30
        # stretch the edges instead of repeating them
        body.append('<rect id="hint-stretch-borders" fill="#000000" fill-opacity="0" '
                    f'x="{ox}" y="0" width="4" height="4"/>')
        path = os.path.join(theme, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as out:
            out.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                      '<!-- ArcticOS Plasma style: panel background, drawn by make-panel.py '
                      '(arcticos-plasma-style). GPL-3.0-or-later. -->\n'
                      f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="{ox + 10}" '
                      f'height="200" viewBox="0 0 {ox + 10} 200">\n')
            out.write("\n".join(body) + "\n</svg>\n")
        print(f"{path}: {len(body)} pieces")


if __name__ == "__main__":
    main(sys.argv[1])
