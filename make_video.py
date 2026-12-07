#!/usr/bin/env python3
"""ASTRAL AGE — pilot for an 80s New Age space magic fantasy series.

A deterministic program that renders one vertical MP4 video (1080x1920,
about 60 seconds) entirely from its own procedural drawing: nebula skies,
chrome geometry, glowing sigils, synth-pad audio, and one original
character — a hooded traveller in a violet cloak with gold trim and amber
eyes — who opens the first shot and returns, recognisably the same, in
the last shot.

No borrowed footage, art, music, logos or characters: every pixel is
drawn here with PIL/numpy, every sound is synthesised here with numpy,
and ffmpeg only assembles the frames and muxes the audio.

Usage:  python3 make_video.py            (writes video.mp4, prints path)
        python3 make_video.py --stills   (also writes shot-0.png .. shot-7.png)
"""
import argparse
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
SHOT_LEN = 8.0          # seconds per shot
XFADE = 0.6             # crossfade seconds between shots
N_SHOTS = 8
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "video.mp4")

# ---------------------------------------------------------------- palettes
SKY_DEEP = (8, 4, 28)
NEBULA_A = (88, 20, 110)    # violet
NEBULA_B = (190, 40, 120)   # magenta
NEBULA_C = (20, 120, 140)   # teal
NEBULA_D = (255, 120, 80)   # ember orange
CHROME_TOP = (235, 240, 255)
CHROME_MID = (120, 130, 170)
CHROME_BOT = (30, 32, 60)
GOLD = (255, 205, 110)
CYAN = (90, 230, 255)
MAGENTA = (255, 80, 190)
CLOAK_TOP = (64, 22, 110)
CLOAK_BOT = (16, 4, 34)
EYE = (255, 180, 60)


def rng(seed):
    return np.random.default_rng(seed)


# ---------------------------------------------------------------- helpers
def vertical_gradient(size, stops):
    """stops: list of RGB colours, top -> bottom. Returns an RGB image."""
    w, h = size
    n = len(stops) - 1
    ys = np.linspace(0, 1, h)
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for ch in range(3):
        vals = np.array([s[ch] for s in stops], dtype=np.float64)
        pos = np.linspace(0, n, n + 1)
        arr[:, :, ch] = np.interp(ys * n, pos, vals)[:, None]
    return Image.fromarray(arr, "RGB")


def nebula_sky(seed, palette, clouds=3):
    """Smooth procedural nebula: low-res random fields, upscaled + blurred."""
    r = rng(seed)
    base = vertical_gradient((W, H), [SKY_DEEP, palette[0], SKY_DEEP])
    field = np.zeros((H, W), dtype=np.float64)
    for octave in range(clouds):
        small = r.random((H // (16 >> octave), W // (16 >> octave)))
        img = Image.fromarray((small * 255).astype(np.uint8)).resize(
            (W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(60 >> octave))
        field += np.asarray(img, dtype=np.float64) / 255.0 / (octave + 1)
    field /= field.max()
    # colourise: field 0 -> deep sky, 0.5 -> palette mid, 1 -> bright tint
    cols = np.array([SKY_DEEP, palette[0], palette[1], palette[2]], dtype=np.float64)
    pos = np.linspace(0, 1, len(cols))
    out = np.zeros((H, W, 3), dtype=np.float64)
    for ch in range(3):
        out[:, :, ch] = np.interp(field, pos, cols[:, ch])
    sky = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
    return ImageChops.screen(base, sky)


def add_stars(img, seed, count=420, max_r=2):
    r = rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(count):
        x = int(r.integers(0, W))
        y = int(r.integers(0, H * 3 // 4))
        rad = float(r.uniform(0.6, max_r))
        b = int(r.uniform(120, 255))
        warm = r.random() < 0.25
        col = (255, 220, 180, b) if warm else (220, 235, 255, b)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col)
        if rad > 1.5 and r.random() < 0.3:  # sparkle cross
            ln = rad * 4
            d.line([x - ln, y, x + ln, y], fill=col[:3] + (90,), width=1)
            d.line([x, y - ln, x, y + ln], fill=col[:3] + (90,), width=1)
    return img


def glow_paste(base, draw_fn, blur=18, strength=1.0):
    """Draw bright shapes on a black layer, blur, screen-composite."""
    layer = Image.new("RGB", base.size, (0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    if strength < 1.0:
        layer = Image.blend(Image.new("RGB", base.size, (0, 0, 0)), layer, strength)
    if base.mode == "RGBA":
        out = ImageChops.screen(base.convert("RGB"), layer)
        return out.convert("RGBA")
    return ImageChops.screen(base, layer)


def chrome_poly(img, pts, top=CHROME_TOP, mid=CHROME_MID, bot=CHROME_BOT,
                edge=(255, 255, 255)):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    grad = vertical_gradient(img.size, [top, mid, bot])
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.line(pts + [pts[0]], fill=edge, width=3, joint="curve")
    return img


def sigil(img, cx, cy, radius, colour, seed, ticks=24, inner=True):
    """Glowing rune ring: concentric circles, tick marks, arc glyphs."""
    r = rng(seed)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
              outline=colour, width=5)
    d.ellipse([cx - radius * 0.78, cy - radius * 0.78,
               cx + radius * 0.78, cy + radius * 0.78],
              outline=colour, width=3)
    for i in range(ticks):
        a = 2 * math.pi * i / ticks
        x0 = cx + math.cos(a) * radius * 0.86
        y0 = cy + math.sin(a) * radius * 0.86
        x1 = cx + math.cos(a) * radius * (0.98 if i % 3 == 0 else 0.92)
        y1 = cy + math.sin(a) * radius * (0.98 if i % 3 == 0 else 0.92)
        d.line([x0, y0, x1, y1], fill=colour, width=4 if i % 3 == 0 else 2)
    if inner:
        # rune glyphs: small triangles and bars around the inner ring
        for i in range(8):
            a = 2 * math.pi * i / 8 + 0.35
            gx = cx + math.cos(a) * radius * 0.55
            gy = cy + math.sin(a) * radius * 0.55
            s = radius * 0.09
            if i % 2 == 0:
                d.polygon([(gx, gy - s), (gx - s, gy + s), (gx + s, gy + s)],
                          outline=colour, width=3)
            else:
                d.line([gx - s, gy, gx + s, gy], fill=colour, width=3)
                d.line([gx, gy - s, gx, gy + s], fill=colour, width=3)
        d.ellipse([cx - radius * 0.12, cy - radius * 0.12,
                   cx + radius * 0.12, cy + radius * 0.12],
                  outline=colour, width=4)
    return img


def ringed_planet(img, cx, cy, radius, seed):
    """A banded gas giant with a tilted ring, drawn with soft gradients."""
    r = rng(seed)
    planet = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(planet)
    bands = [(235, 170, 120), (190, 110, 90), (240, 200, 150),
             (160, 90, 110), (220, 150, 130)]
    for i, col in enumerate(bands):
        y0 = cy - radius + i * 2 * radius / len(bands)
        y1 = cy - radius + (i + 1) * 2 * radius / len(bands)
        d.ellipse([cx - radius, y0, cx + radius, y1], fill=col + (255,))
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse([cx - radius, cy - radius,
                                  cx + radius, cy + radius], fill=255)
    planet.putalpha(ImageChops.multiply(planet.split()[3], mask))
    # soft shading: darken lower half
    shade = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shade).ellipse(
        [cx - radius, cy, cx + radius, cy + radius], fill=(10, 5, 30, 110))
    shade.putalpha(ImageChops.multiply(shade.split()[3], mask))
    img.alpha_composite(planet)
    img.alpha_composite(shade)
    # tilted ring
    ring = Image.new("RGBA", img.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    for k, (wdt, col) in enumerate([(26, (255, 220, 170, 200)),
                                    (14, (200, 170, 220, 160)),
                                    (8, (255, 240, 210, 220))]):
        rd.arc([cx - radius * 2.1, cy - radius * 0.55,
                cx + radius * 2.1, cy + radius * 0.55],
               start=195, end=345, fill=col, width=wdt)
        rd.arc([cx - radius * 2.1, cy - radius * 0.55,
                cx + radius * 2.1, cy + radius * 0.55],
               start=15, end=165, fill=col, width=wdt)
    img.alpha_composite(ring)
    return img


def traveller(img, cx, base_y, scale=1.0, arm="down", seed=7, glow=True):
    """The hooded traveller. Same design every time: violet cloak, gold
    trim, amber eyes, small gold chest sigil. `arm` is 'down' or 'raised'."""
    r = rng(seed)
    s = scale
    cloak_w = 150 * s
    cloak_h = 640 * s
    top_y = base_y - cloak_h
    # glow halo behind the figure
    if glow:
        img = glow_paste(img, lambda d: d.ellipse(
            [cx - 190 * s, top_y - 60 * s, cx + 190 * s, base_y + 40 * s],
            fill=(90, 40, 160)), blur=60)
    d = ImageDraw.Draw(img, "RGBA")
    # cloak: flared silhouette with a soft vertical gradient
    cloak = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cloak)
    pts = [(cx - 95 * s, top_y + 150 * s), (cx - 70 * s, top_y + 60 * s),
           (cx + 70 * s, top_y + 60 * s), (cx + 95 * s, top_y + 150 * s),
           (cx + cloak_w, base_y), (cx - cloak_w, base_y)]
    cd.polygon(pts, fill=CLOAK_TOP + (255,))
    grad = vertical_gradient(img.size, [CLOAK_TOP, (38, 12, 70), CLOAK_BOT])
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    cloak.paste(grad, (0, 0), mask)
    img.alpha_composite(cloak)
    d = ImageDraw.Draw(img, "RGBA")
    # gold trim along the cloak hem and front seam
    d.line([(cx - cloak_w, base_y), (cx + cloak_w, base_y)],
           fill=GOLD + (230,), width=int(6 * s))
    d.line([(cx, top_y + 170 * s), (cx, base_y - 8 * s)],
           fill=GOLD + (160,), width=int(3 * s))
    # hood: dark cowl over the head
    hood_cy = top_y + 55 * s
    d.ellipse([cx - 78 * s, hood_cy - 72 * s, cx + 78 * s, hood_cy + 78 * s],
              fill=(24, 8, 48, 255))
    d.ellipse([cx - 58 * s, hood_cy - 52 * s, cx + 58 * s, hood_cy + 58 * s],
              fill=(10, 3, 22, 255))
    # face shadow with two amber eyes (the traveller's signature)
    d.ellipse([cx - 44 * s, hood_cy - 30 * s, cx + 44 * s, hood_cy + 42 * s],
              fill=(4, 1, 10, 255))
    for ex in (-16 * s, 16 * s):
        d.ellipse([cx + ex - 7 * s, hood_cy - 2 * s,
                   cx + ex + 7 * s, hood_cy + 10 * s], fill=EYE + (255,))
    if glow:
        img = glow_paste(img, lambda dd: (
            dd.ellipse([cx - 26 * s, hood_cy - 10 * s,
                        cx - 6 * s, hood_cy + 18 * s], fill=(255, 170, 50)),
            dd.ellipse([cx + 6 * s, hood_cy - 10 * s,
                        cx + 26 * s, hood_cy + 18 * s], fill=(255, 170, 50))),
            blur=10)
    d = ImageDraw.Draw(img, "RGBA")
    # chest sigil: small gold ring with a dot
    sig_cy = top_y + 250 * s
    d.ellipse([cx - 26 * s, sig_cy - 26 * s, cx + 26 * s, sig_cy + 26 * s],
              outline=GOLD + (255,), width=int(4 * s))
    d.ellipse([cx - 6 * s, sig_cy - 6 * s, cx + 6 * s, sig_cy + 6 * s],
              fill=GOLD + (255,))
    # arm
    if arm == "raised":
        # right arm lifted toward the sky, sleeve + glowing hand
        d.polygon([(cx + 60 * s, top_y + 120 * s), (cx + 150 * s, top_y - 90 * s),
                   (cx + 185 * s, top_y - 60 * s), (cx + 95 * s, top_y + 170 * s)],
                  fill=CLOAK_TOP + (255,))
        hx, hy = cx + 168 * s, top_y - 95 * s
        d.ellipse([hx - 16 * s, hy - 16 * s, hx + 16 * s, hy + 16 * s],
                  fill=(255, 230, 180, 255))
        if glow:
            img = glow_paste(img, lambda dd: dd.ellipse(
                [hx - 70 * s, hy - 70 * s, hx + 70 * s, hy + 70 * s],
                fill=(140, 230, 255)), blur=25)
    else:
        # arms hidden in the cloak: two gold clasps at the chest
        for sx in (-1, 1):
            d.ellipse([cx + sx * 52 * s - 8 * s, sig_cy + 60 * s,
                       cx + sx * 52 * s + 8 * s, sig_cy + 76 * s],
                      fill=GOLD + (220,))
    return img


# ---------------------------------------------------------------- shots
def ridge(img, y_base=1620, colour=(24, 14, 44)):
    """A dark chrome ridge along the bottom of the frame."""
    d = ImageDraw.Draw(img, "RGBA")
    pts = [(0, y_base + 120), (0, H), (W, H), (W, y_base - 60),
           (820, y_base - 130), (560, y_base + 10), (300, y_base - 90),
           (120, y_base + 40)]
    d.polygon(pts, fill=colour + (255,))
    d.line(pts, fill=(150, 160, 220, 200), width=3, joint="curve")
    return img


def title_text(img, text, y, size=92):
    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", size)
    d = ImageDraw.Draw(img, "RGBA")
    # letterspaced, centred
    widths = [d.textlength(ch, font=font) for ch in text]
    gap = size * 0.28
    total = sum(widths) + gap * (len(text) - 1)
    x = (W - total) / 2
    img2 = glow_paste(img, lambda dd: dd.text(
        (x, y), text, font=font, fill=GOLD), blur=12)
    d = ImageDraw.Draw(img2, "RGBA")
    for ch, wch in zip(text, widths):
        d.text((x, y), ch, font=font, fill=(255, 235, 190, 255))
        x += wch + gap
    return img2


def shot_1():
    """Opening: the traveller on a chrome ridge under a ringed planet."""
    img = nebula_sky(101, [NEBULA_A, NEBULA_B, NEBULA_C]).convert("RGBA")
    img = ringed_planet(img, 780, 420, 210, seed=11)
    img = add_stars(img.convert("RGB"), 12).convert("RGBA")
    img = ridge(img)
    img = glow_paste(img, lambda d: d.ellipse(
        [330, 1470, 750, 1650], fill=(120, 60, 200)), blur=50)
    img = sigil(img, 540, 1560, 210, (150, 220, 255), seed=13)
    img = traveller(img, 540, 1620, scale=1.0, arm="down", seed=7)
    img = title_text(img, "ASTRAL AGE", 250)
    return img.convert("RGB")


def shot_2():
    """Close on the traveller: a raised hand ignites a sigil."""
    img = nebula_sky(202, [NEBULA_C, NEBULA_A, NEBULA_B]).convert("RGBA")
    img = add_stars(img.convert("RGB"), 22).convert("RGBA")
    img = glow_paste(img, lambda d: d.ellipse(
        [280, 500, 800, 1100], fill=(40, 140, 180)), blur=80)
    img = sigil(img, 760, 420, 260, CYAN, seed=23)
    img = sigil(img, 760, 420, 150, MAGENTA, seed=24, ticks=12)
    img = ridge(img, y_base=1780)
    img = traveller(img, 470, 1780, scale=1.35, arm="raised", seed=7)
    return img.convert("RGB")


def shot_3():
    """Chrome crystal spires under a magenta nebula."""
    img = nebula_sky(303, [NEBULA_B, NEBULA_D, NEBULA_A]).convert("RGBA")
    img = add_stars(img.convert("RGB"), 32).convert("RGBA")
    img = glow_paste(img, lambda d: d.ellipse(
        [200, 300, 880, 900], fill=(200, 60, 140)), blur=90)
    for pts, top in [([(180, 1920), (330, 900), (480, 1920)], CHROME_TOP),
                     ([(430, 1920), (620, 620), (810, 1920)], CHROME_TOP),
                     ([(700, 1920), (880, 1050), (1060, 1920)], CHROME_TOP)]:
        img = chrome_poly(img, pts)
    # floating chrome torus
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([380, 300, 700, 460], outline=(240, 245, 255, 255), width=26)
    d.ellipse([380, 300, 700, 460], outline=(120, 130, 170, 255), width=10)
    img = glow_paste(img, lambda dd: dd.ellipse(
        [400, 320, 680, 440], outline=(160, 200, 255)), blur=16)
    img = ridge(img, y_base=1850)
    return img.convert("RGB")


def shot_4():
    """The traveller walks through a glowing sigil gate."""
    img = nebula_sky(404, [NEBULA_A, NEBULA_C, NEBULA_B]).convert("RGBA")
    img = add_stars(img.convert("RGB"), 42).convert("RGBA")
    img = glow_paste(img, lambda d: d.ellipse(
        [240, 500, 840, 1300], fill=(90, 60, 200)), blur=70)
    img = sigil(img, 540, 900, 430, (170, 230, 255), seed=43, ticks=36)
    img = sigil(img, 540, 900, 300, GOLD, seed=44, ticks=16)
    # light pouring through the gate
    img = glow_paste(img, lambda d: d.polygon(
        [(440, 900), (640, 900), (760, 1920), (320, 1920)], fill=(200, 220, 255)),
        blur=40, strength=0.7)
    img = ridge(img, y_base=1760)
    img = traveller(img, 540, 1760, scale=0.95, arm="down", seed=7)
    return img.convert("RGB")


def shot_5():
    """Nebula close-up: swirling clouds around a chrome orb."""
    img = nebula_sky(505, [NEBULA_B, NEBULA_C, NEBULA_D], clouds=5).convert("RGBA")
    img = add_stars(img.convert("RGB"), 52, count=600).convert("RGBA")
    # chrome orb reflecting the nebula
    orb = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    od.ellipse([330, 700, 750, 1120], fill=(200, 90, 160, 255))
    grad = vertical_gradient(img.size, [(255, 180, 220), (90, 40, 140),
                                        (20, 120, 150)])
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse([330, 700, 750, 1120], fill=255)
    orb.paste(grad, (0, 0), mask)
    img.alpha_composite(orb)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([330, 700, 750, 1120], outline=(255, 255, 255, 230), width=4)
    d.arc([380, 750, 700, 1070], start=200, end=320,
          fill=(255, 255, 255, 220), width=10)
    img = glow_paste(img, lambda dd: dd.ellipse(
        [360, 730, 720, 1090], outline=(255, 150, 220)), blur=24)
    img = sigil(img, 540, 1560, 190, CYAN, seed=53, ticks=18)
    return img.convert("RGB")


def shot_6():
    """The traveller channels light to floating crystals."""
    img = nebula_sky(606, [NEBULA_C, NEBULA_B, NEBULA_A]).convert("RGBA")
    img = add_stars(img.convert("RGB"), 62).convert("RGBA")
    img = glow_paste(img, lambda d: d.ellipse(
        [200, 400, 880, 1000], fill=(60, 120, 200)), blur=80)
    for cx, cy, s in [(300, 620, 1.0), (780, 520, 1.2), (540, 380, 0.8)]:
        pts = [(cx - 70 * s, cy + 130 * s), (cx, cy - 150 * s),
               (cx + 70 * s, cy + 130 * s)]
        img = chrome_poly(img, pts)
        img = glow_paste(img, lambda dd, cx=cx, cy=cy, s=s: dd.ellipse(
            [cx - 60 * s, cy - 120 * s, cx + 60 * s, cy + 100 * s],
            outline=(150, 220, 255)), blur=14)
    # beams from the raised hand (traveller cx 470, scale 1.3: hand ~688, 824)
    img = glow_paste(img, lambda d: (
        d.line([688, 824, 300, 700], fill=(160, 230, 255), width=10),
        d.line([688, 824, 780, 600], fill=(160, 230, 255), width=10),
        d.line([688, 824, 540, 460], fill=(255, 180, 220), width=8)),
        blur=12)
    img = ridge(img, y_base=1780)
    img = traveller(img, 470, 1780, scale=1.3, arm="raised", seed=7)
    return img.convert("RGB")


def shot_7():
    """A chrome temple city under aurora bands."""
    img = nebula_sky(707, [NEBULA_A, NEBULA_C, NEBULA_D]).convert("RGBA")
    img = add_stars(img.convert("RGB"), 72).convert("RGBA")
    # aurora bands
    for y0, col in [(420, (60, 220, 180)), (560, (120, 90, 230)),
                    (700, (255, 90, 170))]:
        img = glow_paste(img, lambda dd, y0=y0, col=col: dd.polygon(
            [(0, y0), (300, y0 - 90), (700, y0 + 40), (1080, y0 - 60),
             (1080, y0 + 30), (0, y0 + 90)], fill=col), blur=45, strength=0.8)
    for x, top, wdt in [(80, 1150, 150), (260, 900, 180), (470, 1050, 160),
                        (660, 820, 200), (880, 1080, 160)]:
        img = chrome_poly(img, [(x, 1920), (x + wdt // 2, top),
                                (x + wdt, 1920)])
    img = sigil(img, 760, 620, 130, GOLD, seed=73, ticks=12)
    img = ridge(img, y_base=1820)
    img = traveller(img, 300, 1820, scale=0.8, arm="down", seed=7)
    return img.convert("RGB")


def shot_8():
    """Finale: the same ridge, the same traveller — now holding a star."""
    img = nebula_sky(101, [NEBULA_A, NEBULA_B, NEBULA_C]).convert("RGBA")
    img = ringed_planet(img, 780, 420, 210, seed=11)
    img = add_stars(img.convert("RGB"), 12).convert("RGBA")
    img = ridge(img)
    img = glow_paste(img, lambda d: d.ellipse(
        [330, 1470, 750, 1650], fill=(140, 70, 220)), blur=50)
    img = sigil(img, 540, 1560, 260, (170, 235, 255), seed=13, ticks=36)
    img = traveller(img, 540, 1620, scale=1.0, arm="raised", seed=7)
    # the star in the raised hand: bright eight-point spark
    hx, hy = 708, 875
    img = glow_paste(img, lambda d: (
        d.ellipse([hx - 55, hy - 55, hx + 55, hy + 55], fill=(255, 240, 200)),
        d.polygon([(hx, hy - 130), (hx + 18, hy - 18), (hx + 130, hy),
                   (hx + 18, hy + 18), (hx, hy + 130), (hx - 18, hy + 18),
                   (hx - 130, hy), (hx - 18, hy - 18)],
                  fill=(255, 250, 230))), blur=22)
    return img.convert("RGB")


SHOTS = [shot_1, shot_2, shot_3, shot_4, shot_5, shot_6, shot_7, shot_8]


# ---------------------------------------------------------------- audio
def synth_pad(path, duration=60.0, sr=44100):
    """Slow synth-pad chords + pentatonic sparkle plucks, all synthesised."""
    chords = [  # (seconds, [freqs]) — Am9, Fmaj7, Cmaj7, G6
        (0.0, [110.00, 130.81, 164.81, 246.94, 329.63]),
        (15.0, [87.31, 110.00, 130.81, 164.81, 220.00]),
        (30.0, [130.81, 164.81, 196.00, 246.94, 329.63]),
        (45.0, [98.00, 123.47, 146.83, 164.81, 246.94]),
    ]
    n = int(duration * sr)
    t = np.arange(n) / sr
    mix = np.zeros(n)
    for start, freqs in chords:
        seg = np.zeros(n)
        for f in freqs:
            for det in (-1.0, 0.0, 1.0):  # gentle chorus detune
                ff = f * (1 + det * 0.0015)
                seg += np.sin(2 * np.pi * ff * t)
                seg += 0.35 * np.sin(2 * np.pi * ff * 2 * t)  # octave shimmer
        seg /= (len(freqs) * 3)
        # slow attack / release envelope over the 15 s chord
        env = np.zeros(n)
        i0 = int(start * sr)
        i1 = min(n, int((start + 15.0) * sr))
        m = i1 - i0
        attack = np.minimum(1.0, np.arange(m) / (2.0 * sr))
        release = np.minimum(1.0, (m - np.arange(m)) / (2.0 * sr))
        env[i0:i1] = np.minimum(attack, release)
        # overlap into the next chord's attack: keep a soft tail
        mix += seg * env * 0.5
    # low drone
    mix += 0.18 * np.sin(2 * np.pi * 55.0 * t)
    # pentatonic sparkle plucks (deterministic)
    r = rng(99)
    penta = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    for _ in range(46):
        st = float(r.uniform(1.0, duration - 3.0))
        f = float(penta[int(r.integers(0, len(penta)))])
        i0 = int(st * sr)
        ln = int(1.8 * sr)
        i1 = min(n, i0 + ln)
        tt = np.arange(i1 - i0) / sr
        pluck = np.sin(2 * np.pi * f * tt) * np.exp(-3.0 * tt)
        pluck += 0.4 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-5.0 * tt)
        mix[i0:i1] += pluck * 0.16
    # stereo: slow LFO pan
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t)
    left = mix * (0.75 + 0.25 * lfo)
    right = mix * (1.0 - 0.25 * lfo)
    peak = max(np.abs(left).max(), np.abs(right).max(), 1e-9)
    left = (left / peak * 0.55 * 32767).astype(np.int16)
    right = (right / peak * 0.55 * 32767).astype(np.int16)
    stereo = np.empty((n, 2), dtype=np.int16)
    stereo[:, 0] = left
    stereo[:, 1] = right
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return path


# ---------------------------------------------------------------- assembly
def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def build(stills=False):
    tmp = os.path.join(HERE, ".build")
    os.makedirs(tmp, exist_ok=True)
    still_paths = []
    for i, fn in enumerate(SHOTS):
        p = os.path.join(tmp, f"shot-{i}.png")
        if not os.path.exists(p):
            fn().save(p)
        still_paths.append(p)
        print(f"shot {i + 1}/{N_SHOTS}: {p}", flush=True)
    if stills:
        for i, p in enumerate(still_paths):
            Image.open(p).save(os.path.join(HERE, f"shot-{i}.png"))

    # one zoompan clip per shot, then xfade them together
    seg_paths = []
    frames = int(SHOT_LEN * FPS)
    for i, p in enumerate(still_paths):
        seg = os.path.join(tmp, f"seg-{i}.mp4")
        if os.path.exists(seg):
            seg_paths.append(seg)
            continue
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", p,
             "-vf", f"zoompan=z='min(zoom+0.00045,1.09)':d={frames}:s=1080x1920:fps={FPS}",
             "-frames:v", str(frames), "-c:v", "libx264", "-pix_fmt", "yuv420p",
             seg])
        seg_paths.append(seg)
    # xfade chain
    inputs, filt = [], []
    for seg in seg_paths:
        inputs += ["-i", seg]
    filt.append("[0:v]format=yuv420p[v0]")
    cur = "v0"
    total = SHOT_LEN
    for k in range(1, N_SHOTS):
        off = k * SHOT_LEN - k * XFADE
        filt.append(f"[{cur}][{k}:v]xfade=transition=fade:duration={XFADE}:offset={off:.3f}[v{k}]")
        cur = f"v{k}"
        total = SHOT_LEN * (k + 1) - k * XFADE
    filt.append(f"[{cur}]format=yuv420p[vout]")
    video_only = os.path.join(tmp, "video-only.mp4")
    run(["ffmpeg", "-v", "error", "-y", *inputs,
         "-filter_complex", ";".join(filt), "-map", "[vout]",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-movflags", "+faststart", video_only])
    # audio
    wav = os.path.join(tmp, "pad.wav")
    synth_pad(wav, duration=total)
    run(["ffmpeg", "-v", "error", "-y", "-i", video_only, "-i", wav,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
         "-movflags", "+faststart", OUT])
    print(OUT)
    return OUT


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true")
    args = ap.parse_args()
    build(stills=args.stills)
