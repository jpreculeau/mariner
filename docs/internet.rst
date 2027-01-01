Local network and Internet
==========================

Meepearl is made for the network of a home or a workshop. If you open it to the
Internet anyway, by forwarding a port of the router to it, part of what it does stays on
the local network only.

.. warning::

   Access from the Internet is new in this version, and has been tried on few
   installations. A VPN remains the safer way to reach Meepearl from outside. If you
   forward a port anyway:

   - forward **the HTTPS port alone** (5443 on the computer), never the plain HTTP port
     (5000) or the SDCP port (3030): those are for the local network;
   - set up the one-time code first, from the local network (see `Signing in from the
     Internet`_);
   - read `When the Internet looks local`_: with some routers, and behind some
     providers, strangers look like computers of the house;
   - keep the computer's clock right (it is, on a computer that reaches
     the Internet): the one-time code depends on it;
   - keep the whole system up to date, not just Meepearl: ``sudo apt
     update``, then ``sudo apt full-upgrade``. The ``unattended-upgrades`` package
     (``sudo apt install unattended-upgrades``) installs security fixes by itself.

What is kept for the local network
----------------------------------

All of this is refused from the Internet, even to someone who is signed in:

- **What serves slicers**: the UVtools addresses (``/uvtools/…``), SDCP
  (its port, and the answer to a slicer looking for printers). Slicers send
  no password: from the Internet, these would be open to anyone.
- **The shared folder**, if you turned it on: Samba serves it, and refuses it to addresses
  that are not local (see :doc:`network-folder`).
- **Stopping or restarting the computer** (``/api/host/shutdown`` and
  ``/api/host/reboot``). ``host_commands = true`` under ``[internet]`` allows it.
- **The diagnostic report** (``/api/diagnostics``): it describes the printer and the
  computer.
- **Saving the settings and putting them back** (``/api/backup``): the file holds names,
  addresses and the history of prints (see
  :ref:`Saving the settings and putting them back`).
- **The link to Home Assistant** (``/api/home_assistant``): it makes Meepearl talk to
  another computer. The heater and the fan set up there can still be switched from the
  home page once signed in, from the Internet too: switching the heater on then has to be
  confirmed (see :doc:`home-assistant`).
- **The link to HomeKit** (``/api/homekit``): it shows the code that pairs an iPhone (see
  :doc:`homekit`).
- **The applications that follow the prints** (``/api/apps``): it gives the keys that open a
  port of its own, which answers the local network alone (see :doc:`mobile-apps`).
- **The link to MQTT** (``/api/mqtt``): it too makes Meepearl talk to another computer
  (see :doc:`mqtt`).
- **Setting a print for later**, or having it wait until it is warm: the printer would start
  with nobody next to it. This request gets the code ``wait_local_only``, and the refusal is
  not written to the log.
- **Moving the plate** (``/api/plate``): nobody would be next to the printer
  (see :ref:`help-plate`). Having the resin stirred before a print, or starting one that
  waits for the resin to be stirred, gets the code ``stir_local_only`` (see
  :ref:`help-stir-first`).
- **Asking a robot for something**, and setting one up (``/api/robots``):
  nobody would be there to see that the way is clear (see :doc:`robots`).
- **Adding and removing cameras** (``/api/cameras/settings``): Meepearl then connects to
  the addresses it was given. Their pictures are shown to anyone signed in, from the
  Internet too (see :doc:`cameras`).
- **Updating Meepearl** from its page. This request gets the code ``update_local_only``,
  and the refusal is not written to the log (see :ref:`Updating from the page`).
- **How Meepearl reaches the printer**: from the Internet it can be neither seen nor
  changed, and the refusal is not written to the log (see :doc:`screens`).

From an address that is not local, these requests get ``403`` with the code
``local_network_only`` (for an upload, before any of the file is received), and the log
says who was refused. The page itself, and everything else it does once
signed in, works as on the local network.

On an installation from the ``.deb`` or ``.rpm`` package, the "Shut down" and
"Restart" buttons rely on ``polkit``, which gives the account Meepearl runs
under the right to stop and restart the computer. With the ``.deb`` it also gives it
the right to start the update of Meepearl (see :ref:`Updating from the page`), and
nothing else. ``polkitd`` is a recommended package of Meepearl's: it is missing only
where recommended packages were turned off. Where it is missing, or where
the computer refuses the command, the page says "The computer Meepearl runs on did not accept the
command. Meepearl may not have the right to stop or restart it." and the log gives the
reason; see :doc:`troubleshooting`.

The computer then stops or restarts at once: other sessions open on it, an SSH
session included, are closed without warning. To take that right
away from Meepearl, create the file
``/etc/polkit-1/rules.d/10-meepearl-refused.rules`` with the lines below.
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
       if (subject.user == "meepearl" && refused.indexOf(action.id) >= 0) {
           return polkit.Result.NO;
       }
   });

Signing in from the Internet
----------------------------

- **The password is not chosen from there.** On a Meepearl that has none
  yet, a visitor from the Internet is refused (``local_network_only``):
  choose it from the local network, or with ``sudo meepearl set-password``.
- **An access key replaces the password and the one-time code.** Where the
  page is open at its public name, **Use an access key** signs you in
  with the lock of the phone or computer, even where no
  one-time code is set up. To add one, see :ref:`Access keys`.
- **A one-time code is asked besides the password.** Six digits that an app on the
  phone gives and that change every thirty seconds (any TOTP app: Aegis, FreeOTP, Google
  Authenticator…). A password that was guessed, or read somewhere, opens nothing without
  the phone. Until a code is set up, no password signs in from the Internet
  (``403`` ``code_not_set``); an access key does. The code is set up, and removed, from the
  local network only, once signed in, in the page's settings
  ("One-time code"): the page gives a key to type into the app,
  or a link that opens it on the phone, then asks for a first code to
  check that the phone has it. A code works once. It is sent to
  ``/api/auth/login`` as ``code``, beside ``password``; the answer does not say which of
  the two was wrong.
- **Signed in at home is not signed in outside.** On the local network the
  password is enough; a session opened that way has to sign in again,
  with the code, as soon as it comes from the Internet (a phone that leaves the
  house, a cookie that was copied). A session opened with the code, or with an access
  key, holds everywhere, with three exceptions: one opened with a key that
  has since been removed, or with a code that has since been replaced or removed, gets
  no answer from the Internet any more; and turning "Only access keys from
  the Internet" on ends, for good, every session opened from the Internet
  with the code: these get no answer from there again, even once the setting
  is off (sign in again).
- **The page does not offer what would be refused**: seen from the
  Internet, the "Computer" part of the settings says that the computer is
  stopped and restarted from the local network only.
- **Wrong passwords from the Internet are counted together**, whatever
  addresses they come from, and so are access keys that are refused. At
  20 within the hour, signing in from the Internet is closed until the
  oldest is an hour old (``429`` ``sign_in_closed``, and a line in the log),
  with an access key as with a password. The button **Use an access key** then says
  "Too many failed sign-ins from the Internet: signing in
  from there is closed for now. Try again later, or sign in from the local
  network."; the password form says for how many minutes signing in from there is
  closed, and that it works from the local network. Anyone already signed in
  stays signed in, and signing in from the local network goes on as before, with
  counts of its own: a stranger can keep you from signing in from outside
  for a while, never at home. These counts are forgotten when Meepearl
  restarts.
- **A right password with a wrong code is counted apart, and kept.**
  Unless it was you (a code mistyped, or used a second time), it means somebody has the
  password and is guessing at the code. The stranger gets the same answer as for a wrong
  password; the "Recent sign-ins" list says what really happened. After ten of these with
  no sign-in in between (signing in
  with an access key from the Internet does not count), signing in
  from the Internet is closed (``403`` ``code_locked``) until somebody
  signs in from the local network, or the password is replaced by any means
  other than from the Internet (changed in the page at home, set from a terminal,
  or chosen again after ``reset-password``), or a new code is set up from
  a terminal (``reset-code`` then ``set-code``).
  Unless the wrong codes were your own, change the password: somebody else
  has it. An access key still
  signs in while it is closed this way (not while it is closed by twenty
  failed sign-ins within the hour, above). For a phone lost or replaced, see
  :doc:`password-and-settings`.
- **Only access keys from the Internet.** A box in the page's settings
  (**Settings**, **Access**, **Access keys**): once it is ticked, Meepearl refuses the
  password and the one-time code from the Internet, whoever types them, and only access
  keys sign in from there. On the local network the password always works.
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
   certificate = "/etc/meepearl/printer.example.org.fullchain.pem"
   key = "/etc/meepearl/printer.example.org.privkey.pem"

- ``public_name`` is the name Meepearl has on the Internet. Meepearl answers
  to it without it being listed under ``allowed_hosts``.
- ``public_port`` is the port the router listens on, where it is not the
  one it forwards to (443 outside, 5443 on the computer, say). Left out, it is 443.
  A request for the page over plain HTTP at its public name is sent on to that port.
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
  from home the address may not open even when it is right. Add the key
  from outside the house instead (a phone on mobile data, signed in with
  the password and the one-time code, which has to be set up first).
  Behind a relay that encrypts in front of Meepearl, keys are made and used
  at the address the browser shows, which is the one ``public_port`` gives;
  the relay has to pass the public name on to Meepearl as the browser sent it
  (``proxy_set_header Host $http_host;`` for nginx), or keys are not offered.
- The certificate of a public name comes from an authority (Let's Encrypt
  and the like) and is renewed every other month or so by a dedicated
  program. Meepearl looks at the two files every few seconds and takes a renewed
  certificate without being restarted: pages that are open stay open. A
  pair that cannot be used (half written, a key that is not the
  certificate's) is reported in the log once, and the pair in use is kept.
  Meepearl's account must be able to read both files: see
  :doc:`https`, "A certificate of your own", for what certbot, the usual program,
  leaves you to do there. The set-up script can also get and renew
  a certificate by itself: see `A certificate from Let's Encrypt`_.

A certificate from Let's Encrypt
--------------------------------

The set-up script can get a certificate that browsers accept without a warning, for the
name you reach Meepearl by from the Internet. It is optional.
Without it, Meepearl keeps its own certificate, which works, with a warning
the first time (see :doc:`https`).

**What you need**

- a name of your own (a domain, or a sub-domain such as
  ``printer.example.org``) whose DNS is hosted at BookMyName, or at another
  provider that lego supports (see `Another DNS provider`_). To use Meepearl from the
  Internet, the name needs a record that points to your home's public address; to use it
  at home only, it needs none (see :ref:`What an access key needs`). Meepearl does not
  keep that record up to date when your home's address changes;
- Debian 13 (trixie), or Raspberry Pi OS based on it;
- Meepearl's password already chosen (``sudo meepearl-setup-pi``, or
  ``--only password``).

**The command**

.. code-block:: shell-session

   $ sudo meepearl-setup-pi --only certificate --domain printer.example.org

This part runs only when you ask for it. It needs a terminal: an ordinary SSH
session is one; when the command is passed to ``ssh`` itself, add
``-t``. The options:

- ``--add-backports``: lets the script add Debian's ``trixie-backports``
  source, in ``/etc/apt/sources.list.d/meepearl-backports.sources``, and
  install lego from it, lego alone. Without it, and where lego 4.25.2 or
  later is not installed, the script stops, says so, and has changed
  nothing;
- ``--email``: an address given to Let's Encrypt with the account. It is
  optional;
- ``--dns-provider``: the DNS provider, under the name lego gives it. It is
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
#. It gets the certificate, and puts it in ``/etc/meepearl/tls``.
#. It tells Meepearl to use it, and restarts Meepearl when that is new.
#. It switches the daily renewal on.

If a step fails, the program says so and stops. What was done before stays
(lego, the folders), so that running the same command again goes on from
there. The login and password stay once a trial has passed with them, for the
DNS provider of that trial. When the
trial fails with values that no trial has passed with yet, they are not kept
and are asked again (for another provider, the files are left as they are).
To type them again later, delete the two files in
``/etc/meepearl-acme/credentials`` and run the command: the trial is made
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
   * - ``/etc/meepearl-acme/renew.conf``
     - The name, the DNS provider and the address given, if any. Root only.
   * - ``/etc/meepearl-acme/credentials/``
     - The login and password of the DNS provider, one file for each. Root
       only.
   * - ``/etc/meepearl-acme/credentials.verified``
     - Says that a trial passed with what the folder holds, for that DNS
       provider. Root only.
   * - ``/var/lib/meepearl-acme/``
     - What lego keeps (its account, the certificate and its key), and
       ``last.log``. Root only.
   * - ``/etc/meepearl/tls/``
     - The copy Meepearl reads: ``fullchain.pem`` and ``privkey.pem``. Root,
       and Meepearl's account.
   * - ``/etc/meepearl/config.d/50-certificate.toml``
     - Tells Meepearl to use that pair, and sets ``public_name`` to your
       name. Everyone can read it.

**Renewal**

A timer looks at the certificate once a day (at a time of the day that
varies by up to six hours), and has it renewed when it has less than 30
days left. To see when it runs next:

.. code-block:: shell-session

   $ systemctl list-timers meepearl-acme-renew.timer

To renew by hand, and read what it said:

.. code-block:: shell-session

   $ sudo systemctl start meepearl-acme-renew.service
   $ journalctl -u meepearl-acme-renew

Meepearl takes the renewed certificate without being restarted. A copy of
lego's last output is kept in ``/var/lib/meepearl-acme/last.log``. If it
does not work, see :doc:`troubleshooting`.

Another DNS provider
~~~~~~~~~~~~~~~~~~~~

Name the provider with ``--dns-provider``, as lego does, and put its values
in ``/etc/meepearl-acme/credentials`` first: one file for each, named as
lego names the variable (``lego dnshelp -c NAME`` lists them, with their
names in capitals), readable by root alone. The values are typed, not
written in a command: that keeps them out of the shell's history.

.. code-block:: shell-session

   $ sudo install -d -m 0700 /etc/meepearl-acme /etc/meepearl-acme/credentials
   $ sudo bash -c 'umask 077; IFS= read -r -s -p "Value: " v; echo; printf "%s" "$v" > /etc/meepearl-acme/credentials/NAME'

Replace ``NAME`` with the variable's name and type its value (it is not shown).
Do it again for each variable. Then run the command
above with ``--dns-provider`` and the provider's name.

Going back
~~~~~~~~~~

To have Meepearl use its own certificate again:

.. code-block:: shell-session

   $ sudo meepearl-setup-pi --only certificate --undo

It takes no name or other option. Meepearl's page uses its own certificate
again: browsers warn about it once more. The certificate is no longer
renewed. The public name that the certificate part had set is gone with
the file, so signing in with an access key, and from the Internet by that
name, is off until the certificate part is run again, or until
``public_name`` is written in ``/etc/meepearl/config.toml``. If the router
forwards a port to this computer for Meepearl and Meepearl is no longer to be
reached, remove the forwarding rule. The login and password of the DNS
provider, the settings and the certificates are kept, so that running the
certificate part again takes them up.

By hand, the same is:

.. code-block:: shell-session

   $ sudo systemctl disable --now meepearl-acme-renew.timer
   $ sudo rm /etc/meepearl/config.d/50-certificate.toml
   $ sudo systemctl try-restart meepearl

The script restarts Meepearl only if that file was there, and only when
Meepearl is running. By hand, the restart is needed only if the file was
there; ``try-restart`` leaves Meepearl alone when it is stopped, as the
script does.

That file also set ``public_name``: put it in ``/etc/meepearl/config.toml``
if you want to keep it. What else was made can be deleted once you do not
need it: ``/etc/meepearl/tls``, ``/etc/meepearl-acme``,
``/var/lib/meepearl-acme`` and, if the script added it,
``/etc/apt/sources.list.d/meepearl-backports.sources``. Purging the package
(``sudo apt purge meepearl``) removes these too.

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

   $ sudo meepearl-setup-pi --only firewall

It needs Debian 13 (trixie), or Raspberry Pi OS based on it, and nftables
(``sudo apt install nftables``). This part runs only when you ask for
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
  ``/etc/meepearl/config.toml`` (or the file under ``/etc/meepearl/config.d``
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
  ``/etc/meepearl/config.toml``. If it is not yours (a visitor from the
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
        sudo meepearl-setup-pi --only firewall --confirm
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
port``, ``local_networks`` or ``not_local``, run ``sudo meepearl-setup-pi
--only firewall`` again. The script says "The firewall you had kept is on
trial again, with the settings as they are now.": it has to be confirmed
again; if it is not, it is taken away after the 5 minutes, and stays away.

Taking the firewall away
~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: shell-session

   $ sudo meepearl-setup-pi --only firewall --undo

It takes the firewall away whether it is kept or on trial.

What the firewall puts in place
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Name
     - What it is
   * - ``/usr/lib/meepearl/firewall-load``
     - The program that makes the rules from Meepearl's settings, loads them
       and takes them away. It comes with the package.
   * - ``meepearl-firewall.service``
     - The service that loads the table at each start. It is enabled when the
       firewall is kept.
   * - ``meepearl-firewall-undo.service``
     - What the timer of a trial (``meepearl-firewall-undo.timer``, there
       during a trial only) starts after 5 minutes: it takes away a firewall
       that was not confirmed.
   * - ``inet meepearl``
     - The table itself, in the kernel. To see it:
       ``sudo nft list table inet meepearl``.

Nothing of it is kept in a file of its own: the table exists if the service
is enabled, and it is made again from the settings each time.

What the firewall does not cover
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Ports published by containers, and traffic that only passes through this
  computer.
- Only Meepearl's table is Meepearl's: other tables are left as they are, and
  another firewall manager is refused.
- Stopping the service by hand (``sudo systemctl stop meepearl-firewall``,
  or the same for ``nftables``) takes the table away until the computer is
  started again. So does anything that clears every table of the firewall,
  such as starting ``nftables`` while it was not running, or ``nft flush
  ruleset``. ``meepearl check-internet`` then says that the firewall is kept but
  not loaded.
- After ``sudo apt remove meepearl`` the table is taken away. The firewall
  may stay marked as kept, and a later installation of the package would then
  load it again at the next start: run ``--undo`` before removing if you do
  not want that. ``sudo apt purge meepearl`` (which removes Meepearl
  itself too) forgets it.

Checking from this computer
---------------------------

.. code-block:: shell-session

   $ meepearl check-internet

``sudo meepearl-setup-pi --check`` does the same. It only looks. It
changes nothing. Each line begins with one of three words:

- ``ok:`` this is in place;
- ``to do:`` something is left to do, and the line says what;
- ``cannot tell from here:`` this computer cannot see it.

It ends with 1 when something is to do, or when it cannot run, with 0
otherwise. Run it with ``sudo`` where it says that it may not look.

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
   Meepearl's settings: ``sudo meepearl-setup-pi --only firewall``". If the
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
  closed, as is one that takes longer than that to send its request;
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

Four set-ups make visitors from the Internet look like local ones, and ``not_local`` is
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
  go on working, since they do not come through the router.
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
