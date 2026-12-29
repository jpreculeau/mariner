Impression en réseau
====================

Meepearl peut recevoir des fichiers et des commandes d'un trancheur, par le
réseau. Vous envoyez ainsi un modèle tranché, depuis votre ordinateur,
directement à l'imprimante, sans ouvrir l'interface web de Meepearl.

Cette fonction repose sur des **fournisseurs** : chaque outil pris en charge a
ses propres adresses, qui parlent le protocole que cet outil attend. Un
fournisseur ajoute soit des adresses au port web de Meepearl lui-même, soit ses
propres points d'écoute quand le protocole impose ses ports. Les deux
fournisseurs sont activés par défaut. Vous pouvez désactiver l'un ou l'autre dans la
page, sous **Réglages**, **Fichiers**, **Trancheurs**, ou dans
``/etc/mariner/config.toml`` ; Meepearl doit ensuite être redémarré. Ce qui a été choisi
dans la page passe avant le fichier :

.. code-block:: toml

   [uvtools]
   enabled = false

   [sdcp]
   enabled = false

Contrairement à l'interface web, les deux agissent sans le mot de passe de Meepearl,
que les trancheurs ne savent pas donner, pour quiconque les atteint sur le réseau
local : désactivez celui que vous n'utilisez pas. Depuis Internet, les deux
refusent.

.. contents:: Sur cette page
   :local:
   :depth: 2


Les fournisseurs pris en charge
-------------------------------

UVtools
~~~~~~~

`UVtools <https://github.com/sn4k3/UVtools>`_ est un utilitaire populaire pour
les imprimantes MSLA/DLP, qui sait envoyer des fichiers à des imprimantes
distantes. Meepearl expose un ensemble d'adresses auxquelles UVtools parle
directement.

Configurer UVtools
^^^^^^^^^^^^^^^^^^

1. Ouvrez **UVtools > Settings > Network** (les réglages du réseau d'UVtools).
2. Cliquez sur le bouton **+** pour ajouter une imprimante distante.
3. Remplissez les champs (leurs noms sont ceux d'UVtools, en anglais) :

   :Name: Le nom de votre choix (par exemple ``Meepearl``).
   :Host: L'adresse IP ou le nom du Raspberry Pi qui fait tourner Meepearl.
   :Port: Le port sur lequel Meepearl écoute : ``5000`` avec une installation
      par le paquet, comme le règle ``/etc/mariner/config.toml``, et ``5050``
      quand aucun fichier de configuration n'en fixe un.
   :Extensions: ``ctb;cbddlp;fdg;photon``

4. Réglez chaque opération comme dans le tableau ci-dessous.
5. Passez **Status** sur **Enabled** et cliquez sur **Save**.

.. list-table:: Correspondance des opérations d'UVtools
   :header-rows: 1
   :widths: 20 10 30

   * - Opération
     - Méthode
     - Chemin de la requête
   * - UploadFile
     - ``POST``
     - ``uvtools/upload/{0}``
   * - PrintFile
     - ``GET``
     - ``uvtools/print/{0}``
   * - DeleteFile
     - ``GET``
     - ``uvtools/delete/{0}``
   * - PausePrint
     - ``GET``
     - ``uvtools/pause``
   * - ResumePrint
     - ``GET``
     - ``uvtools/resume``
   * - StopPrint
     - ``GET``
     - ``uvtools/stop``
   * - GetFiles
     - ``GET``
     - ``uvtools/files``
   * - PrintStatus
     - ``GET``
     - ``uvtools/status``
   * - PrinterInfo
     - ``GET``
     - ``uvtools/info``

``{0}`` est un espace réservé qu'UVtools remplace par le nom du fichier au
moment de la requête.

.. note::
   ``PUT`` fonctionne aussi pour UploadFile, si vous le préférez. Les chemins
   PausePrint, ResumePrint et StopPrint acceptent en option un ``/{0}`` final
   (par exemple ``uvtools/pause/{0}``) ; le nom du fichier est accepté, mais
   ignoré pour ces opérations.

L'utiliser
^^^^^^^^^^

Une fois UVtools configuré, ouvrez un fichier tranché et choisissez **File >
Send To > <nom de votre imprimante>**. UVtools envoie le fichier directement
dans le dossier des fichiers de Meepearl. Maintenez la touche **Shift** (Maj)
enfoncée en cliquant sur l'élément de menu pour envoyer le fichier *et* lancer
aussitôt l'impression.

Vous pouvez aussi utiliser les autres opérations (pause, reprise, arrêt) depuis
le même menu pendant une impression.


SDCP (Lychee, ChiTuBox)
~~~~~~~~~~~~~~~~~~~~~~~

SDCP (Smart Device Control Protocol) est le protocole que parlent nativement
les cartes contrôleurs ChiTu capables de réseau. Meepearl met en œuvre le côté
appareil de **SDCP v3.0.0** : les clients qui le prennent en charge (Lychee
Slicer et ChiTuBox entre autres) découvrent et pilotent Meepearl comme si l'imprimante avait le
réseau intégré.

Il n'y a rien à configurer dans le client : il trouve l'imprimante en émettant
une diffusion sur le réseau local. Tranchez, utilisez dans le client sa fonction
d'envoi vers l'imprimante, puis choisissez l'imprimante par son nom.

:ref:`Impression par SDCP` détaille ce parcours dans Lychee Slicer, ChiTuBox et
DragonFruit Slicer, avec des captures d'écran de chaque étape.

Ce que Meepearl offre
^^^^^^^^^^^^^^^^^^^^^

* **Découverte** : Meepearl répond à la diffusion UDP ``M99999`` sur le port 3000
  avec son nom, son modèle et l'identifiant de sa carte contrôleur.
* **Canal de commande** : un WebSocket sur le port 3030, à ``/websocket``, qui
  porte les commandes, l'état en direct et les attributs de l'imprimante.
* **Transfert de fichiers** : des envois par morceaux en HTTP sur le port 3030,
  vérifiés avec le MD5 que le client envoie.

Commandes prises en charge
^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 12 40

   * - Cmd
     - Opération
   * - 0 / 1
     - Rafraîchir l'état / les attributs
   * - 128
     - Lancer l'impression
   * - 129 / 130 / 131
     - Mettre en pause / arrêter / reprendre l'impression
   * - 192
     - Changer le nom de l'imprimante (valable jusqu'au redémarrage)
   * - 255
     - Interrompre un transfert de fichier en cours
   * - 258 / 259
     - Lister les fichiers / supprimer par lot
   * - 320 / 321
     - Historique des impressions et détail des tâches, avec les vignettes des
       modèles

Meepearl n'a ni vidéo ni time-lapse à donner par SDCP : le flux vidéo (386) répond
qu'il n'y a pas de caméra, et le time-lapse (387) répond par un échec. Les commandes
qui arrêtent l'alimentation en résine (132) et qui sautent le préchauffage (133) sont
acceptées, pour que les clients n'y voient pas un échec, mais ne font rien.

Historique des impressions
^^^^^^^^^^^^^^^^^^^^^^^^^^

Meepearl ne garde, de lui-même, aucune trace des impressions passées ; le fournisseur en
construit donc une en surveillant l'imprimante. Une tâche s'ouvre quand une
impression est vue pour la première fois en cours, et se ferme quand
l'imprimante redevient inactive. Chaque tâche porte l'aperçu du modèle que
Meepearl calcule déjà pour l'interface web, servi par le même port que le reste
du service : les clients qui montrent un historique des travaux affichent ainsi
l'image du modèle à côté.

L'historique est écrit sur le disque en JSON et limité aux entrées les plus
récentes : il survit donc à un redémarrage sans grossir sans limite.

Deux choses découlent d'un historique fondé sur l'observation :

* Meepearl regarde l'imprimante toutes les quelques secondes, qu'un client soit
  connecté ou non, que la page soit ouverte ou non (voir ``[follow]`` dans
  :doc:`configuration`) : une impression est donc enregistrée du début à la fin.
  Celle qui s'est déroulée pendant que Meepearl était éteint ne l'est pas.
* Une impression arrêtée depuis Meepearl ou depuis un client est enregistrée
  comme arrêtée. Celle qui est arrêtée sur l'écran de l'imprimante ne se
  distingue pas, par la liaison série, d'une impression terminée : une tâche qui a
  atteint ses toutes dernières couches est enregistrée comme terminée, et toute
  tâche finie plus tôt comme arrêtée. Si cela ne peut pas se savoir, par exemple
  parce que l'imprimante n'a pas répondu pendant longtemps, la tâche ne dit ni
  l'un ni l'autre.

La vignette d'une tâche est laissée vide une fois son fichier supprimé, plutôt
que de pointer vers une adresse qui ne se chargerait pas.

.. note::
   Meepearl lit l'imprimante par une liaison série qui ne connaît pas les phases
   de montée et de descente que décrit SDCP : une impression en
   cours annonce donc toujours le sous-état ``EXPOSURING``. La progression par
   couche est tirée du fichier d'impression, comme l'affiche l'interface web.

Configuration
^^^^^^^^^^^^^

SDCP n'a besoin d'aucune configuration, mais chaque valeur peut être fixée dans
``config.toml``. Si le modèle de l'imprimante est choisi dans les réglages de la
page, sa marque, ses noms, sa résolution et son volume d'impression passent avant
ceux qui sont écrits ici :

.. code-block:: toml

   [sdcp]
   enabled = true            # set false to turn the provider off entirely
   brand_name = "CBD"
   machine_name = "Mars 3"   # defaults to printer.display_name
   internal_machine_name = ""  # model without the brand, for the client's picture
   optional_devices = []     # "x_motor", "rotate_motor" if fitted
   firmware_version = ""     # read from the printer when empty
   resolution = "1440x2560"  # derived from a sliced file when unset
   xyz_size = "68.04x120.96x150"
   mainboard_id = ""         # 16 hex chars; derived from the host when unset
   discovery_port = 3000
   server_port = 3030
   poll_interval_secs = 3.0
   history_enabled = true    # set false to record no print history
   history_limit = 50        # most recent tasks kept
   history_path = ""         # defaults into the state directory

Les commentaires du bloc sont en anglais. Ils disent, ligne après ligne :
mettre la première valeur à false désactive entièrement le fournisseur ; le nom
de modèle est par défaut le nom d'affichage de l'imprimante ; le nom de modèle sans
la marque sert au client à choisir l'image de l'imprimante ; les équipements en
option sont ceux dont la machine est munie ; la version du
micrologiciel est lue sur l'imprimante quand la valeur est vide ; la résolution
est tirée d'un fichier tranché quand elle n'est pas fixée ; l'identifiant de la
carte contrôleur compte seize caractères hexadécimaux et est tiré de
l'ordinateur qui fait tourner Meepearl quand il n'est pas fixé ; mettre la valeur de l'historique à false
n'enregistre aucun historique ; seules les tâches les plus récentes sont
gardées ; le chemin de l'historique est par défaut dans le dossier d'état.

.. note::
   L'historique est gardé avec ce que Meepearl garde d'un démarrage au suivant
   (``directory`` sous ``[state]``, ``/var/lib/mariner`` par défaut) : il
   survit donc à un redémarrage. Réglez ``history_path`` pour le garder
   ailleurs.

L'identifiant de la carte contrôleur est tiré de l'identifiant de machine
(machine-id) du Raspberry Pi qui fait tourner Meepearl, pour rester le même d'un redémarrage à l'autre : c'est
ce qui permet aux clients de se souvenir de l'imprimante. Fixez ``mainboard_id``
si vous avez besoin d'une valeur précise.

.. note::
   Les ports 3000 et 3030 sont fixés par le protocole : les clients les
   supposent, et la réponse de découverte ne porte aucun numéro de port. Si
   l'un des deux est déjà utilisé, Meepearl écrit une erreur dans son journal et
   continue de servir normalement l'interface web.

.. note::
   L'interrogation de l'état propre à SDCP ne tourne que pendant qu'un client est
   connecté. Elle partage la liaison série, et ce qui y est lu, avec l'interface
   web.


Comment cela fonctionne
-----------------------

Un fournisseur fait l'une de deux choses, selon ce que son protocole exige.

Les fournisseurs qui peuvent vivre sur le port web de Meepearl enregistrent un
*blueprint* Flask sous leur préfixe d'adresse (``/uvtools/``). Ceux dont le
protocole impose ses propres ports et ses propres transports, comme SDCP avec sa
découverte UDP et son WebSocket, lancent plutôt leurs propres points d'écoute
dans un fil d'exécution en arrière-plan. Dans les deux cas, le fournisseur
traduit entre le protocole extérieur et le code de Meepearl qui gère
l'imprimante et les fichiers.

Les adresses des fournisseurs sont exemptées de la protection CSRF, pour que des
clients HTTP sans interface puissent les appeler sans session de navigateur.

Les fichiers envoyés vont dans le même dossier que celui qu'utilise l'interface
web de Meepearl (``/mnt/usb_share`` par défaut) : ils apparaissent donc à la fois
dans la liste des fichiers de la page de Meepearl et sur le disque USB de l'imprimante.


Ajouter d'autres fournisseurs
-----------------------------

Le système de fournisseurs est fait pour être étendu. Pour prendre en charge un
nouvel outil, créez un module sous ``mariner/server/providers/``, dérivez
``NetworkPrintProvider`` et ajoutez une instance à la liste ``_providers`` de
``mariner/server/providers/__init__.py``.

Les méthodes à écrire dépendent du fonctionnement du protocole :

* **Des adresses sur le port web de Meepearl.** Écrivez ``register_routes()`` et
  ajoutez des règles au blueprint qu'on vous donne. Il est enregistré sous
  ``/<name>/``, exempté de CSRF et exclu automatiquement du repli de
  l'application monopage. Voir ``providers/uvtools.py``.
* **Vos propres points d'écoute.** Redéfinissez ``provides_http_routes`` pour
  qu'il renvoie ``False``, et écrivez ``start()``, appelée une fois depuis le
  point d'entrée du serveur. Voir ``providers/sdcp/``.

``start()`` n'est volontairement pas appelée à l'import : importer l'application
(dans des tests, ou sous un chargeur WSGI) ne lie donc jamais de port. Un
fournisseur qui n'arrive pas à démarrer est consigné dans le journal et ignoré,
au lieu d'entraîner le serveur avec lui.
