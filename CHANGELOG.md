## [unreleased]

<!-- This section is written by hand and states the behaviour as it now is.
     Regenerating it from the commit subjects would lose that. -->

### 🚀 Features

- When the supply of the computer Meepearl runs on goes under voltage during a print, the home page says when, how many times and what to do, until it is read or until the next print, and Home Assistant and MQTT are told once for the print. The print is neither paused nor stopped. On a Raspberry Pi alone, and not seen on a real under-voltage yet. Event `under_voltage`, `supply` in `GET /api/print_status`, `POST /api/supply/seen`
- The box that has the resin stirred before a print can tick itself only when the resin has stood for so many hours, since the last print or the last stirring that the plate did to the end: a choice in the settings, before each print as until now to begin with. Where Meepearl cannot tell, because the network has not set the clock yet for one, the box is ticked. The question before a print says how long the resin has stood, and nothing moves until it is answered. Not tried on a real printer yet. `stir_after_hours` in the settings and in `[plate]`, `setting_minutes` and `rested_secs` in `stir` of `GET /api/waiting/question`
- Applications made for OctoPrint, such as OctoApp and OctoPod, can follow a print, and pause, resume or stop it (the page's settings, tab Equipment, off until asked for). Meepearl answers them in the manner of OctoPrint, on a port of its own (5001, `[octoprint] port`), over HTTPS where the page is, from the local network alone. Each has a key of its own, given on the page after a question and taken back there; no print starts from an application, and no G-code nor command to the computer is taken. Written after the documentation of the API of OctoPrint, with none of its code, compared with the source of OctoPod, and not tried yet with the applications themselves. `GET` and `POST /api/apps`, `POST /api/apps/answer`, `POST /api/apps/keys`, `POST /api/apps/keys/remove`, `error` codes `app_keys_full` and `app_request_gone`
- A shared folder of the local network, to drop sliced files from a computer or a phone (`meepearl-setup-pi --only share`, off until asked for; `--only share --undo` takes it back). Samba serves it under a password of its own and refuses it to addresses that are not local; a Samba that the script installed answers the local network alone, over IPv4 (no IPv6 port is opened, and an address that is not local gets no answer), and is stopped when the share is taken back. A file that comes this way, or by ssh, is noticed once it is whole, then written out for the printer, announced and checked like one sent from the page. `.stl`, `.3mf`, `.gcode`, `.zip` and the like are refused there, as on the page, and what macOS leaves for itself (`.DS_Store`, `._model.ctb`) is no longer listed. A file that is still being copied is not printed, whichever way it is asked for (`error` code `file_being_written`); a name the printer cannot be given is listed as not printable; an open list of files refreshes by itself. The service gets one right, `CAP_LEASE`, to know whether a file is still open for writing. Not tried on a real Raspberry Pi yet; `docs/network-folder.rst` says what it cannot prevent
- When the pause to check that a print holds on the plate could not be made, Home Assistant, MQTT and Apple's Home are told, besides the home page: event `check_missed`
- When room runs short on the drive of the files (less than a tenth of it free, or less than 1 GB on a drive larger than 10 GB), the page of the files says so and offers to remove files already printed, the one printed longest ago first. Nothing is removed unless it is ticked and the button is pressed, and never by Meepearl itself. A file sliced again since, the one that prints, is selected or waits, and one still being copied are left out; so is a file printed before this version, until it is printed again. The same window opens at any time from the menu `⋯`. `GET /api/tidying`, `version` in `POST /api/delete_file`, `error` code `file_replaced`
- `meepearl --version` says which version is installed
- What was set from the page can be saved in one file and put back, on another card or after a mistake, from the local network alone and while nothing goes on. No password, token nor key is in the file; what goes with them is to be typed again. `GET` and `POST /api/backup`, `error` codes `backup_not_valid`, `backup_too_new` and `restore_not_now`
- A file is looked over when it arrives: taller than the printer goes, part of it never written or damaged, a layer with nothing on it between two others; not all damage is found, and nothing is refused. `too_tall_mm` and `inside` in `GET /api/file_details`, event `file_to_see` for Home Assistant and MQTT
- A page **Calibration**, opened from the files, with objects to print to see whether a resin is well exposed: a rook comes with Meepearl, made from the one of *Make:* magazine (Brad Hill, LittleRP, CC BY-SA) with our name in place of theirs and a pearl on top, to be sliced for your printer and your resin, or sliced already for nine printers with the times published for a standard resin (`dist/slice-test-piece.py`; not printed yet), in which case one press puts it among the files of the printer, and seven others are listed with what each checks and a link to the site of who makes it
- The rook that comes sliced already has its picture, in turquoise with its pearl, instead of its first layer; the pictures of the guide show it, in the turquoise theme
- A file without a picture is drawn as a tower, in grey in the lists and going up while it prints, or as the figurine of Meepearl (the page's settings, tab Appearance)
- The plate can stir the resin before a print, or vibrate for the resin to drip off sooner, for 1 to 30 minutes, from the home page. On a printer reached by its cable, from the local network alone, only when it is asked for, and after a question each time. It vibrates 5 to 15 times a second, which was calculated for usual resins, low in the vat too, and the page says about how many. To stir, it nears the film as well, down to 0.5 mm, so slowly that the resin has the time to leave, by calculation; or down to the film up to three times, if whoever asks says that nothing hard is in the vat (`touch_film`, `vat_checked`, `error` codes `vat_not_checked` and `film_out_of_reach`; `[plate] stir_down_to_mm` keeps it higher up). It gives up on a printer that is not seen to go as slowly as it is told. The heater, if one is set up, can be on while a print drips, and goes off after. Each move, or half a second of vibrations, is checked by what the printer says of its height, and nothing more is sent once it does not follow. Not tried on a real printer yet. `GET` and `POST /api/plate`, `POST /api/plate/stop`, `error` codes `plate_moving` for a print asked for meanwhile, `update_plate_moving` for an update
- The resin can be stirred before each print started from the page, or before one of them: a setting, off to begin with, and a box in the question that comes before a print. It is done after the wait to be warm, just before the start, the print waits again if it got cold meanwhile, and no print starts if it is not done to the end. On a printer reached by its cable, from the local network alone, and never for a print started elsewhere. Not tried on a real printer yet. `stir`, in minutes, in `POST /api/printer/command/start_print`, `stir` and `stirring` in `GET /api/waiting`, `stir` in `GET /api/waiting/question`, `stir_before_print` in the settings and in `[plate]`, `error` code `stir_local_only`
- Something that opens the lid or takes the plate off can be asked to, from the home page or some time after a finished print, and is waited for until it says that it is done (the page's settings, tab Equipment; none until one is added). It is a script of Home Assistant, or whatever answers at an address of the local network: `docs/robots.rst` says how. Meanwhile, or until somebody has gone to see one that does not say it is done, no print starts from Meepearl, the plate does not move and Meepearl is not updated. Not tried with a real robot yet. From the local network alone: `GET` and `POST /api/robots`, `POST /api/robots/seen`, `GET` and `POST /api/robots/settings`, `error` codes `robot_at_work` and `update_robot_at_work`, event `robot_not_done`
- The guide has a page to print with, step by step from the slicer to the plate, then each task in a few steps (`docs/how-to.rst`), and pictures of the screens as they are, in English and in French. It says which parts were not tried on a real print yet
- A print can be set to be over at a time that is chosen, in the question that comes before it: Meepearl works out when to start, heats a little before where prints wait to be warm, and starts nothing if anything is not as it was. Not tried on a real print yet. From the local network alone; `finish_in`, in seconds, in `POST /api/printer/command/start_print`, `starts_at` in `GET /api/waiting`
- How long a print takes is corrected by how long the past ones really took on this printer, once three of them have ended, or one of the same file: in the window of a file, in the question before a print and in the time of its end. The time of the slicer is still shown beside it. `expected_secs` in `GET /api/file_details`, `GET /api/list_files` and `GET /api/print_status`, where `time_left_source` can be `history`
- The printer can be shown in Apple's Home (HomeKit), with nothing in between (the page's settings, tab Equipment, off until asked for): one sensor says that a print is under way, another that the printer needs somebody, for Home to tell of them on the phone and to start automations. Nothing can be asked of the printer from there. Tried with a program that does as an iPhone does, not with an iPhone yet. It is told by a part of HAP-python kept in `mariner/vendor/pyhap`, without orjson, whose known flaws no version puts right. `GET` and `POST /api/homekit`, from the local network alone
- Meepearl can tell an MQTT broker what the printer is doing and what happens (the page's settings, tab Equipment, off until filled in), for openHAB, Node-RED, Matterbridge or Home Assistant, where the printer can appear by itself. Through Matterbridge, which makes two sensors of it, it can be shown to the applications that speak Matter (Apple, Google, Amazon, Samsung). It only speaks there and listens to nothing. `GET` and `POST /api/mqtt`, `POST /api/mqtt/test`, from the local network alone
- A flaw can be reported in private: `SECURITY.md` says how, and which versions are fixed
- A version comes as a draft whose list of packages is signed by hand before it is out, with an attestation of where each file was built and the lists of what Meepearl is made of (CycloneDX); the guide says how to check a file. A package of a version is not made without a key to check updates with. What the page is made of is in the package with its licences (`licenses/page.md`)
- Browsers can be told to go to the public name over HTTPS alone (`[https] strict_transport`, off unless asked for)
- Passwords made of what is tried first are refused: a row of keys, a few characters over and over, one or two of the usual words with a few digits. One chosen before goes on opening Meepearl
- The password is kept behind a hash six times dearer to guess at (scrypt, N=2^15, r=8, p=3, one of the costs OWASP advises). One chosen before is moved to it at the next sign-in, and signs nobody out. Signing in takes a little over a second on a Pi Zero 2 W
- The READMEs and the first page of the guide say from their first lines that Meepearl comes from Mariner 2, and tell what comes from Mariner from what Meepearl adds; the list of printers says that the community of Mariner confirmed them, with Mariner
- This tool, built on Mariner 2, goes its own way under a name of its own, **Meepearl**, with a figurine for a logo: it is on the page, in the colours of the theme. The package, the commands (`meepearl`, `meepearl-setup-pi`), the service, the folders and the Docker image bear it too; the printer profiles, which are Meepearl's own, are in `meepearl/profiles`. Installed over the package `mariner3d`, `meepearl` takes its place and takes over its settings, password, access keys, history, certificate and firewall: do it when no print is under way (see Coming from Mariner in the guide). The header of the page's key is `X-Meepearl-Key`, and a script of Home Assistant is given `meepearl_event` and `meepearl_file` besides the names it had. An application of one-time codes goes on with the name it was given
- A link to Home Assistant is removed only after a question, and what was changed there and not kept yet is said
- A print is not offered where it would be refused: while another goes on, when the printer does not answer, or on a printer that is only watched. The print that waits for the right temperature is named when another one would take its place
- The words the page shows in English when a request is refused are plainer ("Say whether it should be on or off.", "Meepearl's page is served over HTTPS only, not over plain HTTP", "… is available only from the local network, not from the Internet."); the codes stay the same, and `docs/errors.rst` lists the words. In French, an iPhone is always said to be *jumelé* with HomeKit
- The history and the last print say which day a print ended; the count of layers, the weights and the percentages are written in one way
- The lists of the page are drawn by it where the browser can, the menus of the files are behind the sign ⋯, and the questions have their buttons in one order, the way out first
- The repository is now `jpreculeau/meepearl`; the former address of the repository leads to it, those of the documentation and of the image do not
- When the printer stops answering during a print and there is a camera, the page says whether something still moves in its pictures, and since when or when last. A hint alone: nothing is started or stopped by it, and the pictures are compared in the browser. Not tried on a real print yet
- The page carries its guide, in English and in French: the question mark at the top opens it at the screen you are on, it can be searched, and **What to do?** beside a message leads to what it says of it. It is this documentation, made with the package: it is read without the Internet, and is that of the version installed
- The settings are in eight tabs, each with an address of its own (`/settings/printer`, `/settings/computer`…). What was typed in one is kept while another is looked at
- The small pictures of an object are drawn in the colour of the buttons, as is the icon of the page, in lines like the layers of a print; the window of a file keeps the picture of the slicer
- New colours, **Pearl**, are those of the page until others are chosen or come with the model of the printer
- What was looked at and found good can be said so (**Still good**): the reminder comes back after a tenth more. `POST /api/upkeep/film` and the others take `{"good": true}`, and `GET /api/upkeep` gives `remind_at`
- The computer is not shut down or restarted while a print goes on that needs it, unless the request says that the print is to be lost: `POST /api/host/shutdown` and `/api/host/reboot` answer with the code `print_would_be_lost`, and take `lose_print=true`. Both are in the settings now, under Computer, each behind a question
- One question comes before any print started from the page, from the files too: what Meepearl knows of the print, the resin in the vat, whether to heat first where it is too cold, and whether the last print was taken off the plate. `GET /api/waiting/question` says beforehand what would be asked of the temperature
- When the printer or Meepearl stops answering during a print, the page keeps how far it was, and says when that was; `last_seen` in `GET /api/print_status`. A print that has just ended is said in the bar at the top
- Meepearl can be updated from its settings, where the package holds the key its versions are signed with: a newer version is looked for when that is pressed, and installed with the printer at rest, the heater off and no print waiting. It is done by `meepearl-update.service`, which checks the signature itself; the version before is put back if the new one does not start, and a power cut is recovered from at the next start. The key can be an Ed25519 one, or an ECDSA P-256 one kept in a YubiKey. `GET /api/update`, `POST /api/update/check` and `/api/update/install`
- The page has a new look: round shapes, one large figure for how far a print is, large pictures, and the menu in a floating bar on a phone. The files go by three buttons (all, recent, frequent), the history shows what was printed, up to where a print was stopped, and what wears has gauges. The titles are set in Outfit, unless another typeface is chosen
- The page can be light, or go with the device; it is dark until that is chosen. The colours of a theme are on the buttons and the menu as well. New themes: yellow, rainbow, bear, high visibility (black and white, thick edges, larger letters; what the page starts with where the device asks for more contrast), and colours close to those of Elegoo, Anycubic, Phrozen, Prusa and Formlabs, the last three being what the page starts with for their printers
- Meepearl can watch an Elegoo Saturn 3 Ultra with the first SDCP, a Creality Halot and an Anycubic with Wi-Fi (`link = "sdcp_first"`, `"halot"`, `"anycubic"`): it shows what they do, and sends them no command and no file. `GET /api/print_status` then has `only_watched`, and commands are answered with the code `only_watched`. Not tried on a real machine yet
- Meepearl can print on a Prusa SL1 or SL1S over the network (`link = "prusa_sl1"`), from `.sl1` and `.sl1s` files. The password such a printer asks for is given on the page, kept in the state folder, never told again and only proved to the printer. `password` is taken in `printer_link` by `POST /api/settings`, and `password_set` says whether there is one. Not tried on a real machine yet
- Meepearl can print on a printer that runs Odyssey, the open firmware of the Open Resin Alliance, over the network (`link = "odyssey"`), and reads the `.sl1` files such printers take. The kinds of file taken go by how the printer is reached; `supported_extensions` in `/api/settings`. Not tried on a real machine yet
- Meepearl can speak to a printer over the network, one that speaks SDCP v3, where it only knew the serial cable (the page's settings, or `[printer] link` and `address`). The file is sent to the printer first, which the home page shows and which can be given up; the print starts once it is all there and the printer still says that it is at rest. The layer under way is the one the printer tells. Not tried on a real machine yet. `printer_link` in `/api/settings`, from the local network alone; `sending` in `GET /api/waiting` and in the answer to `start_print`
- The home page goes by the moment. A file that has just come is there with its picture, its resin and when it would end, one press and one question from its print (`GET /api/received_file`); a print that has just ended says how it went and can be started again as easily; during a print the time of its end is what shows first. The question lists what Meepearl knows (made for this printer, resin and vat, temperature, end), then asks what it cannot see: that the plate is empty and the vat filled. On a phone the menu is at the bottom of the screen, with words; the name of the printer and what it does are at the top of every page. The colours, the typeface and the language are in the settings
- While it prints, the dashboard shows the print in pictures: what the cameras see and the layer under way as the screen of the printer lights it (`.ctb` files; `GET /api/layer_picture`), beside the object lit up to about the height reached. One is large, and a press on another puts it in its place; the browser keeps the choice. Layers are read from the file one at a time, only while somebody looks, with rests in between
- What wears is counted, with nothing to do for it (**Upkeep**, in the page's settings): the layers pulled off the film of the vat, how long the screen was lit, how long the fan was on. The layers of prints that failed count too. The fan is counted from the history of Home Assistant, whoever switched it, and while Meepearl was off as well; what is not known is said. One press says that a part was changed, and can be taken back. Set after how much to be reminded: the dashboard then says to go and look, and the window of a file warns if the film will get there during that print. No print is held back (`GET /api/upkeep`, `POST /api/upkeep/<part>`)
- A printer that has a heater, a fan or a light of its own can say so in its profile (`built_in`, or a tick when a model is added): nothing is then asked about it in the link to Home Assistant
- A file printed before is printed again without looking for it: the dashboard shows the last three, and the page of files has those printed lately and those printed often, each with its picture and how its prints went. A name can be looked for by a part of it, and the list of files shows pictures. The prints of the last 500 files are counted apart from the history (`printed_files.json`, beside it), from the history there is to begin with. `GET /api/printed_files` gives them, `GET /api/file_details` gives `prints`, and `GET /api/history` and `GET /api/last_print` say whether the file is gone (`file_gone`)
- A file or a folder can be given another name or put in another folder from the page: the history and the counts of prints follow. Nothing is ever replaced, and what is being printed stays as it is until the print is over, as does a folder the page is sending a file into. The page of files says how much room is left on the drive. `POST /api/move` (`path`, `name`, `folder`), `GET /api/folders`, and `free_bytes` in `GET /api/list_files`
- A print can wait until it is warm enough, where a sensor of Home Assistant is named and that is ticked: Meepearl switches the heater on, and starts the print once the temperatures you set were held for some minutes, an hour at most. Whenever something is not as it was, or is not known, the print is not started and the dashboard says why; nor is one after Meepearl was stopped. Starting a print from the page asks first when it is too cold, too hot, or not known: an application of yours that uses `POST /api/printer/command/start_print` is answered 409 with `too_cold`, `too_hot` or `temperature_unknown` where this is ticked, and adds `warmth=wait` or `warmth=ignore`. `GET /api/waiting`, `POST /api/waiting/cancel`; events `print_launched` and `print_not_launched`
- Which resin is in the vat can be said, once, until the vat is filled with another (the page's settings, or the question that comes before a print; nothing is shown until a resin is added). Each print keeps its name, shown with the last print and in the history, and that question says when the file was last printed with another one. A light that follows the print can take a colour close to that of the resin while it prints, if that is ticked: never blue, violet nor white. `GET` and `POST /api/resins`, `POST /api/resins/in_vat`, `POST /api/resins/remove`; `resin_name` in `GET /api/history` and `GET /api/last_print`, `last_resin` in `prints`, `light_resin` in `/api/home_assistant`
- A light by the printer, named in the settings (`light.` or a plug of Home Assistant), has a switch on the dashboard. One that takes colours can follow the print, if that is ticked: amber while it goes on, red when the printer is to be seen to, green for half an hour once it is finished; it is then put back as it was, and left alone until the next print if somebody changes it meanwhile. None of these colours has blue in it. `light` and `light_follows` in `/api/home_assistant`, `POST /api/equipment/light`
- The part **Access keys** of the settings says what is missing before one can be added, and what puts it right: it writes the command that gets a name and its certificate, ready to be copied, then says until when the certificate lasts and whether the name leads to Meepearl. The login of the DNS provider is typed in the command, never in the page. `GET /api/auth/passkeys/name` for who is signed in. The command and the daily renewal no longer run at the same time, and take the same names as `public_name`
- The page asks which printer this is until it is told or put off, and takes the colours of its family until others are chosen. The list of models goes by brand and model; one can be added by hand, one that comes with Meepearl changed (to give what its vat holds, say), and what was added removed. They are kept with what Meepearl keeps, through upgrades. `GET /api/profiles` gives `added` besides `profiles`; `POST /api/profiles/added` (`profile`, `was`) and `/api/profiles/added/remove` (`brand`, `model`) for who is signed in; a refusal names the `field`
- The colours of the Elegoo Saturn theme are the orange of its maker, and what says that all is well, the marks of a choice and the icon of the page go with the theme
- The dashboard has a switch for the heater and one for the fan, where they are named in the settings. Each shows what Home Assistant says of the plug and when it is to go off, with the temperature. The heater goes on only once its timer runs, and has the fan go on with it; it goes off at any time. Switching the heater on from the Internet, and the fan off while a print is under way or the heater is on, are to be confirmed. `GET /api/equipment`, `POST /api/equipment/heater` and `/fan` (`on`, `confirmed`) for who is signed in
- A fan named in the settings (a plug of Home Assistant) is switched on when the printer answers, when the heater goes on and when a print begins. A timer of Home Assistant, which Meepearl starts again and again meanwhile, has it switched off a time after the printer is (30 minutes to begin with): the documentation gives the automation. If the fan does not say that it is on while it is needed, a message is sent (`fan_not_on` for a script). `fan`, `fan_timer` and `fan_minutes` in `/api/home_assistant`
- The model of the printer can be chosen in the page's settings: slicers are then given its brand, name, screen and build volume, and a file made for another printer is told before the first print. Thirteen models come with Meepearl, a file for each in `meepearl/profiles`, with the address its figures were read at; another can be imported from a file, shown before it is used, and the one in use exported. It comes before `[sdcp]` in the configuration file. Where the profile says how much resin the vat holds (`vat_ml`; of those thirteen, only the Saturn S does: 500 ml, measured by an owner on a Saturn and not published by ELEGOO), the window of a file says when its print takes more (`vat_ml` in `GET /api/file_details`, else `null`). `GET /api/profiles`, `POST /api/profiles/read`, `GET /api/profiles/chosen.toml`, and `printer_profile` in `/api/settings`
- A timelapse can be made of each print (the page's settings, off until a camera is chosen for it): a picture is taken every so many layers, for a video of the length asked for (5 to 60 seconds, 15 to begin with), with the plate at the top of its lift, as the printer says how high it is. The print is neither paused nor slowed down. The video is made with `ffmpeg` (suggested by the `.deb`) once no print is under way, checked, and the pictures are then removed; it is seen and downloaded from the history and the last print, and kept for as long as its print is in the history. No picture is taken with less than 500 MB free. `GET /api/history/<id>/timelapse` gives the video, whose id is `timelapse` in `GET /api/history` and `last_print`; `GET` and `POST /api/cameras/settings/timelapse` from the local network alone
- The dashboard can show a picture of the printer from one to four cameras (the page's settings, none to begin with): a camera on the ribbon connector of the Raspberry Pi, through `rpicam-still` (package `rpicam-apps-lite`, suggested by the `.deb`), or the address of a JPEG picture another device gives. A picture of each is taken every 20 seconds while somebody looks at the page; only the last one is held, none is saved; it is no video. It is taken apart from everything else: neither the print nor the page waits for it. A picture from the network has 4 MB and 15 seconds at most, is asked over HTTPS outside the local network, and a redirection is not followed; what follows `?` in an address is not shown again. The packages put Meepearl's account in the group `video`. `GET /api/cameras` and `GET /api/cameras/<id>/picture` for who is signed in; `GET` and `POST /api/cameras/settings`, `POST /api/cameras/settings/remove` from the local network alone
- A heater named in the settings (a plug of Home Assistant) is switched off when a print is over, however it ended, and when the printer goes silent; if the plug does not say that it is off, a message is sent (`heater_not_off` for a script). It needs a timer of Home Assistant, which Meepearl starts again and again while the heater is wanted, and which has Home Assistant switch it off should Meepearl stop: the documentation gives the automation. Off unless ticked, it is also switched on when a file arrives, and off again if no print begins within a time to set (60 minutes). Meepearl is not a safety device: the heater needs a thermostat and a protection of its own
- The temperature during each print, its lowest and its highest, is noted and shown with it on the dashboard and in the history, where a sensor of Home Assistant is named in the settings. It is read every minute while a print is under way. `GET /api/history` and `GET /api/last_print` give it as `temperature`, null where it was not noted
- Meepearl can be linked to Home Assistant (the page's settings, off until filled in): it has a message sent when a print is finished, stopped by itself or was paused to be checked, or when the printer goes silent in the middle of one, and can run a script of Home Assistant at every event (`file_received`, `print_started`, `print_finished`, `print_stopped`, `print_ended`, `check_pause`, `printer_silent`). It goes through Home Assistant's REST API with a token that does not need to be an administrator's; the token is kept for Meepearl's account alone and never shown again. A print never waits for it. `GET` and `POST /api/home_assistant`, `POST /api/home_assistant/test`, from the local network alone
- The page has a history of the prints: those that ended, newest first, each with its file, how it ended, when it started, its duration, its layers and the volume, weight and cost of its resin, and what they add up to. Nothing has to be entered. The resin is noted during the print, so it stays known, there and as the last print, once the file is deleted or replaced; the costs are worked out from the price set now. `GET /api/history` gives the same (`prints`, `totals`, `kept_at_most`), without reading a file or asking the printer anything. `[sdcp] history_limit` (50) says how many prints are kept
- A print started from Meepearl can be paused once, early on, to see that it holds on the plate: in its supports alone, where a pause leaves no line on the model, and it waits there to be resumed or cancelled. Off unless switched on, for every print (the page's settings, or `[adhesion_check] enabled`) or for one, in the question that comes before it (`adhesion_check=true` or `false` with `start_print`). Where the supports are is found from the layers of the `.ctb` file; when that is not sure there is no pause, and the dashboard says so (`adhesion_check` in `GET /api/print_status`)
- The window of a file, before a print, shows when it would end if started now, the resin it needs and its cost, and warns when the file was sliced for a printer with another screen (`misfit` in `GET /api/file_details`, `null` where nothing tells it is). Nothing has to be entered: the printer's screen is learnt from the prints that completed on it, or taken from `[sdcp] resolution` and `xyz_size` where they are set. The print can be started all the same
- Meepearl follows a print from its beginning to its end with no page open and no slicer connected: its end, duration, layers and resin are those of the print, and one that ended early is recorded as stopped without anything to enter. A print cancelled from the page or a slicer is recorded as stopped up to its last layer; a printer that does not answer for a while does not end the print. The page, slicers and this share one reading of the printer, and nothing but its state is asked for. `[follow] printing_secs` (5) and `idle_secs` (15) say how often, `[follow] enabled = false` switches it off
- The drive the printer reads takes file names with accents and letters of any alphabet: it is mounted with the option `utf8`. **When upgrading:** restart the computer for this to count; if `/etc/fstab` has a line that begins with `/piusb.bin` (on Armbian, or on a Raspberry Pi set up by hand from the original project's guide), first add `,utf8` after `umask=002` in it
- The dashboard shows when the print under way should end, and where that time comes from; between prints it shows the last one that ended (file, completed, stopped or outcome unknown, duration, layers, resin and its cost). The cost is given in a currency: the one of the country in the system's locale, or `[resin] currency` (three letters), a bare number where neither says (`resin_currency` in `GET /api/last_print` and `file_details`)
- `GET /api/print_status` gives a time left worked out from how fast the layers of this print have gone by, once five layers have gone by (`time_left_source` is `observed`; `file`, the slicer's estimate, until then and after a pause) and the time the print should end (`ends_at`, seconds since 1970, `null` while paused). `GET /api/last_print` gives the last print, once it has ended, as the history of prints saw it (file, `completed`, `stopped`, or `unknown` where that could not be told, duration, resin used), or `null`. `[sdcp] history_enabled = false` switches the history off. `GET /api/file_details` and `last_print` give the resin's volume (`resin_volume_ml`) and weight (`resin_weight_g`) and, with `[resin] price_per_litre` or `price_per_kg` set, its cost (`resin_cost`); `null` where the file does not say or no price is set
- A diagnostics part in the page's settings, in the tab Computer (and a link to it from the dashboard when the printer does not answer) says what Meepearl knows of the printer and of the computer: its version, the model, system and power supply of the computer, the serial port and whether it opened, what the printer was last seen doing and its firmware, the free space, the last commands sent to the printer with its answers, and the last problems Meepearl noted; **Download the report** saves it as an English text file to attach when asking for help. Nothing secret is in it (no password, code, key, name or address, no folder, no file name: for a command only the kind and length of the name, for an answer that is not one of the printer's usual answers only its beginning, if known, and its length), and reading it sends the printer nothing while Meepearl knows that a print is on, or without a recent state of the printer (seen ready less than 10 seconds ago). `GET /api/diagnostics` is answered to who is signed in, from the local network alone (`403` `local_network_only`).
- The documentation is published on GitHub Pages (https://jpreculeau.github.io/meepearl/) from `docs/` (English) and `docs/fr/` (French, the whole guide), each page linking to the same page in the other language; the README is also in French (`README.fr.md`); the badges, links and project metadata point to this fork and to its site.
- On an installation from the package, the files named `*.toml` in `/etc/meepearl/config.d` are read after `/etc/meepearl/config.toml`, in the order of their names, each changing only what it sets (a table key by key, a list replaced), so that a script can set a few settings without editing the file the package ships and an upgrade never asks about them. A file is read only if it is a regular file of root's that no other account can write to, in a folder of the same kind; one that is not, or that is not valid TOML, is passed over and said in the log at start ("Configuration: ... is not read: ...") and before the output of each `meepearl` command, without stopping Meepearl. Both packages make the folder.
- The packages (`.deb` and `.rpm`) are now those of this fork, installed from the file downloaded from its releases page; they no longer depend on a package of another repository. Someone who had the original from its repository installs this one over it, then removes that repository's keyring (`sudo apt purge alejandro-md-keyring`); a package of this fork always carries a version above the original's last
- Add support for SDCP
- Brought up to the original project's 1.1.0. From it: the layer shown no longer runs ahead of the print; a resume asked while the plate is still lifting after a pause is answered `409` `printer_busy`, said by the page in its own words and noted in the log as one line; the printer's serial port is kept open and shared by everything that talks to the printer, and opened again by itself after the cable was pulled and put back; ChituManager shows thumbnails, finished prints and the storage over SDCP; packages for the first Raspberry Pi models (ARMv6); the configuration file in the home directory (`~/.meepearl/config.toml`) is really read. Where it had found the same remedies as this version (what is remembered of a file goes by its date and size, a refused upload is said), this version's are kept
- The list of files can be sorted (newest or oldest first, by name, by size), with folders above files, and hidden files (names starting with a dot) left out; the choice is kept by the browser. Each file shows its size and its date. Several files can be picked at once, or dropped on the list: they are sent one after another, a refusal or a question about one does not lose the others, and the page says how many are waiting. `GET /api/list_files` gives `size_bytes` and `last_modified` for a file and `last_modified` for a folder
- Serve the page over HTTPS. Meepearl speaks TLS itself, on port 5443 (`[https] port`), with a certificate it makes at its first start (the `openssl` command of the system; EC P-256, thirteen months, made again in its last month) or one of the owner's (`[https] certificate` and `key`): the password and everything else no longer cross the network in the clear, and nothing else has to be installed. The port in the clear stays for slicers, which speak nothing else, and sends browsers on to HTTPS; nothing of the page's own is answered there any more (`403` `https_required`), a file included, which is refused before any of it is taken in. Over HTTPS the session's cookie is `Secure` and named `__Host-mariner_session`: a browser signed in before has to sign in again, once. `[https] enabled = false` leaves the page in the clear, for a relay that encrypts in front of Meepearl; without the `openssl` command the page stays in the clear and the log says so. A page left open at the address in the clear moves to HTTPS by itself; a browser given `http://` with the port of HTTPS is told so, and one given `https://` with the port in the clear is hung up on at once. A port another program holds is said in one line of the log. An address written with encoded line ends is sent on like any other, not answered with an error. Over HTTPS a script signs in as before, without a `Referer`. **When upgrading:** the port of HTTPS has to be reachable, since the address in the clear now only leads there. A Docker container made with `-p 5000:5000` alone must be made again with `-p 5443:5443` too (or `[https] port` set to the number the port is published under, or `[https] enabled = false`); the same goes for a firewall or a relay that lets through port 5000 alone
- A request refused because it did not come over HTTPS is now noted in the log, like the other refusals; a page asked for in the clear with no `Host` is answered `400` instead of being sent to a name that is not one; the answer to a browser that speaks http to the HTTPS port is also given in French
- Keep for the local network what is not for the Internet, should a port of the router ever be forwarded to Meepearl. What serves slicers (UVtools, SDCP and its discovery), which give no password, and stopping or restarting the computer are refused to an address that is not local (`403` `local_network_only`), a slicer's file before any of it is taken in. Local is this computer, the private ranges, and over IPv6 the network this computer has an address in; not `100.64.0.0/10`, which providers share among their customers, unless listed. `[internet] local_networks` adds networks; `[internet] not_local` takes addresses out, for a router that passes connections on under its own address or a tunnel that ends on this computer; `[internet] host_commands = true` lets who is signed in stop or restart the computer from anywhere. The page itself is answered as before
- Ask for a one-time code besides the password from the Internet: six digits from an application of the phone (TOTP, RFC 6238; nothing new to install on the computer). Set up and removed from the local network alone, by who is signed in (`/api/auth/code/start`, `confirm`, `remove`); until one is, nobody signs in from the Internet with the password (`code_not_set`). A code serves once, which of the password and the code was wrong is not told, and a session opened on the local network with the password alone is asked again once it comes from the Internet. `/api/auth/state` says where the page is seen from and whether a code is set up
- The page asks for the one-time code when it is seen from the Internet, says so where none is set up or no password is chosen yet in place of a form that cannot serve, and has a part of its settings to set the code up with a phone (a key to type, or a link the phone opens) or remove it
- A right password sent with a wrong one-time code is told as a wrong password, noted for what it is, counted through restarts, and after ten with no sign-in between closes signing in from the Internet with the password (an access key still signs in) until somebody signs in from the local network, or the password is replaced other than from the Internet (`403` `code_locked`); the page and the documentation say that a code works once, and that a wrong code may be the owner's own (mistyped, or used a second time)
- The page and the server's sentences are plainer where an access key cannot be made or used: a key made at another address shows the address Meepearl expects, the missing public name says that Meepearl is restarted for it to count, and the closed Internet says that an access key still signs in.
- The page's recent sign-ins mark an access key refused as possibly copied with "To check:"; asking again from the sign-in screen that has no code to offer says when nothing has changed or Meepearl could not be reached; a list of access keys filled up elsewhere is read again, and the page says it is full
- A file dropped beside the list of files, on any page, no longer replaces the page (and a send under way); "Try again" on the screen that says Meepearl is not set up yet says what it asks; the dialog that asks to go on although the printer does not answer is read out whole when it opens
- Remember the latest sign-ins and attempts (when, what, where from; never what was typed; wrong passwords folded and kept apart, so that a crowd of them pushes nothing out) and show them in the page's settings and, at sign-in, how many wrong passwords and wrong codes were sent since the visit before (`GET /api/auth/journal`; signing in answers `wrong_since_last_visit`, `wrong_since_last_visit_or_more` and `wrong_codes_since_last_visit`)
- `[internet] public_name` is the name Meepearl has on the Internet: answered to without being listed under `allowed_hosts`. `[internet] public_port` is the port the router listens on for HTTPS where it is not Meepearl's own. A certificate renewed by a program of its own is taken within seconds, without a restart: connections under way keep theirs, and a pair that cannot be used leaves the one in use
- Hold under load from the Internet: its connections are held to part of those Meepearl takes at once (24 of 64, 8 for one address) and one device of the local network 36, so that neither shuts the others out; new connections are limited for one address and for the Internet as a whole; one that asks nothing within ten seconds, or nothing more for thirty, is closed. A connection from the Internet has four requests answered of those it sends in one go, and a reader that takes nothing of what waits for it is given three seconds from the Internet, a minute on the local network: a few connections asking for much and reading nothing used to stop every answer. The service may hold 4096 files open
- `meepearl set-code` and `meepearl reset-code` set the one-time code up, or do away with it, from a terminal. Replacing or doing away with the code signs out, for good, whoever had signed in from the Internet with it; replacing it asks for the password, as removing it does. Seen from the Internet, the part **Computer** of the settings says that the computer is stopped and restarted from the local network alone, in place of buttons that would be refused
- A password has at least 14 characters, with nothing asked of what it is made of; a shorter one chosen before still opens the page. It is no longer chosen from the Internet (`local_network_only`): from the local network, or with `meepearl set-password`. Wrong passwords sent from the Internet are counted together whatever their addresses: past 20 within the hour, signing in from there is closed until they grow old (`429` `sign_in_closed`), while the local network signs in as before
- Ask for a password. One password opens Meepearl's page and everything the page does (files, print commands, shutting down, settings); it is chosen at the first visit and kept as a hash (scrypt) that does not give it away. Who is signed in stays so for a month from the last visit, through restarts; changing the password signs every other page out. After a few wrong passwords the next attempt waits, up to half a minute. A file sent by who is not signed in is refused before any of it is taken in. The interfaces slicers speak (UVtools, SDCP) know nothing of passwords and are not behind this one: each has a switch
- The terminal commands `set-password`, `set-code`, `reset-password`, `reset-code` and `reset-passkeys` write and clear where Meepearl reads (the folder under `[state]`, or `~/.meepearl/state` in the home of its account when the first is absent and cannot be made), clear an old file left in the spare folder and say so, leave alone a folder reached through a link or of another account (and end as failed), end as failed too when the folder Meepearl reads is not its account's, say why the page is shut and how to put it right when the folder Meepearl reads is one of those or not a folder at all, and name the folder Meepearl reads. Where a record cannot be kept, `set-password` and `set-code` advise `sudo` only for a refusal of rights to an account that is not root, and else to free some space or put the folder right. A reset that removed something from the folder Meepearl reads is noted in Settings, Access, Recent sign-ins ("terminal" for place, shown as "This computer"), or says that it could not be noted
- A password that is lost is cleared, not read back: `sudo meepearl reset-password`, or a file named `reset-password` on the card's boot drive, obeyed at the next start. The next visit chooses a new one
- On an installation from the package, the `sudo meepearl ...` commands read the settings the service reads (`/etc/meepearl/config.toml` alone, not a `config.toml` of the folder they are run from or of root's home) and act on its folder alone, with no spare folder in root's home; run by hand, nothing changes
- `sudo meepearl set-password` chooses or replaces the password from a terminal, so that nobody else on the network gets to choose it first; the commands about the password no longer load the server
- Signing in also gives the page a key of its own, sent with each request: the session's cookie, which a browser sends to every program served from the same computer whatever its port, opens nothing without it (except the picture of a file)
- Changing the password makes a new key for sessions: nothing signed with the old one, or forged from a copy of the state directory, is taken. A program that is sent the cookie without the page's key can neither sign the reader out, nor use up their attempts, nor put another of their sessions in front of this one
- Signing out ends the session for good: its cookie is of no use afterwards, and an answer that was on its way no longer signs the browser back in (the cookie is sent again only when the session changes)
- When the state directory cannot be used (it belongs to another account, the drive is read-only), the page says so and lets nobody in, and the slicers' interfaces stay off, instead of offering whoever comes first to choose a password
- Of several passwords chosen at the same moment at the first visit, one is kept and only who chose it is signed in; of several attempts sent together after wrong ones, one is looked at; wrong passwords are counted for each computer (a few of them, the rest together), so that those sent from one do not keep the owner waiting on another; the few passwords everybody tries first are refused
- A slicer interface that is switched off is sent no file either: a large body for UVtools is refused before any of it is taken in. Where no state directory can be made at all, the slicers' interfaces stay off as they do when it cannot be used
- `meepearl reset-password` run by an account that may not look into the state directory says so, instead of saying that no password was set; `meepearl set-password` run without `sudo` beside the service no longer keeps a password in that account's home, where the service would never read it
- After `meepearl set-password` or `meepearl reset-password` run while Meepearl is running, who signs in next stays signed in through the next restart; the form to sign in left open while the password was cleared offers to choose one instead of saying "wrong password" for ever
- A password or a setting that cannot be kept because the state directory cannot be written (drive full or read-only) is said as that (`state_not_written`), and is not counted as a wrong password
- The page: an answer that refuses, after a restart from the page, is Meepearl being back; a page that is open shows that Meepearl is shut when what it keeps goes out of reach; a slow answer asked for before signing in no longer puts the form back; a refusal sent again is announced again; the session being over is said once
- A state directory given to another account while Meepearl runs, or a password in it that cannot be read (put back from a copy with other rights), shuts the page with the reason, instead of "wrong password" for ever to who types the right one
- A file Meepearl keeps that cannot be read for a moment (a card that falters, too many files open) is no longer taken for one that is not there: the page answers that it is unavailable for that request (`state_unavailable`), nothing is chosen or written in its place, and the journal of sign-ins keeps what it held
- The name of an access key is no longer cut by the page: a name of 40 characters that ends with an emoji is sent whole, and a name the server finds too long is said under the field; `meepearl set-password` and `meepearl set-code` no longer say to start Meepearl once where Meepearl, run under the same account, could not make its folder either; a file dropped on the form to sign in is left where it was, as on the pages, instead of being opened by the browser
- A sign-out that cannot be kept because the state directory cannot be written says that this browser is signed out and why (`signed_out_not_kept`) instead of "nothing was changed", and the page shows the sign-in form at once; the page's first look answers "unavailable" rather than "signed out" while what tells whether the session is in force cannot be read
- The list of files given to UVtools leaves out a link that leads out of the files folder; starting a print of a folder whose name looks like a file answers `name_is_a_folder` instead of `file_gone`; the log says which settings wait for a restart when one is changed; the page says that wrong passwords were sent since the previous visit also when their count was not kept, in its notice and under Recent sign-ins; a print refused because a folder has taken the file's name closes the file's details and fetches the list again
- Access keys: a key removed and added again is a new one for the sessions it opened before, which stay ended; a key being made when `meepearl reset-passkeys` is run is not kept; the log says when sign-ins waiting are dropped for too many, and when the record of keys is there and cannot be used (at most a line a minute each)
- The answer that says the page is shut (`state_unavailable`) points to Meepearl's log for the folder it cannot use, as the page does, instead of carrying its path; the log names the folder asked for and the one in use, now and then while the page stays shut
- A state directory that goes while Meepearl runs (moved aside for a copy to be put back) is not made again, empty: the page shuts until Meepearl is restarted. Meepearl and the commands about the password go by one rule for the folder they use, a folder reached through a link included
- A state directory that can no longer be written while Meepearl runs (a card gone read-only during a print) does not shut the page: the password is still read, the print can still be watched and stopped, and what cannot be kept is said when keeping it is asked for
- The page's own panels ("Meepearl cannot be reached", "The files could not be listed", "The settings could not be fetched") are not shown for a refusal that the screen replacing the page explains; nothing fetched under a page that went is drawn again when it opens; focus has a place whichever screen gives way to another
- `meepearl set-password` left at its prompt (Ctrl-C, Ctrl-D) says that nothing was changed
- The page says once, in the screen that replaces it, that the session is over, that the password was cleared or that Meepearl is shut, whatever was being done; a failure that is about no field (Meepearl out of reach, a drive that is full) marks no field as wrong; focus has a place when the page shuts, and goes back to "Try again" when Meepearl is still not reached
- Settings that can be changed from the page, once signed in (`/api/settings`): the printer's name, the two slicer interfaces, and taking a printer that does not answer for switched off without asking. They are kept in the state directory and come before `config.toml`. Meepearl can be restarted from the page where it runs as a service
- A cookie of the same name set by another program on the same computer (they go by host name, not by port) no longer signs everyone out or keeps the page from acting: every cookie of that name is tried, only one Meepearl signed is taken, and one that is signed in comes before one that is not
- Access keys (the lock of a phone or computer: fingerprint, face or code) stand for the password and the one-time code together. They are added, listed and removed in Settings, in the tab Access, under a part of their own (`/api/auth/passkeys`, with `start`, `finish` and `remove`): ten at most (the number, and the longest name of a key, are said by the server in `/api/auth/passkeys` as `most` and `name_at_most`, and the page follows them), the password asked to add one and to remove one, a key being made good for three minutes (`passkey_not_started` after that, in words that carry no number on the page), and only where the page is open at the public name over HTTPS, at the address of `[internet] public_port` or at the port Meepearl serves on (a key made at the name with another port is refused). The sign-in screen offers "Use an access key" above the password where a password is chosen, a key is kept and the page is open at the public name (`/api/auth/passkeys/signin/start` and `finish`). A key asks for no one-time code, even where none is set up, and is still accepted after ten wrong codes have closed the password; no key signs in while no password is chosen. A key that is refused counts like a wrong password: it is made to wait after three, and past 20 failed sign-ins within the hour signing in from the Internet is closed (`429` `sign_in_closed`), keys included. Signing in this way is told as signing in with the password is: the page's key, and how many wrong passwords were sent since the visit before. A key that is removed ends what it signed in from the Internet: a browser signed in with it is no longer answered from there, and at home it stays signed in until the password is changed. "Only access keys from the Internet", a box under the list, turns away the password and the one-time code from the Internet (`403` `passkeys_only`) and leaves the password as it is on the local network. It is changed with the password, needs a key kept and a public name to be turned on (`/api/auth/passkeys/only`), and from the Internet needs the page to have signed in with a key (`passkey_session_needed`); the last key cannot be removed while it is on (`passkeys_only_last_key`). Turning it on signs out for good every browser that had signed in from the Internet with the password and the code (at home they stay signed in); turning it off lets them sign in again but revives none. Upgrading signs such browsers out once. `/api/auth/state` says whether keys are kept (`passkeys_set`), whether the page is open where they can be used (`passkeys_here`) and whether the password is accepted where the page is seen from (`password_here`); there the sign-in screen says that only access keys are accepted. The journal of sign-ins lists keys used, refused (`passkey_refused`, kept apart with the wrong passwords) or possibly copied (`passkey_copied`), added and removed, and the setting turned on and off. A record of access keys that Meepearl cannot use (damaged, or open to other accounts) is not written over: it is moved aside as `access-keys.unreadable` in the state folder, closed to other accounts, never read again, and done away with when the list of keys is first read thirty days later. `meepearl reset-passkeys`, from a terminal (`sudo`), removes the record of access keys (readable or not), the one set aside and the setting "Only access keys from the Internet", with no password. It says that the password and the one-time code sign in from the Internet again only where the setting was on, adding, where a one-time code is set up, that browsers signed out from the Internet when the setting was turned on stay signed out; where no one-time code is set up it says so instead and names `meepearl set-code`; where it cannot remove everything it says what is left. It leaves the password, the one-time code and sessions as they are: sessions closed by the setting stay closed.
- The set-up script can put a firewall of Meepearl's own on the computer for the Internet (`sudo meepearl-setup-pi --only firewall`, Debian 13 or Raspberry Pi OS based on it, nftables needed): from the local addresses (see `What is local`), except those under `not_local`, everything goes as before, from any other address Meepearl's HTTPS page alone answers, with the same list of what is local as the rest of Meepearl (`[internet] local_networks` and `not_local`); a computer at home that comes by this computer's IPv6 Internet address gets Meepearl's page alone; anything else is refused at once. It checks first (another firewall manager, settings it cannot read, rules nft refuses, a connection open now that it would limit) and says how it treats a VPN and what it does not cover (ports published by containers). It is put on for 5 minutes as a trial, taken away by itself unless confirmed from a new ssh session with `--only firewall --confirm`, and then loaded at each start; `--only firewall --undo` takes it away. The `.deb` carries the program and the units (`meepearl-firewall`, `meepearl-firewall-undo`) and enables nothing; `nftables` is recommended; `sudo apt remove meepearl` takes the table away, and `apt purge` forgets that it was kept
- `meepearl check-internet` (also `sudo meepearl-setup-pi --check`) looks, without changing anything, at what is left to do to be reached from the Internet: the settings, the certificate and its renewal, signing in, the name, the firewall and whether visitors are seen as coming from the Internet. Each line begins with `ok:`, `to do:` or `cannot tell from here:`; it ends with 1 when something is to do. Nothing is sent but the look-up of the public name
- `sudo meepearl-setup-pi --only certificate --undo` has Meepearl use its own certificate again and stops the renewal; the login and password of the DNS provider, the settings and the certificates are kept; the public name it had set goes with it, so signing in with an access key, and from the Internet by that name, is off until the part is run again or `public_name` is set

### 🐛 Bug Fixes

- Removing the package (`apt remove`) stops Meepearl and the drive of the printer: Meepearl went on running without its files. An upgrade still leaves the drive alone
- Show the previews in their own colours: red and blue were the wrong way round, as the file window showed them
Security

- A crowd of connections to the port of SDCP no longer ends Meepearl. That port takes 64 at once, 16 of them from one device, closes those that ask for nothing within half a minute and a client that reads nothing of what it is sent, and takes in 8 files at a time from one device; a name of the printer sent by a slicer has 64 characters at most
- What closes signing in from the Internet no longer tells a stranger that the password they sent was the right one; the journal still says it
- The Docker image starts. The guide publishes its ports over IPv4 alone, for a visitor over IPv6 not to pass for a computer of the house
- The service is held to less of the system: no right of the administrator's, no system call it has no use for. The `.rpm` no longer has the right to start an update service it does not come with
- The packages are built with one version of Poetry, from the very files the lock names (their versions alone for `armhf`)

Starting

- When a port Meepearl needs is used by another program, the service now stops and says so, where it restarted every three seconds; the check is made before anything else is done, so the cache is not emptied and read again at each turn. A restart asked from the page is still followed by a start
- The page is found whatever folder Meepearl is started from: in the virtualenv's own folder (where the packages put it), else in the `frontend/dist` folder of the sources, and no longer in the folder Meepearl happens to be started from

File names and paths

- Where the page has not been built (no `frontend/dist/index.html`), a request for it is answered `503` with a plain text saying so and how to build it (`npm install && npm run build` in the `frontend` folder), and the log gets one line, not a stack trace for every request
- Refuse to make a folder more than 16 deep (`folder_too_deep`), and go through folders nested to any depth without failing: a long chain of folders, made a request at a time, kept Meepearl from starting again
- Keep uploaded file and folder names instead of rewriting them, and refuse those that cannot be used safely: a quote, a control character or line separator anywhere (ends included, instead of trimming it), text that is not valid Unicode, and names the printer's FAT filesystem cannot store
- Validate the file name before a print is started, from every interface, and send the printer the path it knows whatever form the client used
- Check the file extension before printing from UVtools, and trim an uploaded file's name before looking at its extension on every interface
- Keep every client-supplied path inside the files directory, on every route
- Delete or replace a symbolic link itself, not what it points to, including a link whose target is gone; do not read or show what a link leads to outside the files directory
- Keep listings whole when they hold a dangling link, a link that leads back to itself or a file that cannot be parsed, and quick in large folders
- Answer 404 instead of 500 for a missing folder, an unknown printer command, or a file or folder that disappears during a deletion or an upload
- Refuse to upload a file onto the name of a folder
- Let a leftover whose name is no longer allowed be deleted from every interface
- Keep line breaks out of the logs, whether they come in a client-supplied name or value, in the path of a request, or in the name of a file already on the drive

Uploads

- Write each upload to its own temporary file and move it into place in one step, so that a failed or refused upload leaves the previous file intact; remove leftovers at startup
- Keep transfers in progress out of reach of every route, whatever the case of their name, and check once more right before a removal
- Refuse to delete a folder over SDCP while a file is being uploaded into it
- Keep SDCP transfers apart by client address as well as id; refuse a chunk that names another file or size, or that comes from the middle of a transfer that is not under way; let a client end its own transfer only
- Validate the upload id and the declared MD5 of SDCP transfers
- Abandon an SDCP transfer that has received nothing for five minutes, with or without a client connected, and leave nothing behind after a refused, failed or abandoned one
- Refuse an SDCP transfer whose last bytes could not be stored, instead of replacing the previous file with a short one
- Treat a bare string in an SDCP delete request as one path, and report entries that are not paths as failures
- Accept files up to 2 GB by default, from the web page and from slicers, and make the limit a setting (`max_upload_size_mb`); before, the web page and UVtools stopped at 1 GB, and SDCP had no limit
- Refuse an SDCP transfer that announces no size: it could never be complete, and was written without end
- Keep a file on a drive while it arrives (`spool_directory`, `/var/tmp` by default) instead of in `/tmp`, which on current systems is held in memory
- Write a file sent by UVtools as it arrives instead of holding it whole in memory

Printer and prints

- With a printer Meepearl sends its files to over the network, which prints from its own memory, a file can be replaced, renamed or removed while the printer is off, says nothing clear or prints a file that is not here. The one being sent and the one it is known to print stay as they are
- A print whose end was lost by the history in a power cut is no longer counted twice for its file
- The progress of a printer that gives a percentage and no layer is shown as it gives it, where the first layer and a wrong end were; slicers are told the layers of a print whose file is not here
- Let only one request at a time talk to the printer's serial port
- Refuse to replace or delete the file being printed, or a folder holding it, however the print was started
- Protect a file from the moment its print is started through Meepearl, for half a minute or until the printer reports the print; not when the print cannot have started
- Refuse to start a print while the printer reports one, or until it reports the one Meepearl just started (`print_in_progress`, `print_just_started`)
- Check that the file can be printed at the moment the command is sent, with file changes held off
- Leave existing files alone unless the printer says clearly that it is not reading them; new names are always accepted
- Tell apart a printer that answers unclearly from one that sends nothing at all, late answers included, and ask again a moment later after an unclear answer
- Let a web API client override the refusal only for a printer that was asked and stayed silent, once the user has confirmed that it is switched off
- Handle a failure of the serial line, of any kind, in every printer command, while the port is being opened and while it is being closed
- Keep the dashboard working when the file being printed cannot be read
- Check that the computer accepted a shutdown or restart asked for from the web page, and say so when it did not (`host_command_refused`), instead of answering that all went well
- Pass over an SDCP message that is valid JSON but not an object, instead of dropping the client
- Read the firmware version from boards that end lines with CRLF, and treat undecodable bytes from the printer as a bad answer instead of crashing
- Answer the SDCP discovery broadcast without waiting on the printer, with the firmware version read when the service starts
- Over SDCP, send the resin figures of each print (the slicer's volume and weight read from the file, the density they give, the layer count, and the volume used so far, estimated from the share of layers reached when the print did not finish), with zeros where a file has no estimate, so that ChituManager shows grams instead of "NaN g"; a figure in a file that is missing, negative or not a number reads as 0 and does not stop the file from being listed or printed
- Over SDCP, report how a print ended (stopped or completed) for a minute, then read idle again, instead of keeping it in the status until the next print; a client connecting later still adds the print to its history

Requests from the web

- Refuse, on the web API and SDCP, what a page of another web site has a browser send when the browser says where it comes from (`cross_site_request`): a form posted, a WebSocket, a request whose answer a script reads. Such a page could start, stop or delete without anyone asking
- Refuse browsers on the UVtools routes, which act on a plain GET (`browser_not_served`): a link or a picture on any page was enough to start or stop a print or delete a file, and over plain HTTP a browser says nothing of where such a request comes from. Programs that send what browsers and media players send are refused too; a script that calls itself a browser, as PowerShell does, must give itself another name
- Answer only to an IP address or a name of the local network, unless told otherwise (`allowed_hosts`), so that a web site pointing its own name at the printer cannot read or drive it (`host_not_allowed`); a browser is shown what to add to the configuration
- Send with Meepearl's answers the headers that keep the page from being shown inside another site, its scripts to Meepearl's own, and its data and pictures from being loaded by other sites. Meepearl can therefore no longer be embedded in another page, a home automation dashboard for one
- Add a setting to switch the UVtools routes off (`[uvtools] enabled`), beside the one SDCP has; a switch set to anything but `true` or `false` counts as off, and settings that are passed over are named in the logs at start
- Keep what went wrong inside out of error answers: no call trace for a printer error (`printer_error`), a plain answer for an error nobody planned for (`internal_error`), debug mode off; the cause goes to the logs
- Say that a file could not be stored (`upload_not_stored`) when an upload fails for want of room, on the printer's drive or where uploads wait. An upload that announces a size larger than the room where uploads wait, less 64 MB left to the system, is refused before any of it is taken in; the file itself is counted too where files are kept on that same drive
- Refuse a request with a body as soon as its headers are in when it comes under a foreign name or from another site, whatever address it is sent to, or when it is too large for the room: the web server used to take in and store the whole body first, up to the largest size allowed, before anything was checked. Only the addresses files are sent to take a body over 512 KB (`request_too_large`)
- Close a connection that has said nothing for a minute or so (it was two to two and a half), and name at start the entries of `allowed_hosts` and `allowed_origins` that are plainly malformed
- Add `[http] allowed_origins` for a relay in front of Meepearl that asks it under another name or port than the browser used. A name in `allowed_hosts` no longer makes pages served under it Meepearl's own
- Keep the page out of caches, and the cookie that goes with its token out of what other sites have the browser post or load (it still goes with a link followed to Meepearl, and with anything asked by a page served from the printer's own address on another port)
- Show a file's preview where it is asked for instead of sending it as a download, so that another site cannot tell from a download starting whether a file of a given name exists
- Write refused requests to the log, with who sent them, what they asked for and what they said, once a minute at most for the same client and reason, which bounds what a web page can have written, not a device of the network
- Keep a page left open able to act: its token was refused after an hour, so that a page open on a long print could no longer pause or stop it until reloaded. The token now lasts until Meepearl restarts (or a month), and the page then asks for a new one by itself and sends its request again (before sending a file it makes sure of its token first); if that fails it says to reload (`token_refused`)

Reading files

- Show the details and preview of the file that is there now, after one was replaced by another of the same name
- Keep starting up when a stored file cannot be read, and prepare every other file, those in folders included
- Check every size, count and position a file states about itself against the size of the file before acting on it
- Limit the preview picture to the size of a thumbnail and to the bytes such a picture can need, decode it in a fraction of the memory, and render one at a time, so that a damaged or crafted file costs a request about ten megabytes at most
- List a file whose transfer stopped part of the way as one that cannot be printed, so that the web page does not offer to print it; that covers every anti-aliasing pass of a `.cbddlp` or `.photon` file, and a file that holds no layer
- Find out once per version of a file that it cannot be read, and log the reason then, instead of at every listing
- Keep one remembered entry of each kind per file, replaced with the file; before, every version of a file added entries, and past 500 of them files were read again at every listing
- Start from an empty cache, keep it near 64 MB and 4096 entries by dropping the oldest, and keep working when it cannot be written
- Read the layer table of a file in blocks, and of each layer only what is needed: the longest table allowed took seconds, during which other requests waited
- Do not use a cache folder that is reached through a link, is where the models are, or belongs to another account; use a folder of the service's own instead. The folders above it are not checked: keep the cache directory out of places other accounts can write to
- Let requests that arrive together for the same file share one read
- Do not remember what was read of a file that was replaced during the read
- Compare the signature of an encrypted CTB file in full
- Refuse a file whose layer height, height or bed size is not a number: the status of its print answered with an error at every request
- Name the preview download of a file whose name has characters outside Latin-1; it answered with an error
- Answer 422 with the code `file_unreadable` for the details or preview of a file that cannot be read, 400 for a kind of file Meepearl does not read and 404 for a file removed meanwhile, instead of 500; a read that fails for another reason answers 500 with the code `file_read_failed` and no internal detail
- Read `.cbddlp` and `.photon` files of the first format version, which have no slicer settings
- Leave the companion files macOS writes (`._name`) out of the start-up reading

Web interface

- Show why an upload or a deletion was refused
- Ask before deleting or replacing a file while the printer does not answer; withdraw the question when another file is shown
- Take one upload at a time
- Serve the page's typefaces with the page instead of fetching them from Google Fonts: nothing is asked of another site any more, which told it who opened the printer's page and left the page without its typeface where there is no way out to the internet
- Set the page in Atkinson Hyperlegible, drawn so that letters and digits that look alike are told apart, and let the reader choose OpenDyslexic instead (palette button, "Typeface"); both are free (SIL Open Font License), and their licences are shipped under `/licenses/`
- Keep the page working in a browser set to keep nothing: it showed a blank page
- Read the page in English or French: the browser's language at first, the reader's choice afterwards (palette button, "Language"). What the server refuses is said in the page's language too
- Ask before cancelling a print, naming the file and how far it is, and before deleting a file; set the button that cancels apart from the one that pauses
- Say how every action went: a command the printer did not take, a print that could not be started, a list of files that could not be fetched no longer pass in silence. Tell "Meepearl cannot be reached" from "the printer does not answer", and say what to check for each
- Show how far an upload is, say that it is being finished once all of it is sent, and say when the file is in. Any file can be picked: some phones offered none when told which kinds the printer takes, and the server says which it does
- Send a command once however often its button is pressed, and say that it is under way
- Say why a folder could not be made (`folder_exists`, `name_not_allowed`, `folder_not_created`, `folder_too_deep`) and why a file was not taken or cannot be printed (`name_not_allowed`, `type_not_supported`, listing the kinds that are)
- Say that a file is no longer there when it was removed since the list was shown (`file_gone`), close its dialog and fetch the list again; offer the way up from a folder that cannot be listed
- Say that the printer did not answer when it sent nothing back to an order to stop, instead of taking the print for cancelled
- Do not ask again, three times over, what the server has refused
- Leave a dialog open when a message shown above it is dismissed
- No longer offer to give up an upload once the whole file has gone: the server stores it then, and the page said "upload cancelled" of a file that was there
- Do not send a file whose name or kind the server would plainly refuse: it was told so only once all of it had been sent
- Stop waiting after five minutes (more for a large file) for the answer to a file that has all gone, say that it may be there, and fetch the list again
- Say what the printer did not take in the page's own words in English too, instead of "unexpected response: ''"
- Shutting down or restarting: when nothing answers, say that the computer may be going down or may not have been asked, instead of that it is going down; ask once however often the button is pressed, and say that it is being asked
- Say that a folder is no longer there (`folder_gone`) instead of "error 404", and that a folder has the name a file was sent under (`name_is_a_folder`)
- Show messages at the top of a phone's screen: at the bottom they sat on the buttons they were about
- Close the messages with Escape from anywhere in the page, show all of them rather than a stack whose hidden ones took focus unseen, set them in the typeface the reader chose, and move on to the next when one of several is closed
- Keep the name of a file being sent readable on a narrow screen: the button to give up goes under it
- Put focus back where it was when the last message is closed, name the place of the page that shows a file being sent, and let a long message be scrolled on a short screen
- Break a long file name in a question rather than let it push the question and its buttons off a phone's screen
- Close a message shown above a dialog with Escape, before the dialog: the keyboard could not reach it, and it could cover the dialog's buttons. Show where the keyboard is on the button that closes a message
- Give focus a place to go when what it was on goes away: the upload bar, the buttons of a print that is over, a list that could not be fetched; and put it back on the name of a folder that was refused
- Let the browser keep the page's scripts, styles and typefaces for good (their names change with their content), and carry OpenDyslexic in one form instead of two
- Call the two times of a print what they are: estimates
- Make the page usable without seeing it: name every button and link at every width of screen, announce the state of the printer and what is loading, label the field of a new folder, give the page a main area, a link to skip to it, a title of its own in the browser's tab, and say which page and which choices are the current ones other than by colour
- Make it readable: text, the red of errors and the Elegoo Mars theme are set apart from their ground (4.5:1), the edge of fields can be seen (3:1), no text is smaller than 12 px, and dialogs and menus are dark like the page they open on
- Stop what turns or pulses without end for a reader who asked their system for stillness
- Keep the keyboard's place: focus goes back to what opened a dialog when it closes, stays on a button while its command lasts, goes to the content when another page is shown and to the list when a folder is opened, and is not left under the bar at the top
- Let dialogs and menus scroll when the screen is too low for them (a phone held sideways, a zoomed page), with the choice that destroys nothing first
- Keep an error on screen until it is closed; say why a folder could not be made by the field it is about; say aloud that the computer is going down
- Go on showing an upload on whichever page is shown, say how far it is a quarter at a time to those who cannot see the bar, let it be given up, and warn before the page is left while it lasts
- Write durations, percentages and decimals as each language does
- Sign-in and first-visit screens, a Settings page (printer's name, slicers' switches, the question about a silent printer, changing the password, signing out, restarting Meepearl), in English and French; the page asks for the password again by itself when its session is over

Installation and what is kept

- Keep the key that signs sessions from one start to the next (`[state] directory`, `/var/lib/meepearl` by default, for Meepearl's account alone): a page left open goes on working after Meepearl or the computer restarts, without asking for a new token
- Keep the cache out of `/tmp` (`/var/cache/meepearl` by default), where any account could make its folder before Meepearl did; the history of prints shown to slicers moves to the state directory and now outlasts a restart
- Service: give it its two folders (`StateDirectory`, `CacheDirectory`), start it again when it stops, put a ceiling on what it writes to the log (300 lines per 30 seconds: any device of the network can have lines written), and keep it from what it has no use for (`NoNewPrivileges`, `ProtectSystem=full`, `ProtectHome=read-only`, `PrivateTmp` and others). The serial port, the network and the folder of files are left as they are
- Docker: `/var/lib/meepearl` is a volume
- The service reads users' homes without writing to them: a `files_directory`, `spool_directory` or state directory under `/home` needs a drop-in with `ReadWritePaths=` (see "Password and Settings")
- Build and release workflows name every action they run by its commit rather than by a tag that can be moved
- The "Shut down" and "Restart" buttons of the page now work on an installation from the package: its account is given the right to stop and restart the computer, and nothing else (a rule of `polkit`, which the `.deb` recommends and the `.rpm` requires). Without `polkit` the buttons are refused, and the page says so, as before
- The package of one Debian release is refused by another instead of installing and not starting: it asks for the minor version of Python it was built with (`python3 (>= 3.13~), python3 (<< 3.14)` for a build on Debian 13), since its virtualenv links to the system's Python. Its installation no longer writes every command it runs into the output
- A new installation of the package no longer enables or starts Meepearl by itself, and prints the command to run (`sudo meepearl-setup-pi`); it starts once its password is chosen. An upgrade starts again a Meepearl that was running, on the new version, and leaves stopped one that was stopped; after an upgrade, the package says how to choose Meepearl's password when none is chosen yet. With the original package installed before, Meepearl keeps running and keeps its password once this package is installed over it
- The package warns, when it is installed, that an account named `meepearl` exists that is not a system account (an ordinary one, or root): the service and the `meepearl` commands would use it, and the set-up script will not set it up
- Run for the service where `/var/lib/meepearl` does not exist yet, `meepearl set-password` and `meepearl set-code` say to run `sudo meepearl-setup-pi --only password`, which makes the folder and asks for the password, in place of "start Meepearl once first"; run by hand, they say what they said
- The set-up script can get a certificate from Let's Encrypt for the name Meepearl is reached by from the Internet (`sudo meepearl-setup-pi --only certificate --domain NAME`, Debian 13 only), with lego and the DNS of BookMyName or another provider: a trial first, then renewed by itself each day when due. The `.deb` carries the renewal's service and timer (`meepearl-acme-renew`), and neither enables nor starts them; the `.rpm` does not carry this part
- For the certificate: a run for another name that fails puts the settings of the renewal back as they were (and leaves none when there were none); a login and password stay only once a trial has passed with them, and are asked again when a trial fails with values not yet proved; the hint for a refused login names the DNS provider's own lines only, and a Let's Encrypt answer of "unauthorized" has a hint of its own; a lego whose version reads `dev` is judged by its package's version; the first deploy no longer restarts Meepearl a second time; `sudo apt purge meepearl` removes the login and password of the DNS provider, the settings and the certificate; the trial is made again for another DNS provider; an address left out of a later run stays the one given before, and another address asks for the certificate again
- The set-up script (`meepearl-setup-pi`) now also asks for Meepearl's password at the terminal, starts Meepearl and gives the address to open, as the settings give it (in `http` when the HTTPS port is the same as the HTTP port, as the server does); `--only usb` and `--only password` do one part alone. Without a terminal (an ordinary SSH session is one; add `-t` when the command is given to `ssh`) it stops before changing anything; with `--dry-run` it asks nothing

### 🚜 Refactor

- Share one path and file name check between the web API, UVtools and SDCP
- Read the printer status in one place for the web API, UVtools and SDCP
- Share bounded reading and preview decoding between the CTB, FDG and Photon parsers
- Remove two unused cipher classes

### 📚 Documentation

- The guide, the page's texts and the messages of `meepearl-setup-pi` were reread for a reader who is at ease with a Raspberry Pi: shorter, said once, with a level of difficulty before the installation. Some of the page's English texts changed with it, among them **Finished around**, **Last heard from at** and **Ask it automatically**, and in French **En attente** and **Le lui demander automatiquement**; the messages of the set-up script no longer have long dashes
- The guide was read again beside the program, page by page: what was no longer so is put right (who can use the slicers' addresses, what a purge leaves, when a message is sent, the exit statuses), and what was missing is told (the sending of a file to a printer over the network, the question on the model at the first visit, installing before a first version is published)
- The installation guide is one path of six pages, in reading order: what to gather, the wiring, the card, the package, the set-up script (with the same steps by hand) and the first visit and first print, followed by a tour of the screens (each screen, button by button, in the words of the page, with what each asks first and what cannot be undone); two more pages say how to upgrade, go back and uninstall (what to keep, what a removal and a purge take away and leave, undoing the firewall and the certificate first, what to take away by hand) and give a glossary of the words a beginner does not know
- Add "Password and Settings": choosing the password, what it does not cover, what to do when it is lost, the settings changed from the page, where all of it is kept, signing in from a script
- Update changelog
- Update readme

### ⚙️ Miscellaneous Tasks

- The tools used to check and format the code are brought up to date (Black 26 among them, which lays a few lines out differently); nothing that runs on the Raspberry Pi changes
- The page and its guide are sent compressed: a third of what they were to load
- A release publishes nothing before every check of a change has passed on its commit, and its 32-bit packages are looked at like the others
- The page is built by Vite 8 and tested by Vitest 5, with Node.js 22.13 or newer; it still runs in the same browsers as before
- The checks now refuse a change when a package the page ships carries an advisory rated high; a styling package nothing used is gone
- A release builds the page once, before the packages are made, with the Node.js it asks for
- A `.deb` of a branch can be built on demand, without a tag or a release and with nothing published: the same script (`dist/build-deb.sh`) that makes a release's packages makes it, and the file is kept for a week on the run's page
- The page moves to React Router 7: the package `react-router` takes the place of `react-router-dom`, as its notes ask
- Fixing pyre issues
- The set-up script for the Raspberry Pi (`meepearl-setup-pi`) is now covered by tests; with `--dry-run`, the lines it prints are the command as it would be typed, or `append to FILE: LINE` for a line added to a file
- The set-up script's `--size` now refuses a value that is not a whole number of megabytes, and shows the usage
- The set-up script's `--dry-run` says "would back up" for a file, as it makes no copy
- The set-up script replaces `cmdline.txt` in one step, and no longer leaves a space at the start of it when it takes out `console=serial0,115200`
- The set-up script writes `[all]` before the lines it adds to `config.txt` when the file ends in a section for another model, so that they apply to this board
- When the USB gadget unit cannot be started, the set-up script says where to look (`journalctl -u meepearl-usb-gadget.service`)
- A variable meant for the tests is refused when the set-up script is run with sudo
- The set-up script starts a new line before what it adds when a file (`config.txt`, `armbianEnv.txt` or `/etc/fstab`) does not end with one, so that the added line is not joined to the last line of the file
- The set-up script recognises `[all]` and its own lines in a `config.txt` saved with Windows line endings, and an `[all]` followed by blanks or a comment; the file is not rewritten
- The set-up script's `--size` says what it takes (`--size takes a whole number of megabytes`) before it shows the usage
- The set-up script tells the disk to write the new `cmdline.txt` before it takes the place of the old one
## [0.6.1] - 2026-09-06

### ⚙️ Miscellaneous Tasks

- Fix package binding problem
## [0.6.0] - 2026-09-05

### 🚀 Features

- Add support for network transfer (#15)

### ⚙️ Miscellaneous Tasks

- Redesign packages page
## [0.5.3] - 2026-04-23

### ⚙️ Miscellaneous Tasks

- *(release)* Debian codename APT suites and stable bookworm alias (#13)
- *(fix)* 💚 restore build
## [0.5.2] - 2026-04-21

### 🚀 Features

- Add support for armbian
## [0.5.0] - 2026-04-20

### 🚜 Refactor

- Remove m4000 troubleshooting code
## [0.4.13] - 2026-04-19

### 🐛 Bug Fixes

- Use z layer for progress estimation
- Restore pre-commit hooks
- Run pyre and fix issues
## [0.4.12] - 2026-04-19

### 🚀 Features

- Add power menu in navigation

### 🐛 Bug Fixes

- More connection issues.
## [0.4.11] - 2026-04-16

### 🐛 Bug Fixes

- Correct ca issues
- *(printer)* Degrade unreadable M4000 polls to CLOSED state
- *(printer)* Handle serial disconnect errors as CLOSED status
## [0.4.10] - 2026-04-15

### 🐛 Bug Fixes

- *(printer)* Harden M4000 status parsing against keepalive noise
## [0.4.9] - 2026-04-14

### 🐛 Bug Fixes

- *(logs)* Add log level flag
## [0.4.8] - 2026-04-13

### 🚀 Features

- Add favicon
- *(printer)* Optional M4000 debug logging for progress troubleshooting
## [0.4.7] - 2026-04-12

### 🚀 Features

- Add support for folders (#11)
- *(printer)* M4000 ratio progress modes and encrypted CTB parsing fixes
## [0.4.5] - 2026-04-12

### 🐛 Bug Fixes

- Encrypted CTB layer table + end offsets; stabilize print_status tests

### ⚙️ Miscellaneous Tasks

- Fix amd64 build
## [0.4.4] - 2026-04-12

### 🐛 Bug Fixes

- *(api)* 🐛 correct print progress when M4000 reports bytes remaining
- *(frontend)* 🐛 use Rollup WASM build for reliable Docker armv7
## [0.4.3] - 2026-04-12

### 🐛 Bug Fixes

- *(package)* 🐛 remove python package dependencies
## [0.4.2] - 2026-04-10

### 🚀 Features

- ✨ add setup automation
## [0.4.1] - 2026-04-01

### ⚙️ Miscellaneous Tasks

- ✨ add release page
## [0.4.0] - 2026-04-01

### 🚀 Features

- ✨ add dark mode (#4)
- *(frontend)* 💄 modernize ui (#9)

### 🐛 Bug Fixes

- 🐛 fix api calls (#8)

### 📚 Documentation

- Attribution edits
- Update documentation

### ⚙️ Miscellaneous Tasks

- ⬆️ upgrade actions to latest supported versions (#5)
- 💚 fix build (#6)
- 💚 refactor ci/cd (#10)
- 💚 fix release pipeline
## [0.3.0-1] - 2024-08-25

### 💼 Other

- Ignore resource fork files left by OSX (#436)
## [0.1.0-1] - 2020-10-11
