How to print, and how to do the rest
====================================

This page is for anyone who has never printed with resin, and for anyone who wants to do
one thing and move on. The first part takes a model from the computer to the plate, step by
step. Each part after it is one task, in a few steps. Meepearl must be installed and you
must be able to sign in: if not, start with :doc:`requirements`, then
:doc:`first-visit-and-first-print`. :doc:`screens` describes every button.

.. contents:: On this page
   :local:
   :depth: 1

Print a model, from the slicer to the plate
-------------------------------------------

A resin printer lights a liquid resin through a screen, one thin layer at a time. The model
hangs upside down from a plate that goes up a little after each layer. A *slicer* is the
program that cuts your model into these layers: Lychee Slicer, ChiTuBox and others.

.. warning::

   Liquid resin irritates the skin and the eyes. Whenever you handle it, wear nitrile gloves
   and safety glasses, and air the room. The alcohol used to wash a model burns easily: keep
   it away from flames, sparks and heaters. Pour neither resin nor washing liquid down the
   sink: harden what is left in the sun, outdoors, in an open container away from any flame,
   then dispose of it according to your local rules.
   The resin maker's instructions come first.

1. Slice the model
~~~~~~~~~~~~~~~~~~

On your computer, open the model in the slicer and choose the exact
model of your printer: the file is made for its screen. Choose the resin, or type the
exposure times its maker gives. Tilt the model and add supports, which hold it to the
plate, then slice.

2. Send the file
~~~~~~~~~~~~~~~~

In Lychee Slicer, open the printer settings and press *Discover* next to *Ethernet/Wifi*:
Lychee finds Meepearl. You do this once. After that, *Send wirelessly to* sends the file.
:doc:`sdcp-clients` shows each step in pictures, for ChiTuBox too. From any other
slicer, save the file and send it from the page of Meepearl: **Files**, **Upload a file**.

3. Get the printer ready
~~~~~~~~~~~~~~~~~~~~~~~~

Check that the plate is clean, empty and screwed tight, and that the vat holds no hardened
piece and is filled, below its mark, with well-shaken resin. Close the lid. The first time,
level the plate as the printer's manual says.

4. Open Meepearl
~~~~~~~~~~~~~~~~

The file that has just arrived is on the home page, with the time its print would end and
the resin it needs.

.. figure:: /_static/screens/home-received.en.webp
   :alt: The home page with a file that was just received: the Meepearl rook, when it would end, the resin needed, and the button Print
   :width: 300px

5. Start the print
~~~~~~~~~~~~~~~~~~

Press **Print**. The page shows what it knows, and asks about what it cannot see: that the
last print was taken off, the vat is filled and the lid is closed. Go and look, then press
**Yes, print**.

.. figure:: /_static/screens/print-question.en.webp
   :alt: The question before a print: the resin it takes, the temperature, when it would end, the resin in the vat, and the buttons Yes, print and Not yet
   :width: 300px

6. Follow it from where you are
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The home page shows how far the print is and when it ends. You can close the page: the
print carries on without it.

.. figure:: /_static/screens/home-printing.en.webp
   :alt: The home page during a print: 41 %, when it ends, how long is left, and the buttons Pause and Stop
   :width: 300px

7. See that it is over
~~~~~~~~~~~~~~~~~~~~~~

When the print is over, the home page says **Print completed**.

.. figure:: /_static/screens/home-ended.en.webp
   :alt: The home page after a print: Print completed, its duration, its layers and the resin it used
   :width: 300px

8. Take the model off
~~~~~~~~~~~~~~~~~~~~~

Keep your gloves on. Let the model drip, unscrew the plate and lift the model
off with a scraper. Wash it as the resin maker says, let it dry, take the supports
off, then harden it under ultraviolet light. Close the lid: daylight hardens the resin left in
the vat.

9. Look at the vat before the next print
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If a piece is missing from the model, it is often stuck at the bottom of the vat, where the
next print would press it through the film and damage the screen. With your gloves and
glasses on, empty the vat through a filter, then loosen the piece gently with a plastic
scraper, without scratching the film.

Print something again
---------------------

1. On the home page, under **Print again**, press one of the last three prints. For an
   older one, press **See them all**, or open **History**, the line of the print, then
   **Print again**.
2. Answer the question, as for a first print.

.. figure:: /_static/screens/history.en.webp
   :alt: A line of the history opened: its duration, its layers, its resin and its cost
   :width: 300px

Check early that the print holds
--------------------------------

A print that comes off the plate does so in its first millimetres. Meepearl can pause once,
in the supports, for you to go and look.

1. In the question before the print, tick **Pause to check that it holds**. To have it ticked
   for every print: **Settings**, **Printer**.
2. When the page asks **Does the print hold on the plate?**, go and look under the plate.
3. If the supports are all there, press **Resume**. If not, press **Stop**: you save the resin
   and the hours that were left.

.. figure:: /_static/screens/home-check.en.webp
   :alt: The page asks whether the print holds on the plate, with the buttons Resume and Stop
   :width: 300px

This is for ``.ctb`` and ``.goo`` files, and Meepearl does not pause where it cannot be sure
that it is in the supports.

Have a print over when you want it
----------------------------------

Meepearl can work out when to start, so that the print is just finished when you get up or
come home.

1. Get the printer ready as for any print, at the last moment you can: resin that stands for
   hours settles.
2. In the question before the print, tick **Finish at a time I choose**, and give the time
   under **Finished around**. The page says when it would start.
3. Press **Set for later**, and leave the printer on.
4. Until it starts, the home page shows **Print set for later**. **Print now** starts it at
   once, **Give up** cancels it.

If something has changed in the meantime, such as a printer switched off or a file
replaced, the print does not start and the home page says why. See :ref:`help-finish-at`.

.. figure:: /_static/screens/print-finish-at.en.webp
   :alt: The question before a print, with Finish at a time I choose ticked, the time, and the button Set for later
   :width: 300px

Pause or stop a print
---------------------

* **Pause** acts at once, and **Resume** carries on. A pause can leave a line on the model:
  pause in the supports rather than in the model.
* **Stop** asks you to confirm. A stopped print cannot be resumed: it has to start again
  from the first layer.

.. figure:: /_static/screens/stop-question.en.webp
   :alt: The question before a print is stopped, with the buttons Stop the print and Keep printing
   :width: 300px

Print when the room is cold
---------------------------

Cold resin is thick, and prints fail. With a sensor and a plug that Home Assistant commands,
Meepearl can heat first and print once it is warm.

.. warning::

   Meepearl is not a safety device. Use a heater made to be left on unattended, with its own
   thermostat, and keep it away from resin and alcohol.

1. Once: link Home Assistant, as in `Be told on your phone`_. Then, in **Settings**,
   **Equipment**, name the sensor, the heater and the
   **Timer that limits the heater**, which switches it off if Meepearl stops. Tick
   **Wait for the right temperature before printing**, and press **Save and try**.
   :doc:`home-assistant` shows how to make the timer.
2. Then, when it is too cold, the question before a print has **Heat, then print**.
3. The home page shows the temperature while the print waits. If it is not warm enough in
   time, an hour at most, the print does not start and the page says why. **Give up** ends
   the wait.

.. figure:: /_static/screens/print-cold.en.webp
   :alt: The question when it is too cold: it says the temperature, and has the buttons Heat, then print, Print now and Not yet
   :width: 300px

.. figure:: /_static/screens/home-waiting.en.webp
   :alt: The home page while the print waits for the right temperature
   :width: 300px

Change the resin
----------------

1. Put gloves and glasses on. With the printer off or at rest, pour the resin back through a
   filter, and clean the vat.
2. Fill the vat with the other resin.
3. In **Settings**, **Resins**, choose it under **Resin in the vat**, or do so in the question
   before the next print. For one that is not in the list yet, give its name and its colour,
   then press **Add**.

Each print then keeps the name of its resin in the history.

.. figure:: /_static/screens/settings-resins.en.webp
   :alt: The tab Resins of the settings: the resin in the vat, and the list of the resins
   :width: 300px

Stir the resin
--------------

Resin that stands for hours settles: its pigment sinks to the bottom, and prints come out
uneven. The plate can stir it for you, going up and down in the vat. This is for a printer
reached by its cable. It has not been tried on a real printer yet: stay beside it, with
its switch within reach.

1. Check that there is nothing on the plate and nothing hard in the vat: it would be
   pressed through the film.
2. On the home page, press **Stir the resin**, and choose for how many minutes: 5 will
   usually do for a resin that stood for a night.
3. Answer the question with **Yes, stir**. The plate finds the bottom first, then goes up and
   down, vibrates each time it is low, and nears the film very slowly, down to 0.5 mm.
4. **Stop the plate** ends it before its time: the plate goes back up, then stops.

What has settled in the corners is not reached: stir that by hand, with a plastic scraper.

To have it done before each print, tick **Stir the resin first** in the question
before a print, or **Stir the resin before printing** in the settings, tab **Printer**, which can also
do it only when the resin has stood for so many hours. See
:ref:`help-stir-first`.

If the resin stood in the vat for weeks or months:

1. Loosen what sticks to the film by hand, with a soft plastic scraper: the plate does not get
   a crust off.
2. Pour the resin through a filter, and look at the film: a hard piece would be crushed
   against the screen. Pour it back into the vat.
3. Stir it for 10 minutes, look, and do it again as often as it takes, until the colour is
   the same everywhere. Once you are sure that nothing hard is left, you can choose
   **Down to the film, at your own risk**.

Better not to leave resin in the vat: pour it back into an opaque bottle when you will not
print for a few days.

.. figure:: /_static/screens/plate-stir.en.webp
   :alt: The question before the resin is stirred: for how many minutes, what to beware of, and the buttons Yes, stir and Not yet
   :width: 300px

Have a print drip sooner
------------------------

1. When a print is over, leave it on the plate, above the vat.
2. On the home page, press **Have it drip**, choose for how many minutes, then press
   **Yes, vibrate**. The plate vibrates where it is, for some seconds at a time, and the page
   says about how many times a second. The real number may be lower, if the printer moves
   more slowly than asked. If a heater is set up, it can be on meanwhile: leave the box ticked.
3. Let it drip a while longer, then take it off as usual.

This too is for a printer reached by its cable and has not been tried on a real printer
yet. A model that holds badly may fall into the vat, and vibrations may in time loosen the
screws of the plate: look at them now and then.

By calculation, the vibrations gain little, because a plate moves slowly, and they do not
throw resin about. Waiting does the most: after about ten minutes, little more comes off. Warmth
does the same sooner: at 30 °C a film of resin takes about a quarter less time to thin out
than at 25 °C. What stays between supports, in small details and in hollows does not come down
by itself: tilt the plate by hand over the vat, or wash it off.

Put the files in order
----------------------

1. Open **Files**. **Recent** and **Frequent** show what was printed; the field
   **Find a name** finds a file by its name.
2. Press a file to see its picture and its details.
3. The menu ``⋯`` of its window has **Rename or move** and **Delete**. A deleted file
   cannot be recovered.
4. The menu ``⋯`` of the page has **New folder**, and **Make room**: it lists the files
   already printed, for you to choose which ones to remove (see :ref:`help-make-room`).

.. figure:: /_static/screens/files.en.webp
   :alt: The page of the files: a folder and four files, each with its picture, its print time and its size
   :width: 300px

.. figure:: /_static/screens/file.en.webp
   :alt: The window of a file: its picture, its layers, its print time, its height and the button Print
   :width: 300px

Know that a file is whole
-------------------------

A transfer that stops part way, or a failing card, can leave a file that prints badly.
Meepearl checks each file when it arrives.

1. Send the file, from the slicer or from the page.
2. Open **Files** and press the file. Its window says what was found: the file is
   **Not printable** (it cannot be read), is for another printer, is too tall, takes more
   resin than the vat holds, is partly damaged, or has an empty layer.

3. If something is damaged, send the file again. For an empty layer, slice the model again
   and look at its supports.

Not all damage is found: a file with no remark may still be bad. Meepearl refuses
nothing: you decide. To be told on your phone, see `Be told on your phone`_. More in
:ref:`help-file`.

Look after the printer
----------------------

Meepearl counts what wears: the film of the vat, the screen and, where a fan is
set up, its filter.

1. In **Settings**, **Upkeep**, press **Set a reminder** under a part, type after how much
   use you want to be told, then press **Save**.
2. When the reminder comes, go and look. Press **Still good** to be told again later, or
   **I changed it** once you changed the part.

.. figure:: /_static/screens/settings-upkeep.en.webp
   :alt: The tab Upkeep of the settings: a gauge for the film of the vat and one for the screen
   :width: 300px

See the printer from another room
---------------------------------

1. Use a camera that gives a picture on the network, or a camera module for the Raspberry Pi:
   shut the Raspberry Pi down and unplug its power supply before you plug the module in.
   :doc:`cameras` shows both.
2. In **Settings**, **Equipment**, under **Cameras**, fill in its name and where it is, then
   press **Add this camera**.
3. Its picture is on the home page. For a video of each print, choose the
   **Camera of the timelapse** and press **Save the timelapse**. This needs a program that
   you install once: see :doc:`cameras`.

.. figure:: /_static/screens/settings-cameras.en.webp
   :alt: The part of the settings where a camera is added
   :width: 300px

Be told on your phone
---------------------

With Home Assistant and its application on your phone, Meepearl sends a message when a print
is over, stops by itself, waits for you, or when the printer no longer answers.

1. In Home Assistant, make a user for Meepearl alone, not an administrator, and an access
   token for that user.
2. In **Settings**, **Equipment**, fill in **Address of Home Assistant**,
   **Long-lived access token** and **Notification to use (optional)**.
3. Press **Save and try**: a trial message comes to your phone.

:doc:`home-assistant` says where to find each of these.

With an iPhone and no Home Assistant, the printer can be shown in Apple's Home instead, which
reports less: see :doc:`homekit`. For other programs, see :doc:`mqtt`.
To look at a print from an application of the phone, see :doc:`mobile-apps`.
To have a robot open the lid or take the plate off, see :doc:`robots`.

.. figure:: /_static/screens/settings-equipment.en.webp
   :alt: The tab Equipment of the settings, at the link to Home Assistant
   :width: 300px

Put the page on your phone's home screen
----------------------------------------

* On an iPhone, in Safari: the share button, then *Add to Home Screen*.
* On Android, in Chrome: the menu, then *Add to Home screen*.

The page then opens from its icon. In **Settings**, **Appearance**, choose its background, light
or dark, its colours, its typeface and its language; the browser of each device keeps its own.

.. figure:: /_static/screens/settings-appearance.en.webp
   :alt: The tab Appearance of the settings: the background and the colours
   :width: 300px

When something is wrong
-----------------------

The page shows a message
   Press **What to do?** beside it: the guide opens at the right place. The question mark
   at the top opens it at the screen you are on.

The printer does not answer
   Check that it is switched on, then its cable. **See the diagnostics** shows what Meepearl
   last heard from it.

It stopped answering during a print
   The page keeps how far the print had got. Go and look before you switch anything off:
   the printer may still be printing.

The print failed
   Meepearl cannot see that a model has come off the plate: only you can. Stop the print, put
   gloves and glasses on, empty the vat through a filter, and look at the supports, the
   first layers and the temperature.

.. figure:: /_static/screens/home-offline.en.webp
   :alt: The home page when the printer does not answer, with the button See the diagnostics
   :width: 300px

.. figure:: /_static/screens/home-silent.en.webp
   :alt: The home page when the printer stopped answering during a print: when it was last heard of, and how far it was
   :width: 300px

:doc:`troubleshooting` goes further.

Change the card, or start again after a mistake
------------------------------------------------

1. Now, while all is well: in **Settings**, **Computer**, under **Backup of the settings**,
   press **Save the settings**. Keep the file on your computer, in a safe place. Save it
   again after you change your settings.
2. Set up the new card, or the Raspberry Pi, as the first time, install
   Meepearl and choose a password.
3. With nothing printing, go to the same place, press **Put back a backup** and choose
   your file.
4. Type again what the page asks for. Set up again what is not in the file: the
   one-time code, the access keys, Apple's Home and what ``config.toml`` said.

The files to print and the timelapse videos are not in the file. What is in it,
and when it is refused: :ref:`Saving the settings and putting them back`.

Switch everything off
---------------------

1. Wait for the end of the print.
2. In **Settings**, **Computer**, press **Shut down**, and wait until the light of the
   Raspberry Pi no longer blinks.
3. Switch the printer off. If it powers the Raspberry Pi, that cuts it too: step 2 keeps the
   card from being damaged.

.. figure:: /_static/screens/settings-computer.en.webp
   :alt: The tab Computer of the settings, with the buttons Restart and Shut down
   :width: 300px

What was not tried on a real print yet
--------------------------------------

These parts have only been tried with simulated devices. Stay near the printer the first time
you use them:

* stirring the resin, from the home page or before a print;
* having a print drip by making the plate vibrate;
* the pause to check that the print holds;
* heating before a print;
* a print set to finish at a time you choose;
* a camera, the timelapse, and what the camera says of a printer that no longer answers;
* the light that follows a print;
* robots, MQTT, Matter, and Apple's Home with an iPhone;
* the printers reached over the network (see :doc:`supported-printers`);
* the shared folder (see :doc:`network-folder`).

Next: :doc:`screens`.
