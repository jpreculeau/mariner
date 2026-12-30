Preparing the microSD card
==========================

By the end of this page the board will start from a card that holds Raspberry
Pi OS, will have joined your network, and you will have opened a session on it
with ``ssh``. The next page installs Meepearl there.

The system to put on the card
-----------------------------

Use **Raspberry Pi OS Lite (64-bit)**, based on Debian 13 (``trixie``): in
Raspberry Pi Imager, it is under *Raspberry Pi OS (other)*. The full version
suits too. The Meepearl package is also made for ``bookworm``, but getting a
certificate and putting a firewall on need Debian 13 or a system based on it.
The 64-bit system takes the ``arm64`` package.

In the settings of Raspberry Pi Imager, set these four before you write the
card: the next pages rely on them.

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - What to set
     - Why the next pages need it
   * - The host name
     - It makes the name you reach the board by: a board called ``printer`` is
       ``printer.local``. The page of Meepearl is then at
       ``https://printer.local:5443/`` (see :doc:`https`), and you type this
       name in ``ssh``.
   * - The account (a user name and a password)
     - It is the account you sign in with over ``ssh``, and the one whose
       password ``sudo`` asks for in the commands of the next pages. Do not
       call it ``meepearl``: the Meepearl package makes an account of that name
       for itself, and will not run under one you made.
   * - The Wi-Fi network (its name, its password and its country)
     - It is how the board reaches your network, and so how you reach it,
       with no cable. A Raspberry Pi Zero W or Zero 2 W joins only a 2.4 GHz
       network.
   * - ``ssh`` turned on
     - Every command of the next pages is typed in a session opened with
       ``ssh``.

Write the card, then put it into the board.

First start
-----------

Once the wiring of :doc:`hardware-setup` is done, power the board, and leave
it time to start and to join the Wi-Fi network.

Finding the board on the network
--------------------------------

From your computer, open a session with ``ssh``, giving the account and the
host name you set:

.. code-block:: console

   $ ssh <account>@<name>.local

If that name gets no answer, use the board's numeric address in its place, as
in ``ssh <account>@192.168.1.20``: your router's page shows it.

Leave this session open for the next page.

Next: :doc:`install`.
