#!/usr/bin/env python3
"""neon-sunset: a retro neon rEFInd theme on top of a wallpaper of your choice.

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
NAME = "neon-sunset"

DESIGN_W, DESIGN_H = 2560, 1440
W, H, SCALE = DESIGN_W, DESIGN_H, 1.0
OUT = ""
# where rEFInd puts the entry name, measured in QEMU: px below the screen middle at 2560x1440
LABEL_DY = 285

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


def make_background(wallpaper, hostname, hide_logo):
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
    hz_w, hz_h = int(W * 0.66), S(150)
    hz = Image.new("L", (hz_w, hz_h), 0)
    ImageDraw.Draw(hz).ellipse([hz_w * 0.04, hz_h * 0.22, hz_w * 0.96, hz_h * 0.78], fill=185)
    hz = hz.filter(ImageFilter.GaussianBlur(S(26)))
    haze = Image.new("RGBA", (hz_w, hz_h), NIGHT + (0,))
    haze.putalpha(hz)
    img.alpha_composite(haze, ((W - hz_w) // 2, H // 2 + S(LABEL_DY) - hz_h // 2))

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
    m4 = Image.new("L", (size * 4, size * 4), 0)
    d = ImageDraw.Draw(m4)
    inset = int(size * 4 * 0.10)
    s4 = size * 4
    d.rounded_rectangle([inset, inset, s4 - inset, s4 - inset], radius=radius * 4, outline=255, width=line * 4)
    mask = m4.resize((size, size), Image.LANCZOS)

    # tinted glass inside so the icon pops off busy parts of the picture
    fill4 = Image.new("L", (s4, s4), 0)
    ImageDraw.Draw(fill4).rounded_rectangle([inset, inset, s4 - inset, s4 - inset], radius=radius * 4, fill=110)
    fill = Image.new("RGBA", (size, size), NIGHT + (0,))
    fill.putalpha(fill4.resize((size, size), Image.LANCZOS))

    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(fill)
    out.alpha_composite(neon(mask, PINK, radius=max(2, line)))
    # a violet haze that gets stronger towards the bottom edge
    g = glow(mask, VIOLET, line * 1.2, 1.0)
    vmask = Image.linear_gradient("L").resize((size, size))
    g.putalpha(ImageChops.multiply(g.split()[3], vmask))
    out.alpha_composite(g)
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
            img = restyle.restyle(src, S(64), palms=False)
        else:
            img = restyle.restyle(src, small, palms=False)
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
    """rEFInd bitmap font, 96 equal cells. Pale pink letters with a dark edge
    so they read on the bright sky as well as on the car.

    rEFInd inverts the font on dark backgrounds (decided by the top left
    background pixel, which make_background pins to dark), so the colours
    are stored inverted and come out right on screen."""
    f = audiowide(size)
    chars = [chr(c) for c in range(32, 127)] + ["?"]
    cell = int(f.getlength("n") * 1.04)
    asc, desc = f.getmetrics()
    pad = S(4)
    h = asc + desc + 2 * pad
    img = Image.new("RGBA", (cell * 96, h), (0, 0, 0, 0))
    for i, ch in enumerate(chars):
        g = Image.new("RGBA", (int(f.getlength(ch)) + 2 * pad, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((pad, pad), ch, font=f, fill=CORE, stroke_width=max(1, S(2.5)),
                               stroke_fill=NIGHT)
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
    ap = argparse.ArgumentParser(description="Generate the neon-sunset rEFInd theme.")
    ap.add_argument("width", nargs="?", type=int, default=DESIGN_W)
    ap.add_argument("height", nargs="?", type=int, default=None, help="default: 16:9 from the width")
    ap.add_argument("--wallpaper", default=None)
    ap.add_argument("--icons", choices=("ronbm", "sun"), default="ronbm",
                    help="ronbm: the RONBM icons in sunset colours (default), sun: striped suns")
    ap.add_argument("--hide-logo", action="store_true", help="zoom in 10%% so the bottom right corner falls off")
    ap.add_argument("--hostname", default=socket.gethostname())
    ap.add_argument("--out", default=None, help="default: build/<logo|nologo>")
    args = ap.parse_args()

    W = args.width
    H = args.height or round(W * 9 / 16)
    SCALE = min(W / DESIGN_W, H / DESIGN_H)
    OUT = args.out or os.path.join(ROOT, "build", "nologo" if args.hide_logo else "logo")
    os.makedirs(OUT, exist_ok=True)
    wp = find_wallpaper(args.wallpaper)
    print(f"{NAME} @ {W}x{H}, host {args.hostname}, wallpaper {os.path.basename(wp)}"
          f"{', logo hidden' if args.hide_logo else ''}")

    make_background(wp, args.hostname, args.hide_logo)
    big, small = S(224), S(72)
    make_selection(S(288), S(52), "selection_big.png", S(5))
    make_selection(S(108), S(26), "selection_small.png", S(3))
    print("selection_*.png ok")
    make_icons(big, small, args.icons)
    write_theme_conf(big, small, make_font(S(28)))


if __name__ == "__main__":
    sys.exit(main())
