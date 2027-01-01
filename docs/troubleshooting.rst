Troubleshooting
===============

Common Issues
-------------

Meepearl is not running after installation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A new installation of the package does not start Meepearl: it starts once its password is
chosen. Until then, ``systemctl status meepearl`` shows it ``inactive`` and ``disabled``, and
nothing answers at port 5443 (or 5000). Run ``sudo meepearl-setup-pi``, the command the
installation ends with, or ``sudo meepearl-setup-pi --only password`` if the script already
set up the drive and the serial port. The password is typed at a terminal: when the command is
given to ``ssh``, add ``-t``.

An upgrade starts again a Meepearl that was running, and leaves a stopped one stopped. Where no
password was chosen yet, it says how to choose one (``sudo meepearl set-password``).

Slow WiFi
~~~~~~~~~

If uploads or the page are slow:

* If the Raspberry Pi is powered from a 5 V pin of the printer's mainboard, try an external
  power supply or a buck converter on the printer's 12 V line (never two supplies at once: see
  :doc:`hardware-setup`). WiFi reception has been reported to be weaker on the mainboard's 5 V.
* `Use an external antenna
  <https://www.briandorey.com/post/raspberry-pi-zero-w-external-antenna-mod>`_.
* Move the Raspberry Pi out of the printer's case.
* Move the Raspberry Pi closer to the router, `use Ethernet
  <https://www.raspberrypi-spy.co.uk/2020/05/adding-ethernet-to-a-pi-zero/>`_, or take a model
  with an Ethernet port, such as the Raspberry Pi 4B.

.. _help-under-voltage:

The power supply weakened during a print
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The home page and, if it is linked, Home Assistant say so when the computer Meepearl runs on
goes under voltage while a print is under way. If it goes off or restarts, the printer no longer
has the drive it reads the file from, and the print can fail. Meepearl neither pauses nor stops
the print.

Leave the print to its end, then:

* with a supply on the computer's own power port, use one made for the Raspberry Pi, with its own
  cable or a short, thick one;
* with the 5 V of the printer's controller board, unplug what hangs on the computer's USB port,
  such as a camera. If that is not enough, give the computer a supply of its own, and disconnect
  the 5 V of the printer first: **never feed it from both at once**. :doc:`hardware-setup` says
  which contacts to leave out.

Only a Raspberry Pi says when it is under voltage. Prints have to be followed: see
``[follow] enabled`` and ``[sdcp] history_enabled`` in :doc:`configuration`. A computer that goes
off all at once has no time to note anything, and after a restart in the middle of a print the
page says **At least** so many times. Not seen on a real under-voltage yet.

Disk init fail
~~~~~~~~~~~~~~

If the printer answers ``//Disk init fail!\r\n``, it does not see the virtual drive the
Raspberry Pi shares: USB gadget mode is not set up properly. Go through :ref:`USB Gadget Setup`
again.

The usual causes:

* **Check for bad USB cables.** Many USB cables carry power only (5 V and GND), without the
  D+/D- data lines. Try the cable with another device.
* If you once followed the manual instructions and used ``/etc/rc.local``, delete the
  ``modprobe g_mass_storage`` line from it: the ``meepearl-usb-gadget.service`` unit, installed
  by the package, loads it now (see the note at the top of "Doing the same by hand" in
  :doc:`setup-script`).
* Make sure ``dtoverlay=dwc2`` is under the ``[all]`` section of ``/boot/firmware/config.txt``
  (``/boot/config.txt`` before Bookworm).
* Make sure your Raspberry Pi `supports USB OTG
  <https://en.wikipedia.org/wiki/Raspberry_Pi#Specifications>`_.


No such file or directory: /dev/serial0
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This line, in the log of the ``meepearl`` service (``journalctl -u meepearl``), means that
the serial port is not set up: see :ref:`Setting up the serial port`.

Meepearl does not start: a port is in use
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When another program already uses a port Meepearl needs (the one under
``[http]``, and the one under ``[https]`` where the page is served over
HTTPS), Meepearl stops at once and the service is left stopped: a port in
use does not free itself by starting again. ``systemctl status meepearl``
shows it as ``failed``, and its log (``journalctl -u meepearl``) has a line
beginning "Meepearl cannot listen on" that names the port.

To see which program holds the port, run ``sudo ss -ltnp`` and look for the
port's number in the list. Once that program is stopped, or the port of
Meepearl is changed under ``[http]`` or ``[https]`` in
``/etc/meepearl/config.toml``, start Meepearl again with
``sudo systemctl restart meepearl``.

The same line, with "needs rights Meepearl is not given" in it, is written
when the port set is under 1024: choose 1024 or above.

A line says a settings file "is not read"
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A line such as "/etc/meepearl/config.d/10-name.toml is not read: it does not belong to root"
names a file of ``/etc/meepearl/config.d`` that was left out; Meepearl started with the rest.
The line is in the log at start (``journalctl -u meepearl``), where it begins with
"Configuration:", or is printed before the output of a ``meepearl`` command.

Look with ``ls -l /etc/meepearl/config.d``: the folder and each file must belong to root, and no
other account may write to them (mode ``644`` for a file, ``755`` for the folder); a file must
be a regular file, not a link, and hold valid TOML. Put it right, then start Meepearl again
with ``sudo systemctl restart meepearl``.

File Names
----------

An upload is refused with error 400
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl stores a file under the name it was given, so that the same name
works for listing, printing and deleting. Spaces, accents, parentheses and
non-Latin characters are all kept; only the whitespace around the name is
removed. Names it cannot use safely are refused instead of being rewritten:

* names containing ``/`` or ``\``;
* names containing a single quote (``'``), which the printer uses to delimit
  the file name in its print command;
* names containing ``: * ? " < > |``, which the FAT filesystem read by the
  printer cannot store;
* names ending with a dot, or longer than 255 bytes;
* names containing control characters such as a line break, or the Unicode
  line and paragraph separators, anywhere including at either end.

Rename the file and upload it again. The same rules apply to folder names and
to files sent from a slicer.

A file stored before these rules existed, or put on the drive by other
means, under a name they do not allow, can still be deleted from the web
interface, from UVtools and from a slicer. It cannot be printed under that
name: give it another one with **Rename or move**, in the window of the file.

An upload is also refused with error 400 when the file is not in a format
Meepearl can print, when a folder already has that name, or when the name is
one Meepearl keeps for transfers in progress (``.upload-<random>.part`` and
``.sdcp_uploads``, in upper or lower case).

Replacing a file
~~~~~~~~~~~~~~~~

Uploading a file whose name already exists replaces it. The new file is first
written under a temporary name (``.upload-<random>.part``), which the file
list does not show, and moved into place once complete. An interrupted upload
therefore leaves the previous file intact. Files sent from a slicer over SDCP
are assembled the same way, in a ``.sdcp_uploads`` folder that the file lists
do not show either. Anything of the kind left behind by a power cut is
removed the next time Meepearl starts.

A file cannot be replaced or deleted (error 409)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The printer reads its file layer by layer for the whole print. Meepearl
therefore changes an existing file only when the printer confirms it is not
reading it, and refuses in five cases, in the web interface, from UVtools
and from a slicer sending over the network alike:

* **The file is being printed** (the print is starting, running or paused).
  The same goes for a folder that contains it, which slicers can delete. This
  holds however the print was started: from Meepearl, from a slicer or from
  the printer's own screen. Wait for the print to finish, or stop it.

* **A print of the file was started through Meepearl a moment ago.** For a
  few seconds after being told to print, the printer still reports that it
  is idle, so Meepearl protects the file itself for half a minute, or until
  the printer reports the print. Stopping the print during that time does
  not lift the protection: nothing the printer says then tells a print that
  was stopped from one that is about to begin. Try again half a minute
  later.

* **A print is running from a file Meepearl could not identify**, for example
  one started from the printer's own screen under a name Meepearl does not
  find. Every existing file is then left alone until that print is over.

* **Meepearl could not get a clear answer from the printer.** The printer
  sent something that says nothing about a print, which happens now and
  then on a busy serial line, or the line failed while it was being read,
  or Meepearl could not use the serial port at all. Try again in a moment;
  if it lasts, see `Other Issues`_.

* **The printer is not answering at all**: it was asked and nothing came
  back, or its serial device is not there. It is off, or the cable is
  loose. Switch the printer on or check the cable, then try again; opening
  the home page asks the printer again.

In all five cases a file can still be stored under a **new name**, since
nothing can be reading a file that does not exist yet.

Changing a file while the printer is switched off
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A printer that is switched off cannot say that it is not printing, so the
last refusal above also applies when the printer is off on purpose. That
refusal, and no other, can be lifted:

* In the **web interface**, Meepearl shows *Printer not answering* and offers
  *Delete anyway* (or *Replace anyway*). Confirm only if the printer really is
  switched off. A printer that is printing with its cable unplugged looks
  exactly the same to Meepearl, and its print would be ruined. The question is
  asked each time, unless the setting *Do not ask when the printer does not
  answer* is on: Meepearl then replaces or deletes without asking.

* A client of the **web API** repeats the request with
  ``ignore_unreachable_printer=1``. Meepearl then asks the printer again
  and goes ahead only if it stays silent. With the setting *Do not ask when
  the printer does not answer* on, the first request already goes ahead
  when the printer stays silent.

* **UVtools and slicers sending over the network** have no way to confirm,
  so for them the refusal stands. Use the web interface, or store the file
  under a new name.

What clients receive
~~~~~~~~~~~~~~~~~~~~

The web interface shows the reason in a notification. The web API answers
with status 409 and a JSON body:

* ``code``: ``file_in_use``, ``print_just_started``, ``print_file_unknown``,
  ``printer_answer_unclear`` or ``printer_not_answering``, for the five
  cases above in that order;
* ``title`` and ``description``: the explanation, ready to be shown;
* ``can_be_overridden``: true for ``printer_not_answering`` only.

UVtools receives a 409, and a slicer using SDCP sees its transfer or
deletion fail. A slicer deleting a folder is also turned down when a file is
being uploaded into that folder through another interface at that moment.

.. note::

   This protection is only as good as the serial link. A print started
   through Meepearl protects its file at once; one started from the printer's
   own screen is noticed within about a second. Meepearl cannot protect a file
   from being changed by other means, such as another computer writing to the
   same storage.

A transfer from a slicer is refused or disappears
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Slicers send a file over the network (SDCP) in pieces. Meepearl keeps the
pieces of each transfer apart by the address of the computer that sends them
and by the transfer id the slicer chose:

* a piece that names another file, or another size, than the transfer it
  claims to continue is refused, and so is a piece from the middle of a
  transfer that is not under way;
* a slicer can only end its own transfer;
* a declared MD5 checksum that is not 32 hexadecimal digits is refused;
* a transfer that receives nothing for five minutes is abandoned and what
  was received is removed; send the file again;
* a transfer whose last bytes cannot be stored, for want of room, is refused
  and the previous file is kept; free some space and send the file again.

Two slicers on the **same** computer that send the same file name and size
at the same time, under the same transfer id or both without one, cannot be
told apart: the second one to start takes over, and pieces still arriving
from the first can end up in its file. Slicers that ask for the checksum to be verified
are protected: the file is then refused.

Meepearl answers "Name Not Allowed" (error 403, ``host_not_allowed``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl answers to its IP address and to names of the kind used on a local network: a single
word such as ``meepearl``, the name of the computer it runs on, or a name ending in ``.local``,
``.lan``, ``.home``, ``.home.arpa``, ``.internal`` or ``.localdomain``. If you reach it under
another name, one your router gives (``meepearl.fritz.box``), one of a VPN (Tailscale's
``.ts.net``) or of your own domain, add that name, without a port, under ``[http]`` in
``/etc/meepearl/config.toml`` and restart Meepearl:

.. code-block:: toml

   [http]
   allowed_hosts = ["printer.example.org"]

The check is there because a web site could otherwise point a name of its own
at the address of your printer, and have your browser speak to Meepearl as if
that site were its page. The password protects the page, but the addresses made
for slicers ask for none. So add a name only if it is one
you, your router or your VPN gave the printer; if you landed on this error
from a link and do not know the name, leave the setting alone.

A request is refused as coming from another site (error 403, ``cross_site_request``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For this refusal, the one before and the one after, Meepearl's log says who was refused
and what the request said of itself (``journalctl -u meepearl``), once a
minute at most for the same client and reason.

When a browser says which page a request comes from, Meepearl serves only
its own pages' requests. A bookmark, a typed address and a link to Meepearl
all work. Slicers and scripts say nothing of a page and are served. A
script that sends an ``Origin`` or ``Referer`` header must send Meepearl's
own address in it, or none.

Behind a relay such as nginx, every request of the page is refused, so that
it shows no files and no printer, when the relay asks Meepearl under another
name or port than the browser used. Have the relay pass the name on as it
came (``proxy_set_header Host $http_host;``), or give the address the
browser shows, whole, under ``[http]`` in ``/etc/meepearl/config.toml``:

.. code-block:: toml

   [http]
   allowed_origins = ["https://printer.example.org"]

A name in ``allowed_hosts`` is one Meepearl may be asked for. It does not
make a page served under that name one of Meepearl's: on the same computer,
another port is another program.

Meepearl is not shown inside another page, a dashboard for instance: a page able
to do that could lay its own buttons over Meepearl's.

A slicer address is refused to a browser or a script (error 403, ``browser_not_served``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The addresses under ``/uvtools`` are for slicers. They act on a plain
request, which any page can have a browser send by a link or a picture, so
they are not served to a browser, whatever page it comes from, nor to a
program that sends what browsers and media players send.

A script is refused there when it calls itself a browser or sends one of
the headers ``Accept-Language``, ``Range``, ``Icy-MetaData``, ``Purpose``
or ``Sec-Purpose``. PowerShell does the first: give ``Invoke-WebRequest``
and ``Invoke-RestMethod`` a name of your own with ``-UserAgent
"my-script"``. curl, wget and Python's libraries are served as they are,
unless asked to resume a download (``curl -C``, ``curl -r``, ``wget -c``),
which sends ``Range``.

This keeps out the programs known to follow a page's links. It is not a
lock: if the printer's network holds devices or people you do not trust,
switch these addresses off (``[uvtools] enabled = false``).

An action answers "Page Out Of Date" (error 400, ``token_refused``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The page was open when Meepearl restarted, or the browser ended its
session. The page normally notices, asks Meepearl for a new token and sends
its request again without a word. If you do see this message, reload the
page. A script has no page: it asks ``/api/csrf_token`` for a token first,
and sends it in the ``X-CSRFToken`` header with the cookie that came with
it.

A request is refused as too large (error 413, ``request_too_large``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Only the addresses files are sent to (``/api/upload_file`` and
``/uvtools/upload/``) take 512 KB or more, or data whose size is not
given beforehand. Nothing Meepearl's page or a slicer sends elsewhere comes near
that size. A script that sends even a small request in pieces
(``Transfer-Encoding: chunked``) to another address is refused too: have it
say the length.

An upload stops without an answer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl closes a connection on which nothing has moved for a minute to a
minute and a half: there are only so many, and one that hangs keeps others
out. A phone that goes to sleep or changes network in the middle of an
upload loses it; send the file again.

A file is refused as too large (error 413)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Files can be 2048 MB at most, from the web page and from slicers. To accept
larger ones, set ``max_upload_size_mb`` under ``[http]`` in
``/etc/meepearl/config.toml`` and restart Meepearl. The answer comes from the
web server itself, as plain text.

A file is refused for want of room (error 507, ``upload_not_stored``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

While it arrives, a file is kept in ``/var/tmp``, on the drive of the computer Meepearl runs
on. That drive needs room for twice the file's size when it comes from the web page, for its
size when it comes through UVtools, and for 64 MB that Meepearl leaves free for the system.
Where files are kept on that same drive, which is not how Meepearl is installed, the file
counts once more.

A file that says how large it is, as the web page and slicers do, is refused before Meepearl
takes any of it in when that room is not there. Room is measured when a file starts to arrive:
of several sent at once, or of one that does not say how large it is, one may still find the
drive full on the way, and its connection is then closed without an answer.

Free some room, or name another folder, on a drive, as ``spool_directory`` under ``[http]``. If
that folder cannot be used, Meepearl says so in the logs at start and falls back on ``/tmp``;
where ``/tmp`` is held in memory there is little room in it.

The same code with error 500 means the file did arrive and the printer's
drive, where files are stored, had no room for it: see :ref:`help-make-room`.

A folder cannot be made (error 400, ``folder_too_deep``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Folders can be nested 16 deep. Make the folder higher up.

Folders nested deeper, put on the drive by other means, are left as they
are. Below 64 levels Meepearl no longer looks into them: files there are not
read ahead of time at start, and a folder holding such a chain cannot be
deleted from a slicer.

.. _help-not-printable:

A file is listed but cannot be printed
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl reads each file before the web page offers to print it. A file it
cannot make sense of stays in the list without the print action, so that it
can still be deleted. The usual
cause is a transfer that stopped part of the way: the start of the file is
there, the last layers are not, and the print would stop midway. Send the
file again from the slicer.

A file whose name, or whose folder's name, has an apostrophe is listed the same
way: the printer cannot be given that name. The page refuses such names, but a
file can come another way, such as :doc:`the shared folder <network-folder>`.
Rename it.

The other causes are a file damaged on the drive, and a file made by a
slicer version whose format Meepearl does not know yet. The reason is in the
logs, at the end of a line holding ``Could not read``, written when the
file is first read:

.. code-block:: shell-session

   $ sudo journalctl -u meepearl.service | grep "Could not read .*: "

The line is written once for each version of the file. If it is no longer in
the logs, restart Meepearl or send the file again.

The check is the web page's: a print asked for by other means, from a slicer
or the printer's own screen, is started as before.

If a file that prints correctly from the printer's own screen is listed this
way, please report it with that line.

Asked for the details of such a file, the web API answers 422 with the code
``file_unreadable``; so it does for the preview when the picture itself is
missing or damaged.

Printing
--------

A print cannot be started (error 409)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl does not start a print while the printer reports one that is
starting, running or paused. Wait for it to finish, or stop it first. The
web API answers 409 with the code ``print_in_progress``.

The same goes for the half minute after a print was started through Meepearl,
until the printer reports that print, which also stops a double click from
starting two. There is nothing to stop then: try again half a minute
later. That also applies when the printer turned the first print down after
selecting its file, since Meepearl cannot tell that apart from a print that
is about to begin. The web API answers 409 with the code
``print_just_started``.

In both cases UVtools receives a 409, and a slicer using SDCP is told that
the printer is busy.

The log says "File is not existed or empty"
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When you start a print, the page says "The printer did not accept the command.
Check that it is switched on, and connected by its cable or the network.", and the log
(``sudo journalctl -u meepearl.service``) has "File is not existed or empty":
the printer did not find the file on its drive, or found nothing in it. Check
that the file is in the list, send it again from the slicer, then start the
print again. If the printer finds none of the files, see "Disk init fail" above.

A print stops before its end
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The usual cause is a file whose transfer stopped part of the way: see "A file is
listed but cannot be printed" above, and send the file again. If the same file
stops again, look at the log (see `Other Issues`_).

The home page shows progress but no layer count
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When a print was started from the printer's own screen with a file Meepearl
cannot find or cannot read, the home page still shows the state and a
progress figure worked out from how much of the file the printer has read.
Layer numbers and the remaining time need the file itself, so they are left
out.

Access keys and signing in
--------------------------

See :ref:`Access keys` for how they work.

The button "Use an access key" is not shown
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The button shows only when a password is chosen, Meepearl keeps at least one
access key, the page is open at Meepearl's public name, and the browser can
sign in with a key. Check each:

* **No key is kept yet**, or Meepearl could not use its record of keys.
  Sign in with the password and look under **Settings**, **Access**, **Access keys**.
  If the list says "No access key yet." although you added keys, see "When
  Meepearl cannot use its record of keys" in :ref:`Access keys`.
* **The page is open at another address** than the public name
  (``public_name`` under ``[internet]``), an IP address for instance. Open
  the page at the public name. Where the router listens on another port
  than 443, the address has it in (``public_port``). Behind a relay, the
  relay has to pass the public name on to Meepearl (see :doc:`internet`).
* **The browser cannot**: use another one.

Where only access keys are accepted (see the next entry), the sign-in screen
says which of these it is: "No access key can be used now: sign in from the
local network.", "Open Meepearl at its public name to sign in with an access
key, or sign in from the local network." or "This browser cannot use access
keys: use another browser, or sign in from the local network."

"From the Internet, you can sign in to Meepearl only with an access key." (error 403, ``passkeys_only``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

"Only access keys from the Internet" is on: the password and the one-time
code are refused from the Internet. Sign in with an access key, or from the
local network with the password. To have the password from outside again,
sign in from the local network and turn the setting off, under **Settings**, **Access**,
**Access keys**.
Only if there is no way left to sign in, ``sudo meepearl reset-passkeys`` on
the computer Meepearl runs on turns it off and removes every key. That lowers
the protection and is rarely the only way out: from home, the password still
works, and the way to go on after a lost phone is in :ref:`Lost phone`.

"This access key was not accepted." (error 401, ``passkey_refused``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl says the same whatever the reason; the log gives it
(``journalctl -u meepearl``). The usual ones: the key was removed from
Meepearl's list, it is for another Meepearl, or the page is open at a port
that is neither ``public_port`` nor the one Meepearl serves HTTPS on (see
:doc:`internet`). Sign in another way, look at
the list under **Settings**, **Access**, **Access keys**, and add the key again if it is
not there. The page adds a sentence to every such refusal, whatever the
reason: "If this device holds no access key for this Meepearl, use the
password or another device." where the password serves, and "If this device
holds no access key for this Meepearl, use another device, or sign in from
the local network." where it does not. It is a hint, not the diagnosis.

"This sign-in took too long, or was already used. Start again." (error 409,
``passkey_sign_in_expired``) only asks to press the button again.

After too many failed sign-ins from the Internet, the button **Use an access key** says "Too
many failed sign-ins from the Internet: signing in from there is closed for now. Try again
later, or sign in from the local network." (the password form says it in its own words: see
:doc:`internet`).

"The counter of this access key went backwards: there may be a copy of it.
Sign in another way, remove it in Settings and register it again." (error 401,
``passkey_copied``) is as it says: see :ref:`Access keys in the journal`.

An access key cannot be added
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Under **Settings**, **Access**, **Access keys**, the page says why:

* "Adding an access key needs a public name for Meepearl, with a certificate that
  browsers accept. One command sets both up." Type the name: the page writes the
  command (see :ref:`A certificate from Let's Encrypt`). If you already have a
  certificate for a name, set ``public_name`` in ``config.toml`` yourself and
  restart Meepearl.
* Under **What is ready**, a certificate that browsers do not accept, or that should
  have been renewed: run the command the page writes, with the same DNS provider as
  the first time.
* Under **What is ready**, a name that "leads nowhere yet" or "leads elsewhere than to
  this computer": in your home network's DNS, make it lead to the address the page
  gives. Where the router sends the name on to Meepearl from the Internet, "elsewhere"
  is as it should be.
* "To add an access key, open this page at" followed by an address, which is
  a link: open the page there, then come back. The address has the port in it
  where ``public_port`` is not 443. If it does not open, see "The address the
  page gives does not open", below.
* "This page is open over plain HTTP. Browsers make access keys only on a
  page opened over HTTPS."
* "This browser cannot make access keys. Open this page in another browser
  to add one."

After pressing **Add an access key**, the page may say "Cancelled, refused by the browser, or
the device took too long. If the browser showed a certificate warning for this page, access
keys cannot be made here." After a certificate warning, give Meepearl a certificate for its
public name (see :doc:`https`). Also:

* "This device already holds an access key for Meepearl." It is in the list
  already. To make a new one on this device, remove the old one from the
  list first.
* "The device did not check who was there (a finger, a face or its code). Use
  one that does, or set up its lock." The device has no lock set up, or is
  an old security key without one.
* "This device makes a kind of key Meepearl does not take. Try another
  device."
* "You have 10 access keys, the most allowed. Remove one to add another."
* "This access key can no longer be added: it took more than 3 minutes, or something
  changed meanwhile. Start again." The device was not used within three
  minutes of pressing "Add an access key": press the button again.

The address the page gives does not open
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The address under "To add an access key, open this page at" is made of
``public_name`` and ``public_port`` (see :doc:`internet`). If the browser
cannot reach it, check that ``public_port`` is the port the router really
listens on. If the router passes the connection on to another port of
Meepearl's computer, the page still gives the router's port, which is the one
that works from outside. Some routers do not answer a computer of the house
that calls the house's own public name: from home the address does not open
even when it is right. Open it from outside the house instead (a phone on
mobile data), sign in with the password and the one-time code (it has to be
set up first, at home), and add the key there.

When the browser made the key at an address that Meepearl does not expect,
the page says "The access key was made at another address than the one
Meepearl expects: its public name, with the port set as public_port. Open the
page at that address, or set public_port under [internet] in Meepearl's
configuration to the port the router listens on, restart Meepearl, and start
again." The usual reason is that port: see :doc:`internet`.
The page then gives the address Meepearl expects, as a link. If it does not
open, the port is the reason: set ``public_port``, restart Meepearl, and add
the key again from the address you used.

"… was left alone: it belongs to another account." (or "… it is reached through a link.") from a terminal command
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Printed by ``meepearl set-password``, ``set-code``, ``reset-password``, ``reset-code`` or
``reset-passkeys`` for the spare folder (``~/.meepearl/state``, used by a Meepearl run by hand
only), when it is reached through a link or belongs to another account. The command does not
look into it or remove anything from it, and ends as failed (status 1, which matters only to
scripts), even though everything else was done.

Look in that folder. If Meepearl's files are there (``password``, ``one-time-code``,
``access-keys``, ``access-keys.unreadable``, ``access-keys-only``, ``session.key``,
``https-key.pem``, ``home_assistant.json``, ``mqtt.json``, ``robots.json``, ``homekit.keys``,
``app-keys.json``, ``cameras.json``, ``settings.json``), remove them by hand: they may hold a password or another
secret. Other files there (``sign-ins``, ``signed-out.json``, ``sdcp_history.json``) do no harm
and may be removed too.

If it is a link you made to keep Meepearl's things elsewhere, name the real folder under
``[state]`` in ``config.toml`` instead: Meepearl does not follow links. Otherwise remove the
link itself, not what it leads to: ``rm`` followed by its name, with no ``/`` at the end (for
instance ``rm /home/you/.meepearl/state``). Where the command also says "Everything else was
done: only that folder was not touched.", nothing more is needed. For the folder Meepearl
reads, the command says instead why its page is shut and what to do. See :ref:`When a command
leaves a folder alone`.

"Signing in from the Internet with the password is closed, after too many failed attempts…" when signing in from the Internet (error 403, ``code_locked``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The whole message is "Signing in from the Internet with the password is closed, after too many
failed attempts, until somebody signs in from the local network. You can still sign in with an
access key; the other ways to open it again are in the documentation, under Troubleshooting."
The page does not say more to a stranger; the journal of sign-ins does ("Right password, wrong one-time code"). Ten wrong
one-time codes were sent with the right password, with no sign-in between: either the owner's
own slips (a code mistyped, or used a second time) or somebody who knows the password. Any of
these opens that way of signing in again:

* sign in from the local network (at home);
* replace the password other than from the Internet: change it in the page
  at home, or run ``sudo meepearl set-password`` in a terminal (``sudo meepearl
  reset-password`` also works, but the new password is then chosen from the
  local network);
* set up a new one-time code from a terminal: ``sudo meepearl reset-code``, then
  ``sudo meepearl set-code``.

Meanwhile you can still sign in from the Internet with an access key. Unless the wrong
codes were your own, change the password: whoever sent them knew it. See also
:doc:`internet`.

"This is the last access key…" when removing one (error 409, ``passkeys_only_last_key``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The whole message is "This is the last access key, and only access keys can sign in from the
Internet. Turn that off first, or add another key." While "Only access keys from the Internet"
is on, the last key cannot be removed: nobody could sign in from the Internet afterwards.

"The computer Meepearl runs on did not accept the command. Meepearl may not have the right to stop or restart it." (error 503, ``host_command_refused``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This appears when shutting down or restarting the computer from the page. On
an installation from the package, the account Meepearl runs under is given the
right to stop and restart the computer by a rule of ``polkit``, so check that
it is there and running:

.. code-block:: shell-session

   $ systemctl status polkit
   $ ls /usr/share/polkit-1/rules.d/50-meepearl.rules

If ``polkit`` is not installed, install it (``sudo apt install polkitd``,
``sudo dnf install polkit``) and try again. Where Meepearl is started some
other way than by the package's service, its account has no such right: stop
the computer from a terminal. From the Internet the buttons stay refused
unless ``host_commands = true`` is set under ``[internet]``; see
:doc:`internet`.

The certificate from Let's Encrypt was not obtained or renewed
---------------------------------------------------------------

This is about the certificate that ``sudo meepearl-setup-pi --only
certificate`` gets (see :ref:`A certificate from Let's Encrypt`). Look first
at what the program said, then at the journal of the renewal and at the copy
of lego's last output:

.. code-block:: shell-session

   $ journalctl -u meepearl-acme-renew
   $ sudo cat /var/lib/meepearl-acme/last.log

The program ends its message with a line that says what it makes of the
output. The lines, and what to do:

- "Let's Encrypt asks to wait before trying again: see the time in the lines above." Wait until
  then, and run the same command again.
- "A CAA record of the domain does not allow Let's Encrypt." Change that record at your DNS
  provider.
- "Let's Encrypt did not find the right record in the DNS: the DNS provider can be slow to show
  it. Run the same command again later." The record that proves the name was made, but Let's
  Encrypt did not see it yet. Wait a few minutes.
- "The DNS record was not seen in time: the DNS provider can be slow. Run the same command
  again later." Proving the name through the DNS can take up to ten minutes, and a provider is
  sometimes slower than that.
- "The DNS provider may have refused the login or password: check them on its site. To type
  them again, delete the files in /etc/meepearl-acme/credentials, then run the set-up again."
  Delete the files only if the login or the password is wrong: the set-up command then asks for
  them again.
- "The lines above say why." No other line fits: the reason is in lego's output, just above.

The set-up script makes a trial with Let's Encrypt's test service before the
real certificate. If the trial did not work, nothing was put in place and
Meepearl keeps the certificate it had, and the settings of the renewal are put
back as they were. Run the command again once the cause is dealt with: what
was kept (lego) is not asked again. A login and a password that no trial has
passed with yet are not kept when the trial fails: the command asks for them
again. A login or a password that is new, or another DNS provider, is tried at
once with the test service, even when a certificate is already in place.

The firewall part of the set-up script was refused or does not hold
--------------------------------------------------------------------

This is about ``sudo meepearl-setup-pi --only firewall``, described under
:ref:`A firewall for the Internet`. When the script refuses before it has
changed anything, it says so, and nothing was changed.

"A connection is open from…"
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The whole message names an address, and says that the firewall would limit
it to Meepearl's page: new connections from there would be refused. There are
three cases:

- It is your own session from home, and it came by the IPv6 Internet address
  of this computer. Open a new session by the local address, for example
  ``ssh -4 pi@192.168.1.20``, and run the command again from there.
- It is another network of yours, such as a VPN. Add it under ``[internet]
  local_networks`` in ``/etc/meepearl/config.toml``, and run the command again.
- It is not yours: a visitor from the Internet. Do not add it: wait until it
  has closed, or close the router's forwarding of that port, then run the
  command again.

"Another firewall manager (…) is in charge on this computer"
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

ufw is turned on, or firewalld is running. The script asks you to add
Meepearl's rule there instead: it does not put a second firewall beside it.

"nftables is not installed"
~~~~~~~~~~~~~~~~~~~~~~~~~~~

The script says "nftables is not installed: sudo apt install nftables, then
run this again." Do that:

.. code-block:: shell-session

   $ sudo apt install nftables

"No trial is waiting to be confirmed"
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

You ran ``sudo meepearl-setup-pi --only firewall --confirm`` when no trial
was waiting: the 5 minutes are over, the computer was restarted, or none was
started. The script says "the firewall is not kept". Run the firewall part
again, and confirm it from a new session before the 5 minutes end:

.. code-block:: shell-session

   $ sudo meepearl-setup-pi --only firewall

Where the script says "The firewall is already kept: nothing waits to be
confirmed.", the firewall was confirmed before: there is nothing more to do.

"The 5-minute timer could not be started"
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The whole message is "The 5-minute timer could not be started: the firewall was
not loaded." Without that timer no trial is made. If you had already kept a
firewall, the script took it away before this step, and says so: "The firewall
you had kept is off now: run this again to put it back." Running it again only
starts a new trial: until you confirm it from a new session, no firewall of
Meepearl's protects this computer. If a timer of an earlier trial is in the way,
the script gives the command to clear it:

.. code-block:: shell-session

   $ sudo systemctl reset-failed meepearl-firewall-undo.timer

Then run the firewall part again, and confirm it from a new session before the 5
minutes are over.

The firewall is kept but not loaded
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``meepearl check-internet`` says "to do: the firewall is kept but not loaded:
sudo systemctl restart meepearl-firewall.service and see: journalctl -u
meepearl-firewall.service". Do both:

.. code-block:: shell-session

   $ sudo systemctl restart meepearl-firewall.service
   $ journalctl -u meepearl-firewall.service

The journal gives the reason. Check also the entries under ``[internet]``
in ``/etc/meepearl/config.toml``: each is an address or a network.

A program at home hangs or is refused when it uses the computer's name
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The program reached this computer by its IPv6 Internet address, which the
firewall treats as the Internet: only Meepearl's page answers there, and
anything else is refused at once. Most programs then try the local address
by themselves. For one that does not, use the local address (for instance
``ssh -4 pi@192.168.1.20``). Declare the home's IPv6 network under
``[internet] local_networks`` only if your provider gives you a prefix that
never changes, and then only your own /64: a prefix that changes would later
be someone else's. Then run ``sudo meepearl-setup-pi --only firewall``
again, and confirm it. See :doc:`internet`.

Asking for help
---------------

No support is provided: an issue is welcome, but may get no answer (see the note at the top of
:doc:`install`).

When the printer does not answer or refuses a file, open **Settings**, **Computer**, and go to
**Diagnostics** (the home page links to it when the printer does not answer; see
:doc:`screens`). It shows whether the serial port opened, what the printer last said, whether
the power supply is under voltage at that moment (for a drop during a print, see
:ref:`help-under-voltage`), and the free space.

**Download the report** saves the same as a text file, in English whatever the
language of the page, to attach when asking for help. It holds the version of
Meepearl; the model, the system and the kernel of the computer, and the version
of Python; the serial port, its speed and how opening it went; what the
printer was last seen doing and its firmware, when they are known; the free
space; the last commands sent to the printer, with its answers; and the last
problems Meepearl noted.

It never holds the password, a one-time code or an access key; the name Meepearl
has on the Internet, the name shown for the printer or the names allowed under
``[http]``; any address, the name of the computer or the folders of the files;
or the name of a file: for a command, the report gives only the kind and the
length of the name, as in ``M23 <file .ctb, 37 chars, in a folder>``; for an
answer that is not one of the printer's usual answers, only its beginning, if
that is known, and its length, as in ``ok ... (37 chars)``.

The report is given on the local network alone: from the Internet it is
refused (``local_network_only``). Reading it sends the printer nothing while
Meepearl knows that a print is on, or without a recent state of the printer.
Where the report does not help, see :ref:`Other Issues` to ask on GitHub, and
attach it.

Other Issues
------------

If your issue isn't listed above, check Meepearl's log for clues:

.. code-block:: shell-session

   $ sudo journalctl -u meepearl.service

Also check the message buffer of the Linux kernel for errors:

.. code-block:: shell-session

   $ sudo dmesg

If none of that helps, go through the :doc:`installation guide <requirements>` once again, then
`file an issue on GitHub <https://github.com/jpreculeau/meepearl/issues/new/choose>`_ and
attach the report described under :ref:`Asking for help`.
