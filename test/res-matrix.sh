#!/usr/bin/env bash
# Generates the theme for a range of screens, boots each in QEMU with that
# exact mode and checks where rEFInd put the label and whether it came out
# light (the haze worked) or inverted.
#   test/res-matrix.sh OUTDIR [WxH ...]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$1"; shift
RES=("$@")
[[ ${#RES[@]} -eq 0 ]] && # 1366 is left out: QEMU VGA only does widths that divide by 8 and shows 1360 sheared
[[ ${#RES[@]} -eq 0 ]] && RES=(1024x768 1280x720 1280x800 1360x768 1440x900 1600x900 1680x1050
                               1920x1080 1920x1200 2560x1080 2560x1440 2560x1600 3440x1440 3840x2160)
mkdir -p "$OUT"
for r in "${RES[@]}"; do
    w=${r%x*}; h=${r#*x}
    python3 -I "$ROOT/src/gen.py" "$w" "$h" --hostname faearch --out "$OUT/$r" --no-plymouth >/dev/null
    for v in a:"" b:"down right"; do
        FORCE_RES="$w $h" MANUAL=1 VOL_LABEL=ESP "$ROOT/test/qemu-shot.sh" "$OUT/$r" "$OUT/$r-${v%%:*}.png" "$r" "${v#*:}" >/dev/null 2>&1
    done
    python3 -I "$ROOT/test/label-check.py" "$OUT/$r" "$OUT/$r-a.png" "$OUT/$r-b.png"
done
