#!/usr/bin/env python3
"""Build the liquid-glass SVG plates for the kalki-kgp profile README.

Design system is lifted from droppy-code/website/assets/css/site.css — same
paper, same accent, same squircle radii. Glass is built the way the shader
builds it: superellipse mask, magnified core, compressed rim, specular edge.

All numbers below are measured, not invented. Sources in DATA_NOTES.
Regenerate with:  python3 .github/scripts/build-assets.py
"""
import hashlib
import math
import os
import sys

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "assets")

# ---------------------------------------------------------------- measured data
DATA_NOTES = """
languages   : sum of GET /repos/kalki-kgp/{repo}/languages over 42 public non-fork
              repos = 12,015,143 bytes  (2026-12-03)
commit hours: literal local hour of authorship, 1,000 most recent commits
              indexed by GET /search/commits?q=author:kalki-kgp (2,495 total)
contributions: GraphQL contributionsCollection, trailing 12 months (2026-12-03)
"""

LANG_SHARES = (("Swift", 39.12), ("TypeScript", 12.97), ("HTML", 12.81),
               ("Kotlin", 10.93), ("Python", 9.12), ("C#", 4.71),
               ("JavaScript", 3.98), ("Other", 6.36))
LANG_TOTAL_BYTES = 12_015_143
LANG_REPO_COUNT = 42

# index 0..23 = local hour of commit
HOURS = [22, 33, 29, 34, 46, 20, 29, 22, 12, 21, 42, 81,
         58, 53, 75, 47, 72, 55, 61, 42, 26, 38, 51, 31]
HOURS_SAMPLE = 1000
COMMITS_INDEXED = 2495

CONTRIB_YEAR = 1492
ACTIVE_DAYS = 210
DAYS_TRACKED = 369
REPOS_TOUCHED = 43

# ---------------------------------------------------------------- design tokens
#
#   >>>  THE ONE VARIABLE  <<<
#
#   Change ACCENT and the entire profile re-themes: paper tint, glass, blooms,
#   ribs, chakra, the language ramp, both light and dark plates. Everything else
#   is derived from it in OKLCH, so the hue stays true and the lightness
#   relationships hold. Override without editing the file:
#
#       python3 .github/scripts/build-assets.py "#d93a34"
#
#   Sampled from the profile picture: its dominant blood red sits at hue ~1.7
#   deg and carries 27% of the image; the ground there is #060e1e.
#
ACCENT = "#d93a34"

# ---------------------------------------------------------------- colour engine
# Minimal OKLab, so derived tints stay perceptually even instead of drifting
# the way naive RGB lightening does. No dependencies.

def _srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lin_to_srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in rgb)


def rgb_to_oklch(rgb):
    r, g, b = (_srgb_to_lin(c) for c in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s_
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s_
    bb = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s_
    return L, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360


def oklch_to_rgb(L, C, H):
    a = C * math.cos(math.radians(H))
    b = C * math.sin(math.radians(H))
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (_lin_to_srgb(+4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s_),
            _lin_to_srgb(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s_),
            _lin_to_srgb(-0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s_))


def fit(L, C, H):
    """Walk chroma down until the colour is inside sRGB. Keeps hue and lightness."""
    while C > 0:
        rgb = oklch_to_rgb(L, C, H)
        if all(-0.0015 <= c <= 1.0015 for c in rgb):
            return rgb_to_hex(tuple(min(1, max(0, c)) for c in rgb))
        C -= 0.002
    return rgb_to_hex(tuple(min(1, max(0, c)) for c in oklch_to_rgb(L, 0, H)))


# ---------------------------------------------------------------- contrast solver

def _lum(rgb):
    r, g, b = (_srgb_to_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg):
    a, b = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def composite(fg, alpha, bg):
    return tuple(fg[i] * alpha + bg[i] * (1 - alpha) for i in range(3))


def solve_alpha(ink_hex, surface, target=4.6):
    """Lowest alpha at which this ink still clears `target` on that surface."""
    ink = hex_to_rgb(ink_hex)
    a = 0.20
    while a < 1.0:
        if contrast(composite(ink, a, surface), surface) >= target:
            return round(a, 3)
        a += 0.005
    return 1.0


def solve_lightness(C, H, surface, target=4.6, lighter=True):
    """Nearest lightness at this hue that clears `target` on that surface."""
    L = 0.62
    step = 0.005 if lighter else -0.005
    while 0.02 < L < 0.99:
        rgb = hex_to_rgb(fit(L, C, H))
        if contrast(rgb, surface) >= target:
            return round(L, 3)
        L += step
    return 0.9 if lighter else 0.2


# ---------------------------------------------------------------- theme builder

def build_theme(accent_hex, dark=True):
    aL, aC, aH = rgb_to_oklch(hex_to_rgb(accent_hex))
    aC = max(aC, 0.06)

    if dark:
        paper = fit(.145, .007, aH)
        well = fit(.225, .009, aH)
        raised = fit(.272, .011, aH)
        ink_hex = fit(.945, .006, aH)
        glass_a, glass_a2, veil = .055, .085, .07
        surface = composite((1, 1, 1), veil, hex_to_rgb(paper))
        accent = fit(max(aL, .60), aC, aH)
        accent_text = fit(solve_lightness(aC * .80, aH, surface, 4.6, True), aC * .80, aH)
        edge_top, edge_bot = "#ffffff", "#ffffff"
        rim_hi, rim_lo, bloom_a = .42, .10, .20
        grid, grid_a = "#ffffff", .035
    else:
        paper = fit(.945, .008, aH)
        well = fit(.995, .003, aH)
        raised = fit(.975, .005, aH)
        ink_hex = fit(.175, .007, aH)
        glass_a, glass_a2, veil = .42, .55, .48
        surface = composite((1, 1, 1), veil, hex_to_rgb(paper))
        accent = fit(solve_lightness(aC, aH, surface, 4.6, False), aC, aH)
        accent_text = accent
        edge_top, edge_bot = "#ffffff", ink_hex
        rim_hi, rim_lo, bloom_a = .95, .17, .16
        grid, grid_a = ink_hex, .045

    ink_rgb = hex_to_rgb(ink_hex)
    # Solved, not guessed: a new hue shifts these, and small labels are the
    # first thing to fail. 19px body only needs 4.5:1, the 13px labels the same.
    d2, d3, d4 = (.72, .58, .56) if dark else (.70, .62, .62)
    a2 = max(d2, solve_alpha(ink_hex, surface, 6.0))
    a3 = max(d3, solve_alpha(ink_hex, surface, 4.8))
    a4 = max(d4, solve_alpha(ink_hex, surface, 4.8))

    def rgba(a):
        r, g, b = (round(c * 255) for c in ink_rgb)
        return f"rgba({r},{g},{b},{a:.3f})"

    return dict(
        paper=paper, well=well, raised=raised,
        ink=ink_hex, ink2=rgba(a2), ink3=rgba(a3), ink4=rgba(a4),
        accent=accent, accent_text=accent_text,
        glass="#ffffff", glass_a=glass_a, glass_a2=glass_a2,
        edge_top=edge_top, edge_bot=edge_bot,
        rim_hi=rim_hi, rim_lo=rim_lo, bloom_a=bloom_a, grid=grid, grid_a=grid_a,
        on_lang=fit(.145, .007, aH),
        _surface=surface, _hue=aH, _chroma=aC,
    )


def build_lang_ramp(accent_hex, on_color, labelled=(0, 1, 2, 3)):
    """Eight steps fanned around the accent hue. Lightness carries the contrast,
    hue carries the separation, so the bar reads as one family not eight colours.

    Segments wide enough to hold a label are lifted until the label clears 4.6:1
    against them — otherwise a change of accent silently buries the text."""
    _, aC, aH = rgb_to_oklch(hex_to_rgb(accent_hex))
    aC = max(aC, 0.06)
    steps = [(.66, 0), (.82, 9), (.74, -8), (.58, 13),
             (.88, 4), (.70, -13), (.94, 8), (.48, -4)]
    on = hex_to_rgb(on_color)
    out = []
    for i, (L, dH) in enumerate(steps):
        H = (aH + dH) % 360
        if i in labelled:
            while L < .97 and contrast(hex_to_rgb(fit(L, aC * (0.62 + 0.55 * (1 - L)), H)),
                                       on) < 4.6:
                L += .01
        out.append(fit(L, aC * (0.62 + 0.55 * (1 - L)), H))
    return tuple(out)


DARK = build_theme(ACCENT, dark=True)
LIGHT = build_theme(ACCENT, dark=False)
LANG_RAMP = build_lang_ramp(ACCENT, DARK["on_lang"])
LANGS = [(n, p, LANG_RAMP[i]) for i, (n, p) in enumerate(LANG_SHARES)]

SANS = ('-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,'
        '"Helvetica Neue",Arial,sans-serif')
MONO = ('ui-monospace,"SF Mono",SFMono-Regular,"Cascadia Mono",Menlo,'
        'Consolas,monospace')


def superellipse(cx, cy, a, b, n=6.0, steps=224):
    """His shader's mask: |x|^n + |y|^n = 1. Squircle, not a rounded rect."""
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ct, st = math.cos(t), math.sin(t)
        x = cx + a * math.copysign(abs(ct) ** (2.0 / n), ct)
        y = cy + b * math.copysign(abs(st) ** (2.0 / n), st)
        pts.append((x, y))
    d = "M{:.2f} {:.2f}".format(*pts[0])
    d += "".join("L{:.2f} {:.2f}".format(x, y) for x, y in pts[1:])
    return d + "Z"


def about(cx, cy, s):
    return f"translate({cx:.2f} {cy:.2f}) scale({s}) translate({-cx:.2f} {-cy:.2f})"


def glass_defs(t, uid, cx, cy, a, b, rim=14):
    """Clip paths + filters for one glass plate."""
    outer = superellipse(cx, cy, a, b)
    inner = superellipse(cx, cy, a - rim, b - rim)
    return f"""
  <clipPath id="core{uid}"><path d="{outer}"/></clipPath>
  <clipPath id="rim{uid}" clip-rule="evenodd"><path clip-rule="evenodd" d="{outer} {inner}"/></clipPath>
  <filter id="frost{uid}" x="-25%" y="-25%" width="150%" height="150%">
    <feGaussianBlur stdDeviation="11"/>
  </filter>
  <filter id="warp{uid}" x="-25%" y="-25%" width="150%" height="150%">
    <feGaussianBlur stdDeviation="2.4"/>
    <feColorMatrix type="saturate" values="1.18"/>
  </filter>
  <linearGradient id="spec{uid}" x1="0" y1="0" x2="0.35" y2="1">
    <stop offset="0" stop-color="{t['edge_top']}" stop-opacity="{t['rim_hi']}"/>
    <stop offset=".45" stop-color="{t['edge_top']}" stop-opacity="{t['rim_lo']*.5:.3f}"/>
    <stop offset="1" stop-color="{t['edge_bot']}" stop-opacity="{t['rim_lo']}"/>
  </linearGradient>
  <linearGradient id="hilite{uid}" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{t['glass']}" stop-opacity="{t['rim_hi']*0.9:.3f}"/>
    <stop offset=".22" stop-color="{t['glass']}" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="sheen{uid}" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{t['glass']}" stop-opacity="{t['glass_a2']}"/>
    <stop offset=".55" stop-color="{t['glass']}" stop-opacity="{t['glass_a']*.5:.3f}"/>
    <stop offset="1" stop-color="{t['glass']}" stop-opacity="{t['glass_a']:.3f}"/>
  </linearGradient>"""


def glass_plate(t, uid, cx, cy, a, b, bg, rim=14, mag=1.055, bend=1.30):
    """The plate itself: magnified frosted core, compressed rim, specular edge.

    bg is the background markup, drawn twice — once bent gently through the
    body of the lens, once hard through the rim. That second pass is what
    stops this reading as a blurred rectangle.
    """
    outer = superellipse(cx, cy, a, b)
    inner_hi = superellipse(cx, cy, a - 2.5, b - 2.5)
    return f"""
  <g clip-path="url(#core{uid})">
    <g transform="{about(cx, cy, mag)}" filter="url(#frost{uid})">{bg}</g>
  </g>
  <g clip-path="url(#rim{uid})">
    <g transform="{about(cx, cy, bend)}" filter="url(#warp{uid})">{bg}</g>
  </g>
  <path d="{outer}" fill="url(#sheen{uid})"/>
  <path d="{inner_hi}" fill="none" stroke="url(#hilite{uid})" stroke-width="1.6"/>
  <path d="{outer}" fill="none" stroke="url(#spec{uid})" stroke-width="1.5"/>"""


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def chakra(t, cx, cy, r_in=62, r_out=168, spoke_deg=9.0):
    """Sudarshana chakra whose 24 spokes are the 24 hours of his commit log.

    Longest spoke = busiest hour. It is a wheel because of the name, and a
    histogram because the wheel had to mean something.
    """
    peak = max(HOURS)
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r_out+16}" fill="none" '
           f'stroke="{t["accent"]}" stroke-opacity=".28" stroke-width="1"/>',
           f'<circle cx="{cx}" cy="{cy}" r="{r_in-12}" fill="none" '
           f'stroke="{t["accent"]}" stroke-opacity=".22" stroke-width="1"/>']
    for h, n in enumerate(HOURS):
        mid = math.radians(-90 + h * 15.0)
        half = math.radians(spoke_deg / 2)
        length = r_in + (n / peak) * (r_out - r_in)
        a0, a1 = mid - half, mid + half
        pts = [(cx + r_in * math.cos(a0), cy + r_in * math.sin(a0)),
               (cx + length * math.cos(a0), cy + length * math.sin(a0)),
               (cx + length * math.cos(a1), cy + length * math.sin(a1)),
               (cx + r_in * math.cos(a1), cy + r_in * math.sin(a1))]
        d = "M{:.1f} {:.1f}L{:.1f} {:.1f}L{:.1f} {:.1f}L{:.1f} {:.1f}Z".format(
            *[v for p in pts for v in p])
        op = .30 + .62 * (n / peak)
        col = t["accent_text"] if n == peak else t["accent"]
        out.append(f'<path d="{d}" fill="{col}" fill-opacity="{op:.2f}"/>')
    for h, lab in ((0, "00"), (6, "06"), (12, "12"), (18, "18")):
        ang = math.radians(-90 + h * 15.0)
        lx, ly = cx + (r_out + 36) * math.cos(ang), cy + (r_out + 36) * math.sin(ang)
        out.append(f'<text x="{lx:.1f}" y="{ly+4:.1f}" font-family=\'{MONO}\' '
                   f'font-size="13" fill="{t["ink4"]}" text-anchor="middle" '
                   f'letter-spacing="1">{lab}</text>')
    return "".join(out)


def bg_field(t, w, h, blooms, grid=44, ribs=(), rings=()):
    """The thing the glass has to bend.

    Without hard edges behind it a lens renders as a blurred rectangle, so the
    field carries deliberate structure: a measuring grid, soft accent blooms,
    fat diagonal ribs, and superellipse rings that echo the plate's own shape.
    The ribs are the tell — you can see them compress as they cross the rim.
    """
    g = [f'<rect width="{w}" height="{h}" fill="{t["paper"]}"/>']
    for i, (bx, by, br) in enumerate(blooms):
        g.append(f'<circle cx="{bx}" cy="{by}" r="{br}" fill="url(#bloom{i})"/>')
    for x in range(0, w + 1, grid):
        g.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{h}" stroke="{t["grid"]}" '
                 f'stroke-opacity="{t["grid_a"]}" stroke-width="1"/>')
    for y in range(0, h + 1, grid):
        g.append(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" stroke="{t["grid"]}" '
                 f'stroke-opacity="{t["grid_a"]}" stroke-width="1"/>')
    struct = []
    for (x1, y1, x2, y2, wid, op, col) in ribs:
        struct.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{t[col]}" '
                      f'stroke-opacity="{op}" stroke-width="{wid}" stroke-linecap="round"/>')
    for (rx, ry, rr, op) in rings:
        struct.append(f'<circle cx="{rx}" cy="{ry}" r="{rr}" fill="none" '
                      f'stroke="{t["accent_text"]}" stroke-opacity="{op}" stroke-width="1.6"/>')
    g.extend(struct)
    return "".join(g)


def bloom_defs(t, blooms):
    s = []
    for i in range(len(blooms)):
        s.append(f'<radialGradient id="bloom{i}"><stop offset="0" '
                 f'stop-color="{t["accent"]}" stop-opacity="{t["bloom_a"]}"/>'
                 f'<stop offset="1" stop-color="{t["accent"]}" stop-opacity="0"/>'
                 f'</radialGradient>')
    return "".join(s)


def fade_defs(uid, w, h, fv, fh):
    """Mask that takes the field to TRANSPARENT at every edge.

    Fading to a matched colour would only work on one GitHub theme — dark-dimmed
    and high-contrast readers would still see a seam. Alpha blends against
    whatever canvas is actually behind it. Painted as a white field with
    black-to-clear gradients laid over each edge, so it stays a single mask:
    nested masks are the sort of construct renderers disagree about."""
    g = (f'<linearGradient id="fT{uid}" x1="0" y1="0" x2="0" y2="1">'
         f'<stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#000" stop-opacity="0"/>'
         f'</linearGradient>'
         f'<linearGradient id="fB{uid}" x1="0" y1="1" x2="0" y2="0">'
         f'<stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#000" stop-opacity="0"/>'
         f'</linearGradient>'
         f'<linearGradient id="fL{uid}" x1="0" y1="0" x2="1" y2="0">'
         f'<stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#000" stop-opacity="0"/>'
         f'</linearGradient>'
         f'<linearGradient id="fR{uid}" x1="1" y1="0" x2="0" y2="0">'
         f'<stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#000" stop-opacity="0"/>'
         f'</linearGradient>')
    return (g + f'<mask id="fade{uid}" maskUnits="userSpaceOnUse" x="0" y="0" '
            f'width="{w}" height="{h}">'
            f'<rect width="{w}" height="{h}" fill="#fff"/>'
            f'<rect width="{w}" height="{fv}" fill="url(#fT{uid})"/>'
            f'<rect y="{h - fv}" width="{w}" height="{fv}" fill="url(#fB{uid})"/>'
            f'<rect width="{fh}" height="{h}" fill="url(#fL{uid})"/>'
            f'<rect x="{w - fh}" width="{fh}" height="{h}" fill="url(#fR{uid})"/>'
            f'</mask>')


def head(w, h, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" role="img" aria-label="{esc(title)}">'
            f'<title>{esc(title)}</title>')


RIBS_R = ((700, 520, 1062, 6, 27, .10, "accent"),
          (862, 540, 1172, 58, 15, .07, "accent_text"))
RIBS_L = ((28, 358, 332, -10, 29, .10, "accent"),
          (142, 384, 424, 22, 15, .07, "accent_text"))
RIBS_BANNER = ((758, 402, 1092, -22, 25, .09, "accent"),
               (902, 392, 1182, 32, 14, .07, "accent_text"))


def build_banner(t):
    w, h = 1200, 380
    cx, cy, a, b = 600, 190, 560, 154
    blooms = [(210, 20, 400), (1010, 360, 390)]
    rings = [(985, 190, 104, .16), (985, 190, 150, .12), (985, 190, 196, .08)]
    bg = bg_field(t, w, h, blooms, ribs=RIBS_L + RIBS_BANNER, rings=rings)
    s = [head(w, h, "Krishna Paikine, kalki-kgp"),
         "<defs>", bloom_defs(t, blooms), glass_defs(t, "B", cx, cy, a, b, rim=16),
         fade_defs("B", w, h, cy - b, 0), "</defs>",
         f'<g mask="url(#fadeB)">{bg}</g>',
         glass_plate(t, "B", cx, cy, a, b, bg, rim=16, mag=1.05, bend=1.28)]
    L = 96
    s.append(
        f'<text x="{L}" y="112" font-family=\'{MONO}\' font-size="15" '
        f'letter-spacing="3.2" fill="{t["accent_text"]}">@kalki-kgp</text>'
        f'<text x="{L}" y="188" font-family=\'{SANS}\' font-size="64" font-weight="700" '
        f'letter-spacing="-2.4" fill="{t["ink"]}">Krishna Paikine</text>'
        f'<line x1="{L}" y1="218" x2="{L+300}" y2="218" stroke="{t["accent"]}" '
        f'stroke-opacity=".6" stroke-width="2"/>'
        f'<text x="{L}" y="256" font-family=\'{SANS}\' font-size="19" '
        f'fill="{t["ink2"]}">Data Management Engineer at Deloitte USI · IIT Kharagpur, EE ’26</text>'
        f'<text x="{L}" y="288" font-family=\'{SANS}\' font-size="19" '
        f'fill="{t["ink3"]}">I build the tools I got tired of doing by hand.</text>')
    R = 1108
    s.append(f'<line x1="930" y1="104" x2="930" y2="286" stroke="{t["ink"]}" '
             f'stroke-opacity=".14" stroke-width="1"/>')
    for i, (n, lab) in enumerate(((f"{LANG_REPO_COUNT}", "PUBLIC REPOS"),
                                  (f"{CONTRIB_YEAR:,}", "CONTRIBUTIONS · 1 YR"),
                                  (f"{ACTIVE_DAYS}", "DAYS WITH A COMMIT"))):
        y = 146 + i * 58
        s.append(
            f'<text x="{R}" y="{y}" font-family=\'{MONO}\' font-size="27" '
            f'font-weight="600" text-anchor="end" fill="{t["ink"]}" '
            f'style="font-variant-numeric:tabular-nums">{n}</text>'
            f'<text x="{R}" y="{y+19}" font-family=\'{MONO}\' font-size="11" '
            f'letter-spacing="1.3" text-anchor="end" fill="{t["ink4"]}">{lab}</text>')
    return "".join(s) + "</svg>"


def build_chakra_plate(t):
    w, h = 1200, 520
    cx, cy, a, b = 600, 260, 560, 224
    blooms = [(300, 250, 380), (1090, 480, 360)]
    bg = bg_field(t, w, h, blooms, ribs=RIBS_R)
    s = [head(w, h, "Commit clock: when the commits land"),
         "<defs>", bloom_defs(t, blooms), glass_defs(t, "C", cx, cy, a, b, rim=16),
         fade_defs("C", w, h, cy - b, 0), "</defs>",
         f'<g mask="url(#fadeC)">{bg}</g>',
         glass_plate(t, "C", cx, cy, a, b, bg, rim=16, mag=1.045, bend=1.24),
         chakra(t, 336, 260)]
    peak_h = HOURS.index(max(HOURS))
    s.append(
        f'<text x="336" y="256" font-family=\'{MONO}\' font-size="30" font-weight="600" '
        f'text-anchor="middle" fill="{t["ink"]}" style="font-variant-numeric:tabular-nums">'
        f'{peak_h:02d}:00</text>'
        f'<text x="336" y="278" font-family=\'{MONO}\' font-size="13" letter-spacing="1.6" '
        f'text-anchor="middle" fill="{t["ink4"]}">PEAK HOUR</text>')
    X = 660
    s.append(
        f'<text x="{X}" y="150" font-family=\'{MONO}\' font-size="13.5" letter-spacing="3" '
        f'fill="{t["accent_text"]}">COMMIT CLOCK</text>'
        f'<text x="{X}" y="196" font-family=\'{SANS}\' font-size="34" font-weight="700" '
        f'letter-spacing="-1" fill="{t["ink"]}">When the commits land</text>'
        f'<text x="{X}" y="228" font-family=\'{SANS}\' font-size="16" fill="{t["ink3"]}">'
        f'Twenty-four spokes, one per hour. Longest spoke wins.</text>')
    day = sum(HOURS[11:20])
    night = sum(HOURS[h] for h in (22, 23, 0, 1, 2, 3))
    quiet_h = HOURS.index(min(HOURS))
    rows = [("11:00 → 20:00", f"{100*day/HOURS_SAMPLE:.1f}%"),
            ("22:00 → 04:00", f"{100*night/HOURS_SAMPLE:.1f}%"),
            (f"busiest hour · {peak_h:02d}:00", f"{max(HOURS)}"),
            (f"quietest hour · {quiet_h:02d}:00", f"{min(HOURS)}")]
    for i, (k, v) in enumerate(rows):
        y = 280 + i * 34
        s.append(
            f'<line x1="{X}" y1="{y+8}" x2="1104" y2="{y+8}" stroke="{t["ink"]}" '
            f'stroke-opacity=".10" stroke-width="1"/>'
            f'<text x="{X}" y="{y}" font-family=\'{MONO}\' font-size="15.5" '
            f'fill="{t["ink2"]}">{k}</text>'
            f'<text x="1104" y="{y}" font-family=\'{MONO}\' font-size="15.5" font-weight="600" '
            f'text-anchor="end" fill="{t["ink"]}" '
            f'style="font-variant-numeric:tabular-nums">{v}</text>')
    s.append(
        f'<text x="{X}" y="442" font-family=\'{MONO}\' font-size="13" fill="{t["ink4"]}">'
        f'{COMMITS_INDEXED:,} commits indexed · last {HOURS_SAMPLE:,} charted · local time</text>')
    return "".join(s) + "</svg>"


def build_stack(t):
    w, h = 1200, 300
    cx, cy, a, b = 600, 150, 560, 124
    blooms = [(240, 270, 340), (1000, 0, 360)]
    bg = bg_field(t, w, h, blooms, ribs=((702, 302, 1004, -42, 23, .10, "accent"),
                                         (842, 312, 1124, -12, 14, .07, "accent_text"),
                                         (58, 292, 302, -32, 21, .09, "accent")))
    s = [head(w, h, f"Language mass across {LANG_REPO_COUNT} repositories"),
         "<defs>", bloom_defs(t, blooms), glass_defs(t, "S", cx, cy, a, b, rim=14),
         fade_defs("S", w, h, cy - b, 0),
         '<clipPath id="barclip"><rect x="80" y="108" width="1040" height="44" rx="9"/></clipPath>',
         "</defs>",
         f'<g mask="url(#fadeS)">{bg}</g>',
         glass_plate(t, "S", cx, cy, a, b, bg, rim=14, mag=1.04, bend=1.22)]
    s.append(
        f'<text x="80" y="72" font-family=\'{MONO}\' font-size="13.5" letter-spacing="3" '
        f'fill="{t["accent_text"]}">LANGUAGE MASS</text>'
        f'<text x="1120" y="72" font-family=\'{MONO}\' font-size="13" text-anchor="end" '
        f'fill="{t["ink4"]}" style="font-variant-numeric:tabular-nums">'
        f'{LANG_TOTAL_BYTES:,} bytes · {LANG_REPO_COUNT} repos · weighed, not counted</text>'
        f'<text x="80" y="242" font-family=\'{MONO}\' font-size="13" fill="{t["ink4"]}">'
        f'drawn from the API, not a card service · .github/scripts/build-assets.py</text>')
    x = 80.0
    seg = []
    for name, pct, col in LANGS:
        wseg = 1040 * pct / 100.0
        seg.append(f'<rect x="{x:.2f}" y="108" width="{wseg:.2f}" height="44" fill="{col}" '
                   f'fill-opacity=".93"/>')
        if wseg > 14 + len(f"{name} {pct:.1f}%") * 7.8 + 4:   # only where it fits
            seg.append(f'<text x="{x+14:.2f}" y="136" font-family=\'{MONO}\' font-size="13" '
                       f'font-weight="600" fill="{t["on_lang"]}">{name} {pct:.1f}%</text>')
        x += wseg
    s.append(f'<g clip-path="url(#barclip)">{"".join(seg)}</g>')
    lx = 80.0
    for name, pct, col in LANGS:
        label = f"{name} {pct:.1f}%"
        s.append(f'<rect x="{lx:.0f}" y="186" width="9" height="9" rx="2" fill="{col}"/>'
                 f'<text x="{lx+16:.0f}" y="195" font-family=\'{MONO}\' font-size="13.5" '
                 f'fill="{t["ink2"]}" style="font-variant-numeric:tabular-nums">{label}</text>')
        lx += 16 + len(label) * 8.15 + 14
    return "".join(s) + "</svg>"


TOKENS_TEMPLATE = """/* Hallmark · genre: atmospheric · macrostructure: Marquee Hero
 * theme: studied-DNA (source: droppy-code/website/assets/css/site.css, own work)
 *        re-hued from the profile picture: its dominant red carries 27%% of the image
 * accent %(accent)s = oklch(%(aL).1f%% %(aC).3f %(aH).1f), THE one variable
 * display: system sans 700 · body: system sans 400 · figures: system mono
 * axes: dark paper / geometric-sans display / warm accent
 * enrichment: Tier A hand-built SVG (superellipse lens, no raster, no library)
 * nav: none · footer: Ft2 inline single line; the medium is a README
 * deliberate deviation: atmospheric bans glassmorphism. Overridden at the author's
 * request; the glass here is refraction (magnified core, compressed rim), not a
 * blurred card.
 *
 * GENERATED by .github/scripts/build-assets.py. Do not hand-edit.
 * Re-theme everything:  python3 .github/scripts/build-assets.py "#4f9cff"
 */

:root {
  --color-paper:        %(d_paper)s;
  --color-paper-2:      %(d_well)s;
  --color-paper-3:      %(d_raised)s;

  --color-ink:          %(d_ink)s;
  --color-ink-2:        %(d_ink2)s;
  --color-ink-3:        %(d_ink3)s;
  --color-ink-4:        %(d_ink4)s;

  --color-accent:       %(d_accent)s;
  --color-accent-text:  %(d_accent_text)s;
  --color-accent-ink:   %(d_on_lang)s;   /* text that sits ON an accent fill */

  /* language ramp: fanned around the accent hue; every labelled step is
     solved to clear 4.6:1 against --color-accent-ink */
  --lang-1: %(r0)s;  --lang-2: %(r1)s;  --lang-3: %(r2)s;  --lang-4: %(r3)s;
  --lang-5: %(r4)s;  --lang-6: %(r5)s;  --lang-7: %(r6)s;  --lang-8: %(r7)s;

  /* glass: the lens, not a frosted card */
  --glass-fill:         rgba(255, 255, 255, .055);
  --glass-fill-strong:  rgba(255, 255, 255, .085);
  --glass-edge-top:     rgba(255, 255, 255, .42);
  --glass-edge-bottom:  rgba(255, 255, 255, .10);
  --glass-core-mag:     1.05;   /* background scale through the body of the lens */
  --glass-rim-bend:     1.28;   /* background scale through the rim, the bend */
  --glass-frost:        11px;   /* feGaussianBlur stdDeviation on the core */
  --glass-power:        6;      /* superellipse exponent: |x|^6 + |y|^6 = 1 */

  --font-display: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
                  "Helvetica Neue", Arial, sans-serif;
  --font-body:    var(--font-display);
  --font-mono:    ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Mono",
                  Menlo, Consolas, monospace;

  --text-display: 64px;
  --text-2xl:     34px;
  --text-xl:      27px;
  --text-lg:      19px;
  --text-base:    16px;
  --text-sm:      14px;
  --text-xs:      12px;
  --text-label:   13px;   /* floor: a 1200px plate scales to ~360px on a phone */

  --space-xs:   8px;
  --space-sm:  16px;
  --space-md:  24px;
  --space-lg:  40px;
  --space-xl:  64px;
  --space-2xl: 96px;

  --radius-sm:  8px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --radius-xl: 24px;

  --rule-hairline: %(d_ink4)s;
  --rule-accent:   %(d_accent)s;

  --ease-out:    cubic-bezier(.16, 1, .3, 1);
  --ease-in:     cubic-bezier(.4, 0, 1, 1);
  --ease-in-out: cubic-bezier(.4, 0, .2, 1);
  --dur-fast:  150ms;
  --dur-base:  300ms;
  --dur-slow:  600ms;
}

@media (prefers-color-scheme: light) {
  :root:not([data-theme="dark"]) {
    --color-paper:       %(l_paper)s;
    --color-paper-2:     %(l_well)s;
    --color-paper-3:     %(l_raised)s;
    --color-ink:         %(l_ink)s;
    --color-ink-2:       %(l_ink2)s;
    --color-ink-3:       %(l_ink3)s;
    --color-ink-4:       %(l_ink4)s;
    --color-accent:      %(l_accent)s;
    --color-accent-text: %(l_accent_text)s;
    --glass-fill:        rgba(255, 255, 255, .42);
    --glass-fill-strong: rgba(255, 255, 255, .55);
    --glass-edge-top:    rgba(255, 255, 255, .95);
    --glass-edge-bottom: %(l_ink4)s;
    --rule-hairline:     %(l_ink4)s;
  }
}

:root[data-theme="dark"] {
  --color-paper: %(d_paper)s; --color-paper-2: %(d_well)s; --color-paper-3: %(d_raised)s;
  --color-ink: %(d_ink)s; --color-ink-2: %(d_ink2)s; --color-ink-3: %(d_ink3)s;
  --color-ink-4: %(d_ink4)s; --color-accent: %(d_accent)s;
  --color-accent-text: %(d_accent_text)s;
}
"""


def write_tokens_css():
    """Keep the token file honest — it is derived from the same theme the plates
    are drawn from, so it can never drift into describing colours nothing uses."""
    L, C, H = rgb_to_oklch(hex_to_rgb(ACCENT))
    v = dict(accent=ACCENT, aL=L * 100, aC=C, aH=H)
    for pre, t in (("d_", DARK), ("l_", LIGHT)):
        for k in ("paper", "well", "raised", "ink", "ink2", "ink3", "ink4",
                  "accent", "accent_text", "on_lang"):
            v[pre + k] = t[k]
    for i, c in enumerate(LANG_RAMP):
        v[f"r{i}"] = c
    path = os.path.join(OUT, "tokens.css")
    with open(path, "w") as f:
        f.write(TOKENS_TEMPLATE % v)
    print("wrote", os.path.relpath(path), os.path.getsize(path), "bytes")


def main():
    global ACCENT, DARK, LIGHT, LANG_RAMP, LANGS
    if len(sys.argv) > 1:
        ACCENT = sys.argv[1] if sys.argv[1].startswith("#") else "#" + sys.argv[1]
        DARK = build_theme(ACCENT, dark=True)
        LIGHT = build_theme(ACCENT, dark=False)
        LANG_RAMP = build_lang_ramp(ACCENT, DARK["on_lang"])
        LANGS = [(n, p, LANG_RAMP[i]) for i, (n, p) in enumerate(LANG_SHARES)]

    L, C, H = rgb_to_oklch(hex_to_rgb(ACCENT))
    print(f"accent {ACCENT}  ->  oklch({L*100:.1f}% {C:.3f} {H:.1f})")
    for label, t in (("dark ", DARK), ("light", LIGHT)):
        print(f"  {label}  paper {t['paper']}  ink {t['ink']}  "
              f"accent {t['accent']}  accent-text {t['accent_text']}  "
              f"[{contrast(hex_to_rgb(t['accent_text']), t['_surface']):.2f}:1]")
    print("  ramp   " + " ".join(LANG_RAMP))
    print()
    os.makedirs(OUT, exist_ok=True)
    write_tokens_css()
    # GitHub's image proxy keeps serving an old SVG under a reused name, which
    # leaves the page half old, half new. Every file is named by its content
    # hash, so a changed plate is always a new URL.
    files = {}

    def emit(name, suffix, svg):
        h = hashlib.sha1(svg.encode()).hexdigest()[:8]
        fname = f"{name}-{suffix}.{h}.svg"
        with open(os.path.join(OUT, fname), "w") as f:
            f.write(svg)
        files[(name, suffix)] = fname
        print("wrote", fname, len(svg), "bytes")

    for suffix, t in (("dark", DARK), ("light", LIGHT)):
        for name, fn in (("banner", build_banner),
                         ("commit-clock", build_chakra_plate),
                         ("language-mass", build_stack)):
            emit(name, suffix, fn(t))
        for spec in PANELS:
            emit(f"panel-{spec['slug']}", suffix, build_panel(t, spec))
        for spec in CHIPS:
            emit(f"chip-{spec['slug']}", suffix, build_chip(t, spec))
        for spec in CARDS:
            emit(f"card-{spec['slug']}", suffix, build_card(t, spec))

    keep = set(files.values())
    for f in os.listdir(OUT):
        if f.endswith(".svg") and f not in keep:
            os.remove(os.path.join(OUT, f))
            print("removed", f)
    write_readme(files)


def picture(files, name, alt, width="100%"):
    d, l = files[(name, "dark")], files[(name, "light")]
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{d}">'
            f'<source media="(prefers-color-scheme: light)" srcset="assets/{l}">'
            f'<img src="assets/{l}" width="{width}" alt="{alt}"></picture>')


def write_readme(files):
    cards = {c["slug"]: c for c in CARDS}
    panels = {p["slug"]: p for p in PANELS}

    def card(slug, width):
        c = cards[slug]
        return f'<a href="{c["href"]}">{picture(files, "card-" + slug, c["alt"], width)}</a>'

    peak = HOURS.index(max(HOURS))
    day = 100 * sum(HOURS[11:20]) / HOURS_SAMPLE
    night = 100 * sum(HOURS[h] for h in (22, 23, 0, 1, 2, 3)) / HOURS_SAMPLE
    langs = ", ".join(f"{n} {p:.1f}%" for n, p in LANG_SHARES[:-1])
    langs += f", other {LANG_SHARES[-1][1]:.1f}%"
    out = [
        picture(files, "banner",
                f"Krishna Paikine, kalki-kgp. Data Management Engineer at Deloitte USI, IIT "
                f"Kharagpur EE 2026. {LANG_REPO_COUNT} public repos, {CONTRIB_YEAR:,} "
                f"contributions in a year, {ACTIVE_DAYS} days with a commit."),
        "".join(f'<a href="{c["href"]}">'
                f'{picture(files, "chip-" + c["slug"], c["alt"], "24.5%")}</a>' for c in CHIPS),
        picture(files, "panel-now", panels["now"]["alt"]),
        picture(files, "panel-shipping", "Shipping"),
    ]
    for row in README_CARDS:
        if len(row) == 1:
            out.append(card(row[0], "100%"))
        else:
            a, b = (cards[s] for s in row)
            # side by side only lines up if both plates are the same height
            assert card_metrics(a)["h"] == card_metrics(b)["h"], row
            out.append(card(row[0], "49%") + " " + card(row[1], "49%"))
    out += [
        picture(files, "commit-clock",
                f"Commit clock: 24 spokes, one per hour of the day, sized by how many commits "
                f"land in each. Peak hour {peak:02d}:00 with {max(HOURS)} of the last "
                f"{HOURS_SAMPLE:,} commits. {day:.1f} percent land between 11:00 and 20:00; "
                f"{night:.1f} percent between 22:00 and 04:00."),
        picture(files, "language-mass",
                f"Language mass across {LANG_REPO_COUNT} repositories, weighed in bytes rather "
                f"than counted in repos: {langs}, of {LANG_TOTAL_BYTES:,} bytes total."),
        picture(files, "panel-before", panels["before"]["alt"]),
    ]
    text = "\n\n".join(out) + "\n"
    for bad in ("—", "–"):
        assert bad not in text, f"dash in README: {bad}"
    with open(os.path.join(OUT, "..", "README.md"), "w") as f:
        f.write(text)
    print("wrote README.md")




# ---------------------------------------------------------------- project cards
# Marks are drawn, not borrowed: one stroke weight, one 22x22 box, each glyph
# saying something true about the repo. No icon library, no emoji.

def mark(t, kind, x, y, s=22):
    x, y = round(x), round(y)
    """22x22 glyph anchored at its top-left."""
    a, w = t["accent_text"], 1.8
    o = f'fill="none" stroke="{a}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"'
    if kind == "blade":          # a page with its corner cut away, and the offcut
        return (f'<path d="M{x+2} {y+4}h{s-12}l{5} {5}v{s-9}h-{s-7}z" {o}/>'
                f'<path d="M{x+s-9} {y+1}l{5} {5}h-{5}z" {o} stroke-opacity=".85"/>')
    if kind == "socket":         # a bubble with tool ports on its edge
        return (f'<path d="M{x+2} {y+4}h{s-9}v{s-11}h-{s-9}z" {o}/>'
                f'<path d="M{x+2} {y+13}l-{0} {5}l{5} -{5}" {o}/>'
                f'<path d="M{x+s-6} {y+6}h4M{x+s-6} {y+10}h4M{x+s-6} {y+14}h4" {o}/>')
    if kind == "prompt":         # a bubble holding a shell caret
        return (f'<path d="M{x+2} {y+3}h{s-4}v{s-9}h-{s-11}l-{5} {5}z" {o}/>'
                f'<path d="M{x+6} {y+7}l3 3l-3 3" {o}/><path d="M{x+12} {y+13}h5" {o}/>')
    if kind == "bridge":         # two devices, one arc between them
        return (f'<path d="M{x+1} {y+13}h6v7h-6z" {o}/><path d="M{x+s-7} {y+13}h6v7h-6z" {o}/>'
                f'<path d="M{x+4} {y+10}q{s/2-4} -{11} {s-8} 0" {o}/>')
    if kind == "finder":         # QR finder brackets
        return (f'<path d="M{x+1} {y+7}v-6h6M{x+s-1} {y+7}v-6h-6" {o}/>'
                f'<path d="M{x+1} {y+s-7}v6h6M{x+s-1} {y+s-7}v6h-6" {o}/>'
                f'<path d="M{x+8} {y+11}h6v-3" {o} stroke-opacity=".75"/>')
    if kind == "clip":           # a clipboard with a stack of lines on it
        return (f'<path d="M{x+3} {y+4}h{s-6}v{s-5}h-{s-6}z" {o}/>'
                f'<path d="M{x+8} {y+1}h{s-16}v5h-{s-16}z" {o}/>'
                f'<path d="M{x+7} {y+11}h{s-14}M{x+7} {y+15}h{s-17}" {o} stroke-opacity=".75"/>')
    if kind == "wave":           # spoken audio
        return "".join(
            f'<path d="M{x+2+i*4} {y+11-h2}v{h2*2}" {o}/>'
            for i, h2 in enumerate((3, 7, 10, 6, 4, 8)))
    if kind == "sketch":         # a box and a circle, joined by a drawn arrow
        return (f'<path d="M{x+1} {y+2}h8v7h-8z" {o}/>'
                f'<circle cx="{x+s-5}" cy="{y+s-5}" r="4" {o}/>'
                f'<path d="M{x+5} {y+10}q0 {s-12} {s-14} {s-15}" {o}/>'
                f'<path d="M{x+s-13} {y+s-8}l4 3l-4 3" {o} stroke-opacity=".85"/>')
    if kind == "outline":        # a page read as a numbered outline
        return (f'<path d="M{x+2} {y+2}h{s-4}v{s-4}h-{s-4}z" {o}/>'
                f'<path d="M{x+6} {y+7}h2M{x+6} {y+11}h2M{x+6} {y+15}h2" {o}/>'
                f'<path d="M{x+11} {y+7}h6M{x+11} {y+11}h4M{x+11} {y+15}h5" {o} '
                f'stroke-opacity=".75"/>')
    if kind == "bud":            # an earbud and the packets it talks in
        return (f'<path d="M{x+4} {y+3}a5 5 0 1 1 0 10v{s-14}" {o}/>'
                f'<path d="M{x+13} {y+6}q3 3 0 6M{x+16} {y+3}q6 6 0 12" {o} '
                f'stroke-opacity=".85"/>')
    if kind == "book":           # an open book
        return (f'<path d="M{x+11} {y+5}q-4 -3 -10 -2v{s-7}q6 -1 10 2z" {o}/>'
                f'<path d="M{x+11} {y+5}q4 -3 10 -2v{s-7}q-6 -1 -10 2z" {o}/>')
    if kind == "nodes":          # Macs on a network, one link carrying the model
        return (f'<circle cx="{x+4}" cy="{y+5}" r="3" {o}/>'
                f'<circle cx="{x+s-4}" cy="{y+5}" r="3" {o}/>'
                f'<circle cx="{x+s/2}" cy="{y+s-4}" r="3" {o}/>'
                f'<path d="M{x+7} {y+5}h{s-14}M{x+6} {y+8}l{s/2-7} {s-16}'
                f'M{x+s-6} {y+8}l-{s/2-7} {s-16}" {o} stroke-opacity=".8"/>')
    return ""


def card_metrics(spec):
    """Derive the plate height from what the card actually holds, so a one-line
    card is not padded out to a three-line card's box."""
    w = spec["w"]
    wide = w > 600
    pad = 44 if wide else 38
    name_size = 30 if wide else 22
    body_size = 15 if wide else 13.5
    mark_size = 26 if wide else 22
    top = 40 if wide else 36
    baseline = top + (14 if wide else 14)
    first = baseline + (38 if wide else 32)
    step = body_size + 7
    last = first + (len(spec["lines"]) - 1) * step
    rule_y = last + 20
    foot_y = rule_y + 22
    h = foot_y + pad + 6
    return dict(w=w, h=h, pad=pad, wide=wide, name_size=name_size, body_size=body_size,
                mark_size=mark_size, baseline=baseline, first=first, step=step,
                rule_y=rule_y, foot_y=foot_y)


def build_card(t, spec):
    """One project, one plate. `spec` carries only things I verified."""
    m = card_metrics(spec)
    w, h, pad = m["w"], m["h"], m["pad"]
    cx, cy = w / 2, h / 2
    a, b = cx - 26, cy - 22
    blooms = [(w * .12, h * 1.02, w * .52), (w * .95, -h * .12, w * .48)]
    ribs = ((w * .62, h * 1.5, w * 1.02, -h * .35, w * .045, .10, "accent"),
            (w * .80, h * 1.6, w * 1.12, -h * .10, w * .026, .07, "accent_text"))
    bg = bg_field(t, int(w), int(h), blooms, grid=38, ribs=ribs)
    uid = spec["uid"]
    s = [head(int(w), int(h), spec["alt"]),
         "<defs>", bloom_defs(t, blooms), glass_defs(t, uid, cx, cy, a, b, rim=12),
         fade_defs(uid, w, h, cy - b, cx - a), "</defs>",
         f'<g mask="url(#fade{uid})">{bg}</g>',
         glass_plate(t, uid, cx, cy, a, b, bg, rim=12, mag=1.04, bend=1.20)]

    ms, ns = m["mark_size"], m["name_size"]
    # centre the glyph on the name's cap height, not on its baseline
    s.append(mark(t, spec["mark"], pad, m["baseline"] - 0.355 * ns - ms / 2, ms))
    s.append(
        f'<text x="{pad + ms + 12}" y="{m["baseline"]}" font-family=\'{SANS}\' '
        f'font-size="{ns}" font-weight="700" letter-spacing="-.6" '
        f'fill="{t["ink"]}">{esc(spec["name"])}</text>')
    ly = m["first"]
    for line in spec["lines"]:
        s.append(f'<text x="{pad}" y="{ly:.1f}" font-family=\'{SANS}\' '
                 f'font-size="{m["body_size"]}" fill="{t["ink2"]}">{esc(line)}</text>')
        ly += m["step"]
    s.append(f'<line x1="{pad}" y1="{m["rule_y"]:.1f}" x2="{w - pad}" y2="{m["rule_y"]:.1f}" '
             f'stroke="{t["ink"]}" stroke-opacity=".12" stroke-width="1"/>')
    s.append(f'<text x="{pad}" y="{m["foot_y"]:.1f}" font-family=\'{MONO}\' font-size="12" '
             f'fill="{t["ink3"]}">{esc(spec["stack"])}</text>')
    s.append(f'<text x="{w - pad}" y="{m["foot_y"]:.1f}" font-family=\'{MONO}\' font-size="12" '
             f'letter-spacing="1.2" text-anchor="end" fill="{t["accent_text"]}">'
             f'{esc(spec["tag"])}</text>')
    return "".join(s) + "</svg>"


CARDS = [
    dict(slug="paperknife", href="https://github.com/kalki-kgp/PaperKnife",
         uid="P1", w=900, mark="blade", name="PaperKnife",
         lines=["Merge, split, compress, sign, encrypt and convert PDFs entirely in the browser.",
                "No file is ever uploaded, and it works with the network off. 81K page views in",
                "its best month, almost half of them from search, with no marketing."],
         stack="TypeScript · React · Vite · Cloudflare Workers", tag="LIVE · 16 ★",
         alt="PaperKnife: merge, split, compress, sign, encrypt and convert PDFs entirely in "
             "the browser. No file is ever uploaded and it works offline. 81K page views in its "
             "best month, almost half from search, with no marketing. TypeScript, React, Vite, "
             "Cloudflare Workers. Live, 16 stars."),
    dict(slug="canvas", href="https://github.com/kalki-kgp/canvas",
         uid="P2", w=440, mark="sketch", name="Canvas",
         lines=["Excalidraw as a native Mac app, with a",
                "Claude agent that reads your repo and",
                "draws its system design. 17 MCP tools."],
         stack="SwiftUI · TypeScript", tag="v0.4.0 · MACOS",
         alt="Canvas: Excalidraw as a native Mac app, with a Claude agent that reads your repo "
             "and draws its system design. 17 MCP tools. SwiftUI, TypeScript. Version 0.4.0 "
             "for macOS."),
    dict(slug="stash", href="https://github.com/kalki-kgp/stash",
         uid="P3", w=440, mark="clip", name="Stash",
         lines=["Clipboard history for macOS that stays",
                "small: 18 MB of memory on the same 1,000",
                "items where Maccy sat at 1 GB."],
         stack="Swift · AppKit · SQLite", tag="495 DOWNLOADS",
         alt="Stash: clipboard history for macOS that stays small. 18 MB of memory on the "
             "same 1,000 items where Maccy sat at 1 GB. Swift, AppKit, SQLite. 495 downloads."),
    dict(slug="search", href="https://github.com/kalki-kgp/Search",
         uid="P4", w=440, mark="outline", name="Search",
         lines=["A WebKit browser for macOS. I added the",
                "layer that lets agents read a page as a",
                "500-byte outline, and Brave's ad blocking."],
         stack="Swift · WebKit · Rust", tag="3 LANDED UPSTREAM",
         alt="Search: a WebKit browser for macOS. I added the layer that lets agents read a "
             "page as a 500-byte outline, and Brave's ad blocking. Swift, WebKit, Rust. Three "
             "changes landed upstream."),
    dict(slug="pier", href="https://github.com/kalki-kgp/pier",
         uid="P5", w=440, mark="nodes", name="Pier",
         lines=["A private, OpenAI-compatible LLM server",
                "on MLX for your Mac, and a map of every",
                "Mac on the network running it."],
         stack="Python · MLX · SwiftUI", tag="v0.2.0 · MACOS",
         alt="Pier: a private, OpenAI-compatible LLM server on MLX for your Mac, and a map of "
             "every Mac on the network running it. Python, MLX, SwiftUI. Version 0.2.0."),
]

# README order: one slug is a full-width row, two slugs sit side by side
README_CARDS = [("paperknife",), ("canvas", "stash"), ("search", "pier")]




# ---------------------------------------------------------------- prose panels
# GitHub allows no CSS, so nothing can sit behind markdown text. For the field to
# continue behind prose, the prose has to be drawn into the plate. Only sections
# with no links are done this way — anything clickable stays real markdown.

_NARROW = set("iljItf.,;:'\"!|()[]-·’ ")
_WIDE = set("mwMW@—")


def text_width(s, size, bold=False):
    """Estimate an advance width. Deliberately slightly generous — a wrap that
    breaks one word early is invisible; one that breaks late clips the plate."""
    u = 0.0
    for ch in s:
        if ch in _NARROW:
            u += .30
        elif ch in _WIDE:
            u += .92
        elif ch.isupper() or ch.isdigit():
            u += .63
        else:
            u += .515
    return u * size * (1.06 if bold else 1.0)


def wrap(text, size, limit, first_bold=""):
    """Greedy wrap. `first_bold` is measured at bold weight on the opening line."""
    words, lines, cur = text.split(), [], ""
    lead = text_width(first_bold, size, True) if first_bold else 0.0
    for w in words:
        trial = (cur + " " + w).strip()
        used = text_width(trial, size) + (lead if not lines else 0)
        if used > limit and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def build_panel(t, spec):
    """Field + type, no lens. The glass is reserved for the components."""
    w = 1200
    pad, measure = 4, 880
    h_size, b_size, lead = 35, 23, 34
    blooms = [(w * .18, 40, 520), (w * .92, spec.get("bloom_y", 420), 480)]
    ribs = ((690, 620, 1080, -90, 30, .09, "accent"),
            (858, 660, 1180, -40, 17, .07, "accent_text"),
            (-40, 470, 250, -80, 24, .08, "accent"))

    # lay the type out first so the plate is exactly as tall as it needs to be
    y, items = 74, []
    if spec["heading"]:
        items.append(("head", pad, y, spec["heading"], None))
        y += 22
        items.append(("rule", pad, y, None, None))
        y += 44
    else:
        y = 58
    for block in spec["blocks"]:
        if block[0] == "para":
            for i, line in enumerate(wrap(block[1], b_size, measure)):
                items.append(("line", pad, y, line, None))
                y += lead
            y += 16
        else:
            _, bold, rest = block
            lines = wrap(rest, b_size, measure, first_bold=bold)
            for i, line in enumerate(lines):
                items.append(("line", pad, y, line, bold if i == 0 else None))
                y += lead
            y += 12
    if not spec["blocks"]:
        y -= 44 - 18          # a heading-only panel needs no room for body copy
    h = int(y + 26)

    bg = bg_field(t, w, h, blooms, grid=44, ribs=ribs)
    uid = spec["uid"]
    s = [head(w, h, spec["alt"]),
         "<defs>", bloom_defs(t, blooms), fade_defs(uid, w, h, 34, 0), "</defs>",
         f'<g mask="url(#fade{uid})">{bg}</g>']
    for kind, x, yy, txt, bold in items:
        if kind == "head":
            s.append(f'<text x="{x}" y="{yy}" font-family=\'{SANS}\' font-size="{h_size}" '
                     f'font-weight="700" letter-spacing="-.8" fill="{t["ink"]}">{esc(txt)}</text>')
        elif kind == "rule":
            s.append(f'<line x1="{x}" y1="{yy}" x2="{w - pad}" y2="{yy}" stroke="{t["ink"]}" '
                     f'stroke-opacity=".14" stroke-width="1.4"/>')
        else:
            if bold:
                s.append(f'<text x="{x}" y="{yy}" font-family=\'{SANS}\' font-size="{b_size}" '
                         f'fill="{t["ink2"]}"><tspan font-weight="700" fill="{t["ink"]}">'
                         f'{esc(bold)}</tspan><tspan dx="6">{esc(txt)}</tspan></text>')
            else:
                s.append(f'<text x="{x}" y="{yy}" font-family=\'{SANS}\' font-size="{b_size}" '
                         f'fill="{t["ink2"]}">{esc(txt)}</text>')
    return "".join(s) + "</svg>"


PANELS = [
    dict(slug="shipping", uid="N0", heading="Shipping", bloom_y=180, blocks=[],
         alt="Shipping"),
    dict(slug="now", uid="N1", heading="Now", bloom_y=380, blocks=[
        ("para", "Data Management Engineer at Deloitte USI in Hyderabad, building an AI "
                 "document-processing platform. Electrical Engineering at IIT Kharagpur, 2026."),
        ("para", "Evenings go to native Mac apps, agents that work a real computer, and "
                 "always-on AI: models that keep learning after the training run stops, "
                 "which is the part I think everyone is skipping."),
        ("para", "Nothing here is a portfolio piece. Every one of these started as "
                 "something I got tired of doing by hand."),
    ], alt="Now. Data Management Engineer at Deloitte USI in Hyderabad, building an AI "
           "document-processing platform. Electrical Engineering at IIT Kharagpur, 2026. "
           "Evenings go to native Mac apps, agents that work a real computer, and always-on "
           "AI: models that keep learning after the training run stops, which is the part I "
           "think everyone is skipping. Nothing here is a portfolio piece. Every one of these "
           "started as something I got tired of doing by hand."),
    dict(slug="before", uid="N2", heading="Before", bloom_y=520, blocks=[
        ("row", "Neosophical Labs:",
        "founding software engineer. Built Ahoum's AI-companion backend and its LiveKit "
        "voice pipeline, and LLM payroll ingestion for a UK HRMS client."),
        ("row", "FruitBowl Digital Media:",
        "SWE intern. Voice agents on LiveKit, vLLM serving, RAG, Kubernetes."),
        ("row", "Pixel Chutney:",
        "AI engineer intern. Media research agents and Instagram marketing automation."),
        ("row", "Inter IIT Tech Meet 13.0:",
        "gold with the IIT Kharagpur team, on development for the FedEx problem statement."),
        ("para", "Swift, TypeScript, Kotlin and Python, in that order by weight. SwiftUI "
                 "and AppKit on the Mac, FastAPI or Next.js when there's a server, "
                 "Cloudflare Workers and Durable Objects for the rest. Postgres, Redis, "
                 "Docker, AWS."),
    ], alt="Before. Neosophical Labs: founding software engineer, built Ahoum's AI-companion "
           "backend and its LiveKit voice pipeline, and LLM payroll ingestion for a UK HRMS "
           "client. FruitBowl Digital Media: SWE intern, voice agents on LiveKit, vLLM "
           "serving, RAG, Kubernetes. Pixel Chutney: AI engineer intern, media research "
           "agents and Instagram marketing automation. Inter IIT Tech Meet 13.0: gold with "
           "the IIT Kharagpur team, on development for the FedEx problem statement. Swift, "
           "TypeScript, Kotlin and Python, in that order by weight. SwiftUI and AppKit on the "
           "Mac, FastAPI or Next.js when there's a server, Cloudflare Workers and Durable "
           "Objects for the rest. Postgres, Redis, Docker, AWS."),
]




# ---------------------------------------------------------------- link chips
# A line of prose can hold several links; an image can hold one. So each
# destination becomes its own small plate, wrapped in its own <a>. That is the
# only way to keep the field continuous across a row of links.

def build_chip(t, spec):
    w, h = 300, 76
    cx, cy, a, b = w / 2, h / 2, w / 2 - 16, h / 2 - 15
    blooms = [(w * .2, h * 1.3, 190), (w * .85, -18, 170)]
    bg = bg_field(t, w, h, blooms, grid=30,
                  ribs=((190, 150, 330, -40, 16, .10, "accent"),))
    uid = spec["uid"]
    s = [head(w, h, spec["alt"]),
         "<defs>", bloom_defs(t, blooms), glass_defs(t, uid, cx, cy, a, b, rim=9),
         fade_defs(uid, w, h, cy - b, cx - a), "</defs>",
         f'<g mask="url(#fade{uid})">{bg}</g>',
         glass_plate(t, uid, cx, cy, a, b, bg, rim=9, mag=1.035, bend=1.18)]
    s.append(f'<circle cx="42" cy="{cy}" r="4" fill="{t["accent"]}"/>')
    s.append(f'<text x="60" y="{cy + 7}" font-family=\'{MONO}\' font-size="19" '
             f'letter-spacing=".4" fill="{t["ink"]}">{esc(spec["label"])}</text>')
    return "".join(s) + "</svg>"


CHIPS = [
    dict(slug="paperknife-app", uid="H1", label="paperknife.app",
         href="https://paperknife.app", alt="paperknife.app, live site"),
    dict(slug="x", uid="H2", label="@kalki_kgp",
         href="https://x.com/kalki_kgp", alt="@kalki_kgp on X"),
    dict(slug="linkedin", uid="H3", label="LinkedIn",
         href="https://www.linkedin.com/in/krishnapaikine", alt="Krishna Paikine on LinkedIn"),
    dict(slug="instagram", uid="H4", label="Instagram",
         href="https://www.instagram.com/krishnabewildin/", alt="krishnabewildin on Instagram"),
]

if __name__ == "__main__":
    main()
