#!/usr/bin/env python3
"""Draw the pictures of ArcticOS's boot animation (approved design: canvas
boards "Boot animation (Plymouth)" and "Boot animation storyboard",
docs/designs/project/Boot-Animation.dc.html + Boot-Storyboard.dc.html).

Writes SVG files into <out>/svg and a list of "svg png width height" lines
(<out>/render.txt) for rsvg-convert. Python standard library only.

  1  0.0-0.5 s  the deep-blue core pops in with a small bounce
  2  0.3-1.3 s  the six arms grow out one after another, clockwise
  3  1.8-2.6 s  a band of light sweeps across, the name fades in
  4  after     frost in the corners, a thin loading bar (the theme's script)
"""
import math
import os
import sys

OUT = sys.argv[1]
FPS = 25                      # pictures per second (Plymouth redraws at 50)
INTRO = 2.72                  # seconds of steps 1-3
LOGO_PX = 480                 # logo pictures are drawn this big, then scaled
SVG = os.path.join(OUT, "svg")
os.makedirs(SVG, exist_ok=True)
jobs = []


def bezier(x1, y1, x2, y2):
    """CSS cubic-bezier() timing function."""
    def f(x):
        lo, hi = 0.0, 1.0
        for _ in range(40):           # find t where the curve's x == x
            t = (lo + hi) / 2
            bx = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t ** 2 * x2 + t ** 3
            lo, hi = (t, hi) if bx < x else (lo, t)
        t = (lo + hi) / 2
        return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t ** 2 * y2 + t ** 3
    return f


EASE_OUT = bezier(0, 0, .58, 1)
EASE_IN_OUT = bezier(.42, 0, .58, 1)
ARM_EASE = bezier(.2, .8, .2, 1)


def keyframes(t, frames, ease):
    """frames: [(time, value), ...]; CSS-like, eased between neighbours."""
    if t <= frames[0][0]:
        return frames[0][1]
    for (t0, v0), (t1, v1) in zip(frames, frames[1:]):
        if t <= t1:
            p = ease((t - t0) / (t1 - t0)) if t1 > t0 else 1
            return v0 + (v1 - v0) * p
    return frames[-1][1]


# The design's CSS animations run 6 s: its percentages, as seconds here
def core(t):
    s = keyframes(t, [(0, 0), (0.48, 1.12), (0.66, 1)], EASE_OUT)
    o = keyframes(t, [(0, 0), (0.48, 1)], EASE_OUT)
    return s, o


def arm(t, delay):
    t -= delay
    s = keyframes(t, [(0.36, 0), (0.96, 1.07), (1.14, 1)], ARM_EASE)
    o = keyframes(t, [(0.36, 0), (0.96, 1)], ARM_EASE)
    return s, o


def shine(t):          # the light band's x offset (in logo units)
    return keyframes(t, [(1.8, -200), (2.64, 420)], EASE_IN_OUT)


def word(t):           # the name: opacity, letter spacing (px at 1440x900)
    o = keyframes(t, [(1.8, 0), (2.52, 1)], EASE_OUT)
    ls = keyframes(t, [(1.8, 14), (2.52, 4)], EASE_OUT)
    return o, ls


ARM_DELAYS = [0.30, 0.45, 0.60, 0.75, 0.90, 1.05]
HEX = "150,89.9 172,128 150,166.1 106,166.1 84,128 106,89.9"
ARM_SHAPE = "128,8 106,84 128,128 150,84"
CUTS = """<mask id="cuts" maskUnits="userSpaceOnUse" x="0" y="0" width="256" height="256">
 <rect width="256" height="256" fill="#fff"/>
 <g stroke="#000" stroke-width="7" stroke-linecap="round">""" + "".join(
    f'<path d="M128 128 L128 0" transform="rotate({a} 128 128)"/>' for a in range(0, 360, 60)) + """</g>
 <circle cx="128" cy="128" r="11" fill="#000"/></mask>"""


def scaled(s):
    return f"translate(128 128) scale({s:.4f}) translate(-128 -128)"


def logo_svg(t, reverse_fade=1.0):
    cs, co = core(t)
    parts = [f'<polygon points="{HEX}" fill="#1F6FA8" opacity="{co:.3f}" transform="{scaled(cs)}"/>']
    clip = [f'<polygon points="{HEX}" transform="{scaled(cs)}"/>']
    for i, d in enumerate(ARM_DELAYS):
        s, o = arm(t, d)
        if o <= 0.001:
            continue
        parts.append(f'<g transform="rotate({60 * i} 128 128)"><g transform="{scaled(s)}" opacity="{o:.3f}">'
                     '<polygon points="128,8 106,84 128,128" fill="#8CCBF0"/>'
                     '<polygon points="128,8 150,84 128,128" fill="#3A9AD9"/></g></g>')
        clip.append(f'<g transform="rotate({60 * i} 128 128)"><polygon points="{ARM_SHAPE}" transform="{scaled(s)}"/></g>')
    x = shine(t)
    band = ""
    if -200 < x < 420:
        # a soft white band, tilted 20 degrees, only over the snowflake
        band = (f'<g clip-path="url(#shape)"><g transform="rotate(20 128 128)">'
                f'<rect x="{x:.2f}" y="-60" width="70" height="380" fill="url(#shineGrad)"/></g></g>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="{LOGO_PX}" height="{LOGO_PX}">
<defs>{CUTS}
<clipPath id="shape">{''.join(clip)}</clipPath>
<linearGradient id="shineGrad" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/>
<stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.85"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>
</defs>
<g opacity="{reverse_fade:.3f}"><g mask="url(#cuts)">{''.join(parts)}</g>{band}</g>
</svg>
"""


def write(name, text, png, w, h):
    with open(os.path.join(SVG, name + ".svg"), "w") as f:
        f.write(text)
    jobs.append(f"svg/{name}.svg {png} {w} {h}")


# 1-3: the logo, one picture per frame of the intro
n_logo = int(INTRO * FPS) + 1
for i in range(n_logo):
    write(f"logo-{i}", logo_svg(i / FPS), f"logo-{i}.png", LOGO_PX, LOGO_PX)

# the name: drawn 2x (80 px Outfit Light), letter spacing closing in
W_W, W_H = 900, 120
word_times = [1.8 + k / FPS for k in range(int(0.72 * FPS) + 1)]
for k, t in enumerate(word_times):
    o, ls = word(t)
    write(f"word-{k}", f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W_W}" height="{W_H}" viewBox="0 0 {W_W} {W_H}">
<text x="{W_W / 2 + ls:.1f}" y="88" text-anchor="middle" font-family="Outfit" font-weight="300" font-size="80"
 letter-spacing="{2 * ls:.2f}" fill="#1C2B3A" opacity="{o:.3f}">ArcticOS</text></svg>
""", f"word-{k}.png", W_W, W_H)

# background (16:10, scaled to the screen): the soft white-to-ice gradient
BG_W, BG_H = 1920, 1200
write("background", f"""<svg xmlns="http://www.w3.org/2000/svg" width="{BG_W}" height="{BG_H}" viewBox="0 0 1440 900" preserveAspectRatio="none">
<defs><radialGradient id="g" cx="0.5" cy="0.45" r="0.75" gradientUnits="objectBoundingBox">
<stop offset="0" stop-color="#FFFFFF"/><stop offset="0.45" stop-color="#F3F9FE"/><stop offset="1" stop-color="#E3F1FB"/></radialGradient></defs>
<rect width="1440" height="900" fill="url(#g)"/></svg>
""", "background.png", BG_W, BG_H)

# frost creeping in from the corners (the script fades it in)
blobs = [(-200 + 350, -200 + 350, 350, "140,203,240", .45), (1440 + 220 - 320, -240 + 320, 320, "140,203,240", .35),
         (-240 + 340, 900 + 260 - 340, 340, "111,224,210", .28), (1440 + 200 - 360, 900 + 200 - 360, 360, "140,203,240", .45)]
defs, circles = [], []
for j, (cx, cy, r, rgb, a) in enumerate(blobs):
    defs.append(f'<radialGradient id="b{j}"><stop offset="0" stop-color="rgb({rgb})" stop-opacity="{a}"/>'
                f'<stop offset="0.65" stop-color="rgb({rgb})" stop-opacity="0"/></radialGradient>')
    circles.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#b{j})"/>')
write("frost", f"""<svg xmlns="http://www.w3.org/2000/svg" width="{BG_W}" height="{BG_H}" viewBox="0 0 1440 900" preserveAspectRatio="none">
<defs>{''.join(defs)}</defs>{''.join(circles)}</svg>
""", "frost.png", BG_W, BG_H)

# the glow behind the snowflake (420 px at 1440x900, drawn 2x)
write("glow", """<svg xmlns="http://www.w3.org/2000/svg" width="840" height="840" viewBox="0 0 420 420">
<defs><radialGradient id="g"><stop offset="0" stop-color="rgb(58,154,217)" stop-opacity="0.35"/>
<stop offset="0.7" stop-color="rgb(58,154,217)" stop-opacity="0"/></radialGradient></defs>
<circle cx="210" cy="210" r="210" fill="url(#g)"/></svg>
""", "glow.png", 840, 840)

# the loading bar: a 180x4 track, a 60 px Ice Blue piece sliding to and fro
# (1.4 s each way), drawn 2x; one picture per frame
n_bar = int(1.4 * FPS)
for k in range(n_bar + 1):
    x = -60 + 240 * EASE_IN_OUT(k / n_bar)
    write(f"bar-{k}", f"""<svg xmlns="http://www.w3.org/2000/svg" width="360" height="8" viewBox="0 0 180 4">
<defs><clipPath id="c"><rect width="180" height="4" rx="2"/></clipPath></defs>
<rect width="180" height="4" rx="2" fill="#1F6FA8" fill-opacity="0.12"/>
<g clip-path="url(#c)"><rect x="{x:.2f}" width="60" height="4" rx="2" fill="#3A9AD9"/></g></svg>
""", f"bar-{k}.png", 360, 8)

# disk-unlock prompt (only if a disk is encrypted): a frosted card, its
# password field and the dots for typed letters, in the login card's style
write("prompt", """<svg xmlns="http://www.w3.org/2000/svg" width="840" height="236" viewBox="0 0 420 118">
<rect x="1" y="1" width="418" height="116" rx="22" fill="#FFFFFF" fill-opacity="0.78" stroke="#FFFFFF"/>
<rect x="18" y="56" width="384" height="44" rx="12" fill="#FFFFFF" stroke="#C4DCEE"/>
<g transform="translate(34 66)" fill="none" stroke="#1F6FA8" stroke-width="1.8" stroke-linecap="round">
<rect x="3" y="10" width="18" height="13" rx="3"/><path d="M7 10V7a5 5 0 0 1 10 0v3"/></g></svg>
""", "prompt.png", 840, 236)
write("bullet", """<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 10 10">
<circle cx="5" cy="5" r="4" fill="#1F6FA8"/></svg>
""", "bullet.png", 20, 20)
write("black", """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" fill="#000"/></svg>
""", "black.png", 64, 64)

with open(os.path.join(OUT, "render.txt"), "w") as f:
    f.write("\n".join(jobs) + "\n")
with open(os.path.join(OUT, "counts.txt"), "w") as f:
    f.write(f"logo {n_logo}\nword {len(word_times)}\nbar {n_bar + 1}\nfps {FPS}\n")
print(f"{len(jobs)} pictures: {n_logo} logo, {len(word_times)} name, {n_bar + 1} loading bar")
