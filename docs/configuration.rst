Configuration reference
=======================

Meepearl's settings are written in one small text file, and every
setting has a default when the file leaves it out. This page
lists them all: the name of each setting, its default, what it does, and which values it
accepts. Most installations never need
to change any of them: the pages about :doc:`HTTPS <https>`, :doc:`the
Internet <internet>`, :doc:`network printing <network-printing>` and
:doc:`the password and the page's own settings <password-and-settings>` say
which ones to change, and when.

How the file is written
-----------------------

The file is in the TOML format. A few lines show nearly all of it:

.. code-block:: toml

   # A line that starts with a hash is a comment: Meepearl ignores it.
   log_level = "INFO"            # text goes in double quotes
   [http]                        # a section: its settings follow it
   port = 5000                   # a number is written as it is
   allowed_hosts = ["printer.example.org", "meepearl.home"]   # a list
   [https]
   enabled = true                # yes or no is written true or false

Settings that belong to a section (``[http]``, ``[https]`` and so on) are
written under the line that names it. The few that belong to none are written
at the top of the file, before any section. On this page a setting of a
section is named with its section in front, as in ``[http] port``.

Where the settings are kept
---------------------------

Where Meepearl is installed from the package, it reads
``/etc/meepearl/config.toml``. To change a setting, edit that file:

.. code-block:: console

   $ sudo nano /etc/meepearl/config.toml

Files named ``*.toml`` in ``/etc/meepearl/config.d`` are read after it, in the
order of their names: ``10-first.toml`` before ``20-second.toml``. Each one
changes only what it sets, setting by setting; the rest stays as the
earlier files left it. A list or a text that a later file sets takes the
place of the earlier one whole. The folder and each file in it must belong to
root, and nobody else may be able to write to them; a name that starts with
a dot, or that does not end in ``.toml``, is not read. The certificate part
of :doc:`internet` leaves its settings in a file of this folder.

Where Meepearl is run by hand, and not as a service, it reads the first of
``config.toml`` in the folder it is run from, ``~/.meepearl/config.toml`` in
the home of the account it runs as, and ``/etc/meepearl/config.toml``. The
files of ``config.d`` are read only after ``/etc/meepearl/config.toml``. The
commands such as ``sudo meepearl set-password`` act for the service: they read
``/etc/meepearl/config.toml``, then the files of ``config.d``, and no other.

A file that is not right
------------------------

A file of ``config.d`` that Meepearl cannot use (it belongs to someone else,
anyone can write to it, it is a link, or it is not valid TOML) is passed over
and Meepearl starts with the rest. The log says so at the start, in a line
that begins with "Configuration:", and :doc:`troubleshooting` shows how to
read it. ``/etc/meepearl/config.toml`` itself has to be valid TOML: if it is
not, Meepearl stops at once, and the service starts it again every few seconds,
only for it to stop again. Its log (``journalctl -u meepearl -e``) then shows each
time, just above systemd's lines about the stop, a
line saying what is wrong: most often ``TomlDecodeError``, with the line and
column of the mistake. Fix it, then run ``sudo systemctl restart meepearl``.

How a value of the wrong type is handled depends on the setting. Where an entry
below says that the value is passed over or that another value is used, Meepearl takes
the default, and says so in the log at the
start, so that a mistake does not go unnoticed. The others are not checked as
closely: write numbers as numbers and true or false without quotes, and a list
in square brackets. Otherwise the value may be misread silently:
``history_enabled = "false"``, in quotes, keeps the history on. An unreadable
``[printer] baudrate`` leaves the printer out of reach. An unreadable number
under ``[sdcp]`` keeps the SDCP interface from starting. An unreadable
``[http] port`` keeps Meepearl from starting.

Taking a change into account
----------------------------

Meepearl reads the files once, when it starts. After a change, restart it:

.. code-block:: console

   $ sudo systemctl restart meepearl

A few settings can also be changed from Meepearl's own page once signed in
(``printer_display_name``, ``printer_profile``, ``printer_link``,
``uvtools_enabled``,
``sdcp_enabled``, ``assume_printer_off``, ``adhesion_check``, ``stir_before_print``, ``stir_after_hours``, ``octoprint_enabled`` and ``printer_later``, which has the page
no longer ask which printer this is), as
:doc:`password-and-settings` explains. What is changed there is kept in the state folder and comes before the files. Of
those, ``uvtools_enabled`` and ``sdcp_enabled`` are read when Meepearl starts:
changed from the page, they go on with the old value until Meepearl is
restarted, and the log names them. The page offers to restart Meepearl where it
runs as a service. A certificate renewed by a program of its own is taken
within seconds, without a restart (see :doc:`https`).

The settings
------------

Each table below gives the setting, its default, and
what it does. Where the file the package installs gives a setting another
value than that, the entry says so. The sections come in the order of that
file.

Outside any section
~~~~~~~~~~~~~~~~~~~

Written at the top of the file, before the first section.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``files_directory``
     - ``"/mnt/usb_share"``
     - The folder the files to print are kept in: files sent from the web page or from a slicer land here, and the page lists them. It is usually the folder shared to the printer through the USB gadget.
   * - ``log_level``
     - ``"INFO"``
     - How much Meepearl writes in its log: one of ``"DEBUG"``, ``"INFO"``, ``"WARNING"``, ``"ERROR"`` or ``"CRITICAL"``, in capitals or not. Any other value gives ``"INFO"``.

The [printer] section
~~~~~~~~~~~~~~~~~~~~~

How Meepearl talks to the printer. See :doc:`hardware-setup` for the wiring.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[printer] display_name``
     - not set
     - The name shown for the printer on the print status, and the model name network clients show unless ``[sdcp] machine_name``, or a model chosen in the page's settings, says otherwise. Useful with several printers, each with its own Meepearl. It can also be set from the page, which then wins; emptied there, the file's value is back.
   * - ``[printer] serial_port``
     - ``"/dev/serial0"``
     - The serial port the printer's mainboard is wired to. The default is right on a Raspberry Pi wired as in the hardware set-up.
   * - ``[printer] baudrate``
     - ``115200``
     - The speed of the serial link, as a whole number. Change it only for a printer that uses another speed.
   * - ``[printer] link``
     - ``"serial"``
     - How Meepearl reaches the printer: ``"serial"`` by the serial port above, or over the network, ``"sdcp"``, ``"odyssey"``, ``"prusa_sl1"``, ``"sdcp_first"``, ``"halot"`` or ``"anycubic"`` (see :ref:`Printers reached over the network`). It can also be set from the page, which then comes first. With another value, the printer is taken for one that does not answer, and the log says so.
   * - ``[printer] address``
     - not set
     - The name or the IP address of a printer reached over the network, with neither ``http://`` nor port. It must be on the local network.

The [http] section
~~~~~~~~~~~~~~~~~~

Where Meepearl's page is served, and what it accepts. Names and addresses are explained in :doc:`internet` and :doc:`https`.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[http] host``
     - ``"0.0.0.0"``
     - The address Meepearl listens on. ``"0.0.0.0"`` means every address of this computer: use it only on a network you trust.
   * - ``[http] port``
     - ``5050``
     - The TCP port Meepearl listens on, for the page and for slicers. Meepearl is not allowed to use a port below 1024. The file Meepearl installs sets ``5000``: with the file as installed, the page is at port 5000, not 5050. Where the page is served over HTTPS, browsers are sent on to ``[https] port``.
   * - ``[http] allowed_hosts``
     - ``[]``
     - Names Meepearl answers to, besides its IP address and the names of a local network. Needed only to reach it under another name, given without a port. A single text instead of a list counts as a list of one; ``"*"`` allows any name.
   * - ``[http] allowed_origins``
     - ``[]``
     - Addresses at which Meepearl's page is served when a relay (nginx, Caddy) stands in front of it and asks under another name, port or scheme than the browser used. Each is written as the browser shows it, scheme included, as in ``"https://printer.example.org"``.
   * - ``[http] max_upload_size_mb``
     - ``2048``
     - The largest file accepted, in megabytes, from the page and from slicers alike. It has to be a whole number above zero: anything else is passed over, 2048 is used, and the log says so.
   * - ``[http] spool_directory``
     - ``"/var/tmp"``
     - Where a file is kept while it arrives, before it is put in the files folder. It has to be on a drive: in ``/tmp``, which is held in memory on many systems, a large file would not fit.

The [cache] section
~~~~~~~~~~~~~~~~~~~

What Meepearl works out about files is kept here between two requests.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[cache] directory``
     - ``"/var/cache/meepearl"``
     - Where Meepearl keeps what it works out about files, such as their details and thumbnails. It is emptied at each start.

The [https] section
~~~~~~~~~~~~~~~~~~~

Meepearl serves its page over HTTPS by itself. :doc:`https` shows what the browser says and how to use a certificate of your own.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[https] enabled``
     - ``true``
     - Whether Meepearl serves its page over HTTPS. Only ``false`` switches it off, and only where something else already encrypts the connection. Anything that is neither true nor false leaves it on, and the log says so.
   * - ``[https] port``
     - ``5443``
     - The port of the HTTPS page, a whole number from 1 to 65535. Anything else is passed over, 5443 is used, and the log says so.
   * - ``[https] certificate``
     - not set
     - The path of a certificate of your own, in place of the one Meepearl makes for itself. It goes with ``key``: if only one of the two is given, Meepearl makes a certificate of its own and the log says so.
   * - ``[https] key``
     - not set
     - The path of the key of that certificate. Both files have to be readable by Meepearl's account, the key by nobody else.
   * - ``[https] strict_transport``
     - ``false``
     - Whether browsers are told to go to ``public_name`` over HTTPS alone, for a year from their last visit. See :ref:`HTTPS alone at the public name` before you switch it on. Anything other than ``true`` is taken for false, and the log says so.

The [internet] section
~~~~~~~~~~~~~~~~~~~~~~

What is kept for the local network, and how Meepearl is reached from the Internet. :doc:`internet` explains it all, and what is local.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[internet] local_networks``
     - ``[]``
     - Networks to take for local besides the usual ones, each as an address or a network such as ``"100.64.0.0/10"`` (the range a VPN of the Tailscale kind gives). An entry that is not a network is passed over, and the log says so.
   * - ``[internet] not_local``
     - ``[]``
     - Addresses or networks that are not local whatever they look like, for where the Internet arrives under a local address: a router that passes connections on under its own address, or a tunnel or relay on this computer (then ``"127.0.0.1"``). An entry that is not a network is passed over, and the log says so.
   * - ``[internet] host_commands``
     - ``false``
     - Whether someone who is signed in can stop or restart the computer from the Internet. Only ``true`` allows it; anything else is taken for false, and the log says so.
   * - ``[internet] public_name``
     - not set
     - The name Meepearl is reached under from the Internet, as in ``"printer.example.org"``, without ``https://`` or a port. Meepearl answers to it besides its address and local names. A value that is not a name is passed over, and the log says so.
   * - ``[internet] public_port``
     - ``443``
     - The port the router listens on for HTTPS, where it is not Meepearl's own: a whole number from 1 to 65535. Anything else gives 443, and the log says so.

The [state] section
~~~~~~~~~~~~~~~~~~~

What Meepearl keeps for itself from one start to the next.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[state] directory``
     - ``"/var/lib/meepearl"``
     - The folder where Meepearl keeps what must outlast a restart, for itself alone: the key that signs sessions, the password's hash, the settings changed from the page, the history of prints shown to slicers and on the page. The service is given the default folder. To run several instances on one computer, give each a folder of its own. :doc:`password-and-settings` says what is kept there.

The [uvtools] section
~~~~~~~~~~~~~~~~~~~~~

The interface UVtools sends files and commands to. It is not behind Meepearl's password, because slicers cannot give one: switch off what you do not use. See :doc:`network-printing`.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[uvtools] enabled``
     - ``true``
     - Whether the routes UVtools uses are served, on the port under ``[http]``, also when the page is served over HTTPS on another. Only ``true`` switches it on; anything else is off, and the log says so. The page's own settings come first, and a change made there waits for a restart.

The [sdcp] section
~~~~~~~~~~~~~~~~~~

The protocol Lychee Slicer and ChiTuBox speak. :doc:`network-printing` describes it, and :doc:`sdcp-clients` shows the clients. Nothing here is needed for it to work: each value only pins what a client shows.

Where the model of the printer is chosen in the page's settings (see :doc:`screens`), its brand, names, resolution and build volume come before those written here.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[sdcp] enabled``
     - ``true``
     - Whether the SDCP interface is served: discovery on UDP port 3000, and the WebSocket and uploads on TCP port 3030. Only ``true`` switches it on; anything else is off, and the log says so. The page's own settings come first, and a change made there waits for a restart.
   * - ``[sdcp] brand_name``
     - ``"CBD"``
     - The brand clients show for the printer, such as ``"ELEGOO"``.
   * - ``[sdcp] machine_name``
     - the printer's name, or Meepearl
     - The model name clients show, such as ``"Mars 3"``. Left out, it is the ``[printer] display_name``, or Meepearl where that is not set either.
   * - ``[sdcp] internal_machine_name``
     - empty: not sent
     - The bare model name, without the brand, that clients use to pick a picture of the printer. Left empty, the field is not sent.
   * - ``[sdcp] firmware_version``
     - empty: read from the printer
     - The firmware version to report. Left empty, Meepearl reads it from the printer.
   * - ``[sdcp] resolution``
     - empty: taken from a sliced file
     - The resolution of the screen, written ``"WIDTHxHEIGHT"`` as in ``"4098x2560"``. Left empty, it is taken from a sliced file in the files folder. Set, it also tells the page which files are for another printer.
   * - ``[sdcp] xyz_size``
     - empty: taken from a sliced file
     - The build volume in millimetres, written ``"XxYxZ"`` as in ``"143.43x89.6x175"``. Left empty, it is taken from a sliced file. Set, its width and depth also tell the page which files are for another printer.
   * - ``[sdcp] mainboard_id``
     - not set: made from the computer
     - The mainboard ID clients show as the serial number: 16 characters, 0 to 9 and a to f. It is sent as written: Meepearl does not check it. Left out, Meepearl makes one from the computer, which stays the same from one start to the next.
   * - ``[sdcp] optional_devices``
     - ``[]``
     - The hardware fitted to this machine that clients are told about: ``"x_motor"`` and ``"rotate_motor"`` are the ones Meepearl knows. What is not listed is left out of the report altogether.
   * - ``[sdcp] discovery_port``
     - ``3000``
     - The UDP port of discovery, a whole number. Clients assume 3000: change it only if you know yours do not.
   * - ``[sdcp] server_port``
     - ``3030``
     - The TCP port of the WebSocket and of uploads, a whole number. Clients assume 3030: change it only if you know yours do not.
   * - ``[sdcp] poll_interval_secs``
     - ``3.0``
     - How often Meepearl asks the printer for its state to report, in seconds (a decimal number is accepted). A state read less than two and a half seconds ago, for the page for instance, is reported without asking again.
   * - ``[sdcp] history_enabled``
     - ``true``
     - Whether Meepearl keeps the history of prints, which it shows to clients as past tasks and on the page, under History and as the last print. The history is kept, and fed by Meepearl's own look at the printer, even with ``[sdcp] enabled = false``. Write ``false`` to keep none: Meepearl then no longer knows, once it has restarted, that a printer which does not answer was printing, and does not say so before the computer is shut down.
   * - ``[sdcp] history_limit``
     - ``50``
     - How many of the most recent prints the history keeps, as a whole number: those the page lists and adds up. Anything but a whole number from 1 is passed over, 50 is used, and the log says so.
   * - ``[sdcp] history_path``
     - not set: kept in the state folder
     - The file the history is kept in, where you want it elsewhere. Left out, it is kept with what Meepearl keeps from one start to the next (see ``[state] directory``).

The [octoprint] section
~~~~~~~~~~~~~~~~~~~~~~~

Answers for the applications made for OctoPrint, so that they can follow a print: see :doc:`mobile-apps`.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[octoprint] enabled``
     - ``false``
     - Whether Meepearl answers these applications. Changed from the page's settings, where it takes effect at once, what the page says comes first.
   * - ``[octoprint] port``
     - ``5001``
     - The TCP port they are answered on, a whole number that no other part of Meepearl uses. It is over HTTPS where the page is. Anything else is passed over, 5001 is used, and the log says so.

The [resin] section
~~~~~~~~~~~~~~~~~~~

What the resin costs, so that the page can show what a print costs where its file says how much resin it uses. The cost is shown in the currency of the place the system locale names, or as a bare number where that is not known. Without a price, no cost is shown.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[resin] price_per_litre``
     - not set: no cost is shown
     - The price of a litre of resin, as a number above zero. The cost of a print is then its volume of resin times this price. Anything else is passed over, and the log says so.
   * - ``[resin] price_per_kg``
     - not set: no cost is shown
     - The price of a kilogram of resin, as a number above zero. The cost of a print is then its weight of resin times this price, and comes before the price per litre when both are set. Anything else is passed over, and the log says so.
   * - ``[resin] currency``
     - not set: taken from the system locale
     - The currency the cost is shown in, as an ISO 4217 code such as ``"EUR"`` or ``"GBP"``. Left out, it follows the place the system locale names (``fr_FR`` gives euros); where the currency of that place is not known, the cost is shown as a bare number. If the page shows a currency other than yours, such as pounds on a system left in ``en_GB``, write yours here.

The [follow] section
~~~~~~~~~~~~~~~~~~~~

How Meepearl follows a print when nobody looks at it. While the page is open or a slicer is connected, what they read is enough, and nothing more is asked of the printer. With no history (``[sdcp] history_enabled = false``), nothing is followed.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[follow] enabled``
     - ``true``
     - Whether Meepearl looks at the printer on its own. Write ``false`` for it to be asked its state only while the page is open or a slicer is connected: a print that ends while neither is there then has an unknown outcome, and one that ran with neither is not recorded.
   * - ``[follow] printing_secs``
     - ``5.0``
     - The seconds between two looks while a print is under way, from 3 to 10. The shorter it is, the closer to its end a print stopped on the printer's own screen can be told from one that completed. Anything else is passed over, and the log says so.
   * - ``[follow] idle_secs``
     - ``15.0``
     - The seconds between two looks while the printer is at rest, from 3 to 60, and never less than ``printing_secs``: a print started on the printer's own screen is noticed that much later. A printer that does not answer is asked less and less often, down to every 40 seconds. Anything else is passed over, and the log says so.

The [plate] section
~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[plate] stir_before_print``
     - ``0``
     - For how many minutes the plate stirs the resin before a print started from the page, up to 30; ``0`` for not at all (see :ref:`help-stir-first`). Changed from the page's settings, what the page says comes first; the question that comes before a print can say otherwise for that one. Only on a printer reached by its cable. Anything else is passed over, and the log says so.
   * - ``[plate] stir_after_hours``
     - ``0``
     - After how many hours of rest the resin is stirred before a print, up to 720; ``0`` for before each print. Counted since the last print or the last stirring by the plate; where that is not known, stirring is proposed. Of use only with ``stir_before_print`` (see :ref:`help-stir-first`). Changed from the page's settings, what the page says comes first. Anything else is passed over, and the log says so.
   * - ``[plate] stir_down_to_mm``
     - ``0.5``
     - How near the film the plate goes to stir the resin, in millimetres, from 0.5 to 3. Its speed was calculated for a plate of about 192 x 120 mm and usual resins: write more for a larger plate or a very thick resin. At 3 it does not go down slowly at all, for a printer that cannot; above 2.6, 3 is used. Above 0.5, the page no longer offers to go down to the film. Anything else is passed over, 3 is used, and the log says so.

The [adhesion_check] section
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Setting
     - Default
     - What it does
   * - ``[adhesion_check] enabled``
     - ``false``
     - Whether a print started from Meepearl is paused once, early on, in its supports, for you to see that it holds on the plate (see :doc:`screens`). Changed from the page's settings, what the page says comes first; the question that comes before a print can say otherwise for that one. Needs ``[follow] enabled`` and ``[sdcp] history_enabled``.
