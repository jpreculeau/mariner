Local network and Internet
==========================

Meepearl is made for the network of a home or a workshop. Should it be
reached from the Internet all the same (a port of the router forwarded to
it), part of what it does stays for the local network alone.

.. warning::

   Being reachable from the Internet is new in this version, and has been
   tried on few installations. A VPN stays the safer way to reach Meepearl
   from outside. If you forward a port all the same:

   - forward **the HTTPS port alone** (5443 on the computer). Never the
     port in the clear (5000), nor the one of SDCP (3030): they are for
     the local network;
   - set up the one-time code first, from the local network (see below);
   - read `When the Internet looks local`_: on some routers, and behind
     some providers, strangers look like computers of the house;
   - keep the computer's clock right (it is, on a computer that reaches
     the Internet): the one-time code depends on it;
   - keep the system itself up to date, not Meepearl alone: ``sudo apt
     update``, then ``sudo apt full-upgrade``. The package
     ``unattended-upgrades`` (``sudo apt install unattended-upgrades``) puts
     the security fixes in by itself.

What is kept for the local network
----------------------------------

- **What serves slicers**: the UVtools addresses (``/uvtools/…``), SDCP
  (its port, and the answer to a slicer looking for printers). Slicers give
  no password; from the Internet they would be open to anyone.
- **Stopping or restarting the computer** (``/api/host/shutdown`` and
  ``/api/host/reboot``), even signed in. ``host_commands = true`` under
  ``[internet]`` allows it.
- **The diagnostic report** (``/api/diagnostics``), even signed in: it says
  what the printer and the computer are.
- **Saving the settings and putting them back** (``/api/backup``), even signed
  in: the file tells names, addresses and the history of prints (see
  :ref:`Saving the settings and putting them back`).
- **The link to Home Assistant** (``/api/home_assistant``), even signed in: it
  has Meepearl speak to another computer. The heater and the fan set up there can be
  switched from the home page by who is signed in, from the Internet too: switching the
  heater on is then to be confirmed (see :doc:`home-assistant`).
- **The link to HomeKit** (``/api/homekit``), even signed in: it shows the code that pairs an
  iPhone (see :doc:`homekit`).
- **The link to MQTT** (``/api/mqtt``), even signed in: it too has Meepearl speak to
  another computer (see :doc:`mqtt`).
- **Setting a print for later**, or having it wait until it is warm: the printer would start
  with nobody next to it. This one is answered with the code ``wait_local_only``, and the log
  does not say it.
- **Moving the plate** (``/api/plate``), even signed in: nobody would be next to the printer
  (see :ref:`help-plate`). Having the resin stirred before a print, or starting one that
  waits for the resin to be stirred, is answered with the code ``stir_local_only`` (see
  :ref:`help-stir-first`).
- **Asking a robot for something**, and setting one up (``/api/robots``), even signed in:
  nobody would be there to see that the way is clear (see :doc:`robots`).
- **Adding and removing cameras** (``/api/cameras/settings``), even signed in:
  Meepearl then asks the addresses it was given. Their pictures are shown to who
  is signed in, from the Internet too (see :doc:`cameras`).
- **Updating Meepearl** from its page, even signed in. This one is answered with the code
  ``update_local_only``, and the log does not say it (see :ref:`Updating from the page`).
- **How Meepearl reaches the printer**, even signed in: it is neither shown nor changed
  from the Internet, and the log does not say it (see :doc:`screens`).

From an address that is not local these are answered ``403`` with the code
``local_network_only``, a file before any of it is taken in, and the log
says who was refused. The page itself, and everything else it does once
signed in, is answered as on the local network.

On an installation from the ``.deb`` or ``.rpm`` package, the "Shut down" and
"Restart" buttons rely on ``polkit``, which gives the account Meepearl runs
under the right to stop and restart the computer. With the ``.deb`` it also gives it
the right to start the update of Meepearl (see :ref:`Updating from the page`), and
nothing else. It is
installed with the package (``polkitd`` is recommended, so it is missing only
where recommended packages were turned off). Where it is missing, or where
the computer does not take the command, the page says "The computer Meepearl
runs on did not accept the command. Meepearl may not have the right to stop or
restart it." and the log has the reason; see :doc:`troubleshooting`.

The computer then stops or restarts at once: other sessions open on it, a
login over SSH included, are closed without being asked. To take that right
away from Meepearl, create the file
``/etc/polkit-1/rules.d/10-mariner3d-refused.rules`` with the lines below
(``sudo nano /etc/polkit-1/rules.d/10-mariner3d-refused.rules``, paste, save).
It is read before the rule the package ships, and the two buttons are refused
again, at once:

.. code-block:: javascript

   polkit.addRule(function(action, subject) {
       var refused = [
           "org.freedesktop.login1.power-off",
           "org.freedesktop.login1.power-off-multiple-sessions",
           "org.freedesktop.login1.reboot",
           "org.freedesktop.login1.reboot-multiple-sessions"
       ];
       if (subject.user == "mariner" && refused.indexOf(action.id) >= 0) {
           return polkit.Result.NO;
       }
   });

Signing in from the Internet
----------------------------

- **The password is not chosen from there.** On a Meepearl that has none
  yet, a visitor from the Internet is refused (``local_network_only``):
  choose it from the local network, or with ``sudo mariner set-password``.
- **An access key replaces the password and the one-time code.** Where the
  page is open at its public name, **Use an access key** signs in
  with the lock of the phone or computer, and it works even where no
  one-time code is set up. See :ref:`Access keys`
  for how to add one.
- **A one-time code is asked besides the password.** Six digits that an
  application of the phone gives and that change every half minute (any
  application that speaks TOTP: Aegis, FreeOTP, Google Authenticator…). A
  password that was guessed, or read somewhere, opens nothing without the
  phone. Until a code is set up, no password signs in from the Internet
  (``403`` ``code_not_set``); an access key does. It is set up, and done away with, from the
  local network alone, by who is signed in, in the page's settings
  ("One-time code"): the page gives a key to type into the application,
  or a link that opens it on the phone, then asks for a first code to
  check that the phone took it in. A code serves once. Sent to
  ``/api/auth/login`` as ``code``, beside ``password``; which of the two
  was wrong is not told.
- **Signed in at home is not signed in outside.** On the local network the
  password is enough; a session opened that way is asked to sign in again,
  with the code, once it comes from the Internet (a phone that leaves the
  house, a cookie that was copied). One opened with the code, or with an access
  key, holds everywhere, with three exceptions: one opened with a key that
  was removed since, or with a code that was replaced or removed since, is
  no longer answered from the Internet; and turning "Only access keys from
  the Internet" on ends, for good, every session opened from the Internet
  with the code: it is not answered from there again, even once the setting
  is off (sign in again).
- **The page does not offer what would be refused**: seen from the
  Internet, the "Computer" part of the settings says that the computer is
  stopped and restarted from the local network alone.
- **Wrong passwords from the Internet are counted together**, whatever
  addresses they come from, and so are access keys that are refused. At
  20 within the hour, signing in from the Internet is closed until the
  oldest is an hour old (``429`` ``sign_in_closed``, and a line in the log),
  with an access key as with a password. The button **Use an access key** then says "Too many failed sign-ins from the Internet: signing in
  from there is closed for now. Try again later, or sign in from the local
  network."; the password form says that signing in from there is closed for
  so many minutes, and that it works from the local network. Who is already signed in
  stays so, and signing in from the local network goes on as before, with
  counts of its own: a stranger can keep you from signing in from outside
  for a while, never at home. These counts are forgotten when Meepearl
  restarts.
- **A right password with a wrong code is counted apart, and kept.**
  Unless it was you (a code mistyped, or used a second time: a code works
  once), it means somebody has the password and is guessing at the code. The
  stranger is told what a wrong password is told; the journal of sign-ins
  says it as it is. After ten of them with no sign-in between (signing in
  with an access key from the Internet does not count), signing in
  from the Internet is closed (``403`` ``code_locked``) until somebody
  signs in from the local network, or the password is replaced any way
  but from the Internet (changed in the page at home, set from a terminal,
  or chosen again after ``reset-password``), or a new code is set up from
  a terminal (``reset-code`` then ``set-code``).
  Unless the wrong codes were your own, change the password: somebody else
  has it. An access key still
  signs in while it is closed this way (not while it is closed by twenty
  failed sign-ins within the hour, above). A phone lost or changed: see
  :doc:`password-and-settings`.
- **Only access keys from the Internet.** A box to tick in the page's settings
  (**Settings**, **Access**, **Access keys**) that has Meepearl refuse the password and
  the one-time code from the Internet, whoever types them: only access keys
  sign in from there. On the local network the password always works.
  Browsers signed in from the Internet with the password and the code are
  signed out from there for good when it is turned on (on the local network
  they stay signed in: to sign them out there too, change the password);
  turning it off lets the password and code sign in again, but brings no
  earlier session back. See
  :ref:`Only access keys from the Internet` before turning it on.

Its name and its certificate
----------------------------

.. code-block:: toml

   [internet]
   public_name = "printer.example.org"
   public_port = 443

   [https]
   # Copies that Meepearl's account can read: see "A certificate of your own"
   # in the page about HTTPS.
   certificate = "/etc/mariner/printer.example.org.fullchain.pem"
   key = "/etc/mariner/printer.example.org.privkey.pem"

- ``public_name`` is the name Meepearl has on the Internet. Meepearl answers
  to it without it being listed under ``allowed_hosts``.
- ``public_port`` is the port the router listens on, where it is not the
  one it passes on to (443 outside, 5443 on the computer, say; 443 is what
  the example above says, and what is taken where it is left out). Asked for
  in the clear under its public name, the page is sent on to that port.
  It is also part of the address at which access keys are made: with
  ``public_port = 8443``, open the page at
  ``https://printer.example.org:8443`` to add a key. With 443, the port is
  not written. The port Meepearl itself serves HTTPS on (``port`` under
  ``[https]``, 5443 unless set, which makes ``https://printer.example.org:5443``)
  works for adding a key too, where it can be reached. A key made with the
  page open at the name with any other port is refused, and the page says
  "The access key was made at another address than the one Meepearl expects:
  its public name, with the port set as public_port. Open the page at that
  address, or set public_port under [internet] in Meepearl's configuration to
  the port the router listens on, restart Meepearl, and start again." Some
  routers do
  not answer a computer of the house that calls the house's own public name:
  from home the address may not open even when it is right, and the key is
  then added from outside the house (a phone on mobile data, signed in with
  the password and the one-time code, which has to be set up first).
  Behind a relay that encrypts in front of Meepearl, keys are made and used
  at the address the browser shows, which is the one ``public_port`` makes;
  the relay has to pass the public name on to Meepearl as the browser gave it
  (``proxy_set_header Host $http_host;`` for nginx), or keys are not offered.
- The certificate of a public name comes from an authority (Let's Encrypt
  and the like) and is renewed every other month or so by a program of its
  own. Meepearl looks at the two files every few seconds and takes a renewed
  certificate without being restarted: pages that are open stay open. A
  pair that cannot be used (half written, a key that is not the
  certificate's) is said in the log once, and the one in use is kept.
  Meepearl's account must be able to read both files: see
  :doc:`https`, "A certificate of your own", for what the usual program
  (certbot) leaves of that to do. The set-up script can also get and renew
  one by itself: see `A certificate from Let's Encrypt`_.

A certificate from Let's Encrypt
--------------------------------

A certificate that browsers accept without a warning, for the name you
reach Meepearl by from the Internet: that is what this is for. It is optional.
Without it, Meepearl keeps its own certificate, which works, with the warning
the first time (see :doc:`https`).

**What you need**

- a name of yours (a domain, or a sub-domain such as
  ``printer.example.org``) whose DNS is kept at BookMyName, or at another
  provider that lego knows (see `Another DNS provider`_). To use Meepearl from the
  Internet, it has a record that points to your home's public address; to use it at
  home alone, it needs none (see :ref:`What an access key needs`). Keeping that record up to date when
  your home's address changes is not something Meepearl does;
- Debian 13 (trixie), or Raspberry Pi OS based on it;
- Meepearl's password already chosen (``sudo mariner3d-setup-pi``, or
  ``--only password``).

**The command**

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only certificate --domain printer.example.org

This part is never done unless you ask for it. It takes a terminal (over
SSH, an ordinary session is one; when the command is given to ``ssh``, add
``-t``). The options:

- ``--add-backports``: lets the script add Debian's ``trixie-backports``
  source, in ``/etc/apt/sources.list.d/mariner3d-backports.sources``, and
  install lego from it, lego alone. Without it, and where lego 4.25.2 or
  later is not installed, the script stops, says so, and has changed
  nothing;
- ``--email``: an address given to Let's Encrypt with the account. It is
  optional;
- ``--dns-provider``: where the name is kept, as lego names it. It is
  ``bookmyname`` when the option is left out;
- ``--dry-run``: says what would be done, asks nothing and changes nothing.

**What it does**, in this order:

#. It checks everything it can before changing anything: the package, the
   password, the name, the Debian release, lego and the files of the DNS
   provider's login. If something is missing it says so and stops: nothing
   was changed.
#. It installs lego, if it was not there and ``--add-backports`` was given.
#. For BookMyName, it asks at the terminal for the login and the password,
   and keeps them in files that only root can read. A login and a password
   already kept are not asked again.
#. It makes a trial with Let's Encrypt's test service first. Proving the
   name through the DNS can take up to ten minutes.
#. It gets the certificate, and puts it in ``/etc/mariner/tls``.
#. It tells Meepearl to use it, and restarts Meepearl when that is new.
#. It switches the daily renewal on.

If a step fails, the program says so and stops. What was done before stays
(lego, the folders), so that running the same command again goes on from
there. The login and password stay once a trial has passed with them, for the
DNS provider of that trial. When the
trial fails with values that no trial has passed with yet, they are not kept
and are asked again (for another provider, the files are left as they are).
To type them again later, delete the two files in
``/etc/mariner3d-acme/credentials`` and run the command: the trial is made
again at once. A trial or a certificate that was not obtained puts nothing in
place: Meepearl keeps the certificate it had, and the settings of the renewal
are put back as they were (or not left at all, when there were none). If a
certificate for that name, good for 30 days at least, is already in place, it
is not asked for again, unless the login or the password is new, or the DNS
provider is another one: that is tried at once with the test service. An
address left out of a later run stays the one given before; with another
address, the certificate is asked for again. Run the command again, for
another name, or to check that everything is in place.

**Where things are kept**

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - File or folder
     - What it holds, and who can read it
   * - ``/etc/mariner3d-acme/renew.conf``
     - The name, the DNS provider and the address given, if any. Root only.
   * - ``/etc/mariner3d-acme/credentials/``
     - The login and password of the DNS provider, one file for each. Root
       only.
   * - ``/etc/mariner3d-acme/credentials.verified``
     - Says that a trial passed with what the folder holds, for that DNS
       provider. Root only.
   * - ``/var/lib/mariner3d-acme/``
     - What lego keeps (its account, the certificate and its key), and
       ``last.log``. Root only.
   * - ``/etc/mariner/tls/``
     - The copy Meepearl reads: ``fullchain.pem`` and ``privkey.pem``. Root,
       and Meepearl's account.
   * - ``/etc/mariner/config.d/50-certificate.toml``
     - Tells Meepearl to use that pair, and sets ``public_name`` to your
       name. Everyone can read it.

**Renewal**

A timer looks at the certificate once a day (at a time of the day that
varies by up to six hours), and has it renewed when it has less than 30
days left. To see when it runs next:

.. code-block:: shell-session

   $ systemctl list-timers mariner3d-acme-renew.timer

To renew by hand, and read what it said:

.. code-block:: shell-session

   $ sudo systemctl start mariner3d-acme-renew.service
   $ journalctl -u mariner3d-acme-renew

Meepearl takes the renewed certificate without being restarted. A copy of
lego's last output is kept in ``/var/lib/mariner3d-acme/last.log``. If it
does not work, see :doc:`troubleshooting`.

Another DNS provider
~~~~~~~~~~~~~~~~~~~~

Name the provider with ``--dns-provider``, as lego does, and put its values
in ``/etc/mariner3d-acme/credentials`` first: one file for each, named as
lego names the variable (``lego dnshelp -c NAME`` lists them, with their
names in capitals), readable by root alone. The values are typed, not
written in a command: that way they are not left in the history of the
shell.

.. code-block:: shell-session

   $ sudo install -d -m 0700 /etc/mariner3d-acme /etc/mariner3d-acme/credentials
   $ sudo bash -c 'umask 077; IFS= read -r -s -p "Value: " v; echo; printf "%s" "$v" > /etc/mariner3d-acme/credentials/NAME'

Replace ``NAME`` with the variable's name, type its value (it is not shown),
and press Enter. Do it again for each variable. Then run the command
above with ``--dns-provider`` and the provider's name.

Going back
~~~~~~~~~~

To have Meepearl use its own certificate again:

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only certificate --undo

It takes no name or other option. Meepearl's page uses its own certificate
again: browsers warn about it once more. The certificate is no longer
renewed. The public name that the certificate part had set is gone with
the file, so signing in with an access key, and from the Internet by that
name, is off until the certificate part is run again, or until
``public_name`` is written in ``/etc/mariner/config.toml``. If the router
forwards a port to this computer for Meepearl and Meepearl is no longer to be
reached, remove the forwarding rule. The login and password of the DNS
provider, the settings and the certificates are kept, so that running the
certificate part again takes them up.

By hand, the same is:

.. code-block:: shell-session

   $ sudo systemctl disable --now mariner3d-acme-renew.timer
   $ sudo rm /etc/mariner/config.d/50-certificate.toml
   $ sudo systemctl try-restart mariner3d

The script restarts Meepearl only if that file was there, and only when
Meepearl is running. By hand, the restart is needed only if the file was
there; ``try-restart`` leaves Meepearl alone when it is stopped, as the
script does.

That file also set ``public_name``: put it in ``/etc/mariner/config.toml``
if you want to keep it. What else was made can be deleted once you do not
need it: ``/etc/mariner/tls``, ``/etc/mariner3d-acme``,
``/var/lib/mariner3d-acme`` and, if the script added it,
``/etc/apt/sources.list.d/mariner3d-backports.sources``. Purging the package
(``sudo apt purge mariner3d``) removes these too.

The router, and the one-time code
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The script ends by saying what is left: forward port 443 of the router to
port 5443 of the computer (the HTTPS port alone), and set up the one-time
code from home. Both are explained at the top of this page and in
`Signing in from the Internet`_.

A firewall for the Internet
---------------------------

Meepearl can put a firewall of its own on this computer. It is a table of the
system's firewall (nftables): from the local addresses (see `What is
local`_), except those under ``not_local``, everything goes as before; from
any other address, Meepearl's HTTPS page alone answers. The firewall goes by
the address a connection comes from, not by the way it comes: a VPN that
gives private addresses (a WireGuard network in ``10.x``, or the IPv6
addresses of Tailscale) gets everything, as at home, unless its network is
under ``[internet] not_local``; one that gives other addresses (such as the
``100.x`` of Tailscale) gets Meepearl's page alone, unless its network is
under ``[internet] local_networks``. To give a network
of private addresses Meepearl's page alone (for Tailscale's IPv6 addresses:
``fd7a:115c:a1e0::/48``), put it under ``not_local``. So a rule of the
router that forwards more than was meant, or an address of this computer that
can be reached without the router (over IPv6), shows nothing else of it. It
is optional.

It uses the list under `What is local`_: the same networks, with
``[internet] local_networks`` and ``not_local`` as they are. There is one
difference. Computers at home that reach this computer by its IPv6 Internet
address are treated as the Internet by the firewall: they get Meepearl's page,
and anything else is refused at once (a TCP connection is reset, anything
else is answered "administratively prohibited"), so that most programs try the
local address at once.

The command of the firewall
~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only firewall

It needs Debian 13 (trixie), or Raspberry Pi OS based on it, and nftables
(``sudo apt install nftables``). This part is never done unless you ask for
it: the default run of the script does not touch the firewall. With
``--dry-run`` it prints the rules and changes nothing.

Before the firewall is put on
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The script checks before it changes anything. When it refuses, it says so.
Nothing was changed. Among what it checks, and what to do when it refuses:

- **Another firewall manager.** If ufw is turned on, or firewalld is running,
  it says "Another firewall manager (ufw) is in charge on this computer" and
  asks you to add Meepearl's rule there instead. Two programs writing the
  rules would work against each other.
- **Settings that cannot be read.** An entry of ``[internet]
  local_networks`` or ``not_local`` that is neither an address nor a network
  is listed under "Meepearl's settings cannot be used as they are", and the
  script stops: the firewall would leave it out. Write
  each as an address or a network, such as ``192.168.1.0/24``, in
  ``/etc/mariner/config.toml`` (or the file under ``/etc/mariner/config.d``
  that holds it).
- **Rules that nft refuses.** It says "nft refused Meepearl's firewall
  rules."
- **A connection open now that the firewall would limit.** It says "A
  connection is open from" an address, and that new connections from there
  would be refused. Three cases are named. If it is your own session from
  home, it came by the IPv6 Internet address of this computer: open a new
  session by the local address (for example ``ssh -4 pi@192.168.1.20``) and
  run the command again from there. If it is another network of yours (a
  VPN), add it under ``[internet] local_networks`` in
  ``/etc/mariner/config.toml``. If it is not yours (a visitor from the
  Internet), do not add it: wait until it has closed, or close the router's
  forwarding of that port, then run the command again. A visit of Meepearl's
  own page from outside does not stop it.

It also checks that the package is complete, that the system is Debian 13,
that nftables and systemd-run are installed, and that it can read the open
connections.

Two things it only says. One is "A VPN interface (tailscale0) is here. The
firewall goes by the address a connection comes from: from a private address
(10.x, 192.168.x, fd…) not under [internet] not_local, nothing is limited,
as at home; from another one (such as 100.x), Meepearl's page alone, unless its
network is under [internet] local_networks." (with the name of the interface).
The other is "Ports published by containers (Docker) are not covered by this
firewall."; see `What the firewall does not cover`_.

The trial of the firewall
~~~~~~~~~~~~~~~~~~~~~~~~~

The firewall is not kept at once. It is put on for 5 minutes, as a trial, so
that a mistake cannot shut you out for good. In this order:

#. A firewall you had kept, and the timer and the table of an earlier trial,
   are put aside.
#. A timer of 5 minutes is started. It takes the firewall away by itself
   when it ends.
#. The table is loaded.
#. The script prints what to do next. This is what it prints:

   .. code-block:: text

      The firewall is on for 5 minutes, as a trial.
      Open a NEW ssh session to this computer, and in it run:
        sudo mariner3d-setup-pi --only firewall --confirm
      Open it by this computer's local address (not its Internet one), and do not
      confirm from this session: it stays open whatever the firewall does.
      If the new session does not open, do nothing: after the 5 minutes the
      firewall is taken away by itself, and everything is as before.

   When the trial is of a firewall you had kept, the script first says "The
   firewall you had kept is on trial again, with the settings as they are
   now.", and its last lines are: "If the new session does not open, do
   nothing: after the 5 minutes the firewall is taken away by itself, the one
   you had kept too: there is then no firewall of Meepearl's. Find why the
   session did not open, then run this again."

If the new session opens and the command runs, the firewall is kept, and the
script says "The firewall is kept: from addresses that are not local, only
Meepearl's page answers." If you do nothing, the firewall is taken away by
itself after the 5 minutes. A restart of the computer during a trial leaves
no firewall, also when the trial was of a firewall you had kept: run the
firewall part again and confirm it.

Once the firewall is kept
~~~~~~~~~~~~~~~~~~~~~~~~~

It is loaded at each start of the computer, before the network is up, and
made again from Meepearl's settings each time. After changing ``[https]
port``, ``local_networks`` or ``not_local``, run ``sudo mariner3d-setup-pi
--only firewall`` again. The script says "The firewall you had kept is on
trial again, with the settings as they are now.": it has to be confirmed
again; if it is not, it is taken away after the 5 minutes, and stays away.

Taking the firewall away
~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only firewall --undo

It takes the firewall away whether it is kept or on trial.

What the firewall puts in place
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Name
     - What it is
   * - ``/usr/lib/mariner3d/firewall-load``
     - The program that makes the rules from Meepearl's settings, loads them
       and takes them away. It comes with the package.
   * - ``mariner3d-firewall.service``
     - The service that loads the table at each start. It is enabled when the
       firewall is kept.
   * - ``mariner3d-firewall-undo.service``
     - What the timer of a trial (``mariner3d-firewall-undo.timer``, there
       during a trial only) starts after 5 minutes: it takes away a firewall
       that was not confirmed.
   * - ``inet mariner3d``
     - The table itself, in the kernel. To see it:
       ``sudo nft list table inet mariner3d``.

Nothing of it is kept in a file of its own: the table exists if the service
is enabled, and it is made again from the settings each time.

What the firewall does not cover
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Ports published by containers, and traffic that only passes through this
  computer.
- Only Meepearl's table is Meepearl's: other tables are left as they are, and
  another firewall manager is refused.
- Stopping the service by hand (``sudo systemctl stop mariner3d-firewall``,
  or the same for ``nftables``) takes the table away until the computer is
  started again. So does anything that clears every table of the firewall,
  such as starting ``nftables`` while it was not running, or ``nft flush
  ruleset``. ``mariner check-internet`` then says that the firewall is kept but
  not loaded.
- After ``sudo apt remove mariner3d`` the table is taken away. The firewall
  may stay marked as kept, and a later installation of the package would then
  load it again at the next start: run ``--undo`` before removing if you do
  not want that. ``sudo apt purge mariner3d`` (which removes Meepearl
  itself too) forgets it.

Checking from this computer
---------------------------

.. code-block:: shell-session

   $ mariner check-internet

The same is done by ``sudo mariner3d-setup-pi --check``. It only looks. It
changes nothing. Each line begins with one of three words:

- ``ok:`` this is in place;
- ``to do:`` something is left to do, and the line says what;
- ``cannot tell from here:`` this computer cannot see it.

It ends with 1 when something is to do, or when it cannot run, with 0
otherwise. Run with ``sudo``
where it says that it may not look.

What the check looks at
~~~~~~~~~~~~~~~~~~~~~~~

#. The settings: that a public name is set, and that HTTPS is on.
#. That Meepearl answers on this computer, on its HTTPS port.
#. The certificate: that it is one a browser trusts for the public name, and
   how many days it has left.
#. The renewal: that its timer is enabled, where the certificate part was
   used.
#. Signing in: that a password is chosen, and a one-time code or an access
   key.
#. The name: what the public name leads to. A private, loopback or
   link-local address is ``cannot tell from here:``, not to do: a local DNS,
   or a line of ``/etc/hosts``, may answer so inside the home while the
   public record is right; check from a phone on mobile data that it leads to
   the router's public address. An address that a provider shares among its
   customers is to do: it cannot be reached from the Internet.
#. The firewall: whether a trial waits to be confirmed, whether it is kept,
   whether it is loaded. Where it is, the check adds: "After changing
   Meepearl's settings: ``sudo mariner3d-setup-pi --only firewall``". If the
   name leads to this computer's own IPv6 address and no firewall is kept,
   that is to do.
#. Whether a recent wrong password was seen as coming from the Internet:
   ``ok:`` if any wrong password of the last 30 minutes was seen as coming
   from the Internet, whatever came after it. If every recent wrong password was
   taken for local, it is ``cannot tell from here:``, for it may have been your phone on
   mobile data behind a router that passes connections on under its own
   address (see `When the Internet looks local`_). An entry dated in the
   future is passed over.
#. The router, for which it can only say what the rule to have is.

Nothing is sent but the look-up of the public name, which the system makes
as for any name; the only connection is to this computer itself.

What the check cannot see
~~~~~~~~~~~~~~~~~~~~~~~~~

It cannot tell whether the router forwards the port, nor whether the name
leads to the router. The test it proposes: from a phone on mobile data (not
the house's Wi-Fi), open ``https://`` and the public name, type a wrong
password once, then run the check again. See also `When the Internet looks
local`_.

Under load
----------

Meepearl cannot keep strangers from leaning on its door. It keeps them from
shutting you out at home, and from bringing it down:

- of the 64 connections it takes at once, the Internet holds 24 at most,
  and one address 8: what comes from there never takes the room of the
  local network;
- one device of the local network holds 36 at most, so that one gone wrong
  does not keep the others out. A relay on another computer of the house counts
  as one device, whoever it speaks for: have it keep its connections to Meepearl
  open, and few;
- one address opens 30 new connections in ten seconds at most, the whole
  Internet 150: each one over HTTPS costs the computer some work;
- a connection from the Internet that asks nothing within ten seconds is
  closed, as is one that takes longer than that to say what it asks for;
  one that was answered is closed after thirty seconds with nothing more
  asked;
- over IPv6, where whoever has one address has billions, a network counts
  as one address;
- a connection from the Internet that sends many requests in one go has
  four of them answered and is then closed; a browser sends one at a time;
- whoever is sent much and reads none of it is taken for gone, after three
  seconds from the Internet and a minute on the local network: it no
  longer holds what serves the others;
- an upload from the Internet that stops for more than thirty seconds is
  cut.

Connections turned away are counted in the log, a line a minute at most.
Of all this, addresses of the local network know only the 36 connections of
one device and the minute given to a reader that reads nothing. The port of
SDCP, which slicers speak to, takes 64 connections, 16 of them from one device,
closes those that ask for nothing within half a minute, and takes in 8 files at a
time from one device.

A small computer still has its limits: a flood wide enough fills the line
itself, and then nothing answers from outside until it stops. Home is not
touched, nor is a print under way: the printer reads its file by itself.

What is local
-------------

- this computer itself (``127.0.0.1``, ``::1``);
- the private ranges: ``10.x.x.x``, ``172.16.x.x`` to ``172.31.x.x``,
  ``192.168.x.x``, ``169.254.x.x``; over IPv6 ``fe80::…`` and ``fd…``;
- over IPv6, the network this computer has its own address in (its first
  64 bits): there every computer of a home has an address of the Internet.
  Where that network is shared with strangers (a hosting company, a hall
  of residence), list it under ``not_local``.

An address that cannot be read is not local.

**Not** ``100.64.x.x`` to ``100.127.x.x``. VPNs of the Tailscale kind give
such addresses, but so do providers that share one public address among
their customers, and those customers would be at home here. If you reach
Meepearl through such a VPN and want it treated as the local network, say
so: ``local_networks = ["100.64.0.0/10"]``. Left as it is, a VPN that gives
such addresses (the ``100.x`` of Tailscale) is treated as the Internet: the
one-time code is asked, which does no harm, and the firewall, if you use it,
lets only Meepearl's page through. A VPN that gives private addresses is
local, as at home, unless its network is under ``[internet] not_local``.

.. code-block:: toml

   [internet]
   # Taken for local besides the above.
   local_networks = ["203.0.113.0/24"]
   # Not local, whatever they look like.
   not_local = ["192.168.1.1"]
   # Stopping and restarting the computer from anywhere, once signed in.
   host_commands = false

An entry that is neither an address nor a network is passed over, and the
log says so at start.

When the Internet looks local
-----------------------------

Four set-ups make visitors look like local ones, and ``not_local`` is
there for them. To know whether yours is one: forward the port, open the
page from a phone **on mobile data, not on the house's Wi-Fi**, and look.
If the page asks for the one-time code (or says that none is set up), all
is well. If it asks for the password alone, the phone was taken for a
computer of the house. Type a wrong password on the phone, on purpose; then
sign in from the local network, open **Settings**, **Access**, **Recent sign-ins**, and
read the address that wrong password came from. The check described in
:ref:`Checking from this computer` proposes the same test.

- **A router that passes connections on under its own address.** Most keep
  the visitor's address; some replace it with their own (``192.168.1.1``,
  say). Set ``not_local = ["192.168.1.1"]``: slicers on the local network
  go on working, they do not come through the router.
- **A router whose own outside address is private**: behind a provider that
  shares addresses, or behind a second router. Its outside address (shown
  in the router's own pages as "WAN" or "Internet" address) then begins
  with ``10.``, ``172.16.`` to ``172.31.``, ``192.168.`` or ``100.64.`` to
  ``100.127.``, and other customers of the provider, or the computers of
  the network in between, arrive with such addresses. List that network
  under ``not_local`` (``not_local = ["10.0.0.0/8"]``, say). If it is the
  very range your own computers use, Meepearl cannot tell them from the
  strangers: do not forward a port there, and use a VPN.
- **A tunnel or a relay on this very computer** (cloudflared, a reverse
  proxy): everything arrives from ``127.0.0.1``. Set
  ``not_local = ["127.0.0.1"]``.
- **Docker, over IPv6.** Where the ports are published without an address
  (``-p 5443:5443``), a visitor who comes over IPv6 arrives with the address of
  Docker's own bridge, ``172.17.0.1`` most often. Publish them over IPv4 alone,
  as :doc:`install` does (``-p 0.0.0.0:5443:5443``). If you need IPv6, set
  ``not_local = ["172.17.0.1"]``: slicers that come over IPv6 are then
  refused too.
