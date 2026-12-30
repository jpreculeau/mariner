Connecting the board to the printer
===================================

By the end of this page the board will be joined to the printer's controller
board by two links, USB and serial, and you will know where its power comes
from. The board is not started yet: its card is prepared on the next page.

What the two links are for
--------------------------

* **USB** is how the printer gets its files. The board shows the printer a USB
  drive, a file named ``/piusb.bin`` that Meepearl fills with the files to
  print. The printer reads them as it would from a USB stick.
* **Serial** is how Meepearl talks to the printer: it sends the commands (start,
  pause, stop and so on) and reads what the printer answers. On the board it
  is the port the software calls ``/dev/serial0``, used at ``115200``.

The wiring is the hardest part, so it comes first. The rest is done from your
computer: the card, the package, then a script that sets the two links up on the board
(:doc:`setup-script`).

The connections
---------------

.. list-table::
   :header-rows: 1
   :widths: 14 28 28 30

   * - Connection
     - On the board
     - On the printer
     - What it carries
   * - USB
     - The USB OTG port
     - The USB port of the controller board
     - The files to print, shown as a USB drive
   * - Serial
     - The serial port
     - The serial port of the controller board
     - The commands to the printer, and its answers
   * - Power
     - The power port (a Raspberry Pi 4B is the exception: see step 1 below)
     - A power supply, or a 12 V to 5 V converter fed from the printer's own
       power supply; for a Zero W or Zero 2 W, see also :doc:`requirements`
     - The power the board runs on

What to check on your printer
-----------------------------

Printers are not all built the same, and this page cannot give a pin layout
that fits every one. Before you connect anything, find in your printer's own
documentation, or in the pin layout of its controller board:

* where the controller board's USB port and serial port are, and whether the
  printer has to be opened to reach them;
* which wire of the serial port is which, and how it meets the matching pin
  of the board's serial port.

The board's own documentation gives the position of its USB OTG port, its
power port and its serial pins.

On a Raspberry Pi, the serial port ``/dev/serial0`` is on pin 8 (TX) and pin 10
(RX) of the 40-pin header, and pin 6 is a ground (GND). The wires cross: the
board's TX goes to the printer's RX, the board's RX to the printer's TX, and the
two grounds are joined. The Raspberry Pi's pins work at 3.3 V. Check that the
printer's port works at 3.3 V too: 5 V on the board's RX damages it.

On an ELEGOO Saturn S, the serial port is the connector J6 of the controller board: GND,
TX, RX and 5 V. Two owners wired theirs to it, one of whom `wrote down the wires
<https://github.com/Lippy1968/SaturnP4/blob/main/docs/BRINGUP.md>`_. Go by what is printed
on your board, not by the colours of the wires.

.. warning::

   Do not connect the 5 V line of the serial connection, unless you want the
   printer's board to power your Raspberry Pi (this might work with a Pi Zero
   W or Zero 2 W; other boards probably will not manage). The same goes for the 5 V line
   of the USB cable: put a small piece of tape over the 5 V contact alone of
   the USB plug, and leave the other contacts bare: they carry the data. If the
   board is powered from the printer's controller board, do not also plug in
   its power port.

Order of work
-------------

#. Choose the cable for the USB link. It must carry data: a cable that
   carries only power gives a printer that sees no drive. With a Raspberry Pi
   3A+, both ends are the large rectangular USB plug (USB-A male to USB-A
   male). With a Raspberry Pi Zero W or Zero 2 W, the board's end is
   Micro-USB, in the socket marked ``USB``, not the one marked ``PWR IN``. With
   a Raspberry Pi 4B, it is USB-C: that socket is both its power port and its
   USB OTG port, so with it joined to the printer, the board takes its power by
   its header instead: a 5 V supply of 3 A, or a 12 V to 5 V converter that gives
   3 A, never the 5 V line of
   the serial connection. Tape over the 5 V line of the USB cable, as the
   warning above says: two supplies must not be joined. The + of that supply (or
   of the converter) goes to pin 2 or 4, its - to pin 9 or another ground (pin
   6 holds the ground of the serial connection). Check it twice before you
   switch on: these pins
   have no protection, and wires the wrong way round destroy the board.
#. Make the serial connection between the board's serial port and the serial
   port of the printer's controller board.
#. Make the USB connection from the board's USB OTG port to the USB port of
   the controller board. Read the warning above first.
#. Decide where the power comes from, and connect it to the board's power
   port (on a Raspberry Pi 4B, the pins of step 1) only once the next page's card is ready.

An outside guide
----------------

This `blog post
<https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/>`_ is an
outside guide by Luiz Ribeiro, who started Mariner. It shows the same wiring in detail
for an Elegoo Mars Pro, and can serve as an example for another printer.

Next: :doc:`flash-the-card`.
