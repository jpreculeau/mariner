Upgrading and uninstalling
==========================

This page is for a board where Meepearl is installed and set up. It says what to
keep, how to install a newer version, how to go back, and how to take Meepearl
away, all of it or a part. Every command is typed in the ``ssh`` session you
opened in :doc:`flash-the-card`, except the ones that say they are typed on your
computer.

Keeping what matters
--------------------

Meepearl keeps its things in three places:

* ``/etc/mariner``: its settings, in ``config.toml`` and in the files of
  ``config.d``.
* ``/var/lib/mariner``: the password, the one-time code, the access keys and the
  settings you changed from the page (see :ref:`Where this is kept`).
  It also holds the history of prints with its timelapse videos, the counts of
  what wears, your resins and the printer models you added. Nobody
  but Meepearl's account can read it, so the copy below is as secret as your
  password is.
* The files you print, in ``/mnt/usb_share``, which is the ``files_directory``
  of ``config.toml``. The printer reads them from the drive file ``/piusb.bin``.

To keep the first two, type these three commands. The first makes what you
create from now on in this session private to you. The second packs the two
folders into one file, in your home folder. The third gives you that file. Each
time you do it, the new file replaces the one before: rename the old one first
(``mv mariner-backup.tar.gz mariner-backup-old.tar.gz``) if you want to keep it.
``tar`` says "Removing leading", which is expected:

.. code-block:: console

   $ umask 077
   $ sudo tar -czf mariner-backup.tar.gz /etc/mariner /var/lib/mariner
   $ sudo chown "$USER": mariner-backup.tar.gz

If you got a certificate with ``--only certificate``, add ``/etc/mariner3d-acme``
and ``/var/lib/mariner3d-acme`` after ``/var/lib/mariner``: they hold the login
and password of your DNS provider.

Then copy the file, and the files to print, to your computer. These two
commands are typed in a terminal on your computer, not in the ``ssh`` session:

.. code-block:: console

   $ scp <account>@<name>.local:mariner-backup.tar.gz .
   $ scp -r <account>@<name>.local:/mnt/usb_share .

The page can also save what was set from it in one smaller file, without your
passwords, tokens and keys: see :ref:`Saving the settings and putting them back`.
It does not take the place of the copy above.

Installing a newer version
--------------------------

Do it when no print is under way. Install the newer file the way
:ref:`Installing a newer file` says: it is the same command as the first
time, and this page does not repeat it. Here is what it does to what runs:

* A Meepearl that was running is started again on the new version. One you had
  stopped stays stopped.
* The password and the settings are not touched. If no password was chosen yet,
  the installation says how: ``sudo mariner set-password``.
* If you changed ``/etc/mariner/config.toml`` and the new package carries
  another one, ``dpkg`` asks what to do with it. Press Enter to keep yours.
* The drive's unit, ``mariner-usb-gadget.service``, is not stopped: the printer
  keeps its drive. The certificate's renewal and the firewall are left as they
  are.

Updating from the page
----------------------

A Meepearl installed from a published ``.deb`` that holds the key its versions are
signed with has a part **Meepearl's version** in the settings of its page. Without
that key, the part is not there, and :ref:`Installing a newer version` is the
way. It is not there either with Docker or the ``.rpm``, nor
where ``[state] directory`` was changed (see :doc:`configuration`). A package that is not
published yet has the part too, and can look for a version, but **Update** installs
nothing over it: install the published file by hand.

**Look for a newer version** asks GitHub, only when you press it. If there is
one, **Update** installs it:

* It is only asked from the local network, with the printer switched on and at
  rest, the heater off, no print waiting, the plate still and no robot at work.
  No print can start until it is over.
* A service of its own, ``mariner3d-update.service``, does the work. It checks
  the signature of the version, takes nothing older than what is in place, and
  changes no other package. Your settings are kept as they are.
* If the new version does not start, the one before is put back. If the power
  goes off meanwhile, the update is finished at the next start.

What it did is in its log:

.. code-block:: console

   $ sudo journalctl -u 'mariner3d-update*'

Going back to the version before
--------------------------------

The package has no command to go back, and the repository has no tested way to
do it. What you can do is install the older file from the
`releases page <https://github.com/jpreculeau/meepearl/releases>`_ the way
:ref:`Installing it` says, and read what ``apt`` lists before you confirm. The
repository does not say whether an older version reads the settings and the
records a newer one wrote: that is why you keep a copy first.

To put your copy back, stop Meepearl, unpack the copy over the two folders,
and start Meepearl again:

.. warning::
   Unpacking the copy replaces what is in ``/etc/mariner`` and
   ``/var/lib/mariner`` now with what was there when you made it. A password or
   a setting changed since is lost.

.. code-block:: console

   $ sudo systemctl stop mariner3d
   $ sudo tar -xzf mariner-backup.tar.gz -C /
   $ sudo systemctl start mariner3d

Undoing the firewall and the certificate first
----------------------------------------------

If you never ran ``--only firewall`` or ``--only certificate``, go on to the
next section. The set-up script comes with the package: once the package is
removed, the script is gone, and so is the simple way to undo these two parts.
Do it before.

The firewall, whether it is kept or still on trial:

.. code-block:: console

   $ sudo mariner3d-setup-pi --only firewall --undo

It stops the trial's timer, switches the firewall off
(``mariner3d-firewall.service``) and takes its table away.
It ends with "Meepearl's firewall was taken away."

The certificate:

.. code-block:: console

   $ sudo mariner3d-setup-pi --only certificate --undo

It stops the renewal (``mariner3d-acme-renew.timer``) and removes ``/etc/mariner/config.d/50-certificate.toml``,
so Meepearl's page uses its own certificate again and browsers warn about it
once more. If the router forwards a port to this computer for Meepearl, remove
that rule yourself. Add ``--dry-run`` to either command to see what it would do,
without doing it. See :ref:`A firewall for the Internet` and :ref:`A certificate
from Let's Encrypt`.

Removing the package
--------------------

Do it when no print is under way: the drive's unit stops with the package, and
the printer no longer sees the drive. To remove the package:

.. code-block:: console

   $ sudo apt remove mariner3d

``apt remove`` takes the package's own files away: the program in
``/opt/venvs/mariner3d``, the commands ``mariner`` and ``mariner3d-setup-pi``,
the units and the ``polkit`` rule. It also takes away the table of the firewall
if one is loaded. It keeps your settings and everything Meepearl and the script
made. To remove those as well, purge:

.. warning::
   A purge cannot be undone. It removes the settings and the certificate
   listed below. Keep a copy first (see `Keeping what matters`_).

.. code-block:: console

   $ sudo apt purge mariner3d

What a purge removes
~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Path
     - What it is
   * - ``/etc/mariner/config.toml``
     - The settings file the package installed. ``dpkg`` removes it, as it does
       the settings file of every package it purges.
   * - ``/etc/mariner/config.d/50-certificate.toml``
     - What the certificate part set.
   * - ``/etc/mariner/tls``
     - The certificate and its key, the copy Meepearl reads.
   * - ``/etc/mariner3d-acme``
     - The login and password of the DNS provider, and the settings of the
       renewal.
   * - ``/var/lib/mariner3d-acme``
     - What the renewal keeps: its account, the certificate and its key.
   * - ``/etc/apt/sources.list.d/mariner3d-backports.sources``
     - The source of Debian's backports, only when the script wrote it.

What stays after a purge
~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Path
     - What it is
   * - ``/var/lib/mariner``
     - The password, the one-time code, the access keys and the settings
       changed from the page. It
       also holds the history of prints with its timelapse videos, the counts of what
       wears, your resins and the printer models you added. A later installation finds the password there,
       and the script does not ask for another.
   * - ``/var/cache/mariner``
     - What Meepearl can make again.
   * - ``/var/lib/mariner3d-update``
     - Only when Meepearl was updated from its page: the package of the version in
       place, kept to put it back if a later update fails. ``sudo rm -r
       /var/lib/mariner3d-update`` removes it.
   * - ``/etc/mariner/config.d/``
     - Only when you wrote settings files of your own there. ``dpkg`` says that
       the folder is not empty, and leaves it with them.
   * - ``/piusb.bin``
     - The drive file, with the files to print.
   * - ``/mnt/usb_share``
     - The folder the drive is mounted on.

The lines the script added to the boot files, the copies it made of those
files (named ``<file>.mariner.bak``), and the account ``mariner`` stay too. The
package never removes the account: a later installation uses it again. The program
``lego``, if the script installed it for the certificate, stays as well: ``sudo apt
remove lego`` removes it.

Taking away by hand what the script added
-----------------------------------------

None of this is needed to remove the package. Do what you want, once the
package is removed. Each part below says what it erases.

The boot files
~~~~~~~~~~~~~~

The script kept a copy of each boot file before it changed it. Copying the
copy back undoes the script's lines, from the next restart on. Before Bookworm the folder is ``/boot`` in place of
``/boot/firmware``. On Armbian the files are ``/boot/armbianEnv.txt`` and
``/etc/fstab``.

.. warning::
   Each command below puts a file back as it was when the script first changed
   it. Whatever you changed in that file since is lost.

.. code-block:: console

   $ sudo cp /boot/firmware/config.txt.mariner.bak /boot/firmware/config.txt
   $ sudo cp /boot/firmware/cmdline.txt.mariner.bak /boot/firmware/cmdline.txt

On Armbian, copy back the two files of that board in place of the two above:

.. warning::
   The same: what you changed in these files since is lost.

.. code-block:: console

   $ sudo cp /boot/armbianEnv.txt.mariner.bak /boot/armbianEnv.txt
   $ sudo cp /etc/fstab.mariner.bak /etc/fstab

The script copies a file only once, before it first changes it, and not at all
when the line it wanted was already there: a file may have no copy. Then take
the lines out by hand, with ``sudo nano <file>``. In ``config.txt``:
``dtoverlay=dwc2`` (``dtoverlay=dwc2,dr_mode=peripheral`` on a Pi 3A+) and
``enable_uart=1``. In ``cmdline.txt``: ``modules-load=dwc2``, and put back
``console=serial0,115200`` if you want the console. On Armbian, in
``armbianEnv.txt``: ``dwc2`` from ``overlays=`` and ``modules-load=dwc2`` from
``extraargs=``; in ``fstab``: the line that begins ``/piusb.bin /mnt/usb_share``.

The script also switched the serial port's console off. To switch it on again:

.. code-block:: console

   $ sudo systemctl enable serial-getty@ttyS0.service

The drive
~~~~~~~~~

First look whether the board mounts the drive by itself when it starts:

.. code-block:: console

   $ grep piusb /etc/fstab

On Raspberry Pi OS the script adds no such line: when the command shows nothing, go on.
When it shows a line, as on Armbian, delete it with ``sudo nano /etc/fstab``
before anything else: with that line there and the file gone, the board does not
start normally. Then type ``sudo umount /mnt/usb_share``. If it answers "not
mounted", that is fine.

.. warning::
   ``/piusb.bin`` is the drive the printer sees. Deleting it deletes every file
   on it, and nothing brings them back. Copy the ones you want first (see
   `Keeping what matters`_). ``rmdir`` refuses a folder that is not empty.

.. code-block:: console

   $ sudo rm /piusb.bin
   $ sudo rmdir /mnt/usb_share

What Meepearl kept
~~~~~~~~~~~~~~~~~~

.. warning::
   ``/var/lib/mariner`` holds your password, your one-time code and your access
   keys. Deleting it deletes them, and the next installation starts with no
   password.
   This also deletes the settings changed from the page, the history of
   prints with its timelapse videos, the counts of what wears, your resins and the
   printer models you added. ``/var/cache/mariner`` holds only what Meepearl can make again.

.. code-block:: console

   $ sudo rm -r /var/lib/mariner /var/cache/mariner

Docker and RPM
--------------

With Docker, pull the new image, then stop and remove the container, and run it
again with the ``docker run`` command of :ref:`Docker`, the same as the first
time. The ``mariner-state`` volume keeps the password and the
settings through it:

.. code-block:: console

   $ docker pull ghcr.io/jpreculeau/meepearl
   $ docker stop mariner
   $ docker rm mariner

An image you made from the sources is made again instead of pulled.
In the folder that holds ``meepearl``, type these commands in place of ``docker pull``:

.. code-block:: console

   $ git -C meepearl pull
   $ docker build -t meepearl meepearl

To remove Meepearl and stop there, type only ``docker stop mariner`` and
``docker rm mariner``, and do not run it again. The volume stays.

.. warning::
   Removing the volume deletes the password, the one-time code and the access
   keys. A new container then asks whoever opens the page first to choose a
   password.
   This also deletes the settings changed from the page, the history of
   prints with its timelapse videos, the counts of what wears, your resins and the
   printer models you added.

.. code-block:: console

   $ docker volume rm mariner-state

With the RPM, install the newer file with the command of :ref:`Other systems`, and
remove the package with ``sudo dnf remove mariner3d``. The firewall and
certificate parts of the script are for Debian 13: on Rocky Linux, RHEL and
AlmaLinux there is nothing to undo. A running Meepearl is started again after an
upgrade.
