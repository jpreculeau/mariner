HTTPS
=====

Meepearl serves its page over HTTPS: what goes between your browser and
Meepearl — the password to begin with — cannot be read by whoever shares the
network. It does so by itself, with nothing to install or set up.

Where the page is
-----------------

The page is at ``https://<address of the Pi>:5443/``. The address without
``https`` (``http://<address of the Pi>:5000/``) still works: it sends the
browser on to the HTTPS one.

Nothing of the page's own is answered in the clear any more: not its
addresses (they answer ``403`` with the code ``https_required``), not a
session. Only slicers are: Lychee, ChiTuBox and UVtools speak nothing else, so they
go on using the addresses given in :doc:`network-printing`.

The warning of the browser
--------------------------

The first time, the browser warns that the connection "is not private" or
that the certificate "is not trusted". This is expected: Meepearl makes its
own certificate when it first starts, and no authority vouches for a printer
on a home network. The connection is encrypted all the same. Choose
*Advanced*, then *Continue* (the words differ from one browser to another);
the browser remembers, on that address.

Access keys cannot be made on a page that makes the browser warn: they need
a certificate of your own for Meepearl's public name (see *A certificate of
your own*, below, and :ref:`Access keys`).

What the warning means is that the browser cannot tell *this* printer from
a computer that would pretend to be it. To have it check, and never warn
again, give it Meepearl's certificate to trust:

1. Copy the certificate off the Pi. It holds nothing secret. This command, typed on
   the Pi, makes the file ``mariner.pem`` there:

   .. code-block:: console

      $ sudo cat /var/lib/mariner/https-certificate.pem > mariner.pem

   Then copy that file to your computer, with this command typed in a terminal on
   your computer:

   .. code-block:: console

      $ scp <account>@<name>.local:mariner.pem .

2. Add ``mariner.pem`` to the certificates your computer trusts ("install a
   certificate" in the settings of the system or of the browser), for
   identifying web sites. Some systems, phones among them, only take the
   certificate of an *authority* there, which this one is not: on those,
   keep to accepting the warning, or give Meepearl a certificate of your
   own (below).
3. Open the page under a name or an address the certificate lists: the name
   of the Pi (``printer.local`` if it is called ``printer``) or the address
   it had when the certificate was made.

The certificate lists the short name of the computer (``printer`` and
``printer.local`` for a computer called ``printer.home.lan``) and its
addresses. A name with a character other than letters, digits and hyphens
is left out, and the certificate then lists the addresses alone. In Docker
the name and address are the container's, which nothing outside reaches it
by: the browser warns every time unless you give Meepearl a certificate of
your own (below), made for the name of the host.

The port of HTTPS must be reachable
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Once Meepearl has HTTPS, the address in the clear only sends browsers on to
port 5443: if that port cannot be reached, the page cannot be opened at
all, and the browser says only that the site cannot be reached. This is the
case of a container made before this version, with the port 5000 alone:
make it again with both, as in :doc:`install`.
Publish the port under its own number, or set ``port`` under ``[https]`` to
the number it is published under: Meepearl sends browsers to the port it is
told. The same goes for a firewall, or a relay, that lets through port 5000
alone. Where HTTPS cannot be reached, set ``enabled = false`` under
``[https]`` to have the page in the clear as before.

The certificate lasts thirteen months, the longest browsers accept, and
Meepearl makes a new one in its last month, at a restart: the warning then
comes back once, and a certificate that was trusted has to be trusted
again. If the name or the address of the Pi changes, delete
``/var/lib/mariner/https-certificate.pem`` and ``https-key.pem`` and restart
Meepearl to have one made for the new name.

Signing in again
----------------

A browser that was signed in before Meepearl had HTTPS has to sign in again,
once: what it was given then went in the clear, and is no longer accepted.

A certificate of your own
-------------------------

If you have a certificate for the name the printer is reached by (from your
own authority, or from a public one), name it and its key in
``/etc/mariner/config.toml`` and restart Meepearl:

.. code-block:: toml

   [https]
   certificate = "/etc/mariner/printer.pem"
   key = "/etc/mariner/printer.key"

This is also what :ref:`access keys <Access keys>` need: the page open at
the name of the certificate, which is Meepearl's ``public_name`` (see
:doc:`internet`).

A public name is a name that leads from the Internet to your router: a
domain name of your own, or one that a service gives you to follow a home
connection whose address changes. The certificate for it comes from an
authority such as Let's Encrypt, usually through a program like certbot,
which renews it by itself. Usually, certbot keeps its files where only
the administrator account can read them, and Meepearl runs under an account of
its own. So a copy of the two files has to be made, in a place that
Meepearl's account can read, now, and again after each renewal; ``certificate`` and ``key``
then name the copies. certbot's own instructions say how to have a command
run after each renewal. Meepearl takes the renewed copy by itself, without
being restarted.

On a Debian 13 Pi, the set-up script can do all of this for you, for a name
kept at BookMyName or at another DNS provider: see
:ref:`A certificate from Let's Encrypt`.

Both files must be readable by the account Meepearl runs under (``mariner``),
the key by nobody else, and the key must not be kept under a password:
nobody is there to type it when Meepearl starts. The certificate file holds the certificate followed
by those of the authorities between it and the root, if any. If the pair
cannot be used, Meepearl says so in its log and serves the page with a
certificate of its own rather than in the clear.

HTTPS alone at the public name
------------------------------

Somebody on the same Wi-Fi as you, at a café or at home, can answer in the
place of Meepearl when the address is typed without ``https://``. A browser can be
told never to go there in the clear again:

.. code-block:: toml

   [https]
   strict_transport = true

It is told at ``public_name`` alone, over HTTPS, and keeps to it for a year from
its last visit. Know what it changes before you switch it on:

- when the certificate has run out, or is not one browsers trust, the browser
  no longer offers to go on all the same: open the page at the address of the
  Pi instead, and put the certificate right;
- the address in the clear, with its port (``http://`` the name ``:5000``), no
  longer sends to the page at that name: open the ``https://`` one;
- switching it off is not enough for the browsers that were told: have each
  forget the site.

For this it is off unless you ask for it. The address of the Pi and its local
name are never concerned.

Another port, or no HTTPS
-------------------------

.. code-block:: toml

   [https]
   # The port of the page over HTTPS, 1024 or above: Meepearl may not use a lower one.
   port = 5443
   # Set to false to have Meepearl serve its page in the clear only.
   enabled = true

Switch HTTPS off only where something else encrypts the connection: a relay
(nginx, Caddy) in front of Meepearl on the same computer, with Meepearl
listening on ``127.0.0.1`` alone (``host`` under ``[http]``). In the clear,
the password and everything else can be read and replayed by any device of
the network.

Meepearl also serves its page in the clear, and says so in its log at start,
when it cannot have a certificate: the ``openssl`` command is not installed
(``sudo apt install openssl``), or both ports are set to the same number.
A port that is not one (not a whole number from 1 to 65535) is passed over
for 5443, which the log says too.

If another program already uses one of the two ports, Meepearl does not
start at all, slicers' interfaces included: its log says so and names the
port (``journalctl -u mariner3d``). Give Meepearl another one under ``[http]``
or ``[https]``.

Where Meepearl cannot use its state directory (see
:doc:`password-and-settings`), the certificate is kept with what else it
falls back on, and made again at each start if that is a temporary folder.

The wrong address
-----------------

``http://`` with the port of HTTPS (5443) is answered by a line saying that
the port speaks HTTPS. ``https://`` with the port in the clear (5000) is
hung up on: the browser says that the connection failed.

Reaching the HTTPS port from a script
-------------------------------------

.. code-block:: console

   $ curl --cacert mariner.pem https://printer.local:5443/api/csrf_token

``--cacert`` has ``curl`` check that it is talking to this printer, with the
certificate copied as above; ``-k`` skips the check. See
:doc:`password-and-settings` for signing in.
