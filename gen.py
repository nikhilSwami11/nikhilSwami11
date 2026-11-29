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


# ---------- glass system ----------
SANS = "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def glass_defs(shadow=True):
    """Shared gradients for frosted-glass surfaces. Ids are per-file, so reuse is safe."""
    d = ('<linearGradient id="gBase" x1="0" y1="0" x2="0" y2="1">'
         f'<stop offset="0" stop-color="{NAVY2}"/><stop offset="1" stop-color="{NAVY}"/></linearGradient>'
         '<linearGradient id="gGloss" x1="0" y1="0" x2="0" y2="1">'
         '<stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".45" stop-color="#fff" stop-opacity=".04"/>'
         '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
         '<linearGradient id="gEdge" x1="0" y1="0" x2="0" y2="1">'
         '<stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity=".06"/></linearGradient>'
         '<linearGradient id="gSheen" x1="0" y1="0" x2="1" y2="0">'
         '<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".22"/>'
         '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    if shadow:
        d += ('<filter id="fShadow" x="-20%" y="-20%" width="140%" height="160%">'
              '<feDropShadow dx="0" dy="6" stdDeviation="7" flood-color="#05060f" flood-opacity=".45"/></filter>')
    return d


def glass_rect(x, y, w, h, r, shadow=True):
    """Dark glass panel: gradient body, top gloss, light edge."""
    f = ' filter="url(#fShadow)"' if shadow else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#gBase)"{f}/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h * .55:.1f}" rx="{r}" fill="url(#gGloss)"/>'
            f'<rect x="{x + .75}" y="{y + .75}" width="{w - 1.5}" height="{h - 1.5}" rx="{r - .75}" fill="none" stroke="url(#gEdge)" stroke-width="1.5"/>')


def sheen(x, y, w, h, r, dur=7):
    """A soft light band that glides across a panel now and then."""
    return (f'<clipPath id="cSheen"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath>'
            f'<g clip-path="url(#cSheen)"><rect class="sheen" style="animation-duration:{dur}s" x="{x - w * .6:.0f}" y="{y}" '
            f'width="{w * .45:.0f}" height="{h}" fill="url(#gSheen)" transform="skewX(-20)"/></g>')


SHEEN_STYLE = (".sheen{animation:sh linear infinite}"
               "@keyframes sh{0%,55%{transform:skewX(-20deg) translateX(0)}100%{transform:skewX(-20deg) translateX(260%)}}")


# ---------- banner: pixel desert like the profile photo, glass finish ----------
def banner():
    W, H, R = 960, 300, 22
    scene = [f'<rect width="{W}" height="70" fill="{SKY1}"/>',
             f'<rect y="70" width="{W}" height="70" fill="{SKY2}"/>',
             f'<rect y="140" width="{W}" height="100" fill="{SKY3}"/>']
    cloud = ["..wwww....", ".wwwwwww..", "wwwwwwwwww"]
    for i, (cx, cy, dur) in enumerate([(80, 20, 60), (420, 34, 80), (760, 14, 70)]):
        scene.append(f'<g class="cloud" style="animation-duration:{dur}s;animation-delay:-{i * 17}s">'
                     f'{sprite(cloud, cx, cy, 8, {"w": "#ffffff"})}</g>')
    scene += landscape(W, 0)
    name, px = "NIKHIL SWAMI", 9
    nx = (W - width(name, px)) // 2
    letters = "".join(f'<g class="type" style="animation-delay:{i * 0.12:.2f}s">'
                      f'{text_px(ch, nx + i * 6 * px + 4, 40 + 4, px, "#ffffff")}'
                      f'{text_px(ch, nx + i * 6 * px, 40, px, NAVY)}</g>' for i, ch in enumerate(name))
    # frosted panel: a blurred copy of the scene, clipped to the panel, tinted white
    pw, ph, py = 620, 92, 124
    pxx = (W - pw) // 2
    body = (f'<defs>{glass_defs(False)}<clipPath id="cAll"><rect width="{W}" height="{H}" rx="{R}"/></clipPath>'
            f'<clipPath id="cPanel"><rect x="{pxx}" y="{py}" width="{pw}" height="{ph}" rx="18"/></clipPath>'
            '<filter id="fFrost" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="10"/></filter>'
            '<filter id="fSoft" x="-10%" y="-30%" width="120%" height="180%">'
            '<feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="#0b0d1f" flood-opacity=".25"/></filter>'
            f'<g id="scene">{"".join(scene)}</g></defs>'
            f'<g clip-path="url(#cAll)"><use href="#scene"/>'
            f'<g filter="url(#fSoft)"><g clip-path="url(#cPanel)"><use href="#scene" filter="url(#fFrost)"/></g></g>'
            f'<rect x="{pxx}" y="{py}" width="{pw}" height="{ph}" rx="18" fill="#ffffff" fill-opacity=".38"/>'
            f'<rect x="{pxx + .75}" y="{py + .75}" width="{pw - 1.5}" height="{ph - 1.5}" rx="17.25" fill="none" stroke="#ffffff" stroke-opacity=".85" stroke-width="1.5"/>'
            f'<text class="t1" x="{W / 2}" y="{py + 40}">AI Software Engineer · Software Developer</text>'
            f'<text class="t2" x="{W / 2}" y="{py + 70}">Mobile  ·  AI Agents  ·  Automation</text>'
            f'{letters}<rect class="cur" x="{nx + len(name) * 6 * px}" y="40" width="{px * 5}" height="{px * 7}" fill="{INDIGO}"/>'
            f'{sheen(0, 0, W, H, R, 9)}</g>'
            f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="{R}" fill="none" stroke="#ffffff" stroke-opacity=".55" stroke-width="1.5"/>')
    style = (".cloud{animation:drift linear infinite}@keyframes drift{from{transform:translateX(-300px)}to{transform:translateX(1000px)}}"
             + LAND_STYLE + SHEEN_STYLE +
             f"text{{font-family:{SANS};text-anchor:middle}}"
             f".t1{{font-size:26px;font-weight:650;fill:{NAVY};letter-spacing:.01em}}"
             f".t2{{font-size:17px;font-weight:500;fill:{INDIGO_D};letter-spacing:.04em}}"
             ".type{animation:in .01s steps(1) both}@keyframes in{from{opacity:0}to{opacity:1}}"
             ".cur{animation:bl 1s steps(1) infinite}@keyframes bl{50%{opacity:0}}")
    return svg(W, H, body, "Nikhil Swami - AI Software Engineer and Software Developer", style, crisp=False)


def footer():
    """Closing strip that bookends the banner."""
    W, H, dy, R = 960, 170, -124, 22
    body = (f'<defs><clipPath id="cAll"><rect width="{W}" height="{H}" rx="{R}"/></clipPath>{glass_defs(False)}</defs>'
            f'<g clip-path="url(#cAll)"><rect width="{W}" height="{H}" fill="{SKY3}"/>{"".join(landscape(W, dy))}'
            f'<text x="{W / 2}" y="40">Thanks for stopping by</text>{sheen(0, 0, W, H, R, 9)}</g>'
            f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="{R}" fill="none" stroke="#ffffff" stroke-opacity=".55" stroke-width="1.5"/>')
    style = LAND_STYLE + SHEEN_STYLE + f"text{{font-family:{SANS};font-size:22px;font-weight:650;fill:{NAVY};text-anchor:middle}}"
    return svg(W, H, body, "Thanks for stopping by", style, crisp=False)


# ---------- link buttons: glass pills ----------
LINKS = {"linkedin": ("linkedin", "LinkedIn"), "email": ("gmail", "Email"),
         "github": ("github", "GitHub"), "portfolio": ("~WEB", "Portfolio")}


def link_tile(slug, label):
    icon_s, pad = 24, 14
    W = pad + icon_s + 10 + int(len(label) * 8.6) + pad + 6
    H, m = 44, 6  # m: room for the shadow
    ic = (f'<circle cx="{m + pad + 12}" cy="{m + 22}" r="11" fill="none" stroke="{SKY2}" stroke-width="1.6"/>'
          f'<path d="M{m + pad + 1} {m + 22}h22M{m + pad + 12} {m + 11}c-5 6-5 16 0 22c5-6 5-16 0-22" fill="none" stroke="{SKY2}" stroke-width="1.6"/>'
          if slug.startswith("~") else icon(slug, m + pad, m + 10, icon_s, "l_"))
    body = (f'<defs>{glass_defs()}</defs>{glass_rect(m, m, W, H, 22)}{ic}'
            f'<text x="{m + pad + icon_s + 10}" y="{m + 28}">{label}</text>')
    style = f"text{{font-family:{SANS};font-size:15px;font-weight:600;fill:{INK};letter-spacing:.01em}}"
    return svg(W + 2 * m, H + 2 * m + 6, body, label, style, crisp=False)


# ---------- the 3 C's ----------
COFFEE = ["..s..s....", "...s..s...", "..s..s....", "cccccccc..", "cbbbbbbccc",
          "cccccccc.c", "cccccccc.c", "ccccccccc.", ".cccccc...", ".........."]
LAPTOP = ["kkkkkkkkkk", "kddddddddk", "kdggggdddk", "kdddggggdk", "kdgg$ddddk",
          "kddddddddk", "kkkkkkkkkk", ".kkkkkkkk.", "kkkkkkkkkk", ".........."]
SPARK = ["....o.....", "....o.....", "o...o...o.", ".o..o..o..", "..o.o.o...",
         "ooooooooo.", "..o.o.o...", ".o..o..o..", "o...o...o.", "....o....."]


def three_cs():
    cols = {"s": INDIGO_L, "c": INK, "b": BROWN, "k": INDIGO_L, "d": NAVY, "g": GOLD, "o": CORAL, "$": SKY2}
    tiles = [("Coffee", COFFEE, "steam"), ("Code", LAPTOP, ""), ("Claude", SPARK, "spark")]
    T, px, gap, m = 92, 5, 34, 8
    W = 3 * T + 2 * gap + 130 + 2 * m
    body = [f'<defs>{glass_defs()}</defs>']
    for i, (label, art, cls) in enumerate(tiles):
        x = m + i * (T + gap)
        ax, ay = x + (T - 50) // 2, m + 12
        body.append(glass_rect(x, m, T, T + 14, 18))
        if cls == "steam":
            body.append(f'<g class="steam">{sprite(art[:3], ax, ay, px, cols)}</g>{sprite(art[3:], ax, ay + 15, px, cols)}')
        elif cls == "spark":
            body.append(f'<g class="spark">{sprite(art, ax, ay, px, cols)}</g>')
        else:
            body.append(sprite([r.replace("$", "d") for r in art], ax, ay, px, cols))
            body.append(f'<rect class="cur" x="{ax + 4 * px}" y="{ay + 4 * px}" width="{px}" height="{px}" fill="{SKY2}"/>')
        body.append(f'<text class="lb" x="{x + T / 2}" y="{m + T}">{label}</text>')
        if i < 2:
            body.append(f'<text class="op" x="{x + T + gap / 2}" y="{m + 62}">+</text>')
    body.append(f'<text class="tail" x="{m + 3 * T + 2 * gap + 10}" y="{m + 60}">then I play.</text>')
    style = (f"text{{font-family:{SANS}}}.lb{{font-size:14px;font-weight:600;fill:{INK};text-anchor:middle}}"
             f".op{{font-size:26px;font-weight:300;fill:{GOLD};text-anchor:middle}}"
             f".tail{{font-size:17px;font-weight:500;font-style:italic;fill:{INDIGO_L}}}"
             ".steam{animation:st 1.6s steps(2) infinite}@keyframes st{50%{transform:translateY(-3px);opacity:.5}}"
             ".spark{transform-box:fill-box;transform-origin:center;animation:sp 2.4s " + EASE + " infinite}"
             "@keyframes sp{50%{transform:scale(.8) rotate(45deg)}}"
             ".cur{animation:bl 1s steps(1) infinite}@keyframes bl{50%{opacity:0}}")
    return svg(W, T + 14 + 2 * m + 6, "".join(body), "The 3 C's in my life: coffee, code, Claude. Then I play.", style, crisp=False)


# ---------- section heading icons: GitHub Octicons on glass ----------
HICONS = {"about": "person-24", "skills": "stack-24", "work": "briefcase-24",
          "projects": "rocket-24", "contact": "mail-24"}


def heading_icon(name):
    raw = (ICONS / f"oct-{name}.svg").read_text()
    paths = "".join(re.findall(r"<path[^>]*/>", raw))
    body = (f'<defs><linearGradient id="gI" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{GOLD}"/>'
            f'<stop offset="1" stop-color="{CORAL}"/></linearGradient>{glass_defs(False)}</defs>'
            f'{glass_rect(0, 0, 32, 32, 9, shadow=False)}'
            f'<g transform="translate(6 6) scale(.8333)" fill="url(#gI)">{paths}</g>')
    return svg(32, 32, body, "", crisp=False)


def repo_icon():
    raw = (ICONS / "oct-repo-16.svg").read_text()
    paths = "".join(re.findall(r"<path[^>]*/>", raw))
    return svg(16, 16, f'<g fill="{INDIGO_L}">{paths}</g>', "", crisp=False)


# ---------- About portrait: halftone of the profile photo ----------
def portrait():
    """Glowing halftone of the person only (Vision mask), on a glass card, dots reveal top-down."""
    from PIL import Image, ImageFilter
    src, mask = ROOT / "logos" / "portrait-src.jpg", ROOT / "logos" / "portrait-mask.png"
    im = Image.open(src).convert("L")
    m = Image.open(mask).convert("L").resize(im.size, Image.LANCZOS)
    box = (70, 50, 420, 400)  # head and shoulders in the 460px avatar
    L = im.crop(box).filter(ImageFilter.UnsharpMask(3, 120, 2))
    m = m.crop(box).filter(ImageFilter.GaussianBlur(1.5))
    inside = sorted(L.getpixel((x, y)) for y in range(0, L.height, 3) for x in range(0, L.width, 3) if m.getpixel((x, y)) > 128)
    lo, hi = inside[len(inside) // 50], inside[-len(inside) // 100]
    N, S, pad = 84, 320, 16
    step = S / N
    g, mm = L.resize((N, N), Image.LANCZOS), m.resize((N, N), Image.LANCZOS)
    bands = [[] for _ in range(12)]
    for r in range(N):
        for c in range(N):
            if mm.getpixel((c, r)) < 77:
                continue
            v = max(0, min(1, (g.getpixel((c, r)) - lo) / (hi - lo)))
            rad = (0.14 + 0.86 * v ** 0.9) * step * 0.56
            col = "#ffe08a" if v > .72 else GOLD if v > .5 else CORAL if v > .3 else INDIGO_L if v > .15 else INDIGO
            bands[r * 12 // N].append(f'<circle cx="{pad + (c + .5) * step:.1f}" cy="{pad + (r + .5) * step:.1f}" r="{rad:.2f}" fill="{col}"/>')
    W = S + 2 * pad
    dots = "".join(f'<g class="rv" style="animation-delay:{i * .1:.2f}s">{"".join(b)}</g>' for i, b in enumerate(bands))
    glow = (f'<radialGradient id="gGlow" cx=".45" cy=".38" r=".5"><stop offset="0" stop-color="{GOLD}" stop-opacity=".22"/>'
            f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>')
    body = (f'<defs>{glass_defs(False)}{glow}</defs>{glass_rect(0, 0, W, W, 26, shadow=False)}'
            f'<rect width="{W}" height="{W}" rx="26" fill="url(#gGlow)"/>{dots}{sheen(0, 0, W, W, 26, 8)}')
    # a light wave rolls down the dots; fully visible at rest, so a still frame is never blank
    style = (".rv{animation:wv 4.8s ease-in-out infinite}@keyframes wv{0%,40%,100%{opacity:1}20%{opacity:.45}}"
             + SHEEN_STYLE)
    return svg(W, W, body, "Halftone portrait of Nikhil Swami", style, crisp=False)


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
