# neon-theme

A retro neon theme for rEFInd and Plymouth, made for the GTA VI sunset wallpaper.
OS icons in sunset colours with palms inside, a glowing pink frame as the
selector, neon key hints and your hostname on top.

![neon-theme](docs/preview.jpg)

<p align="center"><img src="docs/preview.gif" width="720" alt="moving through the menu"></p>

## What's in it

- 60+ distro icons from [RONBM](https://github.com/gutlessCGH/RONBM), restyled: a fill from
  blue violet through magenta to orange, palm silhouettes inside, dark contour, pink rim
- `--icons sun` for the older look, striped retro suns with the logo cut out
- a neon tube frame as the selector, pink running into violet, with a soft shimmer behind the icon
- the tool icons (shut down, reboot, firmware...) as thin neon outlines
- a matching Plymouth splash: the wallpaper dimmed, a glowing striped sun that pulses
  and a neon progress bar, neon dots for the disk password
- your hostname top left, key hints bottom left
- OS and tool icons from [RONBM](https://github.com/gutlessCGH/RONBM) by gutlessCGH, MIT
  (`src/ronbm/LICENSE-RONBM`), recoloured and restyled by `src/restyle.py`
- [Audiowide](https://fonts.google.com/specimen/Audiowide) as the menu font
- drawn fresh for your screen size, tested from 1024x768 up to 4K and ultrawide

![icons](docs/icons.png)

## Wallpaper

The wallpaper is **not** in this repo, it belongs to Rockstar. To get the same
look as in the screenshots, download the GTA VI key art with Jason and Lucia
leaning on the car at sunset, palms on the left. Rockstar has it for free on
the official site, the same picture is also on 4kwallpapers in 4K:

- https://www.rockstargames.com/VI/downloads/artwork-wallpapers
- https://4kwallpapers.com/games/grand-theft-auto-vi-27379.html

Save it next to this README as `wallpaper.jpg`. Other sizes of the same
picture work too, the theme crops it to your screen. Any other sunset picture
works as well, pink and violet ones fit best.

`--hide-logo` zooms in 10% so the corner with the logo falls off:

![without the logo](docs/preview-nologo.jpg)

## Plymouth

![plymouth](docs/preview-plymouth.jpg)

## Install

Needs python3 with pillow.

```sh
sudo ./install.sh                       # rEFInd, drawn for your screen + hostname
sudo ./install.sh plymouth              # the splash, then rebuild the initramfs (Arch: sudo mkinitcpio -P)
sudo ./install.sh all                   # both
sudo ./install.sh --hide-logo           # without the logo in the corner
sudo ./install.sh --uki-icon arch       # sun icon next to your UKIs in EFI/Linux
sudo ./install.sh --wallpaper ~/Pictures/sunset.jpg --size 1920x1080
```

The installer backs up `refind.conf` to `refind.conf.bak-neon-theme` and
comments out other theme includes, since only one theme can be active.
The plymouth part tells you which splash was set before, so you can go back
with `sudo plymouth-set-default-theme <old>`. Plymouth needs `splash` on the
kernel command line and the plymouth hook in your initramfs.

`--uki-icon` is there because rEFInd gives anything in `EFI/Linux` a Tux,
it goes by the folder name. An icon right next to the loader wins over that.
If one is already there it gets kept as `<name>.png.bak-neon-theme`.

## Make it yourself

```sh
python src/gen.py                       # 2560x1440 into build/logo
python src/gen.py 1920 1080 --hide-logo # into build/nologo (+ build/nologo-plymouth)
test/qemu-shot.sh build/logo shot.png   # boots it in QEMU/OVMF and takes a screenshot
python test/plymouth-mock.py build/logo-plymouth splash.png 0.6   # splash mockup at 60%
```

The test needs qemu, edk2-ovmf, refind and socat. Useful env vars:
`FORCE_RES="1920 1080"` pins the mode (OVMF picks odd ones on its own),
`MANUAL=1` uses named Arch and Windows entries, `VOL_LABEL=ESP` sets the
volume name shown in the label.

## Tested

`test/res-matrix.sh` boots the theme in QEMU at 1024x768, 1280x720, 1280x800,
1360x768, 1440x900, 1600x900, 1680x1050, 1920x1080, 1920x1200, 2560x1080,
2560x1440, 2560x1600, 3440x1440 and 3840x2160 and checks that the label lands
in the haze and comes out light. On small screens the icons and the font stop
shrinking at a size that still reads.

If the firmware picks another mode than the one the theme was drawn for, rEFInd
stretches the background and the icons keep their size. It still works, the
label may just come out black on white. With more than one screen the
installer draws for the biggest, if rEFInd shows up on another one pass
`--size` for that one.

## Notes

rEFInd inverts the font when the spot behind the label is dark and leaves it
when it is bright. On a busy picture that flips the colours between entries.
The background gets a soft dark haze right where the label goes, so it always
lands on dark. Where that is gets worked out from the icon and font sizes
(`LABEL_FIT` in `src/gen.py`, fitted to the QEMU runs above). If you change
how rEFInd lays out the menu, run `test/res-matrix.sh` again and refit.

## Credits

- [Audiowide](https://fonts.google.com/specimen/Audiowide) by Astigmatic, OFL-1.1
- glyphs for `--icons sun` from JetBrains Mono Nerd Font, OFL-1.1
- Code under MIT. Not affiliated with Rockstar Games.
