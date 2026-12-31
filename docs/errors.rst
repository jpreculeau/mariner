What the page says when something goes wrong
============================================

When a request does not go through, Meepearl's page says why in a few words, beside what you
were doing: in a small message that stays until you close it, or under the form you were
filling in. This page lists those words, with what to do next.

The messages are given here in English. In French, the page says the same things in its own
words; the English ones, which mostly come from Meepearl itself, can be a little fuller: they
name the file, or give a number.

To find a message, search this page for its first words. A part of a message that changes from
one time to the next, such as the name of a file or a number, is written in *italics* here. The
code beside each message is what a script or a log shows for it; the code tells you what the
message is about even where its words differ a little.

Signing in
~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Words
     - Code
     - What to do

   * - This is not the current password.

       This is not the password, or not the current one-time code.

       This is not the password.
     - ``wrong_password``
     - Type the password again. From the Internet the one-time code is asked too. If the password is lost, see :ref:`A password that is lost`.

   * - Too many failed attempts. Try again in *a number of seconds*.
     - ``too_many_attempts``
     - Wait for the time the words give, then try again. See :ref:`Signing in and out`.

   * - Signing in from the Internet takes a one-time code besides the password, and none is set up. Set it up from the local network, in Meepearl's settings.
     - ``code_not_set``
     - Sign in from the local network and set up the one-time code in the settings, or run ``sudo meepearl set-code`` on the computer. See :ref:`The one-time code`.

   * - Signing in from the Internet with the password is closed, after too many failed attempts, until somebody signs in from the local network. You can still sign in with an access key; the other ways to open it again are in the documentation, under Troubleshooting.
     - ``code_locked``
     - Sign in from the local network: signing in from the Internet with the password then opens again. Meanwhile you can still sign in with an access key. See :ref:`The one-time code`.

   * - This is not the current one-time code. Check that the phone has saved the key, and that its clock is right.
     - ``wrong_code``
     - Check that the phone's clock is right, then type the code it shows now. See :ref:`The one-time code`.

   * - Too many sign-in attempts failed from the Internet. Signing in from there is closed for *a number of minutes*; it works from the local network.
     - ``sign_in_closed``
     - Wait for the time the words give, or sign in from the local network. See :ref:`Signing in from the Internet`.

   * - Sign in with Meepearl's password first.
     - ``login_required``
     - Sign in with the password, then do it again. See :ref:`Signing in and out`.

   * - No password has been chosen yet.
     - ``password_not_set``
     - Open Meepearl's page in a browser and choose a password there, or run ``sudo meepearl set-password`` on the computer. See :ref:`Choosing the password`.

   * - A password has already been chosen. Sign in with it; if it is lost, Meepearl's documentation says how to start over.
     - ``password_already_set``
     - Sign in with the password. If it is lost, see :ref:`A password that is lost`.

   * - Send the password as text, in a JSON object.
     - ``password_missing``
     - Type the password and try again. A script sends it as text in a JSON object. See :ref:`Choosing the password`.

   * - This password contains something that is not text.
     - ``password_not_text``
     - Choose a password made of ordinary typed characters. See :ref:`Choosing the password`.

   * - This password is among the first anyone would try. Choose another.
     - ``password_too_common``
     - Choose a password that is less easy to guess. See :ref:`Choosing the password`.

   * - A password can have at most 1024 characters.
     - ``password_too_long``
     - Choose a password of at most 1024 characters. See :ref:`Choosing the password`.

   * - A password must have at least 14 characters.
     - ``password_too_short``
     - Choose a longer password: at least 14 characters. See :ref:`Choosing the password`.

   * - This browser is signed out, but Meepearl could not save that: the folder where it keeps its password and settings cannot be written to. The drive may be full or read-only.
     - ``signed_out_not_kept``
     - Free room on the drive where Meepearl keeps its password and settings, or make that folder writable, then sign out again. See :doc:`password-and-settings`.

   * - Meepearl cannot use the folder it keeps its password in, or the password kept there, so its page stays shut. On the computer it runs on, Meepearl's log says which folder: give it and what it holds to the account Meepearl runs under and make sure it can be written, then restart Meepearl.
     - ``state_unavailable``
     - The words say what to do, on the computer Meepearl runs on. See :doc:`password-and-settings`.

   * - This page was opened before Meepearl last restarted, or its session ended. Reload the page and try again. (A script first asks /api/csrf_token for a token, and sends it as X-CSRFToken with the cookie that came with it.)
     - ``token_refused``
     - Reload the page and try again. A script first asks for a token, as the words say. See :doc:`troubleshooting`.

   * - This access key is already registered.
     - ``passkey_already_there``
     - Nothing to do: the key is in the list under Settings. See :ref:`Adding an access key`.

   * - The counter of this access key went backwards: there may be a copy of it.

       The counter of this access key went backwards: there may be a copy of it. Sign in another way, remove it in Settings and register it again.
     - ``passkey_copied``
     - Sign in another way, remove the key in Settings and add it again. See :ref:`Access keys in the journal`.

   * - Give a name of at most 40 characters, on one line, with no invisible character and none that this Meepearl does not know.
     - ``passkey_name_invalid``
     - Give a shorter name, on one line, with ordinary characters. See :ref:`Adding an access key`.

   * - No access key has this name.
     - ``passkey_not_found``
     - Look at the list of keys under Settings: the key may be removed already. See :ref:`Removing an access key`.

   * - This access key can no longer be added: it took more than *a number* minutes, or something changed meanwhile. Start again.

       The access keys were removed or replaced since this one was started. Start again.
     - ``passkey_not_started``
     - Press the button to add the access key again. See :ref:`Adding an access key`.

   * - This access key was not accepted.
     - ``passkey_refused``
     - Sign in another way, look at the list of keys under Settings, and add the key again if it is not there. See :ref:`Access keys and signing in`.

   * - From the Internet, this would sign this page out: sign in with an access key first, or turn it on from the local network.
     - ``passkey_session_needed``
     - Sign in with an access key first, or turn the setting on from the local network. See :ref:`Only access keys from the Internet`.

   * - This sign-in took too long, or was already used. Start again.
     - ``passkey_sign_in_expired``
     - Press the sign-in button again. See :ref:`Access keys and signing in`.

   * - *a number* applications have a key, which is the most. Take one back first.
     - ``app_keys_full``
     - 20 applications have a key. Take back one that is no longer used, then let the new one in. See :ref:`help-apps-link`.

   * - This application no longer waits for an answer. Ask again from the application.
     - ``app_request_gone``
     - It waited for more than five minutes, was answered from another page, or Meepearl restarted. Ask again from the application. See :ref:`help-apps-link`.

   * - *a number* access keys are registered, which is the most. Remove one first.
     - ``passkeys_full``
     - Remove a key you no longer use, then add the new one. See :ref:`Removing an access key`.

   * - Add an access key first: with none, nobody could sign in from the Internet.
     - ``passkeys_none``
     - Add an access key first, then turn the setting on. See :ref:`Only access keys from the Internet`.

   * - Access keys only work with the page opened at its public name over HTTPS, *the public name*, and not at an IP address or another name.
     - ``passkeys_not_here``
     - Open the page at Meepearl's public name over HTTPS, then use or add the key. See :ref:`What an access key needs`.

   * - From the Internet, you can sign in to Meepearl only with an access key. Use one, or sign in from the local network.
     - ``passkeys_only``
     - Sign in with an access key, or from the local network with the password. See :ref:`Access keys and signing in`.

   * - This is the last access key, and only access keys can sign in from the Internet. Turn that off first, or add another key.
     - ``passkeys_only_last_key``
     - Turn "only access keys from the Internet" off first, or add another key. See :ref:`Only access keys from the Internet`.

   * - Access keys need a public name for Meepearl, written like printer.example.org: no https://, no port, and not a number such as 192.168.1.20. Set public_name under [internet] in its configuration, then restart Meepearl.
     - ``passkeys_unavailable``
     - Set ``public_name`` under ``[internet]`` in the configuration file, then restart Meepearl. See :ref:`The [internet] section`.

   * - The access key was made at another address than the one Meepearl expects: its public name, with the port set as public_port. Open the page at that address, or set public_port under [internet] in Meepearl's configuration to the port the router listens on, restart Meepearl, and start again.
     - ``passkey_wrong_origin``
     - Open the page at the public name, or set ``public_port``, restart Meepearl and start again. See :ref:`What an access key needs`.

   * - The access key was made for another name than Meepearl's. Start again from its public name.
     - ``passkey_wrong_site``
     - Start again from Meepearl's public name. See :ref:`What an access key needs`.

   * - The access key does not answer what was asked. Start again.
     - ``passkey_wrong_challenge``
     - Start again. See :ref:`Adding an access key`.

   * - What the browser sent was made for something else. Start again.
     - ``passkey_wrong_type``
     - Start again. See :ref:`Adding an access key`.

   * - What the browser sent for the access key cannot be read. Start again.
     - ``passkey_malformed``
     - Start again. See :ref:`Adding an access key`.

   * - The device did not check who was there (a finger, a face or its code). Use one that does, or set up its lock.
     - ``passkey_user_not_verified``
     - Use a device that checks who is there with a finger, a face or its code, or set up the lock of this one. See :ref:`What an access key needs`.

   * - This device makes a kind of key Meepearl does not take. Try another device.
     - ``passkey_key_not_supported``
     - Try another device. See :ref:`What an access key needs`.

Files and uploads
~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Words
     - Code
     - What to do

   * - Files can be *a size* MB at most.

       This file is larger than Meepearl accepts.
     - ``file_too_large``
     - Send a smaller file. The largest size is set by ``max_upload_size_mb`` under ``[http]``. See :doc:`configuration`.

   * - Only a file being sent may be this large, or come without its size given beforehand.
     - ``request_too_large``
     - Send files to the upload addresses only, and have a script say the length of what it sends. See :doc:`troubleshooting`.

   * - *the file's name* could not be stored. Check that the drive has room for it.

       There is not enough room where Meepearl keeps a file while it arrives\ *: how much room is free there*. A file sent from the web page needs twice its size there, one sent by a slicer its size.
     - ``upload_not_stored``
     - For the first words, free room on the drive the files are kept on (see :ref:`help-make-room`). For the second, free room on the drive of the computer Meepearl runs on (``/var/tmp`` unless ``spool_directory`` under ``[http]`` names another place). Then send the file again. See :doc:`troubleshooting`.

   * - Folders can be *a number* levels deep at most. Create this one higher up.

       Folders can be *a number* levels deep at most. Choose a folder higher up.
     - ``folder_too_deep``
     - Make the folder, or put it, higher up. See :ref:`File Names`.

   * - A folder or a file of this name is already there. Give the folder another name.
     - ``folder_exists``
     - Give the folder another name. See :ref:`File Names`.

   * - Nothing was changed: *what is wrong*.
     - ``upkeep_not_valid``
     - Reload the page and try again. A program that asks for it finds how in
       :doc:`screens`.

   * - Meepearl does not keep track of this for this printer.
     - ``upkeep_not_found``
     - Set the fan up first (see :doc:`home-assistant`), or have Meepearl keep the
       history of prints (see :doc:`configuration`).

   * - Nothing was changed: *what a resin needs*.
     - ``resin_not_valid``
     - Give the resin a name of 1 to 60 characters, and a colour. See :doc:`screens`.

   * - Nothing was changed: *why*.
     - ``backup_not_valid``
     - Choose a file saved with **Save the settings**. See :ref:`Saving the settings and putting them back`.

   * - Nothing was changed: this backup was made by a newer Meepearl. Update this one first.
     - ``backup_too_new``
     - See :doc:`upgrading-and-uninstalling`, then put the backup back again.

   * - Nothing was changed: settings can be put back only when nothing is printing, waiting to be printed, moving or heating.
     - ``restore_not_now``
     - Wait until nothing is going on, then try again. See :ref:`Saving the settings and putting them back`.

   * - Another layer was drawn just now. The next one comes in a moment.
     - ``layer_later``
     - Nothing: the page asks again by itself. See :doc:`screens`.

   * - The layers of this file cannot be shown.
     - ``layer_not_shown``
     - Nothing: the print is not concerned. Look at another picture. See :doc:`screens`.

   * - Nothing was changed: there are too many resins already. Remove one first.
     - ``resins_full``
     - Remove a resin you no longer have, then add this one. See :doc:`screens`.

   * - This resin is no longer in the list.
     - ``resin_not_found``
     - Add it again if you still have it. See :doc:`screens`.

   * - A file or a folder of this name is already there, and nothing was changed. Choose another name or another folder.
     - ``name_taken``
     - Choose another name or another folder. See :ref:`File Names`.

   * - The end of the name, after its last dot, says what the file is: leave it as it was.
     - ``kind_changed``
     - Keep the end of the name, such as ``.ctb``. See :ref:`File Names`.

   * - A folder cannot be moved into itself, or into a folder inside it.
     - ``folder_into_itself``
     - Choose a folder outside it. See :ref:`File Names`.

   * - A file is being sent into this folder. Try again once it is in.
     - ``transfer_in_progress``
     - Wait until the file is in, then try again. See :ref:`File Names`.

   * - The name or the folder could not be changed: the name may be too long, or the drive read-only. Meepearl's log says more.
     - ``not_moved``
     - Try a shorter name. If that changes nothing, look at Meepearl's log. See :ref:`File Names`.

   * - This name cannot be used. Leave out apostrophes, slashes and the characters \\ : \* ? " < > \|, do not end it with a dot, and keep it under 255 characters.
     - ``name_not_allowed``
     - Rename the file or folder and send it again. See :ref:`File Names`.

   * - This file is still being copied. Try again once the copy is over.
     - ``file_being_written``
     - Wait until the copy is over, then try again. See :doc:`network-folder`.

   * - This is the name of a folder, not of a file.
     - ``name_is_a_folder``
     - Give the file another name. See :ref:`File Names`.

   * - Meepearl did not answer after the file was sent. Look at the list: the file may be there.
     - ``upload_unanswered``
     - Look at the list of files: the file may be there. If it is not, send it again. See :ref:`File Names`.

   * - This printer is only watched: Meepearl shows what it does, and sends it nothing. Use its screen, or the software it came with.
     - ``only_watched``
     - Start, pause or stop the print from its own screen. See :ref:`Printers reached over the network`.

   * - This is not a file the printer can print. It takes: *the kinds of file taken*.
     - ``type_not_supported``
     - Send a file in one of the kinds the words list. See :ref:`File Names`.

   * - This folder is no longer there: it was removed or renamed since the list was shown.
     - ``folder_gone``
     - Reload the list of files and try again. See :ref:`File Names`.

   * - Another file has taken this name since the list was shown: nothing was deleted.
     - ``file_replaced``
     - Look at the file that is there now, and delete it if you no longer need it. See :ref:`help-make-room`.

   * - This file is no longer there: it was removed or renamed since the list was shown.
     - ``file_gone``
     - Reload the list of files and try again. See :ref:`File Names`.

   * - The folder could not be made: its name may be too long, or the drive full. Meepearl's log says more.
     - ``folder_not_created``
     - Use a shorter name, or free room on the drive, then try again. Meepearl's log says more. See :ref:`Other Issues`.

   * - *the file's name* cannot be read: it is incomplete, damaged, or of a kind Meepearl does not know. Transfer it again from the slicer.
     - ``file_unreadable``
     - Transfer the file again from the slicer. See :ref:`Other Issues`.

   * - Meepearl failed to read *the file's name*. Try again; if it keeps failing, the logs say why.
     - ``file_read_failed``
     - Try again. If it keeps failing, Meepearl's log says why: ``sudo journalctl -u meepearl``. See :ref:`Other Issues`.

Printing and the printer
~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Words
     - Code
     - What to do

   * - The printer did not answer, so there is no telling whether *the file's name* is being printed, and it was left untouched. Check that the printer is on and connected, then try again, or store the file under another name.

       The printer did not answer, so there is no telling whether *the file's name* is being printed, and it was left untouched. Check that the printer is on and connected, then try again.
     - ``printer_not_answering``
     - Check that the printer is on, and connected by its cable or the network, then try again. See :doc:`troubleshooting`.

   * - Meepearl could not get a clear answer from the printer, so there is no telling whether *the file's name* is being printed, and it was left untouched. Try again in a moment, or store the file under another name.

       Meepearl could not get a clear answer from the printer, so there is no telling whether *the file's name* is being printed, and it was left untouched. Try again in a moment.
     - ``printer_answer_unclear``
     - Try again in a moment. If it lasts, see :ref:`Other Issues`.

   * - The printer is already printing. Wait for the print to finish or stop it first.
     - ``print_in_progress``
     - Wait for the print to finish, or stop it, then try again. See :doc:`troubleshooting`.

   * - A print is under way, and needs this computer: it would be lost.
     - ``print_would_be_lost``
     - Wait for the print to finish before you shut the computer down or restart it. A program adds ``?lose_print=true`` to the address to do it all the same. See “Settings: Computer” in :doc:`screens`.

   * - *the file's name* is in use by a print that was started a moment ago. It stays protected for half a minute, even if that print was stopped. Try again then, or store the file under another name.

       *the file's name* is in use by a print that was started a moment ago. It stays protected for half a minute, even if that print was stopped. Try again then.

       A print was started a moment ago and the printer has yet to report it. Try again in half a minute.
     - ``print_just_started``
     - Try again half a minute later. See :doc:`troubleshooting`.

   * - The plate can be moved from here only on a printer reached by its cable.
     - ``plate_by_cable_only``
     - Move the plate from the printer's own screen. See :ref:`help-plate`.

   * - The plate is already moving. Wait until it has finished, or stop it.
     - ``plate_moving``
     - Wait until it is over, or press **Stop the plate** on the home page. See :ref:`help-plate`.

   * - The resin can be stirred only with nothing on the plate. Take the last print off first, and say so.
     - ``plate_not_empty``
     - Take the last print off, then ask again. A script says so with ``plate_empty``. See :ref:`help-plate`.

   * - Something hard in the vat can go through the film and break the screen when the plate goes down to it. Filter the resin, go over the film with a plastic scraper, and say so.
     - ``vat_not_checked``
     - Filter the resin and look at the film, then ask again and tick the box that says so. A script says so with ``vat_checked``. See :ref:`help-plate`.

   * - The plate is kept higher up than usual when it stirs the resin: it cannot be asked to go down to the film.
     - ``film_out_of_reach``
     - Have the resin stirred without going down to the film, or remove ``stir_down_to_mm`` from the configuration. See :doc:`configuration`.

   * - The resin can be stirred before a print only if that print is started from the local network. Nothing was started.
     - ``stir_local_only``
     - Start the print from the local network, or without having the resin stirred. See :ref:`help-stir-first`.

   * - The printer does not say that it is at rest: the plate was not moved. Check that it is on and idle, and try again in a moment.
     - ``plate_not_ready``
     - Check the printer, then ask again. See :ref:`help-plate`.

   * - Nothing was changed: *the reason*.
     - ``robots_not_valid``
     - Correct what the message says. See :ref:`help-robots-set-up`.

   * - Nothing was changed: the robots were changed from another page in the meantime. Try again.
     - ``robots_changed``
     - Look at the robots as they are now, then do it again. See :ref:`help-robots-set-up`.

   * - Meepearl is no longer waiting for this robot.
     - ``robot_over``
     - Nothing: it was done, or somebody saw to it already. See :doc:`robots`.

   * - This robot is no longer set up. Reload the page.
     - ``robot_unknown``
     - Load the page again. See :doc:`robots`.

   * - The printer does not say that it is at rest: the robot was asked for nothing. Check that the printer is on and idle, and try again in a moment.
     - ``robot_not_ready``
     - Check that the printer is on and prints nothing, then try again. See :doc:`robots`.

   * - A robot is at work at the printer. Wait until it is done, or go and see it, then say so on the home page.
     - ``robot_at_work``
     - Wait. If the home page asks you to go and see, press **I have seen to it** once nothing is in the way. See :doc:`robots`.

   * - The plate is not moving any more.
     - ``plate_over``
     - Nothing: it had stopped already. See :ref:`help-plate`.

   * - Another print is already waiting to start. Give it up first, on the home page.
     - ``already_waiting``
     - Give the first one up on the home page, or let it be printed. See :doc:`home-assistant`.

   * - The print takes longer than that. Choose a later time, or start it now.
     - ``finish_too_soon``
     - Choose another time in the window that starts the print. See :doc:`screens`.

   * - A print can start at most 24 hours from now. Choose an earlier time.
     - ``finish_too_late``
     - Choose a time closer to now, or start the print later on. See :doc:`screens`.

   * - The file does not say how long its print takes, so you cannot choose when it ends.
     - ``finish_unknown``
     - Start the print at once, or slice the file again. See :doc:`screens`.

   * - Waiting for the right temperature is not set up. See Settings, Equipment, Home Assistant.
     - ``wait_not_set_up``
     - See :doc:`home-assistant`.

   * - A print can be made to wait only from the local network.
     - ``wait_local_only``
     - Ask from the local network, or print now. See :doc:`home-assistant`.

   * - The printer does not say that it is ready, or a print has only just ended: no print can wait for it. Check that it is on and idle, and try again in a moment.
     - ``printer_not_ready``
     - Check that the printer is on, idle and answering. See :doc:`troubleshooting`.

   * - The heater could not be switched on, and nothing was started. See Settings, Equipment, Home Assistant.
     - ``wait_no_heater``
     - Try the link in the settings. See :doc:`home-assistant`.

   * - The print was given up, but the heater could not be switched off. Go and check it.
     - ``wait_heater_left``
     - Switch the heater off by hand. See :doc:`home-assistant`.

   * - This print is not waiting any more.
     - ``wait_over``
     - Look at the home page again. See :doc:`home-assistant`.

   * - Too late: the print has started.
     - ``wait_started``
     - Stop the print if you no longer want it. See :doc:`home-assistant`.

   * - The file is no longer the one that was to be printed. Start it again from the files.
     - ``wait_file_changed``
     - Open the file and start it again. See :doc:`home-assistant`.

   * - It is too cold to print.
     - ``too_cold``
     - Wait for it, or print now. See :doc:`home-assistant`.

   * - It is too hot to print.
     - ``too_hot``
     - Let it cool, or print now. See :doc:`home-assistant`.

   * - The sensor does not say how warm it is.
     - ``temperature_unknown``
     - Look at the sensor in Home Assistant, or print now. See :doc:`home-assistant`.

   * - *the file's name* is in use by the print in progress. Wait for the print to finish or stop it first, or store the file under another name.

       *the file's name* is in use by the print in progress. Wait for the print to finish or stop it first.
     - ``file_in_use``
     - Wait for the print to finish, or stop it. A file can also be stored under another name. See :doc:`troubleshooting`.

   * - A print is in progress and the printer did not say from which file, so *the file's name* was left untouched. Wait for the print to finish or stop it first, or store the file under another name.

       A print is in progress and the printer did not say from which file, so *the file's name* was left untouched. Wait for the print to finish or stop it first.
     - ``print_file_unknown``
     - Wait for the print to finish, or stop it. A file can also be stored under another name. See :doc:`troubleshooting`.

   * - This printer does not stop a print that is paused. Resume the print, then stop it; or stop it from the printer's screen.
     - ``paused_cannot_stop``
     - Resume the print, then stop it. See :ref:`Printers reached over the network`.

   * - Meepearl can only be updated from the local network.
     - ``update_local_only``
     - Ask from the local network. See :ref:`Updating from the page`.

   * - This Meepearl cannot be updated from its page.
     - ``update_not_possible``
     - Install the newer file by hand. See :ref:`Updating from the page`.

   * - Meepearl is being updated. Wait until it is over.
     - ``update_under_way``
     - Wait a few minutes. See :ref:`Updating from the page`.

   * - The printer is printing. Update Meepearl once it is over.
     - ``update_printing``
     - Wait until the print is over. See :ref:`Updating from the page`.

   * - A print is waiting to start. Update Meepearl once that print is over, or give it up on the home page.
     - ``update_print_waiting``
     - Wait, or give up the print that waits on the home page. See :ref:`Updating from the page`.

   * - The plate is moving. Update Meepearl once it is over, or stop it, on the home page.
     - ``update_plate_moving``
     - Wait, or press **Stop the plate** on the home page. See :ref:`Updating from the page`.

   * - A robot is at work at the printer. Update Meepearl once it is done.
     - ``update_robot_at_work``
     - Wait, or go and see it. See :ref:`Updating from the page`.

   * - The heater is on. Switch it off, then update Meepearl.
     - ``update_heater_on``
     - Switch the heater off on the home page. See :ref:`Updating from the page`.

   * - The printer does not say that it is at rest. Check that it is switched on, then try again.
     - ``update_printer_silent``
     - Check the printer, then try again. See :ref:`Updating from the page`.

   * - The computer Meepearl runs on did not start the update.
     - ``update_not_started``
     - Check that ``polkitd`` is installed. See :ref:`Updating from the page`.

   * - Meepearl is already looking for a newer version. Wait a moment, then try again.
     - ``update_looking``
     - Wait a moment. See :ref:`Updating from the page`.

   * - Meepearl could not look for newer versions. Check that the computer it runs on can reach the Internet.
     - ``update_unreachable``
     - Check the connection, then try again. See :ref:`Updating from the page`.

   * - What was found is not signed by the makers of Meepearl. Nothing was installed.
     - ``update_untrusted``
     - Do not install it by hand. Try again later. See :ref:`Updating from the page`.

   * - The printer is not ready yet: after a pause it is still lifting the plate. Try again in a few seconds.
     - ``printer_busy``
     - Wait a few seconds, then try again. See :doc:`troubleshooting`.

   * - The printer did not accept the command. Check that it is switched on, and connected by its cable or the network.
     - ``printer_error``
     - Check that the printer is switched on, and connected by its cable or the network, then try again. If it happens when you start a print, see "The log says" under Printing in :doc:`troubleshooting`; otherwise see :ref:`Other Issues`.

Changing settings
~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Words
     - Code
     - What to do

   * - Nothing was changed: *the reason*.
     - ``setting_not_valid``
     - Choose a value the setting takes, then save again. Nothing was changed. See :doc:`password-and-settings`.

   * - Nothing was changed: *the reason*.
     - ``profile_not_valid``
     - What was typed, or the file, is not a printer profile. Correct what the reason names, then try again. See :ref:`Printer profiles`.

   * - Nothing was changed: there is already a model of this brand and name. Change that one, or give this one another name.
     - ``profile_exists``
     - Choose that model in the list, then **Change this model**. See :ref:`Settings: Printer`.

   * - Nothing was changed: too many models are added already. Remove one first.
     - ``profiles_full``
     - Choose one you added in the list, then **Remove this model**. See :ref:`Settings: Printer`.

   * - This model is no longer among those that were added.
     - ``profile_not_found``
     - It was removed or renamed elsewhere: load the page again. See :ref:`Settings: Printer`.

   * - No profile is chosen, so there is none to export.
     - ``profile_not_chosen``
     - Choose the model of the printer in the page's settings first. See :doc:`screens`.

   * - This is not set up in Meepearl's settings.
     - ``equipment_not_set_up``
     - The heater or the fan was removed from the settings meanwhile. Load the page again, or name it again. See :doc:`home-assistant`.

   * - Say whether it should be on or off.
     - ``equipment_not_valid``
     - Only a program that calls Meepearl sees this: ``on`` is to be ``true`` or ``false``. See :doc:`home-assistant`.

   * - Nothing was changed: *the reason*.
     - ``home_assistant_not_valid``
     - Check the address, the token and the names, then save again. See :doc:`home-assistant`.

   * - Nothing was changed: *the reason*.
     - ``mqtt_not_valid``
     - Check the address, the port, the user and the topic, then save again. See :doc:`mqtt`.

   * - Nothing was changed: *the reason*.
     - ``camera_not_valid``
     - Check the name and the address of the camera, then add it again. See :doc:`cameras`.

   * - Nothing was changed: *the reason*.
     - ``timelapse_not_valid``
     - Check the camera and the length, then save again. See :doc:`cameras`.

   * - Nothing was changed: *the reason*.
     - ``growth_not_valid``
     - Choose a camera of the list, then save again. If it was removed meanwhile, load the page again. See :ref:`help-not-growing`.

   * - There is no video of this print.
     - ``no_timelapse``
     - It goes with its print, once this one leaves the history. See :doc:`cameras`.

   * - There is no picture from this camera just now.
     - ``no_picture``
     - Wait a few seconds, or see on the home page what is wrong with it. See :doc:`cameras`.

   * - Meepearl is not run as a service here, so nothing would start it again: restart it the way it was started.
     - ``restart_not_available``
     - Restart Meepearl yourself, the way it was started. See :ref:`Taking a change into account`.

   * - Meepearl could not save this: the folder where it keeps its password and settings cannot be written to. The drive may be full or read-only. Nothing was changed.
     - ``state_not_written``
     - Free room on the drive, or make the folder writable, then do it again: nothing was changed. See :doc:`password-and-settings`.

The computer
~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Words
     - Code
     - What to do

   * - The computer Meepearl runs on did not accept the command. Meepearl may not have the right to stop or restart it.
     - ``host_command_refused``
     - Meepearl's log has the reason: ``sudo journalctl -u meepearl``. With the package, the right to stop and restart the computer comes through ``polkit``: check that ``polkitd`` is installed. See :doc:`internet`.

Printing from a slicer
~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Words
     - Code
     - What to do

   * - These addresses are for slicers, and are not served to a web browser or to a program that presents itself as one. A script must send a User-Agent of its own and leave out the headers Accept-Language, Range, Icy-MetaData, Purpose and Sec-Purpose.
     - ``browser_not_served``
     - Use a slicer or UVtools at this address, not a web browser. See :ref:`Network Printing`.

Other
~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Words
     - Code
     - What to do

   * - Meepearl's page is served over HTTPS only, not over plain HTTP: use *the address to use* instead.

       Meepearl's page is served over HTTPS only, not over plain HTTP.
     - ``https_required``
     - Open Meepearl's page at its https:// address. See :doc:`https`.

   * - Stopping or restarting the computer is available only from the local network, not from the Internet.

       The one-time code is set up from the local network, not from the Internet.

       The password is chosen from the local network, or with the command meepearl set-password, not from the Internet.

       The service for slicers is available only from the local network, not from the Internet.

       The diagnostic report is available only from the local network, not from the Internet.

       The backup of the settings is available only from the local network, not from the Internet.

       The link to Home Assistant is available only from the local network, not from the Internet.

       The link to HomeKit is available only from the local network, not from the Internet.

       Letting applications in is available only from the local network, not from the Internet.

       The link to MQTT is available only from the local network, not from the Internet.

       Moving the plate is available only from the local network, not from the Internet.

       Asking a robot for something is available only from the local network, not from the Internet.

       Setting up cameras is available only from the local network, not from the Internet.

       Changing how to reach the printer is available only from the local network, not from the Internet.
     - ``local_network_only``
     - Do it from a computer on the local network. See :ref:`What is local`.

   * - This request comes from a page that is not Meepearl's, and was refused.
     - ``cross_site_request``
     - Open Meepearl's own page and do it from there. See :doc:`https`.

   * - Meepearl only answers at its own address and at names of the local network. To reach it under another name, add that name to allowed_hosts under [http] in its configuration.
     - ``host_not_allowed``
     - Open the page by Meepearl's address or a name of the local network, or add the name to ``allowed_hosts`` under ``[http]``. See :ref:`The [http] section`.

   * - Send what the browser gave as text, in a JSON object.
     - ``malformed``
     - Reload the page and try again. See :doc:`troubleshooting`.

   * - Meepearl ran into an error. Its log says more.
     - ``internal_error``
     - Meepearl's log says more: ``sudo journalctl -u meepearl``. See :ref:`Other Issues`.

   * - Meepearl cannot be reached. Check that the computer running it is switched on and on the network.
     - ``network``
     - Check that the computer running Meepearl is switched on and on the network. See :doc:`troubleshooting`.

   * - Something went wrong (error *a number*).
     - ``unknown``
     - Reload the page and try again. If it lasts, see :ref:`Other Issues`.
