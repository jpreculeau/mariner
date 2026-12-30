<div align="center">

<img src="docs/_static/logo.png" alt="Meepearl logo" width="140">

# Meepearl

**Remote control for MSLA resin 3D printers based on ChiTu controllers.**

Monitor, upload and print over WiFi, from any browser.

[![CI](https://github.com/jpreculeau/meepearl/actions/workflows/ci.yaml/badge.svg)](https://github.com/jpreculeau/meepearl/actions/workflows/ci.yaml)
[![Documentation](https://img.shields.io/badge/docs-GitHub%20Pages-blue)](https://jpreculeau.github.io/meepearl/)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)](https://www.python.org/downloads/)
[![MIT license](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)

[Documentation](https://jpreculeau.github.io/meepearl/) ·
[Installation](https://jpreculeau.github.io/meepearl/install.html) ·
[Supported printers](https://jpreculeau.github.io/meepearl/supported-printers.html) ·
[Troubleshooting](https://jpreculeau.github.io/meepearl/troubleshooting.html) ·
[En français](README.fr.md)

<img src="docs/_static/screenshot.png" alt="Meepearl web interface" width="860">

</div>

Meepearl gives full network access to resin printers with a ChiTu board. It also
offers other services, which fit into the course of a print to make life easier.

For printers that are on the network already, it runs the equipment of the printer
and what stands around it, to make printing easier.

## Features

- Web interface built for both desktop and mobile.
- Upload files to be printed through the web UI over WiFi.
- Remotely check print status: progress, current layer, time left.
- Remotely control the printer: start prints, pause/resume and stop.
- Have a print over at the time you choose, and get an end time corrected by how long
  your past prints really took. Not tried on a real print yet: stay near the first one.
- Browse the files available for printing, and print again from the history.
- See the printer through a camera, and make a timelapse of each print.
- Heat, air and light the printer, and get messages, through Home Assistant; or follow it
  from Apple's Home, or from any program that speaks MQTT. Home was tried with a program
  that does as an iPhone does, not with an iPhone yet.
- Know when to change the film, the screen or the filter.
- Save your settings in one file, without your passwords, and put them back on another card.
- Have each file looked over when it arrives, for what can be found wrong in it.
- Inspect `.ctb`, `.cbddlp`, `.fdg` and `.photon` files: image preview, print
  time and slicing settings.
- Inspect encrypted `.ctb` files.
- Drive a printer over the network too: SDCP v3, or Odyssey and the Prusa SL1
  with their `.sl1` and
  `.sl1s` files. Not tried on a real one yet: see below how to help.
- Network printing: send files straight from your slicer. Meepearl speaks
  SDCP v3.0.0, so Lychee Slicer and ChiTuBox discover and drive it as if the
  printer had network support built in, plus native support for UVtools transfers.

Never printed with resin? [How to print](https://jpreculeau.github.io/meepearl/how-to.html)
goes from the slicer to the plate, step by step, then has each task in a few. For more
details on the feature set, refer to the
[documentation](https://jpreculeau.github.io/meepearl/).

## Supported printers

Meepearl works with a wide range of MSLA printers, including models from:

| | | |
| --- | --- | --- |
| Anycubic | Creality | EPAX |
| Elegoo | Peopoly | Phrozen |
| Voxelab | | |

See the full list of [supported
printers](https://jpreculeau.github.io/meepearl/supported-printers.html) for
the models that have been tested.

## Help wanted: try it on your printer

Meepearl is made by one person, who has one printer: an Elegoo Saturn S. The rest is written
from published protocols and checked against simulated printers. **If you have one of
these, half an hour of your time tells more than all of that.** You need not know how to
program.

| What you have | What is not known yet |
| --- | --- |
| A printer that speaks **SDCP v3** over the network, one that runs **Odyssey**, or a **Prusa SL1** or **SL1S** | Whether a print can be sent, started, followed, paused, resumed and stopped |
| An **Elegoo Saturn 3 Ultra** with the first SDCP, a **Creality Halot**, or an **Anycubic** with Wi-Fi | Whether the page tells the same state, file and layer as the printer's screen. Meepearl only watches these: with your help, it could drive them |
| A printer with a ChiTu board, by its cable, that is **not in the list** of those tested | Whether it answers and prints |
| A **camera on the ribbon connector** of a Raspberry Pi, or a **Pi Zero W** or **Pi 1** | Whether the pictures, the timelapse and the package work there |
| An **iPhone** or an **iPad**, and Meepearl on a 64-bit system | Whether the printer can be added to Home, and whether Home tells of a print: [how](https://jpreculeau.github.io/meepearl/homekit.html) |
| A home that speaks **Matter** (Apple, Google, Amazon, Samsung) and an MQTT broker | Whether the printer shows there through Matterbridge: [how](https://jpreculeau.github.io/meepearl/mqtt.html) |
| A **robot** that opens the lid or takes the plate off | Whether Meepearl can ask it to and wait for it: [how](https://jpreculeau.github.io/meepearl/robots.html) |
| Any resin printer | What its vat holds, and the figures of its screen, for [its profile](https://jpreculeau.github.io/meepearl/supported-printers.html) |

A printer reached over the network needs no Raspberry Pi and no wiring: a computer
on the same network will do, with [Docker](https://docs.docker.com/get-started/get-docker/).

```shell
git clone https://github.com/jpreculeau/meepearl.git
cd meepearl
docker build -t meepearl .
docker run --rm --name meepearl \
    --tmpfs /mnt/usb_share:mode=1777 \
    -p 0.0.0.0:5000:5000 \
    -p 0.0.0.0:5443:5443 \
    meepearl
```

1. Open `https://localhost:5443`, accept the certificate and choose a password.
2. In **Settings**, tab **Printer**, choose how Meepearl reaches the printer, give its
   address and press **Save and try**.
3. See whether the home page says what the printer's screen says.
4. Send a small file, sliced for your printer. Start it, pause it, resume it, then stop it.
   If all went well, let another one go to its end. A printer that Meepearl only watches has
   none of these buttons: start the print from its own screen, and see whether the page tells
   the same state, file and layer, up to the end.

**Stay beside the printer**, as for any first print, with its own screen and its switch
within reach. Nothing is kept once you press Ctrl+C: neither the files nor the settings.

Then [tell how it went](https://github.com/jpreculeau/meepearl/issues/new?template=printer_test.md),
even if all of it worked, and even more if it did not. Is your printer reached in a way that
is not here? Say so too, with a link to what its maker publishes about it.

## Installation

Meepearl runs on a Raspberry Pi (or similar board) wired to the printer. The
[guide](https://jpreculeau.github.io/meepearl/requirements.html) takes you from
what to buy to the first print: the board and the cables, the wiring, the card,
the package, the USB drive and the serial port, and the first visit.

No version of Meepearl is published yet. Until the first one, take the `.deb` of a
run, or make the Docker image from the sources: the page
[Installing Meepearl](https://jpreculeau.github.io/meepearl/install.html) says how.

Once there is one, download the package for your system from the
[releases page](https://github.com/jpreculeau/meepearl/releases) of this fork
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
`mariner3d`, answer `n`: the installed `mariner3d` is still the original one, so
install this package first.

**Rocky Linux / RHEL / AlmaLinux 9**

Take the `.rpm` for your architecture (`x86_64` or `aarch64`) and install it.

```shell
sudo dnf install ./mariner3d-<version>-1.el9.<arch>.rpm
```

**Docker**

```shell
docker run -d \
    --name mariner \
    --device /dev/ttyUSB0:/dev/serial0 \
    -v /mnt/usb_share:/mnt/usb_share \
    -v mariner-state:/var/lib/mariner \
    -p 0.0.0.0:5000:5000 \
    -p 0.0.0.0:5443:5443 \
    ghcr.io/jpreculeau/meepearl
```

The image is published to GitHub Container Registry as
`ghcr.io/jpreculeau/meepearl`. The `mariner-state` volume keeps Meepearl's
password and settings; change `/dev/ttyUSB0` to your serial port.

Once the package is installed, the helper script configures the boot partition,
USB gadget and serial port on Raspberry Pi OS and Armbian, then asks for
Meepearl's password (at a terminal; over SSH, an ordinary session is one),
starts Meepearl and gives the address to open. Reboot after it:

```shell
sudo mariner3d-setup-pi
```

`--only usb` does the drive and the serial port alone, `--only password` the
password and the start alone. `--only certificate` gets a certificate from
Let's Encrypt for the name you reach Meepearl by from the Internet.
`--only firewall` puts a firewall on for 5 minutes as a trial (kept with
`--only firewall --confirm` from a new ssh session, taken away with `--only
firewall --undo`): from addresses that are not local, only Meepearl's page
answers. `--check` only looks
at what is left to do to be reached from the Internet. See [Local network and
Internet](https://jpreculeau.github.io/meepearl/internet.html).

## Development

Install the Python dependencies and run the backend. From the repository root,
it reads the `config.toml` found there; for the development interface, set it
to port 5050 and turn HTTPS off, as the contributing guide says:

```shell
poetry install
poetry run mariner
```

Run the frontend on port 3000; it proxies `/api` to port 5050:

```shell
cd frontend/
npm install
npm run dev
```

Tests, linting and type checking:

```shell
poetry run green && poetry run black . && poetry run flake8 && poetry run pyre check
```

See the [contributing
guide](https://jpreculeau.github.io/meepearl/contributing.html) for the full
development workflow.

## Documentation

The documentation is published on [GitHub
Pages](https://jpreculeau.github.io/meepearl/) and covers hardware setup,
software installation, troubleshooting and contributing.

[This blog
post](https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/) explains
the setup end to end, with pictures of the modifications done to an Elegoo Mars
Pro.

## Credits and license

Meepearl is a tool of its own, by [jpreculeau](https://github.com/jpreculeau), built on
[Mariner 2](https://github.com/mariner3d/mariner) and gone in another direction. It
owes a great deal to Mariner, started by
[Luiz Ribeiro](https://github.com/luizribeiro) in 2020, and to all who have worked
on it since. Thank you.

The code of Meepearl is made with Claude, the AI of Anthropic.

MIT license, as Mariner. See [LICENSE.txt](LICENSE.txt).
