Running the set-up script
=========================

By the end of this page the board will show the printer a USB drive, will use
its serial port to talk to the printer, and Meepearl will be running with the
password you chose. The package ships a script, ``mariner3d-setup-pi``, that
does all of it; the end of the page gives the same steps by hand.

Before you run it
-----------------

* The package is installed (:doc:`install`). The script comes with it: if the
  terminal answers ``command not found``, the package is not installed.
* The board runs Raspberry Pi OS or Armbian. On any other system the script
  stops at its first part, the drive and the serial port, and says the platform is
  not supported; ``--force`` makes it go on as for a Raspberry Pi, at your own risk,
  and it stops again if there is no ``config.txt`` in the boot folder. On an ordinary
  computer, or with the ``.rpm``, make the folder of the files, ``sudo install -d -o
  mariner -g mariner /mnt/usb_share``, then type ``sudo mariner3d-setup-pi --only
  password``: the script asks for the password and starts Meepearl.
* You have a password in mind: at least 14 characters, not shown as you type.
  The script asks for it. A few words make a good one.
* You are in a terminal. The password is typed at a terminal, and an ``ssh``
  session is one. If you give a command to ``ssh`` in place of opening a
  session, use ``ssh -t``, which asks for a terminal:

  .. code-block:: console

     $ ssh -t <account>@<name>.local sudo mariner3d-setup-pi

  Without a terminal the script stops before it changes anything, and says so.

Automated setup
---------------

In the ``ssh`` session, type:

.. code-block:: console

   $ sudo mariner3d-setup-pi

``sudo`` asks for the password of your account. The script then does, in this
order:

#. **The drive and the serial port.** It adds the lines that turn on the USB
   gadget and the serial port to the boot files, makes the file ``/piusb.bin``
   (2048 MB, the drive the printer sees) and the folder ``/mnt/usb_share``,
   turns on the ``mariner-usb-gadget.service`` unit, and stops the board using
   its serial port as a console. It picks the right files for a Raspberry Pi
   or for Armbian, and the right boot folder (``/boot/firmware`` or ``/boot``);
   on a Raspberry Pi 3A+ it uses peripheral mode.
#. **The password.** It asks for Meepearl's password, twice: at least 14
   characters, not shown as you type.
#. **The start.** It starts Meepearl, and switches it on for every start of the
   board. It then gives the address to open.

It writes a line for each thing it does. These are examples of the first
lines; other lines of the same kind follow, one for each change:

.. code-block:: console

   [mariner-setup] platform: Raspberry Pi (<model of the board>)
   [mariner-setup] boot partition: <folder of the boot files>
   [mariner-setup] backed up <file> -> <file>.mariner.bak
   [mariner-setup] added to <file>: <line added>
   [mariner-setup] creating /piusb.bin (<size> MB)

Making the drive takes a while: ``dd`` shows a counter of what it has written
so far. Do not interrupt it. At the first run the script may also print
``couldn't start mariner-usb-gadget.service now``, as in the line below. That
is normal: the boot files are read only when the board restarts, and the
restart that ends this page applies it:

.. code-block:: console

   [mariner-setup] couldn't start mariner-usb-gadget.service now — a reboot will apply it (see: journalctl -u mariner-usb-gadget.service)

Then the password:

.. code-block:: console

   [mariner-setup] Choose Meepearl's password: at least 14 characters, typed twice, not shown.
   New password for Meepearl:
   Again:

The password is typed to Meepearl itself: it does not pass through the script.
Meepearl then says that the password was set, and that every browser that was
signed in has to sign in again:

.. code-block:: console

   The password was set (in <folder>).
   Every browser that was signed in has to sign in again.

Other lines, from the programs the script runs, may come before the end. The
script ends with these two:

.. code-block:: console

   Meepearl is running: open <address> from a computer or phone on this network (the browser warns once about the certificate) and sign in with the password you chose.
   Reboot to apply the boot-time changes: sudo reboot

The first one is a single line: it reminds you of the browser's warning, and of
the password to sign in with. ``<address>`` is the address of the page:
``https://<name>.local:5443/``, with the name of the board you gave in the
Imager. The script takes the port from Meepearl's own settings, so it says the
one you set. The same address with ``http`` and port 5000
(``http://<name>.local:5000/``) sends the browser on to it. The next page opens
it.

Restarting
~~~~~~~~~~

The boot files changed, and the board reads them only when it starts. Restart
it:

.. code-block:: console

   $ sudo reboot

The ``ssh`` session ends. Wait a minute or two, then open a new one with the
same ``ssh`` command as before. Once the board is back, the printer sees the
drive, and Meepearl is running.

A dry run
~~~~~~~~~

To see what the script would do before it does it, add ``--dry-run``:

.. code-block:: console

   $ sudo mariner3d-setup-pi --dry-run

Nothing is asked and nothing is changed: each change is printed as it would be
made, in a line that begins with ``[dry-run]``, such as:

.. code-block:: console

   [dry-run] append to <file>: <line>

The last line says ``Dry run: nothing was changed.``

The options you need
~~~~~~~~~~~~~~~~~~~~

.. code-block:: console

   $ sudo mariner3d-setup-pi --size 4096   # a 4 GB drive instead of 2 GB
   $ sudo mariner3d-setup-pi --only usb    # the drive and the serial port only
   $ sudo mariner3d-setup-pi --only password  # the password and the start only
   $ sudo mariner3d-setup-pi --help

* ``--size`` gives the size of the drive in megabytes, as a whole number. It
  counts only when the drive is made: once ``/piusb.bin`` exists, the script
  leaves it as it is. Choose it before the first run, and keep the room it
  takes in mind (see :doc:`requirements`).
* ``--only`` does one part. ``usb`` is the drive and the serial port,
  ``password`` is the password and the start; both run when ``--only`` is left
  out. ``certificate`` and ``firewall`` run only when asked for, as the section
  `Parts for the Internet`_ below says.
* ``--dry-run`` is above, ``--force`` is in `Before you run it`_, and ``--help``
  shows the usage. :doc:`commands` lists every option.

Running it again
~~~~~~~~~~~~~~~~

The script can be run again at any time: it does only what is not done yet.

* A line of a boot file that is there already is left alone, and the script
  says ``already present in <file>: <line>``.
* ``/piusb.bin`` is not made again (the script says that it already exists
  and that it is leaving it as it is), and the files on it are not touched.
* A password that is chosen is not asked again: the script says so, and that
  ``sudo mariner set-password`` changes it.
* Before it changes a file for the first time, it keeps a copy of it next to
  it, as ``<file>.mariner.bak``. That copy is never written over by a later
  run. To put a file back as it was, copy its backup over it:

  .. code-block:: console

     $ sudo cp /boot/firmware/config.txt.mariner.bak /boot/firmware/config.txt

  This undoes what the script added to ``config.txt``: after the next restart
  the printer no longer sees the drive, and the serial port is no longer
  turned on. Before Bookworm the folder is ``/boot`` in place of
  ``/boot/firmware``.

Parts for the Internet
~~~~~~~~~~~~~~~~~~~~~~

Two more parts are never done unless you ask for them with ``--only``, once the
password is chosen. Neither is needed to use Meepearl at home.

* ``--only certificate`` gets a certificate from Let's Encrypt for the name you
  reach Meepearl by from the Internet, on Debian 13 (trixie) or Raspberry Pi OS
  based on it. See :ref:`A certificate from Let's Encrypt`.
* ``--only firewall`` puts a firewall on this computer for the Internet: from
  addresses that are not local, Meepearl's page alone answers. It is put on for
  5 minutes as a trial, and kept with ``--only firewall --confirm`` from a new
  ssh session; see :ref:`A firewall for the Internet`.

``--check`` changes nothing: ``sudo mariner3d-setup-pi --check`` only looks at
what is left to do to be reached from the Internet. See :ref:`Checking from this
computer`. What the script refuses, and why, is in :ref:`What the script
refuses`.

Doing the same by hand
----------------------

The script does nothing that you cannot do yourself. These are its steps, to
type if you prefer to or if the script stops on your board. Each one is the
same as the script's, and the script is the one to follow when they differ.

.. note::
   The package includes a ``mariner-usb-gadget.service`` systemd unit that
   handles loading ``g_mass_storage`` at boot. If you previously followed the
   manual instructions and used ``/etc/rc.local``, delete the
   ``modprobe g_mass_storage`` line from it: the unit handles that now.

USB Gadget Setup
~~~~~~~~~~~~~~~~

In order to make the printer see the files uploaded to Meepearl, we need to
set up the `USB Gadget driver
<https://www.kernel.org/doc/html/latest/driver-api/usb/gadget.html>`_ as a Mass
Storage device. This section will guide you through that process.

Raspberry Pi OS
^^^^^^^^^^^^^^^

Keep a copy of each file before changing it, as the script does. The ``-n``
leaves a copy that is there already: it is the file as it first was. (Before
Bookworm the files are in ``/boot``.)

.. code-block:: console

   $ sudo cp -n /boot/firmware/cmdline.txt /boot/firmware/cmdline.txt.mariner.bak
   $ sudo cp -n /boot/firmware/config.txt /boot/firmware/config.txt.mariner.bak

A mistake in ``cmdline.txt`` can keep the card from starting, which is why the
copy matters. To change a file, open it with ``sudo nano <file>``; Ctrl+O then
Enter saves it, and Ctrl+X quits.

Enable the USB gadget driver by adding a line to ``/boot/firmware/config.txt``
(or ``/boot/config.txt`` before Bookworm).

For a Pi 3A+, the port requires explicit peripheral mode since it does not
support auto-sensing OTG:

.. code-block:: text

   dtoverlay=dwc2,dr_mode=peripheral

For any other model, such as a Zero W, a Zero 2 W or a 4B:

.. code-block:: text

   dtoverlay=dwc2

Put the line before any section header of the file such as ``[pi4]``, or under
``[all]``: a line under the header of one model applies to that model only.

Enable the dwc2 kernel module by adding the following to
``/boot/firmware/cmdline.txt`` (or ``/boot/cmdline.txt`` before Bookworm) just
after ``rootwait``. The file is one line: keep it so. If the line has no
``rootwait``, the module goes at the end of the line, as the script does.

.. code-block:: text

   modules-load=dwc2

Armbian
^^^^^^^

Add the overlay and module load to ``/boot/armbianEnv.txt``:

.. code-block:: text

   overlays=dwc2
   extraargs=modules-load=dwc2

If an ``overlays=`` or ``extraargs=`` line already exists, append the value to
it, after a space, rather than adding a duplicate line.

.. note::
   USB gadget support requires OTG-capable hardware. Not all Armbian boards
   support ``dwc2`` gadget mode — check your board's documentation.

Container file and mount point
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Create the FAT32 container file that the printer will see as a USB drive.
If ``/piusb.bin`` exists already, skip the next two commands: they would erase
the drive and the files on it. The ``count=`` value is in MB; use multiples of
1024 for whole gigabytes:

.. code-block:: console

   $ sudo dd bs=1M if=/dev/zero of=/piusb.bin count=2048
   $ sudo mkdosfs /piusb.bin -F 32 -I

Create the mount point:

.. code-block:: console

   $ sudo mkdir -p /mnt/usb_share

**Armbian only** — add an ``/etc/fstab`` entry so the container is mounted at
boot (replace ``<gid>`` with the numeric GID of the ``mariner`` group, which
you can find with ``getent group mariner | cut -d: -f3``):

.. code-block:: text

   /piusb.bin /mnt/usb_share vfat users,gid=<gid>,umask=002,utf8 0 2

On Raspberry Pi OS the ``mariner-usb-gadget.service`` unit handles the mount
via ``losetup`` directly; no fstab entry is needed.

Enabling the systemd unit
^^^^^^^^^^^^^^^^^^^^^^^^^

The package includes a ``mariner-usb-gadget.service`` unit that runs at boot
to set up the loop device, mount ``/piusb.bin``, and load ``g_mass_storage``.
Enable it once:

.. code-block:: console

   $ sudo systemctl enable --now mariner-usb-gadget.service

After a reboot the printer should see the contents of ``/mnt/usb_share``.

Setting up the serial port
~~~~~~~~~~~~~~~~~~~~~~~~~~

First, enable UART by adding this to ``/boot/firmware/config.txt`` (or
``/boot/config.txt`` before Bookworm)::

   enable_uart=1

In order for the Pi to communicate with the printer's mainboard over
serial, you also need to disable the Pi's console over the serial port:

.. code-block:: console

   $ sudo systemctl stop serial-getty@ttyS0
   $ sudo systemctl disable serial-getty@ttyS0

Lastly, take the console out of ``/boot/firmware/cmdline.txt`` (or
``/boot/cmdline.txt`` before Bookworm): delete this from it::

   console=serial0,115200

On Armbian the console is set in ``/boot/armbianEnv.txt``: if it has a line
``console=serial``, change it to ``console=display``. A board whose console is
on another serial port than ``ttyS0`` needs that port's own
``serial-getty@<name>.service`` disabled, in place of the one above.

The password and the start
~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl keeps its password in a folder of its own, and it is chosen before
Meepearl is started for the first time: otherwise whoever opens the page first
would choose it. Make the folder if it is not there yet, choose the password
(at least 14 characters, typed twice, not shown), then start Meepearl and switch
it on for every start of the board:

.. code-block:: console

   $ sudo install -d -o mariner -g mariner -m 0700 /var/lib/mariner
   $ sudo mariner set-password
   $ sudo systemctl enable --now mariner3d.service

The boot files are read only when the board starts: restart it.

.. code-block:: console

   $ sudo reboot

Next: :doc:`first-visit-and-first-print`.
