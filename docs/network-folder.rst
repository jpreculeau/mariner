A shared folder for your files
==============================

The folder of the printer's files can be shared on the local network: you open it from a
computer or a phone like any other shared folder, and copy sliced files into it. This is
optional, and off until you turn it on.

A file dropped there is treated like one sent from the page. Once it is whole, Meepearl writes
it out for the printer and announces it: its contents are checked, and Home Assistant and MQTT
are told that a file arrived. Nothing prints by itself. The folder is the printer's own: what
you rename or delete there is renamed or deleted for good, as on the page.

.. note::

   This was tried with a program that behaves like a computer, not yet with a Raspberry Pi and
   its printer.

.. contents:: On this page
   :local:
   :depth: 2

.. _help-network-folder-set-up:

Turning it on
-------------

Meepearl must be installed and its USB drive made (see :doc:`setup-script`). Then, in an
``ssh`` session on the board:

.. code-block:: console

   $ sudo meepearl-setup-pi --only share

The script installs Samba, the program that shares folders, if it is not there yet. It then
asks for the password of the shared folder, twice, without showing it. Samba reads it directly:
the script never sees it. Take at least 12 characters, and not Meepearl's password: computers
and phones keep this one.

A Samba that the script installed answers the local network alone, over IPv4: it opens no IPv6
port, and an address that is not local gets no answer. A Samba that was
there before keeps its own settings: it refuses this folder to those addresses, but still
answers them. Keep a firewall in that case, such as :ref:`Meepearl's <A firewall for the
Internet>`.

At the end, the script gives the addresses of the folder. If ``/etc/samba/smb.conf`` already
shares this folder in your own way, the script says so and changes nothing.

.. _help-network-folder-open:

Opening it
----------

The user name is ``meepearl``, and the password is the one you have just chosen. ``<name>`` is
the host name of the board.

* Windows: in the address bar of File Explorer, type ``\\<name>.local\meepearl``.
* Mac: in the Finder, menu *Go*, then *Connect to Server*, type
  ``smb://<name>.local/meepearl``.
* Linux: in the file manager, where it takes an address (*Other Locations* or *Network*), type
  ``smb://<name>.local/meepearl``.
* iPhone or iPad: in the Files app, tab *Browse*, button *⋯*, then *Connect to Server*, type
  ``smb://<name>.local/meepearl``.

Copy a sliced file there, into a folder if you like. The list of the page **Files** refreshes
every ten seconds. While the file is being copied, it is listed as **Not printable**, and
cannot be printed. It is announced a few seconds after the end of the copy; during a print
Meepearl looks less often, and this can take a minute.

What differs from the page
--------------------------

* The folder refuses the files that slicers and modelling programs make and that Meepearl does
  not print: ``.stl``, ``.3mf``, ``.gcode``, ``.zip`` and the like. The computer says, in its
  own words, that the file cannot be copied. One that was on the drive before stays there, but
  the folder does not show it. Any other kind, a text file for example, is accepted: the page
  lists it as **Not printable**.
* A name with an apostrophe is accepted by the folder, though the printer cannot be given it
  and the page refuses it. The file is listed as **Not printable**: rename it.
* A copy that is cut short leaves the start of the file. It is announced like any other, then
  reported as a file that needs a look: copy it again.
* A file deleted, then copied again unchanged right away, is not announced: Meepearl takes it
  for a file that was moved.
* A Mac leaves its own files beside yours, ``.DS_Store`` and ``._model.ctb``. The page does
  not list them.
* A file renamed or moved there is a new file for the history: the count of its prints does
  not follow it, as it does from the page.

What not to do
--------------

.. warning::

   From this folder, do not delete, rename or replace the file that is being printed. The page
   refuses to; the folder cannot. A printer that reads the file from the drive would lose the
   print.

Do not forward a port of the router to this folder: it is made for the local network only.

.. _help-network-folder-password:

Changing the password
---------------------

.. code-block:: console

   $ sudo smbpasswd meepearl

The command asks for the new password twice. Computers and phones that kept the old one will
ask for the new one.

Turning it off
--------------

.. code-block:: console

   $ sudo meepearl-setup-pi --only share --undo

The folder is no longer shared, and its password is removed, unless Samba already had an account
``meepearl``. The files stay.

A Samba that the script installed is stopped, unless you have given it another share or another
account since: it then keeps running, for local IPv4 addresses only. ``sudo apt remove samba``
removes it. If you install Samba again for a use of your own, what keeps it to the
local network is still there. To take it away, remove the line
``include = /etc/samba/meepearl.conf`` from ``/etc/samba/smb.conf``, then the files
``/etc/samba/meepearl.conf`` and ``/etc/systemd/system/smbd.service.d/meepearl.conf``, switch
Samba on with ``sudo systemctl enable smbd.service``, and restart the board. A Samba that was there before keeps running as before.

.. _help-network-folder-trouble:

If the folder does not work
---------------------------

.. rubric:: The name is not found

Use the numeric address in its place, such as ``\\192.168.1.20\meepearl`` or
``smb://192.168.1.20/meepearl``. The script gives it at the end: run it again to see it, it
asks for nothing.

.. rubric:: The computer is refused, sometimes before any password is asked

The folder answers local addresses only. By its name, a computer can try the board's Internet
address (IPv6) first, which is not local. Use the numeric address here too. A computer that has
no IPv4 address cannot open a folder served by the Samba that the script installed.

.. rubric:: The password is refused

The user name is ``meepearl``, not the name of your account, and the password is not Meepearl's.
Windows sometimes puts the name of the computer in front: type ``.\meepearl`` then. If that
fails, choose another password (`Changing the password`_).

.. rubric:: The file is there, but is not announced

Check its extension: the page lists every file, but only those your printer prints are
announced. Then see what Meepearl's log says of the folder:

.. code-block:: console

   $ sudo journalctl -u meepearl.service | grep "folder"

Each file announced has a line with ``A file was put in the folder``. A line with ``The folder
of the files is not looked at`` gives the reason why Meepearl cannot read the folder.

.. rubric:: Something else

Samba says whether it is running, and whether its settings are valid:

.. code-block:: console

   $ systemctl status smbd.service
   $ testparm -s

For slicers that send a file themselves, without a folder, see :doc:`network-printing`.
