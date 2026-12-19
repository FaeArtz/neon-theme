"""Restyles the RONBM icons (MIT, gutlessCGH, see src/ronbm/LICENSE-RONBM):
the grey shapes get a sunset fill from blue violet through magenta to orange,
faint palm silhouettes inside, a dark contour and a hot pink rim around it.
The grey shades of an icon (Tux belly, Debian swirl) become light and dark
parts of the fill, so the details stay readable.
"""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

FILL = [(0.00, (92, 96, 232)), (0.38, (214, 72, 196)), (0.66, (255, 104, 150)), (1.00, (255, 186, 104))]
RIM = [(0.00, (255, 96, 196)), (1.00, (255, 170, 96))]
CONTOUR = (38, 12, 58)
PALM = (70, 24, 110)


def lerp(stops, t):
    t = max(0.0, min(1.0, t))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if t <= p1:
            k = (t - p0) / max(1e-6, p1 - p0)
            return tuple(int(a + (b - a) * k) for a, b in zip(c0, c1))
    return stops[-1][1]


def gradient(size, stops, top, bottom):
    """Vertical gradient that runs from row `top` to row `bottom`."""
    w, h = size
    col = Image.new("RGB", (1, h))
    span = max(1, bottom - top)
    for y in range(h):
        col.putpixel((0, y), lerp(stops, (y - top) / span))
    return col.resize((w, h))


def grow(mask, r):
    """Dilate an alpha mask by about r pixels, with soft edges."""
    if r <= 0:
        return mask
    b = mask.filter(ImageFilter.GaussianBlur(r / 2))
    return b.point(lambda v: min(255, v * 4))


def palm(d, x, y, h, lean, rnd):
    """One palm silhouette, base at (x, y), h tall."""
    pts = [(x + lean * h * (i / 20) ** 2, y - h * i / 20) for i in range(21)]
    for i in range(20):
        w = h * (0.045 - 0.025 * i / 20)
        d.line([pts[i], pts[i + 1]], fill=255, width=max(1, int(w)))
    tx, ty = pts[-1]
    for k in range(8):
        a = math.radians(-165 + k * 150 / 7 + rnd.uniform(-8, 8))
        L = h * rnd.uniform(0.34, 0.44)
        sag = L * rnd.uniform(0.35, 0.55)
        spine = [(tx + math.cos(a) * L * t, ty + math.sin(a) * L * t * 0.7 + sag * t * t)
                 for t in (i / 16 for i in range(17))]
        up, dn = [], []
        for i in range(16):
            (px, py), (qx, qy) = spine[i], spine[i + 1]
            n = math.hypot(qx - px, qy - py) or 1
            nx, ny = -(qy - py) / n, (qx - px) / n
            w = math.sin(math.pi * min(1.0, (i / 16) * 1.1)) * h * 0.05
            up.append((px + nx * w, py + ny * w))
            dn.append((px - nx * w * 0.3, py - ny * w * 0.3))
        d.polygon(up + [spine[-1]] + dn[::-1], fill=255)


def palm_layer(size, box, seed):
    """Two or three palms standing on the bottom of the icon's bounding box."""
    s4 = (size[0] * 4, size[1] * 4)
    m = Image.new("L", s4, 0)
    d = ImageDraw.Draw(m)
    rnd = random.Random(seed)
    l, t, r, b = (v * 4 for v in box)
    bw, bh = r - l, b - t
    for fx, fh, lean in ((0.16, 0.95, 0.22), (0.80, 0.78, -0.18), (0.52, 0.55, 0.08)):
        palm(d, l + bw * fx, b + bh * 0.04, bh * fh, lean, rnd)
    return m.resize(size, Image.LANCZOS)


def outline(src, size):
    """Light version for the small tool icons: only the edges of the shape
    as a neon line, pink at the top running into orange, with a faint fill."""
    src = src.convert("RGBA")
    inner = int(size * 0.84)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(src.resize((inner, inner), Image.LANCZOS), ((size - inner) // 2, (size - inner) // 2))
    alpha = canvas.split()[3]
    # RONBM draws the symbol inside the tool icons as darker grey on a lighter
    # tile, not as holes. Only the light parts count as the shape here.
    # The cut sits halfway between the darkest and lightest grey of the opaque
    # part, so a one-grey icon keeps its whole shape.
    lum = canvas.convert("RGB").convert("L")
    solid = alpha.point(lambda v: 255 if v > 200 else 0)
    vals = [v for v, a in zip(lum.getdata(), solid.getdata()) if a]
    if vals:
        lo, hi = min(vals), max(vals)
        if hi - lo > 24:
            cut = (lo + hi) / 2
            light = lum.point(lambda v: 255 if v > cut else 0).filter(ImageFilter.MaxFilter(3))
            alpha = ImageChops.multiply(alpha, light)
    box = alpha.getbbox()
    if not box:
        return canvas
    # work at 4x so the line comes out smooth
    big = alpha.resize((size * 4, size * 4), Image.LANCZOS).point(lambda v: 255 if v > 110 else 0)
    w = max(5, (size * 4 // 16) | 1)
    edge = ImageChops.subtract(big, big.filter(ImageFilter.MinFilter(w)))
    edge = edge.filter(ImageFilter.GaussianBlur(1.2)).resize((size, size), Image.LANCZOS)
    edge = edge.point(lambda v: min(255, int(v * 1.6)))

    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # dark shadow behind the line so it holds up on bright parts of the picture
    shadow = Image.new("RGBA", (size, size), CONTOUR + (0,))
    shadow.putalpha(grow(ImageChops.lighter(edge, alpha), max(2, size // 24)).point(lambda v: int(v * 0.75)))
    out.alpha_composite(shadow)
    glow = Image.new("RGBA", (size, size), (255, 92, 176, 0))
    glow.putalpha(edge.filter(ImageFilter.GaussianBlur(size / 26)).point(lambda v: min(255, int(v * 1.4))))
    out.alpha_composite(glow)
    haze = gradient((size, size), FILL, box[1], box[3]).convert("RGBA")
    haze.putalpha(alpha.point(lambda v: int(v * 0.45)))
    out.alpha_composite(haze)
    line = gradient((size, size), RIM, box[1], box[3]).convert("RGBA")
    line.putalpha(edge)
    out.alpha_composite(line)
    core = Image.new("RGBA", (size, size), (255, 236, 248, 0))
    core.putalpha(edge.point(lambda v: max(0, v - 150) * 2))
    out.alpha_composite(core)
    return out


def restyle(src, size, palms=True, seed=0):
    """src: an RONBM icon (RGBA), returns the restyled icon at size x size."""
    src = src.convert("RGBA")
    # the outline needs some room, so the shape is drawn a little smaller
    inner = int(size * 0.9)
    shape = src.resize((inner, inner), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(shape, ((size - inner) // 2, (size - inner) // 2))
    alpha = canvas.split()[3]
    box = alpha.getbbox()
    if not box:
        return canvas

    # grey level of the original, stretched so its brightest part is 1
    lum = canvas.convert("RGB").convert("L")
    lo, hi = ImageChops.multiply(lum, alpha).getextrema()
    hi = max(hi, 1)
    shade = lum.point(lambda v: int(255 * (0.42 + 0.58 * min(1.0, v / hi))))

    fill = gradient((size, size), FILL, box[1], box[3])
    fill = ImageChops.multiply(fill, Image.merge("RGB", (shade, shade, shade)))
    fill = fill.convert("RGBA")
    if palms and (box[2] - box[0]) > size * 0.3:
        pm = palm_layer((size, size), box, seed)
        tint = Image.new("RGBA", (size, size), PALM + (0,))
        tint.putalpha(pm.point(lambda v: int(v * 0.42)))
        fill.alpha_composite(tint)
    fill.putalpha(alpha)

    r_dark = max(2, size // 44)
    r_rim = r_dark + max(2, size // 70)
    dark = grow(alpha, r_dark)
    rim = grow(alpha, r_rim)

    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow = Image.new("RGBA", (size, size), (255, 92, 176, 0))
    glow.putalpha(rim.filter(ImageFilter.GaussianBlur(size / 30)).point(lambda v: int(v * 0.6)))
    out.alpha_composite(glow)
    rimg = gradient((size, size), RIM, box[1], box[3]).convert("RGBA")
    rimg.putalpha(rim)
    out.alpha_composite(rimg)
    dk = Image.new("RGBA", (size, size), CONTOUR + (0,))
    dk.putalpha(dark)
    out.alpha_composite(dk)
    out.alpha_composite(fill)
    return out
