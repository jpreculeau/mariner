Mettre à jour et désinstaller
=============================

Cette page concerne un Raspberry Pi sur lequel Meepearl est installé et réglé.
Elle dit quoi sauvegarder, comment installer une version plus récente, comment
revenir en arrière, et comment retirer Meepearl, en entier ou en partie. Les
commandes se tapent dans une session ``ssh`` sur le Raspberry Pi (voir
:doc:`flash-the-card`), sauf celles qui sont indiquées comme tapées sur votre
ordinateur.

Garder ce qui compte
--------------------

Meepearl garde ses données à trois endroits :

* ``/etc/meepearl`` : ses réglages, dans ``config.toml`` et dans les fichiers de
  ``config.d``.
* ``/var/lib/meepearl`` : le mot de passe, le code à usage unique, les clés
  d'accès et les réglages que vous avez changés depuis la page (voir :ref:`Où cela est gardé`).
  Il contient aussi l'historique des impressions avec ses vidéos de timelapse, les
  compteurs d'usure, vos résines et les modèles d'imprimante que vous avez
  ajoutés. Seul le compte de Meepearl peut le lire : traitez la copie ci-dessous
  comme votre mot de passe.
* Les fichiers que vous imprimez, dans ``/mnt/usb_share``, qui est le
  ``files_directory`` de ``config.toml``. L'imprimante les lit dans le
  fichier-disque ``/piusb.bin``.

Ces trois commandes sauvegardent les deux premiers dans un seul fichier, dans
votre dossier personnel, que seul votre compte peut lire (d'où le ``umask``,
qui vaut aussi pour tous les fichiers que vous créez ensuite dans cette session).
Une nouvelle sauvegarde remplace la précédente : renommez d'abord l'ancien
fichier si vous voulez le garder. ``tar`` affiche « Removing leading », ce qui
est attendu :

.. code-block:: console

   $ umask 077
   $ sudo tar -czf meepearl-backup.tar.gz /etc/meepearl /var/lib/meepearl
   $ sudo chown "$USER": meepearl-backup.tar.gz

Si vous avez obtenu un certificat avec ``--only certificate``, ajoutez
``/etc/meepearl-acme`` et ``/var/lib/meepearl-acme`` après
``/var/lib/meepearl`` : ils contiennent l'identifiant et le mot de passe de votre
fournisseur DNS.

Copiez ensuite ce fichier, et les fichiers à imprimer, sur votre ordinateur. Ces
deux commandes se tapent sur votre ordinateur :

.. code-block:: console

   $ scp <account>@<name>.local:meepearl-backup.tar.gz .
   $ scp -r <account>@<name>.local:/mnt/usb_share .

La page peut aussi enregistrer les réglages faits depuis elle dans un fichier
plus petit, sans vos mots de passe, jetons et clés : voir
:ref:`Sauvegarder les réglages et les remettre en place`. Ce fichier ne remplace
pas la sauvegarde ci-dessus.

Installer une version plus récente
----------------------------------

Faites-le quand aucune impression n'est en cours. Installez le fichier plus
récent avec la même commande que la première fois (voir :ref:`Installer un
fichier plus récent`). Ce qui se passe alors :

* Si Meepearl tournait, il redémarre sur la nouvelle version. S'il était arrêté,
  il reste arrêté.
* Le mot de passe et les réglages ne sont pas touchés. Si aucun mot de passe
  n'a encore été choisi, l'installation dit comment faire :
  ``sudo meepearl set-password``.
* Si vous avez modifié ``/etc/meepearl/config.toml`` et que le nouveau paquet en
  apporte un autre, ``dpkg`` demande quoi faire. Appuyez sur Entrée pour garder
  le vôtre.
* Le service du disque, ``meepearl-usb-gadget.service``, n'est pas arrêté :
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
* Un service à part, ``meepearl-update.service``, fait le travail. Il vérifie la
  signature de la version, ne prend rien de plus ancien que ce qui est en place,
  et ne change aucun autre paquet. Vos réglages restent comme ils sont.
* Si la nouvelle version ne démarre pas, celle d'avant est remise. Si le courant
  est coupé pendant ce temps, la mise à jour se termine au démarrage suivant.

Ce qu'il a fait est dans son journal :

.. code-block:: console

   $ sudo journalctl -u 'meepearl-update*'

Revenir à la version précédente
-------------------------------

Le retour en arrière n'a pas de commande à lui et n'a pas été testé. Vous pouvez
installer l'ancien fichier, pris sur la `page des versions
<https://github.com/jpreculeau/meepearl/releases>`_ (voir :ref:`L'installer`) ;
lisez ce que ``apt`` liste avant de confirmer. Rien ne garantit qu'une ancienne
version lise les réglages et les données qu'une version plus récente a écrits :
d'où la sauvegarde.

Pour restaurer votre sauvegarde, arrêtez Meepearl, extrayez-la par-dessus les deux
dossiers, puis redémarrez Meepearl :

.. warning::
   Extraire la sauvegarde remplace ce qui est maintenant dans ``/etc/meepearl`` et
   ``/var/lib/meepearl`` par ce qui s'y trouvait quand vous l'avez faite. Un mot
   de passe ou un réglage changé depuis est perdu.

.. code-block:: console

   $ sudo systemctl stop meepearl
   $ sudo tar -xzf meepearl-backup.tar.gz -C /
   $ sudo systemctl start meepearl

Venir de Mariner
----------------

Ceci concerne un Raspberry Pi qui a le paquet ``mariner3d`` : celui de Mariner 2, sur lequel
Meepearl est bâti, ou celui d'un Meepearl d'avant sa première version. Le paquet propre à
Meepearl, ``meepearl``, prend sa place. La page de l'ancien ne l'annonce pas : vous installez
le fichier vous-même.

.. warning::
   Faites-le quand aucune impression n'est en cours : le service est arrêté pendant
   l'installation, et ne suit plus l'impression.

Faites d'abord une sauvegarde, sous les anciens noms :

.. code-block:: console

   $ umask 077
   $ sudo tar -czf mariner-backup.tar.gz /etc/mariner /var/lib/mariner \
       /etc/mariner3d-acme /var/lib/mariner3d-acme \
       /etc/systemd/system/mariner3d.service.d \
       /etc/polkit-1/rules.d/10-mariner3d-refused.rules

``tar`` nomme ce que vous n'avez pas, et s'en passe. Si ``/etc/mariner`` ou
``/var/lib/mariner`` est un lien vers un autre endroit, ajoutez cet endroit : ``tar`` ne
sauvegarde que le lien.

Installez ensuite Meepearl comme le dit :ref:`L'installer`. ``apt`` liste ``mariner3d`` parmi
ce qu'il supprime : c'est attendu. L'installation reprend ce que l'ancien paquet avait :

* Vos réglages passent de ``/etc/mariner`` à ``/etc/meepearl``, et ce que Meepearl garde passe
  de ``/var/lib/mariner`` à ``/var/lib/meepearl`` : le mot de passe, le code à usage unique,
  les clés d'accès, l'historique des impressions et ses vidéos. Un ``config.toml`` que vous
  n'avez jamais modifié laisse la place à celui de Meepearl.
* Le certificat, son renouvellement et le pare-feu continuent sous les noms de Meepearl.
* Ce qui était activé l'est de nouveau, et démarre. Ce que vous aviez désactivé le reste, sauf
  le disque, que l'installation active toujours pour le prochain démarrage.
* Le compte ``mariner`` est renommé ``meepearl``. Si c'est celui avec lequel vous ouvrez votre
  session, il est laissé tel quel, et l'installation dit quoi faire pour le disque.
* Les trancheurs, Home Assistant, Maison d'Apple, vos clés d'accès et votre navigateur
  reconnaissent toujours Meepearl comme celui qu'ils connaissaient.

Si le courant est coupé au milieu, tapez la commande ci-dessous ; si elle n'affiche rien,
installez de nouveau le paquet. L'une comme l'autre reprend là où l'installation s'était
arrêtée :

.. code-block:: console

   $ sudo dpkg --configure -a

Si l'installation dit que quelque chose « is left where it is » (est laissé où il est), un
Meepearl a déjà été installé ici, et garde ce qu'il avait alors. Pour prendre plutôt ce que
Mariner a laissé, mettez de côté ce qui est à Meepearl et installez de nouveau le paquet :

.. code-block:: console

   $ sudo systemctl stop meepearl
   $ aside=/root/meepearl-$(date +%F-%H%M)
   $ sudo mkdir -p "$aside/etc" "$aside/lib" "$aside/system"
   $ sudo mv /etc/meepearl* "$aside/etc"
   $ sudo mv /var/lib/meepearl* "$aside/lib"
   $ sudo mv /etc/systemd/system/meepearl.service.d "$aside/system"
   $ sudo mv /etc/polkit-1/rules.d/10-meepearl-refused.rules "$aside/system"
   $ sudo apt install --reinstall ./meepearl_<version>_<arch>.deb
   $ sudo systemctl start meepearl

Si vous venez de Mariner 2, qui n'avait pas de mot de passe, choisissez-en un aussitôt, avec
``sudo meepearl set-password``. D'ici là, la première personne qui ouvre la page depuis votre
réseau le choisit.

Supprimez ensuite ce qui reste de l'ancien paquet. Rien de ce qui a été repris ne part avec
lui. La deuxième commande est pour le trousseau de clés du dépôt de Mariner, si le paquet
venait de là : si ``apt`` liste aussi ``meepearl`` parmi ce qu'il supprime, répondez ``n``.

.. warning::
   Attendez que la page de Meepearl s'ouvre et montre vos réglages : une purge ne s'annule
   pas.

.. code-block:: console

   $ sudo apt purge mariner3d
   $ sudo apt purge alejandro-md-keyring

Les commandes ont de nouveaux noms : ``meepearl`` pour ``mariner``, ``meepearl-setup-pi`` pour
``mariner3d-setup-pi``, et ``meepearl.service`` pour ``mariner3d.service``. Les copies que le
script d'installation a faites des fichiers de démarrage gardent leur nom,
``<file>.mariner.bak``. Changez vous-même le nom ``mariner`` dans ce que vous avez écrit
ailleurs, comme ``smb.conf`` ou une tâche ``cron``. Pour un Mariner lancé à la
main, renommez vous-même son dossier : ``mv ~/.mariner ~/.meepearl``.

Pour revenir en arrière, là encore sans impression en cours : les commandes ci-dessous rendent
au compte son ancien nom, installent l'ancien paquet, mettent de côté ce que Meepearl a, dans
un dossier daté de ``/root``, et remettent votre sauvegarde en place. ``mv`` nomme ce que vous
n'avez pas.

Si vous partagez le dossier des fichiers, arrêtez d'abord le partage :

.. code-block:: console

   $ sudo meepearl-setup-pi --only share --undo

.. warning::
   Ce que Meepearl a gardé depuis l'installation, comme un nouveau mot de passe ou les
   dernières impressions, n'est pas dans la sauvegarde. Cela reste dans le dossier mis de
   côté.

Lancez ces commandes une par une. Si ``apt install`` échoue, arrêtez-vous là : les suivantes
retirent les réglages de Meepearl.

.. code-block:: console

   $ sudo systemctl disable --now meepearl meepearl-firewall meepearl-acme-renew.timer
   $ sudo systemctl disable --now meepearl-usb-gadget
   $ sudo usermod -l mariner meepearl
   $ sudo groupmod -n mariner meepearl
   $ sudo apt install ./mariner3d_<version>_<arch>.deb
   $ sudo systemctl stop mariner3d
   $ aside=/root/meepearl-$(date +%F-%H%M)
   $ sudo mkdir -p "$aside/etc" "$aside/lib" "$aside/system"
   $ sudo mv /etc/meepearl* "$aside/etc"
   $ sudo mv /var/lib/meepearl* "$aside/lib"
   $ sudo mv /etc/systemd/system/meepearl.service.d "$aside/system"
   $ sudo mv /etc/polkit-1/rules.d/10-meepearl-refused.rules "$aside/system"
   $ sudo apt purge meepearl
   $ sudo tar -xzf mariner-backup.tar.gz -C /
   $ sudo systemctl enable mariner-usb-gadget mariner3d

Réactivez le pare-feu et le renouvellement du certificat, si vous les aviez :

.. code-block:: console

   $ sudo systemctl enable mariner3d-firewall
   $ sudo systemctl enable mariner3d-acme-renew.timer

Puis redémarrez l'ordinateur :

.. code-block:: console

   $ sudo reboot

Avec Docker, rien n'est repris tout seul. Arrêtez et supprimez l'ancien conteneur, puis lancez
la commande de la section :ref:`Docker` avec votre ancien volume au nouvel endroit,
``-v mariner-state:/var/lib/meepearl``. Sans lui, la page n'a pas de mot de passe, et la
première personne qui l'ouvre en choisit un.

Défaire d'abord le pare-feu et le certificat
--------------------------------------------

Si vous n'avez jamais lancé ``--only firewall``, ``--only certificate`` ni
``--only share``, passez à la section suivante. Sinon, défaites ces parties
avant de retirer le paquet : le script d'installation, qui les défait, part
avec lui.

Le pare-feu, qu'il soit gardé ou encore à l'essai :

.. code-block:: console

   $ sudo meepearl-setup-pi --only firewall --undo

Cette commande arrête le minuteur de l'essai, éteint le pare-feu
(``meepearl-firewall.service``) et retire sa table. Elle se termine par le
message « Meepearl's firewall was taken away. » : le pare-feu de Meepearl a été
retiré.

Le certificat :

.. code-block:: console

   $ sudo meepearl-setup-pi --only certificate --undo

Cette commande arrête le renouvellement (``meepearl-acme-renew.timer``) et
retire ``/etc/meepearl/config.d/50-certificate.toml`` : la page de Meepearl
utilise de nouveau son propre certificat, et les navigateurs avertissent de
nouveau. Si votre routeur (la box Internet) redirige un port vers ce Raspberry
Pi pour Meepearl, retirez vous-même cette règle.

Le dossier partagé, qui reste partagé quand le paquet est retiré sans purge :

.. code-block:: console

   $ sudo meepearl-setup-pi --only share --undo

Ajoutez ``--dry-run`` à l'une de ces commandes pour voir ce qu'elle ferait. Voir
:ref:`Un pare-feu pour Internet`, :ref:`Un certificat de Let's Encrypt` et
:doc:`network-folder`.

Désinstaller le paquet
----------------------

Faites-le quand aucune impression n'est en cours : Meepearl et le service du
disque s'arrêtent avec le paquet, et l'imprimante ne voit plus le disque.

.. code-block:: console

   $ sudo apt remove meepearl

``apt remove`` retire les fichiers propres au paquet : le programme dans
``/opt/venvs/meepearl``, les commandes ``meepearl`` et ``meepearl-setup-pi``,
les services, les minuteurs et la règle ``polkit``. Il retire aussi la table du
pare-feu s'il y en a une de chargée. Il garde vos réglages et tout ce que
Meepearl et le script ont fait. Pour retirer ceux-là aussi, purgez :

.. warning::
   Une purge ne s'annule pas. Elle retire les réglages et le certificat listés
   ci-dessous. Sauvegardez-les d'abord (voir `Garder ce qui compte`_).

.. code-block:: console

   $ sudo apt purge meepearl

Ce qu'une purge retire
~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Chemin
     - Ce que c'est
   * - ``/etc/meepearl/config.toml``
     - Le fichier de réglages que le paquet a installé. ``dpkg`` le retire,
       comme il le fait pour le fichier de réglages de tout paquet qu'il purge.
   * - ``/etc/meepearl/config.d/50-certificate.toml``
     - Ce que la partie certificat a réglé.
   * - ``/etc/meepearl/tls``
     - Le certificat et sa clé, la copie que Meepearl lit.
   * - ``/etc/meepearl-acme``
     - L'identifiant et le mot de passe du fournisseur DNS, et les réglages du
       renouvellement.
   * - ``/var/lib/meepearl-acme``
     - Ce que garde le renouvellement : son compte, le certificat et sa clé.
   * - ``/etc/apt/sources.list.d/meepearl-backports.sources``
     - La source des backports de Debian, seulement quand le script l'a écrite.
   * - ``/etc/systemd/system/smbd.service.d/meepearl.conf``
     - Ce qui limite au réseau local un Samba installé par le script. Il reste dans
       le même cas que le fichier ci-dessous.
   * - ``/etc/samba/meepearl.conf``
     - Les réglages du dossier partagé. La ligne qui les nomme dans les réglages
       de Samba est retirée aussi, ainsi que le mot de passe du dossier, sauf si Samba
       avait déjà un compte ``meepearl``. Un Samba
       installé par le script est arrêté ; s'il a reçu un autre usage depuis, il
       continue de tourner, et ce fichier reste avec sa ligne, pour limiter Samba
       aux adresses locales.

Ce qui reste après une purge
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Chemin
     - Ce que c'est
   * - ``/var/lib/meepearl``
     - Le mot de passe, le code à usage unique, les clés d'accès, les réglages
       changés depuis la page et le reste de ce que liste `Garder ce qui compte`_.
       Une installation ultérieure y retrouve le mot de passe, et le script n'en
       demande pas un autre.
   * - ``/var/cache/meepearl``
     - Ce que Meepearl peut refaire.
   * - ``/var/lib/meepearl-update``
     - Seulement quand Meepearl a été mis à jour depuis sa page : le paquet de la
       version en place, gardé pour la remettre si une mise à jour suivante échoue.
       ``sudo rm -r /var/lib/meepearl-update`` le retire.
   * - ``/etc/meepearl/config.d/``
     - Seulement quand vous y avez écrit vos propres fichiers de réglages.
       ``dpkg`` dit que le dossier n'est pas vide, et le laisse avec eux.
   * - ``/piusb.bin``
     - Le fichier-disque, avec les fichiers à imprimer.
   * - ``/mnt/usb_share``
     - Le dossier sur lequel le disque est monté.

Les lignes que le script a ajoutées aux fichiers de démarrage, les copies qu'il
a faites de ces fichiers (nommées ``<file>.meepearl.bak``) et le compte
``meepearl`` restent aussi. Le paquet ne retire jamais le compte : une
installation ultérieure le réutilise. Le programme ``lego`` reste lui aussi, si
le script l'a installé pour le certificat : ``sudo apt remove lego`` le retire.
Samba reste de même, si le script l'a installé pour le dossier partagé (voir
:doc:`network-folder`).

Si vous réinstallez Meepearl plus tard, redémarrez l'ordinateur : Meepearl et le
disque reviennent avec lui.

Retirer à la main ce que le script a ajouté
-------------------------------------------

Tout ceci est facultatif, et se fait une fois le paquet retiré. Chaque partie
ci-dessous dit ce qu'elle efface.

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

Si vous veniez de Mariner, les copies peuvent se nommer ``.mariner.bak`` : ``ls``
montre celles que vous avez.

.. code-block:: console

   $ sudo cp /boot/firmware/config.txt.meepearl.bak /boot/firmware/config.txt
   $ sudo cp /boot/firmware/cmdline.txt.meepearl.bak /boot/firmware/cmdline.txt

Sous Armbian, remettez plutôt ces deux fichiers en place :

.. warning::
   De même : ce que vous avez changé depuis dans ces fichiers est perdu.

.. code-block:: console

   $ sudo cp /boot/armbianEnv.txt.meepearl.bak /boot/armbianEnv.txt
   $ sudo cp /etc/fstab.meepearl.bak /etc/fstab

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

Vérifiez d'abord si le Raspberry Pi monte le disque au démarrage :

.. code-block:: console

   $ grep piusb /etc/fstab

Si la commande affiche une ligne, comme sous Armbian, supprimez cette ligne avec
``sudo nano /etc/fstab`` avant toute autre chose : avec cette ligne présente et le
fichier disparu, le Raspberry Pi ne démarre pas normalement. Sous Raspberry Pi
OS, le script n'ajoute aucune ligne de ce genre. Tapez ensuite
``sudo umount /mnt/usb_share`` ; la réponse « not mounted » convient aussi.

.. warning::
   ``/piusb.bin`` est le disque que voit l'imprimante. Le supprimer supprime
   définitivement tous les fichiers qu'il contient. Copiez d'abord ceux que vous
   voulez (voir `Garder ce qui compte`_).

.. code-block:: console

   $ sudo rm /piusb.bin
   $ sudo rmdir /mnt/usb_share

Ce que Meepearl a gardé
~~~~~~~~~~~~~~~~~~~~~~~

.. warning::
   ``/var/lib/meepearl`` contient votre mot de passe, votre code à usage unique,
   vos clés d'accès et le reste de ce que liste `Garder ce qui compte`_ : les
   réglages changés depuis la page, l'historique des impressions, vos résines.
   Le supprimer supprime tout cela, et la prochaine installation démarre sans mot
   de passe. ``/var/cache/meepearl`` ne contient que ce que Meepearl peut refaire.

.. code-block:: console

   $ sudo rm -r /var/lib/meepearl /var/cache/meepearl

Docker et RPM
-------------

Avec Docker, téléchargez la nouvelle image, arrêtez et supprimez le conteneur,
puis relancez-le avec la commande ``docker run`` de la section :ref:`Docker`. Le
volume ``meepearl-state`` garde le mot de passe et les réglages pendant ce temps :

.. code-block:: console

   $ docker pull ghcr.io/jpreculeau/meepearl
   $ docker stop meepearl
   $ docker rm meepearl

Une image que vous avez construite depuis les sources se reconstruit au lieu de
se télécharger. Dans le dossier qui contient ``meepearl``, tapez ces commandes à
la place de ``docker pull`` :

.. code-block:: console

   $ git -C meepearl pull
   $ docker build -t meepearl meepearl

Pour supprimer Meepearl, tapez seulement ``docker stop meepearl`` et
``docker rm meepearl``. Le volume reste.

.. warning::
   Supprimer le volume supprime le mot de passe, le code à usage unique, les
   clés d'accès et le reste de ce que liste `Garder ce qui compte`_ pour
   ``/var/lib/meepearl``. Un nouveau conteneur demande alors à la première
   personne qui ouvre la page de choisir un mot de passe.

.. code-block:: console

   $ docker volume rm meepearl-state

Avec le RPM, installez le fichier plus récent avec la commande de la section
:ref:`Les autres systèmes`, et désinstallez le paquet avec
``sudo dnf remove meepearl``. Les parties pare-feu et certificat du script
sont pour Debian 13 : sous Rocky Linux, RHEL et AlmaLinux, il n'y a rien à
défaire. Si Meepearl tournait, il est redémarré après une mise à jour.
