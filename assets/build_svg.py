"""ASCII art (.txt) -> self-contained SVG, coloured from the source image.

Usage (from assets/, with your avatar image):
    python3 build_svg.py ascii.txt avatar.jpg avatar-dark.svg dark
    python3 build_svg.py ascii.txt avatar.jpg avatar-light.svg light
Set FADE_IN = False for a static image.
"""
import random
import sys
from xml.sax.saxutils import escape

from PIL import Image

SRC, IMG, OUT, THEME = sys.argv[1:5]

FADE_IN = True        # characters appear in random order, once
GLITCH_IN = True      # rows jump sideways for a moment while appearing, once
GLITCH_VARIANTS = 6
GLITCH_DUR = 0.45
BUCKETS = 6           # how many random groups appear one after another
GAP = 999             # split a row into separate <text> runs on gaps wider than this (999 = never)
STEP = 0.22           # seconds between groups
FADE = 0.6            # fade duration per group
CW, LH, FS, PAD = 6, 11, 10, 6

# colour classes: anchor colour in the image -> display colour per theme
ANCHORS = {
    "orange": (237, 95, 75),
    "purple": (90, 40, 200),
    "lime": (200, 236, 80),
    "pink": (232, 80, 138),
    "bg": (28, 6, 68),
    "hood": (30, 20, 44),
}
WEIGHT = {"orange": 1, "purple": 1, "lime": 4, "pink": 4}   # thin accents win
COLORS = {
    "dark": {"orange": "#ff7457", "purple": "#a98bff", "lime": "#cdf55a", "pink": "#ff66a6", "dim": "#9b8cc9"},
    "light": {"orange": "#e0442a", "purple": "#6d28d9", "lime": "#4d7c0f", "pink": "#d6246e", "dim": "#7a6aa8"},
}[THEME]

rows = [l.rstrip() for l in open(SRC, encoding="utf-8").read().rstrip("\n").split("\n")]
nrows_src, ncols_src = len(rows), max(len(r) for r in rows)
grid = [list(r.ljust(ncols_src)) for r in rows]

# --- colour of each character, from the image area under it -------------------
im = Image.open(IMG).convert("RGB")
iw, ih = im.size
small = im.resize((ncols_src * 4, nrows_src * 4))
px = small.load()

def nearest(rgb):
    return min(ANCHORS, key=lambda k: sum((a - b) ** 2 for a, b in zip(ANCHORS[k], rgb)))

def cell_class(r, c):
    counts = {}
    for y in range(max(r * 4 - 2, 0), min(r * 4 + 6, nrows_src * 4)):     # cell + half a cell around it
        for x in range(max(c * 4 - 2, 0), min(c * 4 + 6, ncols_src * 4)):
            k = nearest(px[x, y])
            counts[k] = counts.get(k, 0) + 1
    scored = {k: v * WEIGHT[k] for k, v in counts.items() if k in WEIGHT}
    return max(scored, key=scored.get) if scored else "dim"

# --- crop to content ----------------------------------------------------------
filled = [(r, c) for r in range(nrows_src) for c in range(ncols_src) if grid[r][c] != " "]
r0, r1 = min(r for r, _ in filled), max(r for r, _ in filled)
c0, c1 = min(c for _, c in filled), max(c for _, c in filled)
W = (c1 - c0 + 1) * CW + 2 * PAD
H = (r1 - r0 + 1) * LH + 2 * PAD

rnd = random.Random(7)
row_glitch = {r: (rnd.randrange(GLITCH_VARIANTS), rnd.uniform(0, BUCKETS * STEP)) for r in range(nrows_src)}
layers = {}   # (class, bucket) -> {row: {col: ch}}
for r, c in filled:
    key = (cell_class(r, c), rnd.randrange(BUCKETS) if FADE_IN else 0)
    layers.setdefault(key, {}).setdefault(r, {})[c] = grid[r][c]

groups = []
for (cls, b), lines in sorted(layers.items()):
    texts = []
    for r, cells in sorted(lines.items()):
        cols = sorted(cells)
        runs, start = [], cols[0]
        for prev, cur in zip(cols, cols[1:] + [None]):
            if cur is None or cur - prev > GAP:         # split on gaps, keeps the file small
                runs.append((start, prev))
                start = cur
        for a, z in runs:
            run = "".join(cells.get(c, " ") for c in range(a, z + 1))
            g = ""
            if GLITCH_IN:
                v, d = row_glitch[r]
                g = f' class="j{v}" style="animation-delay:{d:.2f}s"'
            texts.append(f'<text x="{PAD + (a - c0) * CW}" y="{PAD + (r - r0 + 1) * LH - 2}" '
                         f'textLength="{len(run) * CW}" lengthAdjust="spacing"{g}>{escape(run)}</text>')
    style = f' style="animation-delay:{b * STEP:.2f}s"' if FADE_IN else ""
    groups.append(f'<g fill="{COLORS[cls]}"{style}>{"".join(texts)}</g>')

fade_css = (f"g[style]{{animation:in {FADE}s ease-out backwards}}@keyframes in{{from{{opacity:0}}}}"
            "@media (prefers-reduced-motion:reduce){g[style]{animation:none}}") if FADE_IN else ""

glitch_css = ""
if GLITCH_IN:
    grnd = random.Random(3)
    for v in range(GLITCH_VARIANTS):
        offs = [grnd.choice([-3, -2, -1, 1, 2, 3]) * CW for _ in range(3)]
        glitch_css += (f".j{v}{{animation:j{v} {GLITCH_DUR}s steps(1,end) backwards}}"
                       f"@keyframes j{v}{{0%{{transform:translateX({offs[0]}px)}}33%{{transform:translateX({offs[1]}px)}}"
                       f"66%{{transform:translateX({offs[2]}px)}}100%{{transform:none}}}}")
    glitch_css += "@media (prefers-reduced-motion:reduce){text{animation:none!important}}"

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t">
<title id="t">ASCII art of a cat in a black hoodie in front of a purple planet</title>
<style>text{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;font-size:{FS}px;white-space:pre}}{fade_css}{glitch_css}</style>
{"".join(groups)}
</svg>
'''
open(OUT, "w", encoding="utf-8").write(svg)
print(f"{OUT}: {c1-c0+1}x{r1-r0+1} chars, {len(groups)} groups, {len(svg)/1024:.1f} KB")
