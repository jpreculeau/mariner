Installer Meepearl
==================

À la fin de cette page, le paquet de Meepearl sera installé sur le Raspberry Pi.
Meepearl ne tourne pas encore : la page suivante le met en place et le démarre.
Toutes les commandes ci-dessous se tapent dans la session ``ssh`` que vous avez
ouverte à la fin de la page précédente (:doc:`flash-the-card`), sauf celle qui
copie un fichier, qui le précise.

.. note::
   Ce logiciel est fourni « tel quel », sans garantie d'aucune sorte. Rien ne
   garantit qu'il fonctionnera avec votre imprimante, ni qu'il ne
   l'endommagera pas. Vous l'utilisez à vos risques et périls.

Quel fichier
------------

Meepearl se présente sous la forme d'un fichier ``.deb``, le genre de paquet que
Debian et Raspberry Pi OS installent. Un ``.deb`` est fait pour une version de
Debian et une architecture, et le nom du fichier dit lesquelles :

.. code-block:: text

   mariner3d_<version>-1+<codename>_<arch>.deb

Le cas que suit ce guide est un Raspberry Pi sous Raspberry Pi OS 64 bits, basé
sur Debian 13 : son fichier est ``mariner3d_<version>-1+trixie_arm64.deb``. Pour
savoir ce que fait tourner votre Raspberry Pi, tapez ces deux commandes dans la
session ``ssh``. Elles affichent le nom de code de la version et l'architecture :

.. code-block:: console

   $ grep VERSION_CODENAME /etc/os-release
   VERSION_CODENAME=trixie
   $ dpkg --print-architecture
   arm64

Si les vôtres affichent d'autres mots, prenez le fichier qui les a dans son nom.
Les paquets sont faits pour :

* la version : ``trixie`` (Debian 13) ou ``bookworm`` (Debian 12) ;
* l'architecture : ``arm64`` (un Raspberry Pi sous Raspberry Pi OS 64 bits, et
  d'autres ordinateurs monocartes ARM 64 bits), ``amd64`` (un ordinateur 64 bits
  ordinaire) ou ``armhf`` (Raspberry Pi OS 32 bits, et les premiers modèles : Pi
  Zero W et Pi 1).

Les versions d'Ubuntu n'ont pas de paquet à elles. Utilisez Docker (voir
`Les autres systèmes`_ plus bas), ou un système basé sur Debian ``bookworm`` ou
``trixie``, comme le sont beaucoup de versions de Raspberry Pi OS.

Où le prendre
-------------

.. note::
   Aucune version de Meepearl n'est encore publiée : la page des versions n'a aucun
   fichier, et ni le ``.rpm`` ni l'image Docker ne peuvent être téléchargés. D'ici là,
   prenez le ``.deb`` d'une exécution, comme le dit `Une version pas encore
   publiée`_ (``arm64`` ou ``amd64`` seulement : il n'y en a pas pour ``armhf``),
   ou fabriquez l'image Docker depuis les sources : ``git clone
   https://github.com/jpreculeau/meepearl.git``, puis ``docker build -t meepearl
   meepearl``, et mettez ``meepearl`` à la place de ``ghcr.io/jpreculeau/meepearl``
   dans les commandes ``docker run`` ci-dessous. Ne tapez pas ``docker pull`` : l'image
   est déjà sur votre ordinateur. ``docker build`` demande BuildKit, fourni avec les paquets de
   Docker ; avec ceux de Debian (trixie ou plus récente), installez
   aussi ``docker-buildx``.

Depuis la page des versions
~~~~~~~~~~~~~~~~~~~~~~~~~~~

La `page des versions <https://github.com/jpreculeau/meepearl/releases>`_ (*releases*)
de ce fork liste les fichiers de chaque version. Prenez celui de votre version et
de votre architecture.

Une version pas encore publiée
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pour essayer une version qui n'est pas encore sortie, prenez son paquet dans
une exécution (*run*) du workflow ``Build .deb on demand``, sur
la page *Actions* du projet. Télécharger un artefact demande d'être connecté à
un compte GitHub. Une exécution démarre quand une branche dont le nom commence
par ``build-deb/`` est envoyée, ou à la main par le propriétaire du projet.
Ouvrez l'exécution qu'on vous a dit d'essayer. Vers le bas de sa page, les
fichiers qu'elle a faits sont listés sous *Artifacts* :

* ``mariner3d-trixie-arm64`` est celui d'un Raspberry Pi sous Raspberry Pi OS
  64 bits. Le nom est ``mariner3d-<codename>-<arch>`` : une exécution démarrée à
  la main peut demander ``bookworm`` ou ``amd64``, et le nom le dit alors ;
* ``mariner3d-trixie-amd64-tried`` n'est pas celui du Raspberry Pi. C'est la
  copie que l'exécution installe dans un conteneur propre pour vérifier que le
  paquet s'installe : laissez-la.

Un artefact se télécharge sous la forme d'un fichier ``.zip``. Ouvrez le
``.zip`` sur votre ordinateur : le ``.deb`` est dedans. L'exécution garde ses
fichiers 7 jours. La version dans le nom d'un paquet de ce genre contient
``~dev`` et un nombre, comme ``<version>~dev<number>`` ; elle est plus petite
que celle de la version publiée qui suit.

Le copier sur le Raspberry Pi
-----------------------------

Dans les deux cas, le fichier se retrouve dans le dossier personnel de votre
compte sur le Raspberry Pi.

* **Depuis votre ordinateur**, avec ``scp``. Cette commande se tape dans un
  terminal sur votre ordinateur, dans le dossier où se trouve le fichier, et
  non dans la session ``ssh``. Les deux-points à la fin en font partie :

  .. code-block:: console

     $ scp mariner3d_<version>-1+trixie_arm64.deb <account>@<name>.local:

  Remplacez ``<account>`` par le nom du compte et ``<name>`` par le nom d'hôte,
  ceux que vous avez donnés en préparant la carte microSD ; mettez le nom complet de votre fichier à la place de celui
  ci-dessus (tapez ses premières lettres puis appuyez sur la touche Tab). Si le
  fichier est dans votre dossier *Downloads* (Téléchargements), tapez d'abord
  ``cd Downloads``. La commande demande le mot de passe du compte.
* **Depuis le Raspberry Pi**, avec ``wget``, dans la session ``ssh``. Copiez
  l'adresse du fichier sur la page des versions (le lien de son nom), et tapez-la
  après ``wget`` :

  .. code-block:: console

     $ wget <address of the file>

  Un fichier de la page d'une exécution se copie avec ``scp``, pas de cette
  façon.

Dans la session ``ssh``, vérifiez que le fichier est là :

.. code-block:: console

   $ ls *.deb

La commande affiche le nom du fichier. Si elle n'affiche rien, la copie n'est
pas arrivée dans ce dossier : recommencez.

L'installer
-----------

Dans la session ``ssh``, donnez le nom du fichier après ``./``, ce qui dit à
``apt`` que c'est un fichier de ce dossier :

.. code-block:: console

   $ sudo apt install ./mariner3d_<version>-1+trixie_arm64.deb

Tapez ``./mariner3d_`` puis appuyez sur la touche Tab, et le shell complète le
reste du nom. ``sudo`` demande le mot de passe de votre compte. ``apt`` liste ce
qu'il va installer, et vous demande de confirmer.

Vers la fin de ce qu'il affiche, une ligne de Meepearl rappelle l'étape
suivante :

.. code-block:: console

   mariner3d: to choose Meepearl's password and start it: sudo mariner3d-setup-pi

Cette ligne dit, en anglais : « pour choisir le mot de passe de Meepearl et le
démarrer : sudo mariner3d-setup-pi ». C'est la commande de la page suivante.

L'installation a créé un compte sous lequel Meepearl tourne. Elle n'a pas démarré
Meepearl, et ne l'a pas activé au démarrage du Raspberry Pi : Meepearl ne tourne
pas tant que son mot de passe n'est pas choisi. Pour le voir, tapez :

.. code-block:: console

   $ systemctl status mariner3d

Sur la ligne ``Loaded:``, le texte dit ``disabled`` (désactivé ; le ``enabled``
qui vient après ``preset:`` ne compte pas), et sur la ligne ``Active:``,
``inactive (dead)`` (arrêté). C'est normal pour le moment.

Si l'installation affiche aussi, avant cette ligne,
« mariner3d: the account "mariner" (uid <n>) is not the system account this
package makes. » (le compte « mariner » n'est pas le compte système
que crée ce paquet ; <n> est un numéro),
c'est qu'un compte de ce nom existait déjà : c'est celui que vous avez créé dans
Raspberry Pi Imager. Le script ne mettra pas Meepearl en place sous ce compte, et
ce compte ne peut pas être renommé depuis sa propre session, qui est celle où
vous êtes. Préparez de nouveau la carte microSD avec un autre nom de compte
(voir :doc:`flash-the-card`), puis refaites cette page depuis le début.

Vérifier d'abord le fichier
---------------------------

Ceci vaut pour les fichiers d'une version publiée. Un paquet pris dans une exécution
de ``Build .deb on demand`` n'a ni liste ni attestation.

Ce n'est pas obligatoire, mais vous pouvez vous assurer qu'un fichier est bien celui
que ce projet a fabriqué. La page des versions propose aussi
``mariner3d-update.txt``, la liste des fichiers ``.deb`` avec leurs empreintes, et sa
signature, ``mariner3d-update.txt.sig``. Téléchargez les deux à côté du paquet, avec
une clé du projet (un fichier ``.pem`` de `dist/update-keys
<https://github.com/jpreculeau/meepearl/tree/master/dist/update-keys>`_), puis :

.. code-block:: console

   $ openssl pkeyutl -verify -rawin -pubin -inkey <key>.pem -in mariner3d-update.txt -sigfile mariner3d-update.txt.sig
   $ sha256sum mariner3d_<version>-1+trixie_arm64.deb
   $ cat mariner3d-update.txt

La première commande dit ``Signature Verified Successfully`` (signature vérifiée) avec
l'une des clés du projet : une version n'est signée qu'avec une seule d'entre elles. Si
elle dit ``Signature Verification Failure``, essayez l'autre fichier ``.pem`` ; si aucun
ne convient, n'installez pas le fichier. L'empreinte que donne la deuxième commande est
dans la liste, sur la ligne de votre version de
Debian et de votre architecture. Pour n'importe quel fichier d'une version publiée, le
``.rpm`` compris, la
commande de GitHub dit s'il a été fabriqué par le workflow de ce projet : ``gh
attestation verify <file> --repo jpreculeau/meepearl``.

Installer un fichier plus récent
--------------------------------

Un fichier plus récent s'installe avec la même commande. Vos réglages dans
``/etc/mariner`` restent. Si vous avez modifié ``/etc/mariner/config.toml`` et
que le nouveau paquet en apporte un autre, ``dpkg`` demande quoi en faire :
appuyez sur Entrée pour garder le vôtre. Un Meepearl qui tournait est redémarré
sur la nouvelle version ; un Meepearl que vous aviez arrêté reste arrêté.
Pour savoir ce qu'il faut sauvegarder d'abord, comment revenir en arrière et
comment désinstaller Meepearl, voir :doc:`upgrading-and-uninstalling`.

Si vous aviez le paquet d'origine
---------------------------------

Si vous aviez le paquet d'origine, installé depuis son propre dépôt, installez
celui-ci par-dessus comme ci-dessus : vos réglages dans ``/etc/mariner``
restent (si apt demande quoi faire de ``config.toml``, appuyez sur Entrée pour
garder le vôtre). Une fois ce paquet-ci installé par-dessus, Meepearl continue de
tourner. Le paquet d'origine n'avait pas de mot de passe : choisissez-en un
aussitôt, avec ``sudo mariner set-password``. D'ici là, la première personne qui
ouvre la page depuis votre réseau le choisit. Supprimez ensuite le trousseau de clés de
l'ancien dépôt, pour qu'un ``apt upgrade`` ultérieur ne ramène pas le paquet
d'origine :

.. code-block:: console

   $ sudo apt purge alejandro-md-keyring

apt montre ce qu'il va supprimer : le trousseau de clés seulement. S'il liste
aussi ``mariner3d``, répondez ``n`` : le ``mariner3d`` installé est encore celui
d'origine, installez donc d'abord ce paquet-ci.

Les autres systèmes
-------------------

Rocky Linux, RHEL et AlmaLinux 9
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Des paquets RPM sont construits pour EL9 et tournent avec le ``python3.12`` que
fournit EL9, que dnf installe comme dépendance. Fedora n'est pas une cible
testée.

Téléchargez le ``.rpm`` de votre architecture (``x86_64`` ou ``aarch64``) sur la
`page des versions <https://github.com/jpreculeau/meepearl/releases>`_ et
installez-le :

.. code-block:: console

   $ sudo dnf install ./mariner3d-<version>-1.el9.<arch>.rpm

Docker
~~~~~~

Meepearl est disponible sous la forme d'une image Docker multi-architecture,
publiée sur le GitHub Container Registry :

.. code-block:: console

   $ docker run -d \
       --name mariner \
       --device /dev/ttyUSB0:/dev/serial0 \
       -v /mnt/usb_share:/mnt/usb_share \
       -v mariner-state:/var/lib/mariner \
       -p 0.0.0.0:5000:5000 \
       -p 0.0.0.0:5443:5443 \
       ghcr.io/jpreculeau/meepearl

L'image lit le port série de l'imprimante à ``/dev/serial0`` (le
``serial_port`` de son ``config.toml``) : l'option de périphérique lui donne
donc le port de votre machine hôte, ici ``/dev/ttyUSB0``, sous ce nom.
Changez la partie de gauche pour votre port.

Gardez le ``0.0.0.0:`` devant les ports : sans lui, un visiteur venu en IPv6 peut
passer pour un ordinateur de la maison (voir
:ref:`Quand Internet passe pour le réseau local`).

Le volume ``mariner-state`` garde le mot de passe de Meepearl, la clé de ses
sessions et les réglages changés depuis sa page : sans lui, ils sont perdus à
chaque fois que le conteneur est refait, et la première personne qui ouvre la
page choisit un nouveau mot de passe. Voir :doc:`password-and-settings`.

Pour montrer l'imprimante dans Maison d'Apple, le conteneur doit être sur le réseau
de sa machine hôte : voir :doc:`homekit`.

Pour récupérer l'image avant de la lancer :

.. code-block:: console

   $ docker pull ghcr.io/jpreculeau/meepearl

.. note::
   Sur un Raspberry Pi relié à l'imprimante, prenez le paquet : il met aussi en
   place le disque que voit l'imprimante. L'image ne contient que Meepearl : avec
   Docker, vous préparez vous-même la machine hôte : la fonction gadget USB et
   le port série, comme le dit la section :ref:`Faire la même chose à la main`, et le
   disque, monté sur ``/mnt/usb_share`` pour que le compte du conteneur puisse y
   écrire. Les commandes que le paquet utilise pour le disque sont dans
   ``dist/scripts/gadget-start``, dans les sources : mettez les nombres
   qu'affiche ``docker run --rm --entrypoint id ghcr.io/jpreculeau/meepearl`` à
   la place de ``$(id -u mariner)`` et de ``$(id -g mariner)``.

   La page demande à la première personne qui l'ouvre de choisir le mot de
   passe : ouvrez-la dès que le conteneur tourne. Voir :doc:`password-and-settings`.

Page suivante : :doc:`setup-script`.
