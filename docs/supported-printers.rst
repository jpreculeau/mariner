Supported Printers
==================

The following printers have been confirmed to work with mariner by our
community:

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

More printers probably work with mariner without any changes to the software.
Let us know if you succeed on using mariner with any other printers!

Printer profiles
----------------

A profile says what is true of every printer of one model. Mariner comes with one
for most of the printers above, in the folder ``mariner/profiles`` of its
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
  ``"light"``, as in ``built_in = ["heater"]``. Left out where there is none. Mariner then
  asks for nothing about it in its link to Home Assistant. It does not switch it: no
  documented way to do that is known;
- ``sources``: the ``https`` addresses where these figures can be checked. Mariner
  never opens them.

Nothing else can be in it: a profile changes no other setting.

To have yours come with Mariner, open a pull request that adds its file, named
after the brand and the model (``elegoo-saturn-s.toml``). Each figure must be found
at one of its ``sources``: the maker's page or manual, or the printer profiles of a
slicer. For the vat, which makers seldom say, a measurement up to its MAX line will
do, if a comment in the file says that it is one. A figure that cannot be checked is
left out.

Next: :doc:`requirements`.
