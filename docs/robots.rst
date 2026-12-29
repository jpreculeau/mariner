Robots
======

If you have built something that opens the lid or takes the plate off, Meepearl can ask it to,
then wait until it says that it is done. It is optional: nothing is asked of anything until you
have set it up.

A **robot** is here whatever does something at the printer: a small board with a motor, an arm,
a relay. Meepearl reaches it in one of two ways:

* a **script of Home Assistant**, if Home Assistant drives it already;
* an **address** of the local network at which it answers by itself, as said in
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

#. In Meepearl's settings, tab **Equipment**, part **Robots**, press **Add a robot**.
#. In **What it does**, write the words of its button, for example *Open the lid*.
#. In **Script or address**, write ``script.open_lid``, with the name of your script, or
   ``http://192.168.1.30/lid``, with the address of your robot. A script needs Home Assistant to
   be linked first: see :doc:`home-assistant`.
#. **Key (optional)** is for a robot at an address: it is sent with each request, so that the
   robot can turn others away. It is never shown again, and is not sent to another address than
   the one it was given for.
#. In **It is done within**, choose how long it may take, with some to spare.
#. Press **Save**.

Six robots at most. They are set up and asked from the local network alone.

.. _help-robots-ask:

Asking for something
--------------------

With the printer at rest, the home page has a button for each robot. It asks one question
first: whether the way is clear, with nobody's hands near.

While the robot works, the home page says so. No print starts from Meepearl, the plate does not move,
Meepearl is not updated, and no other robot is asked for anything. A print started on the
printer's own screen is not held back: Meepearl has no say there.

If the robot says that it did not manage, no longer answers, or has not said in time that it is
done, the page asks you to go and see. Prints stay held back until you press **I have seen
to it**. Home Assistant tells you on the phone, if it is linked and a notification is
named there.

If Meepearl itself is started again meanwhile, it no longer knows that a robot was at work:
look before you print.

.. _help-robots-after:

After a print, by itself
------------------------

**Ask it by itself** has a robot asked some time after a print, from 1 minute to 4 hours. To
begin with it is never.

* It counts from the end of a print that Meepearl saw begin and go to its end. After one that
  was stopped, or whose end was not seen because the printer was silent, nothing is asked. Prints
  have to be followed for this: see ``[follow] enabled`` and ``[sdcp] history_enabled`` in
  :doc:`configuration`.
* Leave the resin the time to drip.
* Several robots are asked one after the other, in the order of the list, each once the one
  before is done. If one fails, the next ones are not asked: a plate is not to be taken off
  under a lid that did not open.
* A new print, or a robot that you ask yourself, calls off those still to come. So do a change
  of the settings of robots, and a restart of Meepearl.
* If the printer does not say that it is at rest when the time comes, nothing is asked, and the
  home page says why.

Nobody is there to see that the way is clear. Choose this only for a robot that cannot harm
anybody.

A script of Home Assistant
--------------------------

Meepearl starts the script, and takes it for done once it has ended. The script must therefore
last as long as the work: have it wait for a sensor, not only give an order. This one,
``open_lid``, has a lid opened, and waits until it is open:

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

The end of a script does not say whether it went well: whatever ends it, Meepearl takes it for
done. That is what the last lines are for. When the lid does not open, the script goes on for
longer than any time that **It is done within** can be, and Meepearl asks you to go and see.
The order itself is in a script of its own for the same reason: if Home Assistant cannot give it,
that script ends, not the one that waits. When you have seen to it, stop the script in Home
Assistant, or the next order finds it running.

If Home Assistant goes away while the script runs, as when it starts again, the script may have
been cut short: unless it is seen to run still, Meepearl asks you to go and see. A script that
is running already is not started again, and the page says so.

.. _help-robots-protocol:

A robot that answers by itself
------------------------------

It takes two requests at its address, and answers both in JSON.

**To be asked for something**, a ``POST``:

.. code-block:: text

   POST /lid HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one
   Content-Type: application/json

   {"id": "9f2c4be17a03d586", "name": "Open the lid"}

It starts, and answers at once, without waiting for the work to be over:

.. code-block:: json

   {"id": "9f2c4be17a03d586", "state": "working"}

**To say how it goes**, a ``GET`` with the same ``id``, every 2 seconds:

.. code-block:: text

   GET /lid?id=9f2c4be17a03d586 HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one

It answers in the same way. ``state`` is one of three:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ``state``
     - What it means
   * - ``working``
     - It is at it.
   * - ``done``
     - It is done, and nothing is in the way of the printer any more.
   * - ``failed``
     - It did not manage. Somebody has to go and see.

To know when you write one:

* ``id`` is another one each time. Give back the one of the work you speak of: an answer with
  another ``id`` is not taken for this one, so that a robot that has started again does not
  say *done* of something else.
* Keep the ``state`` of the last work until the next one is asked for: ``done`` may be asked
  for a little after it was reached.
* Answer within 10 seconds, with a status from 200 to 299. 401 or 403 says that the key is
  wrong. Any other means that it did not manage.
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
