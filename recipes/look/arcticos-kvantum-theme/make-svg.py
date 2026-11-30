#!/usr/bin/env python3
"""ArcticOS: draws the pictures of the Kvantum theme "ArcticOS" (ArcticOS.svg).

Kvantum paints every control from named pieces of one SVG file. A control
with corners (a button, a text field, a menu) is cut into 9 pieces:
4 corners, 4 edges and the middle ("interior"), named
  <element>-<state>             the middle
  <element>-<state>-top / -bottom / -left / -right / -topleft / ...
Kvantum stretches the edges and the middle to the control's size and keeps
the corners as they are, so the corner pieces carry the rounded shape.
Small pictures (check boxes, arrows, the slider knob) are one piece each.
States: normal, focused (= mouse over it), pressed, toggled (= switched on
/ selected), disabled.

The look follows the approved designs (docs/06-aesthetics.md, boards
Desktop 1 v2 / KDE Settings / KDE Terminal): white and frosted, a thin
Ice outline (#C4DCEE / #D7E8F5 / #E1EEF7), 8 px corners on controls,
10 px on menus, Mist (#E1EEF7) and light ice (#DCEEFA) for hover/pressed,
Deep Ice (#1F6FA8) for "on" and for selections, Ice Blue (#3A9AD9) for
keyboard focus and progress.

Usage: make-svg.py <output.svg>      (only the Python standard library)
"""
import sys

# ---- the Arctic Light palette (docs/06-aesthetics.md) ----
SNOW = "#FFFFFF"
FROST = "#F3F8FC"
MIST = "#E1EEF7"
GLACIER = "#8CCBF0"
ICE = "#3A9AD9"
DEEP = "#1F6FA8"
DEEPER = "#174F78"      # the designs' pressed / selected text colour
SLATE = "#1C2B3A"
DIM = "#48607A"         # the designs' secondary text / icon colour
LINE = "#C4DCEE"        # the designs' button outline
LINE_SOFT = "#D7E8F5"   # the designs' text field outline
LINE_FAINT = "#E1EEF7"
ICE_TINT = "#DCEEFA"    # the designs' selected place in Files
HOVER = "#EAF4FB"       # rgba(58,154,217,.10) on white
SHADOW = "#174F78"      # the designs' shadows are blue, not black

out = []          # SVG pieces
cursor = [0, 0]   # where the next group of pieces goes (pieces must not overlap)
ROW_H = 40


def place(w, h):
    """A free spot for a w x h group of pieces (left to right, then a new row)."""
    x, y = cursor
    if x + w > 2000:
        x, y = 0, y + ROW_H
        cursor[1] = y
    cursor[0] = x + w + 4
    return x, y


def paint(color, opacity):
    if color is None or opacity <= 0:
        # an invisible fill still gives the piece its full size
        return 'fill="#000000" fill-opacity="0"'
    return f'fill="{color}" fill-opacity="{opacity:g}"'


def g(name, body):
    out.append(f'<g id="{name}">{body}</g>')


def frame(element, state, f, fill=None, fill_op=1.0, border=None, border_op=1.0, bw=1.0):
    """The 9 pieces of a rounded box (corner radius = frame size f)."""
    name = f"{element}-{state}" if state else element
    x, y = place(3 * f, 3 * f)
    fp = paint(fill, fill_op)
    has_border = border is not None and border_op > 0 and bw > 0
    bp = paint(border, border_op) if has_border else ""
    r = f - bw / 2  # the outline runs along the inside of the corner

    def corner(piece, ox, oy, c, a, b):
        # c = centre of the rounding, a -> b = the arc (clockwise)
        body = (f'<path {fp} d="M{c[0]:g},{c[1]:g} L{a[0]:g},{a[1]:g} '
                f'A{f:g},{f:g} 0 0 1 {b[0]:g},{b[1]:g} Z"/>')
        if has_border:
            def on_arc(p):
                return (c[0] + (p[0] - c[0]) * r / f, c[1] + (p[1] - c[1]) * r / f)
            a2, b2 = on_arc(a), on_arc(b)
            body += (f'<path fill="none" stroke="{border}" stroke-opacity="{border_op:g}" '
                     f'stroke-width="{bw:g}" d="M{a2[0]:g},{a2[1]:g} '
                     f'A{r:g},{r:g} 0 0 1 {b2[0]:g},{b2[1]:g}"/>')
        g(f"{name}-{piece}", body)

    # corners
    ox, oy = x, y
    corner("topleft", ox, oy, (ox + f, oy + f), (ox, oy + f), (ox + f, oy))
    ox, oy = x + 2 * f, y
    corner("topright", ox, oy, (ox, oy + f), (ox, oy), (ox + f, oy + f))
    ox, oy = x + 2 * f, y + 2 * f
    corner("bottomright", ox, oy, (ox, oy), (ox + f, oy), (ox, oy + f))
    ox, oy = x, y + 2 * f
    corner("bottomleft", ox, oy, (ox + f, oy), (ox + f, oy + f), (ox, oy))

    # edges (fill, with the outline along the outer side)
    def edge(piece, ox, oy, line):
        body = f'<rect {fp} x="{ox:g}" y="{oy:g}" width="{f:g}" height="{f:g}"/>'
        if has_border:
            lx, ly, lw, lh = line
            body += f'<rect {bp} x="{lx:g}" y="{ly:g}" width="{lw:g}" height="{lh:g}"/>'
        g(f"{name}-{piece}", body)

    edge("top", x + f, y, (x + f, y, f, bw))
    edge("bottom", x + f, y + 2 * f, (x + f, y + 3 * f - bw, f, bw))
    edge("left", x, y + f, (x, y + f, bw, f))
    edge("right", x + 2 * f, y + f, (x + 3 * f - bw, y + f, bw, f))
    # the middle
    g(name, f'<rect {fp} x="{x + f:g}" y="{y + f:g}" width="{f:g}" height="{f:g}"/>')


def interior(name, fill=None, fill_op=1.0, size=8):
    x, y = place(size, size)
    g(name, f'<rect {paint(fill, fill_op)} x="{x}" y="{y}" width="{size}" height="{size}"/>')


def shadow(element, d, color=SHADOW, alpha=0.16):
    """A soft shadow around menus / tool tips: 8 pieces, d px deep."""
    x, y = place(3 * d, 3 * d)
    n = len(out)

    def grad(gid, x1, y1, x2, y2):
        out.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" '
                   f'x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}">'
                   f'<stop offset="0" stop-color="{color}" stop-opacity="0"/>'
                   f'<stop offset="1" stop-color="{color}" stop-opacity="{alpha:g}"/></linearGradient>')

    def rgrad(gid, cx, cy):
        out.append(f'<radialGradient id="{gid}" gradientUnits="userSpaceOnUse" '
                   f'cx="{cx:g}" cy="{cy:g}" r="{d:g}" fx="{cx:g}" fy="{cy:g}">'
                   f'<stop offset="0" stop-color="{color}" stop-opacity="{alpha:g}"/>'
                   f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')

    p = f"{element}-shadow"
    # edges: transparent outside -> shadow colour next to the menu
    grad(f"{p}-g-top", 0, y, 0, y + d)
    g(f"{p}-top", f'<rect fill="url(#{p}-g-top)" x="{x + d}" y="{y}" width="{d}" height="{d}"/>')
    grad(f"{p}-g-bottom", 0, y + 3 * d, 0, y + 2 * d)
    g(f"{p}-bottom", f'<rect fill="url(#{p}-g-bottom)" x="{x + d}" y="{y + 2 * d}" width="{d}" height="{d}"/>')
    grad(f"{p}-g-left", x, 0, x + d, 0)
    g(f"{p}-left", f'<rect fill="url(#{p}-g-left)" x="{x}" y="{y + d}" width="{d}" height="{d}"/>')
    grad(f"{p}-g-right", x + 3 * d, 0, x + 2 * d, 0)
    g(f"{p}-right", f'<rect fill="url(#{p}-g-right)" x="{x + 2 * d}" y="{y + d}" width="{d}" height="{d}"/>')
    # corners: round, centred on the menu's corner
    for piece, ox, oy, cx, cy in (("topleft", x, y, x + d, y + d),
                                  ("topright", x + 2 * d, y, x + 2 * d, y + d),
                                  ("bottomleft", x, y + 2 * d, x + d, y + 2 * d),
                                  ("bottomright", x + 2 * d, y + 2 * d, x + 2 * d, y + 2 * d)):
        rgrad(f"{p}-g-{piece}", cx, cy)
        g(f"{p}-{piece}", f'<rect fill="url(#{p}-g-{piece})" x="{ox}" y="{oy}" width="{d}" height="{d}"/>')
    # gradients first (inside <defs>), then the pieces
    defs = [s for s in out[n:] if s.startswith("<linear") or s.startswith("<radial")]
    rest = [s for s in out[n:] if not (s.startswith("<linear") or s.startswith("<radial"))]
    out[n:] = ["<defs>" + "".join(defs) + "</defs>"] + rest


def icon(name, size, body):
    """A one-piece picture; the invisible square keeps its size exact."""
    x, y = place(size, size)
    g(name, f'<rect fill="#000000" fill-opacity="0" x="{x}" y="{y}" width="{size}" height="{size}"/>'
            f'<g transform="translate({x},{y})">{body}</g>')


# ======================================================================
# buttons: white, Ice outline; mouse over = a touch of ice; pressed = Mist
for st, fl, bd in (("normal", SNOW, LINE), ("focused", "#F6FAFD", GLACIER),
                   ("pressed", MIST, ICE), ("toggled", ICE_TINT, ICE),
                   ("disabled", "#F6FAFD", LINE_FAINT)):
    frame("button", st, 8, fl, 1, bd, 1)
# tool bar buttons: flat; Mist under the mouse (the design's Back/Forward pills)
for st, fl, op, bd in (("normal", None, 0, None), ("focused", MIST, 0.9, None),
                       ("pressed", ICE_TINT, 1, None), ("toggled", ICE_TINT, 1, LINE),
                       ("disabled", None, 0, None)):
    frame("tbutton", st, 8, fl, op, bd, 1)
# text fields: white, soft outline; Ice Blue outline while typing
for st, fl, bd, bw in (("normal", SNOW, LINE_SOFT, 1), ("focused", SNOW, ICE, 1.5),
                       ("pressed", SNOW, ICE, 1.5), ("disabled", "#F6FAFD", LINE_FAINT, 1)):
    frame("lineedit", st, 8, fl, 1, bd, 1, bw)
# keyboard focus ring (no state in its name, as in Kvantum's own theme)
frame("focus", None, 8, None, 0, ICE, 0.8, 2)
frame("focus", "normal", 8, None, 0, ICE, 0.8, 2)
# frames around views, group boxes, tab pages
frame("common", "normal", 8, None, 0, LINE_FAINT, 1)
frame("common", "focused", 8, None, 0, LINE_SOFT, 1)
frame("group", "normal", 10, SNOW, 0.55, LINE_FAINT, 1)
frame("tabframe", "normal", 8, SNOW, 0.85, LINE_FAINT, 1)
# tabs: flat; the open one a white pill with a faint outline (Konsole board)
for st, fl, op, bd in (("normal", None, 0, None), ("focused", MIST, 0.7, None),
                       ("pressed", SNOW, 1, LINE_FAINT), ("toggled", SNOW, 1, LINE_FAINT),
                       ("disabled", None, 0, None)):
    frame("tab", st, 8, fl, op, bd, 1)
# list / file view items: hover = faint ice, selected = Deep Ice (white text)
for st, fl, op in (("normal", None, 0), ("focused", HOVER, 1), ("pressed", DEEP, 1),
                   ("toggled", DEEP, 1), ("disabled", None, 0)):
    frame("itemview", st, 6, fl, op)
# column headers: Frost
for st, fl in (("normal", FROST), ("focused", MIST), ("pressed", ICE_TINT), ("toggled", FROST)):
    interior(f"header-{st}", fl, 1)
# slider groove (Mist), its filled part (Ice Blue)
frame("slider", "normal", 3, MIST, 1)
frame("slider", "focused", 3, MIST, 1)
frame("slider", "toggled", 3, ICE, 1)
frame("slider", "disabled", 3, MIST, 0.6)
# progress bar: Mist groove, Ice Blue bar
frame("progress", "normal", 4, MIST, 1)
frame("progress", "disabled", 4, MIST, 0.6)
frame("progress-pattern", "normal", 4, ICE, 1)
frame("progress-pattern", "disabled", 4, GLACIER, 1)
# scroll bar handle: a thin Ice pill
for st, fl in (("normal", LINE), ("focused", GLACIER), ("pressed", ICE), ("disabled", LINE_FAINT)):
    frame("scrollbarslider", st, 4, fl, 1)
# menus: frosted white glass + soft blue shadow
frame("menu", "normal", 10, SNOW, 0.82, LINE_SOFT, 0.9)
shadow("menu", 8)
# menu items / menu bar items: light ice with Deep Ice text under the mouse
for el in ("menuitem", "menubaritem"):
    for st, fl, op in (("normal", None, 0), ("focused", ICE_TINT, 1),
                       ("pressed", ICE_TINT, 1), ("toggled", ICE_TINT, 1)):
        frame(el, st, 6, fl, op)
# tool tips
frame("tooltip", "normal", 8, SNOW, 0.9, LINE_FAINT, 1)
shadow("tooltip", 6, alpha=0.12)
# see-through windows: 90 % white glass (Desktop 1 v2: rgba(255,255,255,0.9))
interior("window-normal", SNOW, 0.90)
interior("window-normal-inactive", SNOW, 0.94)

# ---- one-piece pictures ----
ARROW = {"down": "M3,4 L6,7 L9,4", "up": "M3,8 L6,5 L9,8",
         "left": "M8,3 L5,6 L8,9", "right": "M4,3 L7,6 L4,9"}
ARROW_COLOR = {"normal": DIM, "focused": DEEP, "pressed": DEEPER,
               "toggled": DEEPER, "disabled": "#A9BACB"}
for d, path in ARROW.items():
    for st, c in ARROW_COLOR.items():
        icon(f"arrow-{d}-{st}", 12, f'<path d="{path}" fill="none" stroke="{c}" stroke-width="1.6" '
                                    f'stroke-linecap="round" stroke-linejoin="round"/>')
for st, c in ARROW_COLOR.items():
    icon(f"arrow-plus-{st}", 12, f'<path d="M6,2.5 V9.5 M2.5,6 H9.5" fill="none" stroke="{c}" '
                                 f'stroke-width="1.6" stroke-linecap="round"/>')
    icon(f"arrow-minus-{st}", 12, f'<path d="M2.5,6 H9.5" fill="none" stroke="{c}" '
                                  f'stroke-width="1.6" stroke-linecap="round"/>')

# check boxes (4 px corners) and radio buttons: white with an Ice outline;
# on = Deep Ice with a white tick / dot
BOX = {"normal": (SNOW, LINE), "focused": (SNOW, ICE), "pressed": (MIST, ICE),
       "disabled": ("#F6FAFD", LINE_FAINT)}
ON = {"normal": DEEP, "focused": "#2A7DB8", "pressed": DEEPER, "disabled": GLACIER}
for st, (fl, bd) in BOX.items():
    icon(f"checkbox-{st}", 16, f'<rect x="1" y="1" width="14" height="14" rx="4" fill="{fl}" '
                               f'stroke="{bd}" stroke-width="1"/>')
    icon(f"radio-{st}", 16, f'<circle cx="8" cy="8" r="7" fill="{fl}" stroke="{bd}" stroke-width="1"/>')
for st, c in ON.items():
    icon(f"checkbox-checked-{st}", 16, f'<rect x="0.5" y="0.5" width="15" height="15" rx="4" fill="{c}"/>'
                                       '<path d="M4.5,8.2 L7,10.6 L11.6,5.6" fill="none" stroke="#FFFFFF" '
                                       'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
    icon(f"checkbox-tristate-{st}", 16, f'<rect x="0.5" y="0.5" width="15" height="15" rx="4" fill="{c}"/>'
                                        '<path d="M4.5,8 H11.5" stroke="#FFFFFF" stroke-width="1.8" '
                                        'stroke-linecap="round"/>')
    icon(f"radio-checked-{st}", 16, f'<circle cx="8" cy="8" r="7.5" fill="{c}"/>'
                                    '<circle cx="8" cy="8" r="3" fill="#FFFFFF"/>')

# the slider knob: a white circle with an Ice outline (Ice Blue when held)
for st, (fl, bd) in {"normal": (SNOW, LINE), "focused": (SNOW, ICE), "pressed": (ICE_TINT, DEEP),
                     "disabled": ("#F6FAFD", LINE_FAINT)}.items():
    icon(f"slidercursor-{st}", 18, f'<circle cx="9" cy="9.6" r="7.6" fill="{SHADOW}" fill-opacity="0.12"/>'
                                   f'<circle cx="9" cy="9" r="7.5" fill="{fl}" stroke="{bd}" stroke-width="1.2"/>')

# a tab's close button: a small X, on a Mist circle under the mouse
for st, (bg, c) in {"normal": (None, DIM), "focused": (MIST, SLATE), "pressed": (ICE_TINT, DEEPER),
                    "disabled": (None, "#A9BACB")}.items():
    disc = f'<circle cx="6" cy="6" r="6" fill="{bg}"/>' if bg else ""
    icon(f"tab-close-{st}", 12, disc + f'<path d="M3.8,3.8 L8.2,8.2 M8.2,3.8 L3.8,8.2" fill="none" '
                                       f'stroke="{c}" stroke-width="1.5" stroke-linecap="round"/>')

# ======================================================================
width = 2000
height = cursor[1] + ROW_H + 40
with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!-- ArcticOS Kvantum theme "ArcticOS": drawn by make-svg.py '
            '(arcticos-kvantum-theme). GPL-3.0-or-later. -->\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
            f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n')
    for s in out:
        f.write(s + "\n")
    f.write("</svg>\n")
print(f"{sys.argv[1]}: {sum(1 for s in out if s.startswith('<g id='))} pieces")
