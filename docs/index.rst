Welcome to the Meepearl documentation!
======================================

Meepearl gives full network access to resin printers with a ChiTu board. It also
offers other services, which fit into the course of a print to make life easier.

For printers that are on the network already, it runs the equipment of the printer
and what stands around it, to make printing easier.

The `boards of ChiTu <https://www.chitusystems.com/>`_ are in the printers of many
brands, such as Elegoo and Phrozen.

|Screenshot|


Features
--------

Meepearl provides the following features:

- Wide range of :ref:`supported MSLA 3D printers <Supported Printers>`.
- Web interface with support for both desktop and mobile, behind a
  :doc:`password <password-and-settings>`.
- Upload files to be printed through the web UI over WiFi!
- :ref:`Network printing <Network Printing>`: send files straight from your
  slicer over the network. Speaks SDCP v3.0.0, so Lychee Slicer and ChiTuBox
  discover and drive Meepearl as if the printer had network support built in, plus
  native support for UVtools.
- Remotely check print status: progress, current layer, time left.
- Remotely control the printer: start prints, pause/resume and stop.
- Browse files available for printing.
- Inspect ``.ctb``, ``.cbddlp``, ``.fdg`` and ``.photon`` files, and ``.sl1`` and ``.sl1s`` ones for the printers that print them: including
  image preview, print time, slicing settings and other metadata.

To set Meepearl up, start with :doc:`requirements`. To print, and for each task in a few steps,
see :doc:`how-to`.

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
   home-assistant
   homekit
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
