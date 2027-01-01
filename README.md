<div align="center">

<img src="docs/_static/logo.png" alt="Meepearl logo" width="140">

# Meepearl

**Open-source software for resin 3D printers.**

A web page, served by a Raspberry Pi, that you open on your computer or your phone.

[![CI](https://img.shields.io/github/actions/workflow/status/jpreculeau/meepearl/ci.yaml?branch=master&label=CI&labelColor=232a36)](https://github.com/jpreculeau/meepearl/actions/workflows/ci.yaml)
[![Documentation](https://img.shields.io/badge/docs-GitHub%20Pages-0e9f92?labelColor=232a36)](https://jpreculeau.github.io/meepearl/)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-e9dfee?labelColor=232a36)](https://www.python.org/downloads/)
[![MIT license](https://img.shields.io/badge/license-MIT-e9dfee?labelColor=232a36)](LICENSE.txt)

[Documentation](https://jpreculeau.github.io/meepearl/) ·
[Installation](https://jpreculeau.github.io/meepearl/install.html) ·
[Supported printers](https://jpreculeau.github.io/meepearl/supported-printers.html) ·
[Troubleshooting](https://jpreculeau.github.io/meepearl/troubleshooting.html) ·
[En français](README.fr.md)

<img src="docs/_static/screenshot.png" alt="Meepearl web interface" width="860">

</div>

**Meepearl comes from** [Mariner 2](https://github.com/mariner3d/mariner). Mariner was started
by [Luiz Ribeiro](https://github.com/luizribeiro) in 2020; Mariner 2, led by Alejandro Mora,
continues it with its community. It is thanks to their work that Meepearl can talk to printers
with a ChiTu board, found in many brands such as Elegoo and Phrozen: a Raspberry Pi wired to
the printer takes the place of the USB stick, and files arrive over the network.

Meepearl starts from there and goes its own way: it adds services at each step of a print, so
that you have less to do. It can also reach, without a cable, a printer that is on the network
already, and run the devices around it.

## Features

### What comes from Mariner

- The web page, for computer and phone, and its themes.
- Send files from the page, or straight from your slicer. SDCP v3.0.0 lets Lychee Slicer and
  ChiTuBox drive the printer as if it had built-in networking, with a history of its prints,
  and UVtools is supported natively.
- Start, pause, resume and stop a print, and follow its progress, current layer and time left.
- Browse the files that are ready to print, in folders.
- Preview `.ctb` (encrypted or not), `.cbddlp`, `.fdg` and `.photon` files: image, print time
  and slicing settings.
- The packages, and the script that sets the Raspberry Pi up: the USB drive and the serial
  port.

### What Meepearl adds

- The contents of each file are checked when it arrives, and anything that looks wrong is
  reported before you print.
- Have a print finish at the time you choose, with an end time corrected by how long your past
  prints really took.
- A history page, kept even with no slicer connected, to print again from.
- Watch the printer through a camera, and get a timelapse of each print.
- Heating, ventilation, light and messages through Home Assistant. Follow the printer from
  Apple's Home, or from any program that speaks MQTT.
- Reminders to change the film, the screen or the filter.
- Drive a printer that is on the network already: SDCP v3, with ELEGOO's `.goo` files besides
  `.ctb`, or Odyssey and the Prusa SL1 with their `.sl1` and `.sl1s` files.
- Drop sliced files from a computer or a phone, into a shared folder of the local network
  (optional, with a password of its own).
- The page in French, a password to open it, and your settings saved to one file.

Several of these were only tried with simulated devices: the end of [How to
print](https://jpreculeau.github.io/meepearl/how-to.html) lists them. Stay near the printer
the first time you use them.

Never printed with resin? [How to print](https://jpreculeau.github.io/meepearl/how-to.html)
takes you from the slicer to the plate, then goes through each task in a few steps. The
[documentation](https://jpreculeau.github.io/meepearl/) covers the rest.

## Supported printers

The community of Mariner has confirmed that Mariner works with a wide range of MSLA printers,
and Meepearl speaks to them in the same way. They are models from:

| | | |
| --- | --- | --- |
| Anycubic | Creality | EPAX |
| Elegoo | Peopoly | Phrozen |
| Voxelab | | |

The [list of printers](https://jpreculeau.github.io/meepearl/supported-printers.html) gives the
models.

## No warranty, no support

Meepearl is free software, given at no cost and as is, without warranty of any kind. You install
and use it at your own risk, including for any damage to the printer, to the equipment linked to
it, to your prints or to your data. To the fullest extent permitted by applicable law, its authors
and contributors, those of Mariner included, cannot be held liable for such damage; nothing
here excludes a warranty or a liability that the law does not allow to be excluded.

No support is provided: issues are welcome, with no commitment to answer or to fix. The
[MIT license](LICENSE.txt) applies.

## Help wanted: try it on your printer

What Meepearl adds to Mariner is made by one person, who has one printer: an Elegoo Saturn S.
The rest is written from published protocols and checked against simulated printers.
**If you have one of the devices in this table, a trial on it will tell more than those
simulations.** No programming is needed.

| What you have | What is not known yet |
| --- | --- |
| A printer that speaks **SDCP v3** over the network, one that runs **Odyssey**, or a **Prusa SL1** or **SL1S** | Whether a print can be sent, started, followed, paused, resumed and stopped |
| An **Elegoo Saturn 3 Ultra** with the first SDCP, a **Creality Halot**, or an **Anycubic** with Wi-Fi | Whether the page tells the same state, file and layer as the printer's screen. Meepearl only watches these: with your help, it could drive them |
| A printer with a ChiTu board, by its cable, that is **not in the list** of those tested | Whether it answers and prints |
| A **camera on the ribbon connector** of a Raspberry Pi, or a **Pi Zero W** or **Pi 1** | Whether the pictures, the timelapse and the package work there |
| A **camera** that sees the plate, whichever it is | Whether it [warns](https://jpreculeau.github.io/meepearl/cameras.html) of a print that came off, and leaves sound ones alone |
| An **iPhone** or an **iPad**, and Meepearl on a 64-bit system | Whether the printer can be added to Home, and whether Home tells of a print: [how](https://jpreculeau.github.io/meepearl/homekit.html) |
| A phone with **OctoApp** or **OctoPod** | Whether the application can be let in, and whether it follows a print: [how](https://jpreculeau.github.io/meepearl/mobile-apps.html) |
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

Then [tell us how it went](https://github.com/jpreculeau/meepearl/issues/new?template=printer_test.md),
whether it worked or not. Is your printer reached in a way that is not listed here? Say so
too, with a link to what its maker publishes about it.

## Installation

Meepearl runs on a Raspberry Pi (or similar board) wired to the printer. The
[guide](https://jpreculeau.github.io/meepearl/requirements.html) takes you from
what to buy to the first print: the board and the cables, the wiring, the card,
the package, the USB drive and the serial port, and the first visit.

Difficulty: intermediate. You open the printer, plug three wires onto its controller
board (sometimes after soldering pins onto the Raspberry Pi), write a microSD card, open
an ssh session and run a script. The wiring is the delicate part. With a printer that
Meepearl can drive over the network (not tried on a real one yet), there is nothing to
open or wire.

No version of Meepearl is published yet. Until the first one, take the `.deb` that a
workflow run builds on GitHub, or make the Docker image from the sources: the page
[Installing Meepearl](https://jpreculeau.github.io/meepearl/install.html) says how.

Once there is one, download the package for your system from the
[releases page](https://github.com/jpreculeau/meepearl/releases) of the project
and install it from the file.

**Debian / Raspberry Pi OS**

Take the `.deb` made for your Debian release (`bookworm` or `trixie`, see
`VERSION_CODENAME` in `/etc/os-release`) and your architecture. A Raspberry Pi
running 64-bit Raspberry Pi OS needs `arm64`; a 32-bit Raspberry Pi OS and the
first models (Pi Zero W and Pi 1) need `armhf`: `dpkg --print-architecture`
tells which. The release names the file
`meepearl_<version>-1+<codename>_<arch>.deb`. Install
it from the folder it is in, here for a Raspberry Pi on trixie:

```shell
sudo apt install ./meepearl_<version>-1+trixie_arm64.deb
```

Have Mariner's package, `mariner3d`, installed? Install this one over it: it takes its place
and takes over your settings. Do it when no print is under way: see
[Coming from Mariner](https://jpreculeau.github.io/meepearl/upgrading-and-uninstalling.html).

**Rocky Linux / RHEL / AlmaLinux 9**

Take the `.rpm` for your architecture (`x86_64` or `aarch64`) and install it.

```shell
sudo dnf install ./meepearl-<version>-1.el9.<arch>.rpm
```

**Docker**

```shell
docker run -d \
    --name meepearl \
    --device /dev/ttyUSB0:/dev/serial0 \
    -v /mnt/usb_share:/mnt/usb_share \
    -v meepearl-state:/var/lib/meepearl \
    -p 0.0.0.0:5000:5000 \
    -p 0.0.0.0:5443:5443 \
    ghcr.io/jpreculeau/meepearl
```

The image is published to GitHub Container Registry as
`ghcr.io/jpreculeau/meepearl`. The `meepearl-state` volume keeps Meepearl's
password and settings; change `/dev/ttyUSB0` to your serial port.

Once the package is installed, the helper script configures the boot partition,
USB gadget and serial port on Raspberry Pi OS and Armbian, then asks for
Meepearl's password (this needs a terminal; an ordinary SSH session will do),
starts Meepearl and gives the address to open. Run it, then reboot the Raspberry Pi:

```shell
sudo meepearl-setup-pi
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
poetry run meepearl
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

[This blog post](https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/) by Luiz
Ribeiro, who started Mariner, explains the setup end to end, with pictures of the
modifications done to an Elegoo Mars Pro.

## Credits and license

Meepearl is developed by [jpreculeau](https://github.com/jpreculeau) from the code of [Mariner
2](https://github.com/mariner3d/mariner), and useful work done there is still taken in. Thank
you to [Luiz Ribeiro](https://github.com/luizribeiro), to Alejandro Mora, to [everyone who
contributed](https://github.com/mariner3d/mariner/graphs/contributors) and to the community
that tried Mariner on its printers.

What Meepearl adds is written with Claude, Anthropic's AI.

MIT license, like Mariner. See [LICENSE.txt](LICENSE.txt).
