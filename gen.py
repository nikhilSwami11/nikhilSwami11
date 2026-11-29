#!/usr/bin/env python3
"""Generate the SVGs in assets/. Run: python3 gen.py  (Pillow needed for logos)

- Pixel text comes from a 5x7 bitmap font drawn as <path>s: GitHub shows README SVGs
  as images and blocks external fonts, so no web font is used.
- Tech icons are skillicons.dev tiles cached in icons/ (refetched only if missing),
  re-tinted to this palette, so the profile never depends on a live third-party service.
- Every graphic except the banner has a transparent background and fills its own tiles,
  so it reads on both GitHub light and dark themes.
Palette is taken from the profile photo: desert sky, mountain indigo, wildflower gold.
"""
import base64
import io
import math
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).parent
ICONS = ROOT / "icons"

FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "10001", "11001", "10101", "10011", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    " ": ["00000"] * 7,
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "/": ["00001", "00001", "00010", "00100", "01000", "10000", "10000"],
    "@": ["01110", "10001", "10111", "10101", "10111", "10000", "01111"],
    ">": ["10000", "01000", "00100", "00010", "00100", "01000", "10000"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
}

NAVY, NAVY2, INK = "#0b0d1f", "#1b2040", "#f4f1ea"
SKY1, SKY2, SKY3 = "#a9c4ef", "#bcd8fd", "#cbe0fa"
INDIGO, INDIGO_L, INDIGO_D = "#5a6a9a", "#8a9bcf", "#3b4470"
GOLD, KHAKI, KHAKI_D, BROWN, CORAL = "#f2c230", "#a89268", "#8e7b5e", "#6b4a35", "#e8875a"
EDGE = "#3b4470"  # tile border, GitHub-style 1px-ish outline in palette indigo

REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}.type,.pop{opacity:1!important;transform:none!important}}"
EASE = "cubic-bezier(.16,1,.3,1)"  # expo-out


def text_px(s, x, y, px, fill):
    d, cx = [], x
    for ch in s.upper():
        for r, row in enumerate(FONT[ch]):
            for c, b in enumerate(row):
                if b == "1":
                    d.append(f"M{cx + c * px} {y + r * px}h{px}v{px}h-{px}z")
        cx += 6 * px
    return f'<path fill="{fill}" d="{"".join(d)}"/>' if d else ""


def width(s, px):
    return len(s) * 6 * px - px


def sprite(rows, x, y, px, colors):
    return "".join(f'<rect x="{x + c * px}" y="{y + r * px}" width="{px}" height="{px}" fill="{colors[ch]}"/>'
                   for r, row in enumerate(rows) for c, ch in enumerate(row) if ch != ".")


def svg(w, h, body, label, style="", crisp=True):
    role = f'role="img" aria-label="{label}"' if label else 'aria-hidden="true"'
    st = f"<style>{style}{REDUCED}</style>" if style else ""
    sr = ' shape-rendering="crispEdges"' if crisp else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}"{sr} {role}>{st}{body}</svg>')


# ---------- polished pixel panel ----------
PANEL = {"base": NAVY2, "light": "#323a72", "dark": "#10142b", "line": "#05060f"}


def pixel_panel(x, y, w, h, u=4, shadow=True, c=PANEL):
    """Pixel-art panel: notched corners, 1-unit outline, bevel light top-left and dark bottom-right,
    stepped drop shadow. The hard shadow is the pixel world's own depth, not a costume."""
    def notched(x, y, w, h, fill, op=""):
        return (f'<rect x="{x + u}" y="{y}" width="{w - 2 * u}" height="{h}" fill="{fill}"{op}/>'
                f'<rect x="{x}" y="{y + u}" width="{w}" height="{h - 2 * u}" fill="{fill}"{op}/>')
    out = notched(x + u, y + u, w, h, "#05060f", ' fill-opacity=".35"') if shadow else ""
    out += notched(x, y, w, h, c["line"])
    out += notched(x + u, y + u, w - 2 * u, h - 2 * u, c["base"])
    out += (f'<rect x="{x + 2 * u}" y="{y + u}" width="{w - 4 * u}" height="{u}" fill="{c["light"]}"/>'
            f'<rect x="{x + u}" y="{y + 2 * u}" width="{u}" height="{h - 4 * u}" fill="{c["light"]}"/>'
            f'<rect x="{x + 2 * u}" y="{y + h - 2 * u}" width="{w - 4 * u}" height="{u}" fill="{c["dark"]}"/>'
            f'<rect x="{x + w - 2 * u}" y="{y + 2 * u}" width="{u}" height="{h - 4 * u}" fill="{c["dark"]}"/>')
    return out


def pixel_frame(W, H, u=8):
    """Notched pixel border for full-width scenes (banner, footer): navy frame with a light inner line."""
    return (f'<path fill="{NAVY}" fill-rule="evenodd" d="M0 0H{W}V{H}H0Z M{u * 2} {u}H{W - u * 2}V{u * 2}H{W - u}V{H - u * 2}H{W - u * 2}'
            f'V{H - u}H{u * 2}V{H - u * 2}H{u}V{u * 2}H{u * 2}Z"/>'
            f'<rect x="{u * 2}" y="{u}" width="{W - u * 4}" height="2" fill="#ffffff" fill-opacity=".55"/>')


# ---------- icons ----------
def icon(slug, x, y, size, uid):
    """Inline a cached skillicons tile, retinted to the palette, ids made unique."""
    f = ICONS / f"{slug}.svg"
    if not f.exists():
        with urllib.request.urlopen(f"https://skillicons.dev/icons?i={slug}&theme=dark", timeout=15) as r:
            f.write_bytes(r.read())
    raw = f.read_text()
    inner = raw[raw.index("<svg", raw.index("<svg") + 1): raw.rindex("</g>")]
    inner = inner.replace('fill="#242938"', f'fill="{NAVY2}"')
    inner = re.sub(r'id="([^"]+)"', lambda m: f'id="{uid}{m[1]}"', inner)
    inner = re.sub(r'(url\(#|href="#)([^")]+)', lambda m: f"{m[1]}{uid}{m[2]}", inner)
    inner = re.sub(r'\s(width|height)="256"', "", inner, count=2)  # replaced by our size below
    return inner.replace("<svg ", f'<svg x="{x}" y="{y}" width="{size}" height="{size}" ', 1)


def chip_tile(label, x, y, size):
    """Text tile in the same shape as an icon tile, for tech without an icon."""
    lines = label.split(" ")
    px = 2
    body = f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * 60 // 256}" fill="{NAVY2}"/>'
    total = len(lines) * 7 * px + (len(lines) - 1) * 4
    for i, ln in enumerate(lines):
        while width(ln, px) > size - 8 and px > 1:
            px -= 1
        body += text_px(ln, x + (size - width(ln, px)) // 2, y + (size - total) // 2 + i * (7 * px + 4), px, GOLD)
    return body


# ---------- banner: pixel desert like the profile photo ----------
def landscape(W, dy):
    """Parallax mountains, desert ground and wildflowers; dy shifts the scene up."""
    body = []
    for cls, color, base, amp, f1, f2 in [("far", INDIGO_L, 214, 26, 0.013, 0.031), ("near", INDIGO, 232, 22, 0.021, 0.047)]:
        cols = []
        for x in range(-64, W + 64, 8):  # overscan so the parallax drift never shows an edge
            top = int(base - amp * (math.sin(x * f1 + 1) * 0.6 + math.sin(x * f2) * 0.4 + 0.6)) // 8 * 8 + dy
            cols.append(f"M{x} {top}h8V{250 + dy}h-8z")
        body.append(f'<path class="{cls}" fill="{color}" d="{"".join(cols)}"/>')
    body.append(f'<rect y="{244 + dy}" width="{W}" height="56" fill="{KHAKI}"/>')
    body.append(f'<rect y="{270 + dy}" width="{W}" height="30" fill="{KHAKI_D}"/>')
    for i in range(70):
        x, y = (i * i * 53 + i * 211) % W // 4 * 4, 250 + dy + (i * i * 7 + i * 29) % 44 // 4 * 4
        c = GOLD if i % 3 else CORAL
        body.append(f'<rect class="fl" style="animation-delay:{(i % 9) * 0.35:.2f}s" x="{x}" y="{y}" width="4" height="4" fill="{c}"/>')
    return body


LAND_STYLE = (".far{animation:par 18s ease-in-out infinite alternate}.near{animation:par 18s ease-in-out infinite alternate-reverse}"
              "@keyframes par{to{transform:translateX(-16px)}}"
              ".fl{animation:fl 3.2s steps(1) infinite}@keyframes fl{50%{transform:translateY(-4px)}}")


def footer():
    """Closing strip that bookends the banner."""
    W, H, dy = 960, 170, -124
    msg = "THANKS FOR STOPPING BY"
    body = [f'<rect width="{W}" height="{H}" fill="{SKY3}"/>', *landscape(W, dy),
            text_px(msg, (W - width(msg, 3)) // 2, 20, 3, NAVY),
            pixel_frame(W, H)]
    return svg(W, H, "".join(body), "Thanks for stopping by", LAND_STYLE)


def banner():
    W, H = 960, 300
    body = [f'<rect width="{W}" height="70" fill="{SKY1}"/>',
            f'<rect y="70" width="{W}" height="70" fill="{SKY2}"/>',
            f'<rect y="140" width="{W}" height="100" fill="{SKY3}"/>']
    cloud = ["..wwww....", ".wwwwwww..", "wwwwwwwwww"]
    for i, (cx, cy, dur) in enumerate([(80, 20, 60), (420, 34, 80), (760, 14, 70)]):
        body.append(f'<g class="cloud" style="animation-duration:{dur}s;animation-delay:-{i * 17}s">'
                    f'{sprite(cloud, cx, cy, 8, {"w": "#ffffff"})}</g>')
    body += landscape(W, 0)
    name, px = "NIKHIL SWAMI", 9
    nx = (W - width(name, px)) // 2
    for i, ch in enumerate(name):
        body.append(f'<g class="type" style="animation-delay:{i * 0.12:.2f}s">'
                    f'{text_px(ch, nx + i * 6 * px + 4, 46 + 4, px, "#ffffff")}'
                    f'{text_px(ch, nx + i * 6 * px, 46, px, NAVY)}</g>')
    body.append(f'<rect class="cur" x="{nx + len(name) * 6 * px}" y="46" width="{px * 5}" height="{px * 7}" fill="{INDIGO}"/>')
    sub = "AI SOFTWARE ENGINEER - SOFTWARE DEVELOPER"
    body.append(text_px(sub, (W - width(sub, 3)) // 2, 130, 3, NAVY))
    sub2 = "MOBILE . AI AGENTS . AUTOMATION"
    body.append(text_px(sub2, (W - width(sub2, 3)) // 2, 166, 3, INDIGO_D))
    body.append(pixel_frame(W, H))
    style = (".cloud{animation:drift linear infinite}@keyframes drift{from{transform:translateX(-300px)}to{transform:translateX(1000px)}}"
             + LAND_STYLE +
             ".type{animation:in .01s steps(1) both}@keyframes in{from{opacity:0}to{opacity:1}}"
             ".cur{animation:bl 1s steps(1) infinite}@keyframes bl{50%{opacity:0}}")
    return svg(W, H, "".join(body), "Nikhil Swami - AI Software Engineer and Software Developer", style)


# ---------- link tiles: GitHub-button shape, palette colors ----------
LINKS = {"linkedin": ("linkedin", "LINKEDIN"), "email": ("gmail", "EMAIL"),
         "github": ("github", "GITHUB"), "portfolio": ("~WEB", "PORTFOLIO")}


def link_tile(slug, label):
    px, icon_s, u = 2, 24, 4
    W = 4 * u + icon_s + 10 + width(label, px) + 4 * u
    H = 48
    ic = chip_tile("WWW", 4 * u, (H - icon_s) // 2, icon_s) if slug.startswith("~") else icon(slug, 4 * u, (H - icon_s) // 2, icon_s, "l_")
    body = f'{pixel_panel(0, 0, W, H, u)}{ic}{text_px(label, 4 * u + icon_s + 10, (H - 14) // 2, px, INK)}'
    return svg(W + u, H + u, body, label.title())


# ---------- the 3 C's ----------
COFFEE = ["..s..s....", "...s..s...", "..s..s....", "cccccccc..", "cbbbbbbccc",
          "cccccccc.c", "cccccccc.c", "ccccccccc.", ".cccccc...", ".........."]
LAPTOP = ["kkkkkkkkkk", "kddddddddk", "kdggggdddk", "kdddggggdk", "kdgg$ddddk",
          "kddddddddk", "kkkkkkkkkk", ".kkkkkkkk.", "kkkkkkkkkk", ".........."]
SPARK = ["....o.....", "....o.....", "o...o...o.", ".o..o..o..", "..o.o.o...",
         "ooooooooo.", "..o.o.o...", ".o..o..o..", "o...o...o.", "....o....."]


def three_cs():
    cols = {"s": INDIGO_L, "c": INK, "b": BROWN, "k": INDIGO_L, "d": NAVY, "g": GOLD, "o": CORAL, "$": SKY2}
    tiles = [("COFFEE", COFFEE, "steam"), ("CODE", LAPTOP, ""), ("CLAUDE", SPARK, "spark")]
    T, px, gap = 84, 5, 36
    W = 3 * T + 2 * gap + 150
    body = []
    for i, (label, art, cls) in enumerate(tiles):
        x = i * (T + gap)
        body.append(pixel_panel(x, 0, T, T + 22, 4))
        if cls == "steam":  # steam rows animate on their own
            body.append(f'<g class="steam">{sprite(art[:3], x + 17, 10, px, cols)}</g>{sprite(art[3:], x + 17, 25, px, cols)}')
        elif cls == "spark":
            body.append(f'<g class="spark">{sprite(art, x + 17, 10, px, cols)}</g>')
        else:
            body.append(sprite([r.replace("$", "d") for r in art], x + 17, 10, px, cols))
            body.append(f'<rect class="cur" x="{x + 17 + 4 * px}" y="{10 + 4 * px}" width="{px}" height="{px}" fill="{SKY2}"/>')
        body.append(text_px(label, x + (T - width(label, 2)) // 2, T - 6, 2, INK))
        if i < 2:
            body.append(text_px("+", x + T + (gap - width("+", 3)) // 2, 42, 3, GOLD))
    tail = "THEN I PLAY"
    body.append(text_px(tail, 3 * T + 2 * gap + 14, 46, 2, INDIGO_L))
    style = (".steam{animation:st 1.6s steps(2) infinite}@keyframes st{50%{transform:translateY(-3px);opacity:.5}}"
             ".spark{transform-box:fill-box;transform-origin:center;animation:sp 2.4s " + EASE + " infinite}"
             "@keyframes sp{50%{transform:scale(.8) rotate(45deg)}}"
             ".cur{animation:bl 1s steps(1) infinite}@keyframes bl{50%{opacity:0}}")
    return svg(W, T + 28, "".join(body), "The 3 C's in my life: coffee, code, Claude. Then I play.", style)


# ---------- section heading icons (pixel accent) ----------
HICONS = {
    "about": ["..yyyy..", ".yyyyyy.", ".ysyysy.", ".yyyyyy.", "..yyyy..", ".pppppp.", "pppppppp", "pppppppp"],
    "skills": ["yyyyyyyy", "y......y", "pppppppp", "p......p", "ssssssss", "s......s", "ssssssss", "........"],
    "work": ["..pppp..", "..p..p..", "yyyyyyyy", "y......y", "yyyysyyy", "y......y", "yyyyyyyy", "........"],
    "projects": ["....y...", "...yyy..", "..yyyyy.", "yyyyyyyy", "..yyyyy.", "..y.y.y.", ".p..p..p", "........"],
    "contact": ["yyyyyyyy", "yy....yy", "y.y..y.y", "y..yy..y", "y......y", "y......y", "yyyyyyyy", "........"],
}


def heading_icon(rows):
    return svg(24, 24, sprite(rows, 0, 0, 3, {"y": GOLD, "p": CORAL, "s": INDIGO_L}), "")


# ---------- About portrait: the profile photo as floating colored dots ----------
def portrait():
    """Photo halftone (sky to shoulders) in the photo's own colors; the Vision mask marks the person.
    A demo cursor glides across the sky and background dots part around it (README images cannot
    react to a real cursor; the real hover lives on the GitHub Pages version).
    Columns of dots bob in a wave, loose dots drift off the hair. Every frame is fully drawn, so a still is never blank.
    GitHub shows README SVGs as plain images, so hover effects are impossible; motion is self-running."""
    from PIL import Image, ImageFilter
    src, mask = ROOT / "logos" / "portrait-src.jpg", ROOT / "logos" / "portrait-mask.png"
    import colorsys
    rgb = Image.open(src).convert("RGB")
    m = Image.open(mask).convert("L").resize(rgb.size, Image.LANCZOS)
    box = (90, 0, 410, 320)  # zoomed: sky down to the shoulders, raised arm included
    rgb = rgb.crop(box).filter(ImageFilter.UnsharpMask(3, 120, 2))
    L = rgb.convert("L")
    m = m.crop(box).filter(ImageFilter.GaussianBlur(1.5))
    inside = sorted(L.getpixel((x, y)) for y in range(0, L.height, 3) for x in range(0, L.width, 3) if m.getpixel((x, y)) > 128)
    lo, hi = inside[len(inside) // 50], inside[-len(inside) // 100]
    N, S, pad, BANDS = 80, 320, 20, 40
    C = rgb.resize((N, N), Image.LANCZOS)
    step = S / N
    g, mm = L.resize((N, N), Image.LANCZOS), m.resize((N, N), Image.LANCZOS)
    cols, edge, dots = [{} for _ in range(BANDS)], [], []
    path_y, T, SWEEP = pad + .2 * S, 9, .6  # demo cursor glides across the sky every T seconds
    for r in range(N):
        for c in range(N):
            person = mm.getpixel((c, r)) >= 77
            v = max(0, min(1, (g.getpixel((c, r)) - lo) / (hi - lo)))
            rad = .46 * step if person else .42 * step  # the person reads a touch denser than the scene
            h_, s_, b_ = colorsys.rgb_to_hsv(*(ch / 255 for ch in C.getpixel((c, r))))
            # the photo's own color; only the black sweater gets lifted so it shows on black
            col = "#%02x%02x%02x" % tuple(round(ch * 255) for ch in colorsys.hsv_to_rgb(h_, min(1, s_ * 1.1), min(1, b_ * 1.05)))
            x, y = pad + (c + .5) * step, pad + (r + .5) * step
            dot = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.2f}" fill="{col}"/>'
            near = not person and abs(y - path_y) < 56  # background dots the demo cursor brushes past
            key = (("u" if y < path_y else "d") + str(0 if abs(y - path_y) < 18 else 1 if abs(y - path_y) < 34 else 2)) if near else "-"
            cols[c * BANDS // N].setdefault(key, []).append(dot)
            dots.append((round(x, 1), round(y, 1), round(rad, 2), col, int(person)))  # person dots stay put on hover
            if person and v > .45 and mm.getpixel((c, max(0, r - 2))) < 77:
                edge.append((x, y, col))  # top silhouette: where loose dots lift off
    W = S + 2 * pad
    body = []  # no backdrop: the dots sit straight on the page
    for i, band in enumerate(cols):
        bx = pad + (i + .5) * S / BANDS
        delay = (bx + 10) / (W + 20) * SWEEP * T  # when the cursor reaches this column
        inner = "".join(f'<g class="p{k}" style="animation-delay:{delay:.2f}s">{"".join(d)}</g>' if k != "-" else "".join(d)
                        for k, d in band.items())
        body.append(f'<g class="fl" style="animation-delay:-{i * .14:.2f}s">{inner}</g>')
    arrow = ["k.......", "kk......", "kwk.....", "kwwk....", "kwwwk...", "kwwwwk..", "kwwkkk..", "kk.kwk..", "k...kk.."]
    body.append(f'<g class="cursor"><g transform="translate(-2 {path_y - 2:.0f})">{sprite(arrow, 0, 0, 2, {"k": "#0b0d1f", "w": "#ffffff"})}</g></g>')
    for k, (x, y, col) in enumerate(edge[:: max(1, len(edge) // 22)]):
        body.append(f'<circle class="pt" style="animation-delay:-{k * .7 % 6:.1f}s;animation-duration:{5 + k % 4}s" '
                    f'cx="{x:.1f}" cy="{y:.1f}" r="{1.2 + k % 3 * .5:.1f}" fill="{col}"/>')
    push = ""
    for side, sign in (("u", -1), ("d", 1)):
        for b, amt in enumerate((10, 6, 3)):
            push += (f".p{side}{b}{{animation:p{side}{b} {T}s ease-out infinite}}"
                     f"@keyframes p{side}{b}{{0%,10%,100%{{transform:none}}3%{{transform:translate({amt * .3:.1f}px,{sign * amt}px)}}}}")
    style = (".fl{animation:fl 5.6s ease-in-out infinite}@keyframes fl{50%{transform:translateY(-1.5px)}}" + push +
             f".cursor{{animation:cu {T}s linear infinite}}"
             f"@keyframes cu{{0%{{transform:translateX(-10px);opacity:1}}{SWEEP * 100:.0f}%{{transform:translateX({W + 10}px);opacity:1}}"
             f"{SWEEP * 100 + .1:.1f}%,100%{{opacity:0;transform:translateX({W + 10}px)}}}}"
             ".pt{opacity:0;animation:pt linear infinite}"
             "@keyframes pt{0%{opacity:0;transform:none}15%{opacity:.9}100%{opacity:0;transform:translate(6px,-34px)}}")
    portrait.dots, portrait.size = dots, W  # reused by the hover page
    return svg(W, W, "".join(body), "Portrait of Nikhil Swami in the desert, drawn in floating colored dots", style, crisp=False)


def hover_page():
    """docs/index.html: the same dots on a canvas; they scatter away from the cursor or finger and spring back.
    GitHub README images cannot react to hover, so the README portrait links here (GitHub Pages)."""
    import json
    data = json.dumps(portrait.dots, separators=(",", ":"))
    html = (ROOT / "hover.template.html").read_text().replace("/*DOTS*/[]", data).replace("/*SIZE*/0", str(portrait.size))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(html)


REPO = ["yyyyyyy.", "y.....y.", "y.sss.y.", "y.....y.", "y.sss.y.", "y.....y.", "yyyyyyy.", ".y.y...."]


def repo_icon():
    return svg(16, 16, sprite(REPO, 0, 0, 2, {"y": INDIGO_L, "s": GOLD}), "")


# ---------- companies ----------
def mono_logo(letter, color):
    body = (f'<rect width="96" height="96" rx="20" fill="{color}"/>'
            f'<text x="48" y="66" text-anchor="middle" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" '
            f'font-weight="700" font-size="54" fill="#ffffff">{letter}</text>')
    return svg(96, 96, body, "", crisp=False)


def png_logo(src, size=96):
    from PIL import Image
    im = Image.open(src).convert("RGBA")
    im.thumbnail((size * 2, size * 2), Image.LANCZOS)  # 2x for retina, smooth not pixelated
    buf = io.BytesIO()
    im.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    body = (f'<clipPath id="r"><rect width="{size}" height="{size}" rx="20"/></clipPath>'
            f'<image clip-path="url(#r)" width="{size}" height="{size}" href="data:image/png;base64,{b64}"/>')
    return svg(size, size, body, "", crisp=False)


# ---------- project tech badges (same badge style as the skills table) ----------
EXTRA_BADGES = {"FAISS": ("meta", "bcd8fd"), "Solidity": ("solidity", "bcd8fd"), "JavaScript": ("javascript", "F7DF1E"),
                "Ethereum": ("ethereum", "bcd8fd"), "Web3": ("web3dotjs", "F16822"), "Supabase": ("supabase", "3FCF8E"),
                "Vercel": ("vercel", "f4f1ea"), "LLM": ("", ""), "Chrome Extension": ("googlechrome", "4285F4")}
PROJECT_STACKS = {
    "text2sql": ["Python", "PyTorch", "LangChain", "FAISS", "RAG"],
    "affinity": ["Python", "FastAPI", "PostgreSQL", "Next.js", "Vercel"],
    "supplychain": ["Solidity", "JavaScript", "Ethereum", "Web3"],
    "nutriflow": ["TypeScript", "Next.js", "Supabase", "Vercel", "LLM"],
    "jobdesk": ["Python", "LLM Agents", "Chrome Extension"],
    "taxi": ["Python", "Kafka", "Kubernetes", "Docker", "Neo4j"],
}


# Tech stack table in README.md (between stack markers). Pruned to what the resume backs.
# (label, simple-icons slug or si-file in icons/, brand color for the logo)
STACK_TABLE = [
    ("AI & LLMs", [("LLM Agents", "", ""), ("Claude Code", "claude", "D97757"), ("LangChain", "langchain", "8a9bcf"),
                   ("RAG", "", ""), ("PyTorch", "pytorch", "EE4C2C"), ("Hugging Face", "huggingface", "FFD21E")]),
    ("Backend", [("Python", "python", "3776AB"), ("Go", "go", "00ADD8"), ("C# / .NET", "dotnet", "bcd8fd"),
                 ("Node.js", "nodedotjs", "5FA04E"), ("FastAPI", "fastapi", "009688"), ("Kafka", "apachekafka", "f4f1ea")]),
    ("Mobile & Web", [("Flutter", "flutter", "02569B"), ("Dart", "dart", "0175C2"), ("React", "react", "61DAFB"),
                      ("Next.js", "nextdotjs", "f4f1ea"), ("TypeScript", "typescript", "3178C6"), ("Firebase", "firebase", "FFCA28")]),
    ("Data", [("PostgreSQL", "postgresql", "bcd8fd"), ("MySQL", "mysql", "bcd8fd"), ("Redis", "redis", "FF4438"), ("Neo4j", "neo4j", "4581C3")]),
    ("Cloud & DevOps", [("AWS", "", ""), ("Azure", "si-microsoftazure", "0078D4"), ("Docker", "docker", "2496ED"),
                        ("Kubernetes", "kubernetes", "326CE5"), ("GitHub Actions", "githubactions", "2088FF")]),
]


def badge(label, slug, color):
    from urllib.parse import quote
    url = f"https://img.shields.io/badge/{quote(label.replace('-', '--').replace('_', '__'))}-1b2040?style=flat-square"
    if slug.startswith("si-"):  # icon dropped from shields' bundled set: send it as a data URI
        raw = (ICONS / f"{slug}.svg").read_text().replace("<path ", f'<path fill="#{color}" ')
        url += "&logo=data:image/svg+xml;base64," + quote(base64.b64encode(raw.encode()).decode())
    elif slug:
        url += f"&logo={slug}&logoColor={color}"
    return f'<img src="{url}" alt="{label}" />'


def project_badges(labels):
    known = {lbl: (slug, col) for _, items in STACK_TABLE for lbl, slug, col in items} | EXTRA_BADGES
    return " ".join(badge(lbl, *known[lbl]) for lbl in labels)  # KeyError = add the label to EXTRA_BADGES


def stack_table():
    rows = "\n".join(f'  <tr>\n    <td><b>{cat.replace("&", "&amp;")}</b></td>\n    <td>{" ".join(badge(*b) for b in items)}</td>\n  </tr>'
                     for cat, items in STACK_TABLE)
    return f"<table>\n{rows}\n</table>"


def write_readme_block(name, content):
    readme = ROOT / "README.md"
    text = readme.read_text()
    a, b = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    assert a in text and b in text, f"README is missing the {name} markers"
    head, rest = text.split(a)
    readme.write_text(f"{head}{a}\n{content}\n{b}{rest.split(b)[1]}")


if __name__ == "__main__":
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    for old in out.glob("*.svg"):  # generated files only; user files (pdf/png) stay
        if old.name != "portrait.svg":  # its source photo is not in the repo; keep the committed copy
            old.unlink()
    files = {"repo.svg": repo_icon(), "banner.svg": banner(), "footer.svg": footer(), "three-cs.svg": three_cs()}
    files |= {f"link-{k}.svg": link_tile(*v) for k, v in LINKS.items()}
    files |= {f"h-{k}.svg": heading_icon(v) for k, v in HICONS.items()}
    if (ROOT / "logos" / "portrait-src.jpg").exists():
        files["portrait.svg"] = portrait()
        hover_page()
    files |= {"logo-sns.svg": mono_logo("S", CORAL), "logo-fraazo.svg": mono_logo("F", "#2fa36b")}
    for key in ("onsite", "nowfloats", "sns", "fraazo"):
        src = ROOT / "logos" / f"{key}.png"
        if src.exists():  # a real logo file wins over the monogram
            files[f"logo-{key}.svg"] = png_logo(src)
    for name, s in files.items():
        ET.fromstring(s)  # self-check: a malformed SVG shows as a broken image on GitHub
        (out / name).write_text(s)
    write_readme_block("stack", stack_table())
    for k, v in PROJECT_STACKS.items():
        write_readme_block(f"tech-{k}", project_badges(v))
    print(f"wrote {len(files)} files to {out} and the README stack table")
