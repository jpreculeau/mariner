Mobile applications
===================

Applications made to follow OctoPrint from a phone, such as **OctoApp** (iPhone and Android) and
**OctoPod** (iPhone), can follow a print of Meepearl. They are made by third parties, who have
nothing to do with Meepearl. It is off until you ask for it.

Meepearl is not OctoPrint, and nothing of OctoPrint is in it: it gives, on a port of its own, the
answers that these applications expect. This was written after the documentation of the API of
OctoPrint, compared with the source of OctoPod, and **not tried yet with the applications
themselves**.

.. contents:: On this page
   :local:
   :depth: 2

What they show and what they can do
-----------------------------------

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - In the application
     - With Meepearl
   * - State, progress, time left, layer
     - Yes. The time left is the one of Meepearl's page.
   * - Files
     - Listed; the details of a file say how long it takes. Not sent, moved nor deleted from there.
   * - Pause, resume, stop
     - Yes, except for a printer that Meepearl only watches (see
       :ref:`Printers reached over the network`).
   * - Start a print
     - No. Meepearl's page first asks whether the plate is empty and what the print has to wait
       for; an application would skip that.
   * - Temperature
     - Only the one that Home Assistant measures, if one is set up (see :doc:`home-assistant`),
       shown as the one of the chamber. A resin printer has no nozzle and no heated bed.
   * - Camera
     - The first one of Meepearl's page (see :doc:`cameras`).
   * - Moving the printer, G-code, commands to the computer, plugins
     - No, whatever the application sends.

Some of what the applications show does nothing here: connecting and disconnecting, restarting,
printing or deleting a file, and the rows of the extruder and the heated bed.

.. _help-apps-link:

Letting an application in
-------------------------

#. In Meepearl's settings, tab **Equipment**, part **Follow in a mobile app**, tick **Answer these
   applications**. The address to give the application shows.
#. In the application, on the same network, add a printer or a server at that address: the port
   counts, it is not the one of the page. The applications do not find Meepearl by themselves: type
   the address, with the name of the computer or its IPv4 address.
#. Have it ask for access. At the top of Meepearl's page, a question shows the name the application
   gives and where it asks from. Press **Allow** if it is yours. The question waits five minutes.
   If the application opens a page of the browser, that page leads to Meepearl's.

If the application asks for a key instead, open **If the application asks for a key**, write a name
under **Name of the application**, press **Make a key**, and type the key into the application. It is
shown once.

**Take back** shuts an application out at once. One that was allowed and has yet to fetch its key is
in the same list.

Refused, a device is not heard for an hour. If that was a mistake, untick **Answer these
applications**, tick it again, and have the application ask once more: the keys already given stay.

If it does not work
-------------------

- The part of the settings says when the port is taken. Choose another one under ``[octoprint]``
  (see :doc:`configuration`), then restart Meepearl.
- Where Meepearl's page is over HTTPS, so is this address, with the same certificate. An
  application may refuse one that no authority known to the phone has signed: see :doc:`https`.
- A firewall on that computer has to let the local network reach the port 5001 (TCP). Meepearl's own
  firewall does. With Docker, add ``-p 5001:5001``.
- Through a VPN or a proxy, the request may not look like one of the local network: it is then
  refused.

Notifications
-------------

What an application shows while it is open comes from Meepearl. The notifications it sends while it
is closed go through a service of its own, on the Internet, fed by a plugin for OctoPrint: Meepearl
does not feed it, and they do not come. To be told that a print is over, use the notifications of
:doc:`home-assistant`, or :doc:`homekit`.

Keys and safety
---------------

- The local network alone is answered. Do not open port 5001 to the outside on your router.
- Each application has a key of its own, 20 at most. Meepearl keeps a digest of it, never the key
  itself, in ``app-keys.json``.
- Without HTTPS, the key and all that is said go unencrypted on your network, as the page does: who
  listens there could take the key, and pause or stop a print with it.
- Meepearl's password is never asked for nor taken on this port. Changing it leaves the keys as
  they are; if it is cleared, they open nothing until another one is chosen.
- Switching this off closes the port and keeps the keys for the next time.
- Keys are not in the backup of the settings: let the applications in again on another card.
- The list of the recent sign-ins says when a key was given or taken back.
