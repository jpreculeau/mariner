Password and Settings
=====================

Meepearl asks for a password before it shows its page or does anything the
page does: listing, sending and deleting files, starting, pausing and
stopping a print, shutting the computer down, changing settings.

Choosing the password
---------------------

The first time the page is opened, it asks for a password to be chosen: type
it twice, at least 14 characters. Three or four words that have nothing to do
with each other make a good one. What everybody tries first is refused: a row of
keys, a few characters over and over, or one or two of the usual words, such as
the name of a printer, with a few digits. A shorter one chosen with an earlier version still opens the page;
the next one chosen has to be longer. It is chosen from the local network
or with ``sudo meepearl set-password``, never from the Internet (see
:doc:`internet`). Whoever opens the page first
chooses it, so do it right after installing Meepearl, before the printer is
left on the network.

To give no one else the chance, choose it from a terminal on the computer
Meepearl runs on, before opening the page at all:

.. code-block:: console

   $ sudo meepearl set-password
   New password for Meepearl:
   Again:
   The password was set (in /var/lib/meepearl).
   Every browser that was signed in has to sign in again.

The same command replaces a password at any time, and signs every browser
out. It writes the password in the folder Meepearl reads and says which one.
Where Meepearl is not installed as a service but run by hand under your
own account, run it as that account (``meepearl set-password``, without
``sudo``), so that it works on the folder that account uses. If there is no
folder to write in yet and Meepearl is installed as a service, the command
says "There is no /var/lib/meepearl yet: run sudo meepearl-setup-pi --only
password, which makes it and asks for the password." Where Meepearl is not
installed as a service, it says instead "There is no /var/lib/meepearl yet:
start Meepearl once first, then run this command again with sudo. If Meepearl
runs by hand under an account of yours, run this command as that account."

If an old password was left in the spare folder of a Meepearl run by hand
(``~/.meepearl/state``, see `Where this is kept`_), the command removes it and says so, for instance
"The old password left in /home/you/.meepearl/state was removed." Otherwise Meepearl
would read it again if the folder it uses went away. The same goes for an
old ``session.key``, which it calls "session key".

If the folder belongs to another account than the one Meepearl runs under, the
command does not write in it. It prints how to put it right, and nothing is
changed:

.. code-block:: console

   /var/lib/meepearl belongs to another account than the one Meepearl
   runs under: Meepearl does not use it, its page stays shut.
   To put it right:
       sudo chown -R meepearl:meepearl /var/lib/meepearl
       sudo chmod 700 /var/lib/meepearl
   then run this command again.
   Nothing was changed.

The command names the account Meepearl runs under: ``meepearl`` where that
account exists (the service), else your own account.

If that folder is reached through a link, the command says so, asks you to
name the folder itself under ``[state]`` in ``config.toml``, and changes
nothing. If the spare folder (``~/.meepearl/state``) is a link or belongs to
another account, it is *left alone*: see `When a command leaves a folder
alone`_.

The password is not kept as it is typed, but as a *hash* from which it cannot
be read back, not even by Meepearl. It can be replaced, never recovered.

The one-time code
-----------------

From the Internet, the password is not enough: Meepearl also asks for a
*one-time code*, six digits that an application on your phone gives and
that change every half minute. On the local network the password alone
signs in. See :doc:`internet` for what else changes from outside. An
:ref:`access key <Access keys>` stands for the password and the code
together, from outside as well.

To set it up, either:

- in the page, from the local network: **Settings**, **Access**, **One-time code**,
  **Set up the code**. The page shows a key. In the application
  (Aegis, FreeOTP, Google Authenticator or any other that speaks TOTP),
  add an account and type the key, or open the link on the phone itself;
  then type the code the application gives, to check that it took the key
  in;
- or from a terminal on the computer Meepearl runs on:

  .. code-block:: console

     $ sudo meepearl set-code

  which shows the same key and asks for the same first code. It keeps the
  code in the folder Meepearl reads, says "The one-time code is set up (in
  /var/lib/meepearl)." and removes an old code left in the spare folder, with
  "The old one-time code left in … was removed.". As for the password, a
  folder that belongs to another account is refused and the command prints how to put it
  right.

**Replace the phone**, in the same part of the settings, asks for the
password and sets the code up on another phone; the old phone's codes stop
working once the new phone's first code is given. To remove the code:
**Remove the code** (it asks for the password too), or
``sudo meepearl reset-code``. It clears the code in every folder Meepearl
may keep it in, says "The one-time code was done away with (in …)." for
each, then "Meepearl reads …", and, when it removed the code from the folder
Meepearl reads, it is noted in the :ref:`Recent sign-ins` of the page. Without
a code, nobody signs in from the Internet. Replaced or removed, a code signs
out whoever had signed in from the Internet with it, for good: the browser of
a phone that was lost does not come back when the next code is set up.

The code depends on the time: the computer's clock and the phone's must be
right, within half a minute or so. A computer that reaches the Internet
sets its clock by itself; one that has just started without it may refuse
right codes until it has.

A lost phone locks nobody out at home: sign in from the local network, or
use the terminal, and set the code up on the new phone.

Access keys
-----------

An *access key* (browsers call it a *passkey*) lets your phone or computer
sign you in with its own lock: fingerprint, face or unlock code. It stands
for the password and the one-time code together, from the Internet as well.
Meepearl keeps only what it needs to check a key, nothing that could sign in
in its place.

At home, the password alone signs you in: an access key saves you typing it. It
is mostly useful when Meepearl is reached from the Internet.

What an access key needs
~~~~~~~~~~~~~~~~~~~~~~~~

- **A public name for Meepearl**: ``public_name`` under ``[internet]`` in
  ``config.toml`` (see :doc:`internet`): a domain name that you own
  (``printer.example.org``) or one that a service gives you to follow a home
  connection whose address changes. To use Meepearl from the Internet, it leads to
  your router, which passes the connection on. To use it at home alone, the DNS of
  your home (the router, AdGuard Home, Pi-hole…) makes it lead to the computer that
  runs Meepearl: nothing is opened to the Internet. A browser makes a key for a name, never for
  an address: with no public name, no key can be made.
- **The page open at that name, over HTTPS, with a certificate the browser
  accepts without a warning.** That means a certificate from an authority
  for that name (Let's Encrypt and the like), not the one Meepearl makes for
  itself, and one that Meepearl's account can read: see :doc:`https`. Where
  the router listens on another port than 443, the address has the port in
  it (see :doc:`internet`); Meepearl's own HTTPS port (5443 unless set) works
  too, and a key made at any other port is refused.
- **The password**, asked each time a key is added or removed, and each
  time the setting "Only access keys from the Internet" is changed.
- **A device that keeps the key on itself and checks that it is you** (a
  finger, a face or its unlock code). A phone, a computer or a password
  manager does, and so does a recent USB security key with a PIN. An old USB
  security key that cannot keep keys is refused by the browser. A computer
  with no lock of its own can often use a phone instead: the browser offers
  it, and the phone is then the device that keeps the key.

**Settings**, **Access**, **Access keys** says which of these is missing, and what puts it
right. Without a name, it writes the command that sets up the name and its
certificate together: type the name in **Name for Meepearl**, press **Copy the
command**, and type it on the computer that runs Meepearl (see
:ref:`A certificate from Let's Encrypt`).
The page never asks for the login of your DNS provider: the command does. Once
the name is set, and while the page is open at another address, **What is ready**
says until when the certificate lasts, and
whether the name leads to Meepearl, as the computer that runs it is told; your
phone may be told otherwise. Open at the name, the page speaks only of a
certificate that will not do. A device without a lock shows only when you try:
see :doc:`troubleshooting`.

Some routers do not pass on an answer of the DNS that leads a public name to an
address of the house ("DNS rebinding protection"): add the name to the exceptions
of the router, or have the devices use the DNS of the house directly.
Another name later on makes the keys already added useless: they are made for
one name.

Some routers do not answer a computer of the house that calls the house's
own public name from inside. If the page does not open at the public name
from home, add the key from outside the house instead (a phone on mobile
data, for instance).

Adding an access key
~~~~~~~~~~~~~~~~~~~~

1. Open Meepearl at its public name and sign in. Where the page is open at
   another address, **Settings**, **Access**, **Access keys** says "To add an access
   key, open this page at" and gives the address to open instead. If that
   address does not open from home (see above), open it from outside the
   house, on mobile data for instance, and sign in with the password and
   the one-time code: a key can be added from there as well. That takes a
   one-time code that is set up: if none is, set it up first, at home (see
   `The one-time code`_).
2. Open **Settings**, **Access**, **Access keys**.
3. If you wish, type a name in **Name of the key (optional)** (for example
   "My phone"): it is what tells the keys apart in the list. At most 40
   characters, on one line. Left empty, the page names the key "Key added"
   followed by the date.
4. Type the password in **Current password**.
5. Press **Add an access key**. The page says "Waiting for the device…":
   follow what the phone or the computer asks (its lock, and where to keep
   the key).
6. The page says "The access key was added." and the key shows in the list.

Add one for each device you sign in from. A device that already holds a key
for Meepearl is not made to hold a second ("This device already holds an
access key for Meepearl."). Ten keys at most: with ten, the page says "You
have 10 access keys, the most allowed. Remove one to add another."

Once you press "Add an access key", the device has three minutes to be
used: a key left unfinished for longer is refused ("This access key can no
longer be added: it took more than 3 minutes, or something changed meanwhile.
Start again."), and nothing is kept. Press the button again.

When Meepearl refuses a key at the last step, after the phone or the computer
made it, the device may still hold its half of it: a key that Meepearl does
not know. It does no harm if left, and it can be deleted in the settings of
the device or of the password manager. If the device offers that key when
signing in, the page says "This access key was not accepted.": choose
another.

In the list, each key shows its name, "Added" and the date, and "Last
used" and the date, or "Never used". With no key, the list says "No access
key yet."

A phone that is replaced does not always take its keys along: some copy them
to the new phone through the account of the phone, others do not. If the new
phone has none for Meepearl, add one from it, then remove the old phone's key.

Signing in with an access key
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

On the sign-in screen, **Use an access key** stands above the
password, with "or with the password" under it. Press it and follow the
device. Neither the password nor the one-time code is asked, from the
Internet as well, and a key works from the Internet even where no one-time
code is set up.

The button shows only when a password is chosen, Meepearl keeps at least one
key, the page is open at the public name and the browser can sign in with a
key. If it does not show, see :doc:`troubleshooting`.

If the device has no key for this Meepearl, the browser says so itself, or
the page says "You are not signed in: cancelled, refused by the browser, or
the device took too long." If it offers a key that Meepearl does not keep
(one removed since, say), the page says "This access key was not accepted."
and, where the password does serve, "If this device holds no access key for
this Meepearl, use the password or another device."

Removing an access key
~~~~~~~~~~~~~~~~~~~~~~

In **Settings**, **Access**, **Access keys**, press **Remove** next to the key, type
the password and press **Remove the key**. Then:

- Meepearl no longer accepts the key, and a browser that was signed in with
  it is no longer answered from the Internet, wherever it was signed in. At
  home it stays signed in: to close it everywhere, change the password;
- the device keeps the key in its own list, where you can delete it (in the
  settings of the phone, the computer or its password manager). It opens
  nothing in the meantime.

Only access keys from the Internet
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the same part of the settings, the box **Only access keys from the
Internet** is for those who want no password accepted from outside at all. When it is on:

- from the Internet, the password and the one-time code are refused, whoever
  types them: only access keys are accepted;
- on the local network the password always works.

Before you turn it on, have a key on two devices (a phone and a computer,
say): with a single key, losing that device leaves nobody able to sign in
from outside until the setting is turned off at home (see `Lost phone`_).
Check also that you can open Meepearl at its public name from outside the
house.

To turn it on, tick the box, type the password and press **Accept only
access keys**. To turn it off, untick the box, type the password and press
**Accept the password again**. Some more things to know:

- it can be turned on only when at least one key is kept ("Add an access key
  first.") and Meepearl has a public name;
- from the Internet it can be turned on only from a page that signed in
  with an access key; else the page says "From the Internet, this would
  sign this page out: sign in with an access key first, or turn it on from
  the local network.";
- turning it on signs out for good every browser that signed in from the
  Internet with the password and the one-time code. On the local network
  such a browser stays signed in (to sign it out there too, sign out in that
  browser or change the password). Turning the setting off lets the password
  and the code sign in again from the Internet, in a new session: no earlier
  session comes back, and restarting Meepearl or running ``meepearl
  reset-passkeys`` brings none back either. Sessions opened on the local
  network and sessions opened with an access key are not touched;
- while it is on, the last key cannot be removed: "This is the last access
  key, and only access keys can sign in from the Internet. Turn that off first,
  or add another key.";
- anyone who opens Meepearl's page is told whether access keys are in use
  and, seen from the Internet, whether only access keys are accepted: the
  sign-in screen then says "From the Internet, you can sign in to Meepearl
  only with an access key." Which keys exist is never disclosed.

Lost phone
~~~~~~~~~~

Remove its key: from home, or from another device that is signed in
(**Settings**, **Access**, **Access keys**, **Remove**). The key then opens nothing.

If "Only access keys from the Internet" is on and the lost phone held your
only key, Meepearl does not let that last key be removed while the setting
is on. So, in this order:

1. at home, sign in with the password and turn the setting off;
2. add a key on another device. If your router does not let you reach the
   public name from home, do it from outside the house, signed in with the
   password and the one-time code. If no code is set up, or the lost phone
   was the one that gave the codes, first set the code up on the phone you
   have, at home (see `The one-time code`_);
3. remove the lost phone's key;
4. turn the setting on again, at home, or from a page signed in with the new
   key.

Nothing more is needed: the password still works at home.

If the lost phone was signed in from the Internet with the password and the
one-time code, turning on "Only access keys from the Internet" (with a key
on another device) signs it out from there for good; so does replacing or
removing the one-time code. At home it stays signed in until the password
is changed.

To wipe every key at once, or to start clean when Meepearl cannot use its
record of keys (see below) and you do not want to sign in first, run on the
computer Meepearl runs on (this is what it prints when the setting was on and
a one-time code is set up):

.. code-block:: console

   $ sudo meepearl reset-passkeys
   The access keys were removed (in /var/lib/meepearl).
   Meepearl reads /var/lib/meepearl.
   The password and the one-time code sign in from the Internet again.
   If too many wrong one-time codes had closed that, sign in
   once from the local network first.
   Browsers signed out when the setting was turned on stay signed out.
   The devices keep their own copy of each key: delete it there.

It removes the record of keys (even one that cannot be read), the one set
aside as ``access-keys.unreadable`` if there is one, and the setting "Only
access keys from the Internet", in every folder Meepearl may keep them in. Copy those
files first if you want to keep them: nothing brings them back. Then no key signs in.
The password, the one-time code and the local network stay as they are.

If the setting was on, the password and the one-time code are accepted again from the
Internet, as before any key existed, provided a one-time code is set up:
if none is, the command says so and gives the command to set one up
(``sudo meepearl set-code``). It says nothing of the kind when the setting
was not on, since nothing about the password changed.

The command ends no session by itself: browsers stay signed in at home, but one that was
signed in from the Internet with a key is no longer answered from there, since the
key is gone.

It works whether Meepearl is running or not, and says so when there was nothing
to remove. If it cannot remove everything, it says so,
and what is left where some of it was removed (the keys may be gone already,
with the setting still on: nobody then signs in from the Internet until it
is removed; run the command again with ``sudo``). It names each folder it cleared, then
says "Meepearl reads …". When it removed keys from the folder Meepearl reads, it is noted in
the :ref:`Recent sign-ins` of the page.

Access keys and a password that is reset
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Clearing the password (``meepearl reset-password``, or the empty file on the
boot drive: see below) leaves the keys, and the setting "Only access keys
from the Internet", as they are. So does choosing or changing the password.
Clearing it signs every browser out all the same, those signed in with a
key too.

While no password is set, keys do not sign in: choose a password first,
from the local network or with ``sudo meepearl set-password``. The keys work
again once it is chosen.

A key does not take the place of the password where the page asks for it:
adding or removing a key, turning "Only access keys from the Internet" on or
off, replacing or removing the one-time code, and changing the password. If
you forget the password while your keys still work, they sign you in, but
none of that can be done until you clear the password and choose a new one
(see `A password that is lost`_).

Access keys in the journal
~~~~~~~~~~~~~~~~~~~~~~~~~~

**Settings**, **Access**, **Recent sign-ins** (see below) tells what happens to the keys,
in these words:

- "Signed in with an access key"
- "Access key added" and "Access key removed"
- "Access key refused": a key that was not accepted, or a sign-in that took
  too long or was answered twice. Like wrong passwords, these are kept apart
  from the rest;
- "Access key refused: it may have been copied"
- "Only access keys from the Internet: turned on" and "…: turned off"

The one that asks something of you is "Access key refused: it may have been
copied". On the page this row starts with "To check:". A key keeps a count
that goes up each time it is used. This one did not go up, which can mean
that the key was copied. The page says "The counter of this access key went
backwards: there may be a copy of it. Sign in another way, remove it in
Settings and register it again." So do that: sign in with the
password or another key, remove the key from **Settings**, **Access**, **Access keys**,
and add it again from the device. Meepearl does not remove the key
itself: that is your decision.

When Meepearl cannot use its record of keys
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl keeps the keys in the file ``access-keys`` of its state directory
(see `Where this is kept`_). If it cannot use that file (it is damaged, it
belongs to another account, or it is open to other accounts), your keys no
longer sign in, and the list shows none: "No access key yet." Where the
file belongs to another account or is open to other accounts, Meepearl's log
says that it can be read or written by another account and is not used. A
damaged file is reported in the log only when the next key is added (below).

If the file is only on the wrong account or too open (after a copy made as
``root``, say), it is not lost. Give it back before you add any key:

.. code-block:: console

   $ sudo chown meepearl:meepearl /var/lib/meepearl/access-keys
   $ sudo chmod 600 /var/lib/meepearl/access-keys

(with the state directory and the account of your installation, if they are
not those). Your keys sign in again at once.

If it is damaged, Meepearl does not write over the file. When you next add a
key, it moves the old file aside as ``access-keys.unreadable`` in the same
directory, closed to other accounts, says so in its log and starts a new
record. It never reads the old one again, and removes it the first time
**Settings**, **Access**, **Access keys** is opened thirty days or more later. Keep a
copy elsewhere before then if you want to look at it. The keys that were in
it have to be added again.

If "Only access keys from the Internet" was on at that moment, it stays on:
it is kept in a file of its own (``access-keys-only``). Nobody then signs in
from the Internet, since no key can be read, and the password and the code
are refused there. At home, the password still works. So sign in at home,
then either:

- turn the setting off (**Settings**, **Access**, **Access keys**, the password), which
  gives the Internet its password and code back; or
- add a new key (the setting is still on), at home, if the public name
  opens from there: it starts a new record, and from the Internet that key
  signs in. If the public name does not open from home, take the first way
  instead: turn the setting off, add the key from outside the house with
  the password and the one-time code, then turn the setting on again.

Or, from a terminal on the computer, ``sudo meepearl reset-passkeys`` removes
the record and the setting at once (see `Lost phone`_).

Recent sign-ins
---------------

**Settings**, **Access**, **Recent sign-ins** lists the latest sign-in
events (up to fifty wrong passwords, refused access keys and closings,
and up to fifty of all the rest): sign-ins, wrong passwords, a right
password sent with a wrong code, the password or the one-time code being
changed, sign-in being closed to the Internet, and what happens to
:ref:`access keys <Access keys>` (keys used, refused, added or removed). A
password, a one-time code or the access keys cleared from a terminal on the
computer are listed too ("Password cleared from a terminal on the computer",
"One-time code removed from a terminal on the computer", "Access keys removed
from a terminal on the computer"), with "This computer" in place of an
address. Wrong passwords, or refused keys, sent one after the other from one
place are one line, with how many; they are kept apart from the rest, so that
a crowd of them does not push out the sign-in you are looking for. Each line says
when, and where from: the local network or the Internet, and the address.
Above the list, and in a message when you sign in, Meepearl says how many wrong
passwords were sent between your last two visits (not counting your own
slips just before signing in), and, apart, how many times the right password
came with a wrong code. If that was not you (a code mistyped, or one used a
second time: a code works once, and the next comes within half a minute), it
means somebody else knows the password. What was typed is never kept.

Anything reachable from the Internet gets a few wrong passwords.
Many of them, or one from the local network that is not yours,
are worth a look: see :doc:`internet`.

Signing in and out
------------------

Once signed in, a browser stays so for a month from its last visit, through
restarts of Meepearl and of the computer. **Settings**, **Access**, **Sign out** ends that
browser's session for good: its cookie is of no use afterwards, even copied.
Changing the password (**Settings**, **Access**, **Password**) asks for the
current one and signs every other browser out: do that if a browser you do
not trust was ever signed in.

After three failed attempts the next one has to wait: one second, then
two, four, and so on up to thirty. A wrong password counts, and so does an
access key that is refused. The count starts again at the first right
one. It is kept for each computer (by its address), so that someone
else's wrong passwords do not keep you waiting. Only a few computers have a
count of their own at a time; past that the rest share one. Where
Meepearl is made to listen over IPv6, the computers of one network share a
count: a computer has as many such addresses as it likes.

What the password does not cover
--------------------------------

Slicers send files and start prints over the network, and none of them can
give a password. Their two interfaces are therefore **not** behind it:

- UVtools, on the port Meepearl listens on in the clear (``/uvtools/...``,
  port 5000 unless set otherwise under ``[http]``);
- SDCP, which Lychee Slicer and ChiTuBox speak, on UDP port 3000 and TCP port 3030.

Anyone on your network can use them while they are on, and what goes
through them is not encrypted (the page itself is: see :doc:`https`). Switch off the ones
you do not use, under **Settings**, **Files**, **Slicers** (Meepearl then has to be
restarted, which the page offers to do), or in ``config.toml``:

.. code-block:: toml

   [uvtools]
   enabled = false

   [sdcp]
   enabled = false

See :ref:`Network Printing` for what each interface is for.

Other programs on the same computer
-----------------------------------

A browser tells sites apart by their name, not by their port: the cookie
that says you are signed in to Meepearl is also sent to the page of any other
program served from the same computer (a camera's page, a network filter).
So that such a program cannot use it, signing in also gives Meepearl's page a
key that the browser keeps for that page alone and that goes with each of
its requests; the cookie without the key opens nothing, except the picture
of a file. In a browser set to keep nothing, the key lasts as long as the
tab: reloading the page asks for the password again.

A password that is lost
-----------------------

It cannot be read back: it is cleared, and a new one chosen at the next
visit. Clearing it takes access to the computer itself, in either of
two ways.

From a terminal on the computer Meepearl runs on (over SSH, for instance):

.. code-block:: console

   $ sudo meepearl reset-password
   The password was cleared (in /var/lib/meepearl).
   Meepearl reads /var/lib/meepearl.
   Until a new one is chosen, whoever opens Meepearl's page first chooses it. To choose it here instead, run: meepearl set-password

- When it worked, it says where the password was cleared, then which folder
  Meepearl reads, as above.
- "No password was set (looked in …)." means that this account found none
  to clear. Unless the page is shut (see below), it then says "Open Meepearl's
  page to choose one, or run: meepearl set-password" and "If Meepearl runs
  under another account than this one, run this command as that account."
  If the page still asks you to sign in, Meepearl runs under another
  account: for an installation made by hand, run the command again as your
  own account, without ``sudo``.
- "… was left alone" is explained in `When a command leaves a folder alone`_.

The command clears the password in every folder Meepearl may keep it in (see
`Where this is kept`_). When the folder Meepearl reads is of another account, reached through
a link, or not a folder at all, the page stays shut: the command says so and
prints how to put it right instead of "Until a new one is chosen…", since
nobody can choose a password there. It does so too where it found nothing to
clear, in place of the invitation to open the page.

Until a new one is chosen, whoever opens the page first chooses it. To
choose it yourself at the same time, run ``sudo meepearl set-password``
instead: it replaces the password whether or not the old one is known.

Without a terminal: switch the computer off, put its card in another
computer, and make an empty file named ``reset-password`` (or
``reset-password.txt``) on the card's first drive, the small one that shows
up under any system (``bootfs``). Put the card back and start the computer:
Meepearl clears the password. Installed as a service it may not write to that
drive, so it leaves the file there and remembers having obeyed it: the file
is passed over from then on, until it is written again. Remove it when the
card is next in a computer.

Either way every browser is signed out.

When a command leaves a folder alone
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The commands do not look into, and do not remove anything from, a folder that
is reached through a link or that belongs to another account. They say so:

.. code-block:: console

   /home/you/.meepearl/state was left alone: it belongs to another account.
   If Meepearl's records are there, remove them by hand.
   Everything else was done: only that folder was not touched.

("it is reached through a link" for a link.) This is said only of the spare
folder (``~/.meepearl/state``). For the folder Meepearl reads itself, the
command says instead why its page is shut and what to do, as above. The last
line is there when something was done and everything else went well. Where a
command leaves a folder alone, it ends as failed (status 1, which matters only
to scripts), even though everything else was done. Look in that folder. If
Meepearl's files are there (``password``, ``one-time-code``, ``access-keys``,
``access-keys.unreadable``, ``access-keys-only``, ``session.key``, ``https-key.pem``,
``home_assistant.json``, ``mqtt.json``, ``robots.json``, ``homekit.keys``, ``app-keys.json``, ``cameras.json``,
``settings.json``), remove
them by hand: they may hold a password or
another secret. Other files there (``sign-ins``, ``signed-out.json``,
``sdcp_history.json``, ``printed_files.json``) do no harm and
may be removed too. If it is a link you made to keep Meepearl's things elsewhere, name the
real folder under ``[state]`` in ``config.toml`` instead: Meepearl does not
follow links. Otherwise remove the link itself, not what it
leads to: ``rm`` followed by its name, with no ``/`` at the end (for instance
``rm /home/you/.meepearl/state``).

A command that cannot look into the folder at all (this account may not)
says "This account may not look into the folder Meepearl keeps things in."
and "Nothing was changed. Run this command with sudo." When a file cannot be
removed, the command says why and what is left. It adds "Run this command
with sudo." only where the refusal is one of rights and the account is not
root; otherwise it adds "Remove it by hand."

When the reset commands have removed something from the folder Meepearl reads,
they add a line to the :ref:`Recent sign-ins` of the page, with "This
computer" as the place. If the journal cannot be read,
it is left as it is and the command says "This was not noted in Meepearl's
journal of sign-ins: it could not be read."

Settings
--------

*Settings*, in the menu, holds what can be changed without opening a
terminal:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Setting
     - What it does
   * - Name shown for the printer
     - Shown at the top of every page. Empty, the name in ``config.toml``
       (``display_name`` under ``[printer]``) is used.
   * - Model of the printer
     - Tells slicers which printer this is, and the page which files are for
       another: see :doc:`screens`. Not chosen, what ``config.toml`` says under
       ``[sdcp]`` is used.
   * - How Meepearl reaches the printer
     - By its cable, or over the network for a printer that allows it, with its
       address and, where it has one, its password: see :ref:`Printers reached
       over the network`. Shown and changed on the local network only.
   * - Pause to check that the print holds on the plate
     - Pauses each print started from Meepearl once, early on, in its
       supports: see :doc:`screens`. Off by default.
   * - Stir the resin before printing
     - Has the plate stir the resin before each print started from the page, on
       the local network, for as many minutes as you choose; or only when the
       resin has stood for as many hours as you choose. Only on a printer
       reached by its cable. Off by default: see :ref:`help-stir-first`.
   * - UVtools
     - Serves the addresses UVtools sends files and commands to. Takes
       effect when Meepearl is started again.
   * - Lychee and ChiTuBox (SDCP)
     - Answers the discovery of Lychee Slicer and ChiTuBox and takes their files and commands. Takes
       effect when Meepearl is started again.
   * - Do not ask when the printer does not answer
     - Replacing or deleting a file while the printer is silent normally
       asks whether it is switched off, because a silent printer cannot say
       whether it is printing that file. With this on, Meepearl goes ahead
       as if you had answered yes. A file that a printer which *does*
       answer is printing stays protected.

What is changed here comes before what ``config.toml`` says. The page also has
its own tabs for upkeep, equipment (Home Assistant, Apple's Home, MQTT, robots
and cameras), resins and appearance: see :doc:`screens`. The other settings of
:doc:`configuration` are set in ``config.toml`` only.

Where Meepearl is installed as a service, *Restart Meepearl* stops it and the
service starts it again; a print under way goes on, a file being sent is
lost. Run by hand or in a container, restart it the way it was started.

Settings in separate files
~~~~~~~~~~~~~~~~~~~~~~~~~~

Where the package is installed, Meepearl reads the files named ``*.toml`` in
``/etc/meepearl/config.d`` after ``/etc/meepearl/config.toml``, in the order of
their names (``10-name.toml`` before ``20-other.toml``; the order is that of
the letters, so begin each name with two digits: ``9-x.toml`` would come after
``10-name.toml``). Each changes only
what it sets: a table it names is changed key by key, a list it sets replaces
the list before it, and the later file wins where two set the same key. For
instance ``/etc/meepearl/config.d/10-name.toml``:

.. code-block:: toml

   [http]
   port = 5000
   max_upload_size_mb = 4096

Nothing else of ``config.toml`` changes. The service and the ``sudo meepearl
...`` commands read them alike; a Meepearl run by hand with a ``config.toml``
of its own (in the folder it runs from, or in ``~/.meepearl``) reads no file
of that folder.

A file is read only if it is a regular file (not a link), belongs to root,
and no other account can write to it; the folder must be root's too, and
closed to writing for other accounts. Files whose names do not end in
``.toml`` or begin with a dot (``10-name.toml.dpkg-old``, ``.draft.toml``)
are skipped silently. A file that is not read for another reason
does not stop Meepearl, which starts with the rest; the reason is given in a line
such as "/etc/meepearl/config.d/10-name.toml is not read: it does not belong
to root": in the log at start, on a line that begins "Configuration:"
(``journalctl -u meepearl``), and before the output of each ``meepearl``
command. The package makes the folder and ships no file in it, so an upgrade
of the package never asks about these files; removing the package leaves the
ones you added, for you to delete.

Saving the settings and putting them back
-----------------------------------------

What was set from the page can be saved in one file and put back later: on
another card, or after a mistake. Both are done in **Settings**, **Computer**,
under **Backup of the settings**, by whoever is signed in, from the local network only.
**Save the settings** gives a file named like ``meepearl-2026-12-29.json``. To put it
back, press **Put back a backup** and choose that file.

What is in the file
~~~~~~~~~~~~~~~~~~~

- the settings changed from the page: the name and the model of the printer,
  how Meepearl reaches it, without its password, and the boxes you ticked;
- the printer models you added;
- your resins, and which one is in the vat;
- upkeep: when a part was changed, after how much to be reminded, and how long
  the fan was on;
- the link to Home Assistant, without its token;
- the link to MQTT, without its password;
- the robots, without their keys;
- the cameras, the settings of the timelapse, and which camera watches the prints;
- the history of prints, how often each file was printed, and the counts of what
  wears. A print that is not over is not in it, nor are the oldest ones when there
  are too many for one file. None of this is in the file when
  the history is not kept, or is kept in another place (``[sdcp]
  history_enabled`` and ``history_path``, see :doc:`configuration`).

What is never in it
~~~~~~~~~~~~~~~~~~~

- the password of the page, the access keys, the one-time code and the key that
  signs the session cookie;
- the token of Home Assistant, the password of MQTT, the keys of the robots and
  the password of the printer;
- what pairs an iPhone in Apple's Home: on a new card, show the printer in Home
  and pair it again;
- the journal of sign-ins;
- ``config.toml`` and the other files of ``/etc/meepearl``;
- the files to print and the timelapse videos;
- the appearance of the page, which each browser keeps for itself.

What putting it back does
~~~~~~~~~~~~~~~~~~~~~~~~~

Each part that is in the file takes the place of what is there. It is not added
to it: the history of prints is replaced too, and the timelapse videos of prints
that are not in it are deleted. It is all or nothing: when the file is refused,
nothing is changed.

A password, token or key that is already here stays, when it still goes with
what is put back: the same address, for instance. Otherwise the page says what
is to be typed again:

- the password of the printer, for a printer reached over the network;
- the token of Home Assistant: the link is off until you type it;
- the password of MQTT: the link is off until you type it;
- the key of a robot: it is no longer called after a print until you choose it
  again;
- a camera whose address held something after ``?`` that may be a password. It
  is left out, and is to be set up again.

Installed as a service, Meepearl then stops and is started again by itself.
Run by hand or in a container, restart it the way it was started.

When it is refused
~~~~~~~~~~~~~~~~~~

Putting back waits until nothing is going on. It is refused while a print is
under way or waits, while a file is being sent to the printer, while the plate
moves, the heater is on or a robot is at work, and while Meepearl is being
updated. A printer that does not answer does not stop it, unless it was printing
when it was last heard of.

A file is also refused when it is not a backup of Meepearl, when it is larger
than 500 kB, when a part of it cannot be used, or when a newer Meepearl made it:
update this one first.

.. warning::

   Keep the file safe. It holds no password, token nor key of those listed
   above, but it tells names, addresses and the history of your prints. What an
   address holds before a ``?`` is kept as written.

Where this is kept
------------------

In the *state directory*, ``/var/lib/meepearl`` unless ``directory`` under
``[state]`` in ``config.toml`` names another. It belongs to the account
Meepearl runs under and no other account can read it.

Installed as a service, Meepearl reads ``/etc/meepearl/config.toml``, then the files of
``/etc/meepearl/config.d``, and nothing else. Where the package is installed, the
``sudo meepearl ...`` commands act for the service: run as root or as the account ``meepearl``,
they read the same files and no other ``config.toml`` (not one in the folder you run them
from, nor one in root's home), and use no spare folder. Without that account, or where it is
an account someone signs in with (numbered 1000 or more), Meepearl is run by hand: the
commands, as root too, read the first found of ``./config.toml``,
``~/.meepearl/config.toml`` and ``/etc/meepearl/config.toml``, as Meepearl does.

Meepearl uses **one** folder only, the folder Meepearl reads: this state
directory or, when the state directory is not there and cannot be made
(Meepearl run by hand, with no right on ``/var/lib``), the spare folder,
``~/.meepearl/state``, in the home of the account it runs under. The
spare folder is used only when Meepearl is run by hand, never by the service
installed from the package nor by the commands that act for it: a folder that is there but that Meepearl
cannot use is not given up for it (see below). A folder reached through a
link, or one that belongs to another account, is not used either: Meepearl
does not follow the link, its page stays shut, and the password and settings
are not read from any other folder meanwhile. The terminal commands
(``set-password``, ``set-code``, ``reset-password``, ``reset-code`` and
``reset-passkeys``) follow the same rule: they write where Meepearl reads,
and they say which folder that is, in a line such as "Meepearl reads
/var/lib/meepearl." Each also removes from the other of the two folders what
an earlier run left there under the same names (``set-password`` an old
``password`` and ``session.key``, ``set-code`` an old ``one-time-code``, the
resets everything they clear). The folder Meepearl reads holds:

- ``password``: the password's hash;
- ``session.key``: the key that signs the cookie of who is signed in. Remove
  it and restart Meepearl to sign everyone out;
- ``https-key.pem`` and ``https-certificate.pem``: the key and the certificate
  Meepearl made for its own HTTPS (see :doc:`https`). The key is as secret as the
  password is;
- ``signed-out.json``: the sessions that were signed out of, until they
  would have ended by themselves;
- ``settings.json``: the settings changed from the page, with the password of the
  printer if it was given one. Remove it to go back to ``config.toml`` alone;
- ``printer_models.json``: the models of printers that were added from the
  page (see :doc:`supported-printers`);
- ``home_assistant.json``: the link to Home Assistant, with its token (see
  :doc:`home-assistant`): it is as secret as the password is;
- ``homekit.json``: whether the printer is shown in Apple's Home, and ``homekit.keys``, what
  proves that an iPhone is paired (see :doc:`homekit`): as secret as the password is;
- ``app-keys.json``: the applications that follow the prints, with a digest of the key of each
  (see :doc:`mobile-apps`). Remove it to shut them all out;
- ``mqtt.json``: the link to MQTT, with its password (see :doc:`mqtt`);
- ``robots.json``: the robots, with their keys (see :doc:`robots`);
- ``cameras.json``: the cameras (see :doc:`cameras`), with the password an
  address may hold;
- ``timelapse.json`` and the folder ``timelapse``: the camera chosen for the
  timelapse, the videos, and the pictures of those yet to be made (see
  :doc:`cameras`);
- ``growth.json``: the camera that watches the prints; ``not_growing.json``: in which print it
  saw nothing growing any more, and when, until the next print (see :ref:`help-not-growing`);
- ``heating``: the switch of the heater that is to be switched off once the
  print is over. It is there only as long as there is one;
- ``one-time-code``: the secret of the one-time code, with the last code
  that served and the count of wrong ones. Whoever reads it can make the
  codes: it is as secret as the password is;
- ``access-keys``: the access keys, with what Meepearl needs to check them
  and nothing that could sign in in their place (see :ref:`Access keys`).
  ``access-keys.unreadable`` is the same file set aside when Meepearl could
  not use it, until thirty days have passed;
- ``access-keys-only``: there when "Only access keys from the Internet" is
  on, and no longer when it is off;
- ``sign-ins``: the journal of sign-ins and attempts;
- ``sdcp_history.json``: the prints shown to the slicer as past tasks and on the page;
- ``waiting``: the name of the print that is set for later, or waits until it is
  warm enough or until the resin is stirred, if one does;
- ``stirred``: when the plate last stirred the resin to the end;
- ``resins.json``: the resins that were added, and which one is in the vat;
- ``upkeep.json``: when the film, the screen and the filter were changed, after how much to
  be reminded, and how long the fan was on;
- ``supply.json``: in which print the supply of the computer weakened, and when, until the next
  print;
- ``wear.json``: the layers printed, and for how long the screen was lit;
- ``printed_files.json``: how often each file was printed, and how that went;
- ``reset-seen``: which ``reset-password`` file of the card's first partition was
  already obeyed, when Meepearl could not remove it;
- ``update-answer``: what Meepearl last answered to the service that installs
  updates.

Keep this directory when you move an installation; in Docker it is a volume. To
carry only what was set from the page to another card, see
`Saving the settings and putting them back`_.

A copy of this directory is a way in: with ``session.key`` a session can be
made without knowing the password. Keep backups and images of the card where
you would keep the password. If a copy may have got out, change the password
(from the page or with ``meepearl set-password``): Meepearl then makes a new
key and every session made with the old one is refused. The directory holds
more than the password: set up a new one-time code, remove the access keys you do not
know, replace the token of Home Assistant and the passwords of the MQTT broker, of
the cameras and of the printer, take the printer out of the Home application and show
it there again (**Remove from Home**, then **Show it in Home**: this makes new keys), delete ``https-certificate.pem`` and ``https-key.pem`` for new ones
to be made at the next start (a certificate of your own is asked for again from
whoever issued it), and replace the password or key of your DNS provider if the
set-up script was given one: it is kept elsewhere on the card.

If Meepearl cannot use this directory, or the password kept in it (they
belong to another account, after a copy made as ``root`` or a Docker mount;
the directory was moved away; or, when Meepearl starts, the drive is
read-only), it does not fall back on "no password yet": its page says that
it cannot open and lets nobody in, and the slicers' interfaces stay off,
until the directory is put right and Meepearl restarted. The log names the
directory. A drive that goes read-only while Meepearl runs does not shut the
page (a print can still be watched and stopped), but nothing more can be
kept: saving a setting or changing the password says so. For instance:

.. code-block:: console

   $ sudo chown -R meepearl:meepearl /var/lib/meepearl
   $ sudo chmod 700 /var/lib/meepearl
   $ sudo systemctl restart meepearl

The service may write under ``/var/lib/meepearl`` and ``/var/cache/meepearl``
and reads the homes of users without writing to them. It cannot gain rights
it was not started with (``NoNewPrivileges``): shutting the computer down
from the page works through the rights given to Meepearl's account, not
through a ``sudo`` wrapper. If you set
``files_directory``, ``spool_directory`` or the state directory under
``/home``, allow it with a drop-in (``sudo systemctl edit meepearl``):

.. code-block:: ini

   [Service]
   ReadWritePaths=/home/me/prints

From a script
-------------

A script signs in like the page does, and keeps the cookie it is given:

.. code-block:: console

   $ curl -s --cacert meepearl.pem -c jar https://printer.local:5443/api/csrf_token
   {"csrf_token":"IjM4..."}
   $ curl -s --cacert meepearl.pem -b jar -c jar -H 'X-CSRFToken: IjM4...' \
         -H 'Content-Type: application/json' \
         -d '{"password":"correct horse battery"}' \
         https://printer.local:5443/api/auth/login
   {"csrf_token":"ImE1...","page_key":"u3Jk...","success":true}
   $ curl -s --cacert meepearl.pem -b jar -H 'X-Meepearl-Key: u3Jk...' \
         https://printer.local:5443/api/print_status

``meepearl.pem`` is Meepearl's certificate, copied as :doc:`https` says.
The answer to signing in carries the key to send with every request from
then on (``X-Meepearl-Key``), and the token to send with those that change
something (``X-CSRFToken``). Without both the cookie and the key the page's
addresses answer ``401`` with the code ``login_required``, or
``password_not_set`` when no password has been chosen yet. Other answers a
script should expect: ``429`` ``too_many_attempts`` after wrong passwords,
with the seconds to wait in ``Retry-After``; ``503`` ``state_unavailable``
while Meepearl cannot use its state directory; ``500`` ``state_not_written``
when a password or a setting could not be kept there.
