Installer Meepearl
==================

À la fin de cette page, le paquet de Meepearl sera installé sur le Raspberry Pi.
Meepearl ne tourne pas encore : la page suivante le met en place et le démarre.
Les commandes se tapent dans la session ``ssh`` ouverte à la fin de
:doc:`flash-the-card`, sauf ``scp``, qui se lance sur votre ordinateur.

.. note::
   **Sans garantie ni assistance.**
   Meepearl est un logiciel libre, fourni gratuitement et en l'état, sans garantie d'aucune sorte.
   Vous l'installez et l'utilisez sous votre seule responsabilité, y compris pour les dommages causés
   à l'imprimante, au matériel relié, aux impressions ou aux données. Dans toute la mesure permise
   par la loi applicable, ses auteurs et contributeurs, ceux de Mariner compris, ne peuvent en être
   tenus responsables ; rien ici n'écarte une garantie ou une responsabilité que la loi interdit d'exclure.

   Aucune assistance n'est fournie : les tickets sont les bienvenus, sans engagement de réponse ni
   de correction. La `licence MIT
   <https://github.com/jpreculeau/meepearl/blob/master/LICENSE.txt>`_ s'applique.

Quel fichier
------------

Meepearl est fourni en paquet ``.deb``, construit pour une version de Debian et
une architecture. Le nom du fichier dit lesquelles :

.. code-block:: text

   meepearl_<version>-1+<codename>_<arch>.deb

Le cas que suit ce guide est un Raspberry Pi sous Raspberry Pi OS 64 bits, basé
sur Debian 13 : son fichier est ``meepearl_<version>-1+trixie_arm64.deb``. Pour
savoir ce que fait tourner votre Raspberry Pi :

.. code-block:: console

   $ grep VERSION_CODENAME /etc/os-release
   VERSION_CODENAME=trixie
   $ dpkg --print-architecture
   arm64

Prenez le fichier dont le nom contient ces deux mots. Les paquets sont construits
pour :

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
du projet liste les fichiers de chaque version. Prenez celui de votre version et
de votre architecture.

Une version pas encore publiée
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pour essayer une version qui n'est pas encore sortie, prenez son paquet dans
une exécution (*run*) du workflow ``Build .deb on demand``, sur
la page *Actions* du projet. Il faut être connecté à un compte GitHub pour
télécharger un artefact. Une exécution démarre quand une branche dont le nom
commence par ``build-deb/`` est poussée, ou à la main par le propriétaire du
projet. Ouvrez l'exécution qu'on vous a dit d'essayer. Ses fichiers sont listés
sous *Artifacts*, vers le bas de sa page :

* ``meepearl-trixie-arm64`` est celui d'un Raspberry Pi sous Raspberry Pi OS
  64 bits. Le nom est ``meepearl-<codename>-<arch>`` : une exécution démarrée à
  la main peut demander ``bookworm`` ou ``amd64``, et le nom le dit alors ;
* ``meepearl-trixie-amd64-tried`` n'est pas pour le Raspberry Pi : c'est la
  copie que l'exécution installe dans un conteneur propre pour vérifier que le
  paquet s'installe.

Un artefact se télécharge en ``.zip``, avec le ``.deb`` dedans. L'exécution
garde ses fichiers 7 jours. La version d'un tel paquet contient ``~dev`` et un
nombre, comme ``<version>~dev<number>`` : elle se classe avant la version
publiée qui suit.

Le copier sur le Raspberry Pi
-----------------------------

Dans les deux cas, le fichier se retrouve dans le dossier personnel de votre
compte sur le Raspberry Pi.

* **Depuis votre ordinateur**, avec ``scp``, depuis le dossier où se trouve le
  fichier. Les deux-points à la fin font partie de la commande :

  .. code-block:: console

     $ scp meepearl_<version>-1+trixie_arm64.deb <account>@<name>.local:

  ``<account>`` est le nom du compte et ``<name>`` le nom d'hôte, ceux que vous
  avez donnés en préparant la carte microSD.
* **Depuis le Raspberry Pi**, avec ``wget`` et l'adresse du fichier sur la page
  des versions :

  .. code-block:: console

     $ wget <address of the file>

  Cela ne marche pas pour le fichier d'une exécution, qui demande un navigateur
  connecté à GitHub : passez par ``scp``.

Vérifier d'abord le fichier
---------------------------

Ceci vaut pour les fichiers d'une version publiée. Un paquet pris dans une exécution
de ``Build .deb on demand`` n'a ni liste ni attestation.

Cette étape est facultative : elle assure qu'un fichier est bien celui que ce
projet a construit. La page des versions propose aussi
``meepearl-update.txt``, la liste des fichiers ``.deb`` avec leurs empreintes, et sa
signature, ``meepearl-update.txt.sig``. Téléchargez les deux à côté du paquet, avec
une clé du projet (un fichier ``.pem`` de `dist/update-keys
<https://github.com/jpreculeau/meepearl/tree/master/dist/update-keys>`_), puis :

.. code-block:: console

   $ openssl pkeyutl -verify -rawin -pubin -inkey <key>.pem -in meepearl-update.txt -sigfile meepearl-update.txt.sig
   $ sha256sum meepearl_<version>-1+trixie_arm64.deb
   $ cat meepearl-update.txt

La première commande dit ``Signature Verified Successfully`` (signature vérifiée) avec
l'une des clés du projet : une version n'est signée qu'avec une seule d'entre elles. Si
elle dit ``Signature Verification Failure``, essayez l'autre fichier ``.pem`` ; si aucun
ne convient, n'installez pas le fichier. L'empreinte que donne la deuxième commande
doit figurer dans la liste, sur la ligne de votre version de Debian et de votre
architecture. Pour n'importe quel fichier d'une version publiée, le ``.rpm``
compris, la commande de GitHub dit si le workflow de ce projet l'a construit :
``gh attestation verify <file> --repo jpreculeau/meepearl``.

L'installer
-----------

Gardez le ``./`` devant le nom : sans lui, ``apt`` cherche un paquet de ce nom
dans ses dépôts au lieu du fichier.

.. code-block:: console

   $ sudo apt install ./meepearl_<version>-1+trixie_arm64.deb

Vers la fin de ce qu'il affiche, une ligne de Meepearl donne l'étape suivante,
le choix du mot de passe et le démarrage :

.. code-block:: console

   meepearl: to choose Meepearl's password and start it: sudo meepearl-setup-pi

L'installation a créé le compte sous lequel Meepearl tourne. Elle n'a pas démarré
Meepearl, et ne l'a pas activé au démarrage du Raspberry Pi : Meepearl ne tourne
pas tant que son mot de passe n'est pas choisi. Pour le vérifier :

.. code-block:: console

   $ systemctl status meepearl

Sur la ligne ``Loaded:``, le texte dit ``disabled`` (le ``enabled`` qui vient
après ``preset:`` ne compte pas), et sur la ligne ``Active:``, ``inactive
(dead)``.

Si l'installation affiche aussi, avant cette ligne,
« meepearl: the account "meepearl" (uid <n>) is not the system account this
package makes. » (le compte « meepearl » n'est pas le compte système que crée ce
paquet), c'est qu'un compte de ce nom existait déjà : celui que vous avez créé
dans Raspberry Pi Imager. Le script ne mettra pas Meepearl en place sous ce
compte, et ce compte ne peut pas être renommé depuis sa propre session, qui est
celle où vous êtes. Préparez de nouveau la carte microSD avec un autre nom de
compte (voir :doc:`flash-the-card`), puis reprenez cette page au début.

Installer un fichier plus récent
--------------------------------

Un fichier plus récent s'installe avec la même commande. Vos réglages dans
``/etc/meepearl`` restent. Si vous avez modifié ``/etc/meepearl/config.toml`` et
que le nouveau paquet en apporte un autre, ``dpkg`` demande quoi en faire :
appuyez sur Entrée pour garder le vôtre. Un Meepearl qui tournait est redémarré
sur la nouvelle version ; un Meepearl que vous aviez arrêté reste arrêté.
:doc:`upgrading-and-uninstalling` dit quoi sauvegarder d'abord, comment revenir
en arrière et comment désinstaller Meepearl.

Si le paquet de Mariner est installé
------------------------------------

Installez celui-ci par-dessus, comme ci-dessus : il prend la place de
``mariner3d`` et reprend vos réglages. :ref:`Venir de Mariner` dit quand le
faire, quoi sauvegarder d'abord et quoi supprimer ensuite.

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

   $ sudo dnf install ./meepearl-<version>-1.el9.<arch>.rpm

Docker
~~~~~~

Meepearl est publié en image Docker multi-architecture sur le GitHub Container
Registry :

.. code-block:: console

   $ docker run -d \
       --name meepearl \
       --device /dev/ttyUSB0:/dev/serial0 \
       -v /mnt/usb_share:/mnt/usb_share \
       -v meepearl-state:/var/lib/meepearl \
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

Le volume ``meepearl-state`` garde le mot de passe de Meepearl, la clé de ses
sessions et les réglages changés depuis sa page : sans lui, ils sont perdus à
chaque fois que le conteneur est recréé, et la première personne qui ouvre la
page choisit un nouveau mot de passe. Voir :doc:`password-and-settings`.

Pour montrer l'imprimante dans Maison d'Apple, le conteneur doit être sur le réseau
de sa machine hôte : voir :doc:`homekit`.

Pour récupérer l'image avant de la lancer :

.. code-block:: console

   $ docker pull ghcr.io/jpreculeau/meepearl

.. note::
   Sur un Raspberry Pi relié à l'imprimante, prenez le paquet : il met aussi en
   place le disque que voit l'imprimante. L'image ne contient que Meepearl. Avec
   Docker, vous préparez vous-même la machine hôte : la fonction gadget USB et
   le port série, comme le dit la section :ref:`Faire la même chose à la main`, et le
   disque, monté sur ``/mnt/usb_share`` pour que le compte du conteneur puisse y
   écrire. Les commandes que le paquet utilise pour le disque sont dans
   ``dist/scripts/gadget-start``, dans les sources : mettez les nombres
   qu'affiche ``docker run --rm --entrypoint id ghcr.io/jpreculeau/meepearl`` à
   la place de ``$(id -u meepearl)`` et de ``$(id -g meepearl)``.

   La page demande à la première personne qui l'ouvre de choisir le mot de
   passe : ouvrez-la dès que le conteneur tourne. Voir :doc:`password-and-settings`.

Page suivante : :doc:`setup-script`.
