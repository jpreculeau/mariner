Un dossier partagé pour vos fichiers
====================================

Le dossier des fichiers de l'imprimante peut être partagé sur le réseau local : vous l'ouvrez
depuis un ordinateur ou un téléphone, comme n'importe quel dossier partagé, et vous y copiez vos
fichiers tranchés. C'est facultatif, et arrêté tant que vous ne l'avez pas mis en route.

Un fichier déposé là est traité comme un fichier envoyé depuis la page. Une fois entier,
Meepearl l'écrit pour l'imprimante et l'annonce : son contenu est vérifié, et Home Assistant
et MQTT apprennent qu'un fichier est arrivé. Rien ne s'imprime tout seul. Ce dossier est celui
de l'imprimante : ce que vous y renommez ou supprimez l'est pour de bon, comme sur la page.

.. note::

   Cela a été essayé avec un programme qui se comporte comme un ordinateur, pas encore avec un
   Raspberry Pi et son imprimante.

.. contents:: Sur cette page
   :local:
   :depth: 2

.. _help-network-folder-set-up:

Le mettre en route
------------------

Meepearl doit être installé, et son disque USB fabriqué (voir :doc:`setup-script`). Ensuite,
dans une session ``ssh`` sur le Raspberry Pi :

.. code-block:: console

   $ sudo meepearl-setup-pi --only share

Le script installe Samba, le programme qui partage les dossiers, s'il n'est pas déjà là. Il
demande ensuite le mot de passe du dossier partagé, deux fois, sans l'afficher. Samba le lit
directement : le script ne le voit jamais. Prenez au moins 12 caractères, et pas le mot de
passe de Meepearl : les ordinateurs et les téléphones gardent celui-ci.

Un Samba installé par le script ne répond qu'au réseau local, en IPv4 : il n'ouvre aucun port
IPv6, et une adresse qui n'est pas locale n'obtient aucune réponse. Un Samba qui était
là avant garde ses réglages : il refuse ce dossier à ces adresses, mais leur répond encore.
Gardez dans ce cas un pare-feu, comme :ref:`celui de Meepearl <Un pare-feu pour Internet>`.

À la fin, le script donne les adresses du dossier. Si ``/etc/samba/smb.conf`` partage déjà ce
dossier à votre façon, le script le dit et ne change rien.

.. _help-network-folder-open:

L'ouvrir
--------

Le nom d'utilisateur est ``meepearl``, et le mot de passe celui que vous venez de choisir.
``<name>`` est le nom d'hôte du Raspberry Pi.

* Windows : dans la barre d'adresse de l'Explorateur de fichiers, tapez
  ``\\<name>.local\meepearl``.
* Mac : dans le Finder, menu *Aller*, puis *Se connecter au serveur*, tapez
  ``smb://<name>.local/meepearl``.
* Linux : dans le gestionnaire de fichiers, là où il prend une adresse (*Autres emplacements*
  ou *Réseau*), tapez ``smb://<name>.local/meepearl``.
* iPhone ou iPad : dans l'app Fichiers, onglet *Explorer*, bouton *⋯*, puis *Se connecter au
  serveur*, tapez ``smb://<name>.local/meepearl``.

Copiez-y un fichier tranché, dans un dossier si vous voulez. La liste de la page **Fichiers**
se met à jour toutes les dix secondes. Tant que le fichier se copie, il y est marqué **Non
imprimable**, et ne peut pas être imprimé. Il est annoncé quelques secondes après la fin de la
copie ; pendant une impression, Meepearl regarde moins souvent, et cela peut prendre une minute.

Ce qui diffère de la page
-------------------------

* Le dossier refuse les fichiers que font les trancheurs et les logiciels de modélisation et
  que Meepearl n'imprime pas : ``.stl``, ``.3mf``, ``.gcode``, ``.zip`` et leurs semblables.
  L'ordinateur dit, avec ses mots à lui, que le fichier ne peut pas être copié. Un tel fichier
  déjà présent sur le disque y reste, mais le dossier ne le montre pas. Tout autre genre de
  fichier, un texte par exemple, est accepté : la page le marque **Non imprimable**.
* Un nom avec une apostrophe est accepté par le dossier, alors que l'imprimante ne peut pas le
  recevoir et que la page le refuse. Le fichier est marqué **Non imprimable** : renommez-le.
* Une copie coupée en route laisse le début du fichier. Il est annoncé comme les autres, puis
  signalé comme un fichier à regarder : copiez-le de nouveau.
* Un fichier supprimé, puis recopié à l'identique aussitôt, n'est pas annoncé : Meepearl le
  prend pour un fichier déplacé.
* Un Mac laisse ses propres fichiers à côté des vôtres, ``.DS_Store`` et ``._model.ctb``. La
  page ne les liste pas.
* Un fichier renommé ou déplacé là est un nouveau fichier pour l'historique : le compte de ses
  impressions ne le suit pas, alors qu'il le suit depuis la page.

Ce qu'il ne faut pas faire
--------------------------

.. warning::

   Depuis ce dossier, ne supprimez pas, ne renommez pas et ne remplacez pas le fichier en cours
   d'impression. La page le refuse ; le dossier ne le peut pas. Une imprimante qui lit le
   fichier sur le disque raterait l'impression.

Ne redirigez aucun port du routeur vers ce dossier : il n'est fait que pour le réseau local.

.. _help-network-folder-password:

Changer le mot de passe
-----------------------

.. code-block:: console

   $ sudo smbpasswd meepearl

La commande demande deux fois le nouveau mot de passe. Les ordinateurs et les téléphones qui
gardaient l'ancien demanderont le nouveau.

L'arrêter
---------

.. code-block:: console

   $ sudo meepearl-setup-pi --only share --undo

Le dossier n'est plus partagé, et son mot de passe est retiré, sauf si Samba avait déjà un compte
``meepearl``. Les fichiers restent.

Un Samba installé par le script est arrêté, sauf si vous lui avez donné depuis un autre partage
ou un autre compte : il continue alors de tourner, pour les adresses IPv4 locales seulement.
``sudo apt remove samba`` le retire. Si vous réinstallez Samba pour votre propre usage, ce
qui le limite au réseau local est toujours là. Pour l'enlever, retirez la ligne
``include = /etc/samba/meepearl.conf`` de ``/etc/samba/smb.conf``, puis les fichiers
``/etc/samba/meepearl.conf`` et ``/etc/systemd/system/smbd.service.d/meepearl.conf``,
activez Samba avec ``sudo systemctl enable smbd.service``, et redémarrez le Raspberry Pi. Un Samba qui était là avant continue de tourner comme
avant.

.. _help-network-folder-trouble:

Si le dossier ne marche pas
---------------------------

.. rubric:: Le nom n'est pas trouvé

Mettez à sa place l'adresse numérique, comme ``\\192.168.1.20\meepearl`` ou
``smb://192.168.1.20/meepearl``. Le script la donne à la fin : relancez-le pour la voir, il ne
demande rien.

.. rubric:: L'ordinateur est refusé, parfois avant toute demande de mot de passe

Le dossier ne répond qu'aux adresses locales. Par son nom, un ordinateur peut essayer d'abord
l'adresse Internet (IPv6) du Raspberry Pi, qui n'est pas locale. Prenez là aussi l'adresse
numérique. Un ordinateur sans adresse IPv4 ne peut pas ouvrir un dossier servi par le Samba que
le script a installé.

.. rubric:: Le mot de passe est refusé

Le nom d'utilisateur est ``meepearl``, pas le nom de votre compte, et le mot de passe n'est pas
celui de Meepearl. Windows met parfois le nom de l'ordinateur devant : tapez alors
``.\meepearl``. Si cela ne suffit pas, choisissez un autre mot de passe (`Changer le mot de
passe`_).

.. rubric:: Le fichier est là, mais n'est pas annoncé

Vérifiez son extension : la page liste tous les fichiers, mais seuls ceux que votre imprimante
imprime sont annoncés. Voyez ensuite ce que le journal de Meepearl dit du dossier :

.. code-block:: console

   $ sudo journalctl -u meepearl.service | grep "folder"

Chaque fichier annoncé a une ligne avec ``A file was put in the folder``. Une ligne avec ``The
folder of the files is not looked at`` donne la raison pour laquelle Meepearl ne peut pas lire
le dossier.

.. rubric:: Autre chose

Samba dit s'il tourne, et si ses réglages sont valides :

.. code-block:: console

   $ systemctl status smbd.service
   $ testparm -s

Pour les trancheurs qui envoient un fichier eux-mêmes, sans dossier, voir
:doc:`network-printing`.
