Command reference
=================

Meepearl comes with two command-line programs. ``meepearl`` is the program
itself: alone, it starts Meepearl; followed by a word, it sets or clears the
password, the one-time code or the access keys, or looks at what is left to do
to be reached from the Internet. ``meepearl-setup-pi`` is the set-up script
that comes with the package: it prepares the board, asks for the password,
starts Meepearl, and on request gets a certificate or puts a firewall on. This
page lists every command and option of both, and points to the page that
explains each subject.

The ``meepearl`` command
------------------------

Run by hand, ``meepearl`` takes one word at most. Anything else is not a
command: it prints the list of commands and stops (see `Exit statuses of
meepearl`_).

The commands
~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Command
     - What it does
   * - ``meepearl``
     - Starts Meepearl and keeps running. This is what the service does: the
       package's service runs ``/usr/bin/meepearl`` under the account named
       ``meepearl``, and restarts it when it stops, unless a port it needs is in
       use or not allowed: it is then left stopped (see :doc:`troubleshooting`).
       You rarely run it yourself.
   * - ``meepearl set-password``
     - Chooses Meepearl's password, typed at this terminal. See
       :ref:`Choosing the password`.
   * - ``meepearl reset-password``
     - Clears a password that is lost. Until a new one is chosen, whoever
       opens Meepearl's page first chooses it. See :ref:`A password that is
       lost`.
   * - ``meepearl set-code``
     - Sets up the one-time code that is asked, besides the password, when
       signing in from the Internet. See :ref:`The one-time code`.
   * - ``meepearl reset-code``
     - Removes the one-time code. Until another is set up, nobody signs in
       from the Internet.
   * - ``meepearl reset-passkeys``
     - Removes every access key, and the setting that accepts only access keys
       from the Internet. See :ref:`Access keys`.
   * - ``meepearl check-internet``
     - Looks, without changing anything, at what is left to do to be reached
       from the Internet. See :ref:`Checking from this computer`.
   * - ``meepearl --version``
     - Says which version is installed.

Who runs them
~~~~~~~~~~~~~

The commands about the password, the one-time code and the access keys are for
whoever has access to the computer itself. Run with ``sudo``, or under the ``meepearl``
account, they act on the folder the service keeps its records in
(``/var/lib/meepearl`` unless the settings name another: see
:doc:`configuration`), whichever account typed them. Run by another account,
without ``sudo``, they act on the folder that account's own Meepearl uses: the
folder the settings name, and, where it cannot be made, ``~/.meepearl/state`` in
that account's home. For the installed service, use ``sudo``. If a command
cannot look into the folder, or cannot write to it, it says so, says whether
``sudo`` would help, and changes nothing.

None of them needs Meepearl to be running, and none of them starts it. Before
doing anything, each one but ``--version`` says which settings files it passed
over, if any (see :doc:`configuration`).

What each command asks and does
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``meepearl set-password``
   Asks "New password for Meepearl:" and "Again:". Nothing is shown as you type.
   The password has at least 14 characters; if the two are not the same, or the
   password is not allowed, it says so and changes nothing. Once kept, every
   browser that was signed in has to sign in again. If an older password is
   left in a folder Meepearl no longer reads, it is removed too. When there is
   no folder yet for the service, it points to ``sudo meepearl-setup-pi --only
   password``, which makes the folder and asks for the password.

``meepearl reset-password``
   Asks nothing. Removes the password from every folder Meepearl may keep it in,
   and ends the sessions that were open. The next visit to Meepearl's page
   chooses a new password, or run ``meepearl set-password``. A line is added to
   Meepearl's journal of sign-ins.

``meepearl set-code``
   Shows a key, and an address, to give to an application that makes one-time
   codes (Aegis, FreeOTP, Google Authenticator and the like). It then asks
   "Code given by the phone:", up to three times. The code is kept only once a
   code from the phone has been typed correctly: until then nothing is changed,
   so a phone that never took the key in cannot lock anyone out of the
   Internet.

``meepearl reset-code``
   Asks nothing. Removes the one-time code from every folder Meepearl may keep
   it in, and adds a line to the journal of sign-ins.

``meepearl reset-passkeys``
   Asks nothing. Removes the access keys, then the setting that accepts only
   access keys from the Internet, and adds a line to the journal of sign-ins.
   Each device keeps its own copy of each key: delete it there as well. If a
   one-time code is set up, the password and the code sign in from the Internet
   again; if none is, it says so and points to ``meepearl set-code``.

``meepearl check-internet``
   Asks nothing and writes nothing. It prints one or two plain lines per check,
   each starting with ``ok:``, ``to do:`` or ``cannot tell from here:``, then
   how many things are to do. Nothing is sent but the look-up of the public
   name, which the system makes as for any name; the only connection is to the
   computer itself.
   Run it with ``sudo``, like the others, so that it looks at the folder the
   service uses. ``sudo meepearl-setup-pi --check`` runs this same command.

What the commands keep
~~~~~~~~~~~~~~~~~~~~~~

These are the files, in the folder described above, that the commands write or
remove.

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - File
     - Written or removed by
   * - ``password``
     - Written by ``set-password``; removed by ``reset-password``.
   * - ``session.key``
     - Removed by ``set-password`` and ``reset-password``: Meepearl makes a new
       one at its next start, so every session that was open ends.
   * - ``one-time-code``
     - Written by ``set-code``; removed by ``reset-code``.
   * - ``access-keys``
     - Removed by ``reset-passkeys``, together with ``access-keys.unreadable``
       and ``access-keys-only``.
   * - ``sign-ins``
     - The journal shown as :ref:`Recent sign-ins`: the reset commands add a
       line to it, shown as coming from the terminal.

Exit statuses of meepearl
~~~~~~~~~~~~~~~~~~~~~~~~~

Each command ends with status 0 when it did what it was asked, or when there
was nothing to do. It ends with status 1 when something was not done: the two
passwords were not the same, the folder cannot be looked into or written to, a
file could not be removed, a folder was left alone because it belongs to
another account or is reached through a link, or, for ``check-internet``,
something is left to do. A word that is not a command prints the list of
commands and ends with status 2.

``meepearl`` alone, which starts Meepearl, ends with status 75 when a port it
needs is in use or not allowed.

The ``meepearl-setup-pi`` script
--------------------------------

The script is run as root, so with ``sudo``; run by another account, it says so
and changes nothing. It can be run again at any time: what is already done is
left as it is. See :ref:`Automated setup` for how it fits in the installation.

Without ``--only``, it does the USB drive and the serial port, then asks for
Meepearl's password (at least 14 characters, typed twice, not shown) and starts
Meepearl. That needs a terminal: when the command is given to ``ssh``, add
``-t``. The certificate, the firewall and the shared folder are done only when
asked for with ``--only``.

The options
~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - What it does
   * - ``--only PART``
     - Does one part only. The parts are in `The parts`_. Given once.
   * - ``--size MB``
     - The size of the USB container ``/piusb.bin``, in megabytes (2048 when
       left out). A whole number. Used by the USB part, only when the container
       is made. See :ref:`Automated setup`.
   * - ``--dry-run``
     - Prints what would be done without changing anything, and asks nothing.
       Goes with every part.
   * - ``--force``
     - Skips the check that the computer is a Raspberry Pi or an Armbian
       board. The USB part is then done as for a Raspberry Pi.
   * - ``--domain NAME``
     - With ``--only certificate``: the Internet name of the board, in lower
       case. It is required for the certificate part. See :ref:`A certificate
       from Let's Encrypt`.
   * - ``--dns-provider NAME``
     - With ``--only certificate``: where the name is kept (``bookmyname`` when
       left out), in lower case. Its login and password are asked at the
       terminal and kept for the renewals. See :ref:`Another DNS provider`.
   * - ``--email ADDRESS``
     - With ``--only certificate``: an address given to Let's Encrypt with the
       account. Optional; without spaces.
   * - ``--add-backports``
     - With ``--only certificate``: lets the script add Debian's
       ``trixie-backports`` source and install ``lego`` from it, when ``lego``
       4.25.2 or later is not there yet.
   * - ``--confirm``
     - With ``--only firewall``: keeps the firewall that is on trial, so that
       it stays on after a reboot. Run it in the new ssh session. See
       :ref:`The trial of the firewall`.
   * - ``--undo``
     - With ``--only firewall``, ``--only certificate`` or ``--only share``: takes
       that part back. See :ref:`Taking the firewall away`, :ref:`Going back` and
       :ref:`Turning it off`.
   * - ``--check``
     - Looks, without changing anything, at what is left to do to be reached
       from the Internet: it runs ``meepearl check-internet``. Given alone. See
       :ref:`Checking from this computer`.
   * - ``-h``, ``--help``
     - Shows the help text, and ends with status 0.

The parts
~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Part
     - What it does
   * - ``usb``
     - Sets up the USB drive the printer sees and the serial port. A restart
       is needed afterwards. See :ref:`Automated setup`.
   * - ``password``
     - Asks for Meepearl's password (it is not asked again once chosen), then
       starts Meepearl and gives the address to open.
   * - ``certificate``
     - Gets a certificate from Let's Encrypt for the name given with
       ``--domain``, puts it in Meepearl's page and renews it by itself. Done
       only when asked for, once the password is chosen. See :ref:`A
       certificate from Let's Encrypt`.
   * - ``firewall``
     - Puts a firewall on for the Internet, for a trial of 5 minutes that
       takes itself away unless it is kept with ``--confirm``. Done only when
       asked for. See :ref:`A firewall for the Internet`.
   * - ``share``
     - Shares the folder of the printer's files on the local network, with Samba,
       under a password of its own that it asks for. Done only when asked for.
       See :doc:`network-folder`.

What the script refuses
~~~~~~~~~~~~~~~~~~~~~~~

The script checks the options before it changes anything. When a combination
is refused it prints one of these lines, then its help text, and ends with
status 1. Where the line ends with a list of options, that list is the options
that were given.

.. list-table::
   :header-rows: 1
   :widths: 46 54

   * - What was given
     - What the script says
   * - ``--size`` without a whole number
     - ``--size takes a whole number of megabytes``
   * - ``--only`` twice
     - ``--only is given once``
   * - ``--only`` with another word than a part
     - ``unknown part:``
   * - ``--dns-provider`` with something other than lower-case letters and
       digits
     - ``--dns-provider takes a name in lower case, such as bookmyname``
   * - ``--email`` with no address, with spaces, or starting with a dash
     - ``--email takes an address, without spaces``
   * - An option that is not in `The options`_
     - ``unknown option:``
   * - ``--check`` with any other option
     - ``--check is given alone``
   * - ``--confirm`` without ``--only firewall``
     - ``Not without --only firewall: --confirm``
   * - ``--undo`` with a part other than firewall, certificate or share
     - ``Nothing to take back for this part: --undo is for --only firewall, --only certificate or --only share.``
   * - ``--undo`` with ``--confirm``
     - ``--undo and --confirm are not given together``
   * - ``--undo`` with ``--only certificate`` and any of ``--size``,
       ``--force``, ``--domain``, ``--dns-provider``, ``--email`` or
       ``--add-backports``
     - ``Not with --undo:``
   * - ``--domain``, ``--dns-provider``, ``--email`` or ``--add-backports``
       without ``--only certificate``
     - ``Only with --only certificate:``
   * - ``--size`` or ``--force`` with ``--only firewall``
     - ``Not with --only firewall:``
   * - ``--size`` or ``--force`` with ``--only share``
     - ``Not with --only share:``

``--only certificate`` without ``--domain``, or with a name that is not one in
lower case, is refused a little later, before anything is changed, with
"``--domain takes a name such as printer.example.org, in lower case.``".

Any other mistake in the line ends the same way: nothing is changed.
``--dry-run`` can be added to any line that is accepted, except ``--check``.

Exit statuses of the script
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Status 0 when the work is done, and for ``--help``. Status 1 when a line is
refused, when the script is not run as root, or when a part cannot be
finished: the script gives the reason. When a command that the script runs fails, such
as ``apt-get``, the status can be the one of that command. Status 130 when it is
interrupted while the certificate is being made. ``--check`` ends with the status of
``meepearl check-internet``: 0 when nothing is left to do, 1 when something is.

:doc:`setup-script`, :doc:`internet` and :doc:`troubleshooting` put these
subjects back in the whole installation; what the page asks of the password is
in :doc:`password-and-settings`, and the certificate the page uses in
:doc:`https`.
