<div align="center">

<img src="docs/_static/logo.png" alt="mariner 2 logo" width="140">

# mariner 2

**Remote control for MSLA resin 3D printers based on ChiTu controllers.**

Monitor, upload and print over WiFi, from any browser.

[![CI](https://github.com/mariner3d/mariner/workflows/CI/badge.svg)](https://github.com/mariner3d/mariner/actions/workflows/ci.yaml)
[![Documentation](https://readthedocs.org/projects/mariner/badge/?version=latest)](https://mariner.readthedocs.io/en/latest/?badge=latest)
[![codecov](https://codecov.io/gh/mariner3d/mariner/branch/master/graph/badge.svg)](https://codecov.io/gh/mariner3d/mariner)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)](https://www.python.org/downloads/)
[![MIT license](https://img.shields.io/badge/License-MIT-blue.svg)](https://amd.mit-license.org/)

[Documentation](https://mariner.readthedocs.io/en/latest/) ·
[Installation](https://mariner.readthedocs.io/en/latest/install.html) ·
[Supported printers](https://mariner.readthedocs.io/en/latest/supported-printers.html) ·
[Troubleshooting](https://mariner.readthedocs.io/en/latest/troubleshooting.html)

<img src="docs/_static/screenshot.png" alt="Mariner 2 web interface" width="860">

</div>

## Features

- Web interface built for both desktop and mobile.
- Upload files to be printed through the web UI over WiFi.
- Remotely check print status: progress, current layer, time left.
- Remotely control the printer: start prints, pause/resume and stop.
- Browse the files available for printing.
- Inspect `.ctb`, `.cbddlp`, `.fdg` and `.photon` files: image preview, print
  time and slicing settings.
- Inspect encrypted `.ctb` files.
- Network printing: send files straight from your slicer. Mariner speaks
  SDCP v3.0.0, so ChiTuBox discovers and drives it as if the printer had
  network support built in, plus native support for UVTools transfers.

For more details on the feature set, refer to the
[documentation](https://mariner.readthedocs.io/en/latest/).

## Supported printers

Mariner 2 works with a wide range of MSLA printers, including models from:

| | | |
| --- | --- | --- |
| Anycubic | Creality | EPAX |
| Elegoo | Peopoly | Phrozen |
| Voxelab | | |

See the full list of [supported
printers](https://mariner.readthedocs.io/en/latest/supported-printers.html) for
the models that have been tested. If you have access to other printers and want
to contribute, please open an issue. We're happy to support more printers!

## Installation

Mariner 2 runs on a Raspberry Pi (or similar board) wired to the printer. The
[installation guide](https://mariner.readthedocs.io/en/latest/install.html)
covers the hardware setup, the USB gadget and the serial port end to end.

Download the package for your system from the
[releases page](https://github.com/jpreculeau/mariner/releases) of this fork
and install it from the file.

**Debian / Raspberry Pi OS**

Take the `.deb` made for your Debian release (`bookworm` or `trixie`, see
`VERSION_CODENAME` in `/etc/os-release`) and your architecture. A Raspberry Pi
running 64-bit Raspberry Pi OS needs `arm64`; a 32-bit Raspberry Pi OS and the
first models (Pi Zero W and Pi 1) need `armhf`: `dpkg --print-architecture`
tells which. The release names the file
`mariner3d_<version>-1+<codename>_<arch>.deb`. Install
it from the folder it is in, here for a Raspberry Pi on trixie:

```shell
sudo apt install ./mariner3d_<version>-1+trixie_arm64.deb
```

Had the original package, installed from its own repository? Install this one
over it as above: your settings in `/etc/mariner` stay (if apt asks what to do
with `config.toml`, press Enter to keep yours). Once this one is installed,
remove that repository's keyring, so that a later `apt upgrade` does not bring
the original package back:

```shell
sudo apt purge alejandro-md-keyring
```

apt shows what it is about to remove: the keyring only. If it also lists
`mariner3d`, answer `n`: this package is not installed yet.

**Rocky Linux / RHEL / AlmaLinux 9**

Take the `.rpm` for your architecture (`x86_64` or `aarch64`) and install it.

```shell
sudo dnf install ./mariner3d-<version>-1.el9.<arch>.rpm
```

**Docker**

```shell
docker run -d --name mariner --device /dev/ttyUSB0 -v /mnt/usb_share:/mnt/usb_share -p 5000:5000 -p 5443:5443 ghcr.io/jpreculeau/mariner
```

The image is published to GitHub Container Registry as
`ghcr.io/jpreculeau/mariner`.

Once the package is installed, the helper script configures the boot partition,
USB gadget and serial port on Raspberry Pi OS and Armbian, then asks for
Mariner's password (at a terminal; over SSH, an ordinary session is one),
starts Mariner and gives the address to open. Reboot after it:

```shell
sudo mariner3d-setup-pi
```

`--only usb` does the drive and the serial port alone, `--only password` the
password and the start alone. `--only certificate` gets a certificate from
Let's Encrypt for the name you reach Mariner by from the Internet.
`--only firewall` puts a firewall on for 5 minutes as a trial (kept with
`--only firewall --confirm` from a new ssh session, taken away with `--only
firewall --undo`): from addresses that are not local, only Mariner's page
answers. `--check` only looks
at what is left to do to be reached from the Internet. See [Local network and
Internet](https://mariner.readthedocs.io/en/latest/internet.html).

## Development

```shell
poetry install          # install the Python dependencies
poetry run mariner      # run the backend on :5050
```

```shell
cd frontend/
npm install
npm run dev             # run the frontend on :3000, proxying /api to :5050
```

Tests, linting and type checking:

```shell
poetry run green && poetry run black . && poetry run flake8 && poetry run pyre check
```

See the [contributing
guide](https://mariner.readthedocs.io/en/latest/contributing.html) for the full
development workflow.

## Documentation

The documentation lives on [Read the
Docs](https://mariner.readthedocs.io/en/latest/) and covers hardware setup,
software installation, troubleshooting and contributing.

[This blog
post](https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/) explains
the setup end to end, with pictures of the modifications done to an Elegoo Mars
Pro.

## License

MIT. Mariner was started by [Luiz Ribeiro](https://github.com/luizribeiro) in
2020; Mariner 2 continues the project. See [LICENSE.txt](LICENSE.txt).
