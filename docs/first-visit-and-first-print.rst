The first visit and the first print
===================================

By the end of this page you will have opened Meepearl's page, signed in, seen
that the printer answers, sent a file, and run a print: started it, followed
it, paused it and stopped it. The commands of the earlier pages are not needed
for this: you work in a browser.

Open the page
-------------

On a computer or a phone on the same network as the board, open a browser and
type the address the script gave you:

.. code-block:: text

   https://<name>.local:5443/

``<name>`` is the name of the board. If that name finds nothing, put the
board's numeric address in its place, such as ``https://192.168.1.20:5443/``.
The same address with ``http`` and port 5000 sends the browser on to this one.

The first time, the browser warns that the connection is not private, or that
the certificate is not trusted. This is expected: Meepearl makes its own
certificate, and the connection is encrypted all the same. :doc:`https` says
how to go on, in :ref:`The warning of the browser`, and how to have the
browser stop warning.

If the browser says it cannot reach the page at all, go to `If something does
not go as expected`_ at the end of this page.

Sign in
-------

.. figure:: /_static/screens/sign-in.en.webp
   :alt: The page that asks for the password
   :width: 300px

The page shows **Sign in to Meepearl**. Type the password you chose in the
terminal in the field **Password**, and press **Sign in**. A password that is
not the right one is answered with **This is not the password.** and you can
type it again.

If the page shows **Choose a password** instead, no password has been chosen
yet, and whoever opens the page first chooses it. Choose it from the terminal
before anyone else does, with ``sudo mariner set-password``: see
:doc:`password-and-settings`.

.. _help-printer-answers:

Check that the printer answers
------------------------------

.. figure:: /_static/screens/home-ready.en.webp
   :alt: The home page at rest: Ready to print, the button Choose a file, and the switches of the equipment
   :width: 300px

Once you are in, you are on the **Home** page. The menu, at the bottom of the screen on a
phone and at the top on a computer, has **Home**, **Files**, **History** and **Settings**.
At the top right of the page a word says what the printer is doing:

* **Ready**: the printer answers and does nothing. The page says **Ready to
  print** and has a button, **Choose a file**. This is what you want to see.
* **Offline**: the printer does not answer. The page says **Printer not
  answering**: check that the printer is switched on and that its cable to the
  board is plugged in. If it stays that way, see :doc:`troubleshooting`.
* **Printing** and **Paused** are a print that is under way.

The first time, the page also asks **Which printer is this?** Choose the model and press
**Use this model**: Meepearl can then tell you when a file seems to be for another
printer. If it is not in the list, add it, or press **Later**: you can choose it at any
time in the settings.

If the page says **Meepearl cannot be reached**, the board is not switched on or
not on the network. The page tries again by itself every few seconds.

Every screen of the page, button by button, is described in :doc:`screens`. This guide is
in Meepearl too: the question mark at the top of the page opens it where you are.

Send a file
-----------

Press **Files** in the navigation. The page lists the files Meepearl holds, and
says **This folder is empty.** when there are none. To send a file, press
**Upload a file** and choose the file on your computer, or drop one or several
files on the list (**Drop files here to upload them**). The page shows the
progress of the upload.

Meepearl takes four kinds of file: ``.ctb``, ``.cbddlp``, ``.fdg`` and
``.photon``. A printer reads only one of them, though. In your slicer, choose
your printer's model: the slicer then makes the kind of file that printer
reads. Slice your model, and send the file it makes. For any other kind the
page says that it is not a file the printer can print. Some printers reached
over the network take other kinds: see :doc:`supported-printers`.

Once sent, the file is in the list, with its print time, its size and,
except on a phone, its date. A file the printer cannot print is marked **Not printable**.

Start a print
-------------

.. figure:: /_static/screens/print-question.en.webp
   :alt: The question before a print: the resin it takes, the temperature, when it would end, the resin in the vat, and the buttons Yes, print and Not yet
   :width: 300px

Get the printer ready as its manual says (the resin and the build plate
included). Press the file in the list. A window opens with the name of the
file, a preview of the print, and its figures: **Layers**, **Print time**,
**Height**, when it **Would end around** if started now and, where the file says
how much, the **Resin needed**. Press **Print**: the page asks whether the plate is empty, the vat filled and the lid closed. Press **Yes, print**. The
page says **Print started** and takes you back to the home page.

Follow the print
----------------

.. figure:: /_static/screens/home-printing.en.webp
   :alt: The home page during a print: 41 %, when it ends, how long is left, and the buttons Pause and Stop
   :width: 300px

The home page shows the state **Printing**, how far the print is over a progress bar, around
when it ends, how long is left and the name of the file being printed. **Details** opens on
the rest, such as the layer it is at. It updates itself every
5 seconds, on a phone as well as on a computer.

Pause and resume
----------------

Press **Pause**. The page says **Print paused** and the state becomes
**Paused**. The button then reads **Resume**: press it to go on, and the page
says **Print resumed**.

Stop a print
------------

Press **Stop**. The page asks **Stop this print?** and says how far
the print is: a print that was stopped cannot be resumed, it has to be started again
from the first layer. **Keep printing** goes on with it. **Stop the print**
stops it, and the page says **Print stopped**.

If something does not go as expected
------------------------------------

* The page says what went wrong in a few words, beside what you were doing.
  :doc:`errors` lists those messages, with what to do about each.
* For a printer that does not answer, a drive the printer does not see, or a
  print that stops, see :doc:`troubleshooting`.
* If the page does not open, check that Meepearl runs. In the ``ssh`` session:

  .. code-block:: console

     $ systemctl status mariner3d

  The text says ``active (running)`` when it runs. If it says ``inactive`` or
  ``failed``, the log tells why: ``journalctl -u mariner3d -e`` shows its last
  lines; press ``q`` to leave it. A browser that cannot reach the page while
  Meepearl runs is the case of :doc:`https`, in :ref:`The port of HTTPS must be
  reachable`.
* The password is lost: :doc:`password-and-settings` says how to choose
  another.

Next: :doc:`how-to`.
