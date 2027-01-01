Connecting the board to the printer
===================================

By the end of this page the board will be joined to the printer's controller
board by two links, USB and serial, and you will know where its power comes
from. The board is not started yet: its card is prepared on the next page.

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
     - The files to print: the printer reads them as it would from a USB stick
   * - Serial
     - The serial port, ``/dev/serial0``, used at ``115200`` baud
     - The serial port of the controller board
     - The commands to the printer (start, pause, stop and so on), and its answers
   * - Power
     - The power port (a Raspberry Pi 4B is the exception: see `Powering a
       Raspberry Pi 4B`_)
     - A power supply, or a 12 V to 5 V converter fed from the printer's own
       power supply; for a Zero W or Zero 2 W, see also :doc:`requirements`
     - The board's 5 V supply

What to check on your printer
-----------------------------

No pin layout fits every printer. Before you connect anything, find in the
documentation of your printer, or of its controller board:

* where the controller board's USB port and serial port are;
* which pin of the serial port is TX, which is RX and which is the ground, and
  at what voltage they work.

On a Raspberry Pi, the serial port is on pin 8 (TX) and pin 10 (RX) of the
40-pin header, and pin 6 is a ground (GND); another board gives its own in its
documentation. The wires cross: the board's TX goes to the printer's RX, the
board's RX to the printer's TX, and the two grounds are joined. The Raspberry
Pi's pins work at 3.3 V. Check that the printer's port works at 3.3 V too: 5 V
on the board's RX damages it.

On an Elegoo Saturn S, the serial port is the connector J6 of the controller board: GND,
TX, RX and 5 V. Two owners wired theirs to it, one of whom `wrote down the wires
<https://github.com/Lippy1968/SaturnP4/blob/main/docs/BRINGUP.md>`_. Go by what is printed
on your board, not by the colours of the wires. That owner's computer has its own
supply, and the 5 V of J6 is left unconnected there: the warning below says when it can be used.

.. warning::

   Only one supply may power the board. Let no 5 V through from the printer,
   unless its controller board is to power a Raspberry Pi Zero W or Zero 2 W
   (other boards probably ask for more than it gives):

   * leave the 5 V pin of the serial port unconnected;
   * put a small piece of tape over the 5 V contact alone of the USB plug, and
     leave the other contacts bare: they carry the data.

   If the board is powered from the printer's controller board, do not also
   plug in its power port.

Order of work
-------------

#. Unplug the printer from the mains, then open it.
#. Make the serial connection: three wires between the board's serial port and
   that of the printer's controller board.
#. Make the USB connection from the board's USB OTG port to the USB port of
   the controller board, its 5 V contact taped over as the warning above says.
   The cable depends on the board:

   * Raspberry Pi 3A+: USB-A male to USB-A male;
   * Raspberry Pi Zero W or Zero 2 W: Micro-USB at the board's end, in the
     socket marked ``USB``, not the one marked ``PWR IN``;
   * Raspberry Pi 4B: USB-C at the board's end.

#. Decide where the power comes from, and connect it to the board's power
   port (on a Raspberry Pi 4B, to its header) only once the next page's card is
   ready.

Powering a Raspberry Pi 4B
--------------------------

The USB-C socket of a Raspberry Pi 4B is both its power port and its USB OTG
port. With it joined to the printer, the board takes its power by its header:
a 5 V supply of 3 A, or a 12 V to 5 V converter that gives 3 A, never the 5 V
of the serial port. The + of that supply (or of the converter) goes to pin 2 or
4, its - to pin 9 or another ground (pin 6 holds the ground of the serial
connection). Tape over the 5 V contact of the USB plug, as the warning above
says: two supplies must not be joined.

Check it twice before you switch on: these pins have no protection, and wires
the wrong way round destroy the board.

An outside guide
----------------

This `blog post
<https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/>`_ by Luiz
Ribeiro, who started Mariner, shows the same wiring in detail for an Elegoo Mars
Pro, and can serve as an example for another printer.

Next: :doc:`flash-the-card`.
