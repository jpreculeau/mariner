Home Assistant
==============

`Home Assistant <https://www.home-assistant.io/>`_ is a home automation
program that runs on a computer of yours. Linked to it, Meepearl can send a message to
your phone when a print needs you, note the temperature during each print, switch a heater
off after it, keep a fan on with the printer, have a light follow the print, and start your
own automations: each works once you have named what it uses in the settings. The heater, the fan and the light each get a switch on the home page. The link
is optional, and off until you set it up: Meepearl sends nothing before that.

.. contents:: On this page
   :local:
   :depth: 2

What you are told
-----------------

A message is sent when there is something to do, and when a print that waited begins:

- a file that arrived needs a look before it is printed: it cannot be
  read, it is for another printer, it is too tall or takes more resin than the
  vat holds, part of it is damaged, or a layer has nothing on it (see
  :ref:`help-file`). Once for each arrival;
- a print is finished, and can be taken off the plate;
- a print that was set for later, or that waited for the right temperature or for the
  resin to be stirred, has begun;
- a print that waited, or whose file was sent to the printer first, was not started;
- a print stopped before its end, other than from Meepearl's page or a slicer;
- a print was paused for you to check that it holds on the plate (see
  :doc:`screens`), or that pause was not made and the print goes on;
- a camera, if you chose one for that, sees nothing growing under the plate any more. Once for
  each print (see :ref:`help-not-growing`);
- the printer has not answered for two minutes in the middle of a print;
- the supply of the computer Meepearl runs on weakened during a print, which can fail for it.
  Once for each print (see :ref:`help-under-voltage`);
- the heater, if you named one, does not say that it is off;
- the fan, if you named one, does not say that it is on while the heater is in
  use or a print is under way;
- a robot, if you set one up, could not be asked after a print, did not manage, or does not
  say that it is done (see :doc:`robots`).

The message names the file, or the robot. It goes from Meepearl to Home Assistant, which
sends it on in its own way: to the application on a phone, through the services
of the phone's maker.

.. _help-home-assistant-link:

Setting it up
-------------

#. In Home Assistant, make a user for Meepearl under **Settings**, **People**,
   **Users**: not an administrator, and with local access only.
#. Signed in as that user, open its profile, then **Security**, and make a
   long-lived access token. Copy it: it is shown once.
#. Find the name of the notification to use, for example ``notify.my_phone``.
   Both kinds are taken: a notification entity, and an older action such as
   ``notify.mobile_app_my_phone``.
#. In Meepearl's settings, under **Home Assistant**, fill in the address, the
   token and the notification, and press **Save and try**. A trial message
   should reach you.

An address with no scheme and no port, such as ``homeassistant.local``, is
taken as ``http://homeassistant.local:8123``. Over ``http://`` the token goes
to an address of the local network alone (see :ref:`What is local`); any other
needs ``https://``, with a certificate this computer recognises. If your Home
Assistant answers on the usual port of the web rather than on 8123, write the
address whole: ``http://homeassistant.local`` is taken as it is.

The link is set up from the local network only. **Remove the link** undoes it, after a
confirmation: the address, the token and the names are erased. The token stays valid in Home
Assistant until you delete it there.

How warm it was
---------------

Resin prints badly in the cold. Name a temperature sensor of Home Assistant in
the settings, for example ``sensor.workshop_temperature``, and Meepearl reads it
every minute while a print is under way, never otherwise. The lowest and the
highest are shown with the print, on the home page and in the history. They are
those of the air around the sensor, not of the resin.

Degrees are shown as the sensor gives them, Celsius or Fahrenheit. When it says nothing, as
with an empty battery, nothing is noted, and the print goes on all the same. **Save and try**
says what it reads.

The heater
----------

.. warning::

   Meepearl is not a safety device, and neither is Home Assistant. A program
   stops, a network fails, a plug stays stuck on. Whatever heats the printer
   must be made to be left on unattended, with a thermostat and a protection
   against overheating of its own that depend on neither, on a plug that can
   carry it. Keep it away from resin and alcohol, with a smoke detector nearby.

Name the plug of the heater in the settings, for example
``switch.printer_heater``, and Meepearl has it switched off when a print is over:
finished, stopped, or ended without Meepearl seeing how. It is also switched off
when the printer has not been seen printing for two minutes. It is not switched
on again by itself during a print. Meepearl asks until the plug says it is off;
if it still does not after three times, you are told, provided a notification
or a script is named.

Until a print begins, Meepearl leaves alone a plug that you switch on by hand in Home
Assistant.

The timer that limits it
~~~~~~~~~~~~~~~~~~~~~~~~

If Meepearl stops during a print, nothing asks for the heater to be switched off any more.
So the heater needs a Home Assistant timer. While the heater is wanted, Meepearl starts that
timer for 20 minutes, and again every 5 minutes. Once it no longer does, the timer runs out
and Home Assistant switches the heater off by itself. Add that part yourself, in
``configuration.yaml``, with your own names:

.. code-block:: yaml

   timer:
     printer_heater:
       duration: "00:20:00"

   automation printer_heater:
     - alias: "Printer heater: off when the timer runs out"
       triggers:
         - trigger: event
           event_type: timer.finished
           event_data:
             entity_id: timer.printer_heater
       actions:
         - repeat:
             sequence:
               - action: switch.turn_off
                 continue_on_error: true
                 target:
                   entity_id: switch.printer_heater
               - delay: "00:01:00"
             until: >-
               {{ is_state('switch.printer_heater', 'off')
                  or is_state('timer.printer_heater', 'active') }}
     - alias: "Printer heater: limited again after a restart"
       triggers:
         - trigger: homeassistant
           event: start
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_heater

The word after ``automation`` keeps these apart from the automations you have
already, which stay as they are. Restart Home Assistant for them to take effect.

The first one asks again every minute until the plug says that it is off, so that a plug
out of reach for a moment is not left on. It stops if the timer is started again meanwhile.

The second one covers a restart of Home Assistant, which forgets a running timer. The
heater is then switched off 20 minutes after each restart of Home Assistant, even if you
switched it on by hand, unless Meepearl sees a print.

Try it before relying on it. In Home Assistant, switch the heater on, then start
the timer for ten seconds from the developer tools: the heater must go off.
Meepearl can see that the timer runs, not that the automation is there.

If you want a limit as well when the heater is switched on by hand in Home
Assistant, or at the plug, add this one. It leaves alone what Meepearl switches on,
whose timer runs already:

.. code-block:: yaml

   automation printer_heater_limit:
     - alias: "Printer heater: an hour at most when switched on by hand"
       triggers:
         - trigger: state
           entity_id: switch.printer_heater
           to: "on"
       conditions:
         - condition: state
           entity_id: timer.printer_heater
           state: idle
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_heater
           data:
             duration: "01:00:00"

Switching it on when a file arrives
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Switch the heater on when a file arrives** is a separate choice, off by default. The heater
is then on while you get the printer ready, and is switched off if no print has begun after a
time you set: 60 minutes by default, from 5 to 240. It is not switched on if the timer does not
run, nor during a print. Each file that arrives starts that time again. While the resin is
stirred before a print (see :ref:`help-stir-first`), the heater stays on until that is done,
and a few minutes more.

Tick it only if the heater can safely come on while nobody is there: whoever
sends a file to Meepearl switches it on.

If Meepearl restarts while it waits for a print, the heater is switched off a few
minutes later.

Printing once it is warm enough
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Where a sensor is named, you can tick **Wait for the right temperature before printing** in
the settings; it is off by default. You then set the temperatures you print at, 22 to 35 °C
by default, and for how many minutes they must hold, 5 by default. What is measured is the
air: resin warms up more slowly.

Nothing changes when it is warm enough: a print starts at once. When it is not, the
page asks what to do:

- **Heat, then print**: Meepearl switches the heater on, and starts the print by itself
  once the temperature has been right for long enough. Without a heater the button is
  **Wait, then print**. Make sure first that the plate is clear, the vat filled and the
  cover closed: Meepearl cannot see them, and the printer starts with nobody next to it.
- **Print now**: whatever the temperature. It is the only choice offered when it is too hot,
  when the sensor says nothing, and from the Internet.

The home page shows the print that waits, with **Give up** and **Print now**. One print
waits at a time, for as long as the heater may stay on for a print, and never for more
than an hour, besides the time that the resin is stirred if that was asked. From the
Internet, a print that waits for the resin to be stirred can only be given up.

Whenever Meepearl is not sure, it does not start the print. A message tells you so, and
the home page says why:

- it got too hot, or the temperature was not reached, or not held, in time;
- the sensor, the printer or the heater did not answer, three times in a row;
- the file was replaced, moved or deleted, or these settings were changed;
- the heater was switched off, from here or elsewhere, or another print was started;
- Meepearl was stopped: a print that waited is never started after that.

Meepearl does not try again, and a heater switched on for that print is switched off, unless
another print is under way.

This applies to prints started from the page: a slicer that starts a print does so at once.
A print can be made to wait from the local network only.

While a print drips
~~~~~~~~~~~~~~~~~~~

Warm resin runs better. When you ask for a print to drip (see :doc:`screens`), **Heat
meanwhile. The heater is switched off when it is over.** is ticked by default; the page
remembers what you chose. The heater is then on for as long as the plate vibrates, its timer
is started first, and the fan goes with it. It goes off within a minute or so once that is
over or you stop the plate, and up to two minutes after the print itself has ended, unless it
is wanted for something else. If it cannot be switched on, the plate vibrates all the same,
and the page says so.

What the printer has of its own
-------------------------------

Some printers have a heater, a fan or a light of their own, and look after them
themselves. Tick them under **What the printer has of its own** when you add or change the
model of your printer (see :doc:`screens`): nothing is then asked about them here. Meepearl
does not switch them: there is no documented way to do it, and nothing would switch such a
heater off if Meepearl stopped.

The fan
-------

Name the plug of what draws the fumes away, for example ``switch.printer_fan`` (a
``fan.`` entity does as well), and Meepearl has it switched on when something
begins: the printer answers, the heater goes on, a print starts. If it does not say
that it is on, it is asked three times.

Meepearl never switches it off on its own: Meepearl may be powered by the printer, and go off
with it. A Home Assistant timer does it instead, which Meepearl starts again every 5 minutes
for as long as the printer answers or the heater is in use. Once the printer is off, the
timer runs out, and Home Assistant switches the fan off. You set how long that takes, from 5
to 240 minutes, 30 by default; the fan can run for up to 5 minutes more. A cable that is
loose for a moment changes nothing.

This timer is required, and separate from the heater's. Add it to ``configuration.yaml``,
with your own names. If there is a ``timer:`` there already, add ``printer_fan`` under
it: that key can appear only once.

.. code-block:: yaml

   timer:
     printer_fan:
       duration: "00:35:00"

   automation printer_fan:
     - alias: "Printer fan: off when the timer runs out"
       triggers:
         - trigger: event
           event_type: timer.finished
           event_data:
             entity_id: timer.printer_fan
       actions:
         - repeat:
             sequence:
               - action: homeassistant.turn_off
                 continue_on_error: true
                 target:
                   entity_id: switch.printer_fan
               - delay: "00:01:00"
             until: >-
               {{ is_state('switch.printer_fan', 'off')
                  or is_state('timer.printer_fan', 'active') }}
     - alias: "Printer fan: limited again after a restart"
       triggers:
         - trigger: homeassistant
           event: start
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_fan

Switched off by hand, the fan stays off until something else begins: another
print, the heater, the printer switched on again after two minutes off, or Meepearl
started again while the printer is on.

If something else already switches your fan along with the printer, such as the
application of the maker of the plug, keep one of the two: the first to say off
would switch it off under the other.

The light
---------

Name a light by the printer, for example ``light.printer_strip``, and the home page
has a switch for it. A lamp on a plug (``switch.``) does as well.

For a light with colours, a box in the settings, unticked by default, has it take the
colour of the print:

- **amber** while the print goes on;
- **red** when the printer needs you: the print is paused, it stopped before its
  end, or the printer has not answered for two minutes in the middle of it;
- **green** once it is finished.

A second box then has it take a colour close to that of the resin in the vat, in the place
of amber (see :doc:`screens`). Red and green keep their
meaning: a red resin gives a reddish orange, a green one a yellowish green. A blue, violet,
white, grey or black resin leaves the light amber, for the reason below.

The end is shown for half an hour. The light is then put back as it was before the
print, off or with its own colour. Switch it off or give it another colour meanwhile,
and Meepearl leaves it alone until the next print. The light follows the print within 10
seconds.

None of these colours has blue in it, and none is white: the resin for these printers
hardens in violet light, and what hardens it takes in much less of the light of longer
wavelengths. Keep the lid on all the same.

After a restart, Meepearl no longer knows how the light was: a print under way then usually
ends with the light off, and a light that showed the end of a print stays as it is until you
change it. Nor does it restore an effect, or the light if you remove the link during a
print.

If Meepearl is powered by the printer, it goes off with it, and the light stays as it
is. This automation of Home Assistant switches it off then, with your own names:

.. code-block:: yaml

   automation printer_light:
     - alias: "Printer light: off with the printer"
       triggers:
         - trigger: state
           entity_id: switch.printer
           to: "off"
       actions:
         - action: light.turn_off
           target:
             entity_id: light.printer_strip

.. _help-switches:

The switches on the home page
-----------------------------

Once a heater, a fan or a light is named, the home page has a part headed **Equipment**, with
a switch for each. A switch shows what Home Assistant says of the plug, whoever switched
it, not what was just asked for; next to it, when it will go off, and the temperature if a
sensor is named. A plug that says nothing is **Not known**, with a button
to switch it on and one to switch it off.

- **The heater, on**: its timer is started first, and it is not switched on unless
  that timer runs. It goes off at the end of the print, or if none has begun after
  the time you set (60 minutes by default). The fan goes on with it. From the
  Internet, you are asked to confirm.
- **The heater, off**: at once, whatever its timer does, during a print as well. It is
  asked until the plug says that it is off, and Meepearl does not switch it on again
  during that print.
- **The fan, on**: its timer is started too, so that it does not stay on for good. If
  the timer does not start, the fan goes on all the same, and the page says so.
- **The fan, off**: you are asked to confirm while a print is under way or the heater
  is on.
- **The light**: on or off, with no question asked.

Home Assistant is asked only while the page is open and in view, every 10 seconds,
once for all those who look. Meepearl takes no name from the page: only what is set
up can be switched. Unlike the link itself, the switches work from the Internet too,
for whoever is signed in.

.. _help-events:

Your own automations
--------------------

A script of Home Assistant, named in the settings, is run at every event, with
two variables: ``meepearl_event`` and ``meepearl_file``, the name of the file.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - ``meepearl_event``
     - When
   * - ``file_received``
     - A file arrived, from the page, a slicer or the shared folder.
   * - ``file_to_see``
     - A file that arrived is to be looked at before it is printed. Once for each arrival. See :ref:`help-file`.
   * - ``print_started``
     - A print began, wherever it was started from.
   * - ``print_launched``
     - A print that was set for later, or that waited until it was warm enough or until the resin was stirred, was started by Meepearl.
   * - ``print_not_launched``
     - A print that waited, or whose file was sent to the printer first, was not started. The home page says why.
   * - ``print_finished``
     - It reached its end.
   * - ``print_stopped``
     - It stopped before its end, whoever stopped it.
   * - ``print_ended``
     - It is over, and Meepearl did not see how: it was off, for instance.
   * - ``check_pause``
     - It was paused for its hold on the plate to be checked.
   * - ``check_missed``
     - It was to be paused for that, was not, and goes on. If Meepearl was restarted meanwhile, this is not told.
   * - ``print_not_growing``
     - A camera sees nothing growing under the plate any more. The print goes on, and the camera can be wrong. Once for each print. See :ref:`help-not-growing`.
   * - ``printer_silent``
     - The printer no longer answers in the middle of a print.
   * - ``under_voltage``
     - The supply of the computer Meepearl runs on went under voltage during a print. Once for each print. See :ref:`help-under-voltage`.
   * - ``heater_not_off``
     - The heater was asked to switch off, and does not say that it did. There
       is no file.
   * - ``fan_not_on``
     - The fan was asked to switch on, for the heater or a print, and does not
       say that it did. There is no file.
   * - ``robot_not_done``
     - A robot could not be asked after a print, did not do what it was to do, or does not say that it did. In
       place of the file there is its name. See :doc:`robots`.

For instance, in ``scripts.yaml``, a script that switches a lamp on when a print
is finished:

.. code-block:: yaml

   printer:
     mode: queued
     sequence:
       - if: "{{ meepearl_event == 'print_finished' }}"
         then:
           - action: light.turn_on
             target:
               entity_id: light.workshop

With ``mode: queued``, two events that come close together both run. **Save and
try** checks that the script exists, and does not run it.

An event can come late, or not at all: when Home Assistant cannot be reached,
Meepearl tries again after 10 seconds, then after 60, then gives up. Nothing
that must be safe can rest on it alone.

What Meepearl does with it
--------------------------

Meepearl calls Home Assistant's `REST API
<https://developers.home-assistant.io/docs/api/rest/>`_ with the token: this link needs
no other program on either side. :doc:`MQTT <mqtt>` is another link: it needs a broker besides Home
Assistant, and only tells what the printer does.

The only actions called are the notification, ``script.turn_on`` for the script and for those
of :doc:`robots <robots>`, ``switch.turn_on`` and ``switch.turn_off`` for the heater,
``homeassistant.turn_on`` and ``homeassistant.turn_off`` for the fan and for the switch of the
light, ``light.turn_on`` and ``light.turn_off`` for a light that follows the print, and
``timer.start`` and ``timer.cancel`` for their timers. Meepearl reads only what is named in
the settings. It does not fire events of Home Assistant's own, which would take an
administrator's token.

The token is kept in ``home_assistant.json``, in the folder Meepearl keeps its
password in, which its account alone can read. It is not shown again, nor
written in the log, and it is forgotten when the address changes.

A print never waits for Home Assistant. All of this, except the arrival of a file, requires
prints to be followed: see ``[follow] enabled`` and ``[sdcp] history_enabled`` in
:doc:`configuration`.
