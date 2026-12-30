A tour of the screens
=====================

By the end of this page you will know every screen of Meepearl's page: what it
shows, what each button does, what it asks before it acts, and what cannot be
undone. It is written for someone who opens the page for the first time, on a
phone. Signing in is in :doc:`first-visit-and-first-print`. The password, the
one-time code and the access keys are in :doc:`password-and-settings`. The
messages the page gives when something goes wrong are in :doc:`errors`.

The navigation bar
------------------

.. figure:: /_static/screens/home-computer.en.webp
   :alt: The home page during a print, on a computer: the menu at the top, the progress at the left, the layer under way at the right

At the top of every page are the name of the printer, or its model where no name was
given, and a word that says what it is doing: **Ready**, **Printing**, **Paused**,
**Waiting** (for its time, for the right temperature, or for the file to be sent),
**Moving** (its plate, to stir the resin or have it drip), **Robot at work**,
**Offline**, or, for
12 hours after a print, **Completed** or **Stopped**. The menu has four links: **Home**,
**Files**, **History** and **Settings**. On a phone or a tablet it stays at the bottom of
the screen, under the thumb; on a computer it is in the bar at the top. The page you are
on is marked.

The help
~~~~~~~~

.. figure:: /_static/screens/help.en.webp
   :alt: The guide, open over the page
   :width: 300px

The question mark at the top right, **Help on this screen**, opens this guide over the
page: first what is told of the screen you are on, then **The whole guide**. **Search the
help** finds the places that have all the words you type. **Close** takes you back to the
page as you left it, and so does going back with the browser, one place at a time.

Beside a message that something is wrong, **What to do?** opens the guide at what it says
of it. The guide is part of Meepearl: it is read without the Internet, in the language of
the page, and is the one of the version you have.

.. _help-home:

The home page
-------------

.. figure:: /_static/screens/home-ready.en.webp
   :alt: The home page at rest: Ready to print, the button Choose a file, and the switches of the equipment
   :width: 300px

It shows what is of use at the moment: a file that has just come, a print under way, or
how the last one went. The page asks the printer again every 5 seconds. Until the first
answer it says **Connecting to the printer…**.

* A file has just been received, and the printer does nothing: its picture, when it came,
  when it **Would end around** if started now and the **Resin needed**.
  **Print** starts it, after one question (see `Before a print starts`_); **Details** opens
  the window of the file (see `One file`_), and **Choose another file** the list of files.
  It is the newest file of the first folder that was not printed since it came. It is no
  longer shown a day after it came, unless it came after the last print began. Nothing is
  shown here where no history of prints is kept (see :doc:`configuration`).
* A print has ended less than 12 hours ago: its picture, **Print completed**, **Print
  stopped** or **Print over: how it went is not known**, and the time it ended. **Print
  again** asks the same question. Below are its duration, its layers, and the resin it used
  where the file says how much, with its cost if a price is set (see :doc:`configuration`).
  Of a file received and a print that ended, the later is first. **Have it drip** vibrates the
  plate for the resin to drip off sooner (see `Moving the plate`_).
* Nothing new: the page says **Ready to print**, with **Choose a file**. Below, **Last
  print** tells how the last one went, **Completed** or **Stopped**, and when it ended.
* **Printing**: how far the print is, in large, over a progress bar, with the object beside
  it, lit up to about the height reached. Under the bar, **Ends around 10:50 AM**, then how long is left and the name of the file. **Details** opens on the rest: the
  layer it is at, for how long it has been running, and whether the end is told from the
  pace so far, from how long your past prints took, or from the slicer's estimate (see
  `How long a print takes`_). A printer that does not say how far it is has
  no figure, and the page says so.

  Two buttons: **Pause** and **Stop**. **Pause** acts at once, without asking; the page says
  **Print paused**.

  Below them, or beside them on a computer, the print in pictures: what each of your
  cameras sees (see :doc:`cameras`), and the **Layer** being printed as the screen of the
  printer lights it (``.ctb`` files alone). One is large, and under it are all of them,
  small: press one to have it large; the browser keeps your choice. A layer that holds too
  much is not drawn, and the page then says that it cannot be shown.
* **Paused**: the same without the time of the end, and **Resume** where **Pause** was. The
  page says **Print resumed**.
* While a print is to be paused to check that it holds on the plate (see
  `Checking that a print holds`_), a line under the figures says where that
  stands.
* **Offline**: the page says **Printer not answering**. Check that the printer
  is switched on, and connected by its cable or the network. **See the diagnostics** shows what
  Meepearl last heard of it.
* **Last heard of at 10:32 AM**: the printer, or Meepearl, stopped answering during a print.
  **The print may be going on.** The page keeps what it last knew of it: how far it was,
  the layer, and around when it was to end. There is nothing to press until it answers
  again. After 12 hours, this is no longer shown for a printer that stays silent.
  With a camera, a line says whether something still moves (:doc:`cameras`).

Meepearl follows a print to its end with
this page closed too. A print stopped from this page or from a slicer is
**Stopped**; one stopped on the printer's own screen within its last few
layers reads **Completed**. Where Meepearl cannot tell how the print ended,
because it was off or the printer did not answer then, or because it cannot
read the file, it says so, with the file alone.

**Print again**, once a file was printed and while no print waits, shows the last three
printed that are still there: each with a picture of what it prints and how many times it was printed. Press one
to print it again, after the same question. **See them all** opens the page of files on
them.

The small pictures of an object, here, in the files and in the history, are drawn in the
colour of the buttons, in lines like the layers of a print. The window of a file shows the
picture as the slicer made it: that is where to check what will be printed.

Until the model of the printer is chosen, and while nothing prints, the page asks
**Which printer is this?**: choose it and press **Use this model**, add it if it is not
in the list, or press **Later**, and it is not asked again. The settings have the same
list (see `Settings: Printer`_).

Whatever the printer is doing, a part headed **Equipment** has a switch for the
heater, one for the fan and one for the light, once you named them in the settings. During
a print it is a single line, which opens when pressed. Each says what
Home Assistant says of it: **On**, **Off** or **Not known**, and when it is to go
off. When it is not known there are two buttons instead, **Switch on** and
**Switch off**. The page may ask first: **Switch the heater on?** from the
Internet, **Switch the fan off?** while a print is under way or the heater is on.
See :doc:`home-assistant`.

Between prints, a part headed **Cameras** shows what your
cameras see, once you added one (see :doc:`cameras`).

If Meepearl itself does not answer and no print was under way, the page says **Meepearl cannot be
reached** and tries again by itself. No state word is shown then.

.. _help-plate:

Moving the plate
----------------

On a printer reached by its cable, from the local network alone, the home page has two buttons
that move the plate outside a print. Neither has been tried on a real printer yet: stay
beside it, with its switch within reach.

* **Stir the resin**, when nothing prints. The plate first goes down to find the bottom of the
  vat, then goes up and down between 3 and 15 mm above the film. Each time it is low, it
  vibrates a little, then goes on down to 0.5 mm, more and more slowly, to push what has
  settled there to the sides. It comes up as slowly.
* **Have it drip**, once a print has ended. The plate goes down 2 mm and back, then
  vibrates just below where it stands for some seconds, from 0.5 mm wide and 5 times a second
  to 0.17 mm and 15 times, and back. It rests for 20 seconds, and so on. It does not go down to the vat, and does nothing if
  it is lower than 40 mm: go by hand then.

Each asks for how long, from 1 to 30 minutes, and what Meepearl cannot see: that there is
nothing on the plate nor in the vat, or that the print holds well. What there is to beware of
is told as well, until you tick **Do not tell me this again**; the question always comes, and
the browser of each device keeps its own choice.

To stir the resin, **How low** has two choices:

* **Without touching the film while it stirs**, unless you choose otherwise. The film is
  still touched once, at the start, for the plate to find where it is.
* **Down to the film, at your own risk**. The plate presses on the film up to three times,
  slowly, then stays 0.5 mm above it. Something hard in the vat, even small, can go through the film
  and break the screen. So the button does nothing until you tick **I filtered the resin and
  went over the film with a plastic scraper: nothing hard is left**. This is asked each time.

There is no choice where ``stir_down_to_mm`` keeps the plate higher up (see
:doc:`configuration`).

While the plate moves, the page says until when (before the resin is stirred, the plate
looks for the bottom of the vat, and no end is told), and no print can start from Meepearl.
**Stop the plate** has it go back up, then stop. When it stops before its time, the page says why:
a print began on the printer's own screen, the printer no longer said where its plate was
(switched off and on again, for example), the
plate was not where it was sent, it was too low to be
made to vibrate, it was moving already, or the printer was not seen to go as slowly as it is
told, which it has to near the film. In that last case have the resin stirred from higher up, with
``stir_down_to_mm = 3`` (see :doc:`configuration`).

Nothing moves the plate by itself, neither before nor after a print, unless you ask for the
resin to be stirred before a print (see `Stirring the resin before a print`_).

.. _help-robot:

Asking a robot for something
----------------------------

Where one was set up, the home page has a button for it while the printer is at rest. While it
works, the page says so and no print starts. Once it asks you to go and see, press **I have
seen to it** when nothing is in the way of the printer. See :doc:`robots`.

.. _help-before-print:

Before a print starts
~~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/print-question.en.webp
   :alt: The question before a print: the resin it takes, the temperature, when it would end, the resin in the vat, and the buttons Yes, print and Not yet
   :width: 300px

Whatever the page starts, from here or from the files, it asks one question first. It shows
what Meepearl knows of the print: that the file was made for your printer, or for another
one; the resin it takes, and whether a full vat holds enough where the vat is known; the
temperature, where a sensor is named; and when it would end. What is not known is not said.

Where resins were added (see `Settings: Resins`_), the menu **Resin in the vat** shows the
one said last: change it only when the vat was filled with another. If the file was
printed with another one the last time, the page says **Last printed with Aqua.**

The box **Pause to check that it holds** is for this print alone: it starts as
the settings say, and changing it here changes nothing for the next one. See
`Checking that a print holds`_.

The box **Stir the resin first** is for this print alone as well: see
`Stirring the resin before a print`_.

Then comes what Meepearl cannot see: **Is the plate empty, the vat filled, and the lid
closed?**, or, where it knows what was printed last, **Is the last print (dragon.ctb)
taken off the plate, the vat filled, and the lid closed?** **Yes, print** starts the print,
**Not yet** starts nothing.

Where prints are to wait for the right temperature (see :doc:`home-assistant`), and it is
too cold, there are **Heat, then print** and **Print now** instead. The
home page then shows **Waiting for the right temperature**, with the temperature, until
when the print waits, **Give up** and **Print now**. If the print was not started in the
end, the home page says why until you press **Understood**.

If another print waits to be started, the question says that it will no longer be if you
print this one.

The page says **Print started**. While a print is under way, or when the printer does not
answer, the question says so and starts nothing. If the printer cannot start for another
reason, the question stays open and the page says why.

A printer that Meepearl sends the file to over the network has it first: the page says
**Sending the file to the printer** instead, and the home page shows how much of it is
sent. The print starts once the whole file is there. **Give up** ends the sending, and the
print is not started.

.. _help-stir-first:

Stirring the resin before a print
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

On a printer reached by its cable, and from the local network alone, the question before a
print has the box **Stir the resin first**, with for how many minutes. It is ticked if the
settings say so (see `Settings: Prints`_), and what you change there is for this print alone.

* The plate stirs the resin, without touching the film but once at the start, then the print
  starts by itself. The home page says **The resin is being stirred** and what is printed
  after that. The end that the question shows counts it.
* Where a print waits to be warm enough, the resin is stirred once it is, just before the
  print starts: warm resin mixes better. If it got cold meanwhile, the print waits to be warm
  again. One that is to be over at a given time starts that much sooner.
* **Stop the plate** gives the print up as well.
* If the resin is not stirred to the end, whatever the reason, the print does not start, and
  the home page says so.
* Never for a print started from the printer's own screen, from a slicer or from the Internet:
  from there, one that waits for the resin to be stirred can only be given up.

What is asked before a print counts for the stirring too: the plate is empty, and there is
nothing hard in the vat. It has not been tried on a real printer yet: have it done once from
the home page first, with you beside the printer.

.. _help-finish-at:

Finishing at a time you choose
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/print-finish-at.en.webp
   :alt: The question before a print, with Finish at a time I choose ticked, the time, and the button Set for later
   :width: 300px

To find a print just finished when you get up or come home, tick **Finish at a time I
choose** in the question that comes before a print, and give the time under **Over around**.
The page works out when to start, and says it: **Starts around 11:20 AM, if the printer is
ready.** Press **Set for later**: the page says **The print is set for later**.

Until then, leave the printer on, the plate empty and the vat filled. The home page shows
**Print set for later**, **It starts around 11:20 AM, if the printer is ready.**, **Give up** and **Print now**. Resin that has
stood for hours settles: tick **Stir the resin first**, or stir it as late as you can.
With the box ticked, the page says around when the resin is stirred, which is a little
before the print starts.

* A print starts at most 24 hours later, and one at a time can be set.
* Where prints wait for the right temperature (see :doc:`home-assistant`), the heater comes
  on up to half an hour before the start if it is too cold, and the print starts once it is
  warm enough: a little later than said, if need be.
* A pause to check that the print holds would keep it from being over in time: the box is
  unticked when you choose a time. You can tick it again; the page then says so.
* Whenever something is not as it was, the print is not started, and the home page says why:
  the printer was off or busy, the file was replaced, Meepearl was restarted. It is not tried
  again.
* This is offered from the local network alone, and for a file that says how long its
  print takes.

.. _help-how-long:

How long a print takes
~~~~~~~~~~~~~~~~~~~~~~

The time a slicer gives is often wrong by the same share, print after print: it does not know
how fast this printer really moves. Once Meepearl has seen a few prints go to their end, it
corrects the time by what they really took: three prints are enough, and it goes by the last
ten. A file printed before goes by its own prints, and one is enough. The window of a file then shows the
corrected time, and what the slicer says beside it. Prints that were stopped or paused, and
those of less than five minutes, are left out. There is nothing to set.

During a print, once a few layers have gone by after the first ones, the end is told from
the pace of that very print.

.. _help-stop:

Stopping the print
~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/stop-question.en.webp
   :alt: The question before a print is stopped, with the buttons Stop the print and Keep printing
   :width: 300px

**Stop** asks first: **Stop this print?**, with the name of the file
and how far it is. **Keep printing** goes on with it. **Stop the print**
stops it, and the page says **Print stopped**. This cannot be taken back: a
print that was stopped is started again from the first layer.

.. _help-files:

The files
---------

.. figure:: /_static/screens/files.en.webp
   :alt: The page of the files: a folder and four files, each with its picture, its print time and its size
   :width: 300px

.. figure:: /_static/screens/files-menu.en.webp
   :alt: The menu of the page of the files, open: Calibration, New folder and Show hidden files
   :width: 300px

The page is headed **Files**, with, in a folder, its name under it. Beside it are **Upload a file** and the menu ``⋯`` (**More actions**), which holds what is of use less often. Under
them, three buttons say which files are listed; the one in use is coloured:

* **All**: the folders and their files, as below.
* **Recent**: the files printed before that are still there, in whatever folder,
  the last one printed first, with their pictures.
* **Frequent**: those of them printed more than once, most often first.

Meepearl counts the prints of a file by its name and its folder, and goes on counting when
the file is sliced again under the same name. It remembers the last 500 files printed,
for longer than the history does. No file is
counted where ``[sdcp] history_enabled`` is ``false``.

The field **Find a name** leaves only what has in its name what you type, whatever the
capitals and the accents, in the folder you are in or among the files printed before.
If there is nothing, the page says **No name here has that in it.**

For all files, the menu **Sort by** has six choices: **Newest first** (the first time),
**Oldest first**, **Name, A to Z**, **Name, Z to A**, **Largest first** and **Smallest
first**. In the menu ``⋯``, the box **Show hidden files** is ticked at first, and the files whose
names start with a dot are listed; untick it to leave them out. If you leave them out and only hidden files are there,
the page says **Only hidden files are here. Show them to see them.** The
browser keeps both choices for the next visit.

Folders come first, then files. A folder shows its name and its date; press it
to open it, and press the first row, marked ``..``, to go up. A file shows a picture of
what it prints (a shape in grey if there is none yet: they are not made while something is
printing), its
name, its print time, its size and its date; the date is left out on a
phone. **Not printable** marks a file the printer cannot print. A folder
with nothing in it says **This folder is empty.** While the list loads the page
says **Loading files…**. If it cannot be read, the page says **The files could
not be listed**, with the button **Try again**.

**New folder**, in the menu ``⋯``, opens a window with the field **Folder name**, the buttons
**Create** (**Creating…** while it works) and **Cancel**, and then the page
says **Folder created**.

In a folder, **Rename or move this folder**, in the menu ``⋯``, gives the folder another name or
puts it in another one, with all it holds. It opens the window told under
`One file`_. Under the folder you are in, the page says how much room is left on the drive,
such as **2 GB free**.

**Upload a file** opens the chooser of your device: you may pick several
files. You may instead drop files on the list; while they are over it, the
list says **Drop files here to upload them**. The files go to the folder you
are in, one after another. A bar at the top, on whichever page you are, shows
the one being sent, with the button **Cancel the upload** and a line such as
**1 more file waiting**. When a file is in, the page says **benchy.ctb
uploaded**; if you gave the upload up, **Upload cancelled**. **Upload a
file** does nothing while a file is being sent. Closing or
reloading the page drops the file being sent and the ones waiting. A browser
usually asks first; on a phone it may not.

A file with the name of one already there replaces it without asking, and the
old one is gone for good. A file being printed is not replaced: the page says
why. If the printer does not answer, the page cannot tell whether it is
printing that file, and asks first (**Printer not answering**): **Replace
anyway** goes on, **Cancel** keeps the file in place. Go on only if the printer
is switched off: if it is printing the file, the print is ruined.
A printer Meepearl sends the file to prints from its own memory: the page does not ask.

.. _help-test-pieces:

Calibration
-----------

.. figure:: /_static/screens/test-pieces.en.webp
   :alt: The page Calibration: the rook, with the buttons Add to my files and Download the 3D file, and how to slice it for your own resin
   :width: 300px

**Calibration**, beside **Upload a file** or, on a phone, in the menu ``⋯`` under **All**,
opens a page of test pieces: objects made to see whether a resin is well exposed. Print one with a resin you have not used before, or when prints fail.

**The Meepearl rook** comes with it: a chess piece with openings, thin parts and a staircase
inside. It was made from the one that Brad Hill drew for his printer LittleRP (2014), then
for Make: magazine (2015), with our name in place of theirs and a pearl on top, and is under
the same licence, CC BY-SA.

For some printers, it comes sliced already, in layers of 0.05 mm, with times published for a
standard resin: the Mars, Mars 2, Mars 2 Pro, Mars 3, Saturn and Saturn S of ELEGOO, the
Sonic Mighty 4K and Sonic Mini 4K of Phrozen, and the Proxima 6 of Voxelab. Once your printer
is chosen in the settings:

#. Press **Add to my files**. The page says for which printer it is, and its times.
#. Print it from the files, as any other. If the resin is made for other times, or the rook
   comes out wrong, slice the 3D file with the times of that resin instead, as below.

The button is not there for a printer that Meepearl only watches, or reaches in a way that
takes other files (see :doc:`supported-printers`).

These files have not been printed by the authors of Meepearl yet: only their layers and
settings were checked. Stay near the printer for the first layers. **Already sliced, by
printer** has all of them, to download; each is good for its own printer only. The other
printers have none, as no times for a standard resin were found for them.

**For your own resin**:

#. Press **Download the 3D file**.
#. Slice it with your slicer, with the settings of your printer and of this resin. Meepearl
   does not slice, and a file sliced for another resin tells little of yours.
#. Send the sliced file to Meepearl, then print it as any other.

**To set the exposure** lists those that say more, from the quickest to the most thorough,
each with what it checks. Meepearl has no copy of them: each name opens the site of who
makes it, where the file and the way to read it are. A way to go about it:

#. Find the exposure roughly with one that is read by eye, such as Validation Matrix or Cones
   of Calibration.
#. Then refine it with one that is measured, such as Boxes of Calibration.
#. Change one setting at a time, with the resin at the same temperature: between 20 and
   26 °C, J3D-Tech advises.

.. _help-file:

One file
--------

.. figure:: /_static/screens/file.en.webp
   :alt: The window of a file: its picture, its layers, its print time, its height and the button Print
   :width: 300px

Press a file in the list. A window opens with its name. For a file the printer
can print it shows a preview of the print and its figures: **Layers**,
**Print time**, **Height**, the time it **Would end around** if started now and,
where the file says how much, the **Resin needed**, with the **Resin cost** if
a price is set (see :doc:`configuration`). At the bottom are the menu ``⋯``, with **Rename or move**
and **Delete**, and for a printable file **Print**. They stay in sight however long the
window is.

For a file printed before, a line says how its prints went and when the last one
ended, and, if the file was replaced since, **The file was changed since: it may not
print the same.**

**Rename or move** opens a window with the field **Name**, the menu **Folder**
(**Top folder** to put it in no other) and the buttons **Save** and **Cancel**. The end of the name, such as ``.ctb``, says what the file
is and stays. The page then says **Saved as /busts/dragon.ctb**. The history and the
counts of prints follow. Nothing is ever replaced: if the name is taken there, the window says
so. What is being printed keeps its name and its place until the print is over, and so does
a folder this page is sending a file into. A file another device is sending to a folder
that is moved meanwhile is refused, and has to be sent again. If the printer does not answer, the page asks first
(**Printer not answering**), and **Save anyway** goes on: do so only if the printer is off.
A printer Meepearl sends the file to prints from its own memory: the page does not ask.

**Print** asks the question described in `Before a print starts`_, then takes you to the
home page.

If the file was sliced for a printer with another screen, the window says
**This file seems to be for another printer**, with what differs, and in the question that
comes next the button that starts the print reads **Print anyway**. Meepearl has nothing to be told for this:
it learns the screen of your printer from the prints that completed on it.
Before the first one it says nothing, unless the model of the printer is
chosen (see `Settings: Printer`_) or ``[sdcp] resolution`` or ``xyz_size`` is
set. If you put Meepearl on a printer with another screen, it may
warn wrongly until a first print completes there: start the print anyway. It warns in this window and in the question that comes before a print, not for a print started
from a slicer or on the printer's own screen.

If the model chosen says how much resin its vat holds and the print takes more,
the window says so: the vat will need topping up along the way. The print can be
started as usual.

.. _help-file-check:

A file is also looked over when it arrives, from the page or a slicer. The window
says when it is taller than the printer goes, where the size of the printer is
known. Then Meepearl goes through the file itself, while nothing prints: it looks
for a part that was never written, for a layer that does not hold together and for
a layer with nothing on it between two others. It reads 16 layers from end to end,
spread from the first to the last, and each layer that takes next to no room. Of
an ``.sl1`` file, the parts are checked for damage, but a layer with nothing on it
is not looked for. Of a ``.cbddlp``, ``.fdg`` or ``.photon`` file, and of an
encrypted ``.ctb`` whose layers cannot be read, only the parts never written are
looked for. Not all damage is found: a file of which nothing is said may still be
bad. Nothing is refused, and you decide. What was found is not kept when Meepearl
stops: it goes through the file again when you open it. With Home Assistant, a
message can tell you that a file is to be looked at: see :doc:`home-assistant`.

**Delete** asks first: **Delete this file?** The file is deleted for good.
**Delete the file** does it, and the page says **benchy.ctb deleted**;
**Cancel** keeps it. A file being printed is refused. If the printer does not
answer, the page asks again (**Printer not answering**) and **Delete anyway**
goes on: the same warning as above, go on only if the printer is off.

.. _help-holds:

Checking that a print holds
---------------------------

.. figure:: /_static/screens/home-check.en.webp
   :alt: The page asks whether the print holds on the plate, with the buttons Resume and Stop
   :width: 300px

A print that comes off the plate usually does so in its first millimetres, and
the printer goes on to the end for nothing. Meepearl can pause it once, early
on, for you to go and see. It is off unless you switch it on: for every print
in the settings, or for one print in the question that comes before it.

* Where: a few layers into the supports, since a pause can leave a line on
  what is being printed. Meepearl finds them by the shape of the layers in the
  file: a raft, then many small sections that keep their size and carry
  something.
* When it does not pause: when it is not sure. A model printed flat on the
  plate, or whose large surfaces rise along with the supports, gets no pause,
  and the home page says so within a few minutes of the start. What cannot
  always be told from supports is small parts printed flat, 3 mm across or
  less: pins on a plate that a larger part then covers, or pegs beside a model
  on supports. Leave the box unticked for them.
* What you do: the home page asks **Does the print hold on the plate?** Go
  and look. If the supports hold everywhere, press **Resume**. If some are
  missing or have come off, press **Stop**. The print stays paused
  until you decide, and Meepearl does not pause it again.

It is for the prints started from Meepearl: from this page, or, with the
setting on, from a slicer. A print started on the printer's own screen is not
paused. Files other than ``.ctb`` are not either, and nothing is paused if
Meepearl restarts in between, if the printer stops answering for half a minute
or more before the pause, or if ``[follow] enabled`` is ``false``.

.. _help-history:

The history
-----------

.. figure:: /_static/screens/history.en.webp
   :alt: A line of the history opened: its duration, its layers, its resin and its cost
   :width: 300px

The page is headed **Print history**. It lists the prints that have ended,
newest first, whoever started them, and there is nothing to fill in: Meepearl
writes each one down by itself. The one under way is on the home page.

* Each print is a line, with a picture of what it printed while its file is there: of one
  that was stopped, lit up to about where it stopped. Beside it are its file, **Completed**,
  **Stopped** or **Outcome unknown** as on the home page, the day it ended, its duration and
  its cost.
* Press a line to open it: the day and time the print started, its layers, and the volume,
  the weight and the cost of the resin it used. **Print again** starts the same file, after
  the question that comes before every print.
* The resin is an estimate: what the slicer wrote in the file, or, for a print
  that was stopped, the share of the layers it reached. It is noted during the
  print and stays when the file is deleted. Where the file does not say, or for
  a print older than this page, it is left out.
* The lowest and the highest temperature during the print, where Home Assistant
  has a sensor for it (see :doc:`home-assistant`).
* **See the video**, where a timelapse was made of the print (see
  :doc:`cameras`).
* **The file is no longer there.**, where it was deleted or renamed since.
* **Totals**, at the top, adds up what is known of the prints listed, and says how many
  have no known resin.
* The costs, those of older prints included, are worked out from the price set
  now (see :doc:`configuration`): change the price and they all change.

The latest 50 prints are kept, and older ones go by themselves, from the totals
too. ``[sdcp] history_limit`` changes that number. If ``[sdcp] history_enabled``
is ``false``, the page says **No history is kept**.

The Settings page
-----------------

The page is headed **Settings** and has eight tabs: **Upkeep**, **Printer**, **Equipment**,
**Resins**, **Files**, **Access**, **Appearance** and **Computer**. On a phone or a tablet
they are in a row under the title, which slides to the side; on a computer, in a column at
the left. A dot on **Upkeep** says that there is something to look at.

A change is kept when you press its button or tick its box, and the page says so. What you
typed in a tab without saving it is still there when you come back to that tab, as long as
you stay in the settings.

.. _help-settings-upkeep:

Settings: Upkeep
~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-upkeep.en.webp
   :alt: The tab Upkeep of the settings: a gauge for the film of the vat and one for the screen
   :width: 300px

.. figure:: /_static/screens/home-upkeep.en.webp
   :alt: The home page when a reminder of the upkeep has come
   :width: 300px

What wears is counted here, and nothing has to be done for it.

- **Film of the vat**: the layers printed, those of prints that failed or were stopped
  as well, since each one pulls on the film; and the hours of printing.
- **Screen**: for how long it was lit, which is what wears it: the exposure of each layer
  printed, the first ones included. Not the length of the prints.
- **Fan and charcoal filter**: for how long the fan was on, where one is set up in
  Home Assistant or is the printer's own (see :doc:`home-assistant`). While Home Assistant
  has not answered for some hours, up to when it is counted is said as well.

Each says since when it counts: what was done before is not known. Meepearl begins with the
prints that its history has.

To be reminded, press **Set a reminder**, type after how much, and press **Save**. The number is yours to choose,
from what the maker of the part says. As a mark for the film, Anycubic says of its own
`about ten thousand layers for FEP and thirty thousand for nFEP and ACF
<https://wiki.anycubic.com/en/resin-3d-printer/common/the-fep-film-is-damaged-or-the-end-of-expected-usage-life>`_.
A gauge then shows how far it is, and the page says at how much the reminder comes. Once it is reached, the home page says so, with
**See the upkeep** that leads here, and the window of a file warns when the film will reach it during that print.
It is a reminder to go and look: a count does not tell what is worn, and no print is held
back. Leave it empty for no reminder. **Change the reminder** opens the same field again.

When the reminder comes, here and on the home page, there are two buttons. **Still good**
is for when you looked and there is nothing to change: you are reminded again a little
later, after a tenth more of the number you chose. **I changed it** is for when you have changed
it: that count starts again. **Take that back** undoes it. **I changed it** is here at any other
time too. The filter has
its button once a reminder is saved for it: until then Meepearl does not know that there is
one.

A program reads all this at ``GET /api/upkeep``, and says one thing at a time at
``POST /api/upkeep/film``, ``screen`` or ``filter``: ``{"changed": true}``, ``{"good": true}``, ``{"undo": true}``
or ``{"limit": 30000}``, in layers for the film and in hours for the others, ``null`` for no
reminder.

.. _help-settings-printer:

Settings: Printer
~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-printer.en.webp
   :alt: The tab Printer of the settings: its name and its model
   :width: 300px

The field **Name shown for the printer** (64 characters at most) and the
button **Save the name**. The name is shown at the top of every page. Left empty, the
name in the configuration file is used.

Below, **Model of the printer**: pick yours in the list, look at its figures and
press **Use this model**. Slicers then show the right brand, model, screen and
build volume, and a file made for another printer is told before its first print
(see `One file`_). A model chosen comes before what ``[sdcp]`` says
in the configuration file; **Not chosen** goes back to it.

The list goes by brand, then by model. If yours is not in it, **Add a model** asks for
its brand, its name, the pixels of its screen, its build volume and, if you know it,
what its vat holds; **Add and use** does both. A field that cannot be taken says so,
and nothing else is lost. **Import a profile** takes the same from a file, and shows
what it says before anything is changed. What you add is marked "(added by you)",
and an update of Meepearl leaves it alone.

**Change this model** corrects a model, one that comes with Meepearl too: yours is
then offered in its place. That is how to give what the vat holds, for the page to say
when a print takes more. Of the profiles that come with
Meepearl, only the Saturn S's says it: 500 ml, measured by an owner on a Saturn and
not published by ELEGOO. **Remove this model** takes away what you added; one that
comes with Meepearl is then as it was. **Export this profile** saves the one in use, to
pass on. How such a file is written: :ref:`Printer profiles`.

At the end, **How Meepearl reaches the printer**: by its cable, or over the network for a
printer that allows it (see :ref:`Printers reached over the network`). Give the
**Address of the printer**, and the **Password of the printer** where it has one, then **Save and try** says at once whether the printer
answers. This is shown on the local network alone.

.. _help-settings-prints:

Settings: Prints
~~~~~~~~~~~~~~~~

In the tab **Printer**. A first box, **Pause to check that the print holds on the plate**, off to
begin with: see `Checking that a print holds`_.

On a printer reached by its cable, a second one, **Stir the resin before each print**, with
for how many minutes. It is off to begin with too: see `Stirring the resin before a print`_.

.. _help-settings-home-assistant:

Settings: Home Assistant
~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-equipment.en.webp
   :alt: The tab Equipment of the settings, at the link to Home Assistant
   :width: 300px

In the tab **Equipment**. The link to Home Assistant, for a message when a print needs you: eight fields,
**Address of Home Assistant**, **Long-lived access token**, **Notification to
use (optional)**, **Script to run at each event (optional)**, **Temperature
sensor (optional)**, **Heater to switch off after a print (optional)**, **Fan to
keep on with the printer (optional)** and **Light by the printer (optional)**. They are in six parts,
each under its title: the connection, the messages, the temperature, the heater, the fan and the light.
A sensor adds a box, **Wait for the right temperature before printing**. A heater adds a field, **Timer that limits
the heater**, a box, **Switch the heater on when a file arrives**, and how long it
waits for a print. A fan adds **Timer that switches the fan off** and how long it
goes on after the printer. A light that has colours adds a box, to give it the
colour of the print. Nothing here is kept until you press **Save and try**, boxes
included: until then the page says **Changes not saved**. The button keeps
them, sends a trial message and says how it went. Once linked,
**Remove the link** undoes it, after a question. From the Internet there are no
fields. See :doc:`home-assistant`.

.. _help-settings-homekit:

Settings: HomeKit
~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-homekit.en.webp
   :alt: The part of the settings that shows the code to type on the iPhone
   :width: 300px

In the tab **Equipment**. Optional: shows the printer in the Home application of an iPhone or an
iPad, which can then tell you that a print is over or that the printer needs you. Press **Show
it in Home**, and type on the iPhone the code that shows. **Remove from Home** undoes it, after
a question once a phone is paired. See :doc:`homekit`.

.. _help-settings-mqtt:

Settings: MQTT
~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-mqtt.en.webp
   :alt: The part of the settings where the link to an MQTT broker is filled in
   :width: 300px

In the tab **Equipment**. Optional: has Meepearl tell an MQTT broker what the printer does, for
openHAB, Node-RED, Matterbridge or Home Assistant. Press **Set up MQTT**, fill in the
address of the broker, and press **Save and try**: the page says whether the broker answers.
**Remove the link** undoes it. From the Internet there are no fields. See :doc:`mqtt`.

.. _help-settings-robots:

Settings: Robots
~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-robots.en.webp
   :alt: The part of the settings that lists the robots, each with what it does and its address
   :width: 300px

In the tab **Equipment**. Optional: has Meepearl ask something of yours to open the lid or take
the plate off, and wait until it is done. Press **Add a robot**, say what it does and where it
is, and press **Save**: it then has a button on the home page. From the Internet there are no
fields. See :doc:`robots`.

.. _help-settings-cameras:

Settings: Cameras
~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-cameras.en.webp
   :alt: The part of the settings where a camera is added
   :width: 300px

In the tab **Equipment**. The cameras whose pictures are on the home page, each with what it sees now and
a button to remove it. To add one, choose where it is, on the network or **On
the ribbon connector of the Raspberry Pi**, fill in **Name of the camera** and
**Address of the picture**, or **Number of the camera**, and press **Add this
camera**. Below, **Timelapse of the prints** has a video made of each print:
choose the **Camera of the timelapse**, and press **Save the timelapse**. From
the Internet none of this can be changed. See :doc:`cameras`.

.. _help-settings-resins:

Settings: Resins
~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-resins.en.webp
   :alt: The tab Resins of the settings: the resin in the vat, and the list of the resins
   :width: 300px

Optional: nothing about it is shown elsewhere until a resin is added. Give the **Name of
the resin** and its **Colour**, and press **Add**. The first one is taken to be in the vat.
**Resin in the vat** says which one is; change it when you fill the vat with another, here
or in the question that comes before a print. Each print keeps the name of the resin that was in the
vat when it ended: it is shown with the last print and in the history. To give a resin
another colour, add it again under the same name. **Remove** takes one off the list; the
prints made with it keep its name. **A new resin? Print a test piece.** leads to the
`Calibration`_.

.. _help-settings-files:

Settings: Files
~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-files.en.webp
   :alt: The tab Files of the settings: files and slicers
   :width: 300px

One box, **Do not ask when the printer does not answer**. Ticked, replacing or
deleting a file goes ahead when the printer is silent, without the question
above. A file being printed is still protected when the printer does answer.

.. _help-settings-slicers:

Settings: Slicers
~~~~~~~~~~~~~~~~~

In the tab **Files**. Two boxes, **UVtools** and **Lychee and ChiTuBox (SDCP)**: each lets its slicers send
files and commands without the password. Untick what you do not use; see
:doc:`network-printing`. A change waits for a restart: a notice at the top
says **This change takes effect when Meepearl is started again.** With it comes
the button **Restart Meepearl**, which asks nothing; the button then says
**Restarting…**, the page says **Meepearl is restarting. This page comes back
by itself.** and, when it is up, **Meepearl is back.** A print under way goes
on; a file being sent is lost. Where Meepearl is not run as a service, the page
asks you to restart it the way it was started.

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

In the tab **Access**. Lists your access keys, each with its button **Remove**. The button **Add an
access key**, with the field **Name of the key (optional)**, shows only on the
page opened at Meepearl's public name, over HTTPS; elsewhere this part says what
is missing: the name, with **Copy the command** for the one that sets it up, the
certificate, or where the name leads. The box **Only access keys from
the Internet** refuses the password there; it shows once Meepearl has a public
name. Adding, removing and that box ask for the password. See
:doc:`password-and-settings`, and :doc:`internet` for the public name.

.. _help-settings-code:

Settings: One-time code
~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Access**. Says whether a one-time code is set up; it is asked, besides the password,
from the Internet (:doc:`internet`). **Set up the code** takes you
through the application of your phone. Once one is set, the buttons are
**Replace the phone** and **Remove the code**. Each asks for the
password. Removing it cannot be taken back, and nobody then signs in from the
Internet with the password. From the Internet there are no buttons: the page
says **It is set up and removed from the local network alone.**

.. _help-settings-sign-ins:

Settings: Recent sign-ins
~~~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Access**. A table with **When**, **What** and **Where from**, or **Nothing yet.** It is
where to look if you think someone else tried your password.

.. _help-settings-appearance:

Settings: Appearance
~~~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-appearance.en.webp
   :alt: The tab Appearance of the settings: the background and the colours
   :width: 300px

Each choice is made at once, marked with a check, and kept by the browser.

* **Background**: **Dark**, which it is until you choose, **Light**, or **As the device**,
  which goes from one to the other with it.
* **Colours**, for the buttons, the page you are on, the switches and the gauges:
  **Pearl**, which it is until something else is chosen, **Turquoise**, **Orange**, **Yellow**, **Red**, **Green**, **Rainbow**, **Bear** (the
  colours of the flag of the bear community) or **High visibility**. That last one is for
  who sees little: black and white alone, thick edges, larger letters, and what is chosen
  is underlined.
* **Brands**: colours close to those of *Elegoo*, *Anycubic*, *Phrozen*, *Prusa* and
  *Formlabs*, which have no tie with Meepearl.
* **For a file without a picture**, what is drawn in its place, in the lists and while it
  prints: **Tower**, which it is until you choose, or **Figurine of Meepearl**.
* **Typeface**: *Outfit, Atkinson Hyperlegible* (**Round titles, and text whose letters
  cannot be confused**), *Atkinson Hyperlegible* (**Letters drawn to be told apart, in the
  titles too**) or *OpenDyslexic* (**Weighted letters, for dyslexic readers**).

Until you choose colours, the page takes those of the printer's model, where there are some, before **Pearl**: orange for an Elegoo Saturn, red for a Mars, green for an Anycubic Photon, and those
of the brand for a Phrozen, a Prusa or a Formlabs. If your device asks for more contrast,
the page starts with **High visibility** instead.

**Language**: *English* or
*Français*; the first time, the page uses the language of your browser if it
has it. Before signing in, the palette at the top right has the same choices.

.. _help-settings-version:

Settings: Meepearl's version
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Computer**. **Look for a newer version**, and **Update** once there is one: see
:ref:`Updating from the page`. This part is there only where Meepearl can be updated from
its page.

.. _help-settings-computer:

Settings: Computer
~~~~~~~~~~~~~~~~~~

.. figure:: /_static/screens/settings-computer.en.webp
   :alt: The tab Computer of the settings, with the buttons Restart and Shut down
   :width: 300px

This is the computer Meepearl runs on. **Restart** and **Shut down** each ask first; **Cancel**
does nothing. The page says **The computer is restarting. This page comes back by
itself.** or **The computer is shutting down.** A computer that is shut down
cannot be started again from this page.

While a print is under way, or was when the printer stopped answering, the page says that
it would be lost, and goes on only once you tick **I accept that the print is lost**. A
printer reached over the network prints on once it was sent the whole file: nothing more
is asked then.
Neither can be done while Meepearl is being updated. From the Internet, there are no
buttons, and the page says **The computer is shut down or restarted from the local network
alone.**, unless ``host_commands`` is turned on in the configuration file
(:doc:`internet`).

.. _help-settings-backup:

Settings: Backup of the settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the tab **Computer**. **Save the settings** saves what was set from the page in one
file, and **Put back a backup** puts it back. No password, token nor key is in it, but
for one written in an address, before any ``?``. It is for the local network alone. See
:ref:`Saving the settings and putting them back`.

.. _help-settings-diagnostics:

Settings: Diagnostics
~~~~~~~~~~~~~~~~~~~~~

In the tab **Computer**. What Meepearl knows of the printer and of the computer it runs on, to see why
the printer does not answer or refuses a file: the version of Meepearl; the
model, the system and the power supply of the computer (**Under-voltage: use a
power supply made for the Raspberry Pi.** when it is under voltage at that
moment, **No under-voltage right now** when it is not: the value is the one of
the moment, and a drop in the past is not kept); the serial port
and whether it opened; what the printer was last seen doing and its firmware;
the free space of the drive of the files and of the folder uploads wait in. It
ends with two tables, **Last exchanges with the printer** and **Last problems
Meepearl noted**, or **None since Meepearl started.** A command sent without
waiting for an answer, such as a restart of the printer, shows as **(sent;
none expected)**.

It is read when the tab opens, and again when you press **Read again**; the
page says when. Nothing is asked of the printer for it while Meepearl knows that
a print is on, or without a recent state of the printer (seen ready less than
10 seconds ago). Where the firmware is missing, **Not asked: the printer has
not been seen lately. Open the home page, then come straight back to this
page.** says what fills it in; **Not known** says that there is nothing to
do: a print is on, the printer is off, or it did not give it. **Download the
report** saves the same as a text file, in English, to attach when asking for
help; see :ref:`Asking for help`. The
home page links here (**See the diagnostics**) when the printer does not
answer. From the Internet this part is refused; see :doc:`internet`.

Next: :doc:`password-and-settings`.
