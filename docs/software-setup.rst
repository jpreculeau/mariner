Software Setup
==============

Once your :doc:`hardware setup <hardware-setup>` done, you will have to:

1. Install Mariner 2
2. Setup the `USB Gadget driver
   <https://www.kernel.org/doc/html/latest/driver-api/usb/gadget.html>`_ so that
   the printer can see uploaded files
3. Enable the serial port so the Raspberry Pi can send commands to the printer

This section will guide you through those steps.

Installing Mariner 2
--------------------

There are several ways to install Mariner 2 depending on your platform.

Debian / Raspberry Pi OS (apt)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Download the ``.deb`` for your system from the `releases page
<https://github.com/jpreculeau/mariner/releases>`_ of this fork and install it
from the file.

``.deb`` packages are built per Debian release (currently **bookworm** and
**trixie**) and per architecture. Pick the file for your release, which
``VERSION_CODENAME`` in ``/etc/os-release`` tells, and for your architecture
(``amd64``, ``arm64`` or ``armhf``). A Raspberry Pi running 64-bit Raspberry Pi
OS needs ``arm64``; a 32-bit Raspberry Pi OS and the first models (Pi Zero W
and Pi 1) need ``armhf``: ``dpkg --print-architecture`` tells which. Ubuntu
releases have no build of their own: use Docker, the RPM instructions below,
or a Debian-bookworm/trixie-based image (many **Raspberry Pi OS** releases
are).

The release lists each file as
``mariner3d_<version>-1+<codename>_<arch>.deb``. Install
the one you downloaded from the folder it is in, here for a Raspberry Pi on
trixie:

.. code-block:: shell-session

   $ sudo apt install ./mariner3d_<version>-1+trixie_arm64.deb

On a Raspberry Pi you reach over SSH, the file can be fetched there with
``wget`` and the address the releases page gives for it.

Mariner does not start yet: its password is not chosen. The next step is to
run ``sudo mariner3d-setup-pi`` in a terminal (see `Automated setup`_ below),
which the installation reminds you of. It asks for the password and starts
Mariner.

If you had the original package, installed from its own repository, install
this one over it as above: your settings in ``/etc/mariner`` stay (if apt asks
what to do with ``config.toml``, press Enter to keep yours). Mariner keeps
running, and keeps its password, once this one is installed over it. Once this
one is installed, remove that repository's keyring, so that a later
``apt upgrade`` does not bring the original package back:

.. code-block:: shell-session

   $ sudo apt purge alejandro-md-keyring

apt shows what it is about to remove: the keyring only. If it also lists
``mariner3d``, answer ``n``: this package is not installed yet.

Rocky Linux / RHEL / AlmaLinux 9 (dnf)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

RPM packages are built for EL9 and run on the ``python3.12`` that EL9 ships,
which dnf installs as a dependency. Fedora is not a tested target.

Download the ``.rpm`` for your architecture (``x86_64`` or ``aarch64``) from
the `releases page <https://github.com/jpreculeau/mariner/releases>`_ and
install it:

.. code-block:: shell-session

   $ sudo dnf install ./mariner3d-<version>-1.el9.<arch>.rpm

Docker
~~~~~~

Mariner 2 is available as a multi-architecture Docker image:

.. code-block:: shell-session

   $ docker run -d \
       --name mariner \
       --device /dev/ttyUSB0 \
       -v /mnt/usb_share:/mnt/usb_share \
       -v mariner-state:/var/lib/mariner \
       -p 5000:5000 \
       -p 5443:5443 \
       ghcr.io/jpreculeau/mariner

The ``mariner-state`` volume keeps Mariner's password, the key of its
sessions and the settings changed from its page: without it they are lost
each time the container is made again, and whoever opens the page first
chooses a new password. See :doc:`password-and-settings`.

The image is published to GitHub Container Registry. To fetch it ahead of
running it:

.. code-block:: shell-session

   $ docker pull ghcr.io/jpreculeau/mariner

.. note::
   When using Docker, you still need to configure the USB Gadget and serial
   port on the host system as described below. Pass the serial device and USB
   share volume into the container.

Automated setup
---------------

The package ships a helper script that performs all of the boot-partition,
USB gadget, and serial port steps described in the rest of this page, then
asks for Mariner's password and starts Mariner. It works on **Raspberry Pi
OS** and **Armbian**:

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi

In order, it:

#. sets up the printer's drive and the serial port;
#. asks for Mariner's password, twice: at least 14 characters, not shown as
   you type;
#. starts Mariner and gives the address to open, such as
   ``https://<your Pi's name>.local:5443/``. The address with ``http`` and
   port 5000 (``http://<your Pi's name>.local:5000/``) sends the browser on to
   it. The script takes the port from Mariner's own settings, so it says the
   one you set.

Then reboot, to apply the changes made at boot. The password is typed at a
terminal: run the script in one (over SSH, an ordinary session is one; with
a command given to ``ssh``, add ``-t``). Without a terminal it stops before
changing anything.

The script is idempotent — safe to re-run — and backs up each file it edits
to ``<file>.mariner.bak`` on the first run. A password already chosen is not
asked again; to change it, run ``sudo mariner set-password``.

On Raspberry Pi OS it auto-detects your Pi model (using ``dr_mode=peripheral``
where needed) and the boot partition location (``/boot`` vs ``/boot/firmware``
on Bookworm and newer).

On Armbian it configures ``/boot/armbianEnv.txt`` instead and adds an
``/etc/fstab`` entry for the USB container file.

Useful flags:

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --size 4096   # 4 GB container instead of 2 GB
   $ sudo mariner3d-setup-pi --dry-run     # show changes without applying
   $ sudo mariner3d-setup-pi --only usb    # the drive and serial port only
   $ sudo mariner3d-setup-pi --only password  # the password and start only
   $ sudo mariner3d-setup-pi --help

With ``--dry-run`` nothing is asked and nothing is changed.

A third part, ``--only certificate``, gets a certificate from Let's Encrypt
for the name you reach Mariner by from the Internet, on Debian 13 (trixie) or
Raspberry Pi OS based on it, once the password is chosen. It is never done
unless you ask for it: see :ref:`A certificate from Let's Encrypt`.

A fourth part, ``--only firewall``, puts a firewall on this computer for
the Internet: from addresses that are not local, Mariner's page alone answers.
It is put on for 5 minutes as a trial, and kept with ``--only firewall
--confirm`` from a new ssh session; see :ref:`A firewall for the Internet`. ``sudo
mariner3d-setup-pi --check`` only looks at what is left to do to be reached
from the Internet: see :ref:`Checking from this computer`.

Once it finishes and you have rebooted, skip ahead to :doc:`wrapping-up`. The remaining
sections on this page document the same steps manually, in case you prefer to
run them yourself.

.. note::
   The package includes a ``mariner-usb-gadget.service`` systemd unit that
   handles loading ``g_mass_storage`` at boot. If you previously followed the
   manual instructions and used ``/etc/rc.local``, you can remove the
   ``modprobe g_mass_storage`` line from it — the unit handles that now.

USB Gadget Setup
----------------

In order to make the printer see the files uploaded to mariner, we need to
setup the `USB Gadget driver
<https://www.kernel.org/doc/html/latest/driver-api/usb/gadget.html>`_ as a Mass
Storage device. This section will guide you through that process.

Raspberry Pi OS
~~~~~~~~~~~~~~~

Enable the USB gadget driver by adding a line to ``/boot/config.txt`` (or
``/boot/firmware/config.txt`` on Bookworm and newer).

For a Pi Zero W or Pi 4B:

.. code-block:: text

   dtoverlay=dwc2

For a Pi 3A+, the port requires explicit peripheral mode since it does not
support auto-sensing OTG:

.. code-block:: text

   dtoverlay=dwc2,dr_mode=peripheral

Enable the dwc2 kernel module by adding the following to ``/boot/cmdline.txt``
just after ``rootwait``:

.. code-block:: text

   modules-load=dwc2

Armbian
~~~~~~~

Add the overlay and module load to ``/boot/armbianEnv.txt``:

.. code-block:: text

   overlays=dwc2
   extraargs=modules-load=dwc2

If an ``overlays=`` or ``extraargs=`` line already exists, append the value to
it rather than adding a duplicate line.

.. note::
   USB gadget support requires OTG-capable hardware. Not all Armbian boards
   support ``dwc2`` gadget mode — check your board's documentation.

Container file and mount point
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Create the FAT32 container file that the printer will see as a USB drive.
The ``count=`` value is in MB; use multiples of 1024 for whole gigabytes:

.. code-block:: shell-session

   $ sudo dd bs=1M if=/dev/zero of=/piusb.bin count=2048
   $ sudo mkdosfs /piusb.bin -F 32 -I

Create the mount point:

.. code-block:: shell-session

   $ sudo mkdir -p /mnt/usb_share

**Armbian only** — add an ``/etc/fstab`` entry so the container is mounted at
boot (replace ``<gid>`` with the numeric GID of the ``mariner`` group, which
you can find with ``getent group mariner | cut -d: -f3``):

.. code-block:: text

   /piusb.bin /mnt/usb_share vfat users,gid=<gid>,umask=002 0 2

On Raspberry Pi OS the ``mariner-usb-gadget.service`` unit handles the mount
via ``losetup`` directly; no fstab entry is needed.

Enabling the systemd unit
~~~~~~~~~~~~~~~~~~~~~~~~~

The package includes a ``mariner-usb-gadget.service`` unit that runs at boot
to set up the loop device, mount ``/piusb.bin``, and load ``g_mass_storage``.
Enable it once:

.. code-block:: shell-session

   $ sudo systemctl enable --now mariner-usb-gadget.service

After a reboot the printer should see the contents of ``/mnt/usb_share``.

Setting up the serial port
--------------------------

First, enable UART by adding this to ``/boot/config.txt``::

   enable_uart=1

In order for the Pi to communicate with the printer's mainboard over
serial, you also need to disable the Pi's console over the serial port:

.. code-block:: shell-session

   $ sudo systemctl stop serial-getty@ttyS0
   $ sudo systemctl disable serial-getty@ttyS0

Lastly, remove the console from ``cmdline.txt`` by removing this from it::

   console=serial0,115200
