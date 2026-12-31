Welcome to the Meepearl documentation!
======================================

Meepearl is open-source software for resin 3D printers: a web page, served by a Raspberry
Pi, that you open on your computer or your phone.

Meepearl comes from `Mariner 2 <https://github.com/mariner3d/mariner>`_. Mariner was started
by `Luiz Ribeiro <https://github.com/luizribeiro>`_ in 2020; Mariner 2, led by Alejandro Mora,
continues it with its community. It is thanks to their work that Meepearl can talk to printers
with a ChiTu board, found in many brands such as Elegoo and Phrozen: a Raspberry Pi wired to
the printer takes the place of the USB stick, and files arrive over the network.

Meepearl starts from there and goes its own way: it adds services at each step of a print, so
that you have less to do. It can also reach, without a cable, a printer that is on the network
already, and run the devices around it.

|Screenshot|


Features
--------

What comes from Mariner
~~~~~~~~~~~~~~~~~~~~~~~

- The web page, for computer and phone, and its themes.
- Send files from the page, or straight from your slicer: this is :ref:`network printing
  <Network Printing>`. SDCP v3.0.0 lets Lychee Slicer and ChiTuBox drive the printer as if it
  had built-in networking, with a history of its prints, and UVtools is supported natively.
- Start, pause, resume and stop a print, and follow its progress, current layer and time left.
- Browse the files that are ready to print, in folders.
- Preview ``.ctb`` (encrypted or not), ``.cbddlp``, ``.fdg`` and ``.photon`` files: image,
  print time and slicing settings.
- The packages, and the script that sets the Raspberry Pi up: the USB drive and the serial
  port.

What Meepearl adds
~~~~~~~~~~~~~~~~~~

- The contents of each file are checked when it arrives, and anything that looks wrong is
  reported before you print.
- Have a print finish at the time you choose, with an end time corrected by how long your past
  prints really took.
- A history page, kept even with no slicer connected, to print again from.
- Watch the printer through a camera, and get a timelapse of each print.
- Heating, ventilation, light and messages through Home Assistant. Follow the printer from
  Apple's Home, or from any program that speaks MQTT.
- Reminders to change the film, the screen or the filter.
- Drive a printer that is on the network already: SDCP v3, with ELEGOO's ``.goo`` files besides
  ``.ctb``, or Odyssey and the Prusa SL1 with their ``.sl1`` and ``.sl1s`` files.
- Drop sliced files from a computer or a phone, into a :doc:`shared folder <network-folder>`
  of the local network (optional, with a password of its own).
- The page in French, a :doc:`password <password-and-settings>` to open it, and your settings
  saved to one file.

Several of these were only tried with simulated devices. :ref:`What was not tried on a real
print yet` has the list: stay near the printer the first time you use them.

To set Meepearl up, start with :doc:`requirements`. It is of intermediate difficulty: you
open the printer and wire a Raspberry Pi to its controller board, unless Meepearl can
drive your printer over the network. To print, and for each task in a few steps, see :doc:`how-to`.

.. toctree::
   :hidden:

   supported-printers
   requirements
   hardware-setup
   flash-the-card
   install
   setup-script
   first-visit-and-first-print
   how-to
   screens
   password-and-settings
   https
   internet
   network-printing
   sdcp-clients
   network-folder
   home-assistant
   homekit
   mobile-apps
   mqtt
   robots
   cameras
   configuration
   commands
   errors
   troubleshooting
   upgrading-and-uninstalling
   glossary
   contributing

.. |Screenshot| image:: /_static/screenshot.png
   :alt: The web interface of Meepearl
