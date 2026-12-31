import type { TextKey } from "./en";

/**
 * Les textes de la page en français. Espaces insécables avant « : ; ? ! »
 * et à l'intérieur des guillemets, comme le veut l'usage.
 */
export const fr: Record<TextKey, string> = {
  "app.skipToContent": "Aller au contenu",
  "help.title": "Aide",
  "help.open": "Aide sur cet écran",
  "help.what": "Que faire\u00a0?",
  "help.search": "Chercher dans l'aide",
  "help.here": "Sur cet écran",
  "help.guide": "Tout le guide",
  "help.none": "Rien dans le guide n'a tous ces mots.",
  "help.found.many": "{count} endroits trouvés",
  "help.found.one": "1 endroit trouvé",
  "help.loading": "Ouverture du guide…",
  "help.failed": "Le guide n'a pas pu être ouvert.",
  "help.missing": "Ceci n'est pas dans le guide de cette installation.",
  "help.all": "Toute l'aide",

  "nav.main": "Navigation principale",
  "nav.dashboard": "Accueil",
  "nav.files": "Fichiers",
  "nav.history": "Historique",
  "title.dashboard": "Accueil",
  "title.files": "Fichiers",
  "title.history": "Historique",
  "title.notFound": "Page introuvable",
  "title.signIn": "Connexion",
  "title.choosePassword": "Choisir un mot de passe",
  "title.settings": "Réglages",
  "nav.settings": "Réglages",

  "access.checking": "Ouverture de Meepearl…",
  "access.refused.title": "Meepearl n'a pas ouvert sa page",
  "access.shut.title": "Meepearl ne peut pas ouvrir sa page",
  "access.shut.text":
    "Il ne peut pas utiliser le dossier où il garde son mot de passe, ou le mot de passe qui s'y trouve\u00a0: plutôt que de laisser entrer n'importe qui, il ne laisse entrer personne. Sur l'ordinateur qui le fait tourner, le journal de Meepearl indique le dossier\u00a0: donnez-le, avec ce qu'il contient, au compte de Meepearl, vérifiez qu'il est accessible en écriture, puis redémarrez Meepearl. Cette page s'ouvrira alors toute seule.",
  "access.key.signIn": "Utiliser une clé d'accès",
  "access.key.or": "ou avec le mot de passe",
  "access.key.waiting": "Suivez les instructions de votre appareil…",
  "access.key.cancelled":
    "Connexion non effectuée\u202f: annulée, refusée par le navigateur, ou l'appareil a mis trop de temps.",
  "access.key.failed": "L'appareil n'a pas pu vous connecter.",
  "access.key.refused.password":
    "Si cet appareil ne détient aucune clé d'accès pour ce Meepearl, utilisez le mot de passe ou un autre appareil.",
  "access.key.refused.noPassword":
    "Si cet appareil ne détient aucune clé d'accès pour ce Meepearl, utilisez un autre appareil, ou connectez-vous depuis le réseau local.",
  "access.key.only":
    "Depuis Internet, Meepearl n'accepte que la connexion par clé d'accès.",
  "access.key.openPublic":
    "Ouvrez Meepearl à son nom public pour vous connecter avec une clé d'accès, ou connectez-vous depuis le réseau local.",
  "access.key.unsupported":
    "Ce navigateur ne peut pas utiliser de clés d'accès\u202f: utilisez-en un autre, ou connectez-vous depuis le réseau local.",
  "access.key.noCode":
    "Depuis Internet, le mot de passe demande aussi un code à usage unique, et aucun n'est configuré\u202f: connectez-vous avec une clé d'accès, ou depuis le réseau local.",
  "access.key.noneUsable":
    "Aucune clé d'accès n'est utilisable pour l'instant\u202f: connectez-vous depuis le réseau local.",
  "access.key.wait": "Trop de tentatives. Réessayez dans {seconds}\u00a0s.",
  "access.key.wait.unknown": "Trop de tentatives. Réessayez dans un instant.",
  "access.key.closed":
    "Trop de connexions refusées depuis Internet\u202f: la connexion y est fermée pour l'instant. Réessayez plus tard, ou connectez-vous depuis le réseau local.",
  "signIn.signedOut": "Votre session est terminée. Reconnectez-vous.",
  "signIn.heading": "Connexion à Meepearl",
  "signIn.password": "Mot de passe",
  "signIn.submit": "Se connecter",
  "signIn.submitting": "Connexion…",
  "signIn.lost":
    "Mot de passe perdu\u202f? Sur l'ordinateur qui fait tourner Meepearl, lancez «\u00a0sudo meepearl reset-password\u00a0», ou déposez un fichier vide nommé «\u00a0reset-password\u00a0» sur la partition de démarrage de sa carte puis redémarrez-le. Un nouveau mot de passe se choisit alors ici.",
  "signIn.code": "Code à usage unique",
  "signIn.code.hint": "Les six chiffres donnés par votre téléphone.",
  "signIn.code.missing": "Saisissez le code donné par votre téléphone.",
  "signIn.wrongEither":
    "Ce n'est pas le mot de passe, ou pas le code du moment. Un code ne sert qu'une fois\u202f: s'il a déjà servi, attendez le suivant.",
  "internet.noCode.heading":
    "La connexion depuis Internet n'est pas configurée",
  "internet.noCode.text":
    "Depuis Internet, Meepearl demande un code à usage unique en plus du mot de passe, et aucun n'est configuré. Connectez-vous depuis le réseau local et configurez-le dans les réglages.",
  "internet.notSetUp.heading": "Meepearl n'est pas encore configuré",
  "internet.notSetUp.text":
    "Son mot de passe se choisit depuis le réseau local, pas depuis Internet.",
  "choose.heading": "Choisir un mot de passe",
  "choose.intro":
    "Il sera demandé à toute personne qui ouvre cette page. Les trancheurs (Lychee, ChiTuBox, UVtools) envoient leurs fichiers sans lui\u00a0: leur accès se coupe dans les réglages.",
  "choose.cleared":
    "Le mot de passe de Meepearl a été effacé. Choisissez-en un nouveau.",
  "choose.new": "Nouveau mot de passe",
  "choose.hint":
    "Au moins 14 caractères. Quelques mots font un bon mot de passe.",
  "choose.repeat": "Répéter le mot de passe",
  "choose.submit": "Choisir ce mot de passe",
  "choose.submitting": "Enregistrement…",
  "choose.mismatch": "Les deux mots de passe ne sont pas identiques.",

  "settings.heading": "Réglages",
  "settings.access": "Accès",
  "settings.loading": "Lecture des réglages…",
  "settings.loadError": "Les réglages n'ont pas pu être lus",
  "settings.saved": "Enregistré",
  "settings.printer": "Imprimante",
  "settings.name": "Nom affiché pour l'imprimante",
  "settings.name.hint":
    "Affiché en haut de chaque page. Laissez vide pour reprendre le nom du fichier de configuration.",
  "settings.name.save": "Enregistrer le nom",
  "settings.slicers": "Trancheurs",
  "settings.slicers.intro":
    "Les trancheurs envoient des fichiers et lancent des impressions par le réseau sans le mot de passe\u00a0: ils ne savent pas en donner. Coupez ce que vous n'utilisez pas.",
  "settings.uvtools": "UVtools",
  "settings.uvtools.hint":
    "Fichiers et commandes envoyés par UVtools, sur le port que Meepearl garde en clair pour les trancheurs.",
  "settings.sdcp": "Lychee et ChiTuBox (SDCP)",
  "settings.sdcp.hint":
    "Le protocole d'impression en réseau de Lychee Slicer et ChiTuBox\u00a0: découverte, fichiers et commandes sur les ports 3000 et 3030.",
  "settings.prints": "Impressions",
  "settings.stir": "Remuer la résine avant d'imprimer",
  "settings.stir.hint":
    "Le plateau la remue une fois l'impression demandée, après l'attente de la bonne température s'il y en a une, et l'impression part ensuite. Seulement pour les impressions lancées depuis cette page, sur le réseau local\u00a0: vous pouvez choisir autrement à chaque fois. À activer une fois que vous l'avez vu faire depuis la page d'accueil.",
  "settings.adhesion": "Faire une pause pour vérifier l'accroche au plateau",
  "settings.adhesion.hint":
    "Une seule fois, quelques couches après le début des supports, pour ne laisser aucune marque sur la pièce. L'impression attend ensuite que vous la repreniez ou l'arrêtiez. Si Meepearl n'est pas sûr de l'endroit où sont les supports, il ne fait pas de pause. Vous pouvez choisir autrement à chaque impression lancée depuis la page.",
  "settings.stir.when": "Quand",
  "settings.stir.each": "Avant chaque impression",
  "settings.stir.rested": "Seulement si la résine a reposé assez longtemps",
  "settings.stir.rested.hint":
    "Depuis la dernière impression ou le dernier brassage par le plateau. Si Meepearl ne peut pas le savoir, il propose de remuer.",
  "settings.stir.hours": "A reposé au moins",
  "settings.stir.hour": "{count}\u00a0heure",
  "settings.stir.count": "{count}\u00a0heures",
  "stir.stood.short": "Elle repose depuis moins d'une heure.",
  "stir.stood.hours": "Elle repose depuis {count}\u00a0h.",
  "stir.stood.days": "Elle repose depuis {count}\u00a0jours.",
  "stir.first": "Remuer d'abord la résine",
  "stir.first.hint":
    "Plateau vide, et rien de dur dans la cuve\u00a0: le plateau descend une fois jusqu'au film.",
  "stir.first.now": "La résine est d'abord remuée",
  "file.adhesion": "Faire une pause pour vérifier l'accroche",
  "file.adhesion.hint":
    "Une seule fois, au début, dans les supports. Ensuite, reprenez ou arrêtez.",
  "adhesion.paused": "L'impression tient-elle au plateau\u00a0?",
  "adhesion.paused.text":
    "Allez voir\u00a0: Meepearl l'a mise en pause dans les supports pour cela. S'ils tiennent partout, reprenez. S'il en manque ou s'ils se sont décollés, arrêtez\u00a0: vous économisez la résine et le temps. L'impression reste en pause d'ici là.",
  "supply.title.now":
    "L'alimentation de l'ordinateur de Meepearl a faibli pendant cette impression",
  "supply.title.last":
    "L'alimentation de l'ordinateur de Meepearl a faibli pendant la dernière impression",
  "supply.once": "Une fois, à {time}.",
  "supply.once.least": "Au moins une fois, à {time}.",
  "supply.many": "{count} fois, de {first} à {last}.",
  "supply.many.least": "Au moins {count} fois, de {first} à {last}.",
  "supply.risk":
    "Si l'ordinateur s'éteint, l'imprimante n'a plus le fichier, et l'impression peut échouer.",
  "supply.wait": "Laissez d'abord finir l'impression.",
  "supply.do":
    "Utilisez une alimentation prévue pour le Raspberry Pi. Si l'imprimante l'alimente, débranchez ce qui est sur son port USB, comme une caméra, ou donnez-lui sa propre alimentation\u00a0: jamais les deux à la fois.",
  "adhesion.searching":
    "Recherche dans le fichier de l'endroit où faire une pause pour vérifier l'accroche.",
  "adhesion.planned":
    "Une pause pour vérifier l'accroche est prévue à la couche {layer}.",
  "adhesion.asked": "Mise en pause pour vérifier l'accroche.",
  "adhesion.nowhere":
    "Pas de pause pour vérifier l'accroche : aucune suite de couches faite uniquement de supports n'a été trouvée au début du fichier.",
  "adhesion.missed":
    "Pas de pause pour vérifier l'accroche : les supports étaient passés avant qu'elle puisse être demandée.",
  "adhesion.failed":
    "L'imprimante a reçu l'ordre de faire une pause pour vérifier l'accroche, mais elle a continué.",
  "settings.files": "Fichiers",
  "settings.assumeOff": "Ne pas demander quand l'imprimante ne répond pas",
  "settings.assumeOff.hint":
    "Remplacer ou supprimer un fichier se fait alors sans question quand l'imprimante est muette, comme si vous aviez confirmé qu'elle est éteinte. Un fichier en cours d'impression reste protégé quand l'imprimante répond.",
  "settings.restartNeeded":
    "Ce changement prendra effet au prochain démarrage de Meepearl.",
  "settings.restartByHand":
    "Redémarrez Meepearl de la façon dont il a été lancé pour que cela prenne effet.",
  "settings.restart": "Redémarrer Meepearl",
  "settings.restarting": "Redémarrage…",
  "settings.restarted": "Meepearl redémarre. Cette page revient toute seule.",
  "settings.back": "Meepearl est de retour.",
  "settings.notBack":
    "Meepearl n'est pas encore de retour. Vérifiez qu'il tourne, puis rechargez cette page.",
  "profile.title": "Modèle de l'imprimante",
  "profile.intro":
    "Une fois le modèle choisi, les trancheurs affichent la bonne imprimante, et un fichier prévu pour une autre est signalé dès la première impression.",
  "profile.model": "Modèle",
  "profile.none": "Non choisi",
  "profile.fromFile": "{printer} (depuis un fichier)",
  "profile.resolution": "Écran\u00a0: {size} pixels",
  "profile.volume": "Volume d'impression\u00a0: {size} mm",
  "profile.vat": "Cuve\u00a0: {volume} ml",
  "profile.vat.unknown": "Cuve\u00a0: capacité inconnue",
  "profile.use": "Utiliser ce modèle",
  "profile.import": "Importer un profil",
  "profile.read":
    "Le fichier a été lu. Voici ce qu'il contient\u00a0; il ne sert pas encore.",
  "profile.read.same": "Le fichier a été lu. Il contient ce qui sert déjà.",
  "profile.export": "Exporter ce profil",
  "profile.added": "{printer} (ajouté par vous)",
  "profile.add": "Ajouter un modèle",
  "profile.edit": "Modifier ce modèle",
  "profile.remove": "Retirer ce modèle",
  "profile.removed": "Le modèle est retiré.",
  "profile.remove.title": "Retirer {printer}\u00a0?",
  "profile.remove.text":
    "Ce qui a été saisi pour lui est perdu. Pour le garder, utilisez ce modèle et exportez d'abord son profil.",
  "profile.form.add": "Ajouter un modèle",
  "profile.form.edit": "Modifier {printer}",
  "profile.form.intro":
    "Ces valeurs sont dans la notice de l'imprimante, ou dans votre trancheur, aux réglages de la machine.",
  "profile.form.brand": "Marque",
  "profile.form.model": "Modèle",
  "profile.form.screen": "Écran, en pixels",
  "profile.form.volume": "Volume d'impression, en millimètres",
  "profile.form.width": "Largeur",
  "profile.form.depth": "Profondeur",
  "profile.form.height": "Hauteur",
  "profile.form.vat":
    "Contenance de la cuve, en millilitres (si vous la connaissez)",
  "profile.form.use": "Ajouter et utiliser",
  "profile.form.save": "Enregistrer",
  "profile.wrong.name": "Saisissez un nom de 64 caractères au plus.",
  "profile.wrong.resolution":
    "Saisissez deux nombres entiers supérieurs à zéro, par exemple 3840 et 2400.",
  "profile.wrong.xyz_size":
    "Saisissez trois nombres supérieurs à zéro, avec trois décimales au plus, par exemple 192,5, 120 et 200.",
  "profile.wrong.vat_ml":
    "Saisissez un nombre supérieur à zéro, ou laissez ce champ vide.",
  "profile.first.title": "Quelle est votre imprimante\u00a0?",
  "profile.first.intro":
    "Une fois le modèle choisi, les trancheurs affichent la bonne imprimante, un fichier prévu pour une autre est signalé dès la première impression, et la page prend ses couleurs.",
  "profile.first.later": "Plus tard",
  "profile.first.put":
    "Vous pouvez la choisir à tout moment dans les réglages.",
  "equipment.title": "Équipements",
  "equipment.one": "{name}\u00a0: {state}",
  "equipment.heater": "Chauffage",
  "equipment.fan": "Ventilation",
  "equipment.light": "Lumière",
  "equipment.on": "Allumer",
  "equipment.off": "Éteindre",
  "equipment.state.on": "En marche",
  "equipment.state.off": "À l'arrêt",
  "equipment.state.unknown": "État inconnu",
  "equipment.until.print": "jusqu'à la fin de l'impression",
  "equipment.until.printer": "tant que l'imprimante est allumée",
  "equipment.until.heater": "tant que le chauffage sert",
  "equipment.offAt": "s'éteint vers {time}",
  "equipment.notLimited": "aucune extinction prévue",
  "equipment.untilAsked": "jusqu'à ce qu'on l'éteigne",
  "equipment.awaited": "Demandé. La prise doit encore le confirmer.",
  "equipment.notConfirmed":
    "La demande est partie, mais la prise ne dit pas l'avoir suivie. Allez voir sur place.",
  "equipment.notDone": "La demande n'a pas abouti.",
  "equipment.fan.unlimited":
    "La ventilation a reçu l'ordre de s'allumer, mais rien ne l'éteindra toute seule.",
  "equipment.confirm.heaterOn": "Allumer le chauffage\u00a0?",
  "equipment.confirm.fanOff": "Éteindre la ventilation\u00a0?",
  "equipment.confirm.away":
    "Vous n'êtes pas sur le réseau local. Assurez-vous que rien près du chauffage ne peut prendre feu, et qu'il peut rester allumé sans personne sur place.",
  "equipment.confirm.printing":
    "Une impression est en cours\u00a0: ses vapeurs ne seront plus évacuées. Meepearl ne rallumera pas la ventilation pendant cette impression.",
  "equipment.confirm.heating":
    "Le chauffage est allumé\u00a0: les vapeurs de résine ne seront plus évacuées.",
  "equipment.confirm.leave": "Ne rien changer",
  "cameras.title": "Caméras",
  "cameras.intro":
    "Facultatif. Une image de l'imprimante sur la page d'accueil, renouvelée toutes les 10 à 20 secondes tant que quelqu'un la regarde. Rien n'est pris le reste du temps.",
  "cameras.localOnly":
    "Les caméras s'ajoutent et se retirent depuis le réseau local seulement.",
  "cameras.kind": "Où est la caméra\u00a0?",
  "cameras.kind.network":
    "Sur le réseau\u00a0: une caméra, ou un programme, qui donne une image à une adresse",
  "cameras.kind.ribbon": "Sur le connecteur à nappe du Raspberry Pi",
  "cameras.name": "Nom de la caméra",
  "cameras.name.hint": "Par exemple Plateau",
  "cameras.address": "Adresse de l'image",
  "cameras.address.hint":
    "L'adresse d'une image seule en JPEG, pas celle d'une vidéo. Par exemple http://camera.local/image.jpg",
  "cameras.number": "Numéro de la caméra",
  "cameras.number.hint":
    "0, sauf si plusieurs caméras sont branchées sur ce Raspberry Pi.",
  "cameras.upsideDown": "La caméra est à l'envers",
  "cameras.add": "Ajouter cette caméra",
  "cameras.added": "Caméra ajoutée. Son image arrive dans quelques secondes.",
  "cameras.incomplete": "Remplissez d'abord tous les champs.",
  "cameras.remove": "Retirer {name}",
  "cameras.removed": "Caméra retirée.",
  "cameras.onRibbon": "Sur le connecteur à nappe, numéro {number}",
  "cameras.picture": "Ce que voit la caméra {name}",
  "cameras.takenAt": "Prise le {date}",
  "cameras.taking": "L'image arrive…",
  "cameras.problem.unreachable":
    "La caméra est injoignable. Vérifiez qu'elle est allumée, et son adresse.",
  "cameras.problem.no_answer": "La caméra n'a pas fini de répondre à temps.",
  "cameras.problem.certificate":
    "Le certificat de la caméra ne peut pas être vérifié. Utilisez http:// pour une caméra de votre propre réseau.",
  "cameras.problem.not_secured":
    "Cette adresse est hors du réseau local\u00a0: elle doit commencer par https://.",
  "cameras.problem.refused":
    "La caméra demande un mot de passe. Donnez une adresse qui n'en demande pas, ou qui le contient.",
  "cameras.problem.too_large":
    "L'image dépasse 4\u00a0Mo. Choisissez une taille plus petite dans la caméra.",
  "cameras.problem.not_a_picture":
    "Ce qui vient de cette adresse n'est pas une image JPEG. C'est peut-être une page ou une vidéo.",
  "cameras.problem.no_tool":
    "L'outil de la caméra manque. Sur le Raspberry Pi\u00a0: sudo apt install rpicam-apps-lite",
  "cameras.problem.no_camera":
    "Le Raspberry Pi ne voit aucune caméra. Vérifiez la nappe, courant coupé, puis redémarrez.",
  "cameras.problem.failed":
    "La caméra a donné une erreur. Vérifiez son adresse, ou qu'aucun autre programme ne l'utilise.",
  "timelapse.title": "Timelapse des impressions",
  "timelapse.intro":
    "Facultatif. Une image est prise de couche en couche, plateau relevé, et une vidéo en est faite une fois l'impression finie. Elle est dans l'historique avec son impression, et disparaît avec elle.",
  "timelapse.notFollowed":
    "Meepearl ne suit pas les impressions\u00a0: le fichier de configuration a coupé ce suivi. Aucun timelapse ne peut être fait.",
  "timelapse.camera": "Caméra du timelapse",
  "timelapse.none": "Pas de timelapse",
  "timelapse.secs": "Durée de la vidéo, en secondes",
  "timelapse.secs.hint":
    "De {least} à {most}. Une impression de peu de couches en donne une plus courte.",
  "timelapse.save": "Enregistrer le timelapse",
  "timelapse.saved": "Enregistré. Cela vaut aussi pour l'impression en cours.",
  "timelapse.see": "Voir la vidéo",
  "timelapse.see.of": "Voir la vidéo de {name}",
  "timelapse.fetching": "Récupération de la vidéo…",
  "timelapse.video": "Vidéo de {name}",
  "timelapse.download": "Garder la vidéo",
  "timelapse.problem.no_room":
    "Plus aucune image n'est prise\u00a0: il reste moins de 500\u00a0Mo sur le disque.",
  "timelapse.problem.no_video_tool":
    "Le programme qui fait la vidéo manque. Sur l'ordinateur où tourne Meepearl\u00a0: sudo apt install ffmpeg",
  "timelapse.problem.no_video":
    "La vidéo d'une impression n'a pas pu être faite. Ses images sont gardées, et un nouvel essai aura lieu au prochain démarrage de Meepearl.",
  "growth.title": "Avertir quand une impression ne grandit plus",
  "growth.intro":
    "Facultatif, et pas encore essayé sur une vraie impression. Une caméra regarde de temps en temps si quelque chose grandit sous le plateau. Si rien ne semble plus grandir, la page d'accueil le dit, et Home Assistant s'il est relié. C'est un avertissement, qui peut se tromper\u00a0: rien n'est mis en pause ni arrêté. Il ne dit rien des 45 premiers millimètres, et une impression de moins de 60\u00a0mm environ n'est pas surveillée\u00a0: pour le début, choisissez la pause qui vérifie l'accroche.",
  "growth.notFollowed":
    "Meepearl ne suit pas les impressions\u00a0: le fichier de configuration a coupé ce suivi. Aucune ne peut être surveillée.",
  "growth.camera": "Caméra qui surveille les impressions",
  "growth.none": "Aucune caméra",
  "growth.save": "Enregistrer la caméra qui surveille",
  "growth.saved": "Enregistré. Cela vaut à partir de la prochaine impression.",
  "growth.watching":
    "L'impression en cours est comparée à sa première image. Cela ne veut pas dire que tout va bien.",
  "growth.cannot": "L'impression ne peut pas être surveillée en ce moment.",
  "growth.why.no_video_tool":
    "Le programme qui lit les images manque. Sur l'ordinateur où tourne Meepearl\u00a0: sudo apt install ffmpeg",
  "growth.why.late":
    "Elle était déjà en cours\u00a0: la première image est prise quand une impression commence.",
  "growth.why.low":
    "Le plateau était bas quand elle a commencé\u00a0: la première image est prise plateau à 60\u00a0mm de haut ou plus.",
  "growth.why.no_height":
    "L'imprimante ne dit pas à quelle hauteur est son plateau.",
  "growth.why.no_lift":
    "La caméra n'a pas donné d'image avec le plateau en haut de sa course.",
  "growth.why.layers": "Meepearl ne peut pas lire les couches de son fichier.",
  "growth.why.short":
    "Elle est trop basse\u00a0: rien n'est conclu avant 45\u00a0mm, ni sans quelques images ensuite.",
  "growth.why.not_read":
    "L'ordinateur de Meepearl n'a pas pu lire l'image. Il manque peut-être de mémoire.",
  "growth.why.dark": "Il y a trop peu de lumière, ou trop peu de contraste.",
  "growth.why.changed":
    "L'image est trop différente de la première\u00a0: une autre lumière, ou une caméra qui a bougé.",
  "growth.title.now": "La caméra ne voit rien grandir sous le plateau",
  "growth.title.last":
    "La caméra n'a rien vu grandir sous le plateau pendant la dernière impression",
  "growth.since": "Remarqué à {time}.",
  "growth.do.now":
    "L'impression continue\u00a0: Meepearl ne met rien en pause et n'arrête rien pour cela. Allez voir si la pièce est encore sur le plateau. La caméra peut se tromper.",
  "growth.do.last":
    "Si la pièce s'est décollée, cherchez ce qu'il en reste dans la cuve avant la prochaine impression.",
  "growth.picture": "Voir les images",
  "growth.seen": "Vu",
  "homekit.title": "HomeKit",
  "homekit.intro":
    "Montrer l'imprimante dans l'application Maison d'un iPhone ou d'un iPad. Maison peut alors vous dire qu'une impression commence ou finit, et que l'imprimante a besoin de vous. Rien dans Maison ne peut faire bouger l'imprimante ni lancer une impression.",
  "homekit.localOnly":
    "Le lien avec HomeKit se règle seulement depuis le réseau local.",
  "homekit.notPossible":
    "HomeKit demande un système 64 bits, et celui de cet ordinateur est en 32 bits.",
  "homekit.setUp": "Montrer dans Maison",
  "homekit.starting": "Préparation. Cela prend quelques secondes.",
  "homekit.code":
    "Sur l'iPhone, ouvrez Maison, touchez +, puis Ajouter un accessoire, puis Plus d'options. Choisissez l'imprimante et tapez ce code\u00a0:",
  "homekit.code.hint":
    "Maison dit que l'accessoire n'est pas certifié\u00a0: c'est le cas de tout ce qui n'est pas vendu avec le label d'Apple. Touchez Ajouter quand même.",
  "homekit.paired":
    "L'imprimante est dans Maison. Pour être prévenu, ouvrez-y l'accessoire, puis ses réglages, et activez les notifications.",
  "homekit.problem":
    "L'imprimante ne peut pas être montrée dans Maison pour l'instant. Meepearl réessaie tout seul\u00a0; son journal en dit plus.",
  "homekit.notFollowed":
    "Les impressions ne sont pas suivies\u00a0: Maison ne saura pas ce qui leur arrive.",
  "homekit.remove": "Retirer de Maison",
  "homekit.remove.title": "Retirer l'imprimante de Maison\u00a0?",
  "homekit.remove.text":
    "L'iPhone ne pourra plus la joindre. Supprimez ensuite aussi l'accessoire dans Maison\u00a0; les automatisations faites avec lui partent aussi.",
  "apps.title": "Suivi dans une application mobile",
  "apps.intro":
    "Voir sur un téléphone où en est l'impression, la mettre en pause, la reprendre ou l'arrêter, avec l'application OctoApp ou OctoPod. Toutes deux sont faites pour OctoPrint, un autre logiciel pour imprimantes 3D\u00a0: Meepearl leur répond de la même façon. Aucune impression ne peut être lancée depuis elles.",
  "apps.localOnly":
    "Les applications se règlent seulement depuis le réseau local.",
  "apps.enabled": "Répondre à ces applications",
  "apps.address": "Adresse à donner à l'application",
  "apps.how":
    "Dans l'application, sur le même réseau, ajoutez une imprimante à cette adresse et demandez l'accès. La question s'affiche alors en haut de cette page.",
  "apps.http":
    "Cette page n'est pas en HTTPS\u00a0: la clé d'une application circule alors en clair sur votre réseau.",
  "apps.https": "L'application doit accepter le certificat de cette page.",
  "apps.problem.port_clash":
    "Le port {port} est déjà celui d'une autre partie de Meepearl. Choisissez-en un autre sous [octoprint] dans le fichier config.toml, puis redémarrez Meepearl.",
  "apps.problem.port_in_use":
    "Le port {port} est pris par un autre programme de cet ordinateur. Choisissez-en un autre sous [octoprint] dans le fichier config.toml, puis redémarrez Meepearl.",
  "apps.problem.certificate":
    "Le certificat de la page ne peut pas être lu\u00a0: les applications n'ont pas de réponse.",
  "apps.problem.other":
    "Impossible de répondre aux applications pour l'instant\u00a0; le journal de Meepearl en dit plus.",
  "apps.keys": "Applications qui ont une clé",
  "apps.key.given": "Donnée le {date}.",
  "apps.key.used": "Dernier usage le {date}.",
  "apps.key.unused": "Pas encore utilisée.",
  "apps.key.remove": "Retirer la clé",
  "apps.key.remove.named": "Retirer la clé de «\u00a0{app}\u00a0»",
  "apps.key.remove.title": "Retirer la clé de «\u00a0{app}\u00a0»\u00a0?",
  "apps.key.remove.text":
    "L'application n'a plus accès, tout de suite. Pour suivre à nouveau les impressions, elle devra demander une autre clé.",
  "apps.key.letIn": "Autorisée. Elle doit encore venir chercher sa clé.",
  "apps.key.letIn.remove": "Ne plus laisser entrer «\u00a0{app}\u00a0»",
  "apps.key.wanted": "Si l'application demande une clé",
  "apps.key.name": "Nom de l'application",
  "apps.key.make": "Créer une clé",
  "apps.key.made": "Clé à taper dans l'application",
  "apps.key.made.hint":
    "Copiez-la maintenant\u00a0: elle ne sera plus montrée.",
  "apps.key.made.done": "Terminé",
  "apps.copy": "Copier",
  "apps.copied": "Copié",
  "apps.notCopied":
    "Le navigateur n'a pas copié. Le texte est sélectionné\u00a0: copiez-le vous-même.",
  "apps.request":
    "«\u00a0{app}\u00a0» demande à suivre vos impressions, depuis {address}",
  "apps.request.above":
    "«\u00a0{app}\u00a0» demande à suivre vos impressions. Répondez-lui en haut de la page.",
  "apps.request.text":
    "Elle verrait l'état de l'imprimante, les noms des fichiers et la caméra, et pourrait mettre une impression en pause, la reprendre ou l'arrêter. N'autorisez que si vous venez de le demander dans l'application.",
  "apps.request.refuse": "Refuser",
  "apps.request.allow": "Autoriser",
  "apps.request.allowed": "«\u00a0{app}\u00a0» peut suivre vos impressions.",
  "apps.request.refused":
    "«\u00a0{app}\u00a0» est refusée, et n'est plus écoutée pendant une heure. Par erreur\u00a0? Dans les réglages, désactivez les réponses à ces applications, puis réactivez-les.",
  "mqtt.title": "MQTT",
  "mqtt.intro":
    "Dire à un courtier MQTT ce que fait l'imprimante, pour openHAB, Node-RED, Matterbridge ou Home Assistant. Meepearl ne fait qu'y parler\u00a0: rien de ce qui est envoyé au courtier ne peut faire bouger l'imprimante ni lancer une impression.",
  "mqtt.localOnly":
    "Le lien avec MQTT se règle seulement depuis le réseau local.",
  "mqtt.setUp": "Régler MQTT",
  "mqtt.host": "Adresse du courtier",
  "mqtt.host.hint": "Un nom ou une adresse seule, par exemple 192.168.1.20",
  "mqtt.port": "Port",
  "mqtt.port.hint": "1883, ou 8883 pour une connexion sécurisée",
  "mqtt.secured": "Connexion sécurisée (TLS)",
  "mqtt.user": "Utilisateur (facultatif)",
  "mqtt.user.hint":
    "Le mieux est un compte fait pour Meepearl, qui ne peut écrire que sous son sujet, homeassistant/device et matterbridge.",
  "mqtt.password": "Mot de passe (facultatif)",
  "mqtt.password.hint": "Gardé par Meepearl, et jamais montré ensuite",
  "mqtt.password.kept":
    "Un mot de passe est gardé. Tapez-en un autre pour le remplacer.",
  "mqtt.password.again":
    "Celui qui est gardé n'est pas donné à un autre courtier\u00a0: tapez-le à nouveau.",
  "mqtt.topic": "Sujet",
  "mqtt.topic.hint":
    "Tout ce que dit Meepearl commence par lui\u00a0: meepearl/state, par exemple. À chaque Meepearl le sien.",
  "mqtt.discovery": "Apparaître tout seul dans Home Assistant",
  "mqtt.matterbridge": "Apparaître dans Matterbridge, pour Matter",
  "mqtt.addressNeeded":
    "Donnez l'adresse du courtier, et un port de 1 à 65535.",
  "mqtt.works": "Enregistré. Le courtier répond.",
  "mqtt.removed":
    "Le lien est supprimé, avec ce que Meepearl avait laissé sur le courtier s'il répond.",
  "mqtt.problem.unreachable":
    "Aucun courtier à cette adresse. Vérifiez l'adresse et le port, et qu'il est en marche.",
  "mqtt.problem.no_answer":
    "Il y a quelque chose à cette adresse, mais qui ne répond pas comme un courtier. Vérifiez le port, et si la connexion est sécurisée.",
  "mqtt.problem.certificate":
    "Le certificat de ce courtier n'est pas reconnu. Utilisez le nom pour lequel il a été fait ou, sur le réseau local, une connexion non sécurisée.",
  "mqtt.problem.not_secured":
    "Cette adresse n'est pas sur le réseau local\u00a0: la connexion doit être sécurisée. Le mot de passe n'a pas été envoyé.",
  "mqtt.problem.refused":
    "Le courtier refuse Meepearl. Vérifiez l'utilisateur et le mot de passe.",
  "mqtt.problem.failed":
    "Cela n'a pas marché. Le journal de Meepearl en dit plus.",
  "homeAssistant.title": "Home Assistant",
  "homeAssistant.intro":
    "Facultatif. Home Assistant vous envoie un message quand une impression est terminée, s'arrête d'elle-même, est en pause pour que vous la vérifiiez, ou quand l'imprimante ne répond plus. Rien ne sort de Meepearl tant que ceci n'est pas rempli.",
  "homeAssistant.localOnly":
    "Le lien avec Home Assistant se configure et se retire depuis le réseau local seulement.",
  "homeAssistant.notFollowed":
    "Meepearl ne suit pas les impressions\u00a0: le fichier de configuration a coupé ce suivi. Seule l'arrivée d'un fichier peut être annoncée.",
  "homeAssistant.address": "Adresse de Home Assistant",
  "homeAssistant.address.hint": "Par exemple homeassistant.local",
  "homeAssistant.token": "Jeton d'accès de longue durée",
  "homeAssistant.token.hint":
    "À créer dans Home Assistant, sur la page de votre profil, sous Sécurité. De préférence avec un compte qui n'est pas administrateur.",
  "homeAssistant.token.kept":
    "Un jeton est gardé, et n'est pas affiché. Laissez vide pour le conserver\u00a0; il est redemandé si l'adresse change.",
  "homeAssistant.notify": "Notification à utiliser (facultatif)",
  "homeAssistant.notify.hint":
    "Son nom dans Home Assistant, par exemple notify.mon_telephone",
  "homeAssistant.sensor": "Capteur de température (facultatif)",
  "homeAssistant.sensor.hint":
    "Relevée pendant chaque impression et montrée dans l'historique, par exemple sensor.temperature_atelier",
  "homeAssistant.warmth": "Le capteur indique {degrees}.",
  "homeAssistant.script": "Script à lancer à chaque événement (facultatif)",
  "homeAssistant.script.hint":
    "Pour vos propres automatisations, par exemple script.imprimante",
  "homeAssistant.heater":
    "Chauffage à éteindre après une impression (facultatif)",
  "homeAssistant.heater.hint":
    "Sa prise dans Home Assistant, par exemple switch.chauffage_imprimante",
  "homeAssistant.heater_timer": "Minuterie qui limite le chauffage",
  "homeAssistant.heater_timer.hint":
    "À créer dans Home Assistant, avec l'automatisation donnée dans la documentation, par exemple timer.chauffage_imprimante",
  "homeAssistant.heating":
    "Meepearl n'est pas un organe de sécurité. Le chauffage doit avoir son propre thermostat et sa propre protection, et la minuterie de Home Assistant doit l'éteindre si Meepearl s'arrête. Essayez-le une fois avant de vous y fier.",
  "homeAssistant.onFile": "Allumer le chauffage à l'arrivée d'un fichier",
  "homeAssistant.wait": "L'éteindre si rien n'est imprimé après (minutes)",
  "homeAssistant.timerNeeded":
    "Rien n'a été changé\u00a0: le chauffage demande une minuterie de Home Assistant, qui l'éteint si Meepearl s'arrête.",
  "homeAssistant.fan":
    "Ventilation à garder allumée avec l'imprimante (facultatif)",
  "homeAssistant.fan.hint":
    "Sa prise dans Home Assistant, par exemple switch.ventilation_imprimante",
  "homeAssistant.fan_timer": "Minuterie qui éteint la ventilation",
  "homeAssistant.fan_timer.hint":
    "À créer dans Home Assistant, avec l'automatisation donnée dans la documentation, par exemple timer.ventilation_imprimante",
  "homeAssistant.airing":
    "La ventilation s'allume quand l'imprimante répond, quand le chauffage s'allume et quand une impression commence. C'est la minuterie de Home Assistant qui l'éteint, une fois l'imprimante éteinte\u00a0: Meepearl peut l'être aussi à ce moment-là.",
  "homeAssistant.after":
    "L'éteindre après l'extinction de l'imprimante (minutes)",
  "homeAssistant.light": "Lumière près de l'imprimante (facultatif)",
  "homeAssistant.light.hint":
    "Son nom dans Home Assistant, par exemple light.ruban_imprimante",
  "homeAssistant.ofResin":
    "Pendant l'impression, la lumière se rapproche de la couleur de la résine de la cuve",
  "homeAssistant.follows":
    "Lui donner la couleur de l'impression\u00a0: ambre tant qu'elle dure, verte une demi-heure une fois finie, rouge quand il faut aller voir l'imprimante. Elle est ensuite remise comme avant. Si vous la changez entre-temps, Meepearl n'y touche plus jusqu'à la prochaine impression.",
  "homeAssistant.fanTimerNeeded":
    "Rien n'a été changé\u00a0: la ventilation demande une minuterie de Home Assistant, qui l'éteint après l'imprimante.",
  "homeAssistant.waitNotValid":
    "Rien n'a été changé\u00a0: une durée va de 5 à 240 minutes.",
  "homeAssistant.waitWarm":
    "Attendre la bonne température avant de lancer une impression",
  "homeAssistant.warm_from": "À partir de (°C)",
  "homeAssistant.warm_to": "Jusqu'à (°C)",
  "homeAssistant.warm_minutes": "Tenue pendant (minutes)",
  "homeAssistant.warmNotValid":
    "Rien n'a été changé\u00a0: les températures vont de 10 à 50\u00a0°C, la plus basse d'abord, tenues de 1 à 30 minutes et moins longtemps que le chauffage ne reste allumé.",
  "homeAssistant.save": "Enregistrer et essayer",
  "homeAssistant.remove": "Retirer le lien",
  "homeAssistant.unsaved": "Modifications non enregistrées",
  "homeAssistant.remove.title": "Retirer le lien avec Home Assistant\u00a0?",
  "homeAssistant.remove.text":
    "L'adresse, le jeton et les noms sont effacés. Meepearl n'envoie plus de message et ne pilote plus le chauffage, la ventilation ni la lumière.",
  "homeAssistant.part.connection": "Connexion",
  "homeAssistant.part.messages": "Messages",
  "homeAssistant.part.temperature": "Température",
  "homeAssistant.sent":
    "Enregistré. Un message d'essai a été remis à Home Assistant\u00a0: il devrait vous parvenir dans un instant.",
  "homeAssistant.works": "Enregistré. Home Assistant répond.",
  "homeAssistant.removed":
    "Le lien a été retiré. Le jeton existe toujours dans Home Assistant\u00a0: supprimez-le là-bas, sur la page de votre profil.",
  "homeAssistant.last": "Dernière annonce le {date}.",
  "homeAssistant.last.failed": "Annonce impossible le {date}.",
  "homeAssistant.problem.unreachable":
    "Home Assistant est introuvable à cette adresse. Vérifiez l'adresse, et qu'il est en marche.",
  "homeAssistant.problem.no_answer":
    "Home Assistant a été joint mais n'a pas répondu.",
  "homeAssistant.problem.certificate":
    "Le certificat de cette adresse n'est pas reconnu. Utilisez le nom pour lequel il a été fait ou, sur le réseau local, l'adresse en http://.",
  "homeAssistant.problem.not_secured":
    "Cette adresse n'est pas sur le réseau local\u00a0: elle doit commencer par https://. Le jeton n'a pas été envoyé.",
  "homeAssistant.problem.token_refused":
    "Home Assistant refuse ce jeton. Créez-en un nouveau et collez-le en entier.",
  "homeAssistant.problem.unknown_target":
    "Home Assistant ne connaît pas un de ces noms. Vérifiez-les.",
  "homeAssistant.problem.no_temperature":
    "Ce capteur ne donne pas de température, ou pas en ce moment. Vérifiez son nom et sa pile.",
  "homeAssistant.problem.no_timer":
    "Une minuterie n'a pas démarré. Vérifiez son nom.",
  "homeAssistant.problem.not_followed":
    "Meepearl ne suit pas les impressions, et ne saurait pas quand éteindre le chauffage.",
  "homeAssistant.problem.failed":
    "Home Assistant a répondu par une erreur. Son journal en dit plus.",
  "settings.code": "Code à usage unique",
  "settings.code.none":
    "Aucun n'est configuré\u202f: personne ne peut se connecter depuis Internet. Sur le réseau local, le mot de passe suffit.",
  "settings.code.set":
    "Un code à usage unique est configuré\u202f: il est demandé, en plus du mot de passe, pour se connecter depuis Internet.",
  "settings.code.localOnly":
    "Il se configure et se retire uniquement depuis le réseau local.",
  "settings.code.setUp": "Configurer le code",
  "settings.code.again": "Changer de téléphone",
  "settings.code.remove": "Retirer le code",
  "settings.code.how":
    "Dans une application qui donne des codes à usage unique (Aegis, FreeOTP, Google Authenticator…), ajoutez un compte avec cette clé, puis saisissez le code qu'elle donne.",
  "settings.code.open": "Ouvrir dans l'application du téléphone",
  "settings.code.given": "Code donné par le téléphone",
  "settings.code.given.hint":
    "Six chiffres, renouvelés toutes les trente secondes.",
  "settings.code.confirm": "Confirmer",
  "settings.code.cancel": "Annuler",
  "settings.code.done": "Le code à usage unique est configuré.",
  "settings.code.remove.what":
    "Sans lui, plus personne ne se connecte depuis Internet. Saisissez le mot de passe pour le retirer.",
  "settings.code.remove.confirm": "Le retirer",
  "settings.code.removed": "Le code à usage unique a été retiré.",
  "settings.journal": "Connexions récentes",
  "journal.caption": "Connexions et tentatives récentes",
  "journal.loading": "Lecture…",
  "journal.unread": "Le journal n'a pas pu être lu.",
  "journal.none": "Rien pour l'instant.",
  "journal.when": "Quand",
  "journal.what": "Quoi",
  "journal.where": "D'où",
  "journal.local": "Réseau local ({address})",
  "journal.internet": "Internet ({address})",
  "journal.tried.one":
    "{count} mot de passe erroné a été envoyé depuis votre visite précédente.",
  "journal.tried.many":
    "{count} mots de passe erronés ont été envoyés depuis votre visite précédente.",
  "journal.signed_in": "Connexion",
  "journal.wrong_password": "Mot de passe erroné",
  "journal.sign_in_closed": "Connexion fermée depuis Internet",
  "journal.password_chosen": "Mot de passe choisi",
  "journal.password_changed": "Mot de passe changé",
  "journal.code_set": "Code à usage unique configuré",
  "journal.code_removed": "Code à usage unique retiré",
  "journal.wrong_code": "Bon mot de passe, mauvais code à usage unique",
  "journal.code_locked":
    "Connexion par mot de passe fermée depuis Internet jusqu'à une connexion depuis le réseau local",
  "journal.passkey_signed_in": "Connexion avec une clé d'accès",
  "journal.passkey_refused": "Clé d'accès refusée",
  "journal.passkey_copied":
    "Clé d'accès refusée\u202f: elle a peut-être été copiée",
  "journal.passkeys_only_on":
    "Clés d'accès seules depuis Internet\u202f: activées",
  "journal.passkeys_only_off":
    "Clés d'accès seules depuis Internet\u202f: désactivées",
  "journal.passkey_added": "Clé d'accès ajoutée",
  "journal.passkey_removed": "Clé d'accès supprimée",
  "journal.app_key_given": "Clé donnée à une application",
  "journal.app_key_removed": "Clé d'une application retirée",
  "journal.password_reset_cli":
    "Mot de passe effacé depuis un terminal de l'ordinateur",
  "journal.code_reset_cli":
    "Code à usage unique retiré depuis un terminal de l'ordinateur",
  "journal.passkeys_reset_cli":
    "Clés d'accès supprimées depuis un terminal de l'ordinateur",
  "journal.terminal": "Cet ordinateur",
  "journal.check": "À vérifier\u202f:",
  "journal.times": ", {count}\u00a0fois",
  "signIn.tried.one":
    "{count} mot de passe erroné a été envoyé depuis votre visite précédente. Voir Réglages, Accès, Connexions récentes.",
  "signIn.tried.many":
    "{count} mots de passe erronés ont été envoyés depuis votre visite précédente. Voir Réglages, Accès, Connexions récentes.",
  "internet.again": "Réessayer",
  "access.key.again.what":
    "De retour sur le réseau local\u202f? Redemandez à Meepearl d'où cette page est ouverte.",
  "access.key.again.same":
    "Rien n'a changé\u202f: cette page est toujours ouverte depuis Internet.",
  "access.key.again.failed":
    "Meepearl n'a pas pu être joint. Réessayez dans un instant.",
  "error.code_locked":
    "La connexion depuis Internet avec le mot de passe est fermée, après trop de tentatives échouées, jusqu'à ce que quelqu'un se connecte depuis le réseau local. Une clé d'accès permet toujours de se connecter\u202f; les autres moyens d'en sortir sont dans la documentation, rubrique Dépannage.",
  "settings.code.key": "Clé à saisir",
  "settings.code.open.hint":
    "Le lien fonctionne si cette page est ouverte sur le téléphone lui-même.",
  "settings.code.replace.what":
    "Saisissez le mot de passe pour configurer le code sur un autre téléphone. Les codes du téléphone actuel cesseront de fonctionner une fois le nouveau confirmé.",
  "settings.code.continue": "Continuer",
  "signIn.triedCodes.one":
    "Le bon mot de passe a été envoyé {count} fois avec un mauvais code à usage unique depuis votre visite précédente. Si ce n'était pas vous (un code mal saisi, ou utilisé une seconde fois), quelqu'un d'autre connaît votre mot de passe\u202f: changez-le dans les réglages.",
  "signIn.triedCodes.many":
    "Le bon mot de passe a été envoyé {count} fois avec un mauvais code à usage unique depuis votre visite précédente. Si ce n'était pas vous (un code mal saisi, ou utilisé une seconde fois), quelqu'un d'autre connaît votre mot de passe\u202f: changez-le dans les réglages.",
  "settings.code.password.missing": "Saisissez le mot de passe.",
  "settings.keys": "Clés d'accès",
  "settings.keys.intro":
    "Une clé d'accès permet à votre téléphone ou à votre ordinateur de vous connecter avec son propre verrou (empreinte, visage ou code de déverrouillage), à la place du mot de passe et du code à usage unique. Pour en ajouter une, cette page doit être ouverte au nom public de Meepearl, avec un certificat que le navigateur accepte sans avertissement.",
  "settings.keys.loading": "Lecture des clés d'accès…",
  "settings.keys.unread": "Les clés d'accès n'ont pas pu être lues.",
  "settings.keys.notPossible":
    "Pour ajouter une clé d'accès, il faut un nom public pour Meepearl, avec un certificat que les navigateurs acceptent. Une seule commande met les deux en place.",
  "settings.keys.name.field": "Nom pour Meepearl",
  "settings.keys.name.help":
    "Un nom à vous, dans un domaine qui vous appartient. Chacun peut le trouver dans les listes publiques de certificats. Rien n'est ouvert sur Internet.",
  "settings.keys.name.wrong":
    "Un nom comme printer.example.org\u00a0: lettres, chiffres, tirets et points.",
  "settings.keys.dns.field": "Où son DNS est géré",
  "settings.keys.dns.help":
    "En un mot, tel que le programme lego l'appelle\u00a0: bookmyname, ovh, gandiv5… Pour un autre que BookMyName, son identifiant se met d'abord dans un fichier\u00a0: voir «\u00a0Un autre fournisseur DNS\u00a0» dans la documentation.",
  "settings.keys.dns.wrong": "Un seul mot, en minuscules et chiffres.",
  "settings.keys.command": "La commande",
  "settings.keys.command.how":
    "Tapez-la sur l'ordinateur qui fait tourner Meepearl, à son clavier ou en SSH. Elle y demande l'identifiant de votre fournisseur DNS, que cette page ne voit jamais. Elle fait d'abord un essai, et peut prendre vingt minutes. Meepearl redémarre ensuite\u00a0: revenez sur cette page.",
  "settings.keys.command.copy": "Copier la commande",
  "settings.keys.command.copied": "Copiée.",
  "settings.keys.command.notCopied":
    "Le navigateur n'a pas permis de la copier\u00a0: sélectionnez-la et copiez-la.",
  "settings.keys.state": "Ce qui est prêt",
  "settings.keys.state.unread":
    "Impossible de savoir ce qui est prêt pour les clés d'accès.",
  "settings.keys.state.certificate":
    "Le certificat est accepté par les navigateurs, jusqu'au {date}.",
  "settings.keys.state.ending":
    "Le certificat se termine le {date}, et aurait dû être renouvelé. Relancez la commande.",
  "settings.keys.state.untrusted":
    "Le certificat n'est pas de ceux que les navigateurs acceptent pour {name}. Cette commande en obtient un.",
  "settings.keys.state.unreachable": "Le certificat n'a pas pu être examiné.",
  "settings.keys.state.here": "{name} mène à Meepearl.",
  "settings.keys.state.nowhere":
    "{name} ne mène encore nulle part. Dans le DNS de votre réseau local (la box, AdGuard Home, Pi-hole…), faites-le mener à {address}.",
  "settings.keys.state.elsewhere":
    "{name} mène ailleurs qu'à cet ordinateur. C'est normal si votre box l'envoie ici. Sinon, dans le DNS de votre réseau local, faites-le mener à {address}.",
  "settings.keys.state.unknown": "Impossible de savoir où mène {name}.",
  "settings.keys.notHere":
    "Pour ajouter une clé d'accès, ouvrez cette page à l'adresse {name}.",
  "settings.keys.wrongOrigin.open":
    "Adresse attendue par Meepearl\u202f: {name}",
  "settings.keys.notHere.noName":
    "Pour ajouter une clé d'accès, ouvrez cette page au nom public de Meepearl, en HTTPS.",
  "settings.keys.notSecure":
    "Cette page est ouverte en HTTP simple. Les navigateurs ne créent de clés d'accès que sur une page ouverte en HTTPS.",
  "settings.keys.unsupported":
    "Ce navigateur ne peut pas créer de clés d'accès. Ouvrez cette page dans un autre navigateur pour en ajouter une.",
  "settings.keys.list": "Vos clés d'accès",
  "settings.keys.none": "Aucune clé d'accès pour le moment.",
  "settings.keys.created": "Ajoutée le {date}",
  "settings.keys.lastUsed": "Dernière utilisation le {date}",
  "settings.keys.neverUsed": "Jamais utilisée",
  "settings.keys.remove": "Supprimer",
  "settings.keys.remove.named": "Supprimer la clé d'accès «\u00a0{name}\u00a0»",
  "settings.keys.name": "Nom de la clé (facultatif)",
  "settings.keys.name.placeholder": "Mon téléphone",
  "settings.keys.name.default": "Clé ajoutée le {date}",
  "settings.keys.add": "Ajouter une clé d'accès",
  "settings.keys.waiting": "En attente de l'appareil…",
  "settings.keys.password.missing": "Saisissez le mot de passe.",
  "settings.keys.cancelled":
    "Opération annulée, refusée par le navigateur, ou l'appareil a mis trop de temps. Si le navigateur a affiché un avertissement de certificat pour cette page, aucune clé d'accès ne peut y être créée.",
  "settings.keys.alreadyHere":
    "Cet appareil détient déjà une clé d'accès pour Meepearl.",
  "settings.keys.failed": "L'appareil n'a pas pu créer la clé.",
  "settings.keys.full":
    "Vous avez {count} clés d'accès, le maximum. Supprimez-en une pour en ajouter une autre.",
  "settings.keys.added": "La clé d'accès a été ajoutée.",
  "settings.keys.removed": "La clé d'accès a été supprimée.",
  "settings.keys.remove.title":
    "Supprimer la clé d'accès «\u00a0{name}\u00a0»\u202f?",
  "settings.keys.remove.what":
    "Saisissez le mot de passe pour la supprimer. Meepearl ne l'acceptera plus\u202f; l'appareil la garde dans sa propre liste, où vous pouvez l'effacer.",
  "settings.keys.remove.confirm": "Supprimer la clé",
  "settings.keys.removing": "Suppression…",
  "settings.keys.only.label": "Clés d'accès seules depuis Internet",
  "settings.keys.only.help":
    "Quand ceci est activé, le mot de passe et le code à usage unique sont refusés depuis Internet. Sur le réseau local, le mot de passe fonctionne toujours.",
  "settings.keys.only.needKey": "Ajoutez d'abord une clé d'accès.",
  "settings.keys.only.on.title":
    "N'accepter que les clés d'accès depuis Internet\u202f?",
  "settings.keys.only.on.what":
    "Depuis Internet, le mot de passe et le code à usage unique seront refusés\u202f: seules les clés d'accès seront acceptées. Sur le réseau local, le mot de passe fonctionne toujours. Tous les navigateurs connectés depuis Internet avec le mot de passe et le code à usage unique y sont déconnectés pour de bon (sur le réseau local, ils restent connectés). Désactiver ceci plus tard leur permet de se reconnecter, mais ne rétablit aucune session. Saisissez le mot de passe pour confirmer.",
  "settings.keys.only.on.confirm": "N'accepter que les clés",
  "settings.keys.only.off.title":
    "Accepter de nouveau le mot de passe depuis Internet\u202f?",
  "settings.keys.only.off.what":
    "Depuis Internet, le mot de passe (avec le code à usage unique, s'il est configuré) sera de nouveau accepté, comme les clés d'accès. Les navigateurs déconnectés quand ceci a été activé le restent\u202f: il leur faudra se reconnecter. Saisissez le mot de passe pour confirmer.",
  "settings.keys.only.off.confirm": "Accepter le mot de passe",
  "settings.keys.only.saving": "Enregistrement…",
  "settings.keys.only.done.on":
    "Depuis Internet, seules les clés d'accès sont maintenant acceptées.",
  "settings.keys.only.done.off":
    "Depuis Internet, le mot de passe est de nouveau accepté.",
  "error.password_not_text":
    "Ce mot de passe contient autre chose que du texte. Choisissez-en un autre.",
  "journal.tried.more":
    "{count} mots de passe erronés ou plus ont été envoyés depuis votre visite précédente.",
  "signIn.tried.more":
    "{count} mots de passe erronés ou plus ont été envoyés depuis votre visite précédente. Voir Réglages, Accès, Connexions récentes.",
  "signIn.tried.lost":
    "Des mots de passe erronés ont été envoyés depuis votre visite précédente, trop nombreux pour que Meepearl en garde le compte. Voir Réglages, Accès, Connexions récentes.",
  "journal.tried.lost":
    "Des mots de passe erronés ont été envoyés depuis votre visite précédente, trop nombreux pour que Meepearl en garde le compte.",
  "settings.password": "Mot de passe",
  "settings.password.current": "Mot de passe actuel",
  "settings.password.repeat": "Répéter le nouveau mot de passe",
  "settings.password.change": "Changer le mot de passe",
  "settings.password.changed":
    "Mot de passe changé. Les autres navigateurs ont été déconnectés.",
  "settings.signOut": "Se déconnecter",

  "appearance.open": "Apparence",
  "appearance.ground": "Fond de la page",
  "appearance.ground.dark": "Sombre",
  "appearance.ground.light": "Clair",
  "appearance.ground.device": "Comme l'appareil",
  "appearance.colours": "Couleurs",
  "appearance.theme.pearl": "Nacre",
  "appearance.theme.cyan": "Turquoise",
  "appearance.theme.saturn": "Orange",
  "appearance.theme.yellow": "Jaune",
  "appearance.theme.mars": "Rouge",
  "appearance.theme.photon": "Vert",
  "appearance.theme.rainbow": "Arc-en-ciel",
  "appearance.theme.bear": "Ours",
  "appearance.theme.contrast": "Grande lisibilité",
  "appearance.brands": "Marques",
  "appearance.brands.hint":
    "Des couleurs approchantes de ces marques, sans lien avec elles.",
  "appearance.standIn": "Pour un fichier sans image",
  "appearance.standIn.tower": "Tour",
  "appearance.standIn.figurine": "Figurine de Meepearl",
  "appearance.typeface": "Police de caractères",
  "appearance.language": "Langue",
  "font.outfit.hint":
    "Des titres ronds, et un texte aux lettres qui ne se confondent pas",
  "font.hyperlegible.hint":
    "Des lettres dessinées pour ne pas se confondre, titres compris",
  "font.opendyslexic.hint":
    "Des lettres lestées, pour les lecteurs dyslexiques",

  "power.localOnly":
    "L'ordinateur s'arrête ou redémarre uniquement depuis le réseau local.",
  "power.heading": "Ordinateur",
  "power.reboot": "Redémarrer",
  "power.shutdown": "Éteindre",
  "power.reboot.title":
    "Redémarrer l'ordinateur qui fait tourner Meepearl\u00a0?",
  "power.reboot.text":
    "Cette page ne répond plus, puis revient toute seule en une minute ou deux.",
  "power.shutdown.title":
    "Éteindre l'ordinateur qui fait tourner Meepearl\u00a0?",
  "power.shutdown.text": "Il ne peut pas être rallumé depuis cette page.",
  "power.asking": "Un instant…",
  "power.losing":
    "Une impression est en cours et a besoin de cet ordinateur\u00a0: elle serait perdue.",
  "power.losing.agree": "J'accepte que l'impression soit perdue",
  "power.rebooting": "L'ordinateur redémarre. Cette page revient toute seule.",
  "power.shuttingDown": "L'ordinateur s'éteint.",
  "power.noAnswer":
    "Meepearl n'a pas répondu\u00a0: l'ordinateur est peut-être en train de s'arrêter, ou n'a peut-être pas reçu la demande. Vérifiez avant de le débrancher.",

  "status.idle": "Prête",
  "status.waiting": "En attente",
  "status.robot": "Robot au travail",
  "status.moving": "En mouvement",
  "status.printing": "En cours",
  "status.paused": "En pause",
  "status.completed": "Terminée",
  "status.stopped": "Arrêtée",
  "status.offline": "Hors ligne",
  "status.label": "Imprimante : {status}",

  "dashboard.connecting": "Connexion à l'imprimante…",
  "dashboard.unreachable.title": "Meepearl est injoignable",
  "dashboard.unreachable.text":
    "Vérifiez que l'ordinateur qui fait tourner Meepearl est allumé et relié au réseau. Cette page réessaie toute seule.",
  "dashboard.idle.title": "Prête à imprimer",
  "dashboard.idle.text":
    "Envoyez un fichier depuis votre trancheur\u00a0: il s'affichera ici. Ou choisissez-en un déjà présent.",
  "dashboard.idle.open": "Choisir un fichier",
  "dashboard.offline.title": "L'imprimante ne répond pas",
  "dashboard.lost.title": "Dernière nouvelle à {time}",
  "dashboard.lost.text": "L'impression continue peut-être.",
  "dashboard.lost.paused": "L'impression était en pause.",
  "dashboard.lost.looking":
    "La caméra cherche si quelque chose bouge\u00a0: réponse dans quelques minutes, en gardant cette page ouverte.",
  "dashboard.lost.moving":
    "La caméra voit quelque chose bouger, la dernière fois à {time}\u00a0: l'impression semble continuer.",
  "dashboard.lost.still":
    "La caméra ne voit rien bouger depuis {time}. C'est peut-être une longue couche\u00a0: attendez encore quelques minutes.",
  "dashboard.lost.stopped":
    "La caméra ne voit rien bouger depuis {time}. Si elle montre le plateau, l'impression est sans doute arrêtée.",
  "dashboard.lost.unsure":
    "La caméra ne permet pas de dire si quelque chose bouge encore.",
  "dashboard.lost.why":
    "L'imprimante ne répond plus\u00a0: allez la voir, et vérifiez son câble ou son réseau.",
  "dashboard.offline.text":
    "Vérifiez que l'imprimante est allumée et bien reliée à l'ordinateur qui fait tourner Meepearl, par son câble ou par le réseau.",
  "dashboard.offline.diagnostics": "Voir le diagnostic",

  // Réglages : diagnostic
  "updates.title": "Version de Meepearl",
  "updates.check": "Chercher une nouvelle version",
  "updates.looked": "C'est la version la plus récente.",
  "updates.available": "La version {version} est disponible.",
  "updates.news": "Les nouveautés",
  "updates.install": "Mettre à jour",
  "updates.what":
    "Meepearl redémarre sur la nouvelle version, en quelques minutes. S'il ne démarre pas, la version d'avant est remise. Aucune impression ne peut commencer pendant ce temps.",
  "updates.under_way":
    "La mise à jour est en cours. Laissez l'imprimante allumée.",
  "updates.done": "Meepearl est passé à la version {version}.",
  "updates.undone":
    "La nouvelle version n'a pas démarré\u00a0: la version {version} a été remise.",
  "updates.broken":
    "Aucune des deux versions ne démarre normalement. Réinstallez Meepearl à la main.",
  "updates.interrupted":
    "La mise à jour a été interrompue. Redémarrez l'ordinateur qui fait tourner Meepearl\u00a0: elle reprendra où elle en était.",
  "updates.no_space":
    "Il n'y a pas assez de place sur la carte. Rien n'a été installé.",
  "updates.no_way_back":
    "La version en place n'est pas une version publiée\u00a0: il n'y aurait pas de retour possible. Installez à la main le fichier plus récent.",
  "updates.needs_more":
    "Cette version a besoin d'autres paquets. Installez-la à la main.",
  "updates.not_at_rest":
    "L'imprimante n'était plus au repos. Rien n'a été installé.",
  "updates.not_for_here":
    "Cette version n'existe pas pour ce système. Rien n'a été installé.",
  "updates.failed":
    "La mise à jour s'est arrêtée avant de rien changer. Réessayez.",
  "backup.title": "Sauvegarde des réglages",
  "backup.intro":
    "Tout ce qui est réglé ici, avec l'historique et l'entretien, dans un seul fichier\u00a0: pour le remettre sur une nouvelle carte, ou après une erreur.",
  "backup.localOnly":
    "Les réglages se sauvegardent et se remettent seulement depuis le réseau local.",
  "backup.save": "Sauvegarder les réglages",
  "backup.pick": "Remettre une sauvegarde",
  "backup.leftOut":
    "Absents du fichier\u00a0: les mots de passe, les jetons, les clés, le code à usage unique, l'apparence de la page, les fichiers à imprimer, les vidéos et le jumelage avec HomeKit.",
  "backup.notOne":
    "Ce fichier n'est pas une sauvegarde de Meepearl. Rien n'a été changé.",
  "backup.ask.title": "Remettre cette sauvegarde\u00a0?",
  "backup.ask.text":
    "Elle date du {date}. Ce qu'elle contient remplace les réglages, l'historique et l'entretien actuels. Les vidéos des impressions absentes de son historique sont supprimées.",
  "backup.ask.first":
    "Il n'y a pas de retour en arrière\u00a0: si vous pouvez avoir encore besoin des réglages actuels, sauvegardez-les d'abord.",
  "backup.restore": "Remettre",
  "backup.done": "La sauvegarde a été remise.",
  "backup.again": "À saisir à nouveau, car absent du fichier\u00a0:",
  "backup.again.settings": "Le mot de passe de l'imprimante",
  "backup.again.home_assistant":
    "Le jeton d'accès de Home Assistant, dont le lien est coupé en attendant",
  "backup.again.mqtt":
    "Le mot de passe de MQTT, dont le lien est coupé en attendant",
  "backup.again.robots":
    "La clé d'un robot, qui n'est plus appelé après une impression tant que vous ne l'avez pas choisi à nouveau",
  "backup.again.cameras":
    "Une caméra à régler à nouveau\u00a0: son adresse contenait peut-être un mot de passe",
  "settings.diagnostics": "Diagnostic",
  "diagnostics.intro":
    "Ce que Meepearl sait de l'imprimante et de l'ordinateur qui le fait tourner, pour voir pourquoi l'imprimante ne répond pas ou refuse un fichier. Rien de secret n'y figure\u00a0: ni mot de passe, ni code, ni clé, ni adresse Internet.",
  "diagnostics.loading": "Lecture…",
  "diagnostics.readAt": "Lu à {time}",
  "diagnostics.unread": "Le diagnostic n'a pas pu être lu.",
  "diagnostics.refresh": "Relire",
  "diagnostics.download": "Télécharger le rapport",
  "diagnostics.download.hint":
    "Un fichier texte à joindre à une demande d'aide. Les noms de fichiers n'y figurent pas.",
  "diagnostics.report.title": "Rapport de diagnostic de Meepearl",
  "diagnostics.report.made": "Fait le",
  "diagnostics.notKnown": "Inconnu",
  "diagnostics.none": "Aucun depuis le démarrage de Meepearl.",
  "diagnostics.meepearl": "Meepearl",
  "diagnostics.version": "Version de Meepearl",
  "diagnostics.computer": "Ordinateur",
  "diagnostics.model": "Modèle",
  "diagnostics.system": "Système",
  "diagnostics.kernel": "Noyau",
  "diagnostics.python": "Python",
  "diagnostics.voltage": "Alimentation",
  "diagnostics.voltage.ok": "Pas de sous-tension en ce moment",
  "diagnostics.voltage.low":
    "Sous-tension\u00a0: utilisez une alimentation prévue pour le Raspberry Pi.",
  "diagnostics.voltage.unknown": "Inconnue sur cet ordinateur",
  "diagnostics.printer": "Imprimante",
  "diagnostics.port": "Port série",
  "diagnostics.port.open": "{port} à {baud}\u00a0bauds, ouvert",
  "diagnostics.port.missing":
    "{port}\u00a0: aucun périphérique. Vérifiez le câble.",
  "diagnostics.port.failed": "{port} n'a pas pu être ouvert ({error})",
  "diagnostics.port.notYet": "{port}\u00a0: pas encore ouvert",
  "diagnostics.port.other": "(autre)",
  "diagnostics.port.network": "non utilisé\u00a0: par le réseau, {link}",
  "diagnostics.seen": "Vue pour la dernière fois",
  "diagnostics.ago.secs": "il y a {count}\u00a0s",
  "diagnostics.ago.long": "il y a {time}",
  "diagnostics.firmware": "Micrologiciel de l'imprimante",
  "diagnostics.firmware.notAsked":
    "Non demandé\u00a0: l'imprimante n'a pas été vue ces derniers instants. Ouvrez la page d'accueil, puis revenez aussitôt sur cette page.",
  "diagnostics.room": "Place libre",
  "diagnostics.room.files": "Disque des fichiers",
  "diagnostics.room.spool": "Dossier d'attente des envois",
  "diagnostics.room.value": "{free} libres sur {total}",
  "diagnostics.exchanges": "Derniers échanges avec l'imprimante",
  "diagnostics.exchanges.when": "Quand",
  "diagnostics.exchanges.command": "Commande",
  "diagnostics.exchanges.answer": "Réponse",
  "diagnostics.exchanges.took": "Durée",
  "diagnostics.exchanges.silent": "(rien)",
  "diagnostics.exchanges.sent": "(envoyée\u00a0; pas de réponse attendue)",
  "diagnostics.exchanges.portError": "Erreur du port\u00a0: {error}",
  "diagnostics.ms": "{ms}\u00a0ms",
  "diagnostics.problems": "Derniers problèmes notés par Meepearl",
  "diagnostics.problems.total":
    "{count} en tout depuis le démarrage de Meepearl.",
  "diagnostics.problems.when": "Quand",
  "diagnostics.problems.level": "Niveau",
  "diagnostics.problems.where": "Où",
  "diagnostics.problems.what": "Quoi",
  "diagnostics.problems.error": "Erreur",

  "views.title": "L'impression en images",
  "views.layer": "Couche",
  "views.layer.alt":
    "Couche {layer}, telle que l'écran de l'imprimante l'éclaire",
  "views.layer.caption":
    "Couche {layer}, telle que l'écran de l'imprimante l'éclaire.",
  "views.layer.coming": "L'image de la couche arrive…",
  "views.layer.none": "Les couches de ce fichier ne peuvent pas être montrées.",
  "error.layer_later":
    "Une autre couche vient d'être dessinée. La suivante arrive dans un instant.",
  "error.layer_not_shown":
    "Les couches de ce fichier ne peuvent pas être montrées.",
  "print.progress.unknown": "L'imprimante ne dit pas où elle en est.",
  "print.progress": "Avancement de l'impression",
  "print.elapsed": "En cours depuis {duration} (estimation)",
  "print.file": "Fichier en cours d'impression",
  "print.endsAt": "Fin vers {time}",
  "print.details": "Détails",
  "print.object":
    "L'objet est éclairé jusqu'à la hauteur atteinte, à peu près.",
  "print.left": "Reste {duration}",
  "print.endsAt.observed": "La fin est calculée d'après la cadence observée.",
  "print.endsAt.file": "La fin est calculée d'après l'estimation du trancheur.",
  "print.endsAt.history":
    "La fin est calculée d'après la durée de vos impressions passées.",
  "print.layerAlone": "Couche {layer}",
  "print.layerOf": "Couche {layer} sur {layers}",
  "dashboard.other": "Choisir un autre fichier",
  "received.at": "Reçu à {time}",
  "received.print": "Imprimer",
  "received.details": "Détails",
  "start.title": "Imprimer {file}\u00a0?",
  "start.fits": "Fait pour votre imprimante ({printer})",
  "start.vatHolds": "Demande {resin} de résine\u00a0: une cuve pleine suffit",
  "start.resin": "Demande {resin} de résine",
  "start.endsAt": "Finirait vers {time}",
  "start.check":
    "Le plateau est vide, la cuve remplie et le capot fermé\u00a0?",
  "start.check.after":
    "La dernière impression ({file}) est retirée du plateau, la cuve remplie et le capot fermé\u00a0?",
  "start.reading": "Lecture…",
  "start.printing":
    "Une impression est en cours\u00a0: attendez qu'elle soit finie pour lancer celle-ci.",
  "start.offline":
    "L'imprimante ne répond pas\u00a0: vérifiez qu'elle est allumée.",
  "start.replaces":
    "{file} attend d'être lancé\u00a0: il ne le sera plus si vous imprimez celui-ci.",
  "start.waits":
    "Ce fichier attend déjà d'être lancé\u00a0: l'imprimer maintenant met fin à l'attente.",
  "start.notYet": "Pas encore",
  "start.yes": "Oui, imprimer",
  "finish.choose": "Finir à une heure choisie",
  "finish.at": "Finie vers",
  "finish.starts": "Lancement vers {time}, si l'imprimante est prête.",
  "finish.heats": "Le chauffage s'allume un peu avant s'il fait trop froid.",
  "finish.warms":
    "Le lancement attend s'il ne fait pas assez chaud à ce moment-là.",
  "finish.pauses":
    "L'impression se met en pause dans ses premières couches jusqu'à ce que quelqu'un la reprenne\u00a0: elle ne finira pas à l'heure.",
  "finish.warmthUnknown":
    "Impossible de savoir si le chauffage s'allumerait. Fermez cette fenêtre et réessayez.",
  "finish.noTime": "Choisissez une heure.",
  "finish.leave":
    "D'ici là, laissez l'imprimante allumée, le plateau vide et la cuve remplie.",
  "finish.plan": "Programmer",
  "finish.planned": "Impression programmée",
  "lastPrint.over.completed": "Impression terminée",
  "lastPrint.over.stopped": "Impression arrêtée",
  "lastPrint.over.unknown": "Impression finie, issue inconnue",
  "lastPrint.endedAt": "Finie à {time}",
  "lastPrint.again": "Réimprimer",
  "printAgain.title": "Réimprimer",
  "printAgain.all": "Tout voir",
  "prints.once": "1\u00a0fois",
  "prints.times": "{count}\u00a0fois",
  "prints.last": "Dernière fois le {date}",
  "prints.changedSince":
    "Le fichier a été modifié depuis\u00a0: le résultat peut différer.",
  "dashboard.lastPrint.title": "Dernière impression",
  "lastPrint.completed": "Terminée",
  "lastPrint.stopped": "Arrêtée",
  "lastPrint.unknown": "Issue inconnue",
  "lastPrint.duration": "Durée",
  "lastPrint.layers": "Couches",
  "lastPrint.resin": "Résine",
  "lastPrint.volume": "Volume",
  "lastPrint.weight": "Poids",
  "lastPrint.cost": "Coût",
  "lastPrint.temperature": "Température",
  "lastPrint.temperature.range": "{low} à {high}",
  "history.heading": "Historique des impressions",
  "history.kept": "Les dernières impressions, {count} au plus.",
  "history.loading": "Chargement de l'historique…",
  "history.error.title": "L'historique n'a pas pu être lu",
  "history.error.retry": "Réessayer",
  "history.empty.title": "Aucune impression pour l'instant",
  "history.empty.text":
    "Chaque impression s'ajoute ici toute seule une fois finie.",
  "history.off.title": "Aucun historique n'est gardé",
  "history.off.text":
    "La configuration de Meepearl demande de n'en garder aucun (history_enabled).",
  "history.began": "Lancée le {date}",
  "history.fileGone": "Le fichier n'est plus là.",
  "history.totals": "Totaux",
  "history.prints": "Impressions",
  "history.count.completed": "Terminées\u00a0: {count}",
  "history.count.stopped": "Arrêtées\u00a0: {count}",
  "history.count.unknown": "Issue inconnue\u00a0: {count}",
  "history.unknownResin.one":
    "La résine d'une impression n'est pas connue\u00a0: elle n'est pas comptée.",
  "history.unknownResin.many":
    "La résine de {count} impressions n'est pas connue\u00a0: elle n'est pas comptée.",
  "print.pause": "Pause",
  "print.resume": "Reprendre",
  "print.cancel": "Arrêter",
  "print.pausing": "Mise en pause…",
  "print.resuming": "Reprise…",
  "print.cancelling": "Arrêt…",
  "print.cancel.title": "Arrêter cette impression ?",
  "print.cancel.text":
    "{file} est imprimé à {progress}. Une impression arrêtée ne peut pas être reprise\u00a0: il faut la relancer depuis la première couche.",
  "print.cancel.textNoFile":
    "Cette impression est faite à {progress}. Une impression arrêtée ne peut pas être reprise\u00a0: il faut la relancer depuis la première couche.",
  "print.cancel.textNoProgress":
    "Une impression arrêtée ne peut pas être reprise\u00a0: il faut la relancer depuis la première couche.",
  "print.cancel.keep": "Continuer l'impression",
  "print.cancel.confirm": "Arrêter l'impression",
  "print.paused": "Impression en pause",
  "print.resumed": "Impression reprise",
  "print.cancelled": "Impression arrêtée",
  "print.started": "Impression lancée",

  "files.heading": "Fichiers",
  "files.show": "Afficher",
  "files.show.all": "Tous",
  "files.show.recent": "Récents",
  "files.show.frequent": "Fréquents",
  "files.search": "Chercher un nom",
  "files.none.recent":
    "Aucun des fichiers présents n'a encore été imprimé. Chacun s'ajoute tout seul une fois son impression terminée.",
  "files.none.frequent":
    "Aucun fichier n'a encore été imprimé plus d'une fois.",
  "files.found": "Noms trouvés\u00a0: {count}",
  "files.noneFound": "Aucun nom ne contient cela ici.",
  "files.folder": "Dossier : {path}",
  "upkeep.title": "Entretien",
  "upkeep.intro":
    "Meepearl compte l'usage des pièces qui s'usent. Indiquez après combien vous voulez un rappel\u00a0: il invite à aller regarder, et n'empêche jamais de lancer une impression.",
  "upkeep.notFollowed":
    "Rien n'est compté\u00a0: Meepearl est réglé pour ne pas garder l'historique des impressions.",
  "upkeep.film": "Film de la cuve",
  "upkeep.screen": "Écran",
  "upkeep.filter": "Ventilation et filtre à charbon",
  "upkeep.film.used": "{amount} couches",
  "upkeep.film.hours": "en {hours} d'impression",
  "upkeep.screen.used": "Allumé pendant {amount}",
  "upkeep.filter.used": "La ventilation a tourné {amount}",
  "upkeep.filter.total": "{amount} en tout.",
  "upkeep.since": "depuis le {date}.",
  "upkeep.since.changed": "depuis le changement du {date}.",
  "upkeep.remindAt": "Rappel à {limit}.",
  "upkeep.before.unknown": "Ce qui a été fait avant n'est pas connu.",
  "upkeep.whilePrinting":
    "C'est la ventilation de l'imprimante\u00a0: elle est comptée en marche pendant les impressions.",
  "upkeep.screen.unknown":
    "Non comptées\u00a0: {count} couches dont le temps d'exposition n'est pas connu.",
  "upkeep.filter.unknown":
    "Non comptées\u00a0: {amount} dont Home Assistant ne se souvient pas.",
  "upkeep.filter.countedTo":
    "Compté jusqu'au {date}\u00a0: la suite sera ajoutée quand Home Assistant la donnera.",
  "upkeep.film.due":
    "Le film de la cuve a atteint le nombre de couches que vous avez indiqué\u00a0: cherchez des rayures, un voile ou des creux.",
  "upkeep.screen.due":
    "L'écran a été allumé aussi longtemps que vous l'avez indiqué\u00a0: cherchez des zones pâles ou éteintes sur son image.",
  "upkeep.filter.due":
    "Le filtre à charbon a servi aussi longtemps que vous l'avez indiqué\u00a0: pensez à le changer.",
  "upkeep.film.during":
    "Pendant cette impression, le film de la cuve atteindra les {limit} couches que vous avez indiquées\u00a0: regardez-le d'abord.",
  "upkeep.film.limit": "Me le rappeler après, en couches",
  "upkeep.screen.limit": "Me le rappeler après, en heures d'allumage",
  "upkeep.filter.limit": "Me rappeler de changer le filtre après, en heures",
  "upkeep.film.limit.hint":
    "Laissé vide, il n'y a pas de rappel. Pour ses propres films, Anycubic indique environ 10\u00a0000 couches (FEP) ou 30\u00a0000 (nFEP, ACF)\u00a0: le fabricant du vôtre peut dire autre chose.",
  "upkeep.screen.limit.hint":
    "Laissé vide, il n'y a pas de rappel. Voyez ce que le fabricant de l'imprimante dit de son écran.",
  "upkeep.filter.limit.hint":
    "Laissé vide, il n'y a pas de filtre à suivre. Voyez ce que dit le fabricant du filtre.",
  "upkeep.limit.wrong":
    "Tapez un nombre entier de 6 chiffres au plus, ou laissez vide.",
  "upkeep.save": "Enregistrer",
  "upkeep.saved": "Enregistré.",
  "upkeep.changed": "C'est noté\u00a0: changé le {date}.",
  "upkeep.good": "Encore bon",
  "upkeep.good.noted":
    "C'est noté\u00a0: le rappel reviendra un peu plus tard.",
  "upkeep.isChanged": "Je l'ai changé",
  "upkeep.reminder.set": "Ajouter un rappel",
  "upkeep.reminder.edit": "Modifier le rappel",
  "upkeep.isDue": "(à regarder)",
  "upkeep.undo": "Revenir en arrière",
  "upkeep.undone": "Annulé\u00a0: le compte reprend où il en était.",
  "upkeep.open": "Voir l'entretien",
  "homeAssistant.builtIn.heater":
    "Cette imprimante a son propre chauffage et s'en occupe\u00a0: il n'y a rien à régler ici.",
  "homeAssistant.builtIn.fan":
    "Cette imprimante a sa propre ventilation et s'en occupe\u00a0: il n'y a rien à régler ici.",
  "homeAssistant.builtIn.light":
    "Cette imprimante a sa propre lumière et s'en occupe\u00a0: il n'y a rien à régler ici.",
  "profile.form.builtIn": "Ce que l'imprimante possède déjà",
  "profile.form.builtIn.heater": "Un chauffage",
  "profile.form.builtIn.fan": "Une ventilation",
  "profile.form.builtIn.light": "Une lumière",
  "resins.title": "Résines",
  "resins.intro":
    "Facultatif. Dites une seule fois quelle résine est dans la cuve\u00a0: chaque impression garde son nom, jusqu'à ce que vous en changiez.",
  "resins.testPieces": "Une nouvelle résine\u00a0? Imprimez une pièce de test.",
  "resins.inVat": "Résine dans la cuve",
  "resins.notSaid": "Non précisée",
  "resins.last": "Dernière impression avec {name}.",
  "resins.name": "Nom de la résine",
  "resins.colour": "Couleur",
  "resins.add": "Ajouter",
  "resins.remove": "Retirer",
  "resins.remove.named": "Retirer {name}",
  "files.free": "{size} libres",
  "move.open": "Renommer ou déplacer",
  "move.openFolder": "Renommer ou déplacer ce dossier",
  "move.title.file": "Renommer ou déplacer ce fichier",
  "move.title.folder": "Renommer ou déplacer ce dossier",
  "move.text":
    "Les impressions passées restent dans l'historique, sous le nouveau nom.",
  "move.name": "Nom",
  "move.folder": "Dossier",
  "move.folder.top": "Dossier de départ",
  "move.do": "Enregistrer",
  "move.doing": "Enregistrement…",
  "move.done": "Enregistré sous {path}",
  "move.anyway": "Enregistrer quand même",
  "files.newFolder": "Nouveau dossier",
  "files.upload": "Envoyer un fichier",
  "files.uploading": "Envoi de {file} : {percent}",
  "files.finishing": "Fin de l'envoi de {file}…",
  "files.uploadProgress": "Avancement de l'envoi",
  "files.uploadRegion": "Fichier en cours d'envoi",
  "files.uploaded": "{file} envoyé",
  "files.uploadCancel": "Annuler l'envoi",
  "files.uploadCancelled": "Envoi annulé",
  "files.waiting.one": "1 autre fichier en attente",
  "files.waiting.many": "{count} autres fichiers en attente",
  "files.waitingFollow.one":
    "Il sera envoyé ensuite, quelle que soit votre réponse.",
  "files.waitingFollow.many":
    "Ils seront envoyés ensuite, quelle que soit votre réponse.",
  "files.dropHere": "Déposez des fichiers ici pour les envoyer",
  "files.sort": "Trier par",
  "files.sort.modified-desc": "Plus récents d'abord",
  "files.sort.modified-asc": "Plus anciens d'abord",
  "files.sort.name-asc": "Nom, de A à Z",
  "files.sort.name-desc": "Nom, de Z à A",
  "files.sort.size-desc": "Plus gros d'abord",
  "files.sort.size-asc": "Plus petits d'abord",
  "files.showHidden": "Afficher les fichiers cachés",
  "files.onlyHidden":
    "Il n'y a ici que des fichiers cachés. Affichez-les pour les voir.",
  "files.loading": "Chargement des fichiers…",
  "files.error.title": "Impossible d'afficher les fichiers",
  "files.error.retry": "Réessayer",
  "files.empty": "Ce dossier est vide.",
  "files.up": "Remonter au dossier parent",
  "files.openFolder": "Ouvrir le dossier {name}",
  "files.notPrintable": "Non imprimable",
  "files.printTime": "Durée d'impression : {time}",
  "files.newFolder.in": "Créer un dossier dans {path}.",
  "files.newFolder.name": "Nom du dossier",
  "files.newFolder.create": "Créer",
  "files.newFolder.creating": "Création…",
  "files.newFolder.created": "Dossier créé",

  // Faire de la place : des fichiers déjà imprimés, retirés sur demande
  "tidy.open": "Faire de la place",
  "tidy.short": "Il reste peu de place sur le disque.",
  "tidy.title": "Faire de la place sur le disque",
  "tidy.text":
    "Ces fichiers ont été imprimés jusqu'au bout, celui imprimé il y a le plus longtemps d'abord. Un fichier supprimé ne peut pas être récupéré\u00a0: seules ses impressions restent dans l'historique.",
  "tidy.files": "Fichiers déjà imprimés",
  "tidy.none":
    "Meepearl ne connaît ici aucun fichier imprimé jusqu'au bout. Vous pouvez en supprimer d'autres à la main\u00a0: ouvrez-les depuis la liste, puis leur menu.",
  "tidy.frees": "Cela libère {size}\u00a0: il y aurait alors {free} de libres.",
  "tidy.remove": "Supprimer des fichiers",
  "tidy.remove.one": "Supprimer 1 fichier",
  "tidy.remove.many": "Supprimer {count} fichiers",
  "tidy.removing": "Suppression\u00a0: {number} sur {count}…",
  "tidy.stop": "Interrompre",
  "tidy.removed.none": "Aucun fichier n'a été supprimé.",
  "tidy.removed.one": "1 fichier supprimé\u00a0: {size} de libérés.",
  "tidy.removed.many": "{count} fichiers supprimés\u00a0: {size} de libérés.",
  "tidy.failed": "N'ont pas pu être supprimés",
  "tidy.failed.which": "N'ont pas pu être supprimés\u00a0: {files}",
  "tidy.printerOff":
    "Votre réponse vaut pour tous les fichiers qui restent à supprimer.",

  // Calibration : des objets à imprimer. Le même mot en anglais et en français.
  "testPieces.open": "Calibration",
  "testPieces.heading": "Calibration",
  "testPieces.back": "Fichiers",
  "testPieces.intro":
    "Des objets à imprimer avec une résine que vous n'avez jamais utilisée, ou quand des impressions échouent\u00a0: ils montrent si l'exposition est bonne.",
  "testPieces.rook": "La tour Meepearl",
  "testPieces.rook.what":
    "Une pièce d'échecs ajourée, avec des parties fines et un escalier à l'intérieur. Elle montre d'un coup d'œil ce que l'imprimante et la résine savent faire ensemble.",
  "testPieces.rook.get": "Télécharger le fichier 3D",
  "testPieces.sliced.add": "Ajouter à mes fichiers",
  "testPieces.sliced.what":
    "Déjà tranchée pour l'imprimante {printer}, pour une résine standard\u00a0: {exposure}\u00a0s par couche, {bottom}\u00a0s pour les premières. Nous ne l'avons pas encore imprimée. Une autre résine peut demander d'autres temps\u00a0: tranchez le fichier 3D avec ceux-là.",
  "testPieces.sliced.failed": "Le fichier n'a pas pu être récupéré. Réessayez.",
  "testPieces.sliced.all": "Déjà tranchée, par imprimante",
  "testPieces.sliced.all.what":
    "Pour une résine standard, avec les temps publiés pour chaque imprimante. Un fichier ne convient qu'à son imprimante. Nous ne les avons pas encore imprimés.",
  "testPieces.slice": "Pour votre propre résine",
  "testPieces.rook.by":
    "Faite à partir de la tour de Brad Hill pour son imprimante LittleRP (2014), puis pour le magazine Make: (2015)\u00a0: notre nom à la place des leurs, et une perle en haut.",
  "testPieces.rook.first": "La tour de LittleRP",
  "testPieces.rook.makes": "Celle de Make:",
  "testPieces.rook.licence": "Licence CC BY-SA",
  "testPieces.step.get": "Téléchargez le fichier 3D.",
  "testPieces.step.slice":
    "Tranchez-le avec votre trancheur, avec les réglages de votre imprimante et de cette résine.",
  "testPieces.step.send":
    "Envoyez le fichier tranché à Meepearl, puis imprimez-le comme n'importe quel autre.",
  "testPieces.others": "Pour régler l'exposition",
  "testPieces.others.what":
    "D'autres pièces, de la plus rapide à la plus complète. Chacune se télécharge sur le site de son auteur, qui explique comment la lire.",
  "testPieces.checks.matrix":
    "L'exposition, à l'œil\u00a0: des motifs qui se bouchent ou qui manquent. Rapide à imprimer.",
  "testPieces.checks.xpFinder":
    "L'exposition, à l'œil, avec plusieurs durées essayées en une impression sur certaines imprimantes.",
  "testPieces.checks.cones":
    "L'exposition des supports fins\u00a0: certains cônes doivent tenir, d'autres échouer.",
  "testPieces.checks.boxes":
    "La solidité et les cotes\u00a0: des pièces qui s'emboîtent, à mesurer au pied à coulisse.",
  "testPieces.checks.siraya":
    "Les détails fins d'abord, puis la solidité, avec des parties à mesurer.",
  "testPieces.checks.town":
    "Beaucoup de petits détails et de tiges\u00a0: solidité et précision ensemble.",
  "testPieces.checks.starship":
    "Solidité et précision ensemble, sur un seul objet.",
  "testPieces.method": "Comment s'y prendre, par J3D-Tech",
  "file.details.printable": "Détails d'un fichier imprimable",
  "file.details.other": "Détails d'un fichier",
  "file.preview": "Aperçu de l'impression",
  "file.layers": "Couches",
  "file.time": "Durée d'impression",
  "file.time.corrected":
    "D'après la durée de vos impressions passées. Le trancheur annonce {duration}.",
  "file.height": "Hauteur",
  "file.delete": "Supprimer",
  "file.deleting": "Suppression…",
  "file.endsAt": "Finirait vers",
  "file.resin": "Résine nécessaire",
  "file.cost": "Coût de la résine",
  "file.misfit": "Ce fichier semble prévu pour une autre imprimante",
  "file.misfit.for":
    "Ce fichier semble prévu pour une autre imprimante\u00a0: il a été tranché pour {printer}",
  "file.misfit.resolution":
    "Il est fait pour un écran de {file} pixels\u00a0; celui de cette imprimante en a {printer}, d'après ce qui a été imprimé ou réglé ici. Si c'est exact, tranchez à nouveau le modèle en choisissant cette imprimante dans le trancheur.",
  "file.misfit.size":
    "Il est fait pour un écran de {file}\u00a0; celui de cette imprimante mesure {printer}, d'après ce qui a été imprimé ou réglé ici. Si c'est exact, tranchez à nouveau le modèle en choisissant cette imprimante dans le trancheur.",
  "file.tooTall": "Cette impression est trop haute pour l'imprimante",
  "file.tooTall.text":
    "Elle fait {file}\u00a0mm de haut\u00a0; cette imprimante va jusqu'à {printer}\u00a0mm, d'après ce qui est réglé ici.",
  "file.damaged": "Ce fichier semble abîmé",
  "file.damaged.at": "Ce fichier semble abîmé, à la couche {layer}",
  "file.damaged.text":
    "Une partie manque ou ne peut pas être lue. Envoyez-le à nouveau, ou tranchez à nouveau le modèle.",
  "file.emptyLayer": "Ce fichier a une couche vide",
  "file.emptyLayer.at": "La couche {layer} de ce fichier est vide",
  "file.emptyLayer.text":
    "Il n'y a rien dessus, alors que l'impression continue plus haut\u00a0: la suite risque de ne pas tenir. Regardez-la dans le trancheur.",
  "file.notGoneThrough":
    "Pas encore vérifié. Meepearl cherche les fichiers abîmés quand rien ne s'imprime.",
  "file.vat":
    "Cette impression demande plus de résine que la cuve n'en contient ({volume} ml)\u00a0: il faudra en rajouter en cours de route.",
  "file.print": "Imprimer",
  "file.print.anyway": "Imprimer quand même",
  "file.starting": "Lancement…",
  "warmth.title": "Il fait {degrees}",
  "warmth.unknown": "Température inconnue",
  "warmth.too_cold":
    "C'est moins que les {from}\u00a0°C que vous avez choisis pour imprimer.",
  "warmth.too_hot":
    "C'est plus que les {to}\u00a0°C que vous avez choisis pour imprimer.",
  "warmth.temperature_unknown":
    "Le capteur ne dit pas quelle température il fait.",
  "warmth.heats":
    "Meepearl peut allumer le chauffage, puis lancer l'impression tout seul une fois la bonne température tenue.",
  "warmth.waits":
    "Meepearl peut lancer l'impression tout seul une fois la bonne température tenue.",
  "warmth.now": "Imprimer maintenant",
  "warmth.heat": "Chauffer puis imprimer",
  "warmth.wait": "Attendre puis imprimer",
  "warmth.waiting.stir":
    "À la bonne température, la résine sera remuée, puis l'impression lancée",
  "warmth.waiting": "L'impression sera lancée à la bonne température",
  "link.kind": "Liaison avec l'imprimante",
  "link.serial": "Par câble, sur son port série",
  "link.sdcp": "Par le réseau, en SDCP v3",
  "link.odyssey": "Par le réseau, avec Odyssey",
  "link.prusa_sl1": "Par le réseau, une Prusa SL1 ou SL1S",
  "link.sdcp_first": "Seulement suivie, le premier SDCP (Saturn 3 Ultra)",
  "link.halot": "Seulement suivie, une Creality Halot",
  "link.anycubic": "Seulement suivie, une Anycubic avec Wi-Fi",
  "robots.title": "Robots",
  "robots.intro":
    "Meepearl peut demander quelque chose à l'un de vos robots devant l'imprimante, comme ouvrir le capot ou retirer le plateau, puis attendre qu'il dise que c'est fait. Pendant ce temps, aucune impression ne démarre et le plateau ne bouge pas.",
  "robots.localOnly": "Les robots se règlent depuis le réseau local seulement.",
  "robots.add": "Ajouter un robot",
  "robots.change": "Modifier",
  "robots.change.which": "Modifier {name}",
  "robots.remove": "Retirer",
  "robots.remove.which": "Retirer {name}",
  "robots.save": "Enregistrer",
  "robots.cancel": "Annuler",
  "robots.name": "Ce qu'il fait",
  "robots.name.hint": "Les mots de son bouton, par exemple Ouvrir le capot",
  "robots.target": "Script ou adresse",
  "robots.target.hint":
    "Un script de Home Assistant, par exemple script.open_lid, ou une adresse du réseau local, par exemple http://192.168.1.30/lid",
  "robots.target.notLinked":
    "Home Assistant n'est pas encore relié : commencez par là, plus haut.",
  "robots.key": "Clé (facultative)",
  "robots.key.hint": "Ce qu'il demande avant d'obéir",
  "robots.key.kept": "Une clé est gardée. Laissez vide pour la garder",
  "robots.key.again": "À taper de nouveau : elle allait avec l'autre adresse",
  "robots.minutes": "C'est fait en",
  "robots.after": "Le lui demander automatiquement",
  "robots.after.never": "Jamais : seulement quand on appuie sur son bouton",
  "robots.after.count": "Après une impression terminée : {time}",
  "robots.after.hint":
    "Laissez à la résine le temps de s'égoutter. Personne n'est là pour regarder : ne le choisissez que pour un robot qui ne peut blesser personne.",
  "robots.notFollowed":
    "Les impressions ne sont pas suivies\u00a0: rien ne sera demandé automatiquement.",
  "robots.ask.text":
    "Tant que ce n'est pas fait, aucune impression ne démarre et le plateau ne bouge pas. Meepearl ne peut pas arrêter un robot : gardez son propre interrupteur à portée de main.",
  "robots.ask.question":
    "La voie est-elle libre pour lui, sans aucune main à proximité\u00a0?",
  "robots.ask.yes": "Oui, demander",
  "robots.now": "Au travail : {name}",
  "robots.meanwhile":
    "Aucune impression ne peut démarrer avant qu'il dise que c'est fait.",
  "robots.stuck": "Allez voir : {name}",
  "robots.notAsked": "Pas fait : {name}",
  "robots.untilSeen":
    "Aucune impression ne peut démarrer tant que vous n'êtes pas allé voir.",
  "robots.seen": "J'ai vérifié",
  "robots.why.unreachable":
    "Rien ne répond à son adresse. Rien ne lui a été demandé.",
  "robots.why.refused": "Il n'accepte pas la clé qui lui est donnée.",
  "robots.why.certificate":
    "Cet ordinateur ne reconnaît pas son certificat. Rien ne lui a été demandé.",
  "robots.why.not_secured":
    "Son adresse n'est pas sur le réseau local, et n'a pas de HTTPS. Rien ne lui a été demandé.",
  "robots.why.no_home_assistant":
    "Home Assistant n'est pas relié. Rien ne lui a été demandé.",
  "robots.why.home_assistant_failed":
    "Home Assistant ne répond pas comme il devrait. Rien n'a été demandé au robot.",
  "robots.why.unknown_target":
    "Home Assistant n'a pas de script de ce nom, ou ne peut pas le lancer.",
  "robots.why.token_refused":
    "Home Assistant n'accepte pas le jeton qui lui est donné.",
  "robots.why.at_work_already":
    "Son script tournait déjà. Rien ne lui a été demandé.",
  "robots.why.robot_not_ready":
    "L'imprimante n'a pas dit qu'elle était au repos. Rien n'a été demandé au robot.",
  "robots.why.already_waiting":
    "Une impression attendait de démarrer. Rien n'a été demandé au robot.",
  "robots.why.plate_moving":
    "Le plateau bougeait. Rien n'a été demandé au robot.",
  "robots.why.late": "Il n'a pas dit à temps que c'était fait.",
  "robots.why.no_answer": "Il ne répond plus.",
  "robots.why.not_understood":
    "Sa réponse n'est pas comprise. Le guide dit ce qu'elle doit être.",
  "robots.why.failed": "Il dit qu'il n'a pas réussi, ou n'en dit pas plus.",

  "plate.stir": "Remuer la résine",
  "plate.stir.text":
    "Le plateau monte et descend dans la cuve, vibre en bas, puis s'approche très lentement du film pour déplacer ce qui s'y est déposé. À refaire si besoin.",
  "plate.stir.text.high":
    "Le plateau monte et descend dans la cuve, et vibre en bas, à 3\u00a0mm du film\u00a0: il ne déplace pas ce qui s'y est déposé.",
  "plate.stir.warning":
    "Le plateau descend d'abord une fois jusqu'au film, pour savoir où il est. Restez près de l'imprimante, son interrupteur à portée de main. Il n'atteint pas ce qui s'est déposé dans les coins\u00a0: remuez-les à la main, avec une spatule en plastique.",
  "plate.stir.question":
    "Le plateau est-il vide, et la cuve remplie sous son repère, sans rien de dur dedans\u00a0?",
  "plate.stir.yes": "Oui, remuer",
  "plate.stir.now": "La résine est remuée",
  "plate.stir.ended": "La résine n'a pas été remuée jusqu'au bout",
  "plate.depth": "Jusqu'où descendre",
  "plate.depth.near": "Sans toucher le film pendant le brassage",
  "plate.depth.film": "Jusqu'au film, à vos risques",
  "plate.film.warning":
    "Le plateau appuie jusqu'à trois fois sur le film, lentement, puis reste au-dessus. Un débris dur dans la cuve, même petit, peut percer le film et casser l'écran.",
  "plate.film.checked":
    "J'ai filtré la résine et passé une spatule en plastique sur le film\u00a0: il ne reste rien de dur",
  "plate.then":
    "{file} est imprimé ensuite. Si vous arrêtez le plateau, il ne l'est pas.",
  "plate.drip": "Faire égoutter",
  "plate.drip.text":
    "Le plateau vibre là où il est, quelques secondes à la fois, pour aider la résine à s'égoutter. D'après le calcul, c'est l'attente qui fait le plus, puis la chaleur.",
  "plate.drip.warning":
    "Ce qui tient mal peut se décrocher et tomber dans la cuve. Restez près de l'imprimante les premières fois, son interrupteur à portée de main.",
  "plate.drip.question":
    "La pièce tient-elle bien, et la cuve est-elle toujours dessous\u00a0?",
  "plate.drip.yes": "Oui, vibrer",
  "plate.drip.now": "Le plateau vibre pour égoutter la pièce",
  "plate.drip.ended": "Le plateau n'a pas vibré jusqu'au bout",
  "plate.minutes": "Pendant",
  "plate.minute": "1 minute",
  "plate.count": "{count} minutes",
  "plate.heat": "Chauffer pendant ce temps. Le chauffage est coupé à la fin.",
  "plate.heated": "Le chauffage est allumé pendant ce temps.",
  "plate.cold":
    "Le chauffage n'a pas pu être allumé : la pièce s'égoutte sans lui.",
  "plate.hide": "Ne plus me le dire",
  "plate.first":
    "Le plateau cherche d'abord le fond de la cuve. Aucune impression ne peut être lancée pendant ce temps.",
  "plate.onePerSecond": "Environ 1 vibration par seconde.",
  "plate.perSecond": "Environ {count} vibrations par seconde.",
  "plate.until": "Jusqu'à {time}. Aucune impression ne peut être lancée avant.",
  "plate.stops": "Le plateau remonte, puis s'arrête.",
  "plate.stop": "Arrêter le plateau",
  "plate.why.printing": "Une impression a commencé sur l'imprimante.",
  "plate.why.printer_silent":
    "L'imprimante ne disait plus où était son plateau.",
  "plate.why.not_followed":
    "Le plateau n'était pas là où il était envoyé. Allez vérifier que rien ne le retient.",
  "plate.why.too_low":
    "Le plateau est trop près de la cuve\u00a0: les vibrations sont pour un plateau relevé, comme après une impression.",
  "plate.why.too_quick":
    "Rien ne montre que l'imprimante va aussi lentement que demandé, ce qu'il faut près du film. Le guide dit comment faire remuer la résine de plus haut.",
  "plate.why.moves_already":
    "Le plateau bougeait déjà. Réessayez quand il sera immobile.",
  "plate.why.refused": "L'imprimante n'a pas accepté l'ordre.",
  "plate.why.failed": "Quelque chose s'est mal passé. Le journal dit quoi.",
  "watched.text":
    "Cette imprimante est seulement suivie\u00a0: Meepearl montre ce qu'elle fait, et ne lui envoie rien. Servez-vous de son écran, ou du logiciel fourni avec elle.",
  "link.password": "Mot de passe de l'imprimante",
  "link.password.hint":
    "Celui que son écran montre avec ses réglages de réseau. Laissez vide si l'imprimante n'en demande pas.",
  "link.password.halot":
    "Celui choisi sur son écran. Cette imprimante le fait envoyer sous une forme que toute personne sur votre réseau peut défaire\u00a0: prenez-en un qui ne serve nulle part ailleurs.",
  "link.password.kept":
    "Un mot de passe est gardé. Laissez vide pour le conserver.",
  "link.address": "Adresse de l'imprimante",
  "link.address.hint":
    "Son adresse IP, telle que son écran l'affiche. Meepearl n'a pas encore été essayé par le réseau sur une vraie imprimante\u00a0: restez à côté pour la première impression.",
  "link.save": "Enregistrer et essayer",
  "link.answers": "Enregistré. L'imprimante répond.",
  "link.silent":
    "Enregistré, mais l'imprimante ne répond pas. Vérifiez son adresse, et son mot de passe si elle en a un.",
  "sending.title": "Envoi du fichier à l'imprimante",
  "sending.then":
    "{percent}\u00a0% envoyés. L'impression commence quand le fichier est entièrement arrivé.",
  "waiting.why.not_sent": "L'imprimante n'a pas pris le fichier en entier.",
  "waiting.title": "En attente de la bonne température",
  "waiting.stir": "La résine est d'abord remuée, puis l'impression part.",
  "waiting.planned": "Impression programmée",
  "waiting.startsAt": "Lancement vers {time}, si l'imprimante est prête.",
  "waiting.startsAt.heat":
    "Le chauffage s'allume un peu avant s'il fait trop froid, et il devra faire assez chaud.",
  "waiting.startsAt.warm": "Il devra aussi faire assez chaud.",
  "waiting.temperature": "Il fait {degrees}, pour {from} à {to}\u00a0°C.",
  "waiting.stirsAt":
    "La résine est remuée vers {time}, si l'imprimante est prête.",
  "waiting.until.stir":
    "L'impression est abandonnée à {time} si le brassage n'a pas commencé d'ici là.",
  "waiting.steady.stir":
    "Le brassage commence dans {duration} si cela se maintient.",
  "waiting.until":
    "L'impression est abandonnée à {time} si elle n'a pas commencé d'ici là.",
  "waiting.steady":
    "L'impression est lancée dans {duration} si cela se maintient.",
  "waiting.cancel": "Abandonner",
  "waiting.read": "Compris",
  "waiting.notStarted": "Impression non lancée\u00a0: {file}",
  "waiting.unsure": "Impression peut-être lancée\u00a0: {file}",
  "waiting.heaterLeft":
    "Le chauffage n'a pas pu être éteint\u00a0: allez le voir.",
  "waiting.why.too_hot": "Il a fait trop chaud.",
  "waiting.why.too_long":
    "La bonne température n'a pas été atteinte à temps, ou n'a pas tenu assez longtemps.",
  "waiting.why.temperature_unknown":
    "Le capteur ne donnait plus la température.",
  "waiting.why.printer_silent": "L'imprimante ne se disait plus prête.",
  "waiting.why.printing": "Une autre impression était en cours.",
  "waiting.why.file_changed":
    "Le fichier a été remplacé, déplacé ou supprimé entre-temps.",
  "waiting.why.settings_changed": "Les réglages ont été changés entre-temps.",
  "waiting.why.heater_off": "Le chauffage a été éteint entre-temps.",
  "waiting.why.heater_silent": "Le chauffage ne disait plus s'il était allumé.",
  "waiting.why.restarted": "Meepearl s'est arrêté entre-temps.",
  "waiting.why.not_stirred": "La résine n'a pas été remuée jusqu'au bout.",
  "waiting.why.failed": "Quelque chose s'est mal passé. Le journal dit quoi.",
  "waiting.why.unsure":
    "L'imprimante a reçu l'ordre d'imprimer, et sa réponse s'est perdue. Allez la voir.",
  "file.delete.title": "Supprimer ce fichier ?",
  "file.delete.text": "{file} sera supprimé définitivement.",
  "file.delete.confirm": "Supprimer le fichier",
  "file.deleted": "{file} supprimé",

  "printerOff.title": "L'imprimante ne répond pas",
  "printerOff.text":
    "Ne continuez que si l'imprimante est éteinte. Si elle est en train d'imprimer ce fichier, l'impression sera perdue.",
  "printerOff.file": "Fichier\u202f: {name}",
  "printerOff.replace": "Remplacer quand même",
  "printerOff.delete": "Supprimer quand même",

  "common.more": "Autres actions",
  "common.cancel": "Annuler",
  "common.close": "Fermer",
  "toasts.region": "Messages",

  "notFound.heading": "Page introuvable",
  "notFound.text": "Il n'y a rien à cette adresse.",
  "notFound.home": "Retour à la page d'accueil",

  "error.network":
    "Meepearl est injoignable. Vérifiez que l'ordinateur qui le fait tourner est allumé et relié au réseau.",
  "error.unknown": "Une erreur s'est produite (erreur {status}).",
  "error.wrong_password": "Ce n'est pas le mot de passe.",
  "error.too_many_attempts":
    "Trop de tentatives échouées. Réessayez dans {seconds}\u00a0s.",
  "error.code_not_set":
    "Depuis Internet, la connexion demande un code à usage unique en plus du mot de passe, et aucun n'est configuré. Configurez-le depuis le réseau local, dans les réglages de Meepearl.",
  "error.wrong_code":
    "Ce n'est pas le code du moment. Vérifiez que le téléphone a bien enregistré la clé et que son horloge est à l'heure.",
  "error.sign_in_closed":
    "Trop de tentatives de connexion ont échoué depuis Internet. La connexion depuis Internet est fermée pendant {minutes}\u00a0min\u202f; elle reste possible depuis le réseau local.",
  "error.password_too_common":
    "Ce mot de passe fait partie des premiers que n'importe qui essaierait. Choisissez-en un autre.",
  "error.state_unavailable":
    "Meepearl ne peut pas utiliser le dossier où il garde son mot de passe, ou le mot de passe qui s'y trouve\u00a0: sa page reste fermée.",
  "error.password_too_short": "Un mot de passe compte au moins 14 caractères.",
  "error.password_too_long": "Un mot de passe compte au plus 1024 caractères.",
  "error.password_missing": "Aucun mot de passe n'a été donné.",
  "error.password_already_set":
    "Un mot de passe a déjà été choisi. Connectez-vous avec celui-ci.",
  "error.password_not_set": "Aucun mot de passe n'a encore été choisi.",
  "error.https_required":
    "La page de Meepearl est servie en HTTPS et ne répond plus en clair. Ouvrez-la à son adresse en https://.",
  "error.local_network_only":
    "Cela se fait uniquement depuis le réseau local, pas depuis Internet.",
  "error.state_not_written":
    "Meepearl n'a pas pu l'enregistrer\u202f: le dossier où il garde son mot de passe et ses réglages ne peut pas être écrit. Le disque est peut-être plein ou en lecture seule. Rien n'a été modifié.",
  "error.login_required": "Connectez-vous d'abord.",
  "error.setting_not_valid": "Ce réglage n'a pas été pris en compte.",
  "error.profile_not_valid":
    "Ce fichier n'est pas un profil d'imprimante lisible par Meepearl. Rien n'a été changé.",
  "error.profile_exists":
    "Rien n'a été changé\u00a0: il y a déjà un modèle de cette marque et de ce nom. Modifiez-le, ou donnez un autre nom à celui-ci.",
  "error.profiles_full":
    "Rien n'a été changé\u00a0: trop de modèles sont déjà ajoutés. Retirez-en un d'abord.",
  "error.profile_not_found":
    "Ce modèle n'est plus parmi ceux qui ont été ajoutés.",
  "error.profile_not_chosen":
    "Aucun modèle n'est choisi\u00a0: il n'y a pas de profil à exporter.",
  "error.camera_not_valid":
    "Rien n'a été changé. Vérifiez le nom et l'adresse de la caméra\u00a0; l'adresse n'accepte pas de nom ni de mot de passe avant l'hôte.",
  "error.no_picture": "Il n'y a pas d'image de cette caméra pour le moment.",
  "error.timelapse_not_valid":
    "Le timelapse n'a pas été changé. Vérifiez la caméra et la durée.",
  "error.growth_not_valid":
    "La caméra qui surveille les impressions n'a pas été changée. Choisissez-en une de la liste.",
  "error.no_timelapse": "Il n'y a plus de vidéo de cette impression.",
  "error.equipment_not_set_up":
    "Cet équipement n'est pas configuré dans les réglages de Meepearl.",
  "error.equipment_not_valid": "Dites s'il faut allumer ou éteindre.",
  "error.mqtt_not_valid":
    "Rien n'a été changé. Vérifiez l'adresse, le port, l'utilisateur et le sujet.",
  "error.home_assistant_not_valid":
    "Rien n'a été changé. Vérifiez l'adresse, le jeton et les noms.",
  "error.restart_not_available":
    "Meepearl ne tourne pas ici comme un service\u00a0: redémarrez-le de la façon dont il a été lancé.",
  "error.token_refused":
    "Cette page n'est plus à jour. Rechargez-la et réessayez.",
  "error.file_too_large": "Ce fichier dépasse la taille que Meepearl accepte.",
  "error.request_too_large":
    "Cette demande dépasse la taille que Meepearl accepte.",
  "error.upload_not_stored":
    "Il n'y a pas assez de place pour enregistrer ce fichier. Libérez de la place et envoyez-le de nouveau.",
  "error.folder_too_deep":
    "Les dossiers ne peuvent pas être imbriqués plus profondément.",
  "error.resin_not_valid":
    "Rien n'a été changé\u00a0: une résine a un nom, pas trop long, et une couleur.",
  "error.resins_full":
    "Rien n'a été changé\u00a0: il y a déjà trop de résines. Retirez-en une d'abord.",
  "error.resin_not_found": "Cette résine n'est plus dans la liste.",
  "error.upkeep_not_valid":
    "Ce n'est pas noté\u00a0: Meepearl ne l'a pas accepté. Rechargez la page et réessayez.",
  "error.upkeep_not_found": "Meepearl ne suit pas cela pour cette imprimante.",
  "error.plate_by_cable_only":
    "Le plateau ne se commande d'ici que sur une imprimante reliée par son câble.",
  "error.plate_moving":
    "Le plateau bouge déjà. Attendez la fin, ou arrêtez-le.",
  "error.plate_not_empty":
    "La résine ne se remue qu'avec un plateau vide. Retirez d'abord la dernière impression, et dites-le.",
  "error.vat_not_checked":
    "Un débris dur dans la cuve peut percer le film et casser l'écran quand le plateau y descend. Filtrez la résine, passez une spatule en plastique sur le film, et dites-le.",
  "error.film_out_of_reach":
    "Le plateau est gardé plus haut que d'habitude pour remuer la résine\u00a0: on ne peut pas lui demander d'aller jusqu'au film.",
  "error.stir_local_only":
    "La résine ne peut être remuée avant une impression que si elle est lancée depuis le réseau local. Rien n'a été lancé.",
  "error.plate_not_ready":
    "L'imprimante ne se dit pas au repos\u00a0: le plateau n'a pas bougé. Vérifiez qu'elle est allumée et au repos, et réessayez dans un instant.",
  "error.robot_at_work":
    "Un robot est au travail devant l'imprimante. Attendez que ce soit fait, ou allez le voir, puis dites-le sur la page d'accueil.",
  "error.robot_not_ready":
    "L'imprimante ne dit pas qu'elle est au repos : rien n'a été demandé au robot. Vérifiez que l'imprimante est allumée et au repos, puis réessayez dans un instant.",
  "error.robot_unknown": "Ce robot n'est plus réglé. Rechargez la page.",
  "error.robot_over": "Meepearl n'attend plus ce robot.",
  "error.robots_changed":
    "Rien n'a été changé\u00a0: les robots ont été modifiés entre-temps depuis une autre page. Réessayez.",
  "error.robots_not_valid":
    "Rien n'a été changé. Il peut y avoir six robots au plus. Il faut à chacun un nom à lui, un script ou une adresse comme ceux montrés sous le champ, et une clé sans accent.",
  "error.plate_over": "Le plateau ne bouge plus.",
  "error.already_waiting":
    "Une autre impression attend déjà d'être lancée. Abandonnez-la d'abord, sur la page d'accueil.",
  "error.finish_too_soon":
    "L'impression dure plus longtemps que cela. Choisissez une heure plus tardive, ou lancez-la maintenant.",
  "error.finish_too_late":
    "Une impression ne peut pas être lancée plus de 24 heures à l'avance. Choisissez une heure plus proche.",
  "error.finish_unknown":
    "Le fichier ne dit pas combien de temps dure l'impression\u00a0: l'heure de fin ne peut pas être choisie.",
  "error.wait_not_set_up":
    "L'attente de la bonne température n'est pas réglée. Voir Réglages, Équipements, Home Assistant.",
  "error.wait_local_only":
    "Une impression ne peut être mise en attente que depuis le réseau local.",
  "error.printer_not_ready":
    "L'imprimante ne se dit pas prête, ou une impression vient de finir\u00a0: aucune impression ne peut attendre. Vérifiez qu'elle est allumée et au repos, et réessayez dans un instant.",
  "error.wait_no_heater":
    "Le chauffage n'a pas pu être allumé, et rien n'a été lancé. Voir Réglages, Équipements, Home Assistant.",
  "error.wait_heater_left":
    "L'impression a été abandonnée, mais le chauffage n'a pas pu être éteint. Allez le voir.",
  "error.wait_over": "Cette impression n'attend plus.",
  "error.wait_started": "Trop tard\u00a0: l'impression a commencé.",
  "error.wait_file_changed":
    "Le fichier n'est plus celui qui devait être imprimé. Relancez-le depuis les fichiers.",
  "error.too_cold": "Il fait trop froid pour imprimer.",
  "error.too_hot": "Il fait trop chaud pour imprimer.",
  "error.temperature_unknown":
    "Le capteur ne dit pas quelle température il fait.",
  "error.name_taken":
    "Un fichier ou un dossier porte déjà ce nom à cet endroit, et rien n'a été changé. Choisissez un autre nom ou un autre dossier.",
  "error.kind_changed":
    "La fin du nom, après son dernier point, dit ce qu'est le fichier\u00a0: laissez-la telle quelle.",
  "error.folder_into_itself":
    "Un dossier ne peut pas être déplacé dans lui-même, ni dans un dossier qu'il contient.",
  "error.transfer_in_progress":
    "Un fichier est en cours d'envoi dans ce dossier. Réessayez une fois qu'il y est.",
  "error.not_moved":
    "Le nom ou le dossier n'a pas pu être changé\u00a0: le nom est peut-être trop long, ou le disque en lecture seule. Le journal de Meepearl en dit plus.",
  "error.folder_exists": "Un dossier ou un fichier porte déjà ce nom.",
  "error.name_not_allowed":
    'Ce nom ne peut pas être utilisé. Évitez les apostrophes, les barres obliques et ces caractères\u00a0: \\\u00a0:\u00a0*\u00a0?\u00a0"\u00a0<\u00a0>\u00a0|\u00a0; ne le terminez pas par un point, et restez sous 255\u00a0caractères.',
  "error.file_being_written":
    "Ce fichier est encore en cours de copie. Réessayez une fois la copie terminée.",
  "error.name_is_a_folder": "Ce nom est celui d'un dossier, pas d'un fichier.",
  "error.upload_unanswered":
    "Meepearl n'a pas répondu après l'envoi du fichier. Regardez la liste\u00a0: le fichier y est peut-être.",
  "error.only_watched":
    "Cette imprimante est seulement suivie\u00a0: Meepearl montre ce qu'elle fait, et ne lui envoie rien. Servez-vous de son écran, ou du logiciel fourni avec elle.",
  "error.type_not_supported":
    "Ce n'est pas un fichier que l'imprimante sait imprimer. Elle accepte\u00a0: {kinds}.",
  "error.folder_gone":
    "Ce dossier n'est plus là\u00a0: il a été supprimé ou renommé depuis l'affichage de la liste.",
  "error.file_replaced":
    "Un autre fichier a pris ce nom depuis l'affichage de la liste\u00a0: rien n'a été supprimé.",
  "error.file_gone":
    "Ce fichier n'est plus là\u00a0: il a été supprimé ou renommé depuis l'affichage de la liste.",
  "error.folder_not_created":
    "Le dossier n'a pas pu être créé\u00a0: son nom est peut-être trop long, ou le disque plein.",
  "error.printer_not_answering":
    "L'imprimante n'a pas répondu\u00a0: impossible de savoir si ce fichier est en cours d'impression. Il n'a pas été modifié.",
  "error.printer_answer_unclear":
    "Meepearl n'a pas obtenu de réponse claire de l'imprimante\u00a0: ce fichier n'a pas été modifié. Réessayez dans un instant.",
  "error.host_command_refused":
    "L'ordinateur qui fait tourner Meepearl n'a pas accepté la commande.",
  "error.print_in_progress":
    "L'imprimante imprime déjà. Attendez la fin de l'impression ou arrêtez-la d'abord.",
  "error.print_would_be_lost":
    "Une impression est en cours et a besoin de cet ordinateur\u00a0: elle serait perdue.",
  "error.print_just_started":
    "Une impression vient d'être lancée. Les fichiers sont protégés pendant une demi-minute après un lancement, même si l'impression a été arrêtée. Réessayez dans un instant.",
  "error.file_in_use":
    "Ce fichier est en cours d'impression\u00a0: il ne peut pas être modifié avant la fin de l'impression.",
  "error.print_file_unknown":
    "L'imprimante imprime mais n'indique pas quel fichier\u00a0: celui-ci n'a pas été modifié. Réessayez dans un instant.",
  "error.browser_not_served":
    "Cette adresse est réservée aux trancheurs, pas à un navigateur web.",
  "error.printer_error":
    "L'imprimante n'a pas accepté la commande. Vérifiez qu'elle est allumée et bien reliée, par son câble ou par le réseau.",
  "error.malformed":
    "Ce qui a été envoyé n'est pas ce que Meepearl attend. Rechargez la page et réessayez.",
  "error.passkeys_unavailable":
    "Les clés d'accès exigent un nom public pour Meepearl, écrit comme printer.example.org\u202f: sans https://, sans port, et pas un numéro comme 192.168.1.20. Réglez public_name sous [internet] dans sa configuration, puis redémarrez Meepearl.",
  "error.passkeys_not_here":
    "Une clé d'accès se crée et s'utilise avec la page ouverte à son nom public en HTTPS, pas à une adresse.",
  "error.passkeys_full":
    "{count} clés d'accès sont déjà enregistrées, le maximum. Supprimez-en une d'abord.",
  "error.app_keys_full":
    "Le nombre maximal d'applications ayant une clé est atteint. Retirez-en une d'abord.",
  "error.app_request_gone":
    "Cette application n'attend plus de réponse. Refaites la demande depuis l'application.",
  "error.passkey_not_started":
    "Cette clé d'accès n'est plus en cours de création\u202f: cela a pris trop de temps, ou quelque chose a changé entre-temps. Recommencez.",
  "error.passkey_name_invalid":
    "Ce nom ne peut pas être utilisé\u202f: {count} caractères au plus, sur une seule ligne, sans caractère invisible ni trop récent (certains émojis).",
  "error.signed_out_not_kept":
    "Ce navigateur est déconnecté, mais Meepearl n'a pas pu l'enregistrer\u202f: le dossier où il garde son mot de passe et ses réglages ne peut pas être écrit. Le disque est peut-être plein ou en lecture seule.",
  "error.passkey_already_there": "Cette clé d'accès est déjà enregistrée.",
  "error.passkey_not_found": "Cette clé d'accès n'est plus enregistrée.",
  "error.passkey_wrong_origin":
    "La clé d'accès a été créée à une autre adresse que celle que Meepearl attend\u202f: son nom public, avec le port réglé dans public_port. Ouvrez la page à cette adresse, ou réglez public_port, sous [internet] dans la configuration de Meepearl, sur le port qu'écoute le routeur, redémarrez Meepearl, puis recommencez.",
  "error.passkey_wrong_site":
    "La clé d'accès a été créée pour un autre nom que celui de Meepearl. Recommencez depuis son nom public.",
  "error.passkey_wrong_challenge":
    "La clé d'accès ne répond pas à ce qui était demandé. Recommencez.",
  "error.passkey_wrong_type":
    "Ce que le navigateur a envoyé était destiné à autre chose. Recommencez.",
  "error.passkey_user_not_verified":
    "L'appareil n'a pas vérifié qui était là (empreinte, visage ou code). Utilisez-en un qui le fait, ou activez son verrouillage.",
  "error.passkey_key_not_supported":
    "Cet appareil crée un type de clé que Meepearl n'accepte pas. Essayez-en un autre.",
  "error.passkey_malformed":
    "Ce que le navigateur a envoyé pour la clé d'accès est illisible. Recommencez.",
  "error.passkey_sign_in_expired":
    "Cette connexion a pris trop de temps, ou a déjà servi. Recommencez.",
  "error.passkey_copied":
    "Le compteur de cette clé d'accès a reculé\u202f: il en existe peut-être une copie. Connectez-vous autrement, supprimez-la dans les réglages et enregistrez-la à nouveau.",
  "error.passkey_refused": "Cette clé d'accès n'a pas été acceptée.",
  "error.passkeys_only_last_key":
    "C'est la dernière clé d'accès, et depuis Internet seules les clés d'accès permettent de se connecter. Désactivez d'abord cette option, ou ajoutez une autre clé.",
  "error.passkeys_none":
    "Ajoutez d'abord une clé d'accès\u202f: sans elle, personne ne pourrait se connecter depuis Internet.",
  "error.passkeys_only":
    "Depuis Internet, vous ne pouvez vous connecter à Meepearl qu'avec une clé d'accès. Utilisez-en une, ou connectez-vous depuis le réseau local.",
  "error.passkey_session_needed":
    "Depuis Internet, cela vous déconnecterait de cette page\u202f: connectez-vous d'abord avec une clé d'accès, ou activez cette option depuis le réseau local.",
  "error.paused_cannot_stop":
    "Cette imprimante n'arrête pas une impression en pause. Reprenez l'impression, puis arrêtez-la\u00a0; ou arrêtez-la depuis l'écran de l'imprimante.",
  "error.update_local_only":
    "Meepearl ne se met à jour que depuis le réseau local.",
  "error.update_not_possible":
    "Ce Meepearl ne peut pas être mis à jour depuis sa page.",
  "error.update_under_way":
    "Meepearl se met à jour. Attendez que ce soit fini.",
  "error.update_printing":
    "L'imprimante imprime. Mettez Meepearl à jour quand ce sera fini.",
  "error.update_print_waiting":
    "Une impression attend de commencer. Mettez Meepearl à jour quand elle sera finie, ou abandonnez-la, sur la page d'accueil.",
  "error.update_plate_moving":
    "Le plateau bouge. Mettez Meepearl à jour quand ce sera fini, ou arrêtez-le, sur la page d'accueil.",
  "error.update_robot_at_work":
    "Un robot est au travail devant l'imprimante. Mettez Meepearl à jour quand ce sera fait.",
  "error.update_heater_on":
    "Le chauffage est allumé. Éteignez-le, puis mettez Meepearl à jour.",
  "error.update_printer_silent":
    "L'imprimante ne se dit pas au repos. Vérifiez qu'elle est allumée, puis réessayez.",
  "error.update_not_started":
    "L'ordinateur qui fait tourner Meepearl n'a pas lancé la mise à jour.",
  "error.update_looking":
    "Meepearl cherche déjà une nouvelle version. Attendez un instant, puis réessayez.",
  "error.update_unreachable":
    "Meepearl n'a pas pu chercher de nouvelle version. Vérifiez que l'ordinateur qui le fait tourner a accès à Internet.",
  "error.update_untrusted":
    "Ce qui a été trouvé n'est pas signé par les auteurs de Meepearl. Rien n'a été installé.",
  "error.backup_not_valid":
    "Rien n'a été changé\u00a0: ce fichier ne peut pas être remis.",
  "error.backup_too_new":
    "Rien n'a été changé\u00a0: cette sauvegarde vient d'un Meepearl plus récent. Mettez d'abord celui-ci à jour.",
  "error.restore_not_now":
    "Rien n'a été changé\u00a0: les réglages ne peuvent être remis que quand rien ne s'imprime, n'attend d'être imprimé, ne bouge ni ne chauffe.",
  "error.printer_busy":
    "L'imprimante n'est pas encore prête\u202f: après une pause, elle finit de relever le plateau. Réessayez dans quelques secondes.",
  "error.file_unreadable":
    "Ce fichier ne peut pas être lu comme un fichier à imprimer.",
  "error.file_read_failed": "Ce fichier n'a pas pu être lu sur le disque.",
  "error.internal_error":
    "Meepearl a rencontré une erreur. Son journal en dit plus.",
  "error.cross_site_request":
    "Meepearl a refusé cette demande car elle semble venir d'un autre site.",
  "error.host_not_allowed":
    "Meepearl ne répond pas au nom sous lequel cette page a été ouverte.",
};
