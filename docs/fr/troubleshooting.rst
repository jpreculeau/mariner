Dépannage
=========

Problèmes courants
------------------

Meepearl ne tourne pas après l'installation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Une nouvelle installation du paquet ne démarre pas Meepearl : il démarre une fois son mot de
passe choisi. D'ici là, ``systemctl status meepearl`` le montre ``inactive`` et ``disabled``
(inactif et désactivé), et rien ne répond au port 5443 (ou 5000). Lancez ``sudo
meepearl-setup-pi``, la commande qu'indique la fin de l'installation, ou ``sudo
meepearl-setup-pi --only password`` si le script a déjà préparé le disque USB et le port
série. Le mot de passe se tape dans un terminal : quand la commande est donnée à ``ssh``,
ajoutez ``-t``.

Une mise à jour redémarre un Meepearl qui tournait, et laisse arrêté celui qui l'était. Si
aucun mot de passe n'a encore été choisi, elle dit comment en choisir un (``sudo meepearl
set-password``).

Wi-Fi lent
~~~~~~~~~~

Si l'envoi de fichiers ou la page sont lents :

* Si le Raspberry Pi est alimenté par une broche 5 V de la carte mère de l'imprimante, essayez
  une alimentation externe ou un convertisseur abaisseur (buck) branché sur la ligne 12 V de
  l'imprimante (jamais deux alimentations à la fois : voir :doc:`hardware-setup`). La réception
  Wi-Fi a été signalée plus faible avec le 5 V de la carte mère.
* `Utilisez une antenne externe
  <https://www.briandorey.com/post/raspberry-pi-zero-w-external-antenna-mod>`_ (en anglais).
* Sortez le Raspberry Pi du boîtier de l'imprimante.
* Rapprochez le Raspberry Pi de la box Internet (le routeur), `passez à Ethernet
  <https://www.raspberrypi-spy.co.uk/2020/05/adding-ethernet-to-a-pi-zero/>`_ (en anglais), ou
  prenez un modèle doté d'un port Ethernet, comme le Raspberry Pi 4B.

.. _help-under-voltage:

L'alimentation a faibli pendant une impression
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

La page d'accueil et, s'il est relié, Home Assistant le disent quand l'ordinateur qui fait
tourner Meepearl est en sous-tension alors qu'une impression est en cours. S'il s'éteint ou
redémarre, l'imprimante n'a plus le disque où elle lit le fichier, et l'impression peut
échouer. Meepearl ne met pas l'impression en pause et ne l'arrête pas.

Laissez finir l'impression, puis :

* avec une alimentation sur le port d'alimentation de l'ordinateur, prenez-en une prévue pour
  le Raspberry Pi, avec son propre câble ou un câble court et épais ;
* avec le 5 V de la carte contrôleur de l'imprimante, débranchez ce qui est sur le port USB de
  l'ordinateur, comme une caméra. Si cela ne suffit pas, donnez à l'ordinateur sa propre
  alimentation, et débranchez d'abord le 5 V de l'imprimante : **jamais les deux à la fois**.
  :doc:`hardware-setup` dit quels contacts laisser de côté.

Seul un Raspberry Pi dit quand il est en sous-tension. Les impressions doivent être suivies :
voir ``[follow] enabled`` et ``[sdcp] history_enabled`` dans :doc:`configuration`. Un
ordinateur qui s'éteint d'un coup n'a le temps de rien noter, et après un redémarrage au milieu
d'une impression, la page dit **Au moins** tant de fois. Pas encore vu lors d'une vraie
sous-tension.

Disk init fail
~~~~~~~~~~~~~~

Si l'imprimante renvoie ``//Disk init fail!\r\n`` (« échec d'initialisation du disque »), elle
ne voit pas le disque virtuel que partage le Raspberry Pi : le mode « gadget USB » de Linux
n'est pas bien configuré. Reprenez :ref:`Configuration du gadget USB`.

Les causes habituelles :

* **Vérifiez que le câble USB n'est pas mauvais.** Beaucoup de câbles USB ne transportent que
  l'alimentation (5 V et GND), sans les lignes de données D+/D-. Essayez le câble avec un autre
  appareil.
* Si vous avez suivi un jour les instructions manuelles et utilisé ``/etc/rc.local``,
  supprimez-en la ligne ``modprobe g_mass_storage`` : l'unité ``meepearl-usb-gadget.service``,
  installée par le paquet, la charge maintenant (voir la note au début de « Faire la même chose
  à la main » dans :doc:`la page du script d'installation <setup-script>`).
* Vérifiez que ``dtoverlay=dwc2`` est sous la section ``[all]`` de
  ``/boot/firmware/config.txt`` (``/boot/config.txt`` avant Bookworm).
* Vérifiez que votre Raspberry Pi `prend en charge l'USB OTG
  <https://en.wikipedia.org/wiki/Raspberry_Pi#Specifications>`_ (en anglais).


No such file or directory: /dev/serial0
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Cette ligne (« aucun fichier ou dossier de ce nom »), dans le journal du service ``meepearl``
(``journalctl -u meepearl``), veut dire que le port série n'est pas configuré : voir
:ref:`Configurer le port série`.

Meepearl ne démarre pas : un port est utilisé
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Quand un autre programme utilise déjà un port dont Meepearl a besoin (celui qui
est sous ``[http]``, et celui qui est sous ``[https]`` là où la page est servie
en HTTPS), Meepearl s'arrête aussitôt et le service reste arrêté : un port utilisé
ne se libère pas en redémarrant. ``systemctl status meepearl`` le montre
``failed`` (en échec), et son journal (``journalctl -u meepearl``) contient une
ligne qui commence par « Meepearl cannot listen on » (Meepearl ne peut pas écouter
sur) et qui nomme le port.

Pour voir quel programme tient le port, lancez ``sudo ss -ltnp`` et cherchez le
numéro du port dans la liste. Une fois ce programme arrêté, ou le port de Meepearl
changé sous ``[http]`` ou ``[https]`` dans ``/etc/meepearl/config.toml``,
redémarrez Meepearl avec ``sudo systemctl restart meepearl``.

La même ligne, avec « needs rights Meepearl is not given » (demande des droits que
Meepearl n'a pas) dedans, est écrite quand le port réglé est inférieur à 1024 :
choisissez 1024 ou plus.

Une ligne dit qu'un fichier de réglages « is not read »
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Une ligne comme « /etc/meepearl/config.d/10-name.toml is not read: it does not belong to root »
(ce fichier n'est pas lu : il n'appartient pas à root) nomme un fichier de
``/etc/meepearl/config.d`` qui a été écarté ; Meepearl a démarré avec le reste. La ligne est
dans le journal au démarrage (``journalctl -u meepearl``), où elle commence par
« Configuration: », ou s'affiche avant la sortie d'une commande ``meepearl``.

Regardez avec ``ls -l /etc/meepearl/config.d`` : le dossier et chaque fichier doivent appartenir
à root, et aucun autre compte ne doit pouvoir y écrire (mode ``644`` pour un fichier, ``755``
pour le dossier) ; un fichier doit être un fichier ordinaire, pas un lien, et contenir du TOML
valide. Corrigez, puis redémarrez Meepearl avec ``sudo systemctl restart meepearl``.

Noms de fichiers
----------------

Un envoi est refusé avec l'erreur 400
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl garde un fichier sous le nom qu'on lui a donné, pour que le même nom
serve à le lister, à l'imprimer et à le supprimer. Les espaces, les accents, les
parenthèses et les caractères non latins sont tous conservés ; seuls les blancs
autour du nom sont retirés. Les noms qu'il ne peut pas utiliser sans risque sont
refusés plutôt que réécrits :

* les noms qui contiennent ``/`` ou ``\`` ;
* les noms qui contiennent une apostrophe (``'``), que l'imprimante utilise pour
  délimiter le nom du fichier dans sa commande d'impression ;
* les noms qui contiennent ``: * ? " < > |``, que le système de fichiers FAT lu
  par l'imprimante ne peut pas stocker ;
* les noms qui se terminent par un point, ou de plus de 255 octets ;
* les noms qui contiennent des caractères de contrôle, comme un saut de ligne, ou
  les séparateurs de ligne et de paragraphe d'Unicode, n'importe où, y compris à
  l'une ou l'autre extrémité.

Renommez le fichier et envoyez-le de nouveau. Les mêmes règles s'appliquent aux
noms de dossiers et aux fichiers envoyés depuis un trancheur.

Un fichier enregistré avant que ces règles existent, ou mis sur le disque USB par
d'autres moyens, sous un nom qu'elles n'autorisent pas, peut toujours être
supprimé depuis la page de Meepearl, depuis UVtools et depuis un trancheur. Il ne
peut pas être imprimé sous ce nom : donnez-lui en un
autre avec **Renommer ou déplacer**, dans la fenêtre du fichier.

Un envoi est aussi refusé avec l'erreur 400 quand le fichier n'est pas dans un
format que Meepearl sait imprimer, quand un dossier porte déjà ce nom, ou quand le
nom est un de ceux que Meepearl réserve aux transferts en cours
(``.upload-<random>.part`` et ``.sdcp_uploads``, en majuscules ou en
minuscules).

Remplacer un fichier
~~~~~~~~~~~~~~~~~~~~

Envoyer un fichier dont le nom existe déjà le remplace. Le nouveau fichier est
d'abord écrit sous un nom temporaire (``.upload-<random>.part``), que la liste
des fichiers n'affiche pas, puis mis en place une fois complet. Un envoi
interrompu laisse donc intact le fichier précédent. Les fichiers envoyés depuis
un trancheur par SDCP sont assemblés de la même façon, dans un dossier
``.sdcp_uploads`` que les listes de fichiers n'affichent pas non plus. Tout ce
qui en reste après une coupure de courant est supprimé au prochain démarrage de
Meepearl.

Un fichier ne peut pas être remplacé ni supprimé (erreur 409)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

L'imprimante lit son fichier couche par couche pendant toute l'impression.
Meepearl ne modifie donc un fichier existant que lorsque l'imprimante confirme
qu'elle ne le lit pas, et refuse dans cinq cas, aussi bien depuis la page de
Meepearl que depuis UVtools et depuis un trancheur qui envoie par le réseau :

* **Le fichier est en cours d'impression** (l'impression démarre, est en cours ou
  est en pause). Il en va de même d'un dossier qui le contient, que les trancheurs
  peuvent supprimer. Cela vaut quelle que soit la façon dont l'impression a été
  lancée : depuis Meepearl, depuis un trancheur ou depuis l'écran de l'imprimante
  elle-même. Attendez la fin de l'impression, ou arrêtez-la.

* **Une impression du fichier a été lancée par Meepearl il y a un instant.**
  Pendant quelques secondes après qu'on lui a dit d'imprimer, l'imprimante
  indique encore qu'elle est au repos ; Meepearl protège donc lui-même le fichier
  pendant une demi-minute, ou jusqu'à ce que l'imprimante signale l'impression.
  Arrêter l'impression pendant ce temps ne lève pas la protection : rien de ce que
  dit alors l'imprimante ne distingue une impression qui a été arrêtée d'une
  impression sur le point de commencer. Réessayez une demi-minute plus tard.

* **Une impression est en cours à partir d'un fichier que Meepearl n'a pas pu
  identifier**, par exemple une impression lancée depuis l'écran de l'imprimante
  sous un nom que Meepearl ne trouve pas. Tous les fichiers existants sont alors
  laissés intacts jusqu'à la fin de cette impression.

* **Meepearl n'a pas pu obtenir de réponse claire de l'imprimante.** L'imprimante
  a envoyé quelque chose qui ne dit rien d'une impression, ce qui arrive de temps
  en temps sur une liaison série chargée, ou la liaison a échoué pendant la
  lecture, ou Meepearl n'a pas pu du tout utiliser le port série. Réessayez dans un
  instant ; si cela dure, voir `Autres problèmes`_.

* **L'imprimante ne répond pas du tout** : on lui a demandé et rien n'est revenu,
  ou son périphérique série n'est pas là. Elle est éteinte, ou le câble est mal
  branché. Allumez l'imprimante ou vérifiez le câble, puis réessayez ; ouvrir la
  page d'accueil interroge de nouveau l'imprimante.

Dans les cinq cas, un fichier peut toujours être enregistré sous un **nouveau
nom**, puisque rien ne peut lire un fichier qui n'existe pas encore.

Modifier un fichier quand l'imprimante est éteinte
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Une imprimante éteinte ne peut pas dire qu'elle n'imprime pas : le dernier refus
ci-dessus s'applique donc aussi quand l'imprimante est éteinte exprès. Ce refus,
et aucun autre, peut être levé :

* Dans la **page de Meepearl**, Meepearl affiche *L'imprimante ne répond pas* et
  propose *Supprimer quand même* (ou *Remplacer quand même*). Ne confirmez que si
  l'imprimante est vraiment éteinte. Une imprimante qui imprime avec son câble
  débranché a exactement la même apparence pour Meepearl, et son impression serait
  perdue. La question est posée à chaque fois, sauf si le réglage « Ne pas
  demander quand l'imprimante ne répond pas » est activé : Meepearl remplace ou
  supprime alors sans demander.

* Un client de l’**API web** répète la demande avec
  ``ignore_unreachable_printer=1``. Meepearl interroge alors de nouveau
  l'imprimante et ne continue que si elle reste muette. Avec le réglage « Ne pas
  demander quand l'imprimante ne répond pas » activé, la première demande passe
  déjà quand l'imprimante reste muette.

* **UVtools et les trancheurs qui envoient par le réseau** n'ont aucun moyen de
  confirmer : pour eux, le refus reste. Utilisez la page de Meepearl, ou
  enregistrez le fichier sous un nouveau nom.

Ce que reçoivent les clients
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

La page de Meepearl montre la raison dans une notification. L'API web répond avec
le statut 409 et un corps JSON :

* ``code`` : ``file_in_use``, ``print_just_started``, ``print_file_unknown``,
  ``printer_answer_unclear`` ou ``printer_not_answering``, pour les cinq cas
  ci-dessus dans cet ordre ;
* ``title`` et ``description`` : l'explication, prête à être affichée ;
* ``can_be_overridden`` : vrai pour ``printer_not_answering`` seulement.

UVtools reçoit une erreur 409, et un trancheur qui utilise SDCP voit son
transfert ou sa suppression échouer. Un trancheur qui supprime un dossier est
aussi refusé quand un fichier est en train d'être envoyé dans ce dossier par une
autre interface à ce moment-là.

.. note::

   Cette protection ne vaut que ce que vaut la liaison série. Une impression
   lancée par Meepearl protège son fichier aussitôt ; une impression lancée depuis
   l'écran de l'imprimante est remarquée en à peu près une seconde. Meepearl ne
   peut pas protéger un fichier contre une modification par d'autres moyens, comme
   un autre ordinateur qui écrit sur le même support de stockage.

Un transfert depuis un trancheur est refusé ou disparaît
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Les trancheurs envoient un fichier par le réseau (SDCP) en morceaux. Meepearl
distingue les morceaux de chaque transfert par l'adresse de l'ordinateur qui les
envoie et par l'identifiant de transfert que le trancheur a choisi :

* un morceau qui nomme un autre fichier, ou une autre taille, que le transfert
  qu'il prétend poursuivre est refusé, de même qu'un morceau du milieu d'un
  transfert qui n'est pas en cours ;
* un trancheur ne peut terminer que son propre transfert ;
* une somme de contrôle MD5 déclarée qui n'est pas faite de 32 chiffres
  hexadécimaux est refusée ;
* un transfert qui ne reçoit rien pendant cinq minutes est abandonné et ce qui a
  été reçu est supprimé ; envoyez de nouveau le fichier ;
* un transfert dont les derniers octets ne peuvent pas être enregistrés, faute de
  place, est refusé et le fichier précédent est gardé ; libérez de la place et
  envoyez de nouveau le fichier.

Deux trancheurs sur le **même** ordinateur qui envoient en même temps le même nom
de fichier et la même taille, sous le même identifiant de transfert ou tous deux
sans identifiant, ne peuvent pas être distingués : le second à démarrer prend la
place, et des morceaux qui arrivent encore du premier peuvent finir dans son
fichier. Les trancheurs qui demandent que la somme de contrôle soit vérifiée sont
protégés : le fichier est alors refusé.

Meepearl dit « Meepearl ne répond pas au nom sous lequel cette page a été ouverte. » (erreur 403, ``host_not_allowed``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl répond à son adresse IP et aux noms en usage sur un réseau local : un mot seul comme
``meepearl``, le nom de l'ordinateur sur lequel il tourne, ou un nom qui se termine par
``.local``, ``.lan``, ``.home``, ``.home.arpa``, ``.internal`` ou ``.localdomain``. Si vous le
joignez sous un autre nom, celui que donne votre box (``meepearl.fritz.box``), celui d'un VPN
(le ``.ts.net`` de Tailscale) ou de votre propre domaine, ajoutez ce nom, sans port, sous
``[http]`` dans ``/etc/meepearl/config.toml`` et redémarrez Meepearl :

.. code-block:: toml

   [http]
   allowed_hosts = ["printer.example.org"]

La vérification est là parce qu'un site web pourrait sinon faire pointer un nom à
lui vers l'adresse de votre imprimante, et faire parler votre navigateur à Meepearl
comme si ce site était sa page. Le mot de passe protège la page, mais les adresses
destinées aux trancheurs n'en demandent pas.
N'ajoutez donc un nom que si c'est un nom que vous, votre box ou votre VPN avez
donné à l'imprimante ; si cette erreur s'est affichée à l'ouverture d'un lien et
que vous ne connaissez pas le nom, ne touchez pas au réglage.

Une demande est refusée comme venant d'un autre site (erreur 403, ``cross_site_request``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pour ce refus, celui d'avant et celui d'après, le journal de Meepearl dit qui a
été refusé et ce que la demande disait d'elle-même (``journalctl -u
meepearl``), une fois par minute au plus pour le même client et le même motif.

Quand un navigateur dit de quelle page vient une demande, Meepearl ne sert que les
demandes de ses propres pages. Un signet, une adresse tapée et un lien vers
Meepearl fonctionnent tous. Les trancheurs et les scripts ne disent rien d'une
page et sont servis. Un script qui envoie un en-tête ``Origin`` ou ``Referer``
doit y mettre l'adresse de Meepearl lui-même, ou rien.

Derrière un relais tel que nginx, toutes les demandes de la page sont refusées,
si bien qu'elle ne montre ni fichiers ni imprimante, quand le relais interroge
Meepearl sous un autre nom ou un autre port que celui qu'a utilisé le navigateur.
Faites transmettre le nom par le relais tel qu'il est arrivé
(``proxy_set_header Host $http_host;``), ou donnez l'adresse que montre le
navigateur, en entier, sous ``[http]`` dans ``/etc/meepearl/config.toml`` :

.. code-block:: toml

   [http]
   allowed_origins = ["https://printer.example.org"]

Un nom dans ``allowed_hosts`` est un nom sous lequel on peut demander Meepearl. Il
ne fait pas d'une page servie sous ce nom une page de Meepearl : sur le même
ordinateur, un autre port est un autre programme.

Meepearl ne s'affiche pas à l'intérieur d'une autre page, un tableau de bord par
exemple : une page capable de le faire pourrait poser ses propres boutons
par-dessus ceux de Meepearl.

Une adresse de trancheur est refusée à un navigateur ou à un script (erreur 403, ``browser_not_served``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Les adresses sous ``/uvtools`` sont pour les trancheurs. Elles agissent sur une
simple demande, qu'une page quelconque peut faire envoyer par un navigateur au
moyen d'un lien ou d'une image ; elles ne sont donc pas servies à un navigateur,
de quelque page qu'il vienne, ni à un programme qui envoie ce qu'envoient les
navigateurs et les lecteurs multimédias.

Un script y est refusé quand il se dit navigateur ou envoie l'un des en-têtes
``Accept-Language``, ``Range``, ``Icy-MetaData``, ``Purpose`` ou ``Sec-Purpose``.
PowerShell fait le premier : donnez à ``Invoke-WebRequest`` et à
``Invoke-RestMethod`` un nom à vous avec ``-UserAgent "my-script"``. curl, wget et
les bibliothèques de Python sont servis tels quels, sauf s'ils doivent reprendre
un téléchargement (``curl -C``, ``curl -r``, ``wget -c``), ce qui envoie
``Range``.

Cela écarte les programmes connus pour suivre les liens d'une page. Ce n'est pas
un verrou : si le réseau de l'imprimante contient des appareils ou des personnes
en qui vous n'avez pas confiance, désactivez ces adresses (``[uvtools] enabled =
false``).

Une action répond « Cette page n'est plus à jour. Rechargez-la et réessayez. » (erreur 400, ``token_refused``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

La page était ouverte quand Meepearl a redémarré, ou le navigateur a mis fin à sa
session. La page le remarque normalement, demande un nouveau jeton à Meepearl et
renvoie sa demande sans un mot. Si vous voyez ce message, rechargez la page. Un
script n'a pas de page : il demande d'abord un jeton à ``/api/csrf_token``, et
l'envoie dans l'en-tête ``X-CSRFToken`` avec le cookie qui l'accompagne.

Une demande est refusée comme trop grande (erreur 413, ``request_too_large``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Seules les adresses auxquelles on envoie des fichiers (``/api/upload_file`` et
``/uvtools/upload/``) acceptent 512 Ko ou plus, ou des données dont la taille
n'est pas annoncée à l'avance. Rien de ce que la page de Meepearl ou un trancheur
envoie ailleurs n'approche cette taille. Un script qui envoie, même une petite
demande, en morceaux (``Transfer-Encoding: chunked``) à une autre adresse est
refusé aussi : faites-lui annoncer la longueur.

Un envoi s'arrête sans réponse
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl ferme une connexion sur laquelle rien n'a bougé pendant une minute à une
minute et demie : il n'y en a qu'un nombre limité, et une connexion qui reste
suspendue en empêche d'autres d'entrer. Un téléphone qui se met en veille ou
change de réseau au milieu d'un envoi le perd ; envoyez de nouveau le fichier.

Un fichier est refusé comme trop gros (erreur 413)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Les fichiers peuvent faire 2048 Mo au plus, depuis la page web comme depuis les
trancheurs. Pour en accepter de plus gros, réglez ``max_upload_size_mb`` sous
``[http]`` dans ``/etc/meepearl/config.toml`` et redémarrez Meepearl. La réponse
vient du serveur web lui-même, en texte brut.

Un fichier est refusé faute de place (erreur 507, ``upload_not_stored``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pendant qu'il arrive, un fichier est gardé dans ``/var/tmp``, sur le disque du Raspberry Pi qui
fait tourner Meepearl. Ce disque doit avoir la place pour le double de sa taille s'il vient de
la page web, pour sa taille s'il vient par UVtools, et pour 64 Mo que Meepearl laisse libres
pour le système. Là où les fichiers sont gardés sur ce même disque, ce qui n'est pas la façon
dont Meepearl est installé, le fichier compte une fois de plus.

Un fichier qui annonce sa taille, comme le font la page web et les trancheurs, est refusé avant
que Meepearl n'en reçoive la moindre partie quand cette place manque. La place est mesurée
quand un fichier commence à arriver : parmi plusieurs fichiers envoyés à la fois, ou pour un
fichier qui n'annonce pas sa taille, l'un peut encore trouver le disque plein en route, et sa
connexion est alors fermée sans réponse.

Libérez de la place, ou donnez un autre dossier, sur un disque, comme ``spool_directory`` sous
``[http]``. Si ce dossier ne peut pas être utilisé, Meepearl le dit dans les journaux au
démarrage et se rabat sur ``/tmp`` ; là où ``/tmp`` est tenu en mémoire, il y a peu de place.

Le même code avec l'erreur 500 veut dire que le fichier est bien arrivé et que le
disque USB que voit l'imprimante, où les fichiers sont enregistrés, n'avait pas
la place pour lui : voir :ref:`help-make-room`.

Un dossier ne peut pas être créé (erreur 400, ``folder_too_deep``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Les dossiers peuvent être imbriqués sur 16 niveaux. Créez le dossier plus haut.

Les dossiers imbriqués plus profondément, mis sur le disque USB par d'autres moyens,
sont laissés tels quels. Au-delà de 64 niveaux, Meepearl ne regarde plus dedans :
les fichiers qui s'y trouvent ne sont pas lus à l'avance au démarrage, et un
dossier qui contient une telle chaîne ne peut pas être supprimé depuis un
trancheur.

.. _help-not-printable:

Un fichier est dans la liste mais ne peut pas être imprimé
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl lit chaque fichier avant que la page web propose de l'imprimer. Un
fichier qu'il ne comprend pas reste dans la liste sans l'action d'impression, de
sorte qu'on peut quand même le supprimer. La cause habituelle est un transfert
qui s'est arrêté en route : le début du fichier est là, les dernières couches
non, et l'impression s'arrêterait à mi-chemin. Envoyez de nouveau le fichier
depuis le trancheur.

Un fichier dont le nom, ou celui de son dossier, contient une apostrophe est listé
de la même façon : l'imprimante ne peut pas recevoir ce nom. La page refuse ces
noms, mais un fichier peut arriver autrement, par exemple par :doc:`le dossier
partagé <network-folder>`. Renommez-le.

Les autres causes sont un fichier endommagé sur le disque USB, et un fichier fait par
une version de trancheur dont Meepearl ne connaît pas encore le format. La raison
est dans les journaux, à la fin d'une ligne qui contient ``Could not read``,
écrite quand le fichier est lu pour la première fois :

.. code-block:: shell-session

   $ sudo journalctl -u meepearl.service | grep "Could not read .*: "

La ligne est écrite une fois pour chaque version du fichier. Si elle n'est plus
dans les journaux, redémarrez Meepearl ou envoyez de nouveau le fichier.

La vérification est celle de la page web : une impression demandée par d'autres
moyens, depuis un trancheur ou l'écran de l'imprimante, est lancée comme avant.

Si un fichier qui s'imprime correctement depuis l'écran de l'imprimante est listé
ainsi, signalez-le, avec cette ligne.

Interrogée sur les détails d'un tel fichier, l'API web répond 422 avec le code
``file_unreadable`` ; elle fait de même pour l'aperçu quand l'image elle-même est
absente ou endommagée.

Impression
----------

Une impression ne peut pas être lancée (erreur 409)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl ne lance pas d'impression tant que l'imprimante en signale une qui
démarre, est en cours ou est en pause. Attendez qu'elle finisse, ou arrêtez-la
d'abord. L'API web répond 409 avec le code ``print_in_progress``.

Il en va de même pendant la demi-minute qui suit le lancement d'une impression
par Meepearl, jusqu'à ce que l'imprimante signale cette impression, ce qui
empêche aussi un double clic d'en lancer deux. Il n'y a alors rien à arrêter :
réessayez une demi-minute plus tard. Cela vaut aussi quand l'imprimante a refusé
la première impression après avoir sélectionné son fichier, car Meepearl ne peut
pas la distinguer d'une impression sur le point de commencer. L'API web répond
409 avec le code ``print_just_started``.

Dans les deux cas, UVtools reçoit une erreur 409, et un trancheur qui utilise
SDCP apprend que l'imprimante est occupée.

Le journal dit « File is not existed or empty »
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Quand vous lancez une impression, la page dit « L'imprimante n'a pas accepté la
commande. Vérifiez qu'elle est allumée et bien reliée, par son câble ou par le
réseau. », et le journal (``sudo journalctl -u meepearl.service``) contient « File is not
existed or empty » (le fichier n'existe pas ou est vide) : l'imprimante n'a pas
trouvé le fichier sur son disque, ou n'y a rien trouvé. Vérifiez que le fichier
est dans la liste, envoyez-le de nouveau depuis le trancheur, puis relancez
l'impression. Si l'imprimante ne trouve aucun des fichiers, voir « Disk init
fail » plus haut.

Une impression s'arrête avant la fin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

La cause habituelle est un fichier dont le transfert s'est arrêté en route : voir
« Un fichier est dans la liste mais ne peut pas être imprimé » plus haut, et
envoyez de nouveau le fichier. Si le même fichier s'arrête encore, regardez le
journal (voir `Autres problèmes`_).

La page d'accueil montre l'avancement mais pas le nombre de couches
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Quand une impression a été lancée depuis l'écran de l'imprimante avec un fichier
que Meepearl ne trouve pas ou ne peut pas lire, la page d'accueil montre quand
même l'état et un chiffre d'avancement calculé d'après la quantité du fichier que
l'imprimante a lue. Les numéros de couche et le temps restant demandent le
fichier lui-même : ils sont donc omis.

Clés d'accès et connexion
-------------------------

Pour savoir comment elles fonctionnent, voir :ref:`Clés d'accès`.

Le bouton « Utiliser une clé d'accès » n'est pas affiché
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le bouton ne s'affiche que lorsqu'un mot de passe est choisi, que Meepearl garde
au moins une clé d'accès, que la page est ouverte au nom public de Meepearl, et
que le navigateur peut se connecter avec une clé. Vérifiez chaque point :

* **Aucune clé n'est encore gardée**, ou Meepearl n'a pas pu utiliser son fichier
  de clés. Connectez-vous avec le mot de passe et regardez sous **Réglages**, **Accès**,
  **Clés d'accès**. Si la liste dit « Aucune clé d'accès pour le moment. » alors
  que vous avez ajouté des clés, voir « Quand Meepearl ne peut pas utiliser son
  fichier de clés » dans :ref:`Clés d'accès`.
* **La page est ouverte à une autre adresse** que le nom public (``public_name``
  sous ``[internet]``), une adresse IP par exemple. Ouvrez la page au nom public.
  Là où la box écoute sur un autre port que 443, l'adresse le contient
  (``public_port``). Derrière un relais, le relais doit transmettre le nom public
  à Meepearl (voir :doc:`internet`).
* **Le navigateur ne le peut pas** : utilisez-en un autre.

Là où seules les clés d'accès sont acceptées (voir l'entrée suivante), l'écran de
connexion dit de laquelle il s'agit : « Aucune clé d'accès n'est utilisable pour
l'instant : connectez-vous depuis le réseau local. », « Ouvrez Meepearl à son nom
public pour vous connecter avec une clé d'accès, ou connectez-vous depuis le
réseau local. » ou « Ce navigateur ne peut pas utiliser de clés d'accès :
utilisez-en un autre, ou connectez-vous depuis le réseau local. »

« Depuis Internet, vous ne pouvez vous connecter à Meepearl qu'avec une clé d'accès. » (erreur 403, ``passkeys_only``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

« Clés d'accès seules depuis Internet » est activé : le mot de passe et le code à
usage unique sont refusés depuis Internet. Connectez-vous avec une clé d'accès,
ou depuis le réseau local avec le mot de passe. Pour pouvoir de nouveau utiliser
le mot de passe depuis l'extérieur, connectez-vous depuis le réseau local et
désactivez le réglage, sous **Réglages**, **Accès**, **Clés d'accès**. Seulement s'il ne
reste aucun moyen de se connecter, ``sudo meepearl reset-passkeys`` sur le
Raspberry Pi qui fait tourner Meepearl le désactive et supprime toutes les clés.
Cela abaisse la protection et n'est que rarement la seule issue : depuis chez
vous, le mot de passe fonctionne toujours, et la marche à suivre après un
téléphone perdu est dans :ref:`Téléphone perdu`.

« Cette clé d'accès n'a pas été acceptée. » (erreur 401, ``passkey_refused``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl dit la même chose quelle que soit la raison ; le journal la donne
(``journalctl -u meepearl``). Les raisons habituelles : la clé a été supprimée
de la liste de Meepearl, elle est pour un autre Meepearl, ou la page est ouverte à
un port qui n'est ni ``public_port`` ni celui sur lequel Meepearl sert le HTTPS
(voir :doc:`internet`). Connectez-vous autrement, regardez la liste sous
**Réglages**, **Accès**, **Clés d'accès**, et ajoutez de nouveau la clé si elle n'y est pas.
La page ajoute une phrase à chaque refus de ce genre, quelle que soit la raison :
« Si cet appareil ne détient aucune clé d'accès pour ce Meepearl, utilisez le mot
de passe ou un autre appareil. » là où le mot de passe peut servir, et « Si cet
appareil ne détient aucune clé d'accès pour ce Meepearl, utilisez un autre
appareil, ou connectez-vous depuis le réseau local. » là où il ne le peut pas.
C'est une piste, pas le diagnostic.

« Cette connexion a pris trop de temps, ou a déjà servi. Recommencez. » (erreur
409, ``passkey_sign_in_expired``) demande seulement d'appuyer de nouveau sur le
bouton.

Après trop de connexions échouées depuis Internet, le bouton **Utiliser une clé d'accès** dit
« Trop de connexions refusées depuis Internet : la connexion y est fermée pour l'instant.
Réessayez plus tard, ou connectez-vous depuis le réseau local. » (le formulaire du mot de passe
le dit avec ses propres mots : voir :doc:`internet`).

« Le compteur de cette clé d'accès a reculé : il en existe peut-être une copie.
Connectez-vous autrement, supprimez-la dans les réglages et enregistrez-la à
nouveau. » (erreur 401, ``passkey_copied``) est ce qu'il dit : voir
:ref:`Les clés d'accès dans le journal des connexions`.

Une clé d'accès ne peut pas être ajoutée
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Sous **Réglages**, **Accès**, **Clés d'accès**, la page dit pourquoi :

* « Pour ajouter une clé d'accès, il faut un nom public pour Meepearl, avec un
  certificat que les navigateurs acceptent. Une seule commande met les deux en
  place. » Tapez le nom : la page écrit la commande (voir
  :ref:`Un certificat de Let's Encrypt`). Si vous avez déjà un certificat pour un
  nom, réglez vous-même ``public_name`` dans ``config.toml`` et redémarrez Meepearl.
* Sous **Ce qui est prêt**, un certificat que les navigateurs n'acceptent pas, ou qui
  aurait dû être renouvelé : lancez la commande que la page écrit, avec le même
  fournisseur DNS que la première fois.
* Sous **Ce qui est prêt**, un nom qui « ne mène encore nulle part » ou qui « mène
  ailleurs qu'à cet ordinateur » : dans le DNS de votre réseau local, faites-le mener à
  l'adresse que donne la page. Si la box envoie le nom à Meepearl depuis Internet,
  « ailleurs » est normal.
* « Pour ajouter une clé d'accès, ouvrez cette page à l'adresse » suivie d'une
  adresse, qui est un lien : ouvrez la page là, puis revenez. L'adresse contient
  le port là où ``public_port`` n'est pas 443. Si elle ne s'ouvre pas, voir
  « L'adresse que donne la page ne s'ouvre pas », plus bas.
* « Cette page est ouverte en HTTP simple. Les navigateurs ne créent de clés
  d'accès que sur une page ouverte en HTTPS. »
* « Ce navigateur ne peut pas créer de clés d'accès. Ouvrez cette page dans un
  autre navigateur pour en ajouter une. »

Après un appui sur **Ajouter une clé d'accès**, la page peut dire « Opération annulée, refusée
par le navigateur, ou l'appareil a mis trop de temps. Si le navigateur a affiché un
avertissement de certificat pour cette page, aucune clé d'accès ne peut y être créée. » Après
un avertissement de certificat, donnez à Meepearl un certificat pour son nom public (voir
:doc:`https`). Et aussi :

* « Cet appareil détient déjà une clé d'accès pour Meepearl. » Elle est déjà dans
  la liste. Pour en créer une nouvelle sur cet appareil, supprimez d'abord
  l'ancienne de la liste.
* « L'appareil n'a pas vérifié qui était là (empreinte, visage ou code).
  Utilisez-en un qui le fait, ou activez son verrouillage. » L'appareil n'a pas de
  verrou configuré, ou c'est une ancienne clé de sécurité qui n'en a pas.
* « Cet appareil crée un type de clé que Meepearl n'accepte pas. Essayez-en un
  autre. »
* « Vous avez 10 clés d'accès, le maximum. Supprimez-en une pour en ajouter une
  autre. »
* « Cette clé d'accès n'est plus en cours de création : cela a pris trop de temps,
  ou quelque chose a changé entre-temps. Recommencez. » L'appareil n'a pas été
  utilisé dans les trois minutes qui ont suivi l'appui sur « Ajouter une clé
  d'accès » : appuyez de nouveau sur le bouton.

L'adresse que donne la page ne s'ouvre pas
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

L'adresse sous « Pour ajouter une clé d'accès, ouvrez cette page à l'adresse » est
faite de ``public_name`` et de ``public_port`` (voir :doc:`internet`). Si le
navigateur ne peut pas l'atteindre, vérifiez que ``public_port`` est bien le port
sur lequel la box écoute. Si la box transmet la connexion à un autre port du
Raspberry Pi de Meepearl, la page donne quand même le port de la box, qui est celui
qui fonctionne depuis l'extérieur. Certaines box ne répondent pas à un ordinateur
de la maison qui appelle le nom public de la maison : depuis chez vous, l'adresse
ne s'ouvre pas même quand elle est juste. Ouvrez-la plutôt depuis l'extérieur de
la maison (un téléphone en données mobiles), connectez-vous avec le mot de passe
et le code à usage unique (il faut l'avoir configuré d'abord, chez vous), et
ajoutez la clé là.

Quand le navigateur a créé la clé à une adresse que Meepearl n'attend pas, la page
dit « La clé d'accès a été créée à une autre adresse que celle que Meepearl
attend : son nom public, avec le port réglé dans public_port. Ouvrez la page à
cette adresse, ou réglez public_port, sous [internet] dans la configuration de
Meepearl, sur le port qu'écoute le routeur, redémarrez Meepearl, puis
recommencez. » La raison habituelle est ce port : voir :doc:`internet`. La page
donne alors l'adresse que Meepearl attend, sous forme de lien. Si elle ne s'ouvre
pas, le port en est la raison : réglez ``public_port``, redémarrez Meepearl, et
ajoutez de nouveau la clé depuis l'adresse que vous avez utilisée.

« … was left alone: it belongs to another account. » (ou « … it is reached through a link. ») après une commande du terminal
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Affiché par ``meepearl set-password``, ``set-code``, ``reset-password``, ``reset-code`` ou
``reset-passkeys`` pour le dossier de secours (``~/.meepearl/state``, utilisé seulement par un
Meepearl lancé à la main), quand il est atteint par un lien ou appartient à un autre compte. La
commande n'y regarde pas et n'en supprime rien, et se termine en échec (code 1, ce qui ne
compte que pour les scripts), même si tout le reste a été fait.

Regardez dans ce dossier. Si les fichiers de Meepearl s'y trouvent (``password``,
``one-time-code``, ``access-keys``, ``access-keys.unreadable``, ``access-keys-only``,
``session.key``, ``https-key.pem``, ``home_assistant.json``, ``mqtt.json``, ``robots.json``,
``homekit.keys``, ``app-keys.json``, ``cameras.json``, ``settings.json``), supprimez-les à la main : ils peuvent
contenir un mot de passe ou un autre secret. Les autres fichiers qui s'y trouvent
(``sign-ins``, ``signed-out.json``, ``sdcp_history.json``) ne font aucun mal et peuvent aussi
être supprimés.

Si c'est un lien que vous avez fait pour garder les affaires de Meepearl ailleurs, nommez
plutôt le vrai dossier sous ``[state]`` dans ``config.toml`` : Meepearl ne suit pas les liens.
Sinon, supprimez le lien lui-même, pas ce vers quoi il mène : ``rm`` suivi de son nom, sans
``/`` à la fin (par exemple ``rm /home/you/.meepearl/state``). Là où la commande dit aussi
« Everything else was done: only that folder was not touched. » (tout le reste a été fait :
seul ce dossier n'a pas été touché), rien de plus n'est nécessaire. Pour le dossier que
Meepearl lit, la commande dit plutôt pourquoi sa page est fermée et ce qu'il faut faire. Voir
:ref:`Quand une commande laisse un dossier intact`.

« La connexion depuis Internet avec le mot de passe est fermée, après trop de tentatives échouées… » à la connexion depuis Internet (erreur 403, ``code_locked``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le message entier est « La connexion depuis Internet avec le mot de passe est fermée, après
trop de tentatives échouées, jusqu'à ce que quelqu'un se connecte depuis le réseau local. Une
clé d'accès permet toujours de se connecter ; les autres moyens d'en sortir sont dans la
documentation, rubrique Dépannage. » La page n'en dit pas plus à un inconnu ; le journal des
connexions le dit (« Bon mot de passe, mauvais code à usage unique »). Dix codes à usage unique
erronés ont été envoyés avec le bon mot de passe, sans connexion entre-temps : ce sont soit les
erreurs du propriétaire lui-même (un code mal saisi, ou utilisé une seconde fois), soit
quelqu'un qui connaît le mot de passe. L'un de ces gestes rouvre cette connexion :

* connectez-vous depuis le réseau local (chez vous) ;
* remplacez le mot de passe autrement que depuis Internet : changez-le dans la
  page chez vous, ou lancez ``sudo meepearl set-password`` dans un terminal
  (``sudo meepearl reset-password`` fonctionne aussi, mais le nouveau mot de passe
  est alors choisi depuis le réseau local) ;
* configurez un nouveau code à usage unique depuis un terminal : ``sudo meepearl
  reset-code``, puis ``sudo meepearl set-code``.

Entre-temps, une clé d'accès permet toujours de se connecter depuis Internet. Si
les mauvais codes n'étaient pas les vôtres, changez le mot de passe : celui qui
les a envoyés le connaissait. Voir aussi :doc:`internet`.

« C'est la dernière clé d'accès… » quand on en supprime une (erreur 409, ``passkeys_only_last_key``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le message entier est « C'est la dernière clé d'accès, et depuis Internet seules les clés
d'accès permettent de se connecter. Désactivez d'abord cette option, ou ajoutez une autre
clé. » Tant que « Clés d'accès seules depuis Internet » est activé, la dernière clé ne peut pas
être supprimée : plus personne ne pourrait ensuite se connecter depuis Internet.

« L'ordinateur qui fait tourner Meepearl n'a pas accepté la commande. » (erreur 503, ``host_command_refused``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Cela s'affiche quand on éteint ou redémarre le Raspberry Pi depuis la page :
Meepearl n'a peut-être pas le droit de le faire. Sur une installation faite avec
le paquet, le compte sous lequel Meepearl tourne reçoit le droit d'arrêter et de
redémarrer le Raspberry Pi par une règle de ``polkit`` : vérifiez donc qu'elle
est là et que ``polkit`` tourne :

.. code-block:: shell-session

   $ systemctl status polkit
   $ ls /usr/share/polkit-1/rules.d/50-meepearl.rules

Si ``polkit`` n'est pas installé, installez-le (``sudo apt install polkitd``,
``sudo dnf install polkit``) et réessayez. Là où Meepearl est lancé autrement que
par le service du paquet, son compte n'a pas ce droit : éteignez le Raspberry Pi
depuis un terminal. Depuis Internet, les boutons restent refusés sauf si
``host_commands = true`` est réglé sous ``[internet]`` ; voir :doc:`internet`.

Le certificat de Let's Encrypt n'a pas été obtenu ou renouvelé
---------------------------------------------------------------

Il s'agit du certificat qu'obtient ``sudo meepearl-setup-pi --only certificate``
(voir :ref:`Un certificat de Let's Encrypt`). Regardez d'abord ce que le programme
a dit, puis le journal du renouvellement et la copie de la dernière sortie de
lego :

.. code-block:: shell-session

   $ journalctl -u meepearl-acme-renew
   $ sudo cat /var/lib/meepearl-acme/last.log

Le programme termine son message par une ligne qui dit ce qu'il comprend de la
sortie. Voici ces lignes, et ce qu'il faut faire :

- « Let's Encrypt asks to wait before trying again: see the time in the lines above. » (Let's
  Encrypt demande d'attendre avant de réessayer : voir l'heure dans les lignes qui précèdent.)
  Attendez jusque-là, et relancez la même commande.
- « A CAA record of the domain does not allow Let's Encrypt. » (un enregistrement CAA du
  domaine n'autorise pas Let's Encrypt.) Changez cet enregistrement chez votre fournisseur DNS.
- « Let's Encrypt did not find the right record in the DNS: the DNS provider can be slow to
  show it. Run the same command again later. » (Let's Encrypt n'a pas trouvé le bon
  enregistrement dans le DNS : le fournisseur DNS peut être lent à l'afficher. Relancez la même
  commande plus tard.) L'enregistrement qui prouve le nom a été créé, mais Let's Encrypt ne l'a
  pas encore vu. Attendez quelques minutes.
- « The DNS record was not seen in time: the DNS provider can be slow. Run the same command
  again later. » (l'enregistrement DNS n'a pas été vu à temps : le fournisseur DNS peut être
  lent. Relancez la même commande plus tard.) Prouver le nom par le DNS peut prendre jusqu'à
  dix minutes, et un fournisseur est parfois plus lent que cela.
- « The DNS provider may have refused the login or password: check them on its site. To type
  them again, delete the files in /etc/meepearl-acme/credentials, then run the set-up again. »
  (le fournisseur DNS a peut-être refusé l'identifiant ou le mot de passe : vérifiez-les sur
  son site. Pour les taper de nouveau, supprimez les fichiers de
  /etc/meepearl-acme/credentials, puis relancez l'installation.) Ne supprimez les fichiers que
  si l'identifiant ou le mot de passe est faux : la commande d'installation les redemande
  alors.
- « The lines above say why. » (les lignes qui précèdent disent pourquoi.) Aucune autre ligne
  ne convient : la raison est dans la sortie de lego, juste au-dessus.

Le script d'installation fait un essai avec le service de test de Let's Encrypt
avant le vrai certificat. Si l'essai n'a pas fonctionné, rien n'a été mis en
place et Meepearl garde le certificat qu'il avait, et les réglages du
renouvellement sont remis comme ils étaient. Relancez la commande une fois la
cause traitée : ce qui a été gardé (lego) n'est pas redemandé. Un identifiant et
un mot de passe avec lesquels aucun essai n'a encore réussi ne sont pas gardés
quand l'essai échoue : la commande les redemande. Un identifiant ou un mot de
passe nouveau, ou un autre fournisseur DNS, est essayé aussitôt avec le service
de test, même quand un certificat est déjà en place.

La partie pare-feu du script d'installation a été refusée ou ne tient pas
-------------------------------------------------------------------------

Il s'agit de ``sudo meepearl-setup-pi --only firewall``, décrit sous :ref:`Un
pare-feu pour Internet`. Quand le script refuse avant d'avoir rien changé, il le
dit, et rien n'a été changé.

« A connection is open from… »
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le message entier nomme une adresse, et dit que le pare-feu la limiterait à la
page de Meepearl : « new connections from there would be refused » (les
nouvelles connexions venant de là seraient refusées). Il y a trois cas :

- C'est votre propre session depuis chez vous, et elle est venue par l'adresse
  IPv6 d'Internet du Raspberry Pi. Ouvrez une nouvelle session par l'adresse
  locale, par exemple ``ssh -4 pi@192.168.1.20``, et relancez la commande depuis
  là.
- C'est un autre réseau à vous, comme un VPN. Ajoutez-le sous ``[internet]
  local_networks`` dans ``/etc/meepearl/config.toml``, et relancez la commande.
- Elle n'est pas à vous : c'est un visiteur venu d'Internet. Ne l'ajoutez pas :
  attendez que la connexion se soit fermée, ou fermez la redirection de ce port
  sur la box, puis relancez la commande.

« Another firewall manager (…) is in charge on this computer »
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le message dit qu'un autre gestionnaire de pare-feu s'occupe de ce Raspberry Pi :
ufw est activé, ou firewalld tourne. Le script vous demande d'y ajouter plutôt la
règle de Meepearl : il ne met pas un second pare-feu à côté.

« nftables is not installed »
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le script dit « nftables is not installed: sudo apt install nftables, then run
this again. » (nftables n'est pas installé : installez-le avec sudo apt install
nftables, puis relancez ceci). Faites-le :

.. code-block:: shell-session

   $ sudo apt install nftables

« No trial is waiting to be confirmed »
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Vous avez lancé ``sudo meepearl-setup-pi --only firewall --confirm`` alors
qu'aucun essai n'attendait : les 5 minutes sont écoulées, le Raspberry Pi a été
redémarré, ou aucun essai n'a été lancé. Le script dit « the firewall is not
kept » (le pare-feu n'est pas gardé). Relancez la partie pare-feu, et confirmez-la
depuis une nouvelle session avant la fin des 5 minutes :

.. code-block:: shell-session

   $ sudo meepearl-setup-pi --only firewall

Là où le script dit « The firewall is already kept: nothing waits to be
confirmed. » (le pare-feu est déjà gardé : rien n'attend d'être confirmé), le
pare-feu a été confirmé auparavant : il n'y a rien de plus à faire.

« The 5-minute timer could not be started »
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le message entier est « The 5-minute timer could not be started: the firewall
was not loaded. » (le minuteur de cinq minutes n'a pas pu être lancé : le
pare-feu n'a pas été chargé). Sans ce minuteur, aucun essai n'est fait. Si vous
aviez déjà gardé un pare-feu, le script l'a retiré avant cette étape, et le
dit : « The firewall you had kept is off now: run this again to put it
back. » (le pare-feu que vous aviez gardé est maintenant retiré : relancez la
commande pour le remettre). Relancer la commande ne fait qu'un nouvel essai : tant que vous ne
l'avez pas confirmé depuis une nouvelle session, aucun pare-feu de Meepearl ne
vous protège. Si le minuteur d'un essai précédent est en travers, le script
donne la commande pour l'effacer :

.. code-block:: shell-session

   $ sudo systemctl reset-failed meepearl-firewall-undo.timer

Relancez ensuite la partie pare-feu, et confirmez-la depuis une nouvelle session
avant la fin des 5 minutes.

Le pare-feu est gardé mais n'est pas chargé
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``meepearl check-internet`` dit « to do: the firewall is kept but not loaded: sudo
systemctl restart meepearl-firewall.service and see: journalctl -u
meepearl-firewall.service » (à faire : le pare-feu est gardé mais n'est pas
chargé : redémarrez le service du pare-feu et consultez son journal). Faites les
deux :

.. code-block:: shell-session

   $ sudo systemctl restart meepearl-firewall.service
   $ journalctl -u meepearl-firewall.service

Le journal donne la raison. Vérifiez aussi les entrées sous ``[internet]`` dans
``/etc/meepearl/config.toml`` : chacune est une adresse ou un réseau.

Un programme chez vous se bloque ou est refusé quand il utilise le nom du Raspberry Pi
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le programme a joint le Raspberry Pi par son adresse IPv6 d'Internet, que le
pare-feu traite comme Internet : seule la page de Meepearl y répond, et tout le
reste est refusé aussitôt. La plupart des programmes essaient alors tout seuls
l'adresse locale. Pour un programme qui ne le fait pas, utilisez l'adresse locale
(par exemple ``ssh -4 pi@192.168.1.20``). Ne déclarez le réseau IPv6 de la maison
sous ``[internet] local_networks`` que si votre fournisseur vous donne un préfixe
qui ne change jamais, et alors seulement votre propre /64 : un préfixe qui change
serait plus tard celui de quelqu'un d'autre. Relancez ensuite ``sudo
meepearl-setup-pi --only firewall``, et confirmez-le. Voir :doc:`internet`.

Demander de l'aide
------------------

Aucune assistance n'est fournie : un ticket est le bienvenu, mais peut rester sans réponse (voir la
note en haut de :doc:`install`).

Quand l'imprimante ne répond pas ou refuse un fichier, ouvrez **Réglages**, **Ordinateur**, et
allez à **Diagnostic** (la page d'accueil y renvoie quand l'imprimante ne répond pas ; voir
:doc:`screens`). Elle montre si le port série s'est ouvert, ce que l'imprimante a dit en
dernier, si l'alimentation est en sous-tension à cet instant (pour une baisse pendant une
impression, voir :ref:`help-under-voltage`), et la place libre.

**Télécharger le rapport** enregistre la même chose dans un fichier texte, en anglais
quelle que soit la langue de la page, à joindre à une demande d'aide. Il contient la
version de Meepearl ; le modèle, le système et le noyau de l'ordinateur, et la version de
Python ; le port série, sa vitesse et la façon dont son ouverture s'est passée ; ce que
l'imprimante a été vue faire en dernier et son micrologiciel, quand ils sont connus ; la
place libre ; les dernières commandes envoyées à l'imprimante, avec ses réponses ; et les
derniers problèmes notés par Meepearl.

Il ne contient jamais le mot de passe, un code à usage unique ou une clé d'accès ; le nom
que Meepearl a sur Internet, le nom affiché pour l'imprimante ou les noms autorisés sous
``[http]`` ; une adresse quelle qu'elle soit, le nom de l'ordinateur ou les dossiers des
fichiers ; ni le nom d'un fichier : pour une commande, le rapport n'en donne que le
genre et la longueur, comme dans ``M23 <file .ctb, 37 chars, in a folder>`` ; pour une
réponse qui n'est pas une des réponses habituelles de l'imprimante, que son début, s'il
est connu, et sa longueur, comme dans ``ok ... (37 chars)``.

Le rapport n'est donné que sur le réseau local : depuis Internet, il est refusé
(``local_network_only``). Le lire n'envoie rien à l'imprimante tant que Meepearl sait
qu'une impression est en cours, ou sans état récent de l'imprimante. Si le rapport ne
suffit pas, voir :ref:`Autres problèmes` pour demander sur GitHub, en le joignant.

Autres problèmes
----------------

Si votre problème n'est pas décrit plus haut, cherchez des indices dans le
journal de Meepearl :

.. code-block:: shell-session

   $ sudo journalctl -u meepearl.service

Regardez aussi s'il y a des erreurs dans les messages du noyau Linux :

.. code-block:: shell-session

   $ sudo dmesg

Si rien de tout cela n'aide, reprenez le :doc:`guide d'installation <requirements>`, puis
`ouvrez un ticket sur GitHub <https://github.com/jpreculeau/meepearl/issues/new/choose>`_ en
joignant le rapport décrit sous :ref:`Demander de l'aide`.
