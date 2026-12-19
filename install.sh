#!/usr/bin/env bash
# Installs neon-theme.
#   sudo ./install.sh [refind|plymouth|all] [--wallpaper FILE] [--size WxH] [--hide-logo]
#                     [--uki-icon OS] [refind-dir]
#   refind (default) the boot menu, plymouth the splash after it, all both.
#
# The theme gets drawn fresh for your screen and hostname, so this needs
# python3 with pillow and a wallpaper (wallpaper.jpg in this folder, or --wallpaper).
#   --hide-logo     zoom in 10% so the bottom right corner of the picture falls off
#   --uki-icon OS   put the OS sun icon (e.g. arch) next to every UKI in EFI/Linux.
#                   rEFInd shows a Tux there otherwise, because of the folder name.
#                   An icon that is already there is kept as <name>.png.bak-neon-theme
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
NAME=neon-theme

PART=refind
case "${1:-}" in refind|plymouth|all) PART="$1"; shift ;; esac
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

if [[ -z "$SIZE" ]]; then
    # the native mode of every connected screen. rEFInd runs with "resolution
    # max", which on most firmware ends up as the biggest one, so take that.
    SCREENS=()
    for c in /sys/class/drm/card*-*; do
        if [[ "$(cat "$c/status" 2>/dev/null)" == connected ]]; then
            m="$(head -1 "$c/modes" 2>/dev/null)"
            [[ "$m" =~ ^[0-9]+x[0-9]+$ ]] && SCREENS+=("$m ${c##*/}")
        fi
    done
    best=0
    for s in "${SCREENS[@]}"; do
        m="${s%% *}"; a=$(( ${m%x*} * ${m#*x} ))
        if (( a > best )); then best=$a; SIZE="$m"; fi
    done
    if (( ${#SCREENS[@]} > 1 )); then
        echo "found ${#SCREENS[@]} screens: $(printf '%s, ' "${SCREENS[@]}" | sed 's/, $//')"
        echo "drawing for the biggest one, $SIZE. If rEFInd shows up on another one,"
        echo "run this again with --size WxH for that screen."
    fi
fi
if [[ -z "$SIZE" ]]; then
    SIZE=2560x1440
    echo "could not find the screen size, drawing for $SIZE (pass --size WxH to change)"
fi
if [[ ! "$SIZE" =~ ^[0-9]+x[0-9]+$ ]]; then
    echo "--size needs WIDTHxHEIGHT, like 1920x1080" >&2
    exit 1
fi
HOST="$(cat /etc/hostname 2>/dev/null || hostname)"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
WARGS=()
[[ -n "$WALL" ]] && WARGS=(--wallpaper "$WALL")
python3 -I "$SRC/src/gen.py" "${SIZE%x*}" "${SIZE#*x}" --hostname "$HOST" --out "$TMP/refind" \
    --plymouth "$TMP/plymouth" "${WARGS[@]}" "${HIDE[@]}" >/dev/null
echo "drew the theme for $SIZE, hostname $HOST"

if [[ -n "$UKI" && ! -f "$TMP/refind/icons/os_$UKI.png" ]]; then
    echo "no icon os_$UKI.png, have: $(cd "$TMP/refind/icons" && ls os_*.png | sed 's/os_//; s/\.png//' | xargs)" >&2
    exit 1
fi

install_refind() {
    if [[ -z "$REFIND" ]]; then
        for c in /boot/EFI/refind /boot/efi/EFI/refind /efi/EFI/refind; do
            if [[ -f "$c/refind.conf" ]]; then REFIND="$c"; break; fi
        done
    fi
    if [[ -z "$REFIND" || ! -f "$REFIND/refind.conf" ]]; then
        echo "could not find rEFInd, pass its directory: sudo ./install.sh /boot/EFI/refind" >&2
        exit 1
    fi

    sync
    cp "$REFIND/refind.conf" "$REFIND/refind.conf.bak-$NAME"
    echo "backup: $REFIND/refind.conf.bak-$NAME"

    DST="$REFIND/themes/$NAME"
    rm -rf "$DST"
    mkdir -p "$DST"
    cp -r "$TMP/refind/." "$DST/"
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
    # menuentry stanzas with a fixed icon from another theme keep showing that
    # one. Only point it out, refind.conf is yours.
    local fixed
    fixed="$(grep -nE "^\s*icon\s+\S*/themes/[^/]+/icons/os_[^/]+\.png" "$REFIND/refind.conf" \
             | grep -v "/themes/$NAME/" || true)"
    if [[ -n "$fixed" ]]; then
        echo "note: these menuentry icons still point to another theme:"
        echo "$fixed" | sed 's/^/  line /'
        echo "  change 'themes/<old>/icons/' to 'themes/$NAME/icons/' there to get the neon ones"
    fi
    sync
    echo "installed to $DST"
}

install_plymouth() {
    local DST=/usr/share/plymouth/themes/$NAME
    if [[ ! -d /usr/share/plymouth/themes ]]; then
        echo "plymouth doesn't seem to be installed (no /usr/share/plymouth/themes)" >&2
        exit 1
    fi
    local old
    old="$(plymouth-set-default-theme 2>/dev/null || true)"
    rm -rf "$DST"
    mkdir -p "$DST"
    cp "$TMP"/plymouth/* "$DST/"
    cp "$SRC/LICENSE" "$SRC/src/fonts/OFL-Audiowide.txt" "$DST/"
    if command -v plymouth-set-default-theme >/dev/null; then
        plymouth-set-default-theme "$NAME"
        echo "plymouth theme: $NAME (was: ${old:-none}, back with: sudo plymouth-set-default-theme $old)"
    else
        echo "set $DST/$NAME.plymouth as the default theme with your distro's tool" >&2
    fi
    echo "installed to $DST"
    echo "the splash lives in the initramfs: rebuild it so it shows up, on Arch: sudo mkinitcpio -P"
}

case "$PART" in
    refind)   install_refind ;;
    plymouth) install_plymouth ;;
    all)      install_refind; install_plymouth ;;
esac
