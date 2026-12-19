#!/usr/bin/env python3
"""neon-theme: a retro neon rEFInd theme on top of a wallpaper of your choice.

The wallpaper is not part of the repo. Put it next to this folder as
wallpaper.jpg (or .png), or pass --wallpaper. Everything else is drawn here:
the neon sun OS icons, the glowing frame selector, the small tool icons,
the hint bar, the hostname and the Audiowide bitmap font.

Usage:
    python src/gen.py                         # 2560x1440, ./wallpaper.jpg
    python src/gen.py 1920 1080
    python src/gen.py --wallpaper ~/Pictures/x.jpg
    python src/gen.py --hide-logo             # zoom in a bit, cuts off the bottom right corner
    python src/gen.py --hostname mybox --out /some/dir
"""
import argparse
import os
import socket
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FONTS = os.path.join(ROOT, "src", "fonts")
AUDIOWIDE = os.path.join(FONTS, "Audiowide-Regular.ttf")
GLYPHS = os.path.join(FONTS, "neon-glyphs.ttf")
NAME = "neon-theme"

DESIGN_W, DESIGN_H = 2560, 1440
W, H, SCALE = DESIGN_W, DESIGN_H, 1.0
OUT = ""
# Where rEFInd puts the entry name, as px below the screen middle. rEFInd
# stacks big icon row, small icon row and the label from the middle down, so
# the spot follows the icon and font sizes. The numbers are fitted to QEMU
# screenshots from 1024x768 up to 4K (test/res-matrix.sh), off by a few px at most.
LABEL_FIT = (0.599, 1.153, 0.596, 31.94)   # * big, * small, * font height, + const
# rEFInd never draws small icons under 32 px, and below ~16 px the font is
# hard to read, so on small screens the sizes stop shrinking here
MIN_BIG, MIN_SMALL, MIN_FONT = 112, 40, 16


def sizes():
    big = max(S(224), MIN_BIG)
    small = max(S(72), MIN_SMALL)
    font = max(S(28), MIN_FONT)
    return big, small, font


def font_height(size):
    asc, desc = audiowide(size).getmetrics()
    return asc + desc + 2 * max(1, round(size / 7))


def label_dy(big, small, font):
    a, b, c, d = LABEL_FIT
    return int(a * big + b * small + c * font_height(font) + d)

# colours, picked from the sunset
PINK = (255, 92, 176)
VIOLET = (170, 110, 255)
PEACH = (255, 196, 120)
CORE = (255, 240, 250)
NIGHT = (28, 14, 48)


def S(px):
    return max(1, int(px * SCALE + 0.5))


def audiowide(size):
    return ImageFont.truetype(AUDIOWIDE, size)


# ------------------------------------------------------------------ helpers
def glow(mask, color, radius, strength=1.0):
    """Blurred, coloured copy of an alpha mask."""
    a = mask.filter(ImageFilter.GaussianBlur(radius))
    if strength != 1.0:
        a = a.point(lambda v: min(255, int(v * strength)))
    out = Image.new("RGBA", mask.size, color + (0,))
    out.putalpha(a)
    return out


def neon(mask, color, core=CORE, radius=None, core_shrink=True):
    """Neon tube look: wide soft glow, tighter glow, then a pale core line."""
    r = radius or max(2, mask.width // 40)
    img = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    img.alpha_composite(glow(mask, color, r * 2.2, 1.6))
    img.alpha_composite(glow(mask, color, r * 0.8, 1.8))
    solid = Image.new("RGBA", mask.size, color + (0,))
    solid.putalpha(mask)
    img.alpha_composite(solid)
    inner = mask.filter(ImageFilter.MinFilter(3)) if core_shrink else mask
    c = Image.new("RGBA", mask.size, core + (0,))
    c.putalpha(inner.point(lambda v: int(v * 0.85)))
    img.alpha_composite(c)
    return img


def vgradient(size, stops):
    """Vertical gradient through (pos, rgb) stops, pos 0..1."""
    w, h = size
    col = Image.new("RGB", (1, h))
    px = col.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                k = (t - p0) / max(1e-6, p1 - p0)
                px[0, y] = tuple(int(a + (b - a) * k) for a, b in zip(c0, c1))
                break
    return col.resize((w, h))


def text_mask(text, font, pad):
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = tmp.textbbox((0, 0), text, font=font)
    m = Image.new("L", (r - l + 2 * pad, b - t + 2 * pad), 0)
    ImageDraw.Draw(m).text((pad - l, pad - t), text, font=font, fill=255)
    return m


def glyph_mask(size, cp, frac):
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    f = ImageFont.truetype(GLYPHS, int(size * frac))
    ch = chr(cp)
    l, t, r, b = d.textbbox((0, 0), ch, font=f)
    d.text(((size - (r - l)) / 2 - l, (size - (b - t)) / 2 - t), ch, font=f, fill=255)
    return m


def neon_text(text, size, color, pad=None):
    pad = pad or max(6, size // 2)
    m = text_mask(text, audiowide(size), pad)
    return neon(m, color, radius=max(2, size // 9))


# ------------------------------------------------------------------ background
def load_wallpaper(path, hide_logo):
    src = Image.open(path).convert("RGB")
    iw, ih = src.size
    k = max(W / iw, H / ih)
    zoom = 1.10 if hide_logo else 1.0
    k *= zoom
    sw, sh = int(iw * k + 0.5), int(ih * k + 0.5)
    big = src.resize((sw, sh), Image.LANCZOS)
    if hide_logo:
        # keep the top left anchored-ish so the right and bottom edge fall off
        x = int((sw - W) * 0.15)
        y = int((sh - H) * 0.10)
    else:
        x, y = (sw - W) // 2, (sh - H) // 2
    return big.crop((x, y, x + W, y + H)).convert("RGBA")


def hint_bar():
    size = S(26)
    parts = (("\u2190\u2192", "choose"), ("enter", "boot"), ("f2", "options"), ("esc", "refresh"))
    imgs, x = [], 0
    gap = S(14)
    for i, (k, v) in enumerate(parts):
        kt = neon_text(k if i else "< >", size, PINK)
        vt = neon_text(v, size, VIOLET)
        imgs.append((kt, x))
        x += kt.width - S(6)
        imgs.append((vt, x))
        x += vt.width + gap
    h = max(im.height for im, _ in imgs)
    bar = Image.new("RGBA", (x, h), (0, 0, 0, 0))
    for im, ix in imgs:
        bar.alpha_composite(im, (ix, (h - im.height) // 2))
    return bar


def sun_mark(size):
    """Tiny striped sun for next to the hostname."""
    m = Image.new("L", (size * 4, size * 4), 0)
    d = ImageDraw.Draw(m)
    s = size * 4
    d.ellipse([0, 0, s - 1, s - 1], fill=255)
    for i, f in enumerate((0.56, 0.68, 0.79, 0.89)):
        hgt = s * (0.03 + 0.012 * i)
        d.rectangle([0, s * f, s, s * f + hgt], fill=0)
    m = m.resize((size, size), Image.LANCZOS)
    grad = vgradient((size, size), [(0, PEACH), (0.55, PINK), (1, VIOLET)]).convert("RGBA")
    grad.putalpha(m)
    pad = size // 2
    out = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    big = Image.new("L", out.size, 0)
    big.paste(m, (pad, pad))
    out.alpha_composite(glow(big, PINK, size / 6, 1.3))
    out.alpha_composite(grad, (pad, pad))
    return out


def make_background(wallpaper, hostname, hide_logo, label_y):
    img = load_wallpaper(wallpaper, hide_logo)

    # soft dusk at the top and bottom so the neon text reads on any part of the picture
    shade = Image.new("RGBA", (W, H), NIGHT + (0,))
    a = Image.new("L", (1, H))
    for y in range(H):
        t = y / H
        top = max(0.0, 1 - t / 0.16) ** 2 * 110
        bot = max(0.0, (t - 0.80) / 0.20) ** 1.6 * 150
        a.putpixel((0, y), int(max(top, bot)))
    shade.putalpha(a.resize((W, H)))
    img.alpha_composite(shade)

    # a soft dark haze where rEFInd writes the entry name. rEFInd inverts the
    # font when the spot behind the text is dark and leaves it as is when it is
    # bright; over the bright car hood that flipped our colours. The haze keeps
    # that spot dark everywhere, so the font always comes out the same way.
    hz_w, hz_h = int(W * 0.66), max(S(150), 110)
    hz = Image.new("L", (hz_w, hz_h), 0)
    ImageDraw.Draw(hz).ellipse([hz_w * 0.04, hz_h * 0.22, hz_w * 0.96, hz_h * 0.78], fill=185)
    hz = hz.filter(ImageFilter.GaussianBlur(S(26)))
    haze = Image.new("RGBA", (hz_w, hz_h), NIGHT + (0,))
    haze.putalpha(hz)
    img.alpha_composite(haze, ((W - hz_w) // 2, H // 2 + label_y - hz_h // 2))

    # faint scanlines, the CRT bit of the retro look
    lines = Image.new("L", (1, 4), 0)
    lines.putpixel((0, 3), 16)
    lines = lines.resize((1, 4)).resize((W, 4))
    tile = Image.new("L", (W, H), 0)
    for y in range(0, H, max(3, S(4))):
        tile.paste(lines.crop((0, 3, W, 4)), (0, y))
    sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sl.putalpha(tile)
    img.alpha_composite(sl)

    # hostname top left with the little sun
    m = S(80)
    sun = sun_mark(S(50))
    img.alpha_composite(sun, (m - sun.width // 4, m - sun.height // 4))
    name = neon_text(hostname.lower(), S(40), PINK)
    img.alpha_composite(name, (m + S(50) + S(18) - name.height // 4 + S(4),
                               m + S(25) - name.height // 2))

    # key hints bottom left
    bar = hint_bar()
    room = W - 2 * m
    if bar.width > room:
        k = room / bar.width
        bar = bar.resize((int(bar.width * k), max(1, int(bar.height * k))), Image.LANCZOS)
    img.alpha_composite(bar, (m - S(13), H - m - bar.height // 2))

    # rEFInd picks the font colour from how bright the top left pixel is,
    # pin it to something dark so the (pre-inverted) font always comes out right
    img.putpixel((0, 0), NIGHT + (255,))
    img.convert("RGB").save(os.path.join(OUT, "background.png"))
    print("background.png ok")


# ------------------------------------------------------------------ selection
def make_selection(size, radius, name, line):
    """Neon tube frame: a bright line that runs from pink at the top to violet
    at the bottom, a thin second tube inside it, glow around both and a light
    pink-violet shimmer behind the icon instead of dark glass."""
    s4 = size * 4
    inset = int(s4 * 0.10)

    def frame(off, width):
        m = Image.new("L", (s4, s4), 0)
        ImageDraw.Draw(m).rounded_rectangle([inset + off, inset + off, s4 - inset - off, s4 - inset - off],
                                            radius=max(4, radius * 4 - off), outline=255, width=width)
        return m.resize((size, size), Image.LANCZOS)

    outer = frame(0, line * 4)
    inner = frame(line * 4 + line * 6, max(4, line * 2))

    shim4 = Image.new("L", (s4, s4), 0)
    ImageDraw.Draw(shim4).rounded_rectangle([inset, inset, s4 - inset, s4 - inset], radius=radius * 4, fill=255)
    shim_mask = shim4.resize((size, size), Image.LANCZOS)
    shimmer = vgradient((size, size), [(0, (255, 120, 200)), (1, (150, 90, 255))]).convert("RGBA")
    fade = Image.linear_gradient("L").resize((size, size)).point(lambda v: 40 + v // 6)
    shimmer.putalpha(ImageChops.multiply(shim_mask, fade))

    tint = vgradient((size, size), [(0, PINK), (1, VIOLET)]).convert("RGBA")
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(shimmer)
    both = ImageChops.lighter(outer, inner)
    for r, k in ((line * 3.0, 1.3), (line * 1.1, 1.7)):
        g = tint.copy()
        g.putalpha(both.filter(ImageFilter.GaussianBlur(r)).point(lambda v, k=k: min(255, int(v * k))))
        out.alpha_composite(g)
    tube = tint.copy()
    tube.putalpha(outer)
    out.alpha_composite(tube)
    thin = tint.copy()
    thin.putalpha(inner.point(lambda v: int(v * 0.75)))
    out.alpha_composite(thin)
    core = Image.new("RGBA", (size, size), CORE + (0,))
    core.putalpha(outer.filter(ImageFilter.MinFilter(3)).point(lambda v: int(v * 0.8)))
    out.alpha_composite(core)
    out.save(os.path.join(OUT, name))


# ------------------------------------------------------------------ icons
OS_GLYPHS = {
    "alpine": 0xF300, "mac": 0xF179, "arch": 0xF303, "centos": 0xF304, "coreos": 0xF305,
    "debian": 0xF306, "devuan": 0xF307, "elementary": 0xF309, "fedora": 0xF30A,
    "freebsd": 0xF30C, "gentoo": 0xF30D, "linuxmint": 0xF30E, "mageia": 0xF310,
    "manjaro": 0xF312, "nixos": 0xF313, "opensuse": 0xF314, "raspberry-pi": 0xF315,
    "redhat": 0xF316, "slackware": 0xF318, "linux": 0xF31A, "ubuntu": 0xF31B,
    "almalinux": 0xF31D, "artix": 0xF31F, "deepin": 0xF321, "endeavouros": 0xF322,
    "guixsystem": 0xF325, "kali": 0xF327, "openbsd": 0xF328, "parrot": 0xF329,
    "popos": 0xF32A, "rocky": 0xF32B, "solus": 0xF32D, "void": 0xF32E, "zorin": 0xF32F,
    "win": 0xF17A, "win8": 0xF17A, "android": 0xF17B, "steamos": 0xF1B6, "chrome": 0xF268,
}
SMALL_GLYPHS = {
    "func_shutdown": 0xF0425, "func_reset": 0xF0709, "func_firmware": 0xF061A,
    "func_about": 0xF02FD, "func_exit": 0xF0206, "func_hidden": 0xF0209,
    "func_bootorder": 0xF04BA, "func_csr_rotate": 0xF0450, "func_install": 0xF01DA,
    "tool_shell": 0xF018D, "tool_memtest": 0xF035B, "tool_rescue": 0xF087E,
    "tool_apple_rescue": 0xF087E, "tool_windows_rescue": 0xF087E, "tool_part": 0xF02CA,
    "tool_gptsync": 0xF02CA, "tool_netboot": 0xF0317, "tool_mok_tool": 0xF0306,
    "tool_fwupdate": 0xF06B0,
}


def make_os_icon(size, cp, label=None):
    """A striped retro sun with the OS logo cut out of it."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d4 = size * 4
    disc = int(d4 * 0.72)
    m = Image.new("L", (d4, d4), 0)
    d = ImageDraw.Draw(m)
    o = (d4 - disc) // 2
    d.ellipse([o, o, o + disc, o + disc], fill=255)
    # the stripes get thicker towards the bottom
    for i, f in enumerate((0.60, 0.70, 0.79, 0.87, 0.94)):
        y = o + disc * f
        d.rectangle([0, y, d4, y + disc * (0.018 + 0.011 * i)], fill=0)
    m = m.resize((size, size), Image.LANCZOS)

    # the logo, punched out of the sun
    if cp is None:
        lg = text_mask("?", audiowide(int(size * 0.34)), 0)
        logo = Image.new("L", (size, size), 0)
        logo.paste(lg, ((size - lg.width) // 2, int(size * 0.31)))
    else:
        logo = glyph_mask(size, cp, 0.36)
        logo = ImageChops.offset(logo, 0, -int(size * 0.05))
    ring = logo.filter(ImageFilter.MaxFilter(max(3, (size // 40) | 1)))
    sun_alpha = ImageChops.subtract(m, ring)

    grad = vgradient((size, size), [(0.14, PEACH), (0.5, PINK), (0.86, VIOLET)]).convert("RGBA")
    grad.putalpha(sun_alpha)
    img.alpha_composite(glow(m, PINK, size / 22, 1.2))
    img.alpha_composite(grad)
    # the logo itself in deep night with a thin neon rim
    rim = ImageChops.subtract(ring, logo)
    rimg = Image.new("RGBA", (size, size), CORE + (0,))
    rimg.putalpha(ImageChops.multiply(rim, m))
    lgi = Image.new("RGBA", (size, size), NIGHT + (0,))
    lgi.putalpha(ImageChops.multiply(logo, m))
    img.alpha_composite(lgi)
    img.alpha_composite(rimg)
    if label:
        t = neon_text(label, int(size * 0.10), PEACH)
        img.alpha_composite(t, (int(size * 0.02), int(size * 0.02)))
    return img


def make_small_icon(size, cp):
    m = glyph_mask(size, cp, 0.56)
    return neon(m, PINK, radius=max(2, size // 26))


RONBM = os.path.join(ROOT, "src", "ronbm")


def make_ronbm_icons(out, big, small):
    """The RONBM icons restyled into the sunset look, see restyle.py."""
    import restyle
    for i, f in enumerate(sorted(os.listdir(RONBM))):
        if not f.endswith(".png"):
            continue
        src = Image.open(os.path.join(RONBM, f))
        if f.startswith("os_"):
            img = restyle.restyle(src, big, palms=True, seed=i)
        elif f.startswith("arrow_"):
            img = restyle.outline(src, S(64))
        else:
            img = restyle.outline(src, small)
        img.save(os.path.join(out, f))


def make_icons(big, small, style="ronbm"):
    out = os.path.join(OUT, "icons")
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):
        os.remove(os.path.join(out, old))
    if style == "ronbm":
        make_ronbm_icons(out, big, small)
        dot = Image.new("L", (S(36), S(36)), 0)
        ImageDraw.Draw(dot).ellipse([S(12), S(12), S(24), S(24)], fill=255)
        neon(dot, PINK).save(os.path.join(out, "mouse.png"))
        Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(os.path.join(out, "transparent.png"))
        print(f"icons ok, RONBM restyled ({len(os.listdir(out))} files)")
        return
    for name, cp in OS_GLYPHS.items():
        make_os_icon(big, cp).save(os.path.join(out, f"os_{name}.png"))
    make_os_icon(big, None).save(os.path.join(out, "os_unknown.png"))
    make_os_icon(big, OS_GLYPHS["arch"], "lts").save(os.path.join(out, "os_arch_lts.png"))
    for name, cp in SMALL_GLYPHS.items():
        make_small_icon(small, cp).save(os.path.join(out, f"{name}.png"))
    for name, cp in (("arrow_left", 0xF0141), ("arrow_right", 0xF0142)):
        make_small_icon(S(72), cp).save(os.path.join(out, f"{name}.png"))
    dot = Image.new("L", (S(36), S(36)), 0)
    ImageDraw.Draw(dot).ellipse([S(12), S(12), S(24), S(24)], fill=255)
    neon(dot, PINK).save(os.path.join(out, "mouse.png"))
    Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(os.path.join(out, "transparent.png"))
    print(f"icons ok ({len(os.listdir(out))} files)")


# ------------------------------------------------------------------ font
def make_font(size):
    """rEFInd bitmap font, 96 equal cells. White letters with a near black
    edge so they read on the bright sky as well as on the car. Both are
    neutral grey on purpose: if rEFInd ever inverts the font anyway (screen
    mode differs from the size the theme was drawn for, so the haze is not
    where the label lands) it becomes black on a white edge, which still
    reads, instead of turning green.

    rEFInd inverts the font on dark backgrounds (decided by the top left
    background pixel, which make_background pins to dark), so the colours
    are stored inverted and come out right on screen."""
    f = audiowide(size)
    chars = [chr(c) for c in range(32, 127)] + ["?"]
    cell = int(f.getlength("n") * 1.04)
    asc, desc = f.getmetrics()
    pad = max(1, round(size / 7))  # same as font_height()
    h = asc + desc + 2 * pad
    img = Image.new("RGBA", (cell * 96, h), (0, 0, 0, 0))
    for i, ch in enumerate(chars):
        g = Image.new("RGBA", (int(f.getlength(ch)) + 2 * pad, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((pad, pad), ch, font=f, fill=(255, 255, 255), stroke_width=max(1, S(2.5)),
                               stroke_fill=(14, 14, 14))
        if g.width > cell:
            g = g.resize((cell, h), Image.LANCZOS)
        img.alpha_composite(g, (i * cell + (cell - g.width) // 2, 0))
    r, g, b, a = img.split()
    img = Image.merge("RGBA", (*(ImageChops.invert(c) for c in (r, g, b)), a))
    out = os.path.join(OUT, "fonts")
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):
        os.remove(os.path.join(out, old))
    fname = f"audiowide-{size}.png"
    img.save(os.path.join(out, fname))
    print(f"fonts/{fname} ok (cell {cell}px)")
    return fname


def write_theme_conf(big, small, font_name):
    with open(os.path.join(OUT, "theme.conf"), "w") as fh:
        fh.write(f"""# {NAME}: retro neon rEFInd theme
# generated by src/gen.py, edits here get overwritten on the next run

icons_dir themes/{NAME}/icons

banner themes/{NAME}/background.png
banner_scale fillscreen

selection_big themes/{NAME}/selection_big.png
selection_small themes/{NAME}/selection_small.png

font themes/{NAME}/fonts/{font_name}

# key hints are painted into the background, drive badges are hidden
hideui hints,badges

big_icon_size {big}
small_icon_size {small}

# "max" lets the firmware pick its biggest mode, a fixed value can fail to boot
# on screens that don't have it. The background is made for {W}x{H}.
resolution max
""")
    print("theme.conf ok")


# ------------------------------------------------------------------ plymouth
PLY_SUN_Y = 0.42
PLY_BAR_Y = 0.63
PLY_LABEL_Y = 0.70


def big_sun(size):
    """The splash sun: striped disc with a sunset fill, and its glow apart
    so the script can let the glow pulse."""
    s4 = size * 4
    m = Image.new("L", (s4, s4), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([0, 0, s4 - 1, s4 - 1], fill=255)
    for i in range(6):
        y = s4 * (0.50 + i * 0.085)
        d.rectangle([0, y, s4, y + s4 * (0.012 + 0.008 * i)], fill=0)
    m = m.resize((size, size), Image.LANCZOS)
    disc = vgradient((size, size), [(0, PEACH), (0.5, PINK), (1, VIOLET)]).convert("RGBA")
    disc.putalpha(m)
    pad = int(size * 0.9)  # room for the wide glow, or its edge shows as a box
    full = (size + 2 * pad, size + 2 * pad)
    big = Image.new("L", full, 0)
    big.paste(m, (pad, pad))
    glow_img = Image.new("RGBA", full, (0, 0, 0, 0))
    glow_img.alpha_composite(glow(big, PINK, size / 9, 1.3))
    glow_img.alpha_composite(glow(big, VIOLET, size / 5, 1.0))
    sun = Image.new("RGBA", full, (0, 0, 0, 0))
    sun.alpha_composite(disc, (pad, pad))
    return sun, glow_img


def make_plymouth(wallpaper, hostname, hide_logo, out):
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):
        os.remove(os.path.join(out, old))

    # the wallpaper, darker, so the sun and the bar stand out
    bg = load_wallpaper(wallpaper, hide_logo)
    dim = Image.new("RGBA", (W, H), NIGHT + (150,))
    bg.alpha_composite(dim)
    bg.convert("RGB").save(os.path.join(out, "bg.png"))

    sun, sun_glow = big_sun(S(300))
    sun.save(os.path.join(out, "sun.png"))
    sun_glow.save(os.path.join(out, "sun-glow.png"))

    # progress bar: neon frame, the fill gets stretched by the script
    bw, bh = S(640), S(26)
    pad = S(18)
    m = Image.new("L", ((bw + 2 * pad) * 4, (bh + 2 * pad) * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle([pad * 4, pad * 4, (pad + bw) * 4, (pad + bh) * 4],
                                        radius=bh * 2, outline=255, width=S(3) * 4)
    m = m.resize((bw + 2 * pad, bh + 2 * pad), Image.LANCZOS)
    neon(m, PINK, radius=S(3)).save(os.path.join(out, "bar-frame.png"))
    fill_h = bh - S(12)
    fill = Image.new("RGBA", (S(640) - S(12), fill_h))
    row = vgradient((1, fill.width), [(0, PINK), (1, PEACH)]).rotate(90, expand=True).resize(fill.size)
    fill = row.convert("RGBA")
    rm = Image.new("L", (fill.width * 4, fill_h * 4), 0)
    ImageDraw.Draw(rm).rounded_rectangle([0, 0, fill.width * 4 - 1, fill_h * 4 - 1], radius=fill_h * 2, fill=255)
    fill.putalpha(rm.resize(fill.size, Image.LANCZOS))
    fill.save(os.path.join(out, "bar-fill.png"))

    neon_text(hostname.lower(), S(40), PINK).save(os.path.join(out, "label.png"))
    dot = Image.new("L", (S(40), S(40)), 0)
    ImageDraw.Draw(dot).ellipse([S(13), S(13), S(27), S(27)], fill=255)
    neon(dot, PINK).save(os.path.join(out, "dot.png"))

    write_plymouth_script(out, bw, pad)
    with open(os.path.join(out, f"{NAME}.plymouth"), "w") as fh:
        fh.write(f"""[Plymouth Theme]
Name={NAME}
Description=Neon sunset splash: a glowing striped sun and a neon progress bar
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/{NAME}
ScriptFile=/usr/share/plymouth/themes/{NAME}/{NAME}.script
""")
    print(f"plymouth ok ({out})")


def write_plymouth_script(out, bar_w, bar_pad):
    tx = [c / 255 for c in CORE]
    nt = [c / 255 for c in NIGHT]
    script = f"""// {NAME} plymouth theme, generated by src/gen.py
// boot: the sun glows and pulses, the neon bar fills up with the progress.
// shutdown/reboot: only the sun.

GEN_H = {H};
sw = Window.GetWidth();
sh = Window.GetHeight();
f = sh / GEN_H;

fun scaled(path) {{
    img = Image(path);
    return img.Scale(img.GetWidth() * f, img.GetHeight() * f);
}}

fun place(sprite, img, fx, fy) {{
    sprite.SetX(sw * fx - img.GetWidth() / 2);
    sprite.SetY(sh * fy - img.GetHeight() / 2);
}}

Window.SetBackgroundTopColor({nt[0]:.3f}, {nt[1]:.3f}, {nt[2]:.3f});
Window.SetBackgroundBottomColor({nt[0]:.3f}, {nt[1]:.3f}, {nt[2]:.3f});

// ---- wallpaper, scaled to cover the screen
bg_src = Image("bg.png");
k = sw / bg_src.GetWidth();
if (sh / bg_src.GetHeight() > k) k = sh / bg_src.GetHeight();
bg_img = bg_src.Scale(bg_src.GetWidth() * k, bg_src.GetHeight() * k);
bg = Sprite(bg_img);
bg.SetX((sw - bg_img.GetWidth()) / 2);
bg.SetY((sh - bg_img.GetHeight()) / 2);
bg.SetZ(-100);

// ---- sun and its pulsing glow
glow_img = scaled("sun-glow.png");
sun_glow = Sprite(glow_img);
place(sun_glow, glow_img, 0.5, {PLY_SUN_Y});
sun_glow.SetZ(5);
sun_img = scaled("sun.png");
sun = Sprite(sun_img);
place(sun, sun_img, 0.5, {PLY_SUN_Y});
sun.SetZ(10);

// ---- progress bar
frame_img = scaled("bar-frame.png");
frame = Sprite(frame_img);
place(frame, frame_img, 0.5, {PLY_BAR_Y});
frame.SetZ(10);
fill_src = Image("bar-fill.png");
fill_h = fill_src.GetHeight() * f;
fill_max = fill_src.GetWidth() * f;
fill = Sprite();
fill.SetZ(11);
fill_x = sw / 2 - fill_max / 2;
fill_y = sh * {PLY_BAR_Y} - fill_h / 2;

// ---- hostname
label_img = scaled("label.png");
label = Sprite(label_img);
place(label, label_img, 0.5, {PLY_LABEL_Y});
label.SetZ(10);

mode = Plymouth.GetMode();
booting = (mode == "boot" || mode == "resume");
if (!booting) {{
    frame.SetOpacity(0);
}}

target = 0;
shown = 0;
t = 0;

fun progress_cb(duration, progress) {{
    target = progress;
}}
Plymouth.SetBootProgressFunction(progress_cb);

fun refresh_cb() {{
    t++;
    // one slow pulse about every 3 seconds at 50 fps
    sun_glow.SetOpacity(0.55 + 0.45 * Math.Sin(t / 25));
    if (booting) {{
        shown = shown + (target - shown) * 0.05;
        len = fill_max * shown;
        if (len < fill_h) len = fill_h;
        fill.SetImage(fill_src.Scale(len, fill_h));
        fill.SetX(fill_x);
        fill.SetY(fill_y);
    }}
}}
Plymouth.SetRefreshFunction(refresh_cb);

// ---- password prompt (encrypted disks): neon dots as bullets
dot_img = scaled("dot.png");
prompt = Sprite();
prompt.SetZ(20);
nbullets = 0;

fun display_password_cb(text, bullets) {{
    pimg = Image.Text(text, {tx[0]:.3f}, {tx[1]:.3f}, {tx[2]:.3f});
    prompt.SetImage(pimg);
    place(prompt, pimg, 0.5, {PLY_LABEL_Y + 0.05});
    prompt.SetOpacity(1);
    step = dot_img.GetWidth() * 0.9;
    x0 = sw / 2 - bullets * step / 2;
    if (bullets > nbullets) nbullets = bullets;
    for (i = 0; i < nbullets; i++) {{
        if (!bullet[i]) {{
            bullet[i] = Sprite(dot_img);
            bullet[i].SetZ(20);
        }}
        bullet[i].SetX(x0 + i * step);
        bullet[i].SetY(sh * {PLY_LABEL_Y + 0.10} - dot_img.GetHeight() / 2);
        if (i < bullets) bullet[i].SetOpacity(1);
        else bullet[i].SetOpacity(0);
    }}
}}
Plymouth.SetDisplayPasswordFunction(display_password_cb);

fun display_normal_cb() {{
    prompt.SetOpacity(0);
    for (i = 0; i < nbullets; i++) bullet[i].SetOpacity(0);
}}
Plymouth.SetDisplayNormalFunction(display_normal_cb);

message = Sprite();
message.SetZ(20);
fun message_cb(text) {{
    mimg = Image.Text(text, {tx[0]:.3f}, {tx[1]:.3f}, {tx[2]:.3f});
    message.SetImage(mimg);
    place(message, mimg, 0.5, 0.93);
}}
Plymouth.SetMessageFunction(message_cb);
"""
    with open(os.path.join(out, f"{NAME}.script"), "w") as fh:
        fh.write(script)


def find_wallpaper(arg):
    if arg:
        p = os.path.expanduser(arg)
        if not os.path.isfile(p):
            raise SystemExit(f"wallpaper not found: {p}")
        return p
    for ext in ("jpg", "jpeg", "png", "webp"):
        p = os.path.join(ROOT, f"wallpaper.{ext}")
        if os.path.isfile(p):
            return p
    raise SystemExit("no wallpaper: put one at wallpaper.jpg in the repo or pass --wallpaper")


def main():
    global W, H, SCALE, OUT
    ap = argparse.ArgumentParser(description="Generate the neon-theme rEFInd theme.")
    ap.add_argument("width", nargs="?", type=int, default=DESIGN_W)
    ap.add_argument("height", nargs="?", type=int, default=None, help="default: 16:9 from the width")
    ap.add_argument("--wallpaper", default=None)
    ap.add_argument("--icons", choices=("ronbm", "sun"), default="ronbm",
                    help="ronbm: the RONBM icons in sunset colours (default), sun: striped suns")
    ap.add_argument("--hide-logo", action="store_true", help="zoom in 10%% so the bottom right corner falls off")
    ap.add_argument("--hostname", default=socket.gethostname())
    ap.add_argument("--out", default=None, help="default: build/<logo|nologo>")
    ap.add_argument("--plymouth", default=None, metavar="DIR",
                    help="also write the plymouth splash here (default: build/<logo|nologo>-plymouth)")
    ap.add_argument("--no-plymouth", action="store_true")
    args = ap.parse_args()

    W = args.width
    H = args.height or round(W * 9 / 16)
    SCALE = min(W / DESIGN_W, H / DESIGN_H)
    OUT = args.out or os.path.join(ROOT, "build", "nologo" if args.hide_logo else "logo")
    os.makedirs(OUT, exist_ok=True)
    wp = find_wallpaper(args.wallpaper)
    print(f"{NAME} @ {W}x{H}, host {args.hostname}, wallpaper {os.path.basename(wp)}"
          f"{', logo hidden' if args.hide_logo else ''}")

    big, small, font = sizes()
    make_background(wp, args.hostname, args.hide_logo, label_dy(big, small, font))
    make_selection(round(big * 288 / 224), round(big * 52 / 224), "selection_big.png", max(2, round(big * 5 / 224)))
    make_selection(round(small * 1.5), round(small * 26 / 72), "selection_small.png", max(2, round(small * 3 / 72)))
    print("selection_*.png ok")
    make_icons(big, small, args.icons)
    write_theme_conf(big, small, make_font(font))
    if not args.no_plymouth:
        make_plymouth(wp, args.hostname, args.hide_logo, args.plymouth or OUT.rstrip("/") + "-plymouth")


if __name__ == "__main__":
    sys.exit(main())
