Cameras
=======

Meepearl can show a picture of the printer on its home page, from one or more
cameras, so that you see how a print is going without walking over to it.
Cameras are optional: until you add one, Meepearl takes no picture and contacts
no device.

.. contents:: On this page
   :local:
   :depth: 2

What you see
------------

Each camera has its picture on the home page, with its name and the time it
was taken. The picture is refreshed every 10 to 20 seconds while somebody has
the page open; half a minute after the last look, Meepearl stops taking
pictures and discards those it has. Only the latest picture of each camera is
held: none is saved, unless you ask for `A timelapse of each print`_, and none
is sent anywhere but to the page.

It is an occasional picture, not a video. Taking it never holds up the print
or the page: it is done separately, one camera after the other, at the lowest
priority.

When a camera gives no picture, the reason is shown in its place, and Meepearl
tries again on the next round.

When the printer stops answering during a print, the home page also says what
the pictures suggest, a few minutes after you open it:

* **The camera sees something move**, and when it last did: the print seems to
  go on.
* **The camera has seen nothing move since** a time: it can be a long layer, as
  the first ones are. After a quarter of an hour, if the picture shows the plate,
  the print has probably stopped.
* **The camera cannot tell whether something still moves**: it is too dark, the
  light changes too much, or the pictures are too few or always the same.

This is only a hint, drawn from what differs between one picture and the next:
go and see the printer all the same. Meepearl starts, pauses or stops nothing
because of it. If the camera stamps the time on its pictures, switch that off
in its settings: large digits can pass for movement. The pictures are compared
in your browser, while the page is open. This has not been tried on a real
print yet.

Point the camera at the printer alone. In the European Union, a camera that also shows
people other than your household, in a shared workshop or in the street, falls
under the rules on personal data: tell them that it is there, and do not keep
pictures of them.

A camera on the ribbon connector
--------------------------------

This is a camera module plugged into the camera connector of the Raspberry Pi.
A Raspberry Pi Zero has a smaller connector, with 22 contacts: it needs the
cable sold for it, not the one supplied with most camera modules.

#. Shut the Raspberry Pi down and unplug its power supply, then plug the
   ribbon in at both ends and start it again.
#. Install the camera tool of Raspberry Pi OS, if it is not there:

   .. code-block:: console

      $ sudo apt install rpicam-apps-lite

#. Check that the camera is seen:

   .. code-block:: console

      $ rpicam-still --list-cameras

#. In **Settings**, **Equipment**, **Cameras**, choose **On the ribbon connector of the
   Raspberry Pi**, give the camera a name, and add it. The number is 0 unless
   several cameras are plugged in: it is the one the command above shows. If it is mounted
   upside down, tick **The camera is upside down**: its picture is then turned the right way
   up.

The package lets Meepearl's account use the camera. On an installation made by
hand, add that account to the group ``video`` and restart Meepearl.

A camera on the network
-----------------------

Any device or program that serves a single JPEG picture at an address will do:
many network cameras, and programs such as motion or mjpg-streamer. In
**Settings**, **Equipment**, **Cameras**, choose the network, and give the
camera a name and that address, for example
``http://camera.local/picture.jpg``. Open the address in a browser first: it
has to show one still picture, not a page or a video.

- The picture must be 4 MB at most, and arrive within 15 seconds.
- An address outside your local network has to begin with ``https://``.
- Redirections are not followed: give the final address.
- A name and a password before the host (``http://name:password@...``) are not
  accepted. A password after ``?`` is: Meepearl then keeps it for its own
  account alone, does not show it again and does not write it in its log.

A timelapse of each print
-------------------------

One of the cameras can take the pictures of a timelapse: a short video in which
the print grows. It is off until you choose the camera. In **Settings**, **Equipment**,
**Cameras**, under **Timelapse of the prints**, choose the **Camera of the
timelapse** and the **Length of the video, in seconds** (15 by default), and
save. The videos are made by a program that you install once:

.. code-block:: console

   $ sudo apt install ffmpeg

After that, there is nothing to do. During each print, a picture is taken every
few layers, as many as the chosen length requires, with the plate at the top of
its lift, so that the model is visible and stays in the same place. The print
is neither paused nor slowed down. If the printer does not report how high its
plate is, the pictures are taken all the same, wherever the plate is. If
Meepearl cannot read the file of a print, one is taken every 30 seconds,
whatever the length chosen.

Once the print is over and no other is under way, the video is made. That takes
a few minutes on a small Raspberry Pi. The video is checked, then the pictures
are removed. **See the video** shows it, in the history and on the home page
with the last print, and **Keep the video** saves it on your own device. A
stopped print gets its video too, if it has at least ten pictures.

- **Room.** The pictures of a print take some 100 MB on the drive for a video of 15
  seconds, and four times that for one of 60, until it is made. A video takes 1 MB for
  each second at most, and ``ffmpeg`` itself some 400 MB. With less than 500 MB left, no
  more pictures are taken, and the video is made of those there are.
- **How long videos are kept.** As long as their print is in the history: the
  latest 50 prints, unless ``[sdcp] history_limit`` says otherwise (see
  :doc:`configuration`). Keep elsewhere those you care about.
- **Speed.** The plate stays up for a moment only: a camera that gives its picture
  in less than a second shows the model at the same height each time.
- **Light.** The camera needs to see through the lid, or be under it, and some
  light that does not cure the resin.
- Meepearl has to follow the prints, as it does unless ``[follow] enabled`` or
  ``[sdcp] history_enabled`` is ``false``.

.. _help-not-growing:

A warning when a print no longer grows
--------------------------------------

One of the cameras can watch for a print that came off the plate. When it sees nothing
growing under the plate any more, the home page says **The camera sees nothing growing under
the plate**, and Home Assistant, MQTT and Apple's Home are told (event ``print_not_growing``,
see :ref:`help-events`), once for each print. It is only a warning: the print goes on,
and Meepearl neither pauses nor stops anything for it. Go and see, then press **Pause** or
**Stop** yourself if it did come off. **Seen** puts the warning away.

.. note::

   Not tried on a real print yet: only on drawn pictures.

It is off until you choose the camera. In **Settings**, **Equipment**, **Cameras**, under
**Warning when a print no longer grows**, choose the **Camera that watches the prints**, and
press **Save the watching camera**. It needs ``ffmpeg``, as the timelapse does. The same camera
can serve both.

As a print begins, while the plate is still high, Meepearl takes a picture of the empty place.
Then, each time 4 mm more are printed, but never less than 3 minutes after the one before, it
takes one with the plate at the top of its lift, and looks for what is empty under the plate. At
the top of a lift, what is lowest of a model that holds is always at the same height. Without
the model, the empty place grows as the plate climbs: once it has grown by 6 % of the height of
the picture, in three pictures in a row, you are told. That is some 10 to 15 mm of print after a
loss in the middle of a tall model. The pictures are compared on Meepearl's computer, and none
is kept for that.

**The beginning is not covered.** Nothing is concluded before 45 mm are printed without a layer
too thin to be seen:

- a print that comes off before that is told of later, at about 60 mm at the
  earliest, and up to 115 mm in drawn pictures;
- one lower than about 60 mm is not watched, and the settings say so;
- after supports or other thin layers, the 45 mm begin anew;
- so they do once the print, or what is wide of it, is more than 10 mm within where it was on
  one side or at one corner: a part that ends before another one, or a model that narrows. What
  comes off after that is told of later, and not at all if the print goes on narrowing or ends
  before.

The reason is that a camera a little above the vat first sees the edge of the plate hide the
model, and climb as if nothing were there; then the vat hides the lowest layers, and thin
supports come out of it long after they were printed. A part that ends before the one behind it
leaves such an empty place too. For the beginning, where most prints come off, have the print
paused to see that it holds: see :ref:`help-holds`.

The camera has to:

- stand still and upright, level with the top of the vat, and see the plate from there up to
  100 mm at least;
- if it has to be higher, be less high above the vat than a third of its distance to the middle
  of the plate, and face a long side of the plate, neither a short one nor a corner;
- see the printer in the same light from beginning to end: the lid closed before the print
  starts, no daylight that comes and goes;
- see the resin against something of another colour.

What it does not see, or sees wrongly:

- one model out of several that came off, as long as another is there;
- a loss before the 45 mm above, and anything in layers without a part of 5 mm at least, both
  ways: these are the thin ones;
- a model that lies in the vat and hides the empty place, or that hangs askew under the plate;
- **a camera that looks down from higher than that, or from another side, can give a wrong
  warning**: the nearest edge of the plate hides what is far behind for longer than the 45 mm;
- **a resin of the colour of what is behind it, or almost as clear as glass, can give a wrong
  warning**: to the camera, nothing is there.

When in doubt, Meepearl does not warn. That there is no warning does not mean that all is well.
Under the choice of the camera, the settings say whether the print under way is compared with
its first picture, or why it cannot be:

- it had begun before the camera was chosen, or before Meepearl started;
- the plate was lower than 60 mm when it began, or the printer does not say how high it is;
- it is too low, as said above;
- Meepearl cannot read the layers of its file;
- the camera gives no picture, or none with the plate at the top;
- Meepearl's computer could not read the picture, for want of memory for instance;
- there is too little light, or the picture is too unlike the first one.

Who can see and change them
---------------------------

Anyone who is signed in sees the pictures and the videos, from the Internet too
if you opened Meepearl to it. Mind what else the camera sees.

Only someone signed in, on the local network, can add or remove a camera, set
the timelapse or choose the camera that watches the prints, because Meepearl then fetches the addresses it was given. Four
cameras at most. To change one, remove it and add it again.

.. _help-no-picture:

When there is no picture
------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - What the page says
     - What to do
   * - The Raspberry Pi sees no camera.
     - Check both ends of the ribbon, with the Raspberry Pi shut down and
       unplugged, and which way the contacts face. ``rpicam-still --list-cameras`` has to
       show the camera.
   * - The camera tool is missing.
     - Install ``rpicam-apps-lite``, as above.
   * - The camera cannot be reached.
     - Check that it is on, and open its address in a browser on the same
       network.
   * - What comes from this address is not a JPEG picture.
     - The address is that of a page or of a video. Look in the camera's manual
       for its address of a still picture, often called *snapshot*.
   * - The camera asks for a password.
     - Give an address that needs none, or that holds it after ``?`` if the
       camera takes it there.
   * - The camera did not finish its answer in time.
     - It may be busy or far from the Wi-Fi: Meepearl tries again by itself.
       If it keeps happening, choose a smaller picture in the camera's settings.
   * - The camera gave an error.
     - Check the address. For a camera on the ribbon, check that no other
       program is using it.
