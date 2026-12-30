Robots
======

If you have built something that opens the lid or takes the plate off, Meepearl can ask it to,
then wait until it reports that it is done. This is optional: Meepearl asks nothing of any
device until you have set one up.

Here, a **robot** is anything that does something at the printer: a small board with a motor,
an arm, a relay. Meepearl reaches it in one of two ways:

* a **script of Home Assistant**, if Home Assistant drives it already;
* an **address** on the local network at which it answers by itself, as described in
  :ref:`help-robots-protocol`.

.. warning::

   None of this has been tried with a real robot yet. **Meepearl cannot stop a robot**: it can
   only ask, and wait. Give yours a switch of its own that cuts its power, within reach, and
   stay beside it until you trust it.

.. contents:: On this page
   :local:
   :depth: 2

.. _help-robots-set-up:

Setting one up
--------------

#. In **Settings**, **Equipment**, **Robots**, press **Add a robot**.
#. In **What it does**, write the text of its button, for example *Open the lid*.
#. In **Script or address**, write ``script.open_lid``, with the name of your script, or
   ``http://192.168.1.30/lid``, with the address of your robot. A script needs Home Assistant to
   be linked first: see :doc:`home-assistant`.
#. **Key (optional)** is for a robot at an address: it is sent with each request, so that the
   robot can refuse anyone else. It is never shown again, and never sent to any address but
   the one it was given for.
#. In **It is done within**, choose how long it may take, with some to spare.
#. Press **Save**.

Six robots at most. They are set up and commanded from the local network alone.

.. _help-robots-ask:

Asking for something
--------------------

With the printer at rest, the home page has a button for each robot. It asks one question
first: is the way clear, with nobody's hands near?

While the robot works, the home page says so, and Meepearl starts no print, does not move the
plate, does not update itself and asks nothing of another robot. It cannot hold back a print
started on the printer's own screen.

If the robot reports a failure, stops answering, or does not say in time that it is done, the
page asks you to go and see. Prints stay held back until you press **I have seen to it**. If
Home Assistant is linked and a notification is named there, it tells you on your phone.

If Meepearl restarts in the meantime, it no longer knows that a robot was at work:
look before you print.

.. _help-robots-after:

After a print, by itself
------------------------

With **Ask it automatically**, Meepearl asks a robot some time after a print, from 1 minute to
4 hours. By default, it never does.

* The time counts from the end of a print that Meepearl saw start and finish. Nothing is asked
  after a print that was stopped, or whose end was not seen because the printer was not
  answering. Meepearl has to follow the prints for this: see ``[follow] enabled`` and
  ``[sdcp] history_enabled`` in :doc:`configuration`.
* Leave the resin time to drip.
* Several robots are asked one after the other, in the order of the list, each once the one
  before is done. If one fails, the next ones are not asked: a plate must not be taken off
  under a lid that did not open.
* A new print, or a robot that you command yourself, cancels those still to come. So does a
  change to the robots' settings, or a restart of Meepearl.
* If the printer does not say that it is at rest when the time comes, nothing is asked, and the
  home page says why.

Nobody is there to see that the way is clear. Choose this only for a robot that cannot harm
anybody.

A script of Home Assistant
--------------------------

Meepearl starts the script, and considers the work done once the script has ended. The script
must therefore last as long as the work: have it wait for a sensor, not just give an order.
This one, ``open_lid``, opens a lid and waits until it is open:

.. code-block:: yaml

   open_lid:
     mode: single
     sequence:
       - action: script.turn_on
         target:
           entity_id: script.open_lid_order
       - wait_template: "{{ is_state('cover.printer_lid', 'open') }}"
         timeout: "00:02:00"
       - if: "{{ not wait.completed }}"
         then:
           - delay: "01:05:00"

   open_lid_order:
     sequence:
       - action: cover.open_cover
         target:
           entity_id: cover.printer_lid

The end of a script does not say whether it went well: whatever ends it, Meepearl considers
the work done. That is what the last lines are for: when the lid does not open, the script
runs for longer than any time that **It is done within** allows, and Meepearl asks you to go
and see. The order itself is in a script of its own for the same reason: if Home Assistant
cannot give it, that script ends, not the one that waits. Once you have seen to it, stop the
script in Home Assistant, or the next request finds it still running.

If Home Assistant becomes unreachable while the script runs, for instance because it restarts,
the script may have been cut short: unless Meepearl sees it still running, it asks you to go
and see. A script that is already running is not started again, and the page says so.

.. _help-robots-protocol:

A robot that answers by itself
------------------------------

The robot takes two requests at its address, and answers both in JSON.

To start the work, Meepearl sends a ``POST``:

.. code-block:: text

   POST /lid HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one
   Content-Type: application/json

   {"id": "9f2c4be17a03d586", "name": "Open the lid"}

The robot starts, and answers at once, without waiting for the work to be over:

.. code-block:: json

   {"id": "9f2c4be17a03d586", "state": "working"}

To know how it is going, Meepearl sends a ``GET`` with the same ``id``, every 2 seconds:

.. code-block:: text

   GET /lid?id=9f2c4be17a03d586 HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one

The robot answers in the same way. ``state`` is one of three words:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ``state``
     - What it means
   * - ``working``
     - The work is under way.
   * - ``done``
     - The work is done, and nothing is in the printer's way any more.
   * - ``failed``
     - The work failed. Somebody has to go and see.

If you write one:

* ``id`` is different each time. Give back the one of the work you report on: an answer with
  another ``id`` does not count for this one, so that a robot that has restarted does not say
  *done* about something else.
* Keep the ``state`` of the last work until the next one is asked for: ``done`` may be asked
  for a little after it was reached.
* Answer within 10 seconds, with a status from 200 to 299. 401 or 403 means that the key is
  wrong. Any other status means that the work failed.
* An answer that is lost while it works is asked for again. When the ``POST`` itself gets no
  answer, Meepearl does not send it again, since the work may have begun: it asks somebody to go and see.
* An address outside the local network needs ``https``, with a certificate that the computer
  trusts.

If something goes wrong
-----------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - The home page says
     - What to do
   * - *Nothing answers at its address.*
     - Check that the robot is on, and that its address has not changed: have your router always
       give it the same one.
   * - *It no longer answers.*
     - Go and see. Then check that it is on, and still on the network. For a script, it is Home
       Assistant that no longer answers.
   * - *It does not take the key it was given.*
     - Type the key again in the settings.
   * - *Home Assistant does not answer as it should.*
     - Check that Home Assistant is on, and that its address in the settings is right.
   * - *Home Assistant has no script of that name, or cannot run it.*
     - In Home Assistant, look for its name under *Settings*, *Automations & scenes*,
       *Scripts*, then correct it in Meepearl's settings.
   * - *Home Assistant does not take the token it was given.*
     - Link Home Assistant again, with another token: see :doc:`home-assistant`.
   * - *It did not say in time that it was done.*
     - Go and see. If it does work, choose a longer time in **It is done within**.
   * - *What it answers is not understood.*
     - See :ref:`help-robots-protocol`: ``id`` and ``state`` are both needed.
   * - *It says that it did not manage, or does not say more.*
     - Go and see. For a script, look at its trace in Home Assistant.
