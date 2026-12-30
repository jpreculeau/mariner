Ce qu'il vous faut
==================

À la fin de cette page, vous saurez ce qu'il faut réunir avant de commencer :
une imprimante, un Raspberry Pi (ou un petit ordinateur monocarte semblable),
une carte microSD, une alimentation, deux liaisons entre le Raspberry Pi et
l'imprimante, et un ordinateur sur le même réseau. Rien n'est encore branché ni
installé.

L'imprimante
------------

Meepearl commande les imprimantes 3D à résine (MSLA) dont la carte contrôleur
(la carte électronique qui commande l'imprimante) est une carte ChiTu. La
plupart des imprimantes de ce type devraient fonctionner. La :doc:`liste des imprimantes testées <supported-printers>`
montre celles que la communauté de Mariner a confirmées.

Meepearl sait aussi parler à certaines imprimantes qui ont leur propre connexion au
réseau, ce qui n'a pas encore été essayé sur une vraie imprimante : voir
:ref:`Imprimantes jointes par le réseau`. Pour celles-là, il n'y a rien à câbler : ni
câble USB, ni liaison série, ni USB OTG, ni disque montré à l'imprimante. N'importe
quel ordinateur du même réseau qui peut faire tourner le paquet ou Docker convient.

Le Raspberry Pi
---------------

Meepearl tourne sur un petit ordinateur que vous reliez à l'imprimante. Le
script d'installation fourni avec le paquet, ``mariner3d-setup-pi`` (voir
:doc:`setup-script`), accepte deux sortes d'ordinateurs :

* un **Raspberry Pi**, sous Raspberry Pi OS ;
* un autre ordinateur monocarte, sous **Armbian**.

Sur tout autre système, le script s'arrête et indique que la plateforme n'est
pas prise en charge. ``--force`` lui fait poursuivre malgré tout, à vos risques
et périls. Ce guide suit un Raspberry Pi sous Raspberry Pi OS.

Quel que soit votre choix, l'ordinateur doit pouvoir se faire passer pour un
disque USB lorsqu'il est branché à un autre appareil. C'est ce qu'on appelle
l'USB OTG, et tous les ordinateurs monocartes n'en sont pas capables : cherchez
le vôtre dans la `liste des caractéristiques des Raspberry Pi
<https://en.wikipedia.org/wiki/Raspberry_Pi#Specifications>`_ (en anglais), ou
dans la documentation de votre ordinateur. Il lui faut aussi un moyen d'accéder
à votre réseau (ce guide utilise le Wi-Fi) et un port série pour parler à
l'imprimante.

Le paquet de Meepearl est construit pour les systèmes 64 bits (``arm64``, celui
qu'il faut à un Raspberry Pi sous Raspberry Pi OS 64 bits) et aussi pour les
systèmes 32 bits (``armhf``). Ce guide utilise celui en 64 bits : voir
:doc:`flash-the-card`.

La carte microSD
----------------

La carte contient le système du Raspberry Pi, Meepearl et les fichiers que
vous imprimerez. Les fichiers à imprimer sont gardés dans un gros fichier,
``/piusb.bin``, que le Raspberry Pi montre à l'imprimante comme un disque
USB. Le script d'installation le crée à la taille de 2048 Mo (2 Go) et l'écrit
en entier d'un coup : la carte perd donc cette place dès que le script a tourné.
La carte doit donc avoir de la place pour :

#. le système et Meepearl (la taille de l'image du système est donnée là où vous
   la téléchargez) ;
#. plus 2048 Mo pour le disque montré à l'imprimante ;
#. plus une marge.

Si vous voulez un disque plus grand, le script accepte ``--size`` suivi d'un
nombre de mégaoctets : la carte doit alors avoir ce nombre de mégaoctets libres
à la place des 2048 Mo.

L'alimentation
--------------

Le Raspberry Pi peut être alimenté de trois façons, jamais deux à la fois :

* un bloc d'alimentation branché sur son port d'alimentation ;
* un convertisseur de 12 V en 5 V alimenté par l'alimentation de l'imprimante
  elle-même : mesurez d'abord cette tension, car toutes les imprimantes ne
  fonctionnent pas en 12 V ;
* le 5 V de la carte contrôleur de l'imprimante, avec un Raspberry Pi Zero W ou Zero
  2 W seulement. C'est une alimentation de moins, mais une telle carte `donnerait
  environ 500 mA <https://github.com/rudetrooper/Octoprint-Chituboard>`_, ce qui
  laisse peu de marge, surtout avec une caméra. Dans les réglages, la section
  **Diagnostic** dit quand le Raspberry Pi est en sous-tension : regardez-la pendant
  une impression. Éteindre l'imprimante éteint alors aussitôt le Raspberry Pi :
  attendez la fin d'un envoi de fichier ou d'une mise à jour.

Voir :doc:`hardware-setup` pour savoir où le brancher.

Les deux liaisons
-----------------

Le Raspberry Pi est relié deux fois à l'imprimante :

* un **câble USB**, du port USB OTG du Raspberry Pi à une prise USB de la
  carte contrôleur de l'imprimante. Ce doit être un câble qui transporte des
  données : certains câbles ne transportent que le courant. C'est ainsi que
  l'imprimante voit les fichiers à imprimer ;
* une **liaison série** (quelques fils) entre le port série du Raspberry Pi
  et le port série de la carte contrôleur de l'imprimante. C'est ainsi que
  Meepearl envoie ses commandes à l'imprimante.

Voir :doc:`hardware-setup` pour le détail des deux.

Un ordinateur sur le même réseau
--------------------------------

Il vous faut un ordinateur, une tablette ou un téléphone sur le même réseau que
le Raspberry Pi, pour deux choses :

* ouvrir la page de Meepearl dans un navigateur, une fois qu'il tourne ;
* joindre le Raspberry Pi avec ``ssh`` (un programme, déjà présent sur la plupart
  des ordinateurs, qui ouvre depuis votre ordinateur un terminal sur le
  Raspberry Pi), afin de taper les commandes des pages suivantes depuis votre
  propre ordinateur : il n'y a ni écran ni clavier à brancher sur le Raspberry Pi.

Cet ordinateur écrit aussi le système sur la carte microSD : il lui faut un
emplacement pour carte SD ou microSD, ou un lecteur de cartes USB, et `Raspberry Pi
Imager <https://www.raspberrypi.com/software/>`_, un programme gratuit à y
installer.

Ce qu'il faut savoir
--------------------

Les commandes se tapent dans un terminal. Sous Windows, ouvrez *PowerShell*
depuis le menu Démarrer ; sous macOS, ouvrez *Terminal* ; sous Linux, ouvrez un
terminal. Dans les commandes de ces pages, ``$`` représente l'invite du
terminal (le texte qu'il affiche au début de la ligne où vous tapez) : ne le
tapez pas ; les lignes qui n'en ont pas sont ce que la commande affiche. Un mot entre ``<`` et ``>``, comme ``<name>``, est à
remplacer, chevrons compris. Quand un terminal demande un mot de passe, rien ne
s'affiche pendant que vous le tapez : tapez-le et appuyez sur Entrée.

Il n'y a rien de plus à savoir faire que taper quelques commandes avec ``ssh``. Les
pages suivantes les donnent une à une et disent ce que fait chacune. Le script
d'installation vous demande de choisir un mot de passe pour Meepearl (au moins
14 caractères) et vous dit ce qu'il faut faire ensuite. Les mots nouveaux sont
expliqués dans le :doc:`glossaire <glossary>`.

Page suivante : :doc:`hardware-setup`.
