Impression par SDCP
===================

Meepearl parle **SDCP v3.0.0**, le protocole qu'utilisent les cartes contrôleurs
réseau ChiTu : les trancheurs et les gestionnaires d'imprimantes qui le
prennent en charge traitent donc Meepearl comme si l'imprimante avait le réseau
intégré. Vous tranchez, vous choisissez l'imprimante, et le fichier est sur la
machine : ni clé USB, ni interface web.

Cette page parcourt les clients qui ont été essayés avec Mariner 2, avec ses captures
d'écran de chaque étape. Le détail du protocole se trouve dans :ref:`Impression en
réseau`.

.. contents:: Sur cette page
   :local:
   :depth: 2


Avant de commencer
------------------

* Meepearl tourne et votre ordinateur peut l'atteindre. Le fournisseur SDCP est
  activé par défaut : il n'y a rien à activer.
* L'ordinateur qui fait tourner le trancheur et le Raspberry Pi qui fait
  tourner Meepearl sont sur le même sous-réseau, et le réseau laisse passer la
  diffusion UDP. La découverte envoie une diffusion ``M99999`` sur le port 3000 :
  un réseau d'invités, l'isolation des clients et des VLAN séparés cachent donc
  l'imprimante.
* Les ports 3000 (découverte) et 3030 (commandes et envois) sont libres. Le
  protocole les fixe. Si l'un des deux est pris, Meepearl écrit une erreur dans
  son journal au démarrage et continue de servir l'interface web. Si c'est le 3030, il
  n'y a pas de SDCP du tout ; si c'est le 3000, SDCP est servi, mais les clients ne
  trouvent pas l'imprimante tout seuls.

Les clients affichent l'imprimante sous le nom que Meepearl annonce, qui est par
défaut le nom d'affichage de l'imprimante. La marque, le modèle, la résolution
et le volume d'impression viennent du modèle choisi dans les réglages de la page, sinon
de ``config.toml``. Sans rien de configuré
et sans fichier tranché à mesurer, un client affiche des valeurs vides ou
nulles :

.. figure:: ../_static/sdcp/chitumanager-details-unconfigured.png
   :alt: Détails de l'imprimante avec une marque vide et un écran d'exposition de 0x0
   :align: center

   Rien n'est encore fixé dans ``config.toml`` : la marque est vide et l'écran
   annonce 0x0.

Choisissez le modèle de votre imprimante dans la page (**Réglages**, **Imprimante**), et
chaque client affiche les bonnes valeurs. Sans la page, fixez-les une fois dans
``config.toml`` :

.. code-block:: toml

   [sdcp]
   brand_name = "ELEGOO"
   machine_name = "Mars 3"
   resolution = "4098x2560"
   xyz_size = "143.43x89.6x175"

Voir :doc:`configuration` pour la liste complète des réglages SDCP.


Lychee Slicer
-------------

1. Ouvrez les réglages d'imprimante de votre machine et cliquez sur
   **Discover** (découvrir) à côté de **Ethernet/Wifi**.

   .. figure:: ../_static/sdcp/lychee-discover.png
      :alt: Réglages d'imprimante de Lychee, avec le réseau non configuré
      :align: center

2. Lychee trouve Meepearl et remplit le nom et l'adresse IP. Le panneau gagne les
   boutons **Upload a file** (envoyer un fichier) et **Upload and print**
   (envoyer et imprimer).

   .. figure:: ../_static/sdcp/lychee-connected.png
      :alt: Réglages d'imprimante de Lychee, avec l'imprimante connectée
      :align: center

3. Tranchez, puis utilisez **Send wirelessly to <printer>** (envoyer sans fil à
   l'imprimante) dans le panneau d'exportation. **Send** envoie le fichier ;
   **Send and Print** l'envoie et lance l'impression.

   .. figure:: ../_static/sdcp/lychee-send.png
      :alt: Le panneau d'exportation, avec le menu d'envoi sans fil ouvert
      :align: center

4. Lychee confirme ce qu'il a envoyé, avec le nom donné au fichier sur
   l'imprimante.

   .. figure:: ../_static/sdcp/lychee-sent.png
      :alt: Confirmation que le fichier a été envoyé à l'imprimante
      :align: center


ChiTuBox
--------

ChiTuBox parle aux imprimantes par **ChituManager**, qui est installé avec le
trancheur. Vous y ajoutez Meepearl une fois, puis vous envoyez depuis le
trancheur.

Ajouter l'imprimante
~~~~~~~~~~~~~~~~~~~~

1. Ouvrez ChituManager et choisissez **Manage** (gérer). Meepearl répond à la
   recherche sur le réseau local et apparaît sous **Add Printer** (ajouter une
   imprimante), avec son nom et son adresse IP.

   .. figure:: ../_static/sdcp/chitumanager-discover.png
      :alt: ChituManager qui liste l'imprimante découverte
      :align: center

2. Cliquez sur **Add Printer**. L'imprimante passe sous **Added Printer**
   (imprimante ajoutée), à droite.

   .. figure:: ../_static/sdcp/chitumanager-added.png
      :alt: Confirmation que l'imprimante a été ajoutée
      :align: center

3. Cliquez sur la tuile de l'imprimante pour voir ce que Meepearl annonce : la
   version du protocole, le micrologiciel, l'identifiant de la carte contrôleur
   comme numéro de série, la résolution de l'écran d'exposition et le volume
   d'impression.

   .. figure:: ../_static/sdcp/chitumanager-details.png
      :alt: Panneau de détails de l'imprimante, avec le protocole V3.0.0 et le volume d'impression
      :align: center

   Le numéro de série est l'identifiant de la carte contrôleur de Meepearl, tiré
   de l'identifiant de machine du Raspberry Pi : il reste le même d'un
   redémarrage à l'autre. C'est ce qui permet au client de se souvenir de
   l'imprimante.

Envoyer le fichier à l'imprimante
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

1. Tranchez comme d'habitude, puis ouvrez **Network Sending** (envoi par le
   réseau). Choisissez l'imprimante et cliquez sur **Send** (envoyer).

   .. figure:: ../_static/sdcp/chitubox-network-sending.png
      :alt: La fenêtre Network Sending, avec l'imprimante choisie
      :align: center

2. Le transfert se fait par morceaux et est vérifié avec le MD5 que le client
   envoie. Quand il est terminé, la ligne affiche **completed** (terminé) et un
   bouton **Print** (imprimer) apparaît.

   .. figure:: ../_static/sdcp/chitubox-send-complete.png
      :alt: Transfert terminé, avec un bouton Print à côté de l'imprimante
      :align: center

3. **Print** demande une confirmation avant de lancer l'impression.

   .. figure:: ../_static/sdcp/chitubox-print-confirm.png
      :alt: Fenêtre de confirmation avant le lancement de l'impression
      :align: center

   .. warning::
      Rien sur l'imprimante ne vérifie que le plateau est propre et de niveau,
      ni que la cuve contient de la résine. Meepearl lance ce que le client lui
      demande de lancer : assurez-vous donc que la machine est prête avant de
      confirmer.

Suivre l'impression dans ChituManager
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

L'onglet **Printer** (imprimante) montre l'avancement pendant l'impression : le
pourcentage, la couche en cours sur le total, le temps écoulé et le temps
estimé, et des boutons pour mettre en pause ou arrêter. Tout cela vient de la
même liaison série que celle de l'interface web.

.. figure:: ../_static/sdcp/chitumanager-printing.png
   :alt: ChituManager montrant l'avancement de l'impression, le nombre de couches et les commandes
   :align: center

Pendant une impression, ChiTuBox montre l'imprimante comme **Busy** (occupée).
Meepearl, lui, accepte toujours un nouveau fichier envoyé par un client. À cause
de l'impression, il refuse seulement de remplacer le fichier en cours d'impression, ou tout fichier déjà présent
quand il ne peut pas savoir lequel est imprimé.

.. figure:: ../_static/sdcp/chitubox-printer-busy.png
   :alt: La fenêtre Network Sending, avec l'imprimante occupée
   :align: center

Les fichiers envoyés arrivent dans le même dossier que celui qu'utilise
l'interface web : ils apparaissent donc dans la liste des fichiers de Meepearl
et sur le disque USB de l'imprimante :

.. figure:: ../_static/sdcp/mariner-files-after-upload.png
   :alt: Le fichier envoyé, dans la liste des fichiers de Meepearl
   :align: center


DragonFruit Slicer
------------------

1. Tranchez le plateau et exportez-le en CTB.

   .. figure:: ../_static/sdcp/dragonfruit-export.png
      :alt: Le panneau d'exportation du trancheur, avec la sortie CTB choisie
      :align: center

2. L'envoi du plateau ouvre une étape **Upload to SDCP 3.0.0** (envoi vers
   SDCP). Meepearl reçoit le fichier par morceaux, puis lit ses
   métadonnées : c'est ce qu'attend l'étape *Processing on device* (traitement
   sur l'appareil).

   .. figure:: ../_static/sdcp/dragonfruit-upload.png
      :alt: Fenêtre d'envoi, avec l'étape de traitement
      :align: center

3. Quand le fichier est lisible, l'étape devient **Ready to print** (prêt à
   imprimer).

   .. figure:: ../_static/sdcp/dragonfruit-ready.png
      :alt: Fenêtre d'envoi annonçant que le fichier est prêt à être imprimé
      :align: center

4. Si le lancement de l'impression échoue, l'envoi, lui, a réussi : le fichier
   est sur la machine et figure dans la liste des fichiers de Meepearl. Lancez-le
   depuis l'interface web, ou depuis la liste de fichiers du client.

   .. figure:: ../_static/sdcp/dragonfruit-failed.png
      :alt: Envoi terminé, mais l'étape de lancement de l'impression a échoué
      :align: center

   Meepearl lance une impression à partir du ``Filename`` que porte la
   commande 128. Un client qui envoie la commande sans ce nom de fichier, ou avec un identifiant que
   Meepearl ne peut pas ramener à un fichier, reçoit un refus plutôt qu'une
   impression du mauvais fichier.


Dépannage de SDCP
-----------------

**L'imprimante n'apparaît jamais dans le client.**
   La découverte est une diffusion UDP sur le port 3000. Vérifiez que les deux
   machines sont sur le même sous-réseau, que le réseau n'isole pas les clients
   les uns des autres, et qu'aucun pare-feu du Raspberry Pi ne rejette l'UDP
   3000 ni le TCP 3030. Cherchez dans le journal de Meepearl un message disant
   que l'un des deux ports est déjà utilisé.

**Le client montre l'imprimante, mais les détails sont vides ou nuls.**
   Meepearl ne peut pas demander à une carte contrôleur ChiTu, par la liaison
   série, sa marque, la résolution de son écran ni son volume d'impression. Il
   tire la résolution d'un fichier tranché quand il en a un, et annonce sinon
   des zéros. Choisissez le modèle de votre imprimante dans la page
   (**Réglages**, **Imprimante**), ou fixez ``brand_name``, ``machine_name``,
   ``resolution`` et ``xyz_size`` dans ``config.toml``.

**Le client affiche un avertissement matériel.**
   Certains clients affichent un triangle d'avertissement avec une panne
   matérielle, comme un message sur un axe ou sur le film de la cuve (*release
   film*), quand les attributs valent zéro.

   .. figure:: ../_static/sdcp/chitumanager-error.png
      :alt: Un client affichant un avertissement matériel à côté d'une imprimante au repos
      :align: center

   Meepearl annonce toujours ``ErrorNumber`` 0 (aucune erreur) et annonce zéro
   pour le matériel qu'il ne peut pas lire par la liaison série : l'état de
   l'écran d'exposition, l'état du film de la cuve et la température de la LED
   UV. L'avertissement est la lecture que le client fait de ces zéros, et les
   impressions se déroulent normalement.

**Le sous-état de l'impression est toujours le même.**
   Une impression en cours annonce ``EXPOSURING`` pendant toute sa durée. La
   liaison série ne connaît pas les phases de montée et de descente que SDCP
   décrit : la progression par couche est donc tirée du fichier d'impression,
   exactement comme le fait l'interface web.

**Il manque des impressions dans l'historique.**
   L'historique se construit en surveillant l'imprimante, tant que Meepearl tourne.
   Une impression qui s'est déroulée pendant que Meepearl était éteint n'est pas
   enregistrée ; avec ``[follow] enabled = false``, celle qui s'est déroulée sans
   client connecté et page d'accueil fermée ne l'est pas non plus. Ce qui est enregistré est
   gardé dans le dossier d'état de Meepearl et survit à un redémarrage ;
   ``history_path`` le garde ailleurs.

**Une entrée de l'historique montre un espace réservé gris au lieu d'une vignette.**
   ChituManager demande une seule fois les détails de chaque impression, la
   première fois qu'il voit la tâche, et garde cette copie pour toujours,
   adresse de la vignette comprise. C'est le cas d'une
   impression dont le fichier a été supprimé avant que le client ne la voie pour
   la première fois : sans fichier, il n'y a pas de vignette à proposer, et le
   client ne la redemande pas.

   ChituManager garde aussi les images téléchargées dans un dossier qu'il vide à
   chaque démarrage, et il ne les télécharge pas de nouveau. Après un
   redémarrage de ChituManager, les entrées qu'il connaissait déjà retrouvent
   l'espace réservé. C'est le comportement du client ; Meepearl continue de
   servir les vignettes.

**Le champ « Material » affiche « - » et certains poids valent 0 g.**
   Les poids viennent du volume et du poids de résine que le trancheur a écrits
   dans le fichier. Aucun format pris en charge n'enregistre le nom de la
   résine : le matériau (*material*) reste donc vide, et un fichier sans
   estimation donne 0 g. Le poids d'une impression qui n'est pas allée au bout
   est estimé d'après la part des couches atteintes.

**L'imprimante affiche « Stopped » ou « Completed » après une impression.**
   Pendant une minute après la fin d'une impression, Meepearl annonce comment
   elle s'est terminée (« Stopped » : arrêtée, « Completed » : terminée),
   et c'est à ce moment que ChituManager l'ajoute à son historique. Ensuite,
   l'imprimante est de nouveau au repos. Un client qui n'était pas connecté à
   ce moment ajoute l'impression à sa prochaine connexion.
