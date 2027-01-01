HomeKit
=======

Meepearl can show the printer in **Home**, Apple's home application on the iPhone and the
iPad, with nothing in between: no other program, no other device. It is optional, and off until
you ask for it.

Home has no kind of accessory for a 3D printer: no progress, no picture. Meepearl gives it two
sensors, enough for it to notify you and to start your automations:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - In Home
     - When it comes on
   * - **Printing**
     - A print is under way, paused ones too. It goes off when the print is over.
       While the printer does not answer, it stays as it was, and Home says that it is not active.
   * - **Printer needs you**
     - For a minute, when there is something to do or to see: a print is over or was stopped;
       it was paused for you to check that it holds, or was not although it was due to be; a camera sees nothing growing under the plate any more (see :ref:`help-not-growing`); a print that waited, or whose file was
       sent to the printer first, was not started; the printer went silent in the middle of a
       print; or the heater, the fan or a robot does not do as it was told.

**Nothing in Home can move the printer nor start a print.** For that there is Meepearl's page.

.. contents:: On this page
   :local:
   :depth: 2

.. _help-homekit-link:

Showing the printer in Home
---------------------------

#. In Meepearl's settings, tab **Equipment**, part **HomeKit**, press **Show it in Home**.
   After a few seconds, a code of eight digits shows.
#. On the iPhone, on the same network as the printer, open Home, press **+**, then add an
   accessory, then the options for one that has no code to scan. Choose the printer in the list.
#. Type the code. Home says that the accessory is not certified: that is true of anything that is
   not sold with Apple's label. Add it anyway.
#. Meepearl's page then says that the printer is in Home.

To be notified on the phone, open the accessory in Home, then its settings, and turn the
notifications on for the sensors you want.

Away from the house, Home needs a hub to reach the accessories: an Apple TV or a HomePod that
stays there. Without one, everything works, but only at home.

If you use Home Assistant already
---------------------------------

Its own bridge to HomeKit can show in Home whatever it knows, the heater and the light
included. Linking Meepearl to Home Assistant by :doc:`mqtt` then leads to the same place.
Choose one of the two: you would otherwise be notified twice.

If the printer is not in the list
---------------------------------

- The iPhone and the computer of the printer have to be on the same network. A guest
  network, or a router that keeps Wi-Fi and cable apart, hides one from the other.
- A firewall on that computer has to let the local network reach the ports 51827 (TCP) and 5353
  (UDP). Meepearl's own firewall does.
- With Docker, the container has to be on the network of its host: ``--network host`` in place of
  the two ``-p`` options, on Linux. As :doc:`install` has it, it is on a network of its own, where
  no iPhone finds it.
- Switch it off then on again: **Remove from Home**, then **Show it in Home**. The code
  changes, and whoever had the printer in Home has to add it again.
- Meepearl's log says why when it does not work (see :doc:`troubleshooting`).

What is kept and what it takes
------------------------------

Meepearl speaks to the iPhone alone, on the local network, and to nobody on the Internet: do
not open port 51827 to the outside on your router. The code works once: when a phone is paired,
no other can pair with it, and you share the printer from Home. Removed from Home, the printer
gets another code for the next phone. After five wrong codes, no more are taken for a minute.

What proves the pairing is kept in ``homekit.keys``, in the folder Meepearl keeps its password in,
which its account alone can read. **Remove from Home** deletes it, for every phone. Delete the
accessory in Home as well: the phone does not do it by itself.

It needs a 64-bit system, and about 20 MB of memory: next to none until it is switched on, and
freed when Meepearl restarts after it is switched off. Prints have to be followed for the
sensors to say what happens: see ``[follow] enabled`` and ``[sdcp] history_enabled`` in
:doc:`configuration`.

This was tried with a program that behaves like an iPhone, not yet with a real iPhone.
