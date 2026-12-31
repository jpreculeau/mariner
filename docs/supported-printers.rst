Supported Printers
==================

The community of `Mariner <https://github.com/mariner3d/mariner>`_, on which Meepearl is
built, has confirmed that these printers work with Mariner:

- Anycubic Photon
- Elegoo Mars
- Elegoo Mars Pro
- Elegoo Mars 2
- Elegoo Mars 2 Pro
- Elegoo Mars 3
- Elegoo Saturn
- Phrozen Sonic Mighty 4K
- Phrozen Sonic Mini 4K
- Creality LD-002H
- Creality LD-002R
- Voxelab Proxima
- Peopoly Phenom L
- EPAX E10/X10

Meepearl speaks to them with what it takes from Mariner, so they should work with it too, but
they were not tried again. Meepearl itself was only tried on an Elegoo Saturn S, wired to a
Raspberry Pi.

More printers with a ChiTu board probably work without any changes to the software. Tell us
how it went if you use Meepearl with one, whether it is in this list or not!

Printers reached over the network
---------------------------------

Meepearl can also speak to a printer that has a network connection of its own, with no
cable between the two. **This has not been tried on a real printer yet**: the exchanges follow
the published protocol and are checked against a simulated printer. Stay near yours for the
first print, and tell us how it went.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Protocol
     - ``link``
     - Printers
   * - SDCP v3
     - ``"sdcp"``
     - Those whose maker says that they speak SDCP version 3.0.0, on port 3030. Besides ``.ctb`` files, Meepearl
       takes ``.goo`` ones, the format of ELEGOO's networked printers. This was checked on files made by UVtools,
       not on one made by ELEGOO's slicer, nor on a printer yet
   * - Odyssey
     - ``"odyssey"``
     - Those that run `Odyssey <https://github.com/Open-Resin-Alliance/Odyssey>`_, the open firmware of
       the Open Resin Alliance, on port 12357. They print ``.sl1`` files, and Meepearl then takes these alone
   * - Prusa SL1 and SL1S
     - ``"prusa_sl1"``
     - Those of Prusa, through their own network interface. The SL1 prints ``.sl1`` files, and the SL1S
       ``.sl1s`` ones: slice for yours. The password their
       screen shows with the network settings is given in the page's settings: it is kept in the state folder,
       never shown again, and only proved to the printer, not sent. A print may wait there for somebody to pour the
       resin, and one that is paused has to be resumed before it can be stopped

Choose it in the page's settings (see :doc:`screens`) or in :doc:`the configuration file
<configuration>`. Then:

- the printer prints from its own memory. Meepearl sends it the file first, which takes from
  seconds to minutes; the home page shows how far it is, and the upload can be given up. The print
  starts once the whole file is there, if the printer still says that it is at rest;
- the layer under way is the one the printer tells;
- the printer must be on the local network: another address is not spoken to. Give it a fixed
  address in your router;
- Meepearl does not restart it, and does not show its camera.

Others are **only watched**: what is known of how they are spoken to is enough to say what they
do, not to be sure of what a command leads to. The page shows the print under way, and has no
button to start, pause or stop it, nor to send a file.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Printer
     - ``link``
     - What Meepearl shows
   * - Elegoo Saturn 3 Ultra, with the first SDCP
     - ``"sdcp_first"``
     - The state, the file and the layer
   * - Creality Halot
     - ``"halot"``
     - The state, the file and the layer. It wants the password set on its screen, given in the page's settings.
       That printer has it sent in a form anyone on your network can undo: choose one used nowhere else
   * - Anycubic with Wi-Fi
     - ``"anycubic"``
     - The state, the file and, where the numbers it gives agree with one another, the layer

Printer profiles
----------------

A profile says what is true of every printer of one model. Meepearl comes with one
for most of the printers above, in the folder ``meepearl/profiles`` of its
repository, one file for each model; choose yours in the page's settings, or add it
there (see :doc:`screens`). A file looks like this:

.. code-block:: toml

   brand = "ELEGOO"
   model = "Saturn S"
   resolution = "4098x2560"
   xyz_size = "196.704x122.88x210"
   vat_ml = 500
   sources = ["https://example.com/the-page-that-says-so"]

- ``brand`` and ``model``: the names slicers show, 64 characters at most each;
- ``resolution``: the pixels of the screen, as the slicer writes them in its files;
- ``xyz_size``: the build volume in millimetres;
- ``vat_ml``: how many millilitres of resin the vat holds. Left out where it is
  not known;
- ``built_in``: what the printer has of its own, among ``"heater"``, ``"fan"`` and
  ``"light"``, as in ``built_in = ["heater"]``. Left out where there is none. Meepearl then
  asks for nothing about it in its link to Home Assistant. It does not switch it: no
  documented way to do that is known;
- ``sources``: the ``https`` addresses where these figures can be checked. Meepearl
  never opens them.

Nothing else can be in it: a profile changes no other setting.

To have yours come with Meepearl, open a pull request that adds its file, named
after the brand and the model (``elegoo-saturn-s.toml``). Each figure must be found
at one of its ``sources``: the maker's page or manual, or the printer profiles of a
slicer. For the vat, which makers seldom say, a measurement up to its MAX line will
do, if a comment in the file says that it is one. A figure that cannot be checked is
left out.

Next: :doc:`requirements`.
