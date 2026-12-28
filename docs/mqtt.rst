MQTT
====

MQTT is a way for the devices of a house to tell each other things through one program, the
*broker*, `Mosquitto <https://mosquitto.org/>`_ for instance. Linked to a broker, Meepearl
says there what the printer is doing: openHAB, Node-RED, Matterbridge, Home Assistant and
many others can listen to it. The link is optional, and off until you set it up.

**Meepearl only speaks there.** It listens to nothing: whatever is sent to the broker can
neither move the printer nor start a print.

With Home Assistant, choose by what you want. The link of the page :doc:`home-assistant`
does more: messages on the phone, the heater, the fan, the light. This one gives Home
Assistant the state of the printer to show and to use in automations. Both can be set up
together.

.. contents:: On this page
   :local:
   :depth: 2

.. _help-mqtt-link:

Linking Meepearl to a broker
----------------------------

#. Have a broker on the local network. In Home Assistant, it is the add-on **Mosquitto
   broker**.
#. On the broker, make a user for Meepearl. Where the broker lets you say what a user may
   do, let it write under ``meepearl/`` and, for Home Assistant, under
   ``homeassistant/device/``, and read nothing.
#. In Meepearl's settings, tab **Equipment**, part **MQTT**, press **Set up MQTT** and fill in
   the address of the broker, the port, the user and the password.
#. Press **Save and try**. The page says **Saved. The broker answers.**, or what is
   wrong.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Setting
     - What to put there
   * - **Address of the broker**
     - A name or an address alone, for example ``192.168.1.20``.
   * - **Port**
     - 1883, or 8883 for a secured connection.
   * - **Secured connection (TLS)**
     - Tick it if the broker takes such connections. Its certificate has to be one this
       computer recognises, made for the name you gave.
   * - **Topic**
     - What all that Meepearl says begins with, ``meepearl`` to begin with. If you have
       two Meepearls, give each its own.
   * - **Appear by itself in Home Assistant**
     - Home Assistant then makes a device of the printer by itself, if its MQTT
       integration is set up.

A connection that is not secured is made to an address of the local network alone (see
:ref:`What is local`): the password goes as it is on the wires. Any other address needs the
secured connection.

The link is set up from the local network alone. **Remove the link** undoes it, and takes
back what Meepearl had left on the broker, if the broker answers at that moment.

What is said
------------

With the topic ``meepearl``:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Topic
     - What it holds
   * - ``meepearl/availability``
     - ``online`` or ``offline``. The broker says ``offline`` by itself when Meepearl goes
       silent, for instance because the power was cut. Kept by the broker.
   * - ``meepearl/state``
     - What the printer is doing, in JSON, each time it changes. Kept by the broker.
   * - ``meepearl/event``
     - What has just happened, in JSON. Not kept: it is for who listens at that moment.

The state:

.. code-block:: json

   {
     "state": "printing",
     "file": "dragon.ctb",
     "progress": 42.5,
     "layer": 850,
     "layers": 2000,
     "minutes_left": 193,
     "ends_at": "2027-01-04T18:40:00+00:00",
     "waiting": null,
     "starts_at": null
   }

``state`` is ``idle``, ``starting``, ``printing``, ``paused`` or ``unreachable``.
``waiting`` is the file of a print that is set for later or waits to be warm, and
``starts_at`` when it is to start. The times are universal time. What is not known is
``null``.

An event has a kind and, where there is one, a file:

.. code-block:: json

   {"event_type": "print_finished", "file": "dragon.ctb"}

The kinds are those given to a script of Home Assistant: the table is in :doc:`home-assistant`,
under :ref:`help-events`.

If the broker cannot be reached, Meepearl tries again by itself, less and less often,
every 5 minutes at most. An event that could not be told within 5 minutes is dropped, for it
not to pass for something new. Nothing that must be safe can rest on it alone.

A print never waits for the broker. Prints have to be followed for the events to be told: see
``[follow] enabled`` and ``[sdcp] history_enabled`` in :doc:`configuration`.

The password is kept in ``mqtt.json``, in the folder Meepearl keeps its own password in, which
its account alone can read. It is not shown again nor written in the log, and it is
forgotten when the address, the port or the kind of connection changes.
