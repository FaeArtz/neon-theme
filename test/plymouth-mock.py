#!/usr/bin/env python3
"""Puts the plymouth images together the way neon-theme.script does,
for a quick look without booting.
    python -I test/plymouth-mock.py build/logo-plymouth out.png [progress 0..1] [--password N]
"""
import re
import sys

from PIL import Image, ImageDraw

d, out = sys.argv[1], sys.argv[2]
progress = float(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("-") else 0.6
bullets = int(sys.argv[sys.argv.index("--password") + 1]) if "--password" in sys.argv else 0
script = open(f"{d}/neon-theme.script").read()
num = lambda pat: float(re.search(pat, script).group(1))
sun_y = num(r'place\(sun, sun_img, 0.5, ([\d.]+)\)')
bar_y = num(r'place\(frame, frame_img, 0.5, ([\d.]+)\)')
label_y = num(r'place\(label, label_img, 0.5, ([\d.]+)\)')

img = Image.open(f"{d}/bg.png").convert("RGBA")
W, H = img.size


def put(name, fy, fx=0.5, im=None):
    im = im or Image.open(f"{d}/{name}").convert("RGBA")
    img.alpha_composite(im, (int(W * fx - im.width / 2), int(H * fy - im.height / 2)))


put("sun-glow.png", sun_y)
put("sun.png", sun_y)
put("bar-frame.png", bar_y)
fill = Image.open(f"{d}/bar-fill.png").convert("RGBA")
ln = max(fill.height, int(fill.width * progress))
f2 = fill.resize((ln, fill.height))
img.alpha_composite(f2, (int(W / 2 - fill.width / 2), int(H * bar_y - fill.height / 2)))
put("label.png", label_y)
if bullets:
    dot = Image.open(f"{d}/dot.png").convert("RGBA")
    step = int(dot.width * 0.9)
    x0 = W // 2 - bullets * step // 2
    ImageDraw.Draw(img).text((W // 2 - 60, int(H * (label_y + 0.05))), "Password:", fill=(255, 240, 250))
    for i in range(bullets):
        img.alpha_composite(dot, (x0 + i * step, int(H * (label_y + 0.10) - dot.height / 2)))
img.convert("RGB").save(out)
print(out)
