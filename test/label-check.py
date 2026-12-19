#!/usr/bin/env python3
"""Finds the label in rEFInd screenshots and compares it with where gen.py
put the dark haze. Prints one line per screen.
    python -I test/label-check.py THEMEDIR shot-a.png [shot-b.png ...]
"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import gen  # noqa: E402


def label_rows(path):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    light, dark = [], []
    for y in range(H // 2, int(H * 0.92)):
        nl = nd = 0
        for x in range(int(W * 0.3), int(W * 0.7), 2):
            r, g, b = px[x, y]
            if r > 235 and g > 222 and b > 232:
                nl += 1
            if r < 22 and g < 22 and b < 22:
                nd += 1
        if nl > 3:
            light.append(y)
        if nd > 3:
            dark.append(y)
    return W, H, light, dark


theme = sys.argv[1]
for shot in sys.argv[2:]:
    W, H, light, dark = label_rows(shot)
    gen.SCALE = min(W / gen.DESIGN_W, H / gen.DESIGN_H)
    big, small, font = gen.sizes()
    want = H // 2 + gen.label_dy(big, small, font)
    if light:
        got = (light[0] + light[-1]) / 2
        state = "ok" if abs(got - want) < max(20, gen.S(40)) else "OFF"
        print(f"{W}x{H} {os.path.basename(shot)}: label light at {got:.0f}, haze at {want}, "
              f"diff {got - want:+.0f} {state}")
    else:
        print(f"{W}x{H} {os.path.basename(shot)}: NO light label (dark rows: {dark[:1]}..{dark[-1:]}) haze at {want} BAD")
