Home Assistant
==============

`Home Assistant <https://www.home-assistant.io/>`_ is a home automation
program that runs on a computer of yours. Linked to it, Mariner has it send a
message to your phone when a print needs you, can note how warm it is during
each print, can have a heater switched off after it, and can start your own
automations. The link is optional, and off until you set it up: Mariner sends
nothing before that.

.. contents:: On this page
   :local:
   :depth: 2

What you are told
-----------------

A message is sent only when there is something to do:

- a print is finished, and can be taken off the plate;
- a print stopped before its end, other than from Mariner's page or a slicer;
- a print was paused for you to see that it holds on the plate (see
  :doc:`screens`);
- the printer has not answered for two minutes in the middle of a print;
- the heater, if you named one, does not say that it is off.

The message names the file. It goes from Mariner to Home Assistant, which
sends it on in its own way: to the application on a phone, through the services
of the phone's maker.

Setting it up
-------------

#. In Home Assistant, make a user for Mariner under **Settings**, **People**,
   **Users**: not an administrator, and with local access only.
#. Signed in as that user, open its profile, then **Security**, and make a
   long-lived access token. Copy it: it is shown once.
#. Find the name of the notification to use, for example ``notify.my_phone``.
   Both kinds are taken: a notification entity, and an older action such as
   ``notify.mobile_app_my_phone``.
#. In Mariner's settings, under **Home Assistant**, fill in the address, the
   token and the notification, and press **Save and try**. A trial message
   should reach you.

An address with no scheme and no port, such as ``homeassistant.local``, is
taken as ``http://homeassistant.local:8123``. Over ``http://`` the token goes
to an address of the local network alone (see :ref:`What is local`); any other
needs ``https://``, with a certificate this computer recognises.

This is set up from the local network alone. **Remove the link and its token**
undoes it. The token goes on being good in Home Assistant until you delete it
there.

How warm it was
---------------

Resin prints badly in the cold. Name a temperature sensor of Home Assistant in
the settings, for example ``sensor.workshop_temperature``, and Mariner reads it
every minute while a print is under way, never otherwise. The lowest and the
highest are shown with the print, on the dashboard and in the history. They are
those of the air where the sensor is, not of the resin.

The sensor gives degrees, Celsius or Fahrenheit, and they are shown as it gives
them. When it says nothing, as with an empty battery, nothing is noted, and the
print goes on just the same. **Save and try** says what it reads.

The heater
----------

.. warning::

   Mariner is not a safety device, and neither is Home Assistant. A program
   stops, a network fails, a plug stays stuck on. Whatever heats the printer
   must be made to be left on unattended, with a thermostat and a protection
   against overheating of its own that depend on neither, on a plug that can
   carry it. Keep it away from resin and alcohol, with a smoke detector nearby.

Name the plug of the heater in the settings, for example
``switch.printer_heater``, and Mariner has it switched off when a print is over:
finished, stopped, or ended without Mariner seeing how. It is also switched off
when the printer has not been seen printing for two minutes. It is not switched
on again by itself during a print. Mariner asks until the plug says it is off;
if it still does not after three times, you are told, provided a notification
or a script is named.

Mariner leaves alone a plug that you switch on by hand, until a print begins.

The timer that limits it
~~~~~~~~~~~~~~~~~~~~~~~~

If Mariner stops during a print, nobody asks for the heater to be switched off.
So a timer of Home Assistant is needed with it. While the heater is wanted,
Mariner starts that timer for 20 minutes, and again every 5 minutes. Once it no
longer does, the timer runs out and Home Assistant switches the heater off by
itself. That part is yours to add, in ``configuration.yaml``, with your own names:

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
         - action: switch.turn_off
           target:
             entity_id: switch.printer_heater
     - alias: "Printer heater: limited again after a restart"
       triggers:
         - trigger: homeassistant
           event: start
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_heater

The word after ``automation`` keeps these apart from the automations you have
already, which stay as they are. Restart Home Assistant for them to count.

The second automation is for a restart of Home Assistant, which forgets a timer
that was running. The heater is then switched off 20 minutes after each restart
of Home Assistant, even one you switched on by hand, unless Mariner sees a print.

Try it before relying on it. In Home Assistant, switch the heater on, then start
the timer for ten seconds from the developer tools: the heater must go off.
Mariner can see that the timer runs, not that the automation is there.

Switching it on when a file arrives
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Switch the heater on when a file arrives** is a choice of its own, off to begin
with. The heater is then on while you get the printer ready, and is switched off
if no print has begun after a time you set: 60 minutes, or from 5 to 240. It is
not switched on if the timer does not run, nor during a print. Each file that
arrives begins that time again.

Tick it only if the heater can safely come on while nobody is there: whoever
sends a file to Mariner switches it on.

If Mariner restarts while it waits for a print, the heater is switched off a few
minutes later.

Your own automations
--------------------

A script of Home Assistant, named in the settings, is run at every event, with
two variables: ``mariner_event`` and ``mariner_file``, the name of the file.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - ``mariner_event``
     - When
   * - ``file_received``
     - A file arrived, from the page or a slicer.
   * - ``print_started``
     - A print began, wherever it was started from.
   * - ``print_finished``
     - It reached its end.
   * - ``print_stopped``
     - It stopped before its end, whoever stopped it.
   * - ``print_ended``
     - It is over, and Mariner did not see how: it was off, for instance.
   * - ``check_pause``
     - It was paused for its hold on the plate to be checked.
   * - ``printer_silent``
     - The printer no longer answers in the middle of a print.
   * - ``heater_not_off``
     - The heater was asked to switch off, and does not say that it did. There
       is no file.

For instance, in ``scripts.yaml``, a script that switches a lamp on when a print
is finished:

.. code-block:: yaml

   printer:
     mode: queued
     sequence:
       - if: "{{ mariner_event == 'print_finished' }}"
         then:
           - action: light.turn_on
             target:
               entity_id: light.workshop

``mode: queued`` has two events that come close together both run. **Save and
try** checks that the script exists, and does not run it.

An event can come late, or not at all: when Home Assistant cannot be reached,
Mariner tries again after 10 seconds, then after 60, then gives up. Nothing
that must be safe can rest on it alone.

What Mariner does with it
-------------------------

Mariner calls Home Assistant's `REST API
<https://developers.home-assistant.io/docs/api/rest/>`_ with the token. MQTT,
the other way in, needs a broker besides Home Assistant; this needs nothing
more on either side. No other action is called than the notification,
``script.turn_on`` for the script, ``switch.turn_on`` and ``switch.turn_off`` for
the heater, and ``timer.start`` and ``timer.cancel`` for its timer. Of what Home Assistant knows, only the things
named in the settings are asked for. Mariner does not fire events of Home
Assistant's own, which would take an administrator's token.

The token is kept in ``home_assistant.json``, in the folder Mariner keeps its
password in, which its account alone can read. It is not shown again, nor
written in the log, and it is forgotten when the address changes.

A print never waits for Home Assistant. Prints have to be followed for any of
this but the arrival of a file: see ``[follow] enabled`` and
``[sdcp] history_enabled`` in :doc:`configuration`.
