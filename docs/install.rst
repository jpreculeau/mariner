Installing Meepearl
===================

By the end of this page the Meepearl package will be installed on the board.
Meepearl does not run yet: the next page sets it up and starts it. The commands
are typed in the ``ssh`` session opened at the end of :doc:`flash-the-card`,
except ``scp``, which runs on your computer.

.. note::
   This software is provided "as is", without warranty of any kind. There is no
   guarantee this will work on your printer, nor that it won't damage it.  Use
   at your own risk.

Which file
----------

Meepearl comes as a ``.deb`` package, built for one Debian release and one
architecture. The file name says which:

.. code-block:: text

   mariner3d_<version>-1+<codename>_<arch>.deb

The case this guide follows is a Raspberry Pi on 64-bit Raspberry Pi OS, based
on Debian 13: its file is ``mariner3d_<version>-1+trixie_arm64.deb``. To find
what your board runs:

.. code-block:: console

   $ grep VERSION_CODENAME /etc/os-release
   VERSION_CODENAME=trixie
   $ dpkg --print-architecture
   arm64

Take the file with these two words in its name. Packages are built for:

* the release: ``trixie`` (Debian 13) or ``bookworm`` (Debian 12);
* the architecture: ``arm64`` (a Raspberry Pi on 64-bit Raspberry Pi OS, and
  other 64-bit ARM boards), ``amd64`` (an ordinary 64-bit computer) or
  ``armhf`` (32-bit Raspberry Pi OS, and the first models: Pi Zero W and Pi 1).

Ubuntu releases have no build of their own. Use Docker (see `Other systems`_
below), or a system based on Debian ``bookworm`` or ``trixie``, as many
Raspberry Pi OS releases are.

Where to take it
----------------

.. note::
   No version of Meepearl is published yet: the releases page has no file, and
   neither the ``.rpm`` nor the Docker image can be downloaded. Until then, take the
   ``.deb`` of a run, as `A version that is not published yet`_ says (``arm64`` or
   ``amd64`` only: there is none for ``armhf``), or make the Docker image
   from the sources: ``git clone
   https://github.com/jpreculeau/meepearl.git``, then ``docker build -t meepearl
   meepearl``, and put ``meepearl`` in place of ``ghcr.io/jpreculeau/meepearl`` in
   the ``docker run`` commands below. Leave out ``docker pull``: the image is already on
   your computer. ``docker build`` needs BuildKit, which comes with Docker's own packages; with
   Debian's (trixie or later), install ``docker-buildx`` too.

From the releases page
~~~~~~~~~~~~~~~~~~~~~~

The `releases page <https://github.com/jpreculeau/meepearl/releases>`_ of this
fork lists the files of each release. Take the one for your release and your
architecture.

A version that is not published yet
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To try a version that is not in a release yet, take its package from a run of
the workflow ``Build .deb on demand``, on the *Actions* page of the project.
You have to be signed in to a GitHub account to download an artifact. A
run starts when a branch whose name begins with ``build-deb/`` is pushed,
or by hand by the project's owner. Open the run you were told to try. Its files
are listed as *Artifacts*, near the bottom of its page:

* ``mariner3d-trixie-arm64`` is the one for a Raspberry Pi on 64-bit Raspberry
  Pi OS. The name is ``mariner3d-<codename>-<arch>``: a run started by hand can
  ask for ``bookworm`` or for ``amd64``, and the name then says so;
* ``mariner3d-trixie-amd64-tried`` is not for the board: it is the copy the
  run installs in a clean container to check that the package installs.

An artifact downloads as a ``.zip`` file, with the ``.deb`` inside. The run
keeps its files for 7 days. The version of such a build has ``~dev`` and a
number in it, such as ``<version>~dev<number>``: it sorts below the release
that follows.

Copying it to the board
-----------------------

Either way, the file ends up in the home folder of your account on the board.

* **From your computer**, with ``scp``, from the folder that holds the file.
  The colon at the end is part of the command:

  .. code-block:: console

     $ scp mariner3d_<version>-1+trixie_arm64.deb <account>@<name>.local:

  ``<account>`` and ``<name>`` are the ones you gave when you prepared the
  card.
* **From the board**, with ``wget`` and the address of the file on the releases
  page:

  .. code-block:: console

     $ wget <address of the file>

  This does not work for the file of a run, which needs a signed-in browser:
  use ``scp``.

Checking the file first
-----------------------

This is for the files of a published version. A package taken from a run of ``Build
.deb on demand`` has neither list nor attestation.

This step is optional: it makes sure that a file is the one this project built.
The releases page also has ``mariner3d-update.txt``, the list of the ``.deb``
files with their fingerprints, and its signature, ``mariner3d-update.txt.sig``.
Download both next to the package, with a key of the project (a ``.pem`` file
of `dist/update-keys
<https://github.com/jpreculeau/meepearl/tree/master/dist/update-keys>`_), then:

.. code-block:: console

   $ openssl pkeyutl -verify -rawin -pubin -inkey <key>.pem -in mariner3d-update.txt -sigfile mariner3d-update.txt.sig
   $ sha256sum mariner3d_<version>-1+trixie_arm64.deb
   $ cat mariner3d-update.txt

The first command says ``Signature Verified Successfully`` with one of the project's
keys: a version is signed with only one of them. If it says ``Signature Verification
Failure``, try the other ``.pem`` file; if none of them is right, do not install the
file. The fingerprint the second command gives must be in the list, on the line of
your Debian release and architecture. For any file of a release, the ``.rpm``
too, GitHub's own command tells whether this project's workflow built it: ``gh
attestation verify <file> --repo jpreculeau/meepearl``.

Installing it
-------------

Keep the ``./`` before the name: without it, ``apt`` looks for a package of
that name in its repositories instead of the file.

.. code-block:: console

   $ sudo apt install ./mariner3d_<version>-1+trixie_arm64.deb

Near the end of what it prints, a line from Meepearl gives the next step:

.. code-block:: console

   mariner3d: to choose Meepearl's password and start it: sudo mariner3d-setup-pi

The installation made an account for Meepearl to run under. It did not start
Meepearl, and did not enable it at boot: Meepearl does not run until its
password is chosen. To check:

.. code-block:: console

   $ systemctl status mariner3d

On the ``Loaded:`` line the text says ``disabled`` (the ``enabled`` that comes
after ``preset:`` does not count), and on the ``Active:`` line ``inactive
(dead)``.

If the installation also prints, before that line, that the account "mariner"
(uid <n>) is not the system account this package makes, an account of that
name already existed: the one you made in Raspberry Pi Imager. The script will
not set Meepearl up under it, and that account cannot be renamed from its own
session, which is the one you are in. Prepare the card again with another
account name (see :doc:`flash-the-card`), then go through this page again.

Installing a newer file
-----------------------

A newer file is installed with the same command. Your settings in
``/etc/mariner`` stay. If you changed ``/etc/mariner/config.toml`` and the new
package carries another one, ``dpkg`` asks what to do with it: press Enter to
keep yours. A Meepearl that was running is restarted on the new version;
one you had stopped stays stopped. :doc:`upgrading-and-uninstalling` says what to
back up first, how to go back, and how to remove Meepearl.

Coming from the original package
--------------------------------

If you had the original package, installed from its own repository, install
this one over it as above: your settings in ``/etc/mariner`` stay (if apt asks
what to do with ``config.toml``, press Enter to keep yours), and the service
keeps running. The original had no password: choose one at once, with ``sudo
mariner set-password``. Until then, whoever opens the page from your network
before you chooses it. Once this one is installed, remove that repository's keyring, so
that a later
``apt upgrade`` does not bring the original package back:

.. code-block:: console

   $ sudo apt purge alejandro-md-keyring

apt shows what it is about to remove: the keyring only. If it also lists
``mariner3d``, answer ``n``: the installed ``mariner3d`` is still the original
one, so install this package first.

Other systems
-------------

Rocky Linux, RHEL and AlmaLinux 9
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

RPM packages are built for EL9 and run on the ``python3.12`` that EL9 ships,
which dnf installs as a dependency. Fedora is not a tested target.

Download the ``.rpm`` for your architecture (``x86_64`` or ``aarch64``) from
the `releases page <https://github.com/jpreculeau/meepearl/releases>`_ and
install it:

.. code-block:: console

   $ sudo dnf install ./mariner3d-<version>-1.el9.<arch>.rpm

Docker
~~~~~~

Meepearl is published as a multi-architecture Docker image on GitHub Container
Registry:

.. code-block:: console

   $ docker run -d \
       --name mariner \
       --device /dev/ttyUSB0:/dev/serial0 \
       -v /mnt/usb_share:/mnt/usb_share \
       -v mariner-state:/var/lib/mariner \
       -p 0.0.0.0:5000:5000 \
       -p 0.0.0.0:5443:5443 \
       ghcr.io/jpreculeau/meepearl

The image reads the printer's serial port at ``/dev/serial0`` (the
``serial_port`` of its ``config.toml``), so the device option gives it your host's
port, here ``/dev/ttyUSB0``, under that name: change the left part to your
port.

Keep the ``0.0.0.0:`` before the ports: without it, a visitor who comes over
IPv6 can pass for a computer of your house (see
:ref:`When the Internet looks local`).

The ``mariner-state`` volume keeps Meepearl's password, the key of its
sessions and the settings changed from its page: without it they are lost
each time the container is recreated, and whoever opens the page first
chooses a new password. See :doc:`password-and-settings`.

For the printer to be shown in Apple's Home, the container has to be on the network
of its host: see :doc:`homekit`.

To fetch the image ahead of running it:

.. code-block:: console

   $ docker pull ghcr.io/jpreculeau/meepearl

.. note::
   On a Raspberry Pi wired to the printer, take the package: it also sets up
   the drive the printer sees. The image holds Meepearl alone, so with Docker
   you prepare the host yourself: the USB gadget and the serial port, as
   :ref:`Doing the same by hand` says, and the drive, mounted on
   ``/mnt/usb_share`` so that the account of the container can write to it.
   The commands the package uses for the drive are in
   ``dist/scripts/gadget-start``, in the source: put the numbers that
   ``docker run --rm --entrypoint id ghcr.io/jpreculeau/meepearl`` prints in
   place of ``$(id -u mariner)`` and ``$(id -g mariner)``.

   The page asks whoever opens it first to choose the password: open it as
   soon as the container runs. See :doc:`password-and-settings`.

Next: :doc:`setup-script`.
