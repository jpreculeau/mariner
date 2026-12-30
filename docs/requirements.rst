What you need
=============

By the end of this page you will know what to gather before you start: a
printer, a small computer board, a microSD card, a power supply, two
connections between the board and the printer, and a computer on the same
network. Nothing is connected or installed yet.

The printer
-----------

Meepearl controls resin (MSLA) 3D printers whose controller board is a ChiTu
board. Most printers of that kind should work. The :doc:`list of tested
printers <supported-printers>` shows the ones that the community of Mariner
has confirmed.

Meepearl can also speak to some printers that have a network connection of their
own, though this has not been tried on a real printer yet: see :ref:`Printers
reached over the network`. For those, there is nothing to wire: no USB cable, no
serial connection, no USB OTG and no drive shown to the printer. Any computer on
the same network that can run the package or Docker will do.

The board
---------

Meepearl runs on a small computer board that you wire to the printer. The
set-up script that comes with the package (``mariner3d-setup-pi``, used on
the :doc:`setup-script` page) accepts two kinds of board:

* a **Raspberry Pi**, running Raspberry Pi OS;
* a board running **Armbian**.

On any other system the script stops and says the platform is not supported.
``--force`` makes it go on anyway, at your own risk. This guide follows a
Raspberry Pi with Raspberry Pi OS.

Whichever board you choose, it must be able to act as a USB drive when it is
plugged into another device. This is called USB OTG, and not every board can
do it: look for yours in the `list of Raspberry Pi specifications
<https://en.wikipedia.org/wiki/Raspberry_Pi#Specifications>`_, or in the
documentation of your board. The board also needs a way onto your network
(this guide uses Wi-Fi) and a serial port to talk to the printer.

The Meepearl package is built for 64-bit systems (``arm64``, which a Raspberry
Pi running 64-bit Raspberry Pi OS needs) and also for 32-bit ones
(``armhf``). This guide uses the 64-bit one: see :doc:`flash-the-card`.

The microSD card
----------------

The card holds the system of the board, Meepearl, and the files you will print.
The files to print are kept in one large file, ``/piusb.bin``, that the board
shows to the printer as a USB drive. The set-up script creates it at the
size of 2048 MB (2 GB), and writes all of it at once, so the card loses that
much room as soon as the script has run. The card therefore needs room for:

#. the system and Meepearl (the size of the system image is given where you
   download it);
#. plus 2048 MB for the drive shown to the printer;
#. plus a margin.

If you want a larger drive, the script takes ``--size`` followed by a number
of megabytes: the card then needs that number instead of 2048 MB.

Power
-----

The board can be powered in one of three ways, never two at a time:

* a power supply plugged into the board's power port;
* a 12 V to 5 V converter fed from the printer's own power supply: measure that
  voltage first, for not every printer runs on 12 V;
* the 5 V of the printer's controller board, with a Raspberry Pi Zero W or Zero 2 W
  alone. It saves a supply, but such a board is `said to give about 500 mA
  <https://github.com/rudetrooper/Octoprint-Chituboard>`_, which leaves little to
  spare, above all with a camera. In the settings, the section **Diagnostics** tells
  when the board is under voltage: look at it during a print. Switching the printer
  off then switches the board off at once: wait for the end of an upload or an update.

:doc:`hardware-setup` shows where it goes.

The two connections
-------------------

The board is joined to the printer twice:

* a **USB cable** from the board's USB OTG port to a USB socket of the
  printer's controller board. It must be a cable that carries data: some cables
  only carry power. This is how the printer sees the files to print;
* a **serial connection** (a few wires) between the board's serial port and
  the serial port of the printer's controller board. This is how Meepearl sends
  commands to the printer.

:doc:`hardware-setup` explains both.

A computer on the same network
------------------------------

You need a computer, tablet or phone on the same network as the board, for two
things:

* to open Meepearl's page in a browser, once it runs;
* to reach the board with ``ssh``, so as to type the commands of the next
  pages from your own computer: no screen or keyboard has to be plugged into
  the board.

That computer also writes the system onto the microSD card: it needs a card
slot, or a USB card reader, and `Raspberry Pi Imager
<https://www.raspberrypi.com/software/>`_, a free program you install on it.

What you need to know
---------------------

Commands are typed in a terminal. On Windows, open *PowerShell* from the Start
menu; on macOS, open *Terminal*; on Linux, open a terminal. In the commands of
these pages, ``$`` stands for the terminal's prompt: do not type it, and the
lines without it are what the command prints. A word between ``<`` and ``>``,
such as ``<name>``, is to be replaced, brackets included. When a terminal asks
for a password, nothing shows as you type it: type it and press Enter.

Nothing more than typing a few commands over ``ssh``. The next pages give them
one by one, and say what each one does. The set-up script asks you to choose
a password for Meepearl (at least 14 characters) and tells you what to do
next. The words that may be new to you are in the :doc:`glossary`.

Next: :doc:`hardware-setup`.
