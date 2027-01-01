Network Printing
================

Meepearl can receive files and commands from a slicer over the network: you
send a sliced model from your desktop straight to the printer, without opening
Meepearl's web interface. Both ways of doing so, UVtools and SDCP, come from
Mariner 2.

Each is a **provider**: a set of endpoints that speak the protocol a tool
expects. Both providers are enabled by default. Either can be switched off in
the page, under **Settings**, **Files**, **Slicers**, or in
``/etc/meepearl/config.toml``, after which Meepearl must be restarted. What was
chosen in the page comes before the file:

.. code-block:: toml

   [uvtools]
   enabled = false

   [sdcp]
   enabled = false

Slicers cannot give Meepearl's password, so both providers answer without it
to whoever reaches them on the local network: switch off the one you do not
use. Both refuse requests that come from the Internet.

To copy files into a shared folder instead, from a computer or a phone, see
:doc:`network-folder`.

.. contents:: On this page
   :local:
   :depth: 2


Supported Providers
-------------------

UVtools
~~~~~~~

`UVtools <https://github.com/sn4k3/UVtools>`_ is a utility for
MSLA/DLP print files that can send them to remote printers. Meepearl offers the
endpoints it expects.

Configuring UVtools
^^^^^^^^^^^^^^^^^^^

1. Open **UVtools > Settings > Network**.
2. Click the **+** button to add a new remote printer.
3. Fill in the fields:

   :Name: Any label you like (e.g. ``Meepearl``).
   :Host: The IP address or hostname of your Meepearl instance.
   :Port: The port Meepearl listens on: ``5000`` on a packaged install, as
      set in ``/etc/meepearl/config.toml``, and ``5050`` when no
      configuration file sets one.
   :Extensions: ``ctb;cbddlp;fdg;photon``, with ``;goo`` added for a printer that
      Meepearl reaches by SDCP v3 (see :doc:`supported-printers`)

4. Configure each operation as shown in the table below.
5. Toggle **Status** to **Enabled** and click **Save**.

.. list-table:: UVtools operation mapping
   :header-rows: 1
   :widths: 20 10 30

   * - Operation
     - Method
     - Request path
   * - UploadFile
     - ``POST``
     - ``uvtools/upload/{0}``
   * - PrintFile
     - ``GET``
     - ``uvtools/print/{0}``
   * - DeleteFile
     - ``GET``
     - ``uvtools/delete/{0}``
   * - PausePrint
     - ``GET``
     - ``uvtools/pause``
   * - ResumePrint
     - ``GET``
     - ``uvtools/resume``
   * - StopPrint
     - ``GET``
     - ``uvtools/stop``
   * - GetFiles
     - ``GET``
     - ``uvtools/files``
   * - PrintStatus
     - ``GET``
     - ``uvtools/status``
   * - PrinterInfo
     - ``GET``
     - ``uvtools/info``

``{0}`` is a placeholder that UVtools replaces with the filename at request
time.

.. note::
   ``PUT`` also works for UploadFile if you prefer it. The PausePrint,
   ResumePrint, and StopPrint paths optionally accept a trailing ``/{0}``
   (e.g. ``uvtools/pause/{0}``); the filename is accepted but ignored for
   those operations.

Using it
^^^^^^^^

Open a sliced file in UVtools and use **File > Send To > <your printer
name>**: UVtools uploads the file to Meepearl. Hold **Shift** while clicking the
menu item to upload *and* start printing at once.

The same menu has the other operations (pause, resume, stop) while a print is
running.


SDCP (Lychee, ChiTuBox)
~~~~~~~~~~~~~~~~~~~~~~~

SDCP (Smart Device Control Protocol) is the protocol ChiTu network-capable
mainboards speak natively. Meepearl implements the device side of **SDCP
v3.0.0**, so clients that support it (Lychee Slicer and ChiTuBox among them) discover and drive
Meepearl as though the printer had network support built in.

There is nothing to configure in the client: it finds the printer by
broadcasting on the local network. Slice, then use the client's send-to-printer
flow and pick the printer by name.

:ref:`Printing over SDCP` walks through that flow in Lychee Slicer, ChiTuBox
and DragonFruit Slicer, with screenshots of each step.

What it provides
^^^^^^^^^^^^^^^^

* **Discovery**: Meepearl answers the ``M99999`` UDP broadcast on port 3000
  with its name, model, and mainboard ID.
* **Control channel**: a WebSocket on port 3030 at ``/websocket`` carrying
  commands, live status, and printer attributes.
* **File transfer**: chunked uploads over HTTP on port 3030, verified with
  the MD5 the client sends.

Supported commands
^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 12 40

   * - Cmd
     - Operation
   * - 0 / 1
     - Refresh status / attributes
   * - 128
     - Start printing
   * - 129 / 130 / 131
     - Pause / stop / resume printing
   * - 192
     - Change printer name (applies until restart)
   * - 255
     - Terminate an in-flight file transfer
   * - 258 / 259
     - List files / batch delete
   * - 320 / 321
     - Print history and task details, with model thumbnails

Meepearl has no video nor time-lapse to give over SDCP: video stream (386) reports
that no camera exists, and time-lapse (387) reports failure. The commands to stop
feeding (132) and to skip preheating (133) are accepted, so that clients do not take
them for a failure, but do nothing.

Print history
^^^^^^^^^^^^^

Meepearl builds its history of prints by watching the printer, and it is the
same history that the page shows. A task opens when a print is first seen running and closes when the
printer goes idle. Each task carries the model preview that Meepearl already
renders for the web interface, so clients that show a job history display the
model's picture beside it.

Only the most recent tasks are kept (``history_limit``).

Because the history comes from watching the printer:

* Meepearl looks at the printer every few seconds, whether or not a client is
  connected or the page is open (see ``[follow]`` in :doc:`configuration`), so
  a print is recorded from its beginning to its end. One that ran while
  Meepearl was off is not recorded.
* A print stopped from Meepearl or from a client is recorded as stopped. One
  stopped on the printer's own screen cannot be told from a finished one over
  the serial link: a task that reached its last few layers is
  recorded as completed and anything that ended earlier as stopped. Where it
  cannot be told, as when the printer did not answer for a long time, the task
  says neither.

A task's thumbnail is left empty once its file is deleted, rather than
pointing at an address that would fail to load.

.. note::
   Meepearl reads the printer over a serial link that has no notion of the
   lift/drop phases SDCP models, so an active print always reports the
   ``EXPOSURING`` sub-status. Layer progress is derived from the print file,
   matching what the web UI shows.

Configuration
^^^^^^^^^^^^^

SDCP needs no configuration, but every value can be pinned in
``config.toml``. Where the model of the printer is chosen in the page's settings,
its brand, names, resolution and build volume come before those written here:

.. code-block:: toml

   [sdcp]
   enabled = true            # set false to turn the provider off entirely
   brand_name = "CBD"
   machine_name = "Mars 3"   # defaults to printer.display_name
   internal_machine_name = ""  # model without the brand, for the client's picture
   optional_devices = []     # "x_motor", "rotate_motor" if fitted
   firmware_version = ""     # read from the printer when empty
   resolution = "1440x2560"  # derived from a sliced file when unset
   xyz_size = "68.04x120.96x150"
   mainboard_id = ""         # 16 hex chars; derived from the host when unset
   discovery_port = 3000
   server_port = 3030
   poll_interval_secs = 3.0
   history_enabled = true    # set false to record no print history
   history_limit = 50        # most recent tasks kept
   history_path = ""         # defaults into the state directory

.. note::
   The history is kept with what Meepearl keeps from one start to the next
   (``directory`` under ``[state]``, ``/var/lib/meepearl`` by default), so it
   outlives a restart. Set ``history_path`` to keep it elsewhere.

The mainboard ID is derived from the host's machine-id so it stays stable
across restarts, which is what lets clients remember the printer. Pin
``mainboard_id`` if you need a specific value.

.. note::
   Ports 3000 and 3030 are fixed by the protocol: clients assume them and the
   discovery reply carries no port number. What happens when one of them is taken is in :ref:`Printing over SDCP`.

.. note::
   SDCP's own status polling only runs while a client is connected. It shares
   the serial link, and what is read on it, with the web interface.


How it works
------------

A provider does one of two things, depending on what its protocol demands.

Providers that can live on Meepearl's own web port register a Flask blueprint
under their URL prefix (``/uvtools/``). Providers whose protocol dictates its
own ports and transports, such as SDCP with its UDP discovery and WebSocket,
start their own listeners on a background thread instead. Either way the
provider translates between the external protocol and Meepearl's printer and
file management code.

Provider routes are exempt from CSRF protection so that headless HTTP clients
can call them without needing a browser session.

Uploaded files go to the same directory that the Meepearl web UI uses
(``/mnt/usb_share`` by default), so they appear in both the web file browser
and on the printer's USB drive.


Adding more providers
---------------------

The provider system is designed to be extended. To add support for a new tool,
create a module under ``mariner/server/providers/``, subclass
``NetworkPrintProvider``, and add an instance to the ``_providers`` list in
``mariner/server/providers/__init__.py``.

Which methods you implement depends on how the protocol works:

* **Routes on Meepearl's web port.** Implement ``register_routes()`` and add
  rules to the blueprint you are handed. It is registered under ``/<name>/``,
  exempted from CSRF, and excluded from the single-page-app fallback
  automatically. See ``providers/uvtools.py``.
* **Your own listeners.** Override ``provides_http_routes`` to return
  ``False`` and implement ``start()``, which is called once from the server
  entry point. See ``providers/sdcp/``.

``start()`` is deliberately not called at import time, so importing the app
(in tests, or under a WSGI loader) never binds a port. A provider that fails
to start is logged and skipped rather than taking the server down with it.
