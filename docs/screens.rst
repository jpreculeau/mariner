A tour of the screens
=====================

By the end of this page you will know every screen of Mariner's page: what it
shows, what each button does, what it asks before it acts, and what cannot be
undone. It is written for someone who opens the page for the first time, on a
phone. Signing in is in :doc:`first-visit-and-first-print`. The password, the
one-time code and the access keys are in :doc:`password-and-settings`. The
messages the page gives when something goes wrong are in :doc:`errors`.

The navigation bar
------------------

At the top of every page are the name of the printer, or its model where no name was
given, and a word that says what it is doing: **Ready**, **Printing**, **Paused**,
**Offline**, or, for 12 hours after a print, **Completed** or **Stopped**. The menu has four
links: **Home**, **Files**, **History** and **Settings**. On a phone or a
tablet it stays at the bottom of the screen, under the thumb; on a computer it is in the
bar at the top. The page
you are on is marked.

The home page
-------------

It shows what is of use at the moment: a file that has just come, a print under way, or
how the last one went. The page asks the printer again every 5 seconds. Until the first
answer it says **Connecting to the printer…**.

* A file has just been received, and the printer does nothing: when it came, its
  picture, when it **Would end around** if started now and the **Resin needed**.
  **Print** starts it, after one question (see `Before a print starts`_); **Details** opens the window
  of the file (see `One file`_), and **Choose another file** the list of files. It is the
  newest file of the first folder that was not printed since it came. It is no longer
  shown a day after it came, unless it came after the last print began. Nothing is shown here
  where no history of prints is kept (see :doc:`configuration`).
* A print has ended less than 12 hours ago: **Print completed**, **Print stopped before
  its end** or **Print over: how it went is not known**, the time it ended, its picture, its
  duration, its layers, and the resin it used where the file says how much, with its cost if
  a price is set (see :doc:`configuration`). **Print the same file again** asks the same
  question. Of a file received and a print that ended, the later is first.
* Nothing new: the page says **Ready to print**, with **Choose a file**. Below, **Last
  print** tells how the last one went: **Completed** or **Stopped**.
* **Printing**: how far the print is, in large, over a progress bar. Above it, the
  picture the slicer put in the file, lit up to about the height reached. Under it, how
  long is left and around when it ends, and whether that comes **from the pace so far** or
  **from the slicer's estimate**; then the name of the file, the layer it is at and
  **Elapsed (estimate)**. Where no end can be told, there is **Remaining (estimate)**
  alone. A printer that does not say how far it is has no figure, and the page says so.
  Two buttons:
  **Pause** and **Stop**. **Pause** acts at once, without asking; the page says **Print
  paused**.
  Beside them, or below on a phone, the print in pictures: one large, and
  under it, small, the others
  there are. Press a small one to have it large; the browser keeps your choice. They are
  what each of your cameras sees (see :doc:`cameras`), the **Layer** being printed as the
  screen of the printer lights it (``.ctb`` files alone), and the **Object**: the picture
  the slicer put in the file, lit up to about the height reached. A layer that holds too
  much is not drawn, and the page then says that it cannot be shown.
* **Paused**: the same without the time of the end, and **Resume** where **Pause** was. The
  page says **Print resumed**.
* While a print is to be paused to check that it holds on the plate (see
  `Checking that a print holds`_), a line under the figures says where that
  stands.
* **Offline**: the page says **Printer not answering**. Check that the printer
  is switched on and that its cable is plugged in.
* **Last heard of at 10:32 AM**: the printer, or Mariner, stopped answering during a print.
  **The print may be going on.** The page keeps what it last knew of it: how far it was,
  the layer, and around when it was to end. There is nothing to press until it answers
  again. After 12 hours, this is no longer shown for a printer that stays silent.

Mariner follows a print to its end with
this page closed too. A print stopped from this page or from a slicer is
**Stopped**; one stopped on the printer's own screen within its last few
layers reads **Completed**. Where Mariner cannot tell how the print ended,
because it was off or the printer did not answer then, or because it cannot
read the file, it says so, with the file alone.

**Print again**, once a file was printed, shows the last four printed that are
still there: each with a picture of what it prints, how its prints went and when the
last one ended. Press one to print it again, after the same question. **See them all** opens the page of files on them.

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

If Mariner itself does not answer and no print was under way, the page says **Mariner cannot be
reached** and tries again by itself. No state word is shown then.

Before a print starts
~~~~~~~~~~~~~~~~~~~~~

Whatever the page starts, from here or from the files, it asks one question first. It shows
what Mariner knows of the print: that the file was made for your printer, or for another
one; the resin it takes, and whether a full vat holds enough where the vat is known; the
temperature, where a sensor is named; and when it would end. What is not known is not said.

Where resins were added (see `Settings: Resins`_), the menu **Resin in the vat** shows the
one said last: change it only when the vat was filled with another. If the file was
printed with another one the last time, the page says **Last printed with Aqua.**

The box **Pause to check that it holds** is for this print alone: it starts as
the settings say, and changing it here changes nothing for the next one. See
`Checking that a print holds`_.

Then comes what Mariner cannot see: **Is the plate empty, the vat filled, and the lid
closed?**, or, where it knows what was printed last, **Is the last print (dragon.ctb)
taken off the plate, the vat filled, and the lid closed?** **Yes, print** starts the print,
**Not yet** starts nothing.

Where prints are to wait for the right temperature (see :doc:`home-assistant`), and it is
too cold, there are **Heat, then print** and **Print now** instead. The
home page then shows **Waiting for the right temperature**, with the temperature, until
when the print waits, **Give up** and **Print now**. If the print was not started in the
end, the home page says why until you press **Understood**.

The page says **Print started**. If the printer cannot start, for instance because it is
already printing, the question stays open and the page says why.

Stopping the print
~~~~~~~~~~~~~~~~~~

**Stop** asks first: **Stop this print?**, with the name of the file
and how far it is. **Keep printing** goes on with it. **Stop the print**
stops it, and the page says **Print stopped**. This cannot be taken back: a
print that was stopped is started again from the first layer.

The files
---------

The page is headed **Files**, with the folder you are in under it (``/`` is
the top). At the right are **New folder** and **Upload a file**; on a phone
they show only their icons. Under them, three buttons say
which files are listed; the one in use is coloured:

* **All files**: the folders and their files, as below.
* **Printed lately**: the files printed before that are still there, in whatever folder,
  the last one printed first, with their pictures.
* **Printed often**: those of them printed more than once, most often first.

Mariner counts the prints of a file by its name and its folder, and goes on counting when
the file is sliced again under the same name. It remembers the last 500 files printed,
for longer than the history does. No file is
counted where ``[sdcp] history_enabled`` is ``false``.

The field **Part of a name** leaves only what has it in its name, whatever the
capitals and the accents, in the folder you are in or among the files printed before.
If there is nothing, the page says **No name here has that in it.**

For all files, there is **New folder**, and the menu **Sort by** has six choices:
**Newest first** (the first time), **Oldest first**, **Name, A to Z**, **Name,
Z to A**, **Largest first** and **Smallest first**. The button **Show hidden
files** (on a phone, an eye) is
pressed at first, and the files whose names start with a dot are listed; press
it to leave them out. If you leave them out and only hidden files are there,
the page says **Only hidden files are here. Show them to see them.** The
browser keeps both choices for the next visit.

Folders come first, then files. A folder shows its name and its date; press it
to open it, and press the first row, marked ``..``, to go up. A file shows a picture of
what it prints (an icon if there is none yet: they are not made while something is
printing), its
name, its print time, its size and its date; the print time and the date are
left out on a phone. **Printable** marks a file the printer can print. A folder
with nothing in it says **This folder is empty.** While the list loads the page
says **Loading files…**. If it cannot be read, the page says **The files could
not be listed**, with the button **Try again**.

**New folder** opens a window with the field **Folder name**, the buttons
**Create** (**Creating…** while it works) and **Cancel**, and then the page
says **Folder created**.

In a folder, **Rename or move** (on a phone, a pencil) gives the folder another name or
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

One file
--------

Press a file in the list. A window opens with its name. For a file the printer
can print it shows a preview of the print and its figures: **Layers**,
**Print time**, **Height**, the time it **Would end around** if started now and,
where the file says how much, the **Resin needed**, with the **Resin cost** if
a price is set (see :doc:`configuration`). At the bottom are two buttons: **Delete**, and
for a printable file **Start print**.

For a file printed before, a line says how its prints went and when the last one
ended, and, if the file was replaced since, **The file was changed since: it may not
print the same.**

**Rename or move** opens a window with the field **Name**, the menu **Folder**, and the
buttons **Save** and **Cancel**. The end of the name, such as ``.ctb``, says what the file
is and stays. The page then says **Saved as /busts/dragon.ctb**. The history and the
counts of prints follow. Nothing is ever replaced: if the name is taken there, the window says
so. What is being printed keeps its name and its place until the print is over, and so does
a folder this page is sending a file into. A file another device is sending to a folder
that is moved meanwhile is refused, and has to be sent again. If the printer does not answer, the page asks first
(**Printer not answering**), and **Save anyway** goes on: do so only if the printer is off.

**Start print** asks the question described in `Before a print starts`_, then takes you to the
home page.

If the file was sliced for a printer with another screen, the window says
**This file seems to be for another printer**, with what differs, and the
button that starts the print reads **Start print anyway**. Mariner has nothing to be told for this:
it learns the screen of your printer from the prints that completed on it.
Before the first one it says nothing, unless the model of the printer is
chosen (see `Settings: Printer`_) or ``[sdcp] resolution`` or ``xyz_size`` is
set. If you put Mariner on a printer with another screen, it may
warn wrongly until a first print completes there: start the print anyway. It warns in this window and in the question that comes before a print, not for a print started
from a slicer or on the printer's own screen.

If the model chosen says how much resin its vat holds and the print takes more,
the window says so: the vat will need topping up along the way. The print can be
started as usual.

**Delete** asks first: **Delete this file?** The file is deleted for good.
**Delete the file** does it, and the page says **benchy.ctb deleted**;
**Cancel** keeps it. A file being printed is refused. If the printer does not
answer, the page asks again (**Printer not answering**) and **Delete anyway**
goes on: the same warning as above, go on only if the printer is off.

Checking that a print holds
---------------------------

A print that comes off the plate usually does so in its first millimetres, and
the printer goes on to the end for nothing. Mariner can pause it once, early
on, for you to go and see. It is off unless you switch it on: for every print
in the settings, or for one print in the question that comes before it.

* Where: a few layers into the supports, since a pause can leave a line on
  what is being printed. Mariner finds them by the shape of the layers in the
  file: a raft, then many small sections that keep their size and carry
  something.
* When it does not pause: when it is not sure. A model printed flat on the
  plate, or whose large surfaces rise along with the supports, gets no pause,
  and the home page says so within a few minutes of the start. What cannot
  always be told from supports is small parts printed flat, 3 mm across or
  less: pins on a plate that a larger part then covers, or pegs beside a model
  on supports. Leave the box unticked for them.
* What you do: the home page says **Go and see whether the print holds on
  the plate**. If the supports hold everywhere, press **Resume**. If some are
  missing or have come off, press **Stop**. The print stays paused
  until you decide, and Mariner does not pause it again.

It is for the prints started from Mariner: from this page, or, with the
setting on, from a slicer. A print started on the printer's own screen is not
paused. Files other than ``.ctb`` are not either, and nothing is paused if
Mariner restarts in between, if the printer stops answering for half a minute
or more before the pause, or if ``[follow] enabled`` is ``false``.

The history
-----------

The page is headed **Print history**. It lists the prints that have ended,
newest first, whoever started them, and there is nothing to fill in: Mariner
writes each one down by itself. The one under way is on the home page.

* Each print gives a picture of what it printed, while its file is there: of one that was
  stopped, lit up to about where it stopped. Beside it are its file, **Completed**, **Stopped** or **Outcome unknown**
  as on the home page, the day and time it started, its duration, its layers,
  and the volume, the weight and the cost of the resin it used.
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

The page is headed **Settings** and has sixteen parts, each a line that opens when
pressed. **Upkeep** is open from the start. A change is kept when you press its button or
tick its box, and the page says so.

Settings: Upkeep
~~~~~~~~~~~~~~~~

What wears is counted here, and nothing has to be done for it.

- **Film of the vat**: the layers printed, those of prints that failed or were cancelled
  as well, since each one pulls on the film; and the hours of printing.
- **Screen**: for how long it was lit, which is what wears it: the exposure of each layer
  printed, the first ones included. Not the length of the prints.
- **Fan and charcoal filter**: for how long the fan was on, where one is set up in
  Home Assistant or is the printer's own (see :doc:`home-assistant`). While Home Assistant
  has not answered for some hours, up to when it is counted is said as well.

Each says since when it counts: what was done before is not known. Mariner begins with the
prints that its history has.

To be reminded, type after how much, and press **Save**. The number is yours to choose,
from what the maker of the part says. As a mark for the film, Anycubic says of its own
`about ten thousand layers for FEP and thirty thousand for nFEP and ACF
<https://wiki.anycubic.com/en/resin-3d-printer/common/the-fep-film-is-damaged-or-the-end-of-expected-usage-life>`_.
A gauge then shows how far it is. Once it is reached, the home page says so, with
**See the upkeep** that leads here, and the window of a file warns when the film will reach it during that print.
It is a reminder to go and look: a count does not tell what is worn, and no print is held
back. Leave it empty for no reminder.

Press **The film was changed**, **The screen was changed** or **The filter was changed**
when you have done it: that count starts again. **Take that back** undoes it. The filter has
its button once a reminder is saved for it: until then Mariner does not know that there is
one.

A program reads all this at ``GET /api/upkeep``, and says one thing at a time at
``POST /api/upkeep/film``, ``screen`` or ``filter``: ``{"changed": true}``, ``{"undo": true}``
or ``{"limit": 30000}``, in layers for the film and in hours for the others, ``null`` for no
reminder.

Settings: Printer
~~~~~~~~~~~~~~~~~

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
and an update of Mariner leaves it alone.

**Change this model** corrects a model, one that comes with Mariner too: yours is
then offered in its place. That is how to give what the vat holds, for the page to say
when a print takes more. Of the profiles that come with
Mariner, only the Saturn S's says it: 500 ml, measured by an owner on a Saturn and
not published by ELEGOO. **Remove this model** takes away what you added; one that
comes with Mariner is then as it was. **Export this profile** saves the one in use, to
pass on. How such a file is written: :ref:`Printer profiles`.

At the end, **How Mariner reaches the printer**: by its cable, or over the network for a
printer that allows it (see :ref:`Printers reached over the network`). Give the
**Address of the printer**, and the **Password of the printer** where it has one, then **Save and try** says at once whether the printer
answers. This is shown on the local network alone.

Settings: Appearance
~~~~~~~~~~~~~~~~~~~~

Each choice is made at once, marked with a check, and kept by the browser.

* **Background**: **Dark**, which it is until you choose, **Light**, or **As the device**,
  which goes from one to the other with it.
* **Colours**, for the buttons, the page you are on, the switches and the gauges:
  **Turquoise**, **Orange**, **Yellow**, **Red**, **Green**, **Rainbow**, **Bear** (the
  colours of the flag of the bear community) or **High visibility**. That last one is for
  who sees little: black and white alone, thick edges, larger letters, and what is chosen
  is underlined.
* **Brands**: colours close to those of *Elegoo*, *Anycubic*, *Phrozen*, *Prusa* and
  *Formlabs*, which have no tie with Mariner.
* **Typeface**: *Outfit, Atkinson Hyperlegible* (**Round titles, and text whose letters
  cannot be confused**), *Atkinson Hyperlegible* (**Letters drawn to be told apart, in the
  titles too**) or *OpenDyslexic* (**Weighted letters, for dyslexic readers**).

Until you choose colours, the page takes those of the printer's model, where there are
some: orange for an Elegoo Saturn, red for a Mars, green for an Anycubic Photon, and those
of the brand for a Phrozen, a Prusa or a Formlabs. If your device asks for more contrast,
the page starts with **High visibility** instead.

**Language**: *English* or
*Français*; the first time, the page uses the language of your browser if it
has it. Before signing in, the palette at the top right has the same choices.

Settings: Prints
~~~~~~~~~~~~~~~~

One box, **Pause to check that the print holds on the plate**, off to begin
with: see `Checking that a print holds`_.

Settings: Resins
~~~~~~~~~~~~~~~~

Optional: nothing about it is shown elsewhere until a resin is added. Give the **Name of
the resin** and its **Colour**, and press **Add**. The first one is taken to be in the vat.
**Resin in the vat** says which one is; change it when you fill the vat with another, here
or in the question that comes before a print. Each print keeps the name of the resin that was in the
vat when it ended: it is shown with the last print and in the history. To give a resin
another colour, add it again under the same name. **Remove** takes one off the list; the
prints made with it keep its name.

Settings: Slicers
~~~~~~~~~~~~~~~~~

Two boxes, **UVtools** and **Lychee and ChiTuBox (SDCP)**: each lets its slicers send
files and commands without the password. Untick what you do not use; see
:doc:`network-printing`. A change waits for a restart: a notice at the top
says **This change takes effect when Mariner is started again.** With it comes
the button **Restart Mariner**, which asks nothing; the button then says
**Restarting…**, the page says **Mariner is restarting. This page comes back
by itself.** and, when it is up, **Mariner is back.** A print under way goes
on; a file being sent is lost. Where Mariner is not run as a service, the page
asks you to restart it the way it was started.

Settings: Files
~~~~~~~~~~~~~~~

One box, **Do not ask when the printer does not answer**. Ticked, replacing or
deleting a file goes ahead when the printer is silent, without the question
above. A file being printed is still protected when the printer does answer.

Settings: Home Assistant
~~~~~~~~~~~~~~~~~~~~~~~~

The link to Home Assistant, for a message when a print needs you: eight fields,
**Address of Home Assistant**, **Long-lived access token**, **Notification to
use (optional)**, **Temperature sensor (optional)**, **Script to run at each
event (optional)**, **Heater to switch off after a print (optional)**, **Fan to
keep on with the printer (optional)** and **Light by the printer (optional)**. A heater adds a field, **Timer that limits
the heater**, a box, **Switch the heater on when a file arrives**, and how long it
waits for a print. A fan adds **Timer that switches the fan off** and how long it
goes on after the printer. A light that has colours adds a box, to give it the
colour of the print. **Save and try** keeps them, sends a trial message and says how it went. Once linked,
**Remove the link and its token** undoes it. From the Internet there are no
fields. See :doc:`home-assistant`.

Settings: Cameras
~~~~~~~~~~~~~~~~~

The cameras whose pictures are on the home page, each with what it sees now and
a button to remove it. To add one, choose where it is, on the network or **On
the ribbon connector of the Raspberry Pi**, fill in **Name of the camera** and
**Address of the picture**, or **Number of the camera**, and press **Add this
camera**. Below, **Timelapse of the prints** has a video made of each print:
choose the **Camera of the timelapse**, and press **Save the timelapse**. From
the Internet none of this can be changed. See :doc:`cameras`.

Settings: One-time code
~~~~~~~~~~~~~~~~~~~~~~~

Says whether a one-time code is set up; it is asked, besides the password,
from the Internet (:doc:`internet`). **Set up a one-time code** takes you
through the application of your phone. Once one is set, the buttons are
**Replace the phone** and **Remove the one-time code**. Each asks for the
password. Removing it cannot be taken back, and nobody then signs in from the
Internet with the password. From the Internet there are no buttons: the page
says **It is set up and removed from the local network alone.**

Settings: Access keys
~~~~~~~~~~~~~~~~~~~~~

Lists your access keys, each with its button **Remove**. The button **Add an
access key**, with the field **Name of the key (optional)**, shows only on the
page opened at Mariner's public name, over HTTPS; elsewhere this part says what
is missing: the name, with **Copy the command** for the one that sets it up, the
certificate, or where the name leads. The box **Only access keys from
the Internet** refuses the password there; it shows once Mariner has a public
name. Adding, removing and that box ask for the password. See
:doc:`password-and-settings`, and :doc:`internet` for the public name.

Settings: Recent sign-ins
~~~~~~~~~~~~~~~~~~~~~~~~~

A table with **When**, **What** and **Where from**, or **Nothing yet.** It is
where to look if you think someone else tried your password.

Settings: Password
~~~~~~~~~~~~~~~~~~

Three fields, **Current password**, **New password** and **Repeat the new
password**, and the button **Change the password**. Once changed, the page
says **Password changed. Other browsers were signed out.** Those browsers sign
in again with the new one. **Sign out** ends the session of this browser at
once, without asking.

Settings: Mariner's version
~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Look for a newer version**, and **Update** once there is one: see
:ref:`Updating from the page`. This part is there only where Mariner can be updated from
its page.

Settings: Computer
~~~~~~~~~~~~~~~~~~

This is the computer Mariner runs on. **Restart** and **Shut down** each ask first; **Cancel**
does nothing. The page says **The computer is restarting. This page comes back by
itself.** or **The computer is shutting down.** A computer that is shut down
cannot be started again from this page.

While a print is under way, or was when the printer stopped answering, the page says that
it would be lost, and goes on only once you tick **I accept that the print is lost**. A
printer reached over the network prints on once it was sent the whole file: nothing more
is asked then.
Neither can be done while Mariner is being updated. From the Internet, there are no
buttons, and the page says **The computer is shut down or restarted from the local network
alone.**, unless ``host_commands`` is turned on in the configuration file
(:doc:`internet`).

Settings: Diagnostics
~~~~~~~~~~~~~~~~~~~~~

What Mariner knows of the printer and of the computer it runs on, to see why
the printer does not answer or refuses a file: the version of Mariner; the
model, the system and the power supply of the computer (**Under-voltage: use a
power supply made for the Raspberry Pi.** when it is under voltage at that
moment, **No under-voltage right now** when it is not: the value is the one of
the moment, and a drop in the past is not kept); the serial port
and whether it opened; what the printer was last seen doing and its firmware;
the free space of the drive of the files and of the folder uploads wait in. It
ends with two tables, **Last exchanges with the printer** and **Last problems
Mariner noted**, or **None since Mariner started.** A command sent without
waiting for an answer, such as a restart of the printer, shows as **(sent;
none expected)**.

It is read when the page opens, and again when you press **Read again**; the
page says when. Nothing is asked of the printer for it while Mariner knows that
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
