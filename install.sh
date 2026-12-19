#!/usr/bin/env bash
# Installs neon-sunset into rEFInd.
#   sudo ./install.sh [--wallpaper FILE] [--size WxH] [--hide-logo] [--uki-icon OS] [refind-dir]
#
# The theme gets drawn fresh for your screen and hostname, so this needs
# python3 with pillow and a wallpaper (wallpaper.jpg in this folder, or --wallpaper).
#   --hide-logo     zoom in 10% so the bottom right corner of the picture falls off
#   --uki-icon OS   put the OS sun icon (e.g. arch) next to every UKI in EFI/Linux.
#                   rEFInd shows a Tux there otherwise, because of the folder name.
#                   An icon that is already there is kept as <name>.png.bak-neon-sunset
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
NAME=neon-sunset

SIZE=""; REFIND=""; WALL=""; HIDE=(); UKI=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --size|--wallpaper|--uki-icon)
            if [[ $# -lt 2 || "$2" == -* ]]; then echo "$1 needs a value" >&2; exit 1; fi
            case "$1" in --size) SIZE="$2";; --wallpaper) WALL="$2";; --uki-icon) UKI="$2";; esac
            shift 2 ;;
        --hide-logo) HIDE=(--hide-logo); shift ;;
        -*) echo "unknown option '$1'" >&2; exit 1 ;;
        *)  REFIND="$1"; shift ;;
    esac
done

if [[ -z "$REFIND" ]]; then
    for c in /boot/EFI/refind /boot/efi/EFI/refind /efi/EFI/refind; do
        if [[ -f "$c/refind.conf" ]]; then REFIND="$c"; break; fi
    done
fi
if [[ -z "$REFIND" || ! -f "$REFIND/refind.conf" ]]; then
    echo "could not find rEFInd, pass its directory: sudo ./install.sh /boot/EFI/refind" >&2
    exit 1
fi

if [[ -z "$SIZE" ]]; then
    for c in /sys/class/drm/card*-*; do
        if [[ "$(cat "$c/status" 2>/dev/null)" == connected ]]; then
            SIZE="$(head -1 "$c/modes" 2>/dev/null)"; [[ -n "$SIZE" ]] && break
        fi
    done
fi
SIZE="${SIZE:-2560x1440}"
HOST="$(cat /etc/hostname 2>/dev/null || hostname)"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
WARGS=()
[[ -n "$WALL" ]] && WARGS=(--wallpaper "$WALL")
python3 -I "$SRC/src/gen.py" "${SIZE%x*}" "${SIZE#*x}" --hostname "$HOST" --out "$TMP" \
    "${WARGS[@]}" "${HIDE[@]}" >/dev/null
echo "drew the theme for $SIZE, hostname $HOST"

if [[ -n "$UKI" && ! -f "$TMP/icons/os_$UKI.png" ]]; then
    echo "no icon os_$UKI.png, have: $(cd "$TMP/icons" && ls os_*.png | sed 's/os_//; s/\.png//' | xargs)" >&2
    exit 1
fi

sync
cp "$REFIND/refind.conf" "$REFIND/refind.conf.bak-$NAME"
echo "backup: $REFIND/refind.conf.bak-$NAME"

DST="$REFIND/themes/$NAME"
rm -rf "$DST"
mkdir -p "$DST"
cp -r "$TMP/." "$DST/"
cp "$SRC/LICENSE" "$SRC/src/ronbm/LICENSE-RONBM" "$SRC/src/fonts/OFL-Audiowide.txt" "$SRC/src/fonts/OFL-neon-glyphs.txt" "$DST/"

# only one theme can be active, comment out the other theme includes
sed -i -E "/themes\/$NAME\//! s|^(\s*include\s+themes/)|# \1|" "$REFIND/refind.conf"
if grep -qE "^\s*include\s+themes/$NAME/theme.conf" "$REFIND/refind.conf"; then
    echo "refind.conf already includes $NAME"
elif grep -qE "^\s*#\s*include\s+themes/$NAME/theme.conf" "$REFIND/refind.conf"; then
    sed -i -E "s|^\s*#\s*(include\s+themes/$NAME/theme.conf)|\1|" "$REFIND/refind.conf"
    echo "re-enabled the $NAME include in refind.conf"
else
    printf '\ninclude themes/%s/theme.conf\n' "$NAME" >> "$REFIND/refind.conf"
    echo "added 'include themes/$NAME/theme.conf' to refind.conf"
fi

if [[ -n "$UKI" ]]; then
    ESP="$(dirname "$(dirname "$REFIND")")"
    shopt -s nullglob
    for efi in "$ESP"/EFI/Linux/*.efi; do
        png="${efi%.efi}.png"
        if [[ -f "$png" && ! -f "$png.bak-$NAME" ]]; then cp "$png" "$png.bak-$NAME"; fi
        cp "$DST/icons/os_$UKI.png" "$png"
        echo "icon for $(basename "$efi"): os_$UKI"
    done
fi
sync
echo "installed to $DST"
