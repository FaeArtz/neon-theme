# neon-sunset

A retro neon theme for rEFInd, made for the GTA VI sunset wallpaper.
OS icons in sunset colours with palms inside, a glowing pink frame as the
selector, neon key hints and your hostname on top.

![neon-sunset](docs/preview.jpg)

<p align="center"><img src="docs/preview.gif" width="720" alt="moving through the menu"></p>

## What's in it

- 60+ distro icons from [RONBM](https://github.com/gutlessCGH/RONBM), restyled: a fill from
  blue violet through magenta to orange, palm silhouettes inside, dark contour, pink rim
- `--icons sun` for the older look, striped retro suns with the logo cut out
- glowing pink frame as the selector, with a bit of tinted glass behind the icon
- neon tool icons (shut down, reboot, firmware, about...)
- your hostname top left, key hints bottom left
- OS and tool icons from [RONBM](https://github.com/gutlessCGH/RONBM) by gutlessCGH, MIT
  (`src/ronbm/LICENSE-RONBM`), recoloured and restyled by `src/restyle.py`
- [Audiowide](https://fonts.google.com/specimen/Audiowide) as the menu font
- drawn fresh for your screen size, works from 1024x768 up to 4K

![icons](docs/icons.png)

## Wallpaper

The wallpaper is **not** in this repo, it belongs to Rockstar. Grab the GTA VI
key art (the one with the car and the palms, it's on most wallpaper sites in 4K)
and put it next to this README as `wallpaper.jpg`. Any other sunset picture
works too, pink and violet ones fit best.

`--hide-logo` zooms in 10% so the corner with the logo falls off:

![without the logo](docs/preview-nologo.jpg)

## Install

Needs python3 with pillow.

```sh
sudo ./install.sh                       # draws it for your screen + hostname
sudo ./install.sh --hide-logo           # without the logo in the corner
sudo ./install.sh --uki-icon arch       # sun icon next to your UKIs in EFI/Linux
sudo ./install.sh --wallpaper ~/Pictures/sunset.jpg --size 1920x1080
```

The installer backs up `refind.conf` to `refind.conf.bak-neon-sunset` and
comments out other theme includes, since only one theme can be active.

`--uki-icon` is there because rEFInd gives anything in `EFI/Linux` a Tux,
it goes by the folder name. An icon right next to the loader wins over that.
If one is already there it gets kept as `<name>.png.bak-neon-sunset`.

## Make it yourself

```sh
python src/gen.py                       # 2560x1440 into build/logo
python src/gen.py 1920 1080 --hide-logo # into build/nologo
test/qemu-shot.sh build/logo shot.png   # boots it in QEMU/OVMF and takes a screenshot
```

The test needs qemu, edk2-ovmf, refind and socat. Useful env vars:
`FORCE_RES="1920 1080"` pins the mode (OVMF picks odd ones on its own),
`MANUAL=1` uses named Arch and Windows entries, `VOL_LABEL=ESP` sets the
volume name shown in the label.

## Notes

rEFInd inverts the font when the spot behind the label is dark and leaves it
when it is bright. On a busy picture that flips the colours between entries.
The background gets a soft dark haze right where the label goes, so it always
lands on dark. If you change icon sizes, `LABEL_DY` in `src/gen.py` has to
move with them.

## Credits

- [Audiowide](https://fonts.google.com/specimen/Audiowide) by Astigmatic, OFL-1.1
- glyphs for `--icons sun` from JetBrains Mono Nerd Font, OFL-1.1
- Code under MIT. Not affiliated with Rockstar Games.
