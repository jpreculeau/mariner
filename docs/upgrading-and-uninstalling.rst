Upgrading and uninstalling
==========================

This page is for a board where Meepearl is installed and set up. It says what to
back up, how to install a newer version, how to go back, and how to remove
Meepearl, in whole or in part. The commands are typed in an ``ssh`` session on
the board (see :doc:`flash-the-card`), except the ones marked as typed on your
computer.

Keeping what matters
--------------------

Meepearl keeps its data in three places:

* ``/etc/meepearl``: its settings, in ``config.toml`` and in the files of
  ``config.d``.
* ``/var/lib/meepearl``: the password, the one-time code, the access keys and the
  settings you changed from the page (see :ref:`Where this is kept`).
  It also holds the history of prints with its timelapse videos, the counts of
  what wears, your resins and the printer models you added. Only Meepearl's
  account can read it: treat the copy below as you would your password.
* The files you print, in ``/mnt/usb_share``, which is the ``files_directory``
  of ``config.toml``. The printer reads them from the drive file ``/piusb.bin``.

These three commands back up the first two into one file, in your home folder,
that only your account can read (hence the ``umask``, which also applies to
every file you create afterwards in this session). A new backup replaces the
one before: rename the old file first if you want to keep it. ``tar`` says
"Removing leading", which is expected:

.. code-block:: console

   $ umask 077
   $ sudo tar -czf meepearl-backup.tar.gz /etc/meepearl /var/lib/meepearl
   $ sudo chown "$USER": meepearl-backup.tar.gz

If you got a certificate with ``--only certificate``, add ``/etc/meepearl-acme``
and ``/var/lib/meepearl-acme`` after ``/var/lib/meepearl``: they hold the login
and password of your DNS provider.

Then copy that file, and the files to print, to your computer. These two
commands are typed on your computer:

.. code-block:: console

   $ scp <account>@<name>.local:meepearl-backup.tar.gz .
   $ scp -r <account>@<name>.local:/mnt/usb_share .

The page can also save the settings made from it in a smaller file, without your
passwords, tokens and keys: see :ref:`Saving the settings and putting them back`.
That file does not replace the backup above.

Installing a newer version
--------------------------

Do it when no print is under way. Install the newer file with the same command
as the first time (see :ref:`Installing a newer file`). What happens then:

* A Meepearl that was running is restarted on the new version. One you had
  stopped stays stopped.
* The password and the settings are not touched. If no password was chosen yet,
  the installation says how: ``sudo meepearl set-password``.
* If you changed ``/etc/meepearl/config.toml`` and the new package carries
  another one, ``dpkg`` asks what to do with it. Press Enter to keep yours.
* The drive's unit, ``meepearl-usb-gadget.service``, is not stopped: the printer
  keeps its drive. The certificate's renewal and the firewall are left as they
  are.

Updating from the page
----------------------

A Meepearl installed from a published ``.deb`` that holds the key its versions are
signed with has a part **Meepearl's version** in the settings of its page. Without
that key, the part is not there: use :ref:`Installing a newer version`. It is not
there either with Docker or the ``.rpm``, nor where ``[state] directory`` was
changed (see :doc:`configuration`). A package that is not published yet has the
part too, and can look for a version, but **Update** installs nothing over it:
install the published file by hand.

**Look for a newer version** asks GitHub, only when you press it. If there is
one, **Update** installs it:

* It can only be asked from the local network, with the printer switched on and
  at rest, the heater off, no print waiting, the plate still and no robot at
  work. No print can start until it is over.
* A service of its own, ``meepearl-update.service``, does the work. It checks
  the signature of the version, takes nothing older than what is in place, and
  changes no other package. Your settings are kept as they are.
* If the new version does not start, the one before is put back. If the power
  goes off meanwhile, the update is finished at the next start.

What it did is in its log:

.. code-block:: console

   $ sudo journalctl -u 'meepearl-update*'

Going back to the version before
--------------------------------

Going back has no command of its own and has not been tested. You can install
the older file from the
`releases page <https://github.com/jpreculeau/meepearl/releases>`_ (see
:ref:`Installing it`); read what ``apt`` lists before you confirm. Nothing
guarantees that an older version reads the settings and the records a newer one
wrote: hence the backup.

To restore your backup, stop Meepearl, unpack the backup over the two folders,
and start Meepearl again:

.. warning::
   Unpacking the backup replaces what is in ``/etc/meepearl`` and
   ``/var/lib/meepearl`` now with what was there when you made it. A password or
   a setting changed since is lost.

.. code-block:: console

   $ sudo systemctl stop meepearl
   $ sudo tar -xzf meepearl-backup.tar.gz -C /
   $ sudo systemctl start meepearl

Coming from Mariner
-------------------

This is for a board that has the package ``mariner3d``: that of Mariner 2, on which
Meepearl is built, or that of a Meepearl from before its first version. Meepearl's own
package, ``meepearl``, takes its place. The page of the old one does not announce it: you
install the file yourself.

.. warning::
   Do it when no print is under way: the service is stopped during the installation, and no
   longer follows the print.

Back up first, under the old names:

.. code-block:: console

   $ umask 077
   $ sudo tar -czf mariner-backup.tar.gz /etc/mariner /var/lib/mariner \
       /etc/mariner3d-acme /var/lib/mariner3d-acme \
       /etc/systemd/system/mariner3d.service.d \
       /etc/polkit-1/rules.d/10-mariner3d-refused.rules

``tar`` names what you do not have, and leaves it out. If ``/etc/mariner`` or
``/var/lib/mariner`` is a link to another place, add that place: ``tar`` saves the link only.

Then install Meepearl as :ref:`Installing it` says. ``apt`` lists ``mariner3d`` among what it
removes: that is expected. The installation takes over what the old package had:

* Your settings go from ``/etc/mariner`` to ``/etc/meepearl``, and what Meepearl keeps goes
  from ``/var/lib/mariner`` to ``/var/lib/meepearl``: the password, the one-time code, the
  access keys, the history of prints and its videos. A ``config.toml`` that you never changed
  gives way to Meepearl's.
* The certificate, its renewal and the firewall go on under Meepearl's names.
* What was switched on is switched on again, and started. What you had switched off stays off,
  except the drive, which the installation always switches on for the next start.
* The account ``mariner`` is renamed ``meepearl``. If it is the one you sign in with, it is
  left alone, and the installation says what to do for the drive.
* Slicers, Home Assistant, Apple's Home, your access keys and your browser still recognise
  Meepearl as the one they knew.

If the power goes off in the middle, type the command below; if it prints nothing, install
the package again. Either picks up where the installation stopped:

.. code-block:: console

   $ sudo dpkg --configure -a

If the installation says that something "is left where it is", a Meepearl was installed here
before, and keeps what it had then. To use what Mariner left instead, set Meepearl's own aside
and install the package again:

.. code-block:: console

   $ sudo systemctl stop meepearl
   $ aside=/root/meepearl-$(date +%F-%H%M)
   $ sudo mkdir -p "$aside/etc" "$aside/lib" "$aside/system"
   $ sudo mv /etc/meepearl* "$aside/etc"
   $ sudo mv /var/lib/meepearl* "$aside/lib"
   $ sudo mv /etc/systemd/system/meepearl.service.d "$aside/system"
   $ sudo mv /etc/polkit-1/rules.d/10-meepearl-refused.rules "$aside/system"
   $ sudo apt install --reinstall ./meepearl_<version>_<arch>.deb
   $ sudo systemctl start meepearl

If you come from Mariner 2, which had no password, choose one at once, with
``sudo meepearl set-password``. Until then, whoever opens the page from your network before you
chooses it.

Then remove what is left of the old package. Nothing of what was taken over goes with it. The
second command is for the keyring of Mariner's own repository, if the package came from
there: if ``apt`` also lists ``meepearl`` among what it removes, answer ``n``.

.. warning::
   Wait until the page of Meepearl opens and shows your settings: a purge cannot be undone.

.. code-block:: console

   $ sudo apt purge mariner3d
   $ sudo apt purge alejandro-md-keyring

The commands have new names: ``meepearl`` for ``mariner``, ``meepearl-setup-pi`` for
``mariner3d-setup-pi``, and ``meepearl.service`` for ``mariner3d.service``. The copies that
the set-up script made of the boot files keep their names, ``<file>.mariner.bak``. Change the
name ``mariner`` yourself in what you wrote elsewhere, such as ``smb.conf`` or a ``cron`` job.
For a Mariner run by hand, rename its folder yourself: ``mv ~/.mariner ~/.meepearl``.

To go back, again when no print is under way: the commands below give the account its old
name, install the old package, set aside what Meepearl has in a dated folder of ``/root``, and
put your backup back. ``mv`` names what you do not have.

If you share the folder of the files, stop sharing it first:

.. code-block:: console

   $ sudo meepearl-setup-pi --only share --undo

.. warning::
   What Meepearl has kept since the installation, such as a new password or the latest prints,
   is not in the backup. It stays in the folder set aside.

Run these one by one. If ``apt install`` fails, stop there: the commands after it take
Meepearl's settings away.

.. code-block:: console

   $ sudo systemctl disable --now meepearl meepearl-firewall meepearl-acme-renew.timer
   $ sudo systemctl disable --now meepearl-usb-gadget
   $ sudo usermod -l mariner meepearl
   $ sudo groupmod -n mariner meepearl
   $ sudo apt install ./mariner3d_<version>_<arch>.deb
   $ sudo systemctl stop mariner3d
   $ aside=/root/meepearl-$(date +%F-%H%M)
   $ sudo mkdir -p "$aside/etc" "$aside/lib" "$aside/system"
   $ sudo mv /etc/meepearl* "$aside/etc"
   $ sudo mv /var/lib/meepearl* "$aside/lib"
   $ sudo mv /etc/systemd/system/meepearl.service.d "$aside/system"
   $ sudo mv /etc/polkit-1/rules.d/10-meepearl-refused.rules "$aside/system"
   $ sudo apt purge meepearl
   $ sudo tar -xzf mariner-backup.tar.gz -C /
   $ sudo systemctl enable mariner-usb-gadget mariner3d

Switch the firewall and the renewal of the certificate back on, if you had them:

.. code-block:: console

   $ sudo systemctl enable mariner3d-firewall
   $ sudo systemctl enable mariner3d-acme-renew.timer

Then restart the computer:

.. code-block:: console

   $ sudo reboot

With Docker, nothing is taken over by itself. Stop and remove the old container, then run the
command of :ref:`Docker` with your old volume at the new place,
``-v mariner-state:/var/lib/meepearl``. Without it, the page has no password, and the first
person to open it chooses one.

Undoing the firewall and the certificate first
----------------------------------------------

If you never ran ``--only firewall``, ``--only certificate`` or ``--only share``,
go on to the next section. Otherwise undo these parts before you remove the
package: the set-up script that undoes them goes with it.

The firewall, whether it is kept or still on trial:

.. code-block:: console

   $ sudo meepearl-setup-pi --only firewall --undo

It stops the trial's timer, switches the firewall off
(``meepearl-firewall.service``) and removes its table. It ends with
"Meepearl's firewall was taken away."

The certificate:

.. code-block:: console

   $ sudo meepearl-setup-pi --only certificate --undo

It stops the renewal (``meepearl-acme-renew.timer``) and removes
``/etc/meepearl/config.d/50-certificate.toml``, so Meepearl's page uses its own
certificate again and browsers warn about it once more. If the router forwards
a port to this computer for Meepearl, remove that rule yourself.

The shared folder, which stays shared when the package is removed without a
purge:

.. code-block:: console

   $ sudo meepearl-setup-pi --only share --undo

Add ``--dry-run`` to any of these commands to see what it would do. See :ref:`A
firewall for the Internet`, :ref:`A certificate from Let's Encrypt` and
:doc:`network-folder`.

Removing the package
--------------------

Do it when no print is under way: Meepearl and the drive's unit stop with the
package, and the printer no longer sees the drive.

.. code-block:: console

   $ sudo apt remove meepearl

``apt remove`` removes the package's own files: the program in
``/opt/venvs/meepearl``, the commands ``meepearl`` and ``meepearl-setup-pi``,
the units and the ``polkit`` rule. It also removes the table of the firewall
if one is loaded. It keeps your settings and everything Meepearl and the script
made. To remove those as well, purge:

.. warning::
   A purge cannot be undone. It removes the settings and the certificate
   listed below. Back them up first (see `Keeping what matters`_).

.. code-block:: console

   $ sudo apt purge meepearl

What a purge removes
~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Path
     - What it is
   * - ``/etc/meepearl/config.toml``
     - The settings file the package installed. ``dpkg`` removes it, as it does
       the settings file of every package it purges.
   * - ``/etc/meepearl/config.d/50-certificate.toml``
     - What the certificate part set.
   * - ``/etc/meepearl/tls``
     - The certificate and its key, the copy Meepearl reads.
   * - ``/etc/meepearl-acme``
     - The login and password of the DNS provider, and the settings of the
       renewal.
   * - ``/var/lib/meepearl-acme``
     - What the renewal keeps: its account, the certificate and its key.
   * - ``/etc/apt/sources.list.d/meepearl-backports.sources``
     - The source of Debian's backports, only when the script wrote it.
   * - ``/etc/systemd/system/smbd.service.d/meepearl.conf``
     - What keeps a Samba that the script installed to the local network. It stays
       in the same case as the file below.
   * - ``/etc/samba/meepearl.conf``
     - The settings of the shared folder. The line that names them in Samba's own
       settings goes too, and so does the password of the folder, unless Samba
       already had an account ``meepearl``. A Samba that the
       script installed is stopped; if it has been given another use since, it
       keeps running, and this file stays with its line, to keep Samba to local
       addresses.

What stays after a purge
~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Path
     - What it is
   * - ``/var/lib/meepearl``
     - The password, the one-time code, the access keys, the settings changed
       from the page and the rest of what `Keeping what matters`_ lists. A later
       installation finds the password there, and the script does not ask for
       another.
   * - ``/var/cache/meepearl``
     - What Meepearl can make again.
   * - ``/var/lib/meepearl-update``
     - Only when Meepearl was updated from its page: the package of the version in
       place, kept to put it back if a later update fails. ``sudo rm -r
       /var/lib/meepearl-update`` removes it.
   * - ``/etc/meepearl/config.d/``
     - Only when you wrote settings files of your own there. ``dpkg`` says that
       the folder is not empty, and leaves it with them.
   * - ``/piusb.bin``
     - The drive file, with the files to print.
   * - ``/mnt/usb_share``
     - The folder the drive is mounted on.

The lines the script added to the boot files, the copies it made of those
files (named ``<file>.meepearl.bak``), and the account ``meepearl`` stay too. The
package never removes the account: a later installation uses it again. So does
the program ``lego``, if the script installed it for the certificate: ``sudo apt
remove lego`` removes it. And so does Samba, if the script installed it for the
shared folder (see :doc:`network-folder`).

If you install Meepearl again later, restart the computer: Meepearl and the
drive come back with it.

Taking away by hand what the script added
-----------------------------------------

All of this is optional, and done once the package is removed. Each part below
says what it erases.

The boot files
~~~~~~~~~~~~~~

The script kept a copy of each boot file before it changed it. Copying it back
undoes the script's lines, from the next restart on. Before Bookworm the folder
is ``/boot`` in place of ``/boot/firmware``. On Armbian the files are
``/boot/armbianEnv.txt`` and ``/etc/fstab``.

.. warning::
   Each command below puts a file back as it was when the script first changed
   it. Whatever you changed in that file since is lost.

If you came from Mariner, the copies may be named ``.mariner.bak``: ``ls`` shows
which ones you have.

.. code-block:: console

   $ sudo cp /boot/firmware/config.txt.meepearl.bak /boot/firmware/config.txt
   $ sudo cp /boot/firmware/cmdline.txt.meepearl.bak /boot/firmware/cmdline.txt

On Armbian, copy back these two files instead:

.. warning::
   Likewise, what you changed in these files since is lost.

.. code-block:: console

   $ sudo cp /boot/armbianEnv.txt.meepearl.bak /boot/armbianEnv.txt
   $ sudo cp /etc/fstab.meepearl.bak /etc/fstab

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

First check whether the board mounts the drive at boot:

.. code-block:: console

   $ grep piusb /etc/fstab

If the command shows a line, as on Armbian, delete that line with
``sudo nano /etc/fstab`` before anything else: with the line there and the file
gone, the board does not start normally. On Raspberry Pi OS the script adds no
such line. Then type ``sudo umount /mnt/usb_share``; "not mounted" is a fine
answer.

.. warning::
   ``/piusb.bin`` is the drive the printer sees. Deleting it deletes every file
   on it for good. Copy the ones you want first (see `Keeping what matters`_).

.. code-block:: console

   $ sudo rm /piusb.bin
   $ sudo rmdir /mnt/usb_share

What Meepearl kept
~~~~~~~~~~~~~~~~~~

.. warning::
   ``/var/lib/meepearl`` holds your password, your one-time code, your access
   keys and the rest of what `Keeping what matters`_ lists: the settings changed
   from the page, the history of prints, your resins. Deleting it deletes all
   of it, and the next installation starts with no password.
   ``/var/cache/meepearl`` holds only what Meepearl can make again.

.. code-block:: console

   $ sudo rm -r /var/lib/meepearl /var/cache/meepearl

Docker and RPM
--------------

With Docker, pull the new image, stop and remove the container, then run it
again with the ``docker run`` command of :ref:`Docker`. The ``meepearl-state``
volume keeps the password and the settings meanwhile:

.. code-block:: console

   $ docker pull ghcr.io/jpreculeau/meepearl
   $ docker stop meepearl
   $ docker rm meepearl

An image you built from the sources is built again instead of pulled. In the
folder that holds ``meepearl``, type these commands in place of ``docker pull``:

.. code-block:: console

   $ git -C meepearl pull
   $ docker build -t meepearl meepearl

To remove Meepearl, type only ``docker stop meepearl`` and
``docker rm meepearl``. The volume stays.

.. warning::
   Removing the volume deletes the password, the one-time code, the access
   keys and the rest of what `Keeping what matters`_ lists for
   ``/var/lib/meepearl``. A new container then asks whoever opens the page first
   to choose a password.

.. code-block:: console

   $ docker volume rm meepearl-state

With the RPM, install the newer file with the command of :ref:`Other systems`, and
remove the package with ``sudo dnf remove meepearl``. The firewall and
certificate parts of the script are for Debian 13: on Rocky Linux, RHEL and
AlmaLinux there is nothing to undo. A running Meepearl is restarted after an
upgrade.
