#!/usr/bin/env python3
"""Draw ArcticOS's GRUB boot menu theme (approved design: canvas board
"Boot menu (GRUB theme)", docs/designs/project/Boot-Menu.dc.html).

  make-theme.py <out> <rainier photo> <font-names file>

Writes SVG files and <out>/render.txt ("svg png width height" lines for
rsvg-convert) and <out>/theme.txt. GRUB can only show pictures and its own
font files, so everything that isn't plain text is a picture here.
The menu is drawn for 1920x1080 (the boot menu asks GRUB for that mode):
the design's 1440x900 sizes times 1.2.
Python standard library only.
"""
import os
import shutil
import sys

OUT, PHOTO, FONTS = sys.argv[1:4]
SVG = os.path.join(OUT, "svg")
os.makedirs(SVG, exist_ok=True)
# librsvg only opens pictures in the drawing's own folder
shutil.copyfile(PHOTO, os.path.join(SVG, "rainier.jpg"))
jobs = []
K = 1.2                        # design px -> 1920x1080 px


def px(v):
    return int(round(v * K))


def write(name, text, png, w, h):
    with open(os.path.join(SVG, name + ".svg"), "w") as f:
        f.write(text)
    jobs.append(f"svg/{name}.svg {png} {w} {h}")


LOGO = """<g><polygon points="150,89.9 172,128 150,166.1 106,166.1 84,128 106,89.9" fill="#1F6FA8"/>""" + "".join(
    f'<g transform="rotate({a} 128 128)"><polygon points="128,8 106,84 128,128" fill="#8CCBF0"/>'
    f'<polygon points="128,8 150,84 128,128" fill="#3A9AD9"/></g>' for a in range(0, 360, 60)) + "</g>"
# the logo's cut lines (the master logo's mask)
CUTS = ('<mask id="cuts" maskUnits="userSpaceOnUse" x="0" y="0" width="256" height="256">'
        '<rect width="256" height="256" fill="#fff"/><g stroke="#000" stroke-width="7" stroke-linecap="round">'
        + "".join(f'<path d="M128 128 L128 0" transform="rotate({a} 128 128)"/>' for a in range(0, 360, 60))
        + '</g><circle cx="128" cy="128" r="11" fill="#000"/></mask>')

MENU_W = px(600)                     # the card's width
ROW, GAP = px(62), px(6)             # an entry's height, the gap between entries
PAD = px(14)                         # the card's padding
R = px(22)                           # its corner radius (entries start inside it)
ROWS = 3        # the card fits three entries (ArcticOS, UEFI settings, one more)
card_top = px(300)
card_h = 2 * max(PAD, R) + ROWS * ROW + (ROWS - 1) * GAP   # entries start inside the corner
count_top = card_top + card_h + px(40)
# --- background: the Rainier photo, blurred, a little brighter and paler,
# with a light veil (design: blur 22px, brightness 1.08, saturate 0.9,
# rgba(240,247,253,0.35) on top). Drawn a bit larger, so the blur has no edge.
write("background", f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
 width="1920" height="1080" viewBox="0 0 1920 1080">
<defs><filter id="f" x="-5%" y="-5%" width="110%" height="110%">
<feGaussianBlur stdDeviation="{22 * 1920 / 1440:.1f}"/>
<feColorMatrix type="saturate" values="0.9"/>
<feComponentTransfer><feFuncR type="linear" slope="1.08"/><feFuncG type="linear" slope="1.08"/><feFuncB type="linear" slope="1.08"/></feComponentTransfer>
</filter></defs>
<rect width="1920" height="1080" fill="#DCEEFA"/>
<image xlink:href="rainier.jpg" x="-60" y="-60" width="2040" height="1200" preserveAspectRatio="xMidYMid slice" filter="url(#f)"/>
<rect width="1920" height="1080" fill="rgb(240,247,253)" fill-opacity="0.35"/>
<filter id="s" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{px(60) / 2.5:.1f}"/></filter>
<rect x="{960 - MENU_W // 2}" y="{card_top + px(24)}" width="{MENU_W}" height="{card_h}" rx="{px(22)}"
 fill="rgb(23,79,120)" fill-opacity="0.22" filter="url(#s)"/>
</svg>
""", "background.png", 1920, 1080)

# --- the logo and the name above the menu (64 px logo, Outfit Light 30)
TW, TH = px(400), px(110)
write("title", f"""<svg xmlns="http://www.w3.org/2000/svg" width="{TW}" height="{TH}" viewBox="0 0 400 110">
<defs>{CUTS}</defs>
<g transform="translate(168 0) scale(0.25)"><g mask="url(#cuts)">{LOGO}</g></g>
<text x="200" y="104" text-anchor="middle" font-family="Outfit" font-weight="300" font-size="30"
 letter-spacing="1" fill="#1C2B3A">ArcticOS</text></svg>
""", "title.png", TW, TH)


crops = []


def nine(prefix, w, h, body, cl, cr, ct, cb):
    """GRUB's 9-part pictures: a w x h drawing cut into corners, edges and
    centre (corners cl/cr wide, ct/cb tall). GRUB stretches the edges and
    the centre, so those are a 2 px strip from the middle of the drawing:
    a shadow then looks the same all along. The whole drawing is made once
    (full-<prefix>.png) and cut with ffmpeg: librsvg blurs only what is
    inside the picture it draws, so drawing each part alone loses shadows."""
    write(f"full-{prefix}", f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n{body}</svg>\n',
          f"full-{prefix}.png", w, h)
    cols = [(0, cl), ((w - 2) // 2, 2), (w - cr, cr)]
    rows = [(0, ct), ((h - 2) // 2, 2), (h - cb, cb)]
    names = [["nw", "n", "ne"], ["w", "c", "e"], ["sw", "s", "se"]]
    for r, (y, hh) in enumerate(rows):
        for c, (x, ww) in enumerate(cols):
            if ww == 0 or hh == 0:     # GRUB treats a missing part as 0 px
                continue
            crops.append(f"full-{prefix}.png {prefix}{names[r][c]}.png {ww} {hh} {x} {y}")


# --- the frosted card behind the menu: white 78 %, white 1 px border,
# 22 px corners (its shadow is part of the background picture, see below:
# GRUB's 9 parts can't hold a shadow that is offset downwards)
R = px(22)
W_, H_ = 2 * R + 200, 2 * R + 200
nine("menu_", W_, H_, f'<rect x=".5" y=".5" width="{W_ - 1}" height="{H_ - 1}" rx="{R}" '
     'fill="#FFFFFF" fill-opacity="0.78" stroke="#FFFFFF"/>', R, R, R, R)

# --- the chosen entry: Deep Ice, 14 px corners. GRUB adds the 9-part
# picture's edges to the entry's height, so an entry is item_height plus
# 2 x SEL tall; the other entries get invisible parts of the same size
# (otherwise their text sits higher than the chosen one's).
SEL = px(14)
nine("select_", 2 * SEL + 40, 2 * SEL + 40,
     f'<rect width="{2 * SEL + 40}" height="{2 * SEL + 40}" rx="{SEL}" fill="#1F6FA8"/>', SEL, SEL, SEL, SEL)
nine("item_", 2 * SEL + 40, 2 * SEL + 40, '<rect width="1" height="1" fill-opacity="0"/>', SEL, SEL, SEL, SEL)

# --- the countdown bar: 6 px, round ends. GRUB fills its bar as time runs
# out, so the Ice Blue part is the bar and the pale track is the filling:
# the blue shrinks like the design's countdown.
b = px(6) // 2
BAR_H = 28                      # GRUB's smallest progress bar
m = (BAR_H - 2 * b) // 2        # transparent rows above and below
for name, fill in [("timeout_bar_", 'fill="#3A9AD9"'), ("timeout_hl_", 'fill="#FFFFFF" fill-opacity="0.7"')]:
    nine(name, 2 * b + 20, 2 * b + 2 * m,
         f'<rect y="{m}" width="{2 * b + 20}" height="{2 * b}" rx="{b}" {fill}/>', b, b, m, m)

# --- the box for GRUB's command line and the entry editor (E, C keys)
r = px(14)
nine("terminal_box_", 2 * r + 40, 2 * r + 40, f'<rect x=".5" y=".5" width="{2 * r + 39}" height="{2 * r + 39}" rx="{r}" '
     'fill="#FFFFFF" fill-opacity="0.9" stroke="#C4DCEE"/>', r, r, r, r)

# --- entry icons (GRUB picks them by the entry's --class). GRUB has no
# "selected" icon, so each sits on a small white tile: readable on the
# Deep Ice bar and on the white card. (Design: white logo when chosen.)
I = px(30)
TILE = f'<rect width="30" height="30" rx="8" fill="#FFFFFF"/>'
icons = {
    "arcticos": f'<defs>{CUTS}</defs>{TILE}<g transform="translate(3 3) scale({24 / 256})"><g mask="url(#cuts)">{LOGO}</g></g>',
    # UEFI firmware settings: a chip
    "efi": TILE + '<g transform="translate(3 3)" fill="none" stroke="#1F6FA8" stroke-width="1.6" stroke-linecap="round">'
                  '<rect x="5" y="5" width="14" height="14" rx="2"/>'
                  '<path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/></g>',
    # snapshots (for a later "start ArcticOS as it was" menu): a clock
    "snapshots": TILE + '<g transform="translate(3 3)" fill="none" stroke="#1F6FA8" stroke-width="1.6" stroke-linecap="round">'
                        '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></g>',
}
os.makedirs(os.path.join(OUT, "icons"), exist_ok=True)
for name, body in icons.items():
    write(f"icon-{name}", f'<svg xmlns="http://www.w3.org/2000/svg" width="{I}" height="{I}" viewBox="0 0 30 30">{body}</svg>\n',
          f"icons/{name}.png", I, I)
# grub-mkconfig gives its entries these classes too
for alias, name in [("gnu-linux", "arcticos"), ("uefi-firmware", "efi")]:
    jobs.append(f"svg/icon-{name}.svg icons/{alias}.png {I} {I}")

# --- key hints at the bottom, with their keycaps
def text_w(t, size=13):
    narrow, wide = set("ijlI.,' "), set("mwMW")
    mid = set("frt")
    w = 0
    for ch in t:
        w += 0.30 if ch in narrow else 0.34 if ch in mid else 0.80 if ch in wide else 0.66 if ch.isupper() else 0.55
    return w * size


keys = [("↑ ↓", "Choose"), ("Enter", "Start"), ("E", "Edit boot options"), ("C", "Command line")]
parts, x = [], 0
for cap, text in keys:
    cw = 16 + text_w(cap, 12)
    parts.append(f'<rect x="{x + .5}" y="4.5" width="{cw}" height="21" rx="6" fill="#FFFFFF" fill-opacity="0.85" stroke="#C4DCEE"/>'
                 f'<text x="{x + cw / 2 + .5}" y="19.5" text-anchor="middle" font-family="Inter" font-weight="600" font-size="12" fill="#1C2B3A">{cap}</text>'
                 f'<text x="{x + cw + 8}" y="19.5" font-family="Inter" font-size="13" fill="#1C2B3A">{text}</text>')
    x += cw + 8 + text_w(text) + 28
HW = int(x)
write("hints", f'<svg xmlns="http://www.w3.org/2000/svg" width="{px(HW)}" height="{px(30)}" viewBox="0 0 {HW} 30">{"".join(parts)}</svg>\n',
      "hints.png", px(HW), px(30))

# --- theme.txt
names = dict(line.rstrip("\n").split("=", 1) for line in open(FONTS) if "=" in line)
theme = f"""# ArcticOS boot menu ("Boot menu (GRUB theme)" on the design canvas).
# Drawn for 1920x1080; made by make-theme.py, don't edit by hand.
title-text: ""
desktop-image: "background.png"
desktop-color: "#DCEEFA"
terminal-font: "{names['mono']}"
terminal-box: "terminal_box_*.png"
terminal-left: "50%-{px(420)}"
terminal-top: "{px(150)}"
terminal-width: "{px(840)}"
terminal-height: "{px(600)}"
terminal-border: "0"

+ image {{
  left = 50%-{TW // 2}
  top = {px(120)}
  width = {TW}
  height = {TH}
  file = "title.png"
}}

+ boot_menu {{
  left = 50%-{MENU_W // 2}
  top = {card_top}
  width = {MENU_W}
  height = {card_h}
  menu_pixmap_style = "menu_*.png"
  item_padding = {max(0, PAD - R)}
  item_pixmap_style = "item_*.png"
  selected_item_pixmap_style = "select_*.png"
  item_height = {ROW - 2 * SEL}
  item_spacing = {GAP + 2 * SEL}
  item_font = "{names['item']}"
  selected_item_font = "{names['selected']}"
  item_color = "#1C2B3A"
  selected_item_color = "#FFFFFF"
  icon_width = {px(30)}
  icon_height = {px(30)}
  item_icon_space = {px(16)}
  scrollbar = false
}}

+ label {{
  id = "__timeout__"
  left = 50%-{MENU_W // 2}
  top = {count_top}
  width = {MENU_W}
  height = {px(20)}
  align = "left"
  font = "{names['count']}"
  color = "#1C2B3A"
  text = "Starting ArcticOS in %d s"
}}

+ label {{
  left = 50%-{MENU_W // 2}
  top = {count_top}
  width = {MENU_W}
  height = {px(20)}
  align = "right"
  font = "{names['small']}"
  color = "#33485C"
  text = "Press any key to stop"
}}

+ progress_bar {{
  id = "__timeout__"
  left = 50%-{MENU_W // 2}
  top = {count_top + px(30) - m}
  width = {MENU_W}
  height = {BAR_H}
  bar_style = "timeout_bar_*.png"
  highlight_style = "timeout_hl_*.png"
  highlight_overlay = true
  show_text = false
}}

+ image {{
  left = 50%-{px(HW) // 2}
  top = 100%-{px(44) + px(30)}
  width = {px(HW)}
  height = {px(30)}
  file = "hints.png"
}}
"""
with open(os.path.join(OUT, "theme.txt"), "w") as f:
    f.write(theme)
with open(os.path.join(OUT, "render.txt"), "w") as f:
    f.write("\n".join(jobs) + "\n")
with open(os.path.join(OUT, "crop.txt"), "w") as f:
    f.write("\n".join(crops) + "\n")
print(f"{len(jobs)} pictures + theme.txt")
