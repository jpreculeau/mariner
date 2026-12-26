Home Assistant
==============

`Home Assistant <https://www.home-assistant.io/>`_ is a home automation
program that runs on a computer of yours. Linked to it, Mariner has it send a
message to your phone when a print needs you, can note how warm it is during
each print, and can start your own automations. The link is optional, and off until you set it up: Mariner sends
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
- the printer has not answered for two minutes in the middle of a print.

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

For instance, a script that switches a lamp on when a print is finished:

.. code-block:: yaml

   script:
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
more on either side. Two actions are called and no other: the notification, and
``script.turn_on`` for the script. Of what Home Assistant knows, only the things
named in the settings are asked for. Mariner does not fire events of Home
Assistant's own, which would take an administrator's token.

The token is kept in ``home_assistant.json``, in the folder Mariner keeps its
password in, which its account alone can read. It is not shown again, nor
written in the log, and it is forgotten when the address changes.

A print never waits for Home Assistant. Prints have to be followed for any of
this but the arrival of a file: see ``[follow] enabled`` and
``[sdcp] history_enabled`` in :doc:`configuration`.
