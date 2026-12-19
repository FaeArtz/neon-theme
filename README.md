# neon-sunset

A retro neon theme for rEFInd. Striped sunset suns as OS icons, a glowing
pink frame as the selector, neon key hints and your hostname, all drawn on top
of a wallpaper you pick.

The wallpaper is **not** in this repo. Bring your own: put it next to this
README as `wallpaper.jpg` (or `.png`), or pass `--wallpaper`. Warm sunset
pictures in pink and violet fit best.

Preview: `test/qemu-shot.sh build/logo shot.png` after `python src/gen.py`. There is no
screenshot in the repo since it would contain the wallpaper.

## Install

Needs python3 with pillow.

```sh
sudo ./install.sh                       # draws it for your screen + hostname
sudo ./install.sh --hide-logo           # zooms in 10%, the bottom right corner falls off
sudo ./install.sh --uki-icon arch       # sun icon next to your UKIs in EFI/Linux
sudo ./install.sh --wallpaper ~/Pictures/sunset.jpg --size 1920x1080
```

The installer makes a backup of `refind.conf` (`refind.conf.bak-neon-sunset`)
and comments out other theme includes, since only one theme can be active.

`--uki-icon` is there because rEFInd gives anything in `EFI/Linux` a Tux,
it goes by the folder name. An icon right next to the loader wins over that.
If one is already there it gets kept as `<name>.png.bak-neon-sunset`.

## Make it yourself

```sh
python src/gen.py                       # 2560x1440 into build/logo
python src/gen.py 1920 1080 --hide-logo # into build/nologo
test/qemu-shot.sh build/logo shot.png   # boots it in QEMU/OVMF and takes a screenshot
```

The test needs qemu, edk2-ovmf, refind, socat and imagemagick.
`FORCE_RES="1920 1080"` pins the mode, OVMF picks odd ones on its own.

## Notes

rEFInd inverts the font when the spot behind the label is dark and leaves it
when it is bright. On a busy picture that flips the colours between entries.
The background gets a soft dark haze right where the label goes, so it always
lands on dark. If you change icon sizes, `LABEL_DY` in `src/gen.py` has to
move with them.

## Credits

- [Audiowide](https://fonts.google.com/specimen/Audiowide) by Astigmatic, OFL-1.1
- OS and tool glyphs from JetBrains Mono Nerd Font, OFL-1.1
- Code under MIT
