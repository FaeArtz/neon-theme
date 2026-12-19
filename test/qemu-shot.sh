#!/usr/bin/env bash
# Boots rEFInd with the theme in QEMU/OVMF and saves a screenshot.
#   test/qemu-shot.sh <theme-dir> <out.png> [WxH] [extra keys before the shot]
set -euo pipefail
THEME="$1"; OUT="$2"; SIZE="${3:-2560x1440}"; KEYS="${4:-}"
T="$(mktemp -d)"; trap 'kill "$QPID" 2>/dev/null || true; rm -rf "$T"' EXIT
ESP="$T/esp"
mkdir -p "$ESP/EFI/BOOT/themes" "$ESP/EFI/Linux" "$ESP/EFI/Microsoft/Boot"
cp /usr/share/refind/refind_x64.efi "$ESP/EFI/BOOT/BOOTX64.EFI"
cp -r "$THEME" "$ESP/EFI/BOOT/themes/neon-theme"
# two fake loaders so there is something to pick
cp /usr/share/refind/tools_x64/gptsync_x64.efi "$ESP/EFI/Linux/arch-linux.efi"
cp /usr/share/refind/tools_x64/gptsync_x64.efi "$ESP/EFI/Microsoft/Boot/bootmgfw.efi"
if [[ -n "${MANUAL:-}" ]]; then
SCAN="scanfor manual
menuentry \"Arch Linux\" {
    loader /EFI/Linux/arch-linux.efi
    icon /EFI/BOOT/themes/neon-theme/icons/os_arch.png
}
menuentry \"Windows 11\" {
    loader /EFI/Microsoft/Boot/bootmgfw.efi
    icon /EFI/BOOT/themes/neon-theme/icons/os_win11.png
}"
else
SCAN="scanfor internal,external"
fi
cat > "$ESP/EFI/BOOT/refind.conf" <<CONF
timeout 0
$SCAN
dont_scan_dirs EFI/BOOT
showtools shutdown,reboot,firmware
include themes/neon-theme/theme.conf
${FORCE_RES:+resolution $FORCE_RES}
CONF
cp /usr/share/edk2/x64/OVMF_VARS.4m.fd "$T/vars.fd"
qemu-system-x86_64 -enable-kvm -m 512 -display none \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
  -drive if=pflash,format=raw,file="$T/vars.fd" \
  -drive if=ide,driver=vvfat,dir="$ESP",rw=on,label="${VOL_LABEL:-QEMU VVFAT}" \
  -vga none -device VGA,vgamem_mb=64,edid=on,xres="${SIZE%x*}",yres="${SIZE#*x}" \
  -monitor unix:"$T/mon",server,nowait &
QPID=$!
sleep 9
for k in $KEYS; do echo "sendkey $k" | socat - UNIX-CONNECT:"$T/mon" >/dev/null; sleep 0.6; done
echo "screendump $T/shot.ppm" | socat - UNIX-CONNECT:"$T/mon" >/dev/null
sleep 1
magick "$T/shot.ppm" "$OUT"
identify "$OUT"
