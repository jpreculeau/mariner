Network Printing
================

Meepearl can receive files and commands from external slicer tools over the
network. This lets you send a sliced model directly from your desktop to the
printer without opening the Meepearl web interface.

The feature is built on a **provider** system: each supported tool gets its own
endpoints speaking the protocol that tool expects. A provider either adds
routes to Meepearl's own web port, or runs its own listeners when the protocol
dictates its ports. Both providers are enabled by default. Either can be
switched off in the page, under **Settings**, **Files**, **Slicers**, or in
``/etc/mariner/config.toml``, after which Meepearl must be restarted. What was chosen
in the page comes before the file:

.. code-block:: toml

   [uvtools]
   enabled = false

   [sdcp]
   enabled = false

Unlike the web interface, both act without Meepearl's password, which slicers cannot
give, for whoever reaches them on the local network: switch off the one you do not
use. From the Internet, both refuse.

.. contents:: On this page
   :local:
   :depth: 2


Supported Providers
-------------------

UVtools
~~~~~~~

`UVtools <https://github.com/sn4k3/UVtools>`_ is a popular MSLA/DLP slicer
utility with built-in support for sending files to remote printers. Meepearl
exposes a set of endpoints that UVtools can talk to natively.

Configuring UVtools
^^^^^^^^^^^^^^^^^^^

1. Open **UVtools > Settings > Network**.
2. Click the **+** button to add a new remote printer.
3. Fill in the fields:

   :Name: Any label you like (e.g. ``Meepearl``).
   :Host: The IP address or hostname of your Meepearl instance.
   :Port: The port Meepearl listens on: ``5000`` on a packaged install, as
      set in ``/etc/mariner/config.toml``, and ``5050`` when no
      configuration file sets one.
   :Extensions: ``ctb;cbddlp;fdg;photon``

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

Once configured, open a sliced file in UVtools and use **File > Send To >
<your printer name>**. UVtools uploads the file directly to Meepearl's file
storage. Hold **Shift** while clicking the menu item to upload *and*
immediately start printing.

You can also use the other operations (pause, resume, stop) from the same
menu when a print is running.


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

Meepearl keeps no record of past prints on its own, so the provider builds one
by watching the printer. A task opens when a print is first observed running
and closes when the printer goes idle. Each task carries the model preview
Meepearl already renders for the web interface, served from the same port as
the rest of the service, so clients that show a job history display the model
image alongside it.

History is written to disk as JSON and bounded to the most recent entries, so
it survives a restart without growing without limit.

Two things follow from history being observation driven:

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
   (``directory`` under ``[state]``, ``/var/lib/mariner`` by default), so it
   outlives a restart. Set ``history_path`` to keep it elsewhere.

The mainboard ID is derived from the host's machine-id so it stays stable
across restarts, which is what lets clients remember the printer. Pin
``mainboard_id`` if you need a specific value.

.. note::
   Ports 3000 and 3030 are fixed by the protocol: clients assume them and the
   discovery reply carries no port number. If either port is already in use,
   Meepearl logs an error and continues serving the web interface normally.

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
