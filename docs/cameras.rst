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
go and see the printer all the same, and nothing is started, paused or stopped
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

Who can see and change them
---------------------------

Anyone who is signed in sees the pictures and the videos, from the Internet too
if you opened Meepearl to it. Mind what else the camera sees.

Only someone signed in, on the local network, can add or remove a camera or set
the timelapse, because Meepearl then fetches the addresses it was given. Four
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
