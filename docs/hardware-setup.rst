Connecting the board to the printer
===================================

By the end of this page the board will be joined to the printer's controller
board by two links, USB and serial, and you will know where its power comes
from. The board is not started yet: its card is prepared on the next page.

What the two links are for
--------------------------

* **USB** is how the printer gets its files. The board shows the printer a USB
  drive, a file named ``/piusb.bin`` that Mariner fills with the files to
  print. The printer reads them as it would from a USB stick.
* **Serial** is how Mariner talks to the printer: it sends the commands (start,
  pause, stop and so on) and reads what the printer answers. On the board it
  is the port the software calls ``/dev/serial0``, used at ``115200``.

The set-up script, on the :doc:`setup-script` page, prepares both on the board
side. What it cannot do is the wiring, which is yours.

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
     - The USB power port
     - A power supply, or a 12 V to 5 V converter fed from the printer's own
       power supply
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

Order of work
-------------

#. Choose the cable for the USB link. It must carry data: a cable that
   carries only power gives a printer that sees no drive. With a Raspberry Pi
   3A+, both ends are the large rectangular USB plug (USB-A male to USB-A
   male). With a Raspberry Pi Zero W, the board's end is Micro-USB; with a
   Raspberry Pi 4B, it is USB-C.
#. Make the serial connection between the board's serial port and the serial
   port of the printer's controller board.
#. Make the USB connection from the board's USB OTG port to the USB port of
   the controller board.
#. Decide where the power comes from, and connect it to the board's power
   port only once the next page's card is ready.

.. warning::

   Do not connect the 5 V line of the serial connection, unless you want the
   printer's board to power your Raspberry Pi (this might work with a Pi Zero
   W; other boards probably will not manage). The same goes for the 5 V line
   of the USB cable: put some tape on the connector to isolate it. If the
   board is powered from the printer's controller board, do not also plug in
   its power port.

An outside guide
----------------

This `blog post
<https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/>`_ is an
outside guide, not maintained with Mariner. It shows the same wiring in detail
for an Elegoo Mars Pro, and can serve as an example for another printer.

Next: :doc:`flash-the-card`.
