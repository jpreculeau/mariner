What you need
=============

By the end of this page you will know what to gather before you start: a
printer, a small computer board, a microSD card, a power supply, two
connections between the board and the printer, and a computer on the same
network.

How hard it is
--------------

Intermediate. You have to:

* open the printer to reach its controller board;
* plug three wires onto that board, and sometimes solder pins first (a Raspberry Pi
  Zero is often sold without its header);
* write a system onto a microSD card;
* open an ``ssh`` session and run a script.

The wiring is the delicate part: a wire on the wrong pin can destroy the Raspberry Pi.
With a printer that Meepearl can drive over the network, there is nothing to open and
nothing to wire (see below).

All of it, the wiring included, is done at your own risk, without warranty or
support: see the note at the top of :doc:`install`.

The printer
-----------

Meepearl controls resin (MSLA) 3D printers whose controller board is a ChiTu
board. Most printers of that kind should work. The :doc:`list of tested
printers <supported-printers>` shows the ones that the community of Mariner
has confirmed.

Meepearl can also speak to some printers that have a network connection of their
own, though this has not been tried on a real printer yet: see :ref:`Printers
reached over the network`. Those need no board either: any computer on the same
network that can run the package or Docker will do.

The board
---------

Meepearl runs on a small computer board that you wire to the printer. The
set-up script that comes with the package, ``meepearl-setup-pi`` (see
:doc:`setup-script`), accepts two kinds of board:

* a **Raspberry Pi**, running Raspberry Pi OS;
* a board running **Armbian**.

On any other system the script stops and says the platform is not supported.
``--force`` makes it go on anyway, at your own risk. This guide follows a
Raspberry Pi with Raspberry Pi OS.

The board needs three things:

* a USB OTG port, which lets it pass for a USB drive. Not every board has one:
  look for yours in the `list of Raspberry Pi specifications
  <https://en.wikipedia.org/wiki/Raspberry_Pi#Specifications>`_, or in the
  documentation of your board;
* a way onto your network (this guide uses Wi-Fi);
* a serial port to talk to the printer.

The Meepearl package is built for 64-bit systems (``arm64``) and for 32-bit ones
(``armhf``). This guide uses 64-bit Raspberry Pi OS: see :doc:`flash-the-card`.

The microSD card
----------------

The card holds the system, Meepearl and the files to print. Those files are kept
in one large file, ``/piusb.bin``, that the board shows to the printer as a USB
drive. The set-up script creates it at 2048 MB (2 GB) and writes all of it at
once. The card therefore needs room for:

#. the system and Meepearl (the size of the system image is given where you
   download it);
#. plus 2048 MB for the drive shown to the printer;
#. plus a margin.

For a larger drive, give the script ``--size`` followed by a number of megabytes:
the card then needs that number instead of 2048 MB.

Power
-----

The board can be powered in one of three ways, never two at a time:

* a power supply plugged into the board's power port;
* a 12 V to 5 V converter fed from the printer's own power supply: measure that
  voltage first, for not every printer runs on 12 V;
* the 5 V of the printer's controller board, with a Raspberry Pi Zero W or Zero 2 W
  alone. It saves a supply, but a controller board is `said to give about 500 mA
  <https://github.com/rudetrooper/Octoprint-Chituboard>`_, which leaves little to
  spare, above all with a camera. The home page says so if the board goes under voltage
  during a print (see :ref:`help-under-voltage`). Switching the printer
  off then switches the board off at once: wait for the end of an upload or an update.

:doc:`hardware-setup` shows where it goes.

The two connections
-------------------

Two links join the board to the printer:

* a **USB cable** from the board's USB OTG port to a USB socket of the
  printer's controller board: this is how the printer sees the files to print.
  It must carry data: with a cable that only carries power, the printer sees
  no drive. Its plugs depend on the board;
* a **serial connection**, three wires between the board's serial port and
  that of the printer's controller board: this is how Meepearl sends commands
  to the printer.

:doc:`hardware-setup` explains both.

A computer on the same network
------------------------------

A computer on the same network as the board does three things:

* it writes the system onto the microSD card: it needs a card slot, or a USB
  card reader, and `Raspberry Pi Imager <https://www.raspberrypi.com/software/>`_;
* it opens the ``ssh`` session in which the commands of the next pages are typed:
  no screen or keyboard has to be plugged into the board;
* it opens Meepearl's page in a browser. For this one, a tablet or a phone
  will do as well.

How the commands are written
----------------------------

In the commands of these pages, ``$`` stands for the terminal's prompt: do not
type it. The lines without it are what the command prints. A word between ``<``
and ``>``, such as ``<name>``, is to be replaced, brackets included.

The set-up script asks you to choose a password for Meepearl, of at least 14
characters. The :doc:`glossary` defines the technical terms.

Next: :doc:`hardware-setup`.
