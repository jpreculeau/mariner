Mettre à jour et désinstaller
=============================

Cette page concerne un Raspberry Pi sur lequel Meepearl est installé et réglé.
Elle dit quoi garder, comment installer une version plus récente, comment revenir
en arrière, et comment retirer Meepearl, en entier ou en partie. Chaque commande
se tape dans la session ``ssh`` que vous avez ouverte à la fin de :doc:`la
préparation de la carte microSD <flash-the-card>`,
sauf celles qui disent qu'elles se tapent sur votre ordinateur.

Garder ce qui compte
--------------------

Meepearl garde ses affaires à trois endroits :

* ``/etc/mariner`` : ses réglages, dans ``config.toml`` et dans les fichiers de
  ``config.d``.
* ``/var/lib/mariner`` : le mot de passe, le code à usage unique, les clés
  d'accès et les réglages que vous avez changés depuis la page (voir :ref:`Où cela est gardé`).
  Il contient aussi l'historique des impressions avec ses vidéos de timelapse, les
  compteurs d'usure, vos résines et les modèles d'imprimante que vous avez ajoutés. Seul le compte de Meepearl peut le lire : la copie ci-dessous
  est donc aussi secrète que votre mot de passe.
* Les fichiers que vous imprimez, dans ``/mnt/usb_share``, qui est le
  ``files_directory`` de ``config.toml``. L'imprimante les lit dans le
  fichier-disque ``/piusb.bin``.

Pour garder les deux premiers, tapez ces trois commandes. La première rend
privé, pour vous seul, ce que vous créez à partir de maintenant dans cette
session. La deuxième range les deux dossiers dans un seul fichier, dans votre
dossier personnel. La troisième donne ce fichier à votre compte. À chaque fois,
le nouveau fichier remplace le précédent : renommez d'abord l'ancien
(``mv mariner-backup.tar.gz mariner-backup-old.tar.gz``) si vous voulez le
garder. ``tar`` affiche « Removing leading » (il retire la barre oblique du début des
chemins), ce qui est normal :

.. code-block:: console

   $ umask 077
   $ sudo tar -czf mariner-backup.tar.gz /etc/mariner /var/lib/mariner
   $ sudo chown "$USER": mariner-backup.tar.gz

Si vous avez obtenu un certificat avec ``--only certificate``, ajoutez
``/etc/mariner3d-acme`` et ``/var/lib/mariner3d-acme`` après
``/var/lib/mariner`` : ils contiennent l'identifiant et le mot de passe de votre
fournisseur DNS.

Copiez ensuite le fichier, et les fichiers à imprimer, sur votre ordinateur. Ces
deux commandes se tapent dans un terminal de votre ordinateur, et non dans la
session ``ssh`` :

.. code-block:: console

   $ scp <account>@<name>.local:mariner-backup.tar.gz .
   $ scp -r <account>@<name>.local:/mnt/usb_share .

Remplacez <account> par le nom du compte et <name> par le nom d'hôte.

La page peut aussi sauvegarder ce qui a été réglé depuis elle dans un seul
fichier, plus petit, sans vos mots de passe, jetons et clés : voir
:ref:`Sauvegarder les réglages et les remettre en place`. Il ne remplace pas la
copie ci-dessus.

Installer une version plus récente
----------------------------------

Faites-le quand aucune impression n'est en cours. Installez le fichier plus
récent comme l'explique la section :ref:`Installer un fichier plus récent` : c'est
la même commande que la première fois, et cette page ne la répète pas. Voici ce
qu'elle fait à ce qui tourne :

* Si Meepearl tournait, il redémarre sur la nouvelle version. S'il était arrêté,
  il reste arrêté.
* Le mot de passe et les réglages ne sont pas touchés. Si aucun mot de passe
  n'a encore été choisi, l'installation dit comment faire :
  ``sudo mariner set-password``.
* Si vous avez modifié ``/etc/mariner/config.toml`` et que le nouveau paquet en
  apporte un autre, ``dpkg`` demande quoi faire. Appuyez sur Entrée pour garder
  le vôtre.
* Le service du disque, ``mariner-usb-gadget.service``, n'est pas arrêté :
  l'imprimante garde son disque. Le renouvellement du certificat et le pare-feu
  restent tels qu'ils sont.

Mettre à jour depuis la page
----------------------------

Un Meepearl installé depuis un ``.deb`` publié, qui contient la clé dont ses
versions sont signées, a une partie **Version de Meepearl** dans les réglages de sa
page. Sans cette clé, la partie n'y est pas, et il faut passer par
:ref:`Installer une version plus récente`. Elle n'y est pas non plus avec Docker
ou le ``.rpm``, ni si ``[state] directory`` a été changé (voir :doc:`configuration`).
Un paquet pas encore publié a aussi cette partie et peut chercher une version, mais
**Mettre à jour** n'installe rien par-dessus : installez vous-même le fichier publié.

**Chercher une nouvelle version** interroge GitHub, seulement quand vous appuyez.
S'il y en a une, **Mettre à jour** l'installe :

* La demande ne se fait que depuis le réseau local, imprimante allumée et au
  repos, chauffage éteint, aucune impression en attente, plateau immobile et aucun
  robot au travail. Aucune impression ne peut commencer avant la fin.
* Un service à part, ``mariner3d-update.service``, fait le travail. Il vérifie la
  signature de la version, ne prend rien de plus ancien que ce qui est en place,
  et ne change aucun autre paquet. Vos réglages restent comme ils sont.
* Si la nouvelle version ne démarre pas, celle d'avant est remise. Si le courant
  est coupé pendant ce temps, la mise à jour se termine au démarrage suivant.

Ce qu'il a fait est dans son journal :

.. code-block:: console

   $ sudo journalctl -u 'mariner3d-update*'

Revenir à la version précédente
-------------------------------

Le paquet n'a pas de commande pour revenir en arrière, et le dépôt du projet n'a
pas de méthode testée pour le faire. Ce que vous pouvez faire : installer
l'ancien fichier, pris sur la `page des versions
<https://github.com/jpreculeau/meepearl/releases>`_, comme l'explique la section
:ref:`L'installer`, et lire ce que ``apt`` liste avant de confirmer. Le dépôt du
projet ne dit pas si une ancienne version lit les réglages et les données
qu'une version plus récente a écrits : c'est pourquoi vous gardez d'abord une
copie.

Pour remettre votre copie en place, arrêtez Meepearl, extrayez la copie par-dessus
les deux dossiers, puis redémarrez Meepearl :

.. warning::
   Extraire la copie remplace ce qui est maintenant dans ``/etc/mariner`` et
   ``/var/lib/mariner`` par ce qui s'y trouvait quand vous l'avez faite. Un mot
   de passe ou un réglage changé depuis est perdu.

.. code-block:: console

   $ sudo systemctl stop mariner3d
   $ sudo tar -xzf mariner-backup.tar.gz -C /
   $ sudo systemctl start mariner3d

Défaire d'abord le pare-feu et le certificat
--------------------------------------------

Si vous n'avez jamais lancé ``--only firewall`` ni ``--only certificate``,
passez à la section suivante. Le script d'installation vient avec le paquet :
une fois le paquet retiré, le script a disparu, et avec lui la façon simple de
défaire ces deux parties. Faites-le avant.

Le pare-feu, qu'il soit gardé ou encore à l'essai :

.. code-block:: console

   $ sudo mariner3d-setup-pi --only firewall --undo

Cette commande arrête le minuteur de l'essai, éteint le pare-feu
(``mariner3d-firewall.service``) et retire sa table. Elle se termine par le
message « Meepearl's firewall was taken away. » : le pare-feu de Meepearl a été
retiré.

Le certificat :

.. code-block:: console

   $ sudo mariner3d-setup-pi --only certificate --undo

Cette commande arrête le renouvellement (``mariner3d-acme-renew.timer``) et
retire ``/etc/mariner/config.d/50-certificate.toml`` : la page de Meepearl
utilise de nouveau son propre certificat, et les navigateurs avertissent de
nouveau. Si votre box Internet (le routeur) redirige un port vers ce
Raspberry Pi pour Meepearl, retirez vous-même cette règle. Ajoutez ``--dry-run`` à
l'une ou l'autre commande pour voir ce qu'elle ferait, sans le faire. Voir :ref:`Un pare-feu pour Internet` et :ref:`Un certificat de Let's Encrypt`.

Désinstaller le paquet
----------------------

Faites-le quand aucune impression n'est en cours : le service du disque
s'arrête avec le paquet, et l'imprimante ne voit plus le disque. Pour retirer
le paquet :

.. code-block:: console

   $ sudo apt remove mariner3d

``apt remove`` retire les fichiers propres au paquet : le programme dans
``/opt/venvs/mariner3d``, les commandes ``mariner`` et ``mariner3d-setup-pi``,
les services, les minuteurs et la règle ``polkit``. Il retire aussi la table du
pare-feu s'il y en a une de chargée. Il garde vos réglages et tout ce que
Meepearl et le script ont fait. Pour retirer ceux-là aussi, purgez :

.. warning::
   Une purge ne s'annule pas. Elle retire les réglages et le certificat listés
   ci-dessous. Gardez d'abord une copie (voir `Garder ce qui compte`_).

.. code-block:: console

   $ sudo apt purge mariner3d

Ce qu'une purge retire
~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Chemin
     - Ce que c'est
   * - ``/etc/mariner/config.toml``
     - Le fichier de réglages que le paquet a installé. ``dpkg`` le retire,
       comme il le fait pour le fichier de réglages de tout paquet qu'il purge.
   * - ``/etc/mariner/config.d/50-certificate.toml``
     - Ce que la partie certificat a réglé.
   * - ``/etc/mariner/tls``
     - Le certificat et sa clé, la copie que Meepearl lit.
   * - ``/etc/mariner3d-acme``
     - L'identifiant et le mot de passe du fournisseur DNS, et les réglages du
       renouvellement.
   * - ``/var/lib/mariner3d-acme``
     - Ce que garde le renouvellement : son compte, le certificat et sa clé.
   * - ``/etc/apt/sources.list.d/mariner3d-backports.sources``
     - La source des backports de Debian, seulement quand le script l'a écrite.

Ce qui reste après une purge
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Chemin
     - Ce que c'est
   * - ``/var/lib/mariner``
     - Le mot de passe, le code à usage unique, les clés d'accès et les réglages
       changés depuis la page. Il
       contient aussi l'historique des impressions avec ses vidéos de timelapse, les
       compteurs d'usure, vos résines et les modèles d'imprimante que vous avez ajoutés. Une installation ultérieure y retrouve le mot de
       passe, et le script n'en demande pas un autre.
   * - ``/var/cache/mariner``
     - Ce que Meepearl peut refaire.
   * - ``/var/lib/mariner3d-update``
     - Seulement quand Meepearl a été mis à jour depuis sa page : le paquet de la
       version en place, gardé pour la remettre si une mise à jour suivante échoue.
       ``sudo rm -r /var/lib/mariner3d-update`` le retire.
   * - ``/etc/mariner/config.d/``
     - Seulement quand vous y avez écrit vos propres fichiers de réglages.
       ``dpkg`` dit que le dossier n'est pas vide, et le laisse avec eux.
   * - ``/piusb.bin``
     - Le fichier-disque, avec les fichiers à imprimer.
   * - ``/mnt/usb_share``
     - Le dossier sur lequel le disque est monté.

Les lignes que le script a ajoutées aux fichiers de démarrage, les copies qu'il
a faites de ces fichiers (nommées ``<file>.mariner.bak``) et le compte
``mariner`` restent aussi. Le paquet ne retire jamais le compte : une
installation ultérieure le réutilise. Le
programme ``lego``, si le script l'a installé pour le certificat, reste lui aussi :
``sudo apt remove lego`` le retire.

Retirer à la main ce que le script a ajouté
-------------------------------------------

Rien de tout cela n'est nécessaire pour désinstaller le paquet. Faites ce que
vous voulez, une fois le paquet retiré. Chaque partie ci-dessous dit ce
qu'elle efface.

Les fichiers de démarrage
~~~~~~~~~~~~~~~~~~~~~~~~~

Le script a gardé une copie de chaque fichier de démarrage avant de le
modifier. Remettre la copie en place défait les lignes du script, à partir du
prochain redémarrage. Avant Bookworm, le dossier est ``/boot`` au lieu de
``/boot/firmware``. Sous Armbian, les fichiers sont ``/boot/armbianEnv.txt`` et
``/etc/fstab``.

.. warning::
   Chacune des commandes ci-dessous remet un fichier comme il était quand le
   script l'a modifié pour la première fois. Ce que vous y avez changé depuis
   est perdu.

.. code-block:: console

   $ sudo cp /boot/firmware/config.txt.mariner.bak /boot/firmware/config.txt
   $ sudo cp /boot/firmware/cmdline.txt.mariner.bak /boot/firmware/cmdline.txt

Sous Armbian, tapez plutôt ces deux commandes, qui remettent en place les deux
fichiers propres à Armbian :

.. warning::
   De même : ce que vous avez changé depuis dans ces fichiers est perdu.

.. code-block:: console

   $ sudo cp /boot/armbianEnv.txt.mariner.bak /boot/armbianEnv.txt
   $ sudo cp /etc/fstab.mariner.bak /etc/fstab

Le script ne copie un fichier qu'une seule fois, avant de le modifier pour la
première fois, et pas du tout quand la ligne voulue y était déjà : un fichier
peut n'avoir aucune copie. Retirez alors les lignes à la main, avec
``sudo nano <file>``. Dans ``config.txt`` : ``dtoverlay=dwc2``
(``dtoverlay=dwc2,dr_mode=peripheral`` sur un Pi 3A+) et ``enable_uart=1``.
Dans ``cmdline.txt`` : ``modules-load=dwc2``, et remettez
``console=serial0,115200`` si vous voulez la console. Sous Armbian, dans
``armbianEnv.txt`` : ``dwc2`` dans ``overlays=`` et ``modules-load=dwc2`` dans
``extraargs=`` ; dans ``fstab`` : la ligne qui commence par
``/piusb.bin /mnt/usb_share``.

Le script a aussi désactivé la console du port série. Pour la réactiver :

.. code-block:: console

   $ sudo systemctl enable serial-getty@ttyS0.service

Le disque
~~~~~~~~~

Regardez d'abord si le Raspberry Pi monte le disque tout seul quand il démarre :

.. code-block:: console

   $ grep piusb /etc/fstab

Sous Raspberry Pi OS, le script n'ajoute aucune ligne de ce genre : quand la
commande n'affiche rien, passez à la suite. Quand elle affiche une ligne, comme
sous Armbian, supprimez-la avec ``sudo nano /etc/fstab`` avant toute autre
chose : avec cette ligne présente et le fichier disparu, le Raspberry Pi ne
démarre pas normalement. Tapez ensuite ``sudo umount /mnt/usb_share``. Si la
commande répond « not mounted » (non monté), c'est normal.

.. warning::
   ``/piusb.bin`` est le disque que voit l'imprimante. Le supprimer supprime
   tous les fichiers qu'il contient, et rien ne les ramène. Copiez d'abord ceux
   que vous voulez (voir `Garder ce qui compte`_). ``rmdir`` refuse un dossier
   qui n'est pas vide.

.. code-block:: console

   $ sudo rm /piusb.bin
   $ sudo rmdir /mnt/usb_share

Ce que Meepearl a gardé
~~~~~~~~~~~~~~~~~~~~~~~

.. warning::
   ``/var/lib/mariner`` contient votre mot de passe, votre code à usage unique
   et vos clés d'accès. Le supprimer les supprime, et la prochaine installation
   démarre sans mot de passe.
   Cela supprime aussi les réglages changés depuis la page, l'historique
   des impressions avec ses vidéos de timelapse, les compteurs d'usure, vos résines et
   les modèles d'imprimante que vous avez ajoutés. ``/var/cache/mariner`` ne contient que ce que
   Meepearl peut refaire.

.. code-block:: console

   $ sudo rm -r /var/lib/mariner /var/cache/mariner

Docker et RPM
-------------

Avec Docker, téléchargez la nouvelle image, puis arrêtez et supprimez le
conteneur, et lancez-le de nouveau avec la commande ``docker run`` de la section
:ref:`Docker`, comme la première fois. Le volume ``mariner-state`` garde le mot
de passe et les réglages pendant ce temps :

.. code-block:: console

   $ docker pull ghcr.io/jpreculeau/meepearl
   $ docker stop mariner
   $ docker rm mariner

Une image que vous avez fabriquée depuis les sources se fabrique de nouveau au lieu de se télécharger. Dans le dossier qui contient ``meepearl``, tapez ces
commandes à la place de ``docker pull`` :

.. code-block:: console

   $ git -C meepearl pull
   $ docker build -t meepearl meepearl

Pour supprimer Meepearl et en rester là, tapez seulement ``docker stop mariner`` et
``docker rm mariner``, et ne le lancez pas de nouveau. Le volume reste.

.. warning::
   Supprimer le volume supprime le mot de passe, le code à usage unique et les
   clés d'accès. Un nouveau conteneur demande alors à la première personne qui
   ouvre la page de choisir un mot de passe.
   Cela supprime aussi les réglages changés depuis la page, l'historique
   des impressions avec ses vidéos de timelapse, les compteurs d'usure, vos résines et
   les modèles d'imprimante que vous avez ajoutés.

.. code-block:: console

   $ docker volume rm mariner-state

Avec le RPM, installez le fichier plus récent avec la commande de la section
:ref:`Les autres systèmes`, et désinstallez le paquet avec
``sudo dnf remove mariner3d``. Les parties pare-feu et certificat du script
sont pour Debian 13 : sous Rocky Linux, RHEL et AlmaLinux, il n'y a rien à
défaire. Si Meepearl tournait, il est redémarré après une mise à jour.
