Cameras
=======

Mariner can show a picture of the printer on its dashboard, from one or more
cameras, so that you see how a print goes without walking to it. Cameras are
optional: until you add one, nothing is taken and nothing is asked of any
device.

.. contents:: On this page
   :local:
   :depth: 2

What you see
------------

Each camera has its picture on the dashboard, with its name and the time it
was taken. The picture is renewed every 20 seconds for as long as somebody has
the page open; half a minute after the last look, Mariner stops taking
pictures and forgets those it has. Only the last one of each camera is held:
none is saved, and none is sent anywhere but to the page.

It is a picture from time to time, not a video. Taking it never holds up the
print, nor the page: it is done apart, one camera after the other, and with
the lowest claim on the computer.

A camera that gives no picture says why in its place, and is tried again at
the next turn.

A camera on the ribbon connector
--------------------------------

This is a camera module plugged into the camera connector of the Raspberry Pi.
A Raspberry Pi Zero has a small connector of 22 contacts: it takes a cable
sold for it, not the one that comes with most camera modules.

#. Shut the computer down and unplug its power supply, then plug the ribbon in
   at both ends. Start it again.
#. Install the camera tool of Raspberry Pi OS, if it is not there:

   .. code-block:: console

      $ sudo apt install rpicam-apps-lite

#. Check that the camera is seen:

   .. code-block:: console

      $ rpicam-still --list-cameras

#. In **Settings**, **Cameras**, choose **On the ribbon connector of the
   Raspberry Pi**, give the camera a name, and add it. The number is 0 unless
   several cameras are plugged in: it is the one the command above shows.

The package lets Mariner's account use the camera. On an installation made by
hand, add that account to the group ``video`` and restart Mariner.

A camera on the network
-----------------------

This is any device or program that gives a single picture, in JPEG, at an
address: many network cameras do, as do programs such as motion or
mjpg-streamer. In **Settings**, **Cameras**, choose the network, give the
camera a name and that address, for example
``http://camera.local/picture.jpg``. Open the address in a browser first: it
has to show one still picture, not a page nor a video.

- The picture has 4 MB at most, and comes within 15 seconds.
- An address outside your local network has to begin with ``https://``.
- An address that sends on to another is not followed: give the last one.
- A name and a password before the host (``http://name:password@...``) are not
  taken. A password after ``?`` is: Mariner then keeps it for its own account
  alone, does not show it again and does not write it in its log.

Who can see and change them
---------------------------

The pictures are shown to whoever is signed in, from the Internet too if you
opened Mariner to it. Think of what else the camera sees.

Cameras are added and removed from the local network alone, by who is signed
in, as Mariner then asks the addresses it was given. There are four at most.
To change one, remove it and add it again.

When there is no picture
------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - What the page says
     - What to do
   * - The Raspberry Pi sees no camera.
     - Check both ends of the ribbon, the computer shut down and unplugged,
       and which way the contacts face. ``rpicam-still --list-cameras`` has to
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
     - It may be busy or far from the Wi-Fi: it is tried again by itself. If
       it goes on, choose a smaller picture in the camera.
   * - The camera gave an error.
     - Check the address. For a camera on the ribbon, check that no other
       program is using it.
