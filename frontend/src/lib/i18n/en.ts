/**
 * Every text of the page, in English: the language the others are
 * translated from. `{name}` marks a blank filled when the text is shown.
 */
export const en = {
  // Around every page
  "app.skipToContent": "Skip to content",
  "help.title": "Help",
  "help.open": "Help on this screen",
  "help.what": "What to do?",
  "help.search": "Search the help",
  "help.here": "On this screen",
  "help.guide": "The whole guide",
  "help.none": "Nothing in the guide has all of these words.",
  "help.found.many": "{count} places found",
  "help.found.one": "1 place found",
  "help.loading": "Opening the guide…",
  "help.failed": "The guide could not be opened.",
  "help.missing": "This is not in the guide of this installation.",
  "help.all": "All the help",

  "nav.main": "Main navigation",
  "nav.dashboard": "Home",
  "nav.files": "Files",
  "nav.history": "History",
  "title.dashboard": "Home",
  "title.files": "Files",
  "title.history": "History",
  "title.notFound": "Page not found",
  "title.signIn": "Sign in",
  "title.choosePassword": "Choose a password",
  "title.settings": "Settings",
  "nav.settings": "Settings",

  "access.checking": "Opening Meepearl…",
  "access.refused.title": "Meepearl did not open its page",
  "access.shut.title": "Meepearl cannot open its page",
  "access.shut.text":
    "It cannot use the folder where it keeps its password, or the password kept there, so it lets nobody in rather than everybody. On the computer it runs on, Meepearl's log names the folder: give it, and everything in it, to the account Meepearl runs under, make sure it is writable, and restart Meepearl. This page then opens by itself.",
  "access.key.signIn": "Use an access key",
  "access.key.or": "or with the password",
  "access.key.waiting": "Follow the prompts on your device…",
  "access.key.cancelled":
    "You are not signed in: cancelled, refused by the browser, or the device took too long.",
  "access.key.failed": "The device could not sign in.",
  "access.key.refused.password":
    "If this device holds no access key for this Meepearl, use the password or another device.",
  "access.key.refused.noPassword":
    "If this device holds no access key for this Meepearl, use another device, or sign in from the local network.",
  "access.key.only":
    "From the Internet, you can sign in to Meepearl only with an access key.",
  "access.key.openPublic":
    "Open Meepearl at its public name to sign in with an access key, or sign in from the local network.",
  "access.key.unsupported":
    "This browser cannot use access keys: use another browser, or sign in from the local network.",
  "access.key.noCode":
    "From the Internet, the password also needs a one-time code, and none is set up: sign in with an access key, or from the local network.",
  "access.key.noneUsable":
    "No access key can be used now: sign in from the local network.",
  "access.key.wait": "Too many attempts. Try again in {seconds} s.",
  "access.key.wait.unknown": "Too many attempts. Try again in a moment.",
  "access.key.closed":
    "Too many failed sign-ins from the Internet: signing in from there is closed for now. Try again later, or sign in from the local network.",
  "signIn.signedOut": "Your session is over. Sign in again.",
  "signIn.heading": "Sign in to Meepearl",
  "signIn.password": "Password",
  "signIn.submit": "Sign in",
  "signIn.submitting": "Signing in…",
  "signIn.lost":
    "Password lost? On the computer Meepearl runs on, run “sudo meepearl reset-password”, or put an empty file named “reset-password” on the boot drive of its card and restart it. You then choose a new one here.",
  "signIn.code": "One-time code",
  "signIn.code.hint": "The six digits your phone gives.",
  "signIn.code.missing": "Type the code your phone gives.",
  "signIn.wrongEither":
    "This is not the password, or not the current one-time code. A code works once: if it has already been used, wait for the next one.",
  "internet.noCode.heading": "Signing in from the Internet is not set up",
  "internet.noCode.text":
    "From the Internet, Meepearl asks for a one-time code besides the password, and none is set up. Sign in from the local network and set it up in the settings.",
  "internet.notSetUp.heading": "Meepearl is not set up yet",
  "internet.notSetUp.text":
    "Its password is chosen from the local network, not from the Internet.",
  "choose.heading": "Choose a password",
  "choose.intro":
    "Anyone who opens this page will be asked for it. Slicers (Lychee, ChiTuBox, UVtools) send files without it: their access can be switched off in the settings.",
  "choose.cleared": "Meepearl's password was cleared. Choose a new one.",
  "choose.new": "New password",
  "choose.hint": "At least 14 characters. A few words make a good one.",
  "choose.repeat": "Repeat the password",
  "choose.submit": "Set the password",
  "choose.submitting": "Setting the password…",
  "choose.mismatch": "The two passwords are not the same.",

  "settings.heading": "Settings",
  "settings.access": "Access",
  "settings.loading": "Fetching the settings…",
  "settings.loadError": "The settings could not be fetched",
  "settings.saved": "Saved",
  "settings.printer": "Printer",
  "settings.name": "Name shown for the printer",
  "settings.name.hint":
    "Shown at the top of every page. Leave it empty to use the name in the configuration file.",
  "settings.name.save": "Save the name",
  "settings.slicers": "Slicers",
  "settings.slicers.intro":
    "Slicers send files and start prints over the network without the password: they cannot give one. Switch off what you do not use.",
  "settings.uvtools": "UVtools",
  "settings.uvtools.hint":
    "Files and commands sent by UVtools, on the port Meepearl keeps in the clear for slicers.",
  "settings.sdcp": "Lychee and ChiTuBox (SDCP)",
  "settings.sdcp.hint":
    "The network printing protocol of Lychee Slicer and ChiTuBox: discovery, files and commands on ports 3000 and 3030.",
  "settings.prints": "Prints",
  "settings.stir": "Stir the resin before printing",
  "settings.stir.hint":
    "The plate stirs it once you ask for the print, after the wait for the right temperature if there is one; the print starts after that. Only for prints started from this page, on the local network: you can choose otherwise for each one. Turn this on once you have watched it done from the home page.",
  "settings.adhesion": "Pause to check that the print holds on the plate",
  "settings.adhesion.hint":
    "Once, a few layers into the supports, so that no line is left on the model. The print then waits for you to resume or stop it. If Meepearl is not sure where the supports are, it does not pause. You can choose otherwise for each print when you start it from the page.",
  "settings.stir.when": "When",
  "settings.stir.each": "Before each print",
  "settings.stir.rested": "Only when the resin has stood for long enough",
  "settings.stir.rested.hint":
    "Since the last print or the last stirring by the plate. If Meepearl cannot tell, it proposes to stir.",
  "settings.stir.hours": "Stood for at least",
  "settings.stir.hour": "{count} hour",
  "settings.stir.count": "{count} hours",
  "stir.stood.short": "It has stood for less than an hour.",
  "stir.stood.hours": "It has stood for {count}\u00a0h.",
  "stir.stood.days": "It has stood for {count}\u00a0days.",
  "stir.first": "Stir the resin first",
  "stir.first.hint":
    "With an empty plate, and nothing hard in the vat: the plate goes down to the film once.",
  "stir.first.now": "The resin is stirred first",
  "file.adhesion": "Pause to check that it holds",
  "file.adhesion.hint": "Once, early on, in the supports. Then resume or stop.",
  "adhesion.paused": "Does the print hold on the plate?",
  "adhesion.paused.text":
    "Go and look: Meepearl paused it in the supports for that. If they hold everywhere, resume. If some are missing or have come off, stop: you save the resin and the time. The print stays paused until then.",
  "supply.title.now":
    "The power supply of Meepearl's computer weakened during this print",
  "supply.title.last":
    "The power supply of Meepearl's computer weakened during the last print",
  "supply.once": "Once, at {time}.",
  "supply.once.least": "At least once, at {time}.",
  "supply.many": "{count} times, from {first} to {last}.",
  "supply.many.least": "At least {count} times, from {first} to {last}.",
  "supply.risk":
    "If the computer goes off, the printer no longer has the file, and the print can fail.",
  "supply.wait": "Leave the print to its end first.",
  "supply.do":
    "Use a power supply made for the Raspberry Pi. If the printer powers it, unplug what hangs on its USB port, such as a camera, or give it a supply of its own: never both at once.",
  "adhesion.searching":
    "Looking in the file for where to pause to check that the print holds.",
  "adhesion.planned":
    "A pause to check that the print holds is planned at layer {layer}.",
  "adhesion.asked": "Pausing to check that the print holds.",
  "adhesion.nowhere":
    "No pause to check that the print holds: no layers made of supports alone were found near its beginning.",
  "adhesion.missed":
    "No pause to check that the print holds: its supports went by before it could be asked for.",
  "adhesion.failed":
    "The printer was told to pause to check that the print holds, and went on.",
  "settings.files": "Files",
  "settings.assumeOff": "Do not ask when the printer does not answer",
  "settings.assumeOff.hint":
    "Replacing or deleting a file then goes ahead when the printer is silent, as if you had confirmed that it is switched off. A file being printed is still protected when the printer does answer.",
  "settings.restartNeeded":
    "This change takes effect when Meepearl is started again.",
  "settings.restartByHand":
    "Restart Meepearl the way it was started for it to take effect.",
  "settings.restart": "Restart Meepearl",
  "settings.restarting": "Restarting…",
  "settings.restarted":
    "Meepearl is restarting. This page comes back by itself.",
  "settings.back": "Meepearl is back.",
  "settings.notBack":
    "Meepearl is not back yet. Check that it is running, then reload this page.",
  "profile.title": "Model of the printer",
  "profile.intro":
    "Once the model is chosen, slicers show the right printer, and a file made for another one is flagged before its first print.",
  "profile.model": "Model",
  "profile.none": "Not chosen",
  "profile.fromFile": "{printer} (from a file)",
  "profile.resolution": "Screen: {size} pixels",
  "profile.volume": "Build volume: {size} mm",
  "profile.vat": "Vat: {volume} ml",
  "profile.vat.unknown": "Vat: capacity not known",
  "profile.use": "Use this model",
  "profile.import": "Import a profile",
  "profile.read":
    "The file was read. This is what it says; it is not in use yet.",
  "profile.read.same": "The file was read. It says what is already in use.",
  "profile.export": "Export this profile",
  "profile.added": "{printer} (added by you)",
  "profile.add": "Add a model",
  "profile.edit": "Change this model",
  "profile.remove": "Remove this model",
  "profile.removed": "The model was removed.",
  "profile.remove.title": "Remove {printer}?",
  "profile.remove.text":
    "What was typed for it is lost. To keep it, use this model and export its profile first.",
  "profile.form.add": "Add a model",
  "profile.form.edit": "Change {printer}",
  "profile.form.intro":
    "These figures are in the manual of the printer, or in your slicer, in the settings of the machine.",
  "profile.form.brand": "Brand",
  "profile.form.model": "Model",
  "profile.form.screen": "Screen, in pixels",
  "profile.form.volume": "Build volume, in millimetres",
  "profile.form.width": "Width",
  "profile.form.depth": "Depth",
  "profile.form.height": "Height",
  "profile.form.vat": "What the vat holds, in millilitres (if you know it)",
  "profile.form.use": "Add and use",
  "profile.form.save": "Save",
  "profile.wrong.name": "Type a name of 64 characters at most.",
  "profile.wrong.resolution":
    "Type two whole numbers above zero, for example 3840 and 2400.",
  "profile.wrong.xyz_size":
    "Type three numbers above zero, with three decimals at most, for example 192.5, 120 and 200.",
  "profile.wrong.vat_ml": "Type a number above zero, or leave this empty.",
  "profile.first.title": "Which printer is this?",
  "profile.first.intro":
    "Once the model is chosen, slicers show the right printer, a file made for another one is flagged before its first print, and the page takes its colours.",
  "profile.first.later": "Later",
  "profile.first.put": "You can choose it at any time in the settings.",
  "equipment.title": "Equipment",
  "equipment.one": "{name}: {state}",
  "equipment.heater": "Heater",
  "equipment.fan": "Fan",
  "equipment.light": "Light",
  "equipment.on": "Switch on",
  "equipment.off": "Switch off",
  "equipment.state.on": "On",
  "equipment.state.off": "Off",
  "equipment.state.unknown": "Not known",
  "equipment.until.print": "until the print is over",
  "equipment.until.printer": "for as long as the printer is on",
  "equipment.until.heater": "for as long as the heater is in use",
  "equipment.offAt": "goes off around {time}",
  "equipment.notLimited": "nothing is set to switch it off",
  "equipment.untilAsked": "until it is switched off",
  "equipment.awaited": "Asked. Waiting for the plug to confirm.",
  "equipment.notConfirmed":
    "The request was sent, but the plug does not confirm it. Go and check.",
  "equipment.notDone": "This could not be done.",
  "equipment.fan.unlimited":
    "The fan was asked to switch on, but nothing will switch it off by itself.",
  "equipment.confirm.heaterOn": "Switch the heater on?",
  "equipment.confirm.fanOff": "Switch the fan off?",
  "equipment.confirm.away":
    "You are not on the local network. Make sure that nothing near the heater can catch fire, and that it can safely be on with nobody there.",
  "equipment.confirm.printing":
    "A print is under way: its fumes will no longer be drawn away. Meepearl will not switch the fan on again during this print.",
  "equipment.confirm.heating":
    "The heater is on: the fumes of the resin will no longer be drawn away.",
  "equipment.confirm.leave": "Leave it",
  "cameras.title": "Cameras",
  "cameras.intro":
    "Optional. A picture of the printer on the home page, renewed every 10 to 20 seconds while somebody looks at it. Nothing is taken the rest of the time.",
  "cameras.localOnly":
    "Cameras are added and removed from the local network alone.",
  "cameras.kind": "Where is the camera?",
  "cameras.kind.network":
    "On the network: a camera, or a program, that gives a picture at an address",
  "cameras.kind.ribbon": "On the ribbon connector of the Raspberry Pi",
  "cameras.name": "Name of the camera",
  "cameras.name.hint": "For example Plate",
  "cameras.address": "Address of the picture",
  "cameras.address.hint":
    "The address of a single picture in JPEG, not of a video. For example http://camera.local/picture.jpg",
  "cameras.number": "Number of the camera",
  "cameras.number.hint":
    "0, unless several cameras are plugged into this Raspberry Pi.",
  "cameras.upsideDown": "The camera is upside down",
  "cameras.add": "Add this camera",
  "cameras.added": "Camera added. Its picture comes in a few seconds.",
  "cameras.incomplete": "Fill in every field first.",
  "cameras.remove": "Remove {name}",
  "cameras.removed": "Camera removed.",
  "cameras.onRibbon": "On the ribbon connector, number {number}",
  "cameras.picture": "What the camera {name} sees",
  "cameras.takenAt": "Taken on {date}",
  "cameras.taking": "The picture is on its way…",
  "cameras.problem.unreachable":
    "The camera cannot be reached. Check that it is on, and its address.",
  "cameras.problem.no_answer": "The camera did not finish its answer in time.",
  "cameras.problem.certificate":
    "The certificate of the camera cannot be checked. Use http:// for a camera of your own network.",
  "cameras.problem.not_secured":
    "This address is outside the local network: it has to begin with https://.",
  "cameras.problem.refused":
    "The camera asks for a password. Give it an address that needs none, or that contains it.",
  "cameras.problem.too_large":
    "The picture is larger than 4 MB. Choose a smaller size in the camera.",
  "cameras.problem.not_a_picture":
    "What comes from this address is not a JPEG picture. It may be a page or a video.",
  "cameras.problem.no_tool":
    "The camera tool is missing. On the Raspberry Pi: sudo apt install rpicam-apps-lite",
  "cameras.problem.no_camera":
    "The Raspberry Pi sees no camera. Check the ribbon with the power off, then start again.",
  "cameras.problem.failed":
    "The camera gave an error. Check its address, or that no other program is using it.",
  "timelapse.title": "Timelapse of the prints",
  "timelapse.intro":
    "Optional. A picture is taken from layer to layer, with the plate up, and a video is made of them once the print is over. It is kept in the history with its print, and deleted with it.",
  "timelapse.notFollowed":
    "Meepearl does not follow the prints: the configuration file switched that off. No timelapse can be made.",
  "timelapse.camera": "Camera of the timelapse",
  "timelapse.none": "No timelapse",
  "timelapse.secs": "Length of the video, in seconds",
  "timelapse.secs.hint":
    "From {least} to {most}. A print of few layers gives a shorter one.",
  "timelapse.save": "Save the timelapse",
  "timelapse.saved": "Saved. It counts for the print under way too.",
  "timelapse.see": "See the video",
  "timelapse.see.of": "See the video of {name}",
  "timelapse.fetching": "Fetching the video…",
  "timelapse.video": "Video of {name}",
  "timelapse.download": "Keep the video",
  "timelapse.problem.no_room":
    "No more pictures are taken: less than 500 MB are left on the drive.",
  "timelapse.problem.no_video_tool":
    "The program that makes the video is missing. On the computer Meepearl runs on: sudo apt install ffmpeg",
  "timelapse.problem.no_video":
    "The video of a print could not be made. Its pictures are kept, and it is tried again when Meepearl starts again.",
  "growth.title": "Warning when a print no longer grows",
  "growth.intro":
    "Optional, and not tried on a real print yet. From time to time, a camera looks whether something grows under the plate. If nothing seems to any more, the home page says so, and Home Assistant if it is linked. This is a warning, and it can be wrong: nothing is paused nor stopped. It says nothing of the first 45 mm, and does not watch a print lower than about 60 mm: for the beginning, choose the pause to check that the print holds.",
  "growth.notFollowed":
    "Meepearl does not follow the prints: the configuration file switched that off. None can be watched.",
  "growth.camera": "Camera that watches the prints",
  "growth.none": "No camera",
  "growth.save": "Save the watching camera",
  "growth.saved": "Saved. It counts from the next print.",
  "growth.watching":
    "The print under way is compared with its first picture. That does not mean that all is well.",
  "growth.cannot": "The print cannot be watched just now.",
  "growth.why.no_video_tool":
    "The program that reads the pictures is missing. On the computer Meepearl runs on: sudo apt install ffmpeg",
  "growth.why.late":
    "It was under way already: the first picture is taken as a print begins.",
  "growth.why.low":
    "The plate was low when it began: the first picture is taken with the plate 60 mm up or more.",
  "growth.why.no_height": "The printer does not say how high its plate is.",
  "growth.why.no_lift":
    "The camera gave no picture with the plate at the top of its lift.",
  "growth.why.layers": "Meepearl cannot read the layers of its file.",
  "growth.why.short":
    "It is too low: nothing is concluded before 45 mm, nor without a few pictures after that.",
  "growth.why.not_read":
    "Meepearl's computer could not read the picture. It may be short of memory.",
  "growth.why.dark": "There is too little light, or too little contrast.",
  "growth.why.changed":
    "The picture is too unlike the first one: another light, or a camera that moved.",
  "growth.title.now": "The camera sees nothing growing under the plate",
  "growth.title.last":
    "The camera saw nothing growing under the plate during the last print",
  "growth.since": "Noticed at {time}.",
  "growth.do.now":
    "The print goes on: Meepearl pauses and stops nothing for this. Go and see whether the model is still on the plate. The camera can be wrong.",
  "growth.do.last":
    "If the model came off, look for what is left of it in the vat before the next print.",
  "growth.picture": "See the pictures",
  "growth.seen": "Seen",
  "homekit.title": "HomeKit",
  "homekit.intro":
    "Show the printer in the Home application of an iPhone or an iPad. Home can then tell you that a print began or ended, and that the printer needs you. Nothing in Home can move or start the printer.",
  "homekit.localOnly":
    "The link to HomeKit is set up from the local network alone.",
  "homekit.notPossible":
    "HomeKit takes a 64-bit system, and this computer has a 32-bit one.",
  "homekit.setUp": "Show it in Home",
  "homekit.starting": "Getting ready. This takes a few seconds.",
  "homekit.code":
    "On the iPhone, open Home, press +, then Add Accessory, then More options. Choose the printer and type this code:",
  "homekit.code.hint":
    "Home says that the accessory is not certified: that is true of anything sold without Apple's label. Press Add Anyway.",
  "homekit.paired":
    "The printer is in Home. To be notified, open the accessory there, then its settings, and turn the notifications on.",
  "homekit.problem":
    "The printer cannot be shown in Home just now. Meepearl tries again by itself; its log says more.",
  "homekit.notFollowed":
    "Prints are not followed: Home will not be told what happens to them.",
  "homekit.remove": "Remove from Home",
  "homekit.remove.title": "Remove the printer from Home?",
  "homekit.remove.text":
    "The iPhone will no longer reach it. Then delete the accessory in Home too; the automations made there with it go as well.",
  "apps.title": "Follow in a mobile app",
  "apps.intro":
    "See on a phone how the print goes, and pause, resume or stop it, with the application OctoApp or OctoPod. Both are made for OctoPrint, another program for 3D printers: Meepearl answers them the way OctoPrint does. No print can be started from them.",
  "apps.localOnly": "The applications are set up from the local network alone.",
  "apps.enabled": "Answer these applications",
  "apps.address": "Address to give the application",
  "apps.how":
    "In the application, on the same network, add a printer at this address and ask for access. The question then shows at the top of this page.",
  "apps.http":
    "This page is not over HTTPS: the key of an application then travels unencrypted on your network.",
  "apps.https": "The application has to accept the certificate of this page.",
  "apps.problem.port_clash":
    "Port {port} is already the one of another part of Meepearl. Choose another under [octoprint] in the file config.toml, then restart Meepearl.",
  "apps.problem.port_in_use":
    "Port {port} is taken by another program on this computer. Choose another under [octoprint] in the file config.toml, then restart Meepearl.",
  "apps.problem.certificate":
    "The certificate of the page cannot be read: the applications are not answered.",
  "apps.problem.other":
    "The applications cannot be answered just now; Meepearl's log says more.",
  "apps.keys": "Applications with a key",
  "apps.key.given": "Given on {date}.",
  "apps.key.used": "Last used on {date}.",
  "apps.key.unused": "Not used yet.",
  "apps.key.remove": "Take back",
  "apps.key.remove.named": "Take back the key of “{app}”",
  "apps.key.remove.title": "Take back the key of “{app}”?",
  "apps.key.remove.text":
    "The application is shut out at once. To follow the prints again, it has to ask for another key.",
  "apps.key.letIn": "Let in. It has yet to fetch its key.",
  "apps.key.letIn.remove": "No longer let “{app}” in",
  "apps.key.wanted": "If the application asks for a key",
  "apps.key.name": "Name of the application",
  "apps.key.make": "Make a key",
  "apps.key.made": "Key to type in the application",
  "apps.key.made.hint": "Copy it now: it is not shown again.",
  "apps.key.made.done": "Done",
  "apps.copy": "Copy",
  "apps.copied": "Copied",
  "apps.notCopied":
    "The browser did not copy it. It is selected: copy it yourself.",
  "apps.request": "“{app}” asks to follow your prints, from {address}",
  "apps.request.above":
    "“{app}” asks to follow your prints. Answer it at the top of the page.",
  "apps.request.text":
    "It would see the state of the printer, the names of the files and the camera, and could pause, resume or stop a print. Allow it only if you have just asked for it in the application.",
  "apps.request.refuse": "Refuse",
  "apps.request.allow": "Allow",
  "apps.request.allowed": "“{app}” can follow your prints.",
  "apps.request.refused":
    "“{app}” was refused, and is not heard for an hour. By mistake? In the settings, switch the answers to these applications off, then on.",
  "mqtt.title": "MQTT",
  "mqtt.intro":
    "Tell an MQTT broker what the printer is doing, for openHAB, Node-RED, Matterbridge or Home Assistant. Meepearl only speaks there: nothing sent to the broker can move or start the printer.",
  "mqtt.localOnly": "The link to MQTT is set up from the local network alone.",
  "mqtt.setUp": "Set up MQTT",
  "mqtt.host": "Address of the broker",
  "mqtt.host.hint": "A name or an address alone, for example 192.168.1.20",
  "mqtt.port": "Port",
  "mqtt.port.hint": "1883, or 8883 for a secured connection",
  "mqtt.secured": "Secured connection (TLS)",
  "mqtt.user": "User (optional)",
  "mqtt.user.hint":
    "Best is an account made for Meepearl, which may write only under its topic, homeassistant/device and matterbridge.",
  "mqtt.password": "Password (optional)",
  "mqtt.password.hint": "Kept by Meepearl, and never shown again",
  "mqtt.password.kept": "One is kept. Type another to replace it.",
  "mqtt.password.again":
    "The one that is kept is not given to another broker: type it again.",
  "mqtt.topic": "Topic",
  "mqtt.topic.hint":
    "What Meepearl says begins with it: meepearl/state, for example. Each Meepearl needs its own.",
  "mqtt.discovery": "Appear by itself in Home Assistant",
  "mqtt.matterbridge": "Appear in Matterbridge, for Matter",
  "mqtt.addressNeeded":
    "Give the address of the broker, and a port from 1 to 65535.",
  "mqtt.works": "Saved. The broker answers.",
  "mqtt.removed":
    "The link is removed, and so is what Meepearl had left on the broker if it answers.",
  "mqtt.problem.unreachable":
    "There is no broker at this address. Check the address and the port, and that it is running.",
  "mqtt.problem.no_answer":
    "Something is there but does not answer as a broker does. Check the port and whether the connection is secured.",
  "mqtt.problem.certificate":
    "The certificate of this broker is not recognised. Use the name it was made for or, on the local network, a connection that is not secured.",
  "mqtt.problem.not_secured":
    "This address is not on the local network: the connection has to be secured. The password was not sent.",
  "mqtt.problem.refused":
    "The broker refuses Meepearl. Check the user and the password.",
  "mqtt.problem.failed": "It did not work. Meepearl's log says more.",
  "homeAssistant.title": "Home Assistant",
  "homeAssistant.intro":
    "Optional. Home Assistant sends you a message when a print is finished, stops by itself, is paused for you to check it, or when the printer goes silent. Nothing leaves Meepearl until this is filled in.",
  "homeAssistant.localOnly":
    "The link to Home Assistant is set up and removed from the local network alone.",
  "homeAssistant.notFollowed":
    "Meepearl does not follow prints: the configuration file switches that off. Only the arrival of a file can be announced.",
  "homeAssistant.address": "Address of Home Assistant",
  "homeAssistant.address.hint": "For example homeassistant.local",
  "homeAssistant.token": "Long-lived access token",
  "homeAssistant.token.hint":
    "Made in Home Assistant, on the page of your profile, under Security. Better from an account that is not an administrator.",
  "homeAssistant.token.kept":
    "A token is kept, and is not shown. Leave this empty to keep it; it is asked for again if the address changes.",
  "homeAssistant.notify": "Notification to use (optional)",
  "homeAssistant.notify.hint":
    "Its name in Home Assistant, for example notify.my_phone",
  "homeAssistant.sensor": "Temperature sensor (optional)",
  "homeAssistant.sensor.hint":
    "Noted during each print and shown in the history, for example sensor.workshop_temperature",
  "homeAssistant.warmth": "The sensor says {degrees}.",
  "homeAssistant.script": "Script to run at each event (optional)",
  "homeAssistant.script.hint":
    "For your own automations, for example script.printer",
  "homeAssistant.heater": "Heater to switch off after a print (optional)",
  "homeAssistant.heater.hint":
    "Its plug in Home Assistant, for example switch.printer_heater",
  "homeAssistant.heater_timer": "Timer that limits the heater",
  "homeAssistant.heater_timer.hint":
    "Made in Home Assistant, with the automation given in the documentation, for example timer.printer_heater",
  "homeAssistant.heating":
    "Meepearl is not a safety device. The heater must have its own thermostat and its own protection, and the timer of Home Assistant must switch it off should Meepearl stop. Try that once before relying on it.",
  "homeAssistant.onFile": "Switch the heater on when a file arrives",
  "homeAssistant.wait": "Switch it off if nothing is printed after (minutes)",
  "homeAssistant.timerNeeded":
    "Nothing was changed: the heater needs a timer of Home Assistant, which switches it off should Meepearl stop.",
  "homeAssistant.fan": "Fan to keep on with the printer (optional)",
  "homeAssistant.fan.hint":
    "Its plug in Home Assistant, for example switch.printer_fan",
  "homeAssistant.fan_timer": "Timer that switches the fan off",
  "homeAssistant.fan_timer.hint":
    "Made in Home Assistant, with the automation given in the documentation, for example timer.printer_fan",
  "homeAssistant.airing":
    "The fan goes on when the printer answers, when the heater goes on and when a print begins. It is the timer of Home Assistant that switches it off, once the printer is off: Meepearl may well be off by then.",
  "homeAssistant.after":
    "Switch it off this long after the printer is off (minutes)",
  "homeAssistant.light": "Light by the printer (optional)",
  "homeAssistant.light.hint":
    "Its name in Home Assistant, for example light.printer_strip",
  "homeAssistant.ofResin":
    "While it prints, the light is close to the colour of the resin in the vat",
  "homeAssistant.follows":
    "Give it the colour of the print: amber while it goes on, green for half an hour once it is finished, red when the printer needs you. It is then put back as it was. If you change it meanwhile, Meepearl leaves it alone until the next print.",
  "homeAssistant.fanTimerNeeded":
    "Nothing was changed: the fan needs a timer of Home Assistant, which switches it off after the printer.",
  "homeAssistant.waitNotValid":
    "Nothing was changed: a time is from 5 to 240 minutes.",
  "homeAssistant.waitWarm": "Wait for the right temperature before printing",
  "homeAssistant.warm_from": "From (°C)",
  "homeAssistant.warm_to": "To (°C)",
  "homeAssistant.warm_minutes": "Held for (minutes)",
  "homeAssistant.warmNotValid":
    "Nothing was changed: the temperatures are from 10 to 50\u00a0°C, the lowest first, held for 1 to 30 minutes and for less than the heater stays on.",
  "homeAssistant.save": "Save and try",
  "homeAssistant.remove": "Remove the link",
  "homeAssistant.unsaved": "Changes not saved",
  "homeAssistant.remove.title": "Remove the link to Home Assistant?",
  "homeAssistant.remove.text":
    "The address, the token and the names are erased. Meepearl sends no more messages, and no longer switches the heater, the fan or the light.",
  "homeAssistant.part.connection": "Connection",
  "homeAssistant.part.messages": "Messages",
  "homeAssistant.part.temperature": "Temperature",
  "homeAssistant.sent":
    "Saved. A trial message was handed to Home Assistant: it should reach you in a moment.",
  "homeAssistant.works": "Saved. Home Assistant answers.",
  "homeAssistant.removed":
    "The link was removed. The token still exists in Home Assistant: delete it there, on the page of your profile.",
  "homeAssistant.last": "Last notified on {date}.",
  "homeAssistant.last.failed": "Could not be notified on {date}.",
  "homeAssistant.problem.unreachable":
    "Home Assistant cannot be reached at this address. Check the address, and that it is running.",
  "homeAssistant.problem.no_answer":
    "Home Assistant was reached but did not answer.",
  "homeAssistant.problem.certificate":
    "The certificate of this address is not recognised. Use the name the certificate was made for or, on the local network, the address in http://.",
  "homeAssistant.problem.not_secured":
    "This address is not on the local network: it must begin with https://. The token was not sent.",
  "homeAssistant.problem.token_refused":
    "Home Assistant refuses this token. Make a new one and paste it whole.",
  "homeAssistant.problem.unknown_target":
    "Home Assistant does not know one of these names. Check them.",
  "homeAssistant.problem.no_temperature":
    "This sensor gives no temperature, or none just now. Check its name and its battery.",
  "homeAssistant.problem.no_timer": "A timer did not start. Check its name.",
  "homeAssistant.problem.not_followed":
    "Meepearl does not follow prints, and would not know when to switch the heater off.",
  "homeAssistant.problem.failed":
    "Home Assistant answered with an error. Its log says more.",
  "settings.code": "One-time code",
  "settings.code.none":
    "None is set up: nobody can sign in from the Internet. On the local network the password is enough.",
  "settings.code.set":
    "A one-time code is set up: it is asked for, besides the password, when signing in from the Internet.",
  "settings.code.localOnly":
    "It is set up and removed from the local network alone.",
  "settings.code.setUp": "Set up the code",
  "settings.code.again": "Replace the phone",
  "settings.code.remove": "Remove the code",
  "settings.code.how":
    "In an application that gives one-time codes (Aegis, FreeOTP, Google Authenticator…), add an account with this key, then type the code it gives.",
  "settings.code.open": "Open in the phone's application",
  "settings.code.given": "Code given by the phone",
  "settings.code.given.hint": "Six digits, new every half minute.",
  "settings.code.confirm": "Confirm",
  "settings.code.cancel": "Cancel",
  "settings.code.done": "The one-time code is set up.",
  "settings.code.remove.what":
    "Without it, nobody signs in from the Internet any more. Type the password to remove it.",
  "settings.code.remove.confirm": "Remove it",
  "settings.code.removed": "The one-time code was removed.",
  "settings.journal": "Recent sign-ins",
  "journal.caption": "Recent sign-ins and attempts",
  "journal.loading": "Reading…",
  "journal.unread": "The journal could not be read.",
  "journal.none": "Nothing yet.",
  "journal.when": "When",
  "journal.what": "What",
  "journal.where": "Where from",
  "journal.local": "Local network ({address})",
  "journal.internet": "Internet ({address})",
  "journal.tried.one":
    "{count} wrong password was sent since your previous visit.",
  "journal.tried.many":
    "{count} wrong passwords were sent since your previous visit.",
  "journal.signed_in": "Signed in",
  "journal.wrong_password": "Wrong password",
  "journal.sign_in_closed": "Sign-in closed from the Internet",
  "journal.password_chosen": "Password chosen",
  "journal.password_changed": "Password changed",
  "journal.code_set": "One-time code set up",
  "journal.code_removed": "One-time code removed",
  "journal.wrong_code": "Right password, wrong one-time code",
  "journal.code_locked":
    "Password sign-in closed from the Internet until someone signs in from the local network",
  "journal.passkey_signed_in": "Signed in with an access key",
  "journal.passkey_refused": "Access key refused",
  "journal.passkey_copied": "Access key refused: it may have been copied",
  "journal.passkeys_only_on": "Only access keys from the Internet: turned on",
  "journal.passkeys_only_off": "Only access keys from the Internet: turned off",
  "journal.passkey_added": "Access key added",
  "journal.passkey_removed": "Access key removed",
  "journal.app_key_given": "Key given to an application",
  "journal.app_key_removed": "Key of an application taken back",
  "journal.password_reset_cli":
    "Password cleared from a terminal on the computer",
  "journal.code_reset_cli":
    "One-time code removed from a terminal on the computer",
  "journal.passkeys_reset_cli":
    "Access keys removed from a terminal on the computer",
  "journal.terminal": "This computer",
  "journal.check": "To check:",
  "journal.times": ", {count} times",
  "signIn.tried.one":
    "{count} wrong password was sent since your previous visit. See Settings, Access, Recent sign-ins.",
  "signIn.tried.many":
    "{count} wrong passwords were sent since your previous visit. See Settings, Access, Recent sign-ins.",
  "internet.again": "Try again",
  "access.key.again.what":
    "Back on the local network? Ask Meepearl again where this page is opened from.",
  "access.key.again.same":
    "Nothing has changed: this page is still opened from the Internet.",
  "access.key.again.failed":
    "Meepearl could not be reached. Try again in a moment.",
  "error.code_locked":
    "Signing in from the Internet with the password is closed, after too many failed attempts, until somebody signs in from the local network. You can still sign in with an access key; the other ways to open it again are in the documentation, under Troubleshooting.",
  "settings.code.key": "Key to type",
  "settings.code.open.hint":
    "The link works if this page is open on the phone itself.",
  "settings.code.replace.what":
    "Type the password to set the code up on another phone. The codes of the phone in use will stop working once the new one is confirmed.",
  "settings.code.continue": "Continue",
  "signIn.triedCodes.one":
    "The right password was sent {count} time with a wrong one-time code since your previous visit. If that was not you mistyping a code, or using one a second time, somebody else knows your password: change it in Settings.",
  "signIn.triedCodes.many":
    "The right password was sent {count} times with a wrong one-time code since your previous visit. If that was not you mistyping a code, or using one a second time, somebody else knows your password: change it in Settings.",
  "settings.code.password.missing": "Type the password.",
  "settings.keys": "Access keys",
  "settings.keys.intro":
    "An access key lets your phone or computer sign you in with its own lock (fingerprint, face or unlock code) instead of the password and the one-time code. Adding one needs this page to be open at Meepearl's public name, with a certificate the browser accepts without a warning.",
  "settings.keys.loading": "Reading the access keys…",
  "settings.keys.unread": "The access keys could not be read.",
  "settings.keys.notPossible":
    "Adding an access key needs a public name for Meepearl, with a certificate that browsers accept. One command sets both up.",
  "settings.keys.name.field": "Name for Meepearl",
  "settings.keys.name.help":
    "A name of yours, in a domain you own. Anyone can find it in the public lists of certificates. Nothing is opened to the Internet.",
  "settings.keys.name.wrong":
    "A name such as printer.example.org: letters, digits, dashes and dots.",
  "settings.keys.dns.field": "Where its DNS is kept",
  "settings.keys.dns.help":
    "In one word, as the program lego calls it: bookmyname, ovh, gandiv5… For any other than BookMyName, its login is first put in a file: see “Another DNS provider” in the documentation.",
  "settings.keys.dns.wrong": "One word, of small letters and digits.",
  "settings.keys.command": "The command",
  "settings.keys.command.how":
    "Type it on the computer that runs Meepearl, at its keyboard or over SSH. It asks there for the login of your DNS provider, which this page never sees. It makes a trial first, and can take twenty minutes. Meepearl then restarts: come back to this page.",
  "settings.keys.command.copy": "Copy the command",
  "settings.keys.command.copied": "Copied.",
  "settings.keys.command.notCopied":
    "The browser did not let it be copied: select it and copy it.",
  "settings.keys.state": "What is ready",
  "settings.keys.state.unread":
    "What is ready for access keys could not be found out.",
  "settings.keys.state.certificate":
    "The certificate is accepted by browsers, until {date}.",
  "settings.keys.state.ending":
    "The certificate ends on {date}, and should have been renewed. Run the command again.",
  "settings.keys.state.untrusted":
    "The certificate is not one that browsers accept for {name}. This command gets one.",
  "settings.keys.state.unreachable": "The certificate could not be looked at.",
  "settings.keys.state.here": "{name} leads to Meepearl.",
  "settings.keys.state.nowhere":
    "{name} leads nowhere yet. In your home network's DNS (the router, AdGuard Home, Pi-hole…), make it lead to {address}.",
  "settings.keys.state.elsewhere":
    "{name} leads elsewhere than to this computer. That is right if your router sends it here. Otherwise, in your home network's DNS, make it lead to {address}.",
  "settings.keys.state.unknown": "Where {name} leads could not be found out.",
  "settings.keys.notHere": "To add an access key, open this page at {name}.",
  "settings.keys.wrongOrigin.open": "The address Meepearl expects: {name}",
  "settings.keys.notHere.noName":
    "To add an access key, open this page at Meepearl's public name, over HTTPS.",
  "settings.keys.notSecure":
    "This page is open over plain HTTP. Browsers make access keys only on a page opened over HTTPS.",
  "settings.keys.unsupported":
    "This browser cannot make access keys. Open this page in another browser to add one.",
  "settings.keys.list": "Your access keys",
  "settings.keys.none": "No access key yet.",
  "settings.keys.created": "Added {date}",
  "settings.keys.lastUsed": "Last used {date}",
  "settings.keys.neverUsed": "Never used",
  "settings.keys.remove": "Remove",
  "settings.keys.remove.named": "Remove the access key “{name}”",
  "settings.keys.name": "Name of the key (optional)",
  "settings.keys.name.placeholder": "My phone",
  "settings.keys.name.default": "Key added {date}",
  "settings.keys.add": "Add an access key",
  "settings.keys.waiting": "Waiting for the device…",
  "settings.keys.password.missing": "Type the password.",
  "settings.keys.cancelled":
    "Cancelled, refused by the browser, or the device took too long. If the browser showed a certificate warning for this page, access keys cannot be made here.",
  "settings.keys.alreadyHere":
    "This device already holds an access key for Meepearl.",
  "settings.keys.failed": "The device could not make the key.",
  "settings.keys.full":
    "You have {count} access keys, the most allowed. Remove one to add another.",
  "settings.keys.added": "The access key was added.",
  "settings.keys.removed": "The access key was removed.",
  "settings.keys.remove.title": "Remove the access key “{name}”?",
  "settings.keys.remove.what":
    "Type the password to remove it. Meepearl will no longer accept it; the device keeps it in its own list, where you can delete it.",
  "settings.keys.remove.confirm": "Remove the key",
  "settings.keys.removing": "Removing…",
  "settings.keys.only.label": "Only access keys from the Internet",
  "settings.keys.only.help":
    "When this is on, the password and the one-time code are refused from the Internet. On the local network the password always works.",
  "settings.keys.only.needKey": "Add an access key first.",
  "settings.keys.only.on.title": "Accept only access keys from the Internet?",
  "settings.keys.only.on.what":
    "From the Internet, the password and the one-time code will be refused: only access keys will be accepted. On the local network the password still works. Every browser that signed in from the Internet with the password and the one-time code is signed out there for good (on the local network it stays signed in). Turning this off later lets them sign in again, but brings no session back. Type the password to confirm.",
  "settings.keys.only.on.confirm": "Accept only access keys",
  "settings.keys.only.off.title":
    "Accept the password from the Internet again?",
  "settings.keys.only.off.what":
    "From the Internet, the password (with the one-time code, if one is set up) will be accepted again, as well as access keys. Browsers signed out when this was turned on stay signed out: they will have to sign in again. Type the password to confirm.",
  "settings.keys.only.off.confirm": "Accept the password again",
  "settings.keys.only.saving": "Saving…",
  "settings.keys.only.done.on":
    "From the Internet, only access keys are now accepted.",
  "settings.keys.only.done.off":
    "From the Internet, the password is accepted again.",
  "error.password_not_text":
    "This password contains something that is not text. Choose another.",
  "journal.tried.more":
    "{count} wrong passwords or more were sent since your previous visit.",
  "signIn.tried.more":
    "{count} wrong passwords or more were sent since your previous visit. See Settings, Access, Recent sign-ins.",
  "signIn.tried.lost":
    "Wrong passwords were sent since your previous visit, too many for Meepearl to keep count. See Settings, Access, Recent sign-ins.",
  "journal.tried.lost":
    "Wrong passwords were sent since your previous visit, too many for Meepearl to keep count.",
  "settings.password": "Password",
  "settings.password.current": "Current password",
  "settings.password.repeat": "Repeat the new password",
  "settings.password.change": "Change the password",
  "settings.password.changed":
    "Password changed. Other browsers were signed out.",
  "settings.signOut": "Sign out",

  // Appearance menu
  "appearance.open": "Appearance",
  "appearance.ground": "Background",
  "appearance.ground.dark": "Dark",
  "appearance.ground.light": "Light",
  "appearance.ground.device": "As the device",
  "appearance.colours": "Colours",
  "appearance.theme.pearl": "Pearl",
  "appearance.theme.cyan": "Turquoise",
  "appearance.theme.saturn": "Orange",
  "appearance.theme.yellow": "Yellow",
  "appearance.theme.mars": "Red",
  "appearance.theme.photon": "Green",
  "appearance.theme.rainbow": "Rainbow",
  "appearance.theme.bear": "Bear",
  "appearance.theme.contrast": "High visibility",
  "appearance.brands": "Brands",
  "appearance.brands.hint":
    "Colours close to those of these brands, which have no tie with Meepearl.",
  "appearance.standIn": "For a file without a picture",
  "appearance.standIn.tower": "Tower",
  "appearance.standIn.figurine": "Figurine of Meepearl",
  "appearance.typeface": "Typeface",
  "appearance.language": "Language",
  "font.outfit.hint": "Round titles, and text whose letters cannot be confused",
  "font.hyperlegible.hint": "Letters drawn to be told apart, in the titles too",
  "font.opendyslexic.hint": "Weighted letters, for dyslexic readers",

  // The computer, in the settings
  "power.localOnly":
    "The computer is shut down or restarted from the local network alone.",
  "power.heading": "Computer",
  "power.reboot": "Restart",
  "power.shutdown": "Shut down",
  "power.reboot.title": "Restart the computer running Meepearl?",
  "power.reboot.text":
    "This page stops answering, and comes back by itself in a minute or two.",
  "power.shutdown.title": "Shut down the computer running Meepearl?",
  "power.shutdown.text": "It cannot be started again from this page.",
  "power.asking": "One moment…",
  "power.losing":
    "A print is under way, and needs this computer: it would be lost.",
  "power.losing.agree": "I accept that the print is lost",
  "power.rebooting":
    "The computer is restarting. This page comes back by itself.",
  "power.shuttingDown": "The computer is shutting down.",
  "power.noAnswer":
    "Meepearl did not answer: the computer may be going down, or may not have been asked. Check before unplugging it.",

  // Printer state
  "status.idle": "Ready",
  "status.waiting": "Waiting",
  "status.robot": "Robot at work",
  "status.moving": "Moving",
  "status.printing": "Printing",
  "status.paused": "Paused",
  "status.completed": "Completed",
  "status.stopped": "Stopped",
  "status.offline": "Offline",
  "status.label": "Printer: {status}",

  // Dashboard
  "dashboard.connecting": "Connecting to the printer…",
  "dashboard.unreachable.title": "Meepearl cannot be reached",
  "dashboard.unreachable.text":
    "Check that the computer running Meepearl is switched on and on the network. This page tries again by itself.",
  "dashboard.idle.title": "Ready to print",
  "dashboard.idle.text":
    "Send a file from your slicer: it shows here. Or choose one that is already here.",
  "dashboard.idle.open": "Choose a file",
  "dashboard.offline.title": "Printer not answering",
  "dashboard.lost.title": "Last heard from at {time}",
  "dashboard.lost.text": "The print may be going on.",
  "dashboard.lost.paused": "The print was paused.",
  "dashboard.lost.looking":
    "The camera is looking for something that moves: an answer comes in a few minutes, with this page open.",
  "dashboard.lost.moving":
    "The camera sees something move, last at {time}: the print seems to go on.",
  "dashboard.lost.still":
    "The camera has seen nothing move since {time}. It can be a long layer: wait a few more minutes.",
  "dashboard.lost.stopped":
    "The camera has seen nothing move since {time}. If it sees the plate, the print has probably stopped.",
  "dashboard.lost.unsure":
    "The camera cannot tell whether something still moves.",
  "dashboard.lost.why":
    "The printer does not answer any more: go and see it, and check its cable or its network.",
  "dashboard.offline.text":
    "Check that the printer is switched on, and connected to the computer running Meepearl by its cable or the network.",
  "dashboard.offline.diagnostics": "See the diagnostics",

  // Settings: diagnostics
  "updates.title": "Meepearl's version",
  "updates.check": "Look for a newer version",
  "updates.looked": "This is the newest version.",
  "updates.available": "Version {version} is available.",
  "updates.news": "What is new",
  "updates.install": "Update",
  "updates.what":
    "Meepearl starts again on the new version, in a few minutes. If it does not start, the previous version is put back. No print can start meanwhile.",
  "updates.under_way": "The update is under way. Leave the printer on.",
  "updates.done": "Meepearl was updated to version {version}.",
  "updates.undone":
    "The new version did not start: version {version} was put back.",
  "updates.broken":
    "Neither version starts as it should. Install Meepearl again by hand.",
  "updates.interrupted":
    "The update was interrupted. Restart the computer Meepearl runs on: it goes on from there.",
  "updates.no_space":
    "There is not enough room on the card. Nothing was installed.",
  "updates.no_way_back":
    "The version in place is not a published one: there would be no way back to it. Install the newer file by hand.",
  "updates.needs_more":
    "This version needs other packages. Install it by hand.",
  "updates.not_at_rest":
    "The printer was no longer at rest. Nothing was installed.",
  "updates.not_for_here":
    "There is no such version for this system. Nothing was installed.",
  "updates.failed": "The update stopped before it changed anything. Try again.",
  "backup.title": "Backup of the settings",
  "backup.intro":
    "All that is set here, with the history and the upkeep, in one file: to put it back on a new card, or after a mistake.",
  "backup.localOnly":
    "The settings are saved and put back from the local network alone.",
  "backup.save": "Save the settings",
  "backup.pick": "Put back a backup",
  "backup.leftOut":
    "Not in the file: passwords, tokens, keys, the one-time code, the appearance of the page, files to print, videos, and the pairing with HomeKit.",
  "backup.notOne":
    "This file is not a backup of Meepearl. Nothing was changed.",
  "backup.ask.title": "Put this backup back?",
  "backup.ask.text":
    "It was made on {date}. What it holds replaces the present settings, history and upkeep. The videos of prints its history does not name are deleted.",
  "backup.ask.first":
    "There is no going back: if you may want the present settings again, save them first.",
  "backup.restore": "Put back",
  "backup.done": "The backup was put back.",
  "backup.again": "To be typed again, as it is not in the file:",
  "backup.again.settings": "The password of the printer",
  "backup.again.home_assistant":
    "The access token of Home Assistant, whose link is off until then",
  "backup.again.mqtt": "The password for MQTT, whose link is off until then",
  "backup.again.robots":
    "The key of a robot, which is not called after a print until you choose it again",
  "backup.again.cameras":
    "A camera to be set up again: its address may have held a password",
  "settings.diagnostics": "Diagnostics",
  "diagnostics.intro":
    "What Meepearl knows of the printer and of the computer it runs on, to see why the printer does not answer or refuses a file. Nothing secret is in it: no password, code, key or Internet address.",
  "diagnostics.loading": "Reading…",
  "diagnostics.readAt": "Read at {time}",
  "diagnostics.unread": "The diagnostics could not be read.",
  "diagnostics.refresh": "Read again",
  "diagnostics.download": "Download the report",
  "diagnostics.download.hint":
    "A text file to attach when asking for help. File names are left out.",
  "diagnostics.report.title": "Meepearl diagnostic report",
  "diagnostics.report.made": "Made on",
  "diagnostics.notKnown": "Not known",
  "diagnostics.none": "None since Meepearl started.",
  "diagnostics.meepearl": "Meepearl",
  "diagnostics.version": "Meepearl version",
  "diagnostics.computer": "Computer",
  "diagnostics.model": "Model",
  "diagnostics.system": "System",
  "diagnostics.kernel": "Kernel",
  "diagnostics.python": "Python",
  "diagnostics.voltage": "Power supply",
  "diagnostics.voltage.ok": "No under-voltage right now",
  "diagnostics.voltage.low":
    "Under-voltage: use a power supply made for the Raspberry Pi.",
  "diagnostics.voltage.unknown": "Not known on this computer",
  "diagnostics.printer": "Printer",
  "diagnostics.port": "Serial port",
  "diagnostics.port.open": "{port} at {baud} baud, open",
  "diagnostics.port.missing": "{port}: no such device. Check the cable.",
  "diagnostics.port.failed": "{port} could not be opened ({error})",
  "diagnostics.port.notYet": "{port}: not opened yet",
  "diagnostics.port.other": "(other)",
  "diagnostics.port.network": "not used: over the network, {link}",
  "diagnostics.seen": "Last seen",
  "diagnostics.ago.secs": "{count} s ago",
  "diagnostics.ago.long": "{time} ago",
  "diagnostics.firmware": "Printer firmware",
  "diagnostics.firmware.notAsked":
    "Not asked: the printer has not been seen lately. Open the home page, then come straight back to this page.",
  "diagnostics.room": "Free space",
  "diagnostics.room.files": "Drive of the files",
  "diagnostics.room.spool": "Folder uploads wait in",
  "diagnostics.room.value": "{free} free of {total}",
  "diagnostics.exchanges": "Last exchanges with the printer",
  "diagnostics.exchanges.when": "When",
  "diagnostics.exchanges.command": "Command",
  "diagnostics.exchanges.answer": "Answer",
  "diagnostics.exchanges.took": "Took",
  "diagnostics.exchanges.silent": "(nothing)",
  "diagnostics.exchanges.sent": "(sent; none expected)",
  "diagnostics.exchanges.portError": "Port error: {error}",
  "diagnostics.ms": "{ms} ms",
  "diagnostics.problems": "Last problems Meepearl noted",
  "diagnostics.problems.total": "{count} in all since Meepearl started.",
  "diagnostics.problems.when": "When",
  "diagnostics.problems.level": "Level",
  "diagnostics.problems.where": "Where",
  "diagnostics.problems.what": "What",
  "diagnostics.problems.error": "Error",

  // A print under way
  "views.title": "The print, as it goes",
  "views.layer": "Layer",
  "views.layer.alt": "Layer {layer}, as the screen of the printer lights it",
  "views.layer.caption":
    "Layer {layer}, as the screen of the printer lights it.",
  "views.layer.coming": "The picture of the layer is on its way…",
  "views.layer.none": "The layers of this file cannot be shown.",
  "error.layer_later":
    "Another layer was drawn just now. The next one comes in a moment.",
  "error.layer_not_shown": "The layers of this file cannot be shown.",
  "print.progress.unknown": "The printer does not say how far it is.",
  "print.progress": "Print progress",
  "print.elapsed": "Running for {duration} (estimate)",
  "print.file": "File being printed",
  "print.endsAt": "Ends around {time}",
  "print.details": "Details",
  "print.object": "The object is lit up to about the height reached.",
  "print.left": "{duration} left",
  "print.endsAt.observed": "The end time is estimated from the pace so far.",
  "print.endsAt.file": "The end time is taken from the slicer's estimate.",
  "print.endsAt.history":
    "The end time is estimated from how long your past prints took.",
  "print.layerAlone": "Layer {layer}",
  "print.layerOf": "Layer {layer} of {layers}",
  "dashboard.other": "Choose another file",
  "received.at": "Received at {time}",
  "received.print": "Print",
  "received.details": "Details",
  "start.title": "Print {file}?",
  "start.fits": "Made for your printer ({printer})",
  "start.vatHolds": "Takes {resin} of resin: a full vat holds enough",
  "start.resin": "Takes {resin} of resin",
  "start.endsAt": "Would end around {time}",
  "start.check": "Is the plate empty, the vat filled, and the lid closed?",
  "start.check.after":
    "Is the last print ({file}) taken off the plate, the vat filled, and the lid closed?",
  "start.reading": "Reading…",
  "start.printing":
    "A print is under way: wait until it is over to start this one.",
  "start.offline": "The printer does not answer: check that it is switched on.",
  "start.replaces":
    "{file} is waiting to be started: it will no longer be if you print this one.",
  "start.waits":
    "This file is waiting to be started already: printing it now ends the wait.",
  "start.notYet": "Not yet",
  "start.yes": "Yes, print",
  "finish.choose": "Finish at a time I choose",
  "finish.at": "Finished around",
  "finish.starts": "Starts around {time}, if the printer is ready.",
  "finish.heats": "The heater comes on a little before if it is too cold.",
  "finish.warms": "The print starts later if it is not warm enough by then.",
  "finish.pauses":
    "The print pauses in its first layers until somebody resumes it: it will not be over in time.",
  "finish.warmthUnknown":
    "Whether the heater would come on is not known. Close this window and try again.",
  "finish.noTime": "Choose a time.",
  "finish.leave":
    "Leave the printer on, the plate empty and the vat filled until then.",
  "finish.plan": "Set for later",
  "finish.planned": "The print is set for later",
  "lastPrint.over.completed": "Print completed",
  "lastPrint.over.stopped": "Print stopped",
  "lastPrint.over.unknown": "Print over: how it went is not known",
  "lastPrint.endedAt": "Ended at {time}",
  "lastPrint.again": "Print again",
  "printAgain.title": "Print again",
  "printAgain.all": "See them all",
  "prints.once": "Once",
  "prints.times": "{count}\u00a0times",
  "prints.last": "Last on {date}",
  "prints.changedSince":
    "The file was changed since: it may not print the same.",
  "dashboard.lastPrint.title": "Last print",
  "lastPrint.completed": "Completed",
  "lastPrint.stopped": "Stopped",
  "lastPrint.unknown": "Outcome unknown",
  "lastPrint.duration": "Duration",
  "lastPrint.layers": "Layers",
  "lastPrint.resin": "Resin",
  "lastPrint.volume": "Volume",
  "lastPrint.weight": "Weight",
  "lastPrint.cost": "Cost",
  "lastPrint.temperature": "Temperature",
  "lastPrint.temperature.range": "{low} to {high}",
  "history.heading": "Print history",
  "history.kept": "The latest prints, {count} at most.",
  "history.loading": "Loading the history…",
  "history.error.title": "The history could not be read",
  "history.error.retry": "Try again",
  "history.empty.title": "No print yet",
  "history.empty.text": "Each print is added here by itself once it has ended.",
  "history.off.title": "No history is kept",
  "history.off.text":
    "The configuration of Meepearl says to keep none (history_enabled).",
  "history.began": "Started on {date}",
  "history.fileGone": "The file is no longer there.",
  "history.totals": "Totals",
  "history.prints": "Prints",
  "history.count.completed": "Completed: {count}",
  "history.count.stopped": "Stopped: {count}",
  "history.count.unknown": "Outcome unknown: {count}",
  "history.unknownResin.one":
    "The resin of 1 print is not known: it is not counted.",
  "history.unknownResin.many":
    "The resin of {count} prints is not known: it is not counted.",
  "print.pause": "Pause",
  "print.resume": "Resume",
  "print.cancel": "Stop",
  "print.pausing": "Pausing…",
  "print.resuming": "Resuming…",
  "print.cancelling": "Stopping…",
  "print.cancel.title": "Stop this print?",
  "print.cancel.text":
    "{file} is {progress} done. A print that was stopped cannot be resumed: it has to be started again from the first layer.",
  "print.cancel.textNoFile":
    "This print is {progress} done. A print that was stopped cannot be resumed: it has to be started again from the first layer.",
  "print.cancel.textNoProgress":
    "A print that was stopped cannot be resumed: it has to be started again from the first layer.",
  "print.cancel.keep": "Keep printing",
  "print.cancel.confirm": "Stop the print",
  "print.paused": "Print paused",
  "print.resumed": "Print resumed",
  "print.cancelled": "Print stopped",
  "print.started": "Print started",

  // Files
  "files.heading": "Files",
  "files.show": "Show",
  "files.show.all": "All",
  "files.show.recent": "Recent",
  "files.show.frequent": "Frequent",
  "files.search": "Find a name",
  "files.none.recent":
    "None of the files here has been printed yet. Each is added by itself once its print has ended.",
  "files.none.frequent": "No file was printed more than once yet.",
  "files.found": "Names found: {count}",
  "files.noneFound": "No name here has that in it.",
  "files.folder": "Folder: {path}",
  "upkeep.title": "Upkeep",
  "upkeep.intro":
    "Meepearl counts how much the parts that wear have been used. Set when you want to be reminded: a reminder invites you to go and look, and never keeps a print from starting.",
  "upkeep.notFollowed":
    "Nothing is counted: Meepearl is set not to keep the history of prints.",
  "upkeep.film": "Film of the vat",
  "upkeep.screen": "Screen",
  "upkeep.filter": "Fan and charcoal filter",
  "upkeep.film.used": "{amount} layers",
  "upkeep.film.hours": "in {hours} of printing",
  "upkeep.screen.used": "Lit for {amount}",
  "upkeep.filter.used": "The fan was on for {amount}",
  "upkeep.filter.total": "{amount} in all.",
  "upkeep.since": "since {date}.",
  "upkeep.since.changed": "since it was changed on {date}.",
  "upkeep.remindAt": "Reminder at {limit}.",
  "upkeep.before.unknown": "What was done before is not known.",
  "upkeep.whilePrinting":
    "This fan is the printer's own: it is taken to be on while it prints.",
  "upkeep.screen.unknown":
    "Not counted: {count} layers whose time of exposure is not known.",
  "upkeep.filter.unknown":
    "Not counted: {amount} that Home Assistant does not remember.",
  "upkeep.filter.countedTo":
    "Counted up to {date}: the rest is added once Home Assistant reports it.",
  "upkeep.film.due":
    "The film of the vat has reached the number of layers you set: look for scratches, haze or hollows in it.",
  "upkeep.screen.due":
    "The screen was lit for as long as you set: look at its picture for faint or dead areas.",
  "upkeep.filter.due":
    "The charcoal filter was in use for as long as you set: think of changing it.",
  "upkeep.film.during":
    "During this print, the film of the vat will reach the {limit} layers you set: look at it first.",
  "upkeep.film.limit": "Remind me after, in layers",
  "upkeep.screen.limit": "Remind me after, in hours lit",
  "upkeep.filter.limit": "Remind me to change the filter after, in hours",
  "upkeep.film.limit.hint":
    "Left empty, there is no reminder. For its own films, Anycubic says about 10,000 layers (FEP) or 30,000 (nFEP, ACF): the maker of yours may say something else.",
  "upkeep.screen.limit.hint":
    "Left empty, there is no reminder. See what the maker of the printer says of its screen.",
  "upkeep.filter.limit.hint":
    "Left empty, there is no filter to follow. See what the maker of the filter says.",
  "upkeep.limit.wrong":
    "Type a whole number of 6 digits at most, or leave it empty.",
  "upkeep.save": "Save",
  "upkeep.saved": "Saved.",
  "upkeep.changed": "Noted: changed on {date}.",
  "upkeep.good": "Still good",
  "upkeep.good.noted": "Noted: you will be reminded again a little later.",
  "upkeep.isChanged": "I changed it",
  "upkeep.reminder.set": "Set a reminder",
  "upkeep.reminder.edit": "Change the reminder",
  "upkeep.isDue": "(to look at)",
  "upkeep.undo": "Take that back",
  "upkeep.undone": "Taken back: the count goes on from before.",
  "upkeep.open": "See the upkeep",
  "homeAssistant.builtIn.heater":
    "This printer has a heater of its own, which it looks after: there is nothing to set up here.",
  "homeAssistant.builtIn.fan":
    "This printer has a fan of its own, which it looks after: there is nothing to set up here.",
  "homeAssistant.builtIn.light":
    "This printer has a light of its own, which it looks after: there is nothing to set up here.",
  "profile.form.builtIn": "What the printer has of its own",
  "profile.form.builtIn.heater": "A heater",
  "profile.form.builtIn.fan": "A fan",
  "profile.form.builtIn.light": "A light",
  "resins.title": "Resins",
  "resins.intro":
    "Optional. Say once which resin is in the vat: each print keeps its name, until you fill the vat with another.",
  "resins.testPieces": "A new resin? Print a test piece.",
  "resins.inVat": "Resin in the vat",
  "resins.notSaid": "Not said",
  "resins.last": "Last printed with {name}.",
  "resins.name": "Name of the resin",
  "resins.colour": "Colour",
  "resins.add": "Add",
  "resins.remove": "Remove",
  "resins.remove.named": "Remove {name}",
  "files.free": "{size} free",
  "move.open": "Rename or move",
  "move.openFolder": "Rename or move this folder",
  "move.title.file": "Rename or move this file",
  "move.title.folder": "Rename or move this folder",
  "move.text": "What was printed stays in the history, under the new name.",
  "move.name": "Name",
  "move.folder": "Folder",
  "move.folder.top": "Top folder",
  "move.do": "Save",
  "move.doing": "Saving…",
  "move.done": "Saved as {path}",
  "move.anyway": "Save anyway",
  "files.newFolder": "New folder",
  "files.upload": "Upload a file",
  "files.uploading": "Uploading {file}: {percent}",
  "files.finishing": "Finishing {file}…",
  "files.uploadProgress": "Upload progress",
  "files.uploadRegion": "File being sent",
  "files.uploaded": "{file} uploaded",
  "files.uploadCancel": "Cancel the upload",
  "files.uploadCancelled": "Upload cancelled",
  "files.waiting.one": "1 more file waiting",
  "files.waiting.many": "{count} more files waiting",
  "files.waitingFollow.one": "It is sent next, whatever you answer.",
  "files.waitingFollow.many": "They are sent next, whatever you answer.",
  "files.dropHere": "Drop files here to upload them",
  "files.sort": "Sort by",
  "files.sort.modified-desc": "Newest first",
  "files.sort.modified-asc": "Oldest first",
  "files.sort.name-asc": "Name, A to Z",
  "files.sort.name-desc": "Name, Z to A",
  "files.sort.size-desc": "Largest first",
  "files.sort.size-asc": "Smallest first",
  "files.showHidden": "Show hidden files",
  "files.onlyHidden": "Only hidden files are here. Show them to see them.",
  "files.loading": "Loading files…",
  "files.error.title": "The files could not be listed",
  "files.error.retry": "Try again",
  "files.empty": "This folder is empty.",
  "files.up": "Up to the folder above",
  "files.openFolder": "Open folder {name}",
  "files.notPrintable": "Not printable",
  "files.printTime": "Print time: {time}",
  "files.newFolder.in": "Create a folder in {path}.",
  "files.newFolder.name": "Folder name",
  "files.newFolder.create": "Create",
  "files.newFolder.creating": "Creating…",
  "files.newFolder.created": "Folder created",

  // Making room: files already printed, removed once somebody says so
  "tidy.open": "Make room",
  "tidy.short": "Little room is left on the drive.",
  "tidy.title": "Make room on the drive",
  "tidy.text":
    "These files were printed to their end, the one printed longest ago first. A file that is removed cannot be recovered: only its prints stay in the history.",
  "tidy.files": "Files already printed",
  "tidy.none":
    "Meepearl knows of no file here that was printed to its end. You can delete any other by hand: open it from the list, then its menu.",
  "tidy.frees": "This frees {size}: {free} would then be free.",
  "tidy.remove": "Remove files",
  "tidy.remove.one": "Remove 1 file",
  "tidy.remove.many": "Remove {count} files",
  "tidy.removing": "Removing {number} of {count}…",
  "tidy.stop": "Stop",
  "tidy.removed.none": "No file was removed.",
  "tidy.removed.one": "1 file removed: {size} freed.",
  "tidy.removed.many": "{count} files removed: {size} freed.",
  "tidy.failed": "Could not be removed",
  "tidy.failed.which": "Could not be removed: {files}",
  "tidy.printerOff":
    "Your answer counts for all the files that are still to be removed.",

  // Calibration: objects to print. The same word in English and in French.
  "testPieces.open": "Calibration",
  "testPieces.heading": "Calibration",
  "testPieces.back": "Files",
  "testPieces.intro":
    "Objects to print with a resin you have not used before, or when prints fail: they show whether the exposure is right.",
  "testPieces.rook": "The Meepearl rook",
  "testPieces.rook.what":
    "A chess piece with openings, thin parts and a staircase inside. It shows at a glance what the printer and the resin can do together.",
  "testPieces.rook.get": "Download the 3D file",
  "testPieces.sliced.add": "Add to my files",
  "testPieces.sliced.what":
    "Already sliced for the {printer}, for a standard resin: {exposure} s a layer, {bottom} s for the first ones. We have not printed it yet. Another resin may need other times: slice the 3D file with those.",
  "testPieces.sliced.failed": "The file could not be fetched. Try again.",
  "testPieces.sliced.all": "Already sliced, by printer",
  "testPieces.sliced.all.what":
    "For a standard resin, with the times published for each printer. A file is good for its own printer only. We have not printed them yet.",
  "testPieces.slice": "For your own resin",
  "testPieces.rook.by":
    "Made from the rook of Brad Hill for his printer LittleRP (2014), then for Make: magazine (2015): our name in place of theirs, and a pearl on top.",
  "testPieces.rook.first": "The rook of LittleRP",
  "testPieces.rook.makes": "The one of Make:",
  "testPieces.rook.licence": "Licence CC BY-SA",
  "testPieces.step.get": "Download the 3D file.",
  "testPieces.step.slice":
    "Slice it with your slicer, with the settings of your printer and of this resin.",
  "testPieces.step.send":
    "Send the sliced file to Meepearl, then print it as any other.",
  "testPieces.others": "To set the exposure",
  "testPieces.others.what":
    "From the quickest to the most thorough. Each is downloaded from its maker's site, which says how to read it.",
  "testPieces.checks.matrix":
    "Exposure, by eye: patterns that close up or go missing. Quick to print.",
  "testPieces.checks.xpFinder":
    "Exposure, by eye, with several times tried in one print on some printers.",
  "testPieces.checks.cones":
    "Exposure of thin supports: some cones must hold, others must fail.",
  "testPieces.checks.boxes":
    "Strength and size: parts that fit together, measured with a caliper.",
  "testPieces.checks.siraya":
    "Fine details first, then strength, with parts to measure.",
  "testPieces.checks.town":
    "Many small details and pins: strength and accuracy together.",
  "testPieces.checks.starship":
    "Strength and accuracy together, on one object.",
  "testPieces.method": "How to go about it, by J3D-Tech",

  // One file
  "file.details.printable": "Details of a file that can be printed",
  "file.details.other": "Details of a file",
  "file.preview": "Preview of the print",
  "file.layers": "Layers",
  "file.time": "Print time",
  "file.time.corrected":
    "From how long your past prints took. The slicer says {duration}.",
  "file.height": "Height",
  "file.delete": "Delete",
  "file.deleting": "Deleting…",
  "file.endsAt": "Would end around",
  "file.resin": "Resin needed",
  "file.cost": "Resin cost",
  "file.misfit": "This file seems to be for another printer",
  "file.misfit.for":
    "This file seems to be for another printer: it was sliced for {printer}",
  "file.misfit.resolution":
    "It is made for a screen of {file} pixels; this printer's has {printer}, from what was printed or set here. If you agree, slice the model again with this printer chosen in the slicer.",
  "file.misfit.size":
    "It is made for a screen of {file}; this printer's measures {printer}, from what was printed or set here. If you agree, slice the model again with this printer chosen in the slicer.",
  "file.tooTall": "This print is taller than the printer goes",
  "file.tooTall.text":
    "It is {file}\u00a0mm tall; this printer goes up to {printer}\u00a0mm, from what is set here.",
  "file.damaged": "This file seems to be damaged",
  "file.damaged.at": "This file seems to be damaged, at layer {layer}",
  "file.damaged.text":
    "A part of it is missing or cannot be read. Send it again, or slice the model again.",
  "file.emptyLayer": "This file has an empty layer",
  "file.emptyLayer.at": "Layer {layer} of this file is empty",
  "file.emptyLayer.text":
    "There is nothing on it, and more above it: what comes next may not hold. Look at it in the slicer.",
  "file.notGoneThrough":
    "Not yet checked for damage. This is done while nothing prints.",
  "file.vat":
    "This print takes more resin than the vat holds ({volume} ml): it will need topping up along the way.",
  "file.print": "Print",
  "file.print.anyway": "Print anyway",
  "file.starting": "Starting…",
  "warmth.title": "The temperature is {degrees}",
  "warmth.unknown": "Temperature not known",
  "warmth.too_cold": "That is below the {from}\u00a0°C you set for printing.",
  "warmth.too_hot": "That is above the {to}\u00a0°C you set for printing.",
  "warmth.temperature_unknown": "The sensor does not say how warm it is.",
  "warmth.heats":
    "Meepearl can switch the heater on, and start the print by itself once it has stayed warm enough.",
  "warmth.waits":
    "Meepearl can start the print by itself once it has stayed warm enough.",
  "warmth.now": "Print now",
  "warmth.heat": "Heat, then print",
  "warmth.wait": "Wait, then print",
  "warmth.waiting.stir":
    "Once it is warm enough, the resin is stirred, then the print starts",
  "warmth.waiting": "The print starts once it is warm enough",
  "link.kind": "How Meepearl reaches the printer",
  "link.serial": "By cable, on its serial port",
  "link.sdcp": "Over the network, with SDCP v3",
  "link.odyssey": "Over the network, with Odyssey",
  "link.prusa_sl1": "Over the network, a Prusa SL1 or SL1S",
  "link.sdcp_first": "Only watched, the first SDCP (Saturn 3 Ultra)",
  "link.halot": "Only watched, a Creality Halot",
  "link.anycubic": "Only watched, an Anycubic with Wi-Fi",
  "robots.title": "Robots",
  "robots.intro":
    "Meepearl can ask one of your robots to do something at the printer, such as opening the lid or taking the plate off, then wait until it says that it is done. Meanwhile, no print starts and the plate does not move.",
  "robots.localOnly": "Robots are set up from the local network alone.",
  "robots.add": "Add a robot",
  "robots.change": "Change",
  "robots.change.which": "Change {name}",
  "robots.remove": "Remove",
  "robots.remove.which": "Remove {name}",
  "robots.save": "Save",
  "robots.cancel": "Cancel",
  "robots.name": "What it does",
  "robots.name.hint": "The words of its button, for example Open the lid",
  "robots.target": "Script or address",
  "robots.target.hint":
    "A script of Home Assistant, for example script.open_lid, or an address of the local network, for example http://192.168.1.30/lid",
  "robots.target.notLinked":
    "Home Assistant is not linked yet: do that first, above.",
  "robots.key": "Key (optional)",
  "robots.key.hint": "What it asks for before it does as it is told",
  "robots.key.kept": "One is kept. Leave this empty to keep it",
  "robots.key.again": "Type it again: it was given for the other address",
  "robots.minutes": "It is done within",
  "robots.after": "Ask it automatically",
  "robots.after.never": "Never: only when its button is pressed",
  "robots.after.count": "After a finished print: {time}",
  "robots.after.hint":
    "Give the resin time to drip. Nobody is there to watch then: choose this only for a robot that cannot harm anybody.",
  "robots.notFollowed":
    "Prints are not followed: no robot will be asked automatically.",
  "robots.ask.text":
    "Until it is done, no print starts and the plate does not move. Meepearl cannot stop a robot: keep its own switch within reach.",
  "robots.ask.question": "Is the way clear for it, with nobody's hands near?",
  "robots.ask.yes": "Yes, ask it",
  "robots.now": "At work: {name}",
  "robots.meanwhile": "No print can start until it says that it is done.",
  "robots.stuck": "Go and see: {name}",
  "robots.notAsked": "Not done: {name}",
  "robots.untilSeen": "No print can start until you have gone to see.",
  "robots.seen": "I have seen to it",
  "robots.why.unreachable":
    "Nothing answers at its address. Nothing was asked of it.",
  "robots.why.refused": "It does not take the key it was given.",
  "robots.why.certificate":
    "Its certificate is not one this computer trusts. Nothing was asked of it.",
  "robots.why.not_secured":
    "Its address is not on the local network, and has no HTTPS. Nothing was asked of it.",
  "robots.why.no_home_assistant":
    "Home Assistant is not linked. Nothing was asked of it.",
  "robots.why.home_assistant_failed":
    "Home Assistant does not answer as it should. Nothing was asked of the robot.",
  "robots.why.unknown_target":
    "Home Assistant has no script of that name, or cannot run it.",
  "robots.why.token_refused":
    "Home Assistant does not take the token it was given.",
  "robots.why.at_work_already":
    "Its script was running already. Nothing was asked of it.",
  "robots.why.robot_not_ready":
    "The printer did not say that it was at rest. Nothing was asked of the robot.",
  "robots.why.already_waiting":
    "A print was waiting to start. Nothing was asked of the robot.",
  "robots.why.plate_moving":
    "The plate was moving. Nothing was asked of the robot.",
  "robots.why.late": "It did not say in time that it was done.",
  "robots.why.no_answer": "It no longer answers.",
  "robots.why.not_understood":
    "What it answers is not understood. The guide says what it should be.",
  "robots.why.failed": "It says that it did not manage, or does not say more.",

  "plate.stir": "Stir the resin",
  "plate.stir.text":
    "The plate goes up and down in the vat, vibrates low in it, then nears the film very slowly to move what has settled there. Do it again if needed.",
  "plate.stir.text.high":
    "The plate goes up and down in the vat, and vibrates low in it, 3 mm above the film: it does not move what has settled there.",
  "plate.stir.warning":
    "The plate first goes down to the film, once, to find where it is. Stay beside the printer, with its switch within reach. It does not reach what has settled in the corners: stir those by hand, with a plastic scraper.",
  "plate.stir.question":
    "Is the plate empty, and the vat filled below its mark with nothing hard in it?",
  "plate.stir.yes": "Yes, stir",
  "plate.stir.now": "The resin is being stirred",
  "plate.stir.ended": "The resin was not stirred to the end",
  "plate.depth": "How low",
  "plate.depth.near": "Without touching the film while it stirs",
  "plate.depth.film": "Down to the film, at your own risk",
  "plate.film.warning":
    "The plate presses on the film up to three times, slowly, then stays above it. Something hard in the vat, even small, can go through the film and break the screen.",
  "plate.film.checked":
    "I filtered the resin and went over the film with a plastic scraper: nothing hard is left",
  "plate.then":
    "{file} is printed after that. If you stop the plate, it is not.",
  "plate.drip": "Have it drip",
  "plate.drip.text":
    "The plate vibrates where it is, for some seconds at a time, to help the resin drip off. By our calculation, it is the wait that does most, then warmth.",
  "plate.drip.warning":
    "What holds badly may come off and fall into the vat. Stay beside the printer the first times, with its switch within reach.",
  "plate.drip.question":
    "Does what was printed hold well, and is the vat still under it?",
  "plate.drip.yes": "Yes, vibrate",
  "plate.drip.now": "The plate vibrates for the resin to drip",
  "plate.drip.ended": "The plate did not vibrate to the end",
  "plate.minutes": "For",
  "plate.minute": "1 minute",
  "plate.count": "{count} minutes",
  "plate.heat": "Heat meanwhile. The heater is switched off when it is over.",
  "plate.heated": "The heater is on meanwhile.",
  "plate.cold":
    "The heater could not be switched on: the print drips without it.",
  "plate.hide": "Do not tell me this again",
  "plate.first":
    "The plate first looks for the bottom of the vat. No print can start meanwhile.",
  "plate.onePerSecond": "About 1 vibration a second.",
  "plate.perSecond": "About {count} vibrations a second.",
  "plate.until": "Until {time}. No print can start before that.",
  "plate.stops": "The plate goes back up, then stops.",
  "plate.stop": "Stop the plate",
  "plate.why.printing": "A print began on the printer.",
  "plate.why.printer_silent": "The printer no longer said where its plate was.",
  "plate.why.not_followed":
    "The plate was not where it was sent. Go and check that nothing is holding it.",
  "plate.why.too_low":
    "The plate is too close to the vat: vibrations are for a plate that is up, as after a print.",
  "plate.why.too_quick":
    "Nothing shows that the printer goes as slowly as it is told, as it must near the film. The guide says how to have the resin stirred from higher up.",
  "plate.why.moves_already":
    "The plate was moving already. Try again once it stands still.",
  "plate.why.refused": "The printer did not accept the command.",
  "plate.why.failed": "Something went wrong. The log says what.",
  "watched.text":
    "This printer is only watched: Meepearl shows what it does, and sends it nothing. Use its screen, or the software it came with.",
  "link.password": "Password of the printer",
  "link.password.hint":
    "The one its screen shows with its network settings. Leave it empty if the printer asks for none.",
  "link.password.halot":
    "The one set on its screen. That printer has it sent in a form anyone on your network can undo: choose one used nowhere else.",
  "link.password.kept": "One is kept. Leave this empty to keep it.",
  "link.address": "Address of the printer",
  "link.address.hint":
    "Its IP address, as its screen shows it. Meepearl has not been tried on a real printer over the network yet: stay near it for the first print.",
  "link.save": "Save and try",
  "link.answers": "Saved. The printer answers.",
  "link.silent":
    "Saved, but the printer does not answer. Check its address, and its password if it has one.",
  "sending.title": "Sending the file to the printer",
  "sending.then":
    "{percent}% sent. The print starts once the whole file is there.",
  "waiting.why.not_sent": "The printer did not take the whole file.",
  "waiting.title": "Waiting for the right temperature",
  "waiting.stir": "The resin is stirred first, then the print starts.",
  "waiting.planned": "Print set for later",
  "waiting.startsAt": "It starts around {time}, if the printer is ready.",
  "waiting.startsAt.heat":
    "The heater comes on a little before if it is too cold, and it must be warm enough.",
  "waiting.startsAt.warm": "It must be warm enough as well.",
  "waiting.temperature": "It is {degrees}, for {from} to {to}\u00a0°C.",
  "waiting.stirsAt":
    "The resin is stirred around {time}, if the printer is ready.",
  "waiting.until.stir":
    "The print is given up at {time} if the stirring has not begun by then.",
  "waiting.steady.stir": "The stirring begins in {duration} if it stays so.",
  "waiting.until":
    "The print is given up at {time} if it has not started by then.",
  "waiting.steady": "The print starts in {duration} if it stays so.",
  "waiting.cancel": "Give up",
  "waiting.read": "Understood",
  "waiting.notStarted": "Not printed: {file}",
  "waiting.unsure": "Maybe started: {file}",
  "waiting.heaterLeft": "The heater could not be switched off: go and see it.",
  "waiting.why.too_hot": "It got too hot.",
  "waiting.why.too_long":
    "The right temperature was not reached in time, or not held for long enough.",
  "waiting.why.temperature_unknown":
    "The sensor no longer said how warm it was.",
  "waiting.why.printer_silent": "The printer no longer said that it was idle.",
  "waiting.why.printing": "Another print was under way.",
  "waiting.why.file_changed":
    "The file was replaced, moved or deleted meanwhile.",
  "waiting.why.settings_changed": "The settings were changed meanwhile.",
  "waiting.why.heater_off": "The heater was switched off meanwhile.",
  "waiting.why.heater_silent": "The heater no longer said whether it was on.",
  "waiting.why.restarted": "Meepearl stopped meanwhile.",
  "waiting.why.not_stirred": "The resin was not stirred to the end.",
  "waiting.why.failed": "Something went wrong. The log says what.",
  "waiting.why.unsure":
    "The printer was told to print, and its answer was lost. Go and see it.",
  "file.delete.title": "Delete this file?",
  "file.delete.text": "{file} will be deleted for good.",
  "file.delete.confirm": "Delete the file",
  "file.deleted": "{file} deleted",

  // Printer not answering: the reader decides
  "printerOff.title": "Printer not answering",
  "printerOff.text":
    "Go ahead only if the printer is switched off. If it is printing this file, the print will be ruined.",
  "printerOff.file": "File: {name}",
  "printerOff.replace": "Replace anyway",
  "printerOff.delete": "Delete anyway",

  // Shared
  "common.more": "More actions",
  "common.cancel": "Cancel",
  "common.close": "Close",
  "toasts.region": "Messages",

  // Page not found
  "notFound.heading": "Page not found",
  "notFound.text": "There is nothing at this address.",
  "notFound.home": "Back to the home page",

  // What went wrong, by the code the server gives
  "error.network":
    "Meepearl cannot be reached. Check that the computer running it is switched on and on the network.",
  "error.unknown": "Something went wrong (error {status}).",
  "error.wrong_password": "This is not the password.",
  "error.too_many_attempts":
    "Too many failed attempts. Try again in {seconds} s.",
  "error.code_not_set":
    "Signing in from the Internet takes a one-time code besides the password, and none is set up. Set it up from the local network, in Meepearl's settings.",
  "error.wrong_code":
    "This is not the current one-time code. Check that the phone has saved the key, and that its clock is right.",
  "error.sign_in_closed":
    "Too many sign-in attempts failed from the Internet. Signing in from there is closed for {minutes} min; it works from the local network.",
  "error.password_too_common":
    "This password is among the first anyone would try. Choose another.",
  "error.state_unavailable":
    "Meepearl cannot use the folder it keeps its password in, or the password kept there, so its page stays shut.",
  "error.password_too_short": "A password must have at least 14 characters.",
  "error.password_too_long": "A password can have at most 1024 characters.",
  "error.password_missing": "No password was given.",
  "error.password_already_set":
    "A password has already been chosen. Sign in with it.",
  "error.password_not_set": "No password has been chosen yet.",
  "error.https_required":
    "Meepearl's page is served over HTTPS only, not over plain HTTP. Open it at its https:// address.",
  "error.local_network_only":
    "This can be done only from the local network, not from the Internet.",
  "error.state_not_written":
    "Meepearl could not save this: the folder where it keeps its password and settings cannot be written to. The drive may be full or read-only. Nothing was changed.",
  "error.login_required": "Sign in first.",
  "error.setting_not_valid": "This setting was not accepted.",
  "error.profile_not_valid":
    "This file is not a printer profile Meepearl can read. Nothing was changed.",
  "error.profile_exists":
    "Nothing was changed: there is already a model of this brand and name. Change that one, or give this one another name.",
  "error.profiles_full":
    "Nothing was changed: too many models are added already. Remove one first.",
  "error.profile_not_found":
    "This model is no longer among those that were added.",
  "error.profile_not_chosen":
    "No model is chosen, so there is no profile to export.",
  "error.camera_not_valid":
    "This was not accepted. Check the name and the address of the camera; the address takes no name and password before the host.",
  "error.no_picture": "There is no picture from this camera just now.",
  "error.timelapse_not_valid":
    "The timelapse was not changed. Check the camera and the length.",
  "error.growth_not_valid":
    "The camera that watches the prints was not changed. Choose one that is in the list.",
  "error.no_timelapse": "There is no video of this print any more.",
  "error.equipment_not_set_up": "This is not set up in Meepearl's settings.",
  "error.equipment_not_valid": "Say whether it should be on or off.",
  "error.mqtt_not_valid":
    "This was not accepted. Check the address, the port, the user and the topic.",
  "error.home_assistant_not_valid":
    "This was not accepted. Check the address, the token and the names.",
  "error.restart_not_available":
    "Meepearl is not run as a service here: restart it the way it was started.",
  "error.token_refused": "This page is out of date. Reload it and try again.",
  "error.file_too_large": "This file is larger than Meepearl accepts.",
  "error.request_too_large": "This request is larger than Meepearl accepts.",
  "error.upload_not_stored":
    "There is not enough space to store this file. Free some space and send it again.",
  "error.folder_too_deep": "Folders cannot be nested any deeper than this.",
  "error.resin_not_valid":
    "Nothing was changed: a resin has a name, not too long, and a colour.",
  "error.resins_full":
    "Nothing was changed: there are too many resins already. Remove one first.",
  "error.resin_not_found": "This resin is no longer in the list.",
  "error.upkeep_not_valid":
    "Nothing was changed: reload the page and try again.",
  "error.upkeep_not_found":
    "Meepearl does not keep track of this for this printer.",
  "error.plate_by_cable_only":
    "The plate can be moved from here only on a printer reached by its cable.",
  "error.plate_moving":
    "The plate is already moving. Wait until it has finished, or stop it.",
  "error.plate_not_empty":
    "The resin can be stirred only with nothing on the plate. Take the last print off first, and say so.",
  "error.vat_not_checked":
    "Something hard in the vat can go through the film and break the screen when the plate goes down to it. Filter the resin, go over the film with a plastic scraper, and say so.",
  "error.film_out_of_reach":
    "The plate is kept higher up than usual when it stirs the resin: it cannot be asked to go down to the film.",
  "error.stir_local_only":
    "The resin can be stirred before a print only if that print is started from the local network. Nothing was started.",
  "error.plate_not_ready":
    "The printer does not say that it is at rest: the plate was not moved. Check that it is on and idle, and try again in a moment.",
  "error.robot_at_work":
    "A robot is at work at the printer. Wait until it is done, or go and see it, then say so on the home page.",
  "error.robot_not_ready":
    "The printer does not say that it is at rest: the robot was asked for nothing. Check that the printer is on and idle, and try again in a moment.",
  "error.robot_unknown": "This robot is no longer set up. Reload the page.",
  "error.robot_over": "Meepearl is no longer waiting for this robot.",
  "error.robots_changed":
    "Nothing was changed: the robots were changed from another page in the meantime. Try again.",
  "error.robots_not_valid":
    "Nothing was changed. There can be six robots at most. Each needs a name of its own, a script or an address like those shown under the field, and a key without accents.",
  "error.plate_over": "The plate is not moving any more.",
  "error.already_waiting":
    "Another print is already waiting to start. Give it up first, on the home page.",
  "error.finish_too_soon":
    "The print takes longer than that. Choose a later time, or start it now.",
  "error.finish_too_late":
    "A print can start at most 24 hours from now. Choose an earlier time.",
  "error.finish_unknown":
    "The file does not say how long its print takes, so you cannot choose when it ends.",
  "error.wait_not_set_up":
    "Waiting for the right temperature is not set up. See Settings, Equipment, Home Assistant.",
  "error.wait_local_only":
    "A print can be made to wait only from the local network.",
  "error.printer_not_ready":
    "The printer does not say that it is ready, or a print has only just ended: no print can wait for it. Check that it is on and idle, and try again in a moment.",
  "error.wait_no_heater":
    "The heater could not be switched on, and nothing was started. See Settings, Equipment, Home Assistant.",
  "error.wait_heater_left":
    "The print was given up, but the heater could not be switched off. Go and check it.",
  "error.wait_over": "This print is not waiting any more.",
  "error.wait_started": "Too late: the print has started.",
  "error.wait_file_changed":
    "The file is no longer the one that was to be printed. Start it again from the files.",
  "error.too_cold": "It is too cold to print.",
  "error.too_hot": "It is too hot to print.",
  "error.temperature_unknown": "The sensor does not say how warm it is.",
  "error.name_taken":
    "A file or a folder of this name is already there, and nothing was changed. Choose another name or another folder.",
  "error.kind_changed":
    "The end of the name, after its last dot, says what the file is: leave it as it was.",
  "error.folder_into_itself":
    "A folder cannot be moved into itself, or into a folder inside it.",
  "error.transfer_in_progress":
    "A file is being sent into this folder. Try again once it is in.",
  "error.not_moved":
    "The name or the folder could not be changed: the name may be too long, or the drive read-only. Meepearl's log says more.",
  "error.folder_exists": "A folder or a file of this name is already there.",
  "error.name_not_allowed":
    'This name cannot be used. Leave out apostrophes, slashes and the characters \\ : * ? " < > |, do not end it with a dot, and keep it under 255 characters.',
  "error.file_being_written":
    "This file is still being copied. Try again once the copy is over.",
  "error.name_is_a_folder": "This is the name of a folder, not of a file.",
  "error.upload_unanswered":
    "Meepearl did not answer after the file was sent. Look at the list: the file may be there.",
  "error.only_watched":
    "This printer is only watched: Meepearl shows what it does, and sends it nothing. Use its screen, or the software it came with.",
  "error.type_not_supported":
    "This is not a file the printer can print. It takes: {kinds}.",
  "error.folder_gone":
    "This folder is no longer there: it was removed or renamed since the list was shown.",
  "error.file_replaced":
    "Another file has taken this name since the list was shown: nothing was deleted.",
  "error.file_gone":
    "This file is no longer there: it was removed or renamed since the list was shown.",
  "error.folder_not_created":
    "The folder could not be made: its name may be too long, or the drive full.",
  "error.printer_not_answering":
    "The printer did not answer, so Meepearl cannot tell whether this file is being printed. It was left untouched.",
  "error.printer_answer_unclear":
    "Meepearl could not get a clear answer from the printer, so this file was left untouched. Try again in a moment.",
  "error.host_command_refused":
    "The computer running Meepearl did not accept the command.",
  "error.print_in_progress":
    "The printer is already printing. Wait for the print to finish or stop it first.",
  "error.print_would_be_lost":
    "A print is under way, and needs this computer: it would be lost.",
  "error.print_just_started":
    "A print was started a moment ago. Files are protected for half a minute after a print starts, even if it was stopped. Try again in a moment.",
  "error.file_in_use":
    "This file is being printed: it cannot be changed until the print is over.",
  "error.print_file_unknown":
    "The printer is printing but does not say which file, so this one was left untouched. Try again in a moment.",
  "error.browser_not_served":
    "This address is for slicers, not for a web browser.",
  "error.printer_error":
    "The printer did not accept the command. Check that it is switched on, and connected by its cable or the network.",
  "error.malformed":
    "What was sent is not what Meepearl expects. Reload the page and try again.",
  "error.passkeys_unavailable":
    "Access keys need a public name for Meepearl, written like printer.example.org: no https://, no port, and not a number such as 192.168.1.20. Set public_name under [internet] in its configuration, then restart Meepearl.",
  "error.passkeys_not_here":
    "Access keys only work with the page opened at its public name over HTTPS, not at an IP address.",
  "error.passkeys_full":
    "{count} access keys are registered already, the most allowed. Remove one first.",
  "error.app_keys_full":
    "The most applications allowed have a key already. Take one back first.",
  "error.app_request_gone":
    "This application no longer waits for an answer. Ask again from the application.",
  "error.passkey_not_started":
    "This access key can no longer be added: it took too long, or something changed meanwhile. Start again.",
  "error.passkey_name_invalid":
    "This name cannot be used: {count} characters at most, on one line, with no invisible or very recent character (some emoji).",
  "error.signed_out_not_kept":
    "This browser is signed out, but Meepearl could not save that: the folder where it keeps its password and settings cannot be written to. The drive may be full or read-only.",
  "error.passkey_already_there": "This access key is already registered.",
  "error.passkey_not_found": "This access key is no longer registered.",
  "error.passkey_wrong_origin":
    "The access key was made at another address than the one Meepearl expects: its public name, with the port set as public_port. Open the page at that address, or set public_port under [internet] in Meepearl's configuration to the port the router listens on, restart Meepearl, and start again.",
  "error.passkey_wrong_site":
    "The access key was made for another name than Meepearl's. Start again from its public name.",
  "error.passkey_wrong_challenge":
    "The access key does not answer what was asked. Start again.",
  "error.passkey_wrong_type":
    "What the browser sent was made for something else. Start again.",
  "error.passkey_user_not_verified":
    "The device did not check who was there (a finger, a face or its code). Use one that does, or set up its lock.",
  "error.passkey_key_not_supported":
    "This device makes a kind of key Meepearl does not take. Try another device.",
  "error.passkey_malformed":
    "What the browser sent for the access key cannot be read. Start again.",
  "error.passkey_sign_in_expired":
    "This sign-in took too long, or was already used. Start again.",
  "error.passkey_copied":
    "The counter of this access key went backwards: there may be a copy of it. Sign in another way, remove it in Settings and register it again.",
  "error.passkey_refused": "This access key was not accepted.",
  "error.passkeys_only_last_key":
    "This is the last access key, and only access keys can sign in from the Internet. Turn that off first, or add another key.",
  "error.passkeys_none":
    "Add an access key first: with none, nobody could sign in from the Internet.",
  "error.passkeys_only":
    "From the Internet, you can sign in to Meepearl only with an access key. Use one, or sign in from the local network.",
  "error.passkey_session_needed":
    "From the Internet, this would sign this page out: sign in with an access key first, or turn it on from the local network.",
  "error.paused_cannot_stop":
    "This printer does not stop a print that is paused. Resume the print, then stop it; or stop it from the printer's screen.",
  "error.update_local_only":
    "Meepearl can only be updated from the local network.",
  "error.update_not_possible": "This Meepearl cannot be updated from its page.",
  "error.update_under_way": "Meepearl is being updated. Wait until it is over.",
  "error.update_printing":
    "The printer is printing. Update Meepearl once it is over.",
  "error.update_print_waiting":
    "A print is waiting to start. Update Meepearl once that print is over, or give it up on the home page.",
  "error.update_plate_moving":
    "The plate is moving. Update Meepearl once it is over, or stop it, on the home page.",
  "error.update_robot_at_work":
    "A robot is at work at the printer. Update Meepearl once it is done.",
  "error.update_heater_on":
    "The heater is on. Switch it off, then update Meepearl.",
  "error.update_printer_silent":
    "The printer does not say that it is at rest. Check that it is switched on, then try again.",
  "error.update_not_started":
    "The computer Meepearl runs on did not start the update.",
  "error.update_looking":
    "Meepearl is already looking for a newer version. Wait a moment, then try again.",
  "error.update_unreachable":
    "Meepearl could not look for newer versions. Check that the computer it runs on can reach the Internet.",
  "error.update_untrusted":
    "What was found is not signed by the makers of Meepearl. Nothing was installed.",
  "error.backup_not_valid":
    "Nothing was changed: this file cannot be put back.",
  "error.backup_too_new":
    "Nothing was changed: this backup was made by a newer Meepearl. Update this one first.",
  "error.restore_not_now":
    "Nothing was changed: settings can be put back only when nothing is printing, waiting to be printed, moving or heating.",
  "error.printer_busy":
    "The printer is not ready yet: after a pause it is still lifting the plate. Try again in a few seconds.",
  "error.file_unreadable": "This file cannot be read as a file to print.",
  "error.file_read_failed": "This file could not be read from the drive.",
  "error.internal_error": "Meepearl ran into an error. Its log says more.",
  "error.cross_site_request":
    "Meepearl refused this request as coming from another site.",
  "error.host_not_allowed":
    "Meepearl does not answer to the name this page was opened under.",
} as const;

export type TextKey = keyof typeof en;
