A tour of the screens
=====================

This page goes through every screen of Meepearl's page: what it shows, what each button does,
what it asks before it acts, and what cannot be undone. The screens are described as a phone
shows them. Signing in is covered in :doc:`first-visit-and-first-print`, the password, the
one-time code and the access keys in :doc:`password-and-settings`, and the messages shown when
something goes wrong in :doc:`errors`.

The navigation bar
------------------

.. figure:: /_static/screens/home-computer.en.webp
   :alt: The home page during a print, on a computer: the menu at the top, the progress at the left, the layer under way at the right

At the top of every page are the name of the printer, or its model if it has no name, and a
word that says what it is doing: **Ready**, **Printing**, **Paused**, **Waiting** (for its
time, for the right temperature, or for the file to be sent), **Moving** (its plate, to stir
the resin or have it drip), **Robot at work**, **Offline**, or, for 12 hours after a print,
**Completed** or **Stopped**. The menu has four links: **Home**, **Files**, **History** and
**Settings**. On a phone or a tablet it stays at the bottom of the screen; on a computer it is
in the bar at the top. The page you are on is highlighted.

The help
~~~~~~~~

.. figure:: /_static/screens/help.en.webp
   :alt: The guide, open over the page
   :width: 300px

The question mark at the top right, **Help on this screen**, opens this guide over the page:
first the part about the screen you are on, then **The whole guide**. **Search the help** finds
the passages that contain all the words you type. **Close** takes you back to the page as you
left it; so does the browser's back button, one step at a time.

Beside an error message, **What to do?** opens the guide at the entry for that message. The
guide is part of Meepearl: it works without the Internet, is in the language of the page, and
matches the version you have.

.. _help-home:

The home page
-------------

.. figure:: /_static/screens/home-ready.en.webp
   :alt: The home page at rest: Ready to print, the button Choose a file, and the switches of the equipment
   :width: 300px

It shows what matters at the moment: a file that has just arrived, a print under way, or how
the last one went. The page refreshes every 5 seconds. Until the first answer it says
**Connecting to the printer…**.

* A file has just arrived and the printer is idle: its picture, when it arrived, the time it
  **Would end around** if started now and the **Resin needed**. **Print** starts it, after one
  question (see `Before a print starts`_); **Details** opens the window of the file (see `One
  file`_), and **Choose another file** the list of files. The file offered is the newest one in
  the top folder that has not been printed since it arrived. It is offered for a day, or longer
  if it arrived after the last print began. No file is offered if no print history is kept (see
  :doc:`configuration`).
* A print ended less than 12 hours ago: its picture, **Print completed**, **Print stopped** or
  **Print over: how it went is not known**, and the time it ended. **Print again** asks the
  same question. Below are its duration, its layers, and the resin it used if the file says how
  much, with its cost if a price is set (see :doc:`configuration`). If a file has arrived as
  well, the more recent of the two comes first. **Have it drip** vibrates the plate so that the
  resin drips off sooner (see `Moving the plate`_).
* Nothing new: the page says **Ready to print**, with **Choose a file**. Below, **Last
  print** tells how the last one went, **Completed** or **Stopped**, and when it ended.
* **Printing**: the progress in large figures above a progress bar, with the object beside it,
  lit up to about the height reached. Under the bar, **Ends around 10:50 AM**, then the time
  left and the name of the file. **Details** shows the rest: the current layer, how long the
  print has been running, and whether the end time comes from the pace so far, from how long
  your past prints took, or from the slicer's estimate (see `How long a print takes`_). If the
  printer does not report its progress, there is no figure, and the page says so.

  Two buttons: **Pause** and **Stop**. **Pause** acts at once, without asking; the page says
  **Print paused**.

  Below them, or beside them on a computer, the print in pictures: what each of your cameras
  sees (see :doc:`cameras`), and the **Layer** being printed, as the printer's screen lights it
  (``.ctb`` and ``.goo`` files only). One picture is large, with all of them in small below it: press one to
  enlarge it; the browser remembers your choice. A layer that is too complex is not drawn, and
  the page says that it cannot be shown.
* **Paused**: the same without the end time, and **Resume** in place of **Pause**. The page
  says **Print resumed**.
* If the print is due to pause for a check that it holds on the plate (see `Checking that a
  print holds`_), a line under the figures says where that stands.
* **The camera sees nothing growing under the plate**: when that was noticed, and a link, **See
  the pictures**, to what your cameras see now. The print goes on: go and see it. **Seen** puts
  this away; the next print does too. Off until you choose a camera for it, blind to the first
  45 mm of a print, and not tried on a real one yet: see :ref:`help-not-growing`.
* **The power supply of Meepearl's computer weakened during this print**, or, once it is
  over, during the last one: when, how many times, and what to do. **Understood** puts it away
  for that print; the next print does too. The print is neither paused nor stopped. See :ref:`help-under-voltage`.
* **Offline**: the page says **Printer not answering**. Check that the printer is switched on,
  and connected by its cable or the network. **See the diagnostics** shows what Meepearl last
  heard from it.
* **Last heard from at 10:32 AM**: the printer, or Meepearl, stopped answering during a print.
  **The print may be going on.** The page keeps what it last knew: the progress, the layer, and
  roughly when the print was due to end. There is nothing to press until it answers again. If
  the printer stays silent, this is shown for 12 hours. With a camera, a line says whether
  something is still moving (see :doc:`cameras`).

Meepearl follows a print to its end even with this page closed. A print stopped from this page
or from a slicer is shown as **Stopped**; one stopped on the printer's own screen within its
last few layers is shown as **Completed**. If Meepearl cannot tell how the print ended, because
it was off, because the printer was not answering at that moment, or because it cannot read the
file, it says so and shows the file alone.

**Print again** is there once a file has been printed, as long as no print is waiting. It shows
the last three files printed that are still there, each with a picture of what it prints and
how many times it was printed. Press one to print it again, after the same question. **See them
all** lists them on the page of files.

The small pictures of an object, here, in the files and in the history, are drawn in the
colour of the buttons, in lines like the layers of a print. The window of a file shows the
picture as the slicer made it: that is where to check what will be printed.

Until the model of the printer is chosen, and while nothing is printing, the page asks **Which
printer is this?** Choose it and press **Use this model**, add it if it is not in the list, or
press **Later**: the question is not asked again. The settings have the same list (see
`Settings: Printer`_).

Whatever the printer is doing, a part headed **Equipment** has a switch for the heater, one for
the fan and one for the light, once you have named them in the settings. During a print it
folds into a single line, which opens when pressed. Each switch shows the state Home Assistant
reports, **On**, **Off** or **Not known**, and when it is due to go off. When the state is not
known, there are two buttons instead, **Switch on** and **Switch off**. The page may ask first:
**Switch the heater on?** from the Internet, **Switch the fan off?** while a print is under way
or the heater is on. See :doc:`home-assistant`.

Between prints, a part headed **Cameras** shows what your cameras see, once you have added one
(see :doc:`cameras`).

If Meepearl itself does not answer and no print was under way, the page says **Meepearl cannot
be reached** and keeps trying by itself. The word for the printer's state is not shown then.

.. _help-plate:

Moving the plate
----------------

For a printer reached by its cable, and only from the local network, the home page has two
buttons that move the plate outside a print. Neither has been tried on a real printer yet: stay
beside it, with its power switch within reach.

* **Stir the resin**, when nothing prints. The plate first goes down to find the bottom of the
  vat, then goes up and down between 3 and 15 mm above the film. Each time it is low, it
  vibrates a little, then goes on down to 0.5 mm, more and more slowly, to push what has
  settled there to the sides. It comes back up just as slowly.
* **Have it drip**, once a print has ended. The plate goes down 2 mm and back, then vibrates
  just below where it stands for a few seconds, from 0.5 mm wide at 5 times a second to 0.17 mm
  at 15 times a second, and back. It rests for 20 seconds, then starts again. It does not go
  down to the vat, and does nothing if it is lower than 40 mm: do it by hand then.

Each button asks for how long, from 1 to 30 minutes, and has you confirm what Meepearl cannot
see: that nothing is on the plate or in the vat, or that the print holds firmly. It also lists
what to watch out for, until you tick **Do not tell me this again**; the question itself is
always asked, and each browser keeps its own choice.

To stir the resin, **How low** has two choices:

* **Without touching the film while it stirs**, the default. The film is still touched once, at
  the start, so that the plate can find where it is.
* **Down to the film, at your own risk**. The plate presses on the film up to three times,
  slowly, then stays 0.5 mm above it. Something hard in the vat, even small, can pierce the
  film and break the screen. So the button does nothing until you tick **I filtered the resin
  and went over the film with a plastic scraper: nothing hard is left**. This is asked each
  time.

This choice is not offered if ``stir_down_to_mm`` keeps the plate higher up (see
:doc:`configuration`).

While the plate moves, the page says until when, and no print can be started from Meepearl. No
end time is given while the plate is still looking for the bottom of the vat, before it stirs.
**Stop the plate** sends it back up, then stops it. If it stops early, the page says why: a
print began on the printer's own screen, the printer no longer reported where its plate was
(switched off and on again, for example), the plate was not where it had been sent, it was too
low to vibrate, it was already moving, or the printer could not be seen to move as slowly as
asked, which it must near the film. In that last case, have the resin stirred from higher up,
with ``stir_down_to_mm = 3`` (see :doc:`configuration`).

Meepearl never moves the plate on its own, before or after a print, unless you ask for the
resin to be stirred before a print (see `Stirring the resin before a print`_).

.. _help-robot:

Asking a robot for something
----------------------------

If a robot is set up, the home page has a button for it while the printer is idle. While the
robot works, the page says so and no print starts. If the page asks you to go and look, press
**I have seen to it** once nothing is in the way of the printer. See :doc:`robots`.

.. _help-before-print:

Before a print starts
~~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/print-question.en.webp
   :alt: The question before a print: the resin it takes, the temperature, when it would end, the resin in the vat, and the buttons Yes, print and Not yet
   :width: 300px

Before the page starts a print, from here or from the files, it asks one question. With it
comes what Meepearl knows about the print: whether the file was made for your printer or for
another one; the resin it needs, and whether a full vat is enough if the capacity of the vat is
known; the temperature, if a sensor is named; and when it would end. What is not known is left
out.

If resins have been added (see `Settings: Resins`_), the menu **Resin in the vat** shows the
one last chosen: change it only if the vat has been filled with another. If the file was last
printed with a different resin, the page says **Last printed with Aqua.**

The box **Pause to check that it holds** applies to this print only: it starts out as the
settings say, and changing it here changes nothing for the next print. See `Checking that a
print holds`_.

The box **Stir the resin first** also applies to this print only: see `Stirring the resin
before a print`_.

Then comes what Meepearl cannot see: **Is the plate empty, the vat filled, and the lid
closed?** or, if it knows what was printed last, **Is the last print (dragon.ctb) taken off the
plate, the vat filled, and the lid closed?** **Yes, print** starts the print, **Not yet**
starts nothing.

If prints are set to wait for the right temperature (see :doc:`home-assistant`) and it is too
cold, the buttons are **Heat, then print** and **Print now** instead. The home page then shows
**Waiting for the right temperature**, with the temperature, until when the print will wait,
**Give up** and **Print now**. If the print is not started in the end, the home page says why
until you press **Understood**.

If another print is waiting to start, the question warns that printing this one gives it up.

Once the print starts, the page says **Print started**. If a print is already under way, or the
printer does not answer, the question says so and starts nothing. If the printer cannot start
for another reason, the question stays open and the page says why.

A printer that Meepearl sends the file to over the network must receive it first: the page says
**Sending the file to the printer** instead, and the home page shows how much has been sent.
The print starts once the whole file has arrived. **Give up** stops the transfer, and the print
is not started.

.. _help-stir-first:

Stirring the resin before a print
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For a printer reached by its cable, and only from the local network, the question before a
print has the box **Stir the resin first**, with a number of minutes. It is ticked if the
settings say so (see `Settings: Prints`_), and what you change here applies to this print only.
Where Meepearl can tell, the question also says how long the resin has stood.

* The plate stirs the resin, touching the film only once at the start, then the print starts by
  itself. The home page says **The resin is being stirred** and what is printed next. The end
  time shown in the question includes the stirring.
* If the print waits for the right temperature, the resin is stirred once it is warm enough,
  just before the print starts: warm resin mixes better. If it has become too cold again by
  then, the print waits once more. A print set to finish at a given time starts that much
  sooner.
* **Stop the plate** also gives up the print.
* If the resin is not stirred to the end, whatever the reason, the print does not start, and
  the home page says so.
* The resin is never stirred for a print started from the printer's own screen, from a slicer
  or from the Internet: from there, a print that waits for the resin to be stirred can only be
  given up.

If the settings say **Only when the resin has stood for long enough**, the box is ticked once
that many hours have gone by since the last print, however it ended, or since the plate last
stirred the resin to the end. Meepearl does not know what you do by hand, such as stirring,
pouring in another resin or changing the vat. The time is counted when the question is asked:
for a print set for much later, tick the box yourself.

The box is ticked as well where Meepearl cannot tell: nothing printed nor stirred yet, no print
history kept (see :doc:`configuration`), or a clock that may be wrong. A Raspberry Pi without a
battery for its clock loses the time when its power goes; until it has set it again from the
Internet, the box is ticked before each print. Only ``systemd-timesyncd``, which Raspberry Pi OS
uses, tells Meepearl that the clock was set: with another time service, the box is always ticked.

What you confirm before a print holds for the stirring too: the plate is empty, and nothing
hard is in the vat. This has not been tried on a real printer yet: run it once from the home
page first, staying beside the printer.

.. _help-finish-at:

Finishing at a time you choose
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/print-finish-at.en.webp
   :alt: The question before a print, with Finish at a time I choose ticked, the time, and the button Set for later
   :width: 300px

To have a print finish just as you get up or come home, tick **Finish at a time I choose** in
the question before a print, and give the time under **Finished around**. The page works out when
to start, and says so: **Starts around 11:20 AM, if the printer is ready.** Press **Set for
later**: the page says **The print is set for later**.

Until then, leave the printer on, the plate empty and the vat filled. The home page shows
**Print set for later**, **It starts around 11:20 AM, if the printer is ready.**, **Give up**
and **Print now**. Resin that has stood for hours settles: tick **Stir the resin first**, or
stir it as late as you can. With the box ticked, the page says roughly when the resin will be
stirred, a little before the print starts.

* The start can be at most 24 hours away, and only one print can be set at a time.
* If prints wait for the right temperature (see :doc:`home-assistant`), the heater comes on up
  to half an hour before the start if it is too cold, and the print starts once it is warm
  enough: a little later than planned, if need be.
* A pause to check that the print holds would keep it from finishing on time: the box is
  unticked when you choose a time. You can tick it again; the page then says so.
* If anything has changed by then, the print is not started, and the home page says why: the
  printer was off or busy, the file was replaced, Meepearl was restarted. There is no second
  attempt.
* This is offered only from the local network, and only for a file that says how long its print
  takes.

.. _help-how-long:

How long a print takes
~~~~~~~~~~~~~~~~~~~~~~

The time a slicer gives is often off by the same proportion, print after print: the slicer does
not know how fast this printer really moves. Once Meepearl has seen a few prints through to the
end, it corrects the time by what they really took: three prints are enough, and it goes by the
last ten. For a file already printed, its own prints are used, and one is enough. The window of
a file then shows the corrected time, with the slicer's beside it. Prints that were stopped or
paused, and those shorter than five minutes, are left out. There is nothing to set.

During a print, a few layers after the first ones, the end time is worked out from the pace of
that print itself.

.. _help-stop:

Stopping the print
~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/stop-question.en.webp
   :alt: The question before a print is stopped, with the buttons Stop the print and Keep printing
   :width: 300px

**Stop** asks first: **Stop this print?**, with the name of the file and its progress. **Keep
printing** lets it go on. **Stop the print** stops it, and the page says **Print stopped**.
This cannot be undone: a stopped print can only be started again from the first layer.

.. _help-files:

The files
---------

.. figure:: /_static/screens/files.en.webp
   :alt: The page of the files: a folder and four files, each with its picture, its print time and its size
   :width: 300px

.. figure:: /_static/screens/files-menu.en.webp
   :alt: The menu of the page of the files, open: Calibration, New folder, Make room and Show hidden files
   :width: 300px

The page is headed **Files**; inside a folder, the name of the folder is under the title.
Beside the title are **Upload a file** and the menu ``⋯`` (**More actions**), which holds what
is needed less often. Below, three buttons choose which files are listed; the one in use is
coloured:

* **All**: the folders and their files, as described below.
* **Recent**: the files already printed that are still there, whatever their folder, the last
  one printed first, with their pictures.
* **Frequent**: among those, the files printed more than once, the most often printed first.

Meepearl counts the prints of a file by its name and its folder, and keeps counting when the
file is sliced again under the same name. It remembers the last 500 files printed, for longer
than the history does. No file is counted if ``[sdcp] history_enabled`` is ``false``.

The field **Find a name** keeps only the names that contain what you type, ignoring capitals
and accents, in the folder you are in or among the files already printed. If nothing matches,
the page says **No name here has that in it.**

Under **All**, the menu **Sort by** has six choices: **Newest first** (the default), **Oldest
first**, **Name, A to Z**, **Name, Z to A**, **Largest first** and **Smallest first**. In the
menu ``⋯``, the box **Show hidden files** is ticked by default, so the files whose names start
with a dot are listed; untick it to hide them. If you hide them and only hidden files are
there, the page says **Only hidden files are here. Show them to see them.** The browser
remembers both choices. The files that macOS leaves for itself (``.DS_Store``,
``._model.ctb``) are never listed.

Folders come first, then files. A folder shows its name and its date; press it to open it, and
press the first row, marked ``..``, to go up one level. A file shows a picture of what it
prints (a grey shape if there is none yet: pictures are not made during a print), its name, its
print time, its size and its date; the date is left out on a phone. **Not printable** marks a
file the printer cannot print. An empty folder says **This folder is empty.** While the list
loads, the page says **Loading files…**. If the list cannot be read, the page says **The files
could not be listed**, with the button **Try again**.

**New folder**, in the menu ``⋯``, opens a window with the field **Folder name** and the
buttons **Create** (**Creating…** while it works) and **Cancel**. The page then says **Folder
created**.

Inside a folder, **Rename or move this folder**, in the menu ``⋯``, renames the folder or moves
it into another one, with everything in it. It opens the window described under `One file`_.
Under the folder you are in, the page says how much room is left on the drive, such as **2 GB
free**.

**Upload a file** opens the file picker of your device: you can pick several files. You can
also drop files on the list; while they are over it, the list says **Drop files here to upload
them**. The files go to the folder you are in, one after another. A bar at the top of every
page shows the one being sent, with the button **Cancel the upload** and a line such as **1
more file waiting**. When a file has arrived, the page says **benchy.ctb uploaded**; if you
cancelled the upload, **Upload cancelled**. **Upload a file** does nothing while a file is
being sent. Closing or reloading the page drops the file being sent and those waiting. A
browser usually asks first; on a phone it may not.

A file with the same name as one already there replaces it without asking, and the old one is
gone for good. A file being printed is not replaced: the page says why. If the printer does not
answer, the page cannot tell whether it is printing that file, and asks first (**Printer not
answering**): **Replace anyway** goes ahead, **Cancel** keeps the file in place. Go ahead only
if the printer is switched off: if it is printing the file, the print is ruined. A printer that
Meepearl sends the file to prints from its own memory: the page does not ask.

.. _help-make-room:

Making room
~~~~~~~~~~~

When less than a tenth of the drive is free, or less than 1 GB on a drive larger than 10 GB,
the page says **Little room is left on the drive.**, with the button **Make room**. The same
entry is in the menu ``⋯`` at any time, under **All**.

The window lists the files printed to their end at least once, the one printed longest ago
first, each with its size, the date of its last print and how many times it was printed. If
room is short, those printed longest ago are ticked already, until enough would be free;
otherwise none is. Tick and untick as you like: the window says what that frees. **Remove 3
files** removes those that are ticked, without another question. A file that is removed cannot
be recovered; its prints stay in the history. **Stop**, while they are being removed, keeps
those that are left.

Meepearl never removes a file by itself. These are left out of the list: a file sliced or sent
again since it was printed to its end, the file the printer prints or has selected, the one
that waits to be printed, one that is still being copied, and links. Meepearl knows only the
prints it counted (see above); delete the others by hand. A file printed before this list
existed is in it once it has been printed again.

If a file cannot be removed, the window says which one and why. If the printer does not answer,
the page asks first, once for all the files that are left: **Delete anyway** goes ahead, only
if the printer is off.

.. _help-test-pieces:

Calibration
-----------

.. figure:: /_static/screens/test-pieces.en.webp
   :alt: The page Calibration: the rook, with the buttons Add to my files and Download the 3D file, and how to slice it for your own resin
   :width: 300px

**Calibration**, beside **Upload a file** or, on a phone, in the menu ``⋯`` under **All**,
opens a page of test pieces: objects designed to show whether a resin is correctly exposed.
Print one with a resin you have not used before, or when prints fail.

**The Meepearl rook** comes with Meepearl: a chess piece with openings, thin parts and a
staircase inside. It is adapted from the rook that Brad Hill designed for his LittleRP printer
(2014), then for Make: magazine (2015), with our name in place of theirs and a pearl on top,
and keeps the same licence, CC BY-SA.

For some printers, it comes already sliced, in layers of 0.05 mm, with times published for a
standard resin: the Mars, Mars 2, Mars 2 Pro, Mars 3, Saturn and Saturn S of ELEGOO, the Sonic
Mighty 4K and Sonic Mini 4K of Phrozen, and the Proxima 6 of Voxelab. Once your printer is
chosen in the settings:

#. Press **Add to my files**. The page says which printer the file is for, and its times.
#. Print it from the files, like any other. If your resin needs other times, or the rook comes
   out wrong, slice the 3D file with the times of that resin instead, as described below.

The button is not shown for a printer that Meepearl only watches, or reaches in a way that
takes other files (see :doc:`supported-printers`).

The authors of Meepearl have not printed these files yet: only their layers and settings were
checked. Stay near the printer for the first layers. **Already sliced, by printer** lists them
all, to download; each suits its own printer only. The other printers have none, because no
published times for a standard resin were found for them.

**For your own resin**:

#. Press **Download the 3D file**.
#. Slice it in your slicer, with the settings of your printer and of this resin. Meepearl does
   not slice, and a file sliced for another resin says little about yours.
#. Send the sliced file to Meepearl, then print it like any other.

**To set the exposure** lists other test pieces, which tell you more, from the quickest to the
most thorough, each with what it checks. Meepearl has no copy of them: each name opens its
author's site, which has the file and explains how to read the result. One way to go about it:

#. Find the rough exposure with a piece that is read by eye, such as Validation Matrix or Cones
   of Calibration.
#. Then refine it with a piece that is measured, such as Boxes of Calibration.
#. Change one setting at a time, keeping the resin at the same temperature: J3D-Tech advises
   between 20 and 26 °C.

.. _help-file:

One file
--------

.. figure:: /_static/screens/file.en.webp
   :alt: The window of a file: its picture, its layers, its print time, its height and the button Print
   :width: 300px

Press a file in the list: a window opens with its name. For a file the printer can print, it
shows a preview of the print and its figures: **Layers**, **Print time**, **Height**, the time
it **Would end around** if started now and, if the file says how much, the **Resin needed**,
with the **Resin cost** if a price is set (see :doc:`configuration`). At the bottom are the
menu ``⋯``, with **Rename or move** and **Delete**, and, for a printable file, **Print**. They
stay in view however long the window is.

For a file already printed, a line says how its prints went and when the last one ended, and,
if the file has been replaced since, **The file was changed since: it may not print the same.**

**Rename or move** opens a window with the field **Name**, the menu **Folder** (**Top folder**
for none) and the buttons **Save** and **Cancel**. The ending of the name, such as ``.ctb``,
says what the file is and cannot be changed. The page then says **Saved as /busts/dragon.ctb**.
The history and the print counts follow the file. Nothing is ever replaced: if the name is
already taken there, the window says so. A file being printed keeps its name and its place
until the print is over, and so does a folder this page is uploading into. If a folder is moved
while another device is uploading into it, that upload is refused and has to be sent again. If
the printer does not answer, the page asks first (**Printer not answering**), as when a file is
replaced (see `The files`_): **Save anyway** goes ahead, to be pressed only if the printer is
off. For a printer that Meepearl sends the file to, the page does not ask.

**Print** asks the question described in `Before a print starts`_, then takes you to the
home page.

If the file was sliced for a printer with a different screen, the window says **This file seems
to be for another printer**, with what differs, and in the question that follows, the button
that starts the print reads **Print anyway**. There is nothing to set for this: Meepearl learns
the screen of your printer from the prints completed on it. Before the first one it gives no
warning, unless the model of the printer is chosen (see `Settings: Printer`_) or
``[sdcp] resolution`` or ``xyz_size`` is set. If you move Meepearl to a printer with a
different screen, it may warn wrongly until a first print completes there: start the print
anyway. The warning appears in this window and in the question before a print, not for a print
started from a slicer or on the printer's own screen.

If the chosen model says how much resin its vat holds and the print needs more, the window says
so: the vat will need topping up along the way. The print can be started as usual.

.. _help-file-check:

A file is also checked when it arrives, from the page, from a slicer or through the
:doc:`shared folder <network-folder>`. The window says if it is taller than the printer can
print, provided the size of the printer is known. Then, while nothing is printing, Meepearl
reads the file itself: it looks for a part that was never written, a damaged layer and an
empty layer between two others. It reads 16 layers in full, spread from the first to the last,
and every layer that takes up next to no room. In an ``.sl1`` file, the parts are checked for
damage, but empty layers are not looked for. In a ``.goo`` file, every layer is read and
checked for damage. In a ``.cbddlp``, ``.fdg`` or ``.photon`` file, and in an encrypted
``.ctb`` whose layers cannot be read, only parts never written are looked for. Not all damage
is found: a file with no warning may still be bad. Nothing is refused: you decide. What was
found is not kept when Meepearl stops: it reads the file again when you open it. With Home
Assistant, a message can tell you that a file needs a look: see :doc:`home-assistant`.

**Delete** asks first: **Delete this file?** The file is deleted for good. **Delete the file**
does it, and the page says **benchy.ctb deleted**; **Cancel** keeps the file. A file being
printed cannot be deleted. If the printer does not answer, the page asks again (**Printer not
answering**) and **Delete anyway** goes ahead: as above, only if the printer is off.

.. _help-holds:

Checking that a print holds
---------------------------

.. figure:: /_static/screens/home-check.en.webp
   :alt: The page asks whether the print holds on the plate, with the buttons Resume and Stop
   :width: 300px

A print that comes off the plate usually does so in its first millimetres, and the printer
carries on to the end for nothing. Meepearl can pause the print once, early on, so that you can
go and look. This is off by default: switch it on for every print in the settings, or for one
print in the question before it.

* Where: a few layers into the supports, because a pause can leave a line on the part. Meepearl
  recognises supports by the shape of the layers in the file: a raft, then many small sections
  that keep their size and carry something.
* When it does not pause: when it is not sure. A model printed flat on the plate, or whose
  large surfaces rise along with the supports, gets no pause, and the home page says so within
  a few minutes of the start. Small parts printed flat, 3 mm across or less, cannot always be
  told from supports: pins on a plate that a larger part then covers, or pegs beside a model on
  supports. Leave the box unticked for those.
* What you do: the home page asks **Does the print hold on the plate?** Go
  and look. If the supports hold everywhere, press **Resume**. If some are
  missing or have come off, press **Stop**. The print stays paused
  until you decide, and Meepearl does not pause it again.

This applies to prints started through Meepearl: from this page or, with the setting on, from
a slicer. A print started on the printer's own screen is not paused, nor is a file other than
``.ctb`` or ``.goo``. Nothing is paused either if Meepearl restarts in the meantime, if the
printer stops answering for half a minute or more before the pause, or if ``[follow] enabled``
is ``false``.

.. _help-history:

The history
-----------

.. figure:: /_static/screens/history.en.webp
   :alt: A line of the history opened: its duration, its layers, its resin and its cost
   :width: 300px

The page is headed **Print history**. It lists the prints that have ended, newest first,
wherever they were started from. There is nothing to fill in: Meepearl records each one by
itself. The print under way is on the home page.

* Each print is a line, with a picture of what it printed as long as its file is still there;
  for a stopped print, the picture is lit up to about where it stopped. Beside it are the name
  of its file, **Completed**, **Stopped** or **Outcome unknown** as on the home page, the day
  it ended, its duration and its cost.
* Press a line to open it: the day and time the print started, its layers, and the volume, the
  weight and the cost of the resin it used. **Print again** starts the same file, after the
  question asked before every print.
* The resin is an estimate: what the slicer wrote in the file, or, for a stopped print, that
  amount in proportion to the layers reached. It is recorded during the print and stays when
  the file is deleted. If the file does not say, or for a print older than this page, it is
  left out.
* The lowest and the highest temperature during the print, if Home Assistant has a sensor for
  it (see :doc:`home-assistant`).
* **See the video**, if a timelapse was made of the print (see :doc:`cameras`).
* **The file is no longer there.**, if it has been deleted or renamed since.
* **Totals**, at the top, adds up what is known about the prints listed, and says for how many
  the resin is not known.
* The costs, those of older prints included, are worked out from the price set
  now (see :doc:`configuration`): change the price and they all change.

The latest 50 prints are kept; older ones are dropped automatically, from the totals too.
``[sdcp] history_limit`` changes that number. If ``[sdcp] history_enabled`` is ``false``, the
page says **No history is kept**.

The Settings page
-----------------

The page is headed **Settings** and has eight tabs: **Upkeep**, **Printer**, **Equipment**,
**Resins**, **Files**, **Access**, **Appearance** and **Computer**. On a phone or a tablet they
are in a row under the title, which scrolls sideways; on a computer, in a column on the left. A
dot on **Upkeep** means that something there needs a look.

A change is saved when you press its button or tick its box, and the page says so. What you
typed in a tab without saving it is still there when you come back to that tab, as long as you
stay in the settings.

.. _help-settings-upkeep:

Settings: Upkeep
~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-upkeep.en.webp
   :alt: The tab Upkeep of the settings: a gauge for the film of the vat and one for the screen
   :width: 300px

.. figure:: /_static/screens/home-upkeep.en.webp
   :alt: The home page when a reminder of the upkeep has come
   :width: 300px

Meepearl counts here what wears out, with nothing for you to do.

- **Film of the vat**: the layers printed, including those of failed or stopped prints, since
  every layer pulls on the film; and the hours of printing.
- **Screen**: how long it has been lit, which is what wears it: the exposure of every layer
  printed, the first ones included, not the length of the prints.
- **Fan and charcoal filter**: how long the fan has run, if one is set up in Home Assistant or
  the printer has its own (see :doc:`home-assistant`). When Home Assistant has not answered for
  some hours, the page also says up to when the count goes.

Each counter says since when it counts: earlier use is not known. Meepearl starts from the
prints in its history.

To get a reminder, press **Set a reminder**, type the count at which it should come, and press
**Save**. Choose the number from what the maker of the part says. As a guide for the film,
Anycubic gives for its own films `about ten thousand layers for FEP and thirty thousand for
nFEP and ACF
<https://wiki.anycubic.com/en/resin-3d-printer/common/the-fep-film-is-damaged-or-the-end-of-expected-usage-life>`_.
A gauge then shows how far the count is, and the page says at what count the reminder comes.
Once it is reached, the home page says so, with **See the upkeep**, which leads here, and the
window of a file warns if the film will reach it during that print. It is only a prompt to go
and look: a count cannot tell what is worn, and no print is held back. Leave the field empty
for no reminder. **Change the reminder** opens the same field again.

When the reminder comes, here and on the home page, there are two buttons. Press **Still good**
if you looked and nothing needs changing: the reminder comes back a little later, after another
tenth of the number you chose. Press **I changed it** once you have changed the part: its count
starts again from zero. **Take that back** undoes it. **I changed it** is also here the rest of
the time. The filter gets its button once a reminder is saved for it: until then, Meepearl does
not know that there is a filter.

A program can read all this at ``GET /api/upkeep``, and send one change at a time to
``POST /api/upkeep/film``, ``screen`` or ``filter``: ``{"changed": true}``, ``{"good": true}``,
``{"undo": true}`` or ``{"limit": 30000}``, in layers for the film and in hours for the others,
``null`` for no reminder.

.. _help-settings-printer:

Settings: Printer
~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-printer.en.webp
   :alt: The tab Printer of the settings: its name and its model
   :width: 300px

The field **Name shown for the printer** (64 characters at most) and the button **Save the
name**. The name is shown at the top of every page. If it is left empty, the name in the
configuration file is used.

Below, **Model of the printer**: pick yours in the list, check its figures and press **Use this
model**. Slicers then show the right brand, model, screen and build volume, and a file made for
another printer is flagged from the very first print (see `One file`_). A chosen model takes
precedence over what ``[sdcp]`` says in the configuration file; **Not chosen** goes back to it.

The list is sorted by brand, then by model. If yours is not in it, **Add a model** asks for its
brand, its name, the pixels of its screen, its build volume and, if you know it, how much its
vat holds; **Add and use** does both. A field whose value cannot be accepted says so, and the
other fields keep what you typed. **Import a profile** reads the same from a file, and shows
what it contains before anything is changed. What you add is marked "(added by you)", and
updating Meepearl leaves it alone.

**Change this model** corrects a model, even one that comes with Meepearl: your version is then
offered in its place. This is how to enter how much the vat holds, so that the page can say
when a print needs more. Of the profiles that come with Meepearl, only the Saturn S's has it:
500 ml, measured by an owner on a Saturn and not published by ELEGOO. **Remove this model**
removes what you added; a model that comes with Meepearl then goes back to what it was.
**Export this profile** saves the one in use, to pass it on. The format of such a file is
described in :ref:`Printer profiles`.

At the end, **How Meepearl reaches the printer**: by its cable, or over the network for a
printer that allows it (see :ref:`Printers reached over the network`). Enter the **Address of
the printer**, and the **Password of the printer** if it has one; **Save and try** then says at
once whether the printer answers. This part is shown only on the local network.

.. _help-settings-prints:

Settings: Prints
~~~~~~~~~~~~~~~~

In the tab **Printer**. A first box, **Pause to check that the print holds on the plate**,
unticked by default: see `Checking that a print holds`_.

For a printer reached by its cable, a second box, **Stir the resin before printing**, with a
number of minutes, also unticked by default. Once it is ticked, **When** has two choices:

* **Before each print**, the default;
* **Only when the resin has stood for long enough**, with a number of hours, 12 to begin with.

See `Stirring the resin before a print`_.

.. _help-settings-home-assistant:

Settings: Home Assistant
~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-equipment.en.webp
   :alt: The tab Equipment of the settings, at the link to Home Assistant
   :width: 300px

In the tab **Equipment**. The link to Home Assistant, which sends you a message when a print
needs you, has eight fields: **Address of Home Assistant**, **Long-lived access token**,
**Notification to use (optional)**, **Script to run at each event (optional)**, **Temperature
sensor (optional)**, **Heater to switch off after a print (optional)**, **Fan to keep on with
the printer (optional)** and **Light by the printer (optional)**. They are grouped in six
parts, each under its title: the connection, the messages, the temperature, the heater, the fan
and the light. A sensor adds a box, **Wait for the right temperature before printing**. A
heater adds a field, **Timer that limits the heater**, a box, **Switch the heater on when a
file arrives**, and how long it waits for a print. A fan adds **Timer that switches the fan
off** and how long it goes on after the printer. A light that has colours adds a box, to give
it the colour of the print. Nothing here is saved, boxes included, until you press **Save and
try**: until then the page says **Changes not saved**. The button saves them, sends a test
message and says how it went. Once linked, **Remove the link** undoes it, after a question.
From the Internet there are no fields. See :doc:`home-assistant`.

.. _help-settings-homekit:

Settings: HomeKit
~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-homekit.en.webp
   :alt: The part of the settings that shows the code to type on the iPhone
   :width: 300px

In the tab **Equipment**. Optional: shows the printer in the Home app of an iPhone or an iPad,
which can then tell you that a print is over or that the printer needs you. Press **Show it in
Home**, and type the code shown into the iPhone. **Remove from Home** undoes it, after a
question if a phone is paired. See :doc:`homekit`.

.. _help-settings-apps:

Settings: Follow in a mobile app
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Equipment**. Optional: answers applications made for OctoPrint, such as OctoApp and
OctoPod, which can then follow a print, and pause, resume or stop it. The address to give them
shows there, with the applications that have a key and a button to take each back. One that asks to
be let in shows at the top of the page, whichever is open: **Refuse** or **Allow**. See
:doc:`mobile-apps`.

.. _help-settings-mqtt:

Settings: MQTT
~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-mqtt.en.webp
   :alt: The part of the settings where the link to an MQTT broker is filled in
   :width: 300px

In the tab **Equipment**. Optional: Meepearl tells an MQTT broker what the printer is doing,
for openHAB, Node-RED, Matterbridge or Home Assistant. Press **Set up MQTT**, enter the address
of the broker, and press **Save and try**: the page says whether the broker answers. **Remove
the link** undoes it. From the Internet there are no fields. See :doc:`mqtt`.

.. _help-settings-robots:

Settings: Robots
~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-robots.en.webp
   :alt: The part of the settings that lists the robots, each with what it does and its address
   :width: 300px

In the tab **Equipment**. Optional: Meepearl asks a device of yours to open the lid or take the
plate off, and waits until it is done. Press **Add a robot**, say what it does and where it is,
and press **Save**: it then has a button on the home page. From the Internet there are no
fields. See :doc:`robots`.

.. _help-settings-cameras:

Settings: Cameras
~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-cameras.en.webp
   :alt: The part of the settings where a camera is added
   :width: 300px

In the tab **Equipment**. The cameras whose pictures are on the home page, each with what it
sees now and a button to remove it. To add one, choose where it is, on the network or **On the
ribbon connector of the Raspberry Pi**, fill in **Name of the camera** and **Address of the
picture**, or **Number of the camera**, and press **Add this camera**. Below, **Timelapse of
the prints** makes a video of each print: choose the **Camera of the timelapse**, and press
**Save the timelapse**. **Warning when a print no longer grows** has one of them watch the
prints: choose the **Camera that watches the prints**, and press **Save the watching camera**;
below, the page says whether the print under way is compared with its first picture. From the Internet none of this can be changed. See :doc:`cameras`.

.. _help-settings-resins:

Settings: Resins
~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-resins.en.webp
   :alt: The tab Resins of the settings: the resin in the vat, and the list of the resins
   :width: 300px

Optional: nothing about resins is shown elsewhere until one is added. Enter the **Name of the
resin** and its **Colour**, and press **Add**. The first one is assumed to be in the vat.
**Resin in the vat** says which one is in it; change it when you fill the vat with another,
here or in the question before a print. Each print keeps the name of the resin that was in the
vat when it ended: it is shown with the last print and in the history. To give a resin another
colour, add it again under the same name. **Remove** takes one off the list; the prints made
with it keep its name. **A new resin? Print a test piece.** leads to `Calibration`_.

.. _help-settings-files:

Settings: Files
~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-files.en.webp
   :alt: The tab Files of the settings: files and slicers
   :width: 300px

One box, **Do not ask when the printer does not answer**. When it is ticked, a file is replaced
or deleted without the question described under `The files`_, even when the printer is silent.
A file being printed is still protected when the printer does answer.

.. _help-settings-slicers:

Settings: Slicers
~~~~~~~~~~~~~~~~~

In the tab **Files**. Two boxes, **UVtools** and **Lychee and ChiTuBox (SDCP)**: each lets its
slicers send files and commands without the password. Untick what you do not use; see
:doc:`network-printing`. A change takes effect at the next restart: a notice at the top says
**This change takes effect when Meepearl is started again.** With it comes the button **Restart
Meepearl**, which restarts without asking; the button then says **Restarting…**, the page says
**Meepearl is restarting. This page comes back by itself.** and, when it is up, **Meepearl is
back.** A print under way goes on; a file being sent is lost. If Meepearl does not run as a
service, the page asks you to restart it the way it was started.

.. _help-settings-password:

Settings: Password
~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-access.en.webp
   :alt: The tab Access of the settings, at the change of the password
   :width: 300px

In the tab **Access**. Three fields, **Current password**, **New password** and **Repeat the new
password**, and the button **Change the password**. Once changed, the page
says **Password changed. Other browsers were signed out.** Those browsers sign
in again with the new one. **Sign out** ends the session of this browser at
once, without asking.

.. _help-settings-keys:

Settings: Access keys
~~~~~~~~~~~~~~~~~~~~~

In the tab **Access**. Lists your access keys, each with its button **Remove**. The button
**Add an access key**, with the field **Name of the key (optional)**, appears only when the
page is opened at Meepearl's public name, over HTTPS; elsewhere this part says what is missing:
the name, with **Copy the command** for the one that sets it up, the certificate, or where the
name leads. The box **Only access keys from the Internet** has the password refused from there;
it appears once Meepearl has a public name. Adding a key, removing one and changing that box
all ask for the password. See :doc:`password-and-settings`, and :doc:`internet` for the public
name.

.. _help-settings-code:

Settings: One-time code
~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Access**. Says whether a one-time code is set up; from the Internet, it is asked
for in addition to the password (see :doc:`internet`). **Set up the code** walks you through
it, with the app on your phone. Once one is set, the buttons are **Replace the phone** and
**Remove the code**. Each asks for the password. Removing the code cannot be undone, and nobody
can then sign in from the Internet with the password alone. From the Internet there are no
buttons: the page says **It is set up and removed from the local network alone.**

.. _help-settings-sign-ins:

Settings: Recent sign-ins
~~~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Access**. A table with **When**, **What** and **Where from**, or **Nothing yet.**
It is where to look if you think someone else tried your password.

.. _help-settings-appearance:

Settings: Appearance
~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-appearance.en.webp
   :alt: The tab Appearance of the settings: the background and the colours
   :width: 300px

Each choice applies at once, is marked with a check, and is remembered by the browser.

* **Background**: **Dark** (the default), **Light**, or **As the device**, which follows the
  setting of your device.
* **Colours**, for the buttons, the page you are on, the switches and the gauges: **Pearl**
  (the default), **Turquoise**, **Orange**, **Yellow**, **Red**, **Green**, **Rainbow**,
  **Bear** (the colours of the flag of the bear community) or **High visibility**. The last one
  is for people with low vision: black and white only, thick outlines, larger letters, and what
  is chosen is underlined.
* **Brands**: colours close to those of *Elegoo*, *Anycubic*, *Phrozen*, *Prusa* and
  *Formlabs*, none of which has any tie with Meepearl.
* **For a file without a picture**, what is drawn in its place, in the lists and while it
  prints: **Tower** (the default), or **Figurine of Meepearl**.
* **Typeface**: *Outfit, Atkinson Hyperlegible* (**Round titles, and text whose letters
  cannot be confused**), *Atkinson Hyperlegible* (**Letters drawn to be told apart, in the
  titles too**) or *OpenDyslexic* (**Weighted letters, for dyslexic readers**).

Until you choose colours, the page uses those of the printer's model, if it has some, rather
than **Pearl**: orange for an Elegoo Saturn, red for a Mars, green for an Anycubic Photon, and
those of the brand for a Phrozen, a Prusa or a Formlabs. If your device asks for more contrast,
the page starts with **High visibility** instead.

**Language**: *English* or *Français*; the first time, the page uses the language of your
browser if it is one of these. Before signing in, the palette at the top right has the same
choices.

.. _help-settings-version:

Settings: Meepearl's version
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Computer**. **Look for a newer version**, and **Update** once there is one: see
:ref:`Updating from the page`. This part is shown only if Meepearl can be updated from its
page.

.. _help-settings-computer:

Settings: Computer
~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-computer.en.webp
   :alt: The tab Computer of the settings, with the buttons Restart and Shut down
   :width: 300px

This is the computer Meepearl runs on (the Raspberry Pi). **Restart** and **Shut down** each
ask first; **Cancel** does nothing. The page says **The computer is restarting. This page comes
back by itself.** or **The computer is shutting down.** A computer that is shut down cannot be
started again from this page.

While a print is under way, or was when the printer stopped answering, the page says that it
would be lost, and goes on only once you tick **I accept that the print is lost**. A printer
reached over the network keeps printing once it has received the whole file: nothing more is
asked then. Neither button works while Meepearl is being updated. From the Internet, there are
no buttons, and the page says **The computer is shut down or restarted from the local network
alone.**, unless ``host_commands`` is turned on in the configuration file (:doc:`internet`).

.. _help-settings-backup:

Settings: Backup of the settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Computer**. **Save the settings** saves what was set from the page in one file,
and **Put back a backup** restores it. The file holds no password, token or key, except one
written in an address, before any ``?``. Both work only from the local network. See
:ref:`Saving the settings and putting them back`.

.. _help-settings-diagnostics:

Settings: Diagnostics
~~~~~~~~~~~~~~~~~~~~~

In the tab **Computer**. What Meepearl knows of the printer and of the computer it runs on, to
see why the printer does not answer or refuses a file: the version of Meepearl; the model, the
system and the power supply of the computer (**Under-voltage: use a power supply made for the
Raspberry Pi.** or **No under-voltage right now**: this is the reading at that moment; a drop
during a print is told on the home page); the serial port and whether it opened; what the printer was last seen
doing and its firmware; the free space on the drive that holds the files and in the folder
where uploads wait. It ends with two tables, **Last exchanges with the printer** and **Last
problems Meepearl noted**, or **None since Meepearl started.** A command sent without waiting
for an answer, such as a restart of the printer, shows as **(sent; none expected)**.

All this is read when the tab opens, and again when you press **Read again**; the page says
when it was read. For this, Meepearl asks the printer something only if it was seen ready less
than 10 seconds ago, and never while it knows that a print is under way. If the firmware is
missing, **Not asked: the printer has not been seen lately. Open the home page, then come
straight back to this page.** tells you how to get it; **Not known** means that there is
nothing to do: a print is under way, the printer is off, or it did not give its firmware.
**Download the report** saves the same as a text file, in English, to attach when you ask for
help; see :ref:`Asking for help`. The home page links here (**See the diagnostics**) when the
printer does not answer. From the Internet this part is not available; see :doc:`internet`.

Next: :doc:`password-and-settings`.
