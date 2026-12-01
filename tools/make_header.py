"""Usage: pip install pillow && python3 tools/make_header.py assets

Build the animated ASCII header SVGs for the profile README.

Pipeline: rasterize the name with a real font -> sample it onto a character
grid -> map brightness to a glyph ramp -> write SVG frames whose visibility is
stepped with CSS keyframes (a "decode" entrance), then a few star cells twinkle.
"""
import os, random, sys
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
TEXT = "Alok Aeri"
# any bold sans works; Inter Display Black is what the committed SVGs use
FONT = os.environ.get("HEADER_FONT", "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf")

COLS, ROWS = 108, 13          # character grid
CW, CH = 8, 15                # cell width / line height in px (forces the grid)
FS = 13                       # font size of the glyphs
PAD_TOP = 6
W, H = COLS * CW, ROWS * CH + PAD_TOP * 2

RAMP = " .:-=+*#%@"           # dark -> bright
NOISE = ".:-=+*#%@/\\<>{}"     # what a cell shows before it settles
FRAMES = 9                    # decode frames before the final one
DT = 0.11                     # seconds per frame
rng = random.Random(7)

# 1. rasterize the name big, then squash onto the grid.
# A cell is CW x CH px, so sample with that aspect or letters come out tall.
img = Image.new("L", (COLS * CW * 2, ROWS * CH * 2), 0)
d = ImageDraw.Draw(img)
font = ImageFont.truetype(FONT, int(ROWS * CH * 2 * 0.78))
bbox = d.textbbox((0, 0), TEXT, font=font)
tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
d.text(((img.width - tw) / 2 - bbox[0], (img.height - th) / 2 - bbox[1]), TEXT, font=font, fill=255)
small = img.resize((COLS, ROWS), Image.LANCZOS)
px = small.load()

final = [[" "] * COLS for _ in range(ROWS)]
name_cells = []
for y in range(ROWS):
    for x in range(COLS):
        v = (px[x, y] / 255) ** 0.6   # lift mid-tones so strokes read as solid
        if v > 0.08:
            final[y][x] = RAMP[min(len(RAMP) - 1, 1 + int(v * (len(RAMP) - 1)))]
            name_cells.append((x, y))

# 2. a sparse star field in the empty space (astronomy, his world)
occupied = {(x, y) for x, y in name_cells}
near = {(x + dx, y + dy) for x, y in occupied for dx in range(-4, 5) for dy in (-1, 0, 1)}
stars = []
for y in range(ROWS):
    for x in range(COLS):
        if (x, y) in near:
            continue
        if rng.random() < 0.035:
            stars.append((x, y, rng.choice(".....·+")))
twinkle = rng.sample(stars, min(9, len(stars)))
twinkle_set = {(x, y) for x, y, _ in twinkle}

# 3. settle time per name cell: a left-to-right wave with a little noise
settle = {}
xs = [x for x, _ in name_cells]
x0, x1 = min(xs), max(xs)
for x, y in name_cells:
    t = (x - x0) / max(1, x1 - x0) * (FRAMES - 2) + rng.uniform(0, 2)
    settle[(x, y)] = t
appear = {c: max(0, settle[c] - rng.uniform(2, 4)) for c in name_cells}


def esc(c):
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;"}.get(c, c)


def row_text(cells, cls):
    """cells: list of (x, ch) on one row -> one <text> with per-glyph x positions."""
    if not cells:
        return ""
    xs = " ".join(str(x * CW) for x, _ in cells)
    s = "".join(esc(c) for _, c in cells)
    return f'<text class="{cls}" x="{xs}">{s}</text>'


def grid_group(fn, cls_name, extra=""):
    parts = []
    for y in range(ROWS):
        settled, noisy = [], []
        for x in range(COLS):
            r = fn(x, y)
            if r is None:
                continue
            ch, is_noise = r
            (noisy if is_noise else settled).append((x, ch))
        g = []
        if settled:
            g.append(row_text(settled, "n"))
        if noisy:
            g.append(row_text(noisy, "z"))
        if g:
            parts.append(f'<g transform="translate(0 {PAD_TOP + (y + 1) * CH - 4})">{"".join(g)}</g>')
    return f'<g class="{cls_name}"{extra}>{"".join(parts)}</g>'


frames = []
for k in range(FRAMES):
    def fn(x, y, k=k):
        c = (x, y)
        if c not in settle:
            return None
        if k < appear[c]:
            return None
        if k >= settle[c]:
            return final[y][x], False
        return rng.choice(NOISE), True
    delay = k * DT
    frames.append(grid_group(fn, "f", f' style="animation-delay:{delay:.2f}s"'))


def fn_final(x, y):
    if (x, y) in settle:
        return final[y][x], False
    return None


final_g = grid_group(fn_final, "fin", f' style="animation-delay:{FRAMES * DT:.2f}s"')

# static stars (not twinkling) as one layer, twinkling ones as single cells
static = []
for y in range(ROWS):
    row = [(x, ch) for x, yy, ch in stars if yy == y and (x, y) not in twinkle_set]
    if row:
        static.append(f'<g transform="translate(0 {PAD_TOP + (y + 1) * CH - 4})">{row_text(row, "s")}</g>')
tw_parts = []
for i, (x, y, _) in enumerate(twinkle):
    dur = rng.choice([5.5, 7, 8.5, 10])
    delay = rng.uniform(1.5, 9)
    tw_parts.append(
        f'<text class="t" x="{x * CW}" y="{PAD_TOP + (y + 1) * CH - 4}" '
        f'style="animation-duration:{dur}s;animation-delay:{delay:.1f}s">+</text>'
    )

THEMES = {
    "dark": dict(name="#e6edf3", noise="#58a6ff", star="#3d444d", tw="#58a6ff"),
    "light": dict(name="#1f2328", noise="#0969da", star="#c8d1da", tw="#0969da"),
}

for theme, c in THEMES.items():
    css = f"""
text{{font-family:ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono','DejaVu Sans Mono',monospace;font-size:{FS}px;white-space:pre}}
.n{{fill:{c['name']}}}
.z{{fill:{c['noise']};opacity:.7}}
.s{{fill:{c['star']}}}
.t{{fill:{c['tw']};opacity:0;animation-name:tw;animation-iteration-count:infinite;animation-timing-function:ease-in-out}}
.f{{opacity:0;animation:frame {DT}s steps(1,end) forwards}}
.fin{{opacity:0;animation:show .01s linear forwards}}
@keyframes frame{{0%{{opacity:1}}100%{{opacity:0}}}}
@keyframes show{{to{{opacity:1}}}}
@keyframes tw{{0%,100%{{opacity:0}}45%,55%{{opacity:.9}}}}
@media (prefers-reduced-motion:reduce){{.f{{display:none}}.fin{{opacity:1;animation:none}}.t{{animation:none}}}}
"""
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-labelledby="ttl">\n'
        f'<title id="ttl">Alok Aeri, drawn in ASCII characters that settle into place on a field of stars</title>\n'
        f"<style>{css}</style>\n"
        f'<g class="stars">{"".join(static)}</g>\n'
        + "\n".join(frames)
        + "\n"
        + final_g
        + "\n"
        + "".join(tw_parts)
        + "\n</svg>\n"
    )
    with open(f"{OUT}/header-{theme}.svg", "w") as f:
        f.write(svg)

# plain-text preview of the final frame, for eyeballing in a terminal
starmap = {(x, y): ch for x, y, ch in stars}
for y in range(ROWS):
    print("".join(final[y][x] if final[y][x] != " " else starmap.get((x, y), " ") for x in range(COLS)))
