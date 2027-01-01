Ce qu'il vous faut
==================

À la fin de cette page, vous saurez ce qu'il faut réunir avant de commencer :
une imprimante, un Raspberry Pi (ou un ordinateur monocarte semblable), une
carte microSD, une alimentation, deux liaisons entre le Raspberry Pi et
l'imprimante, et un ordinateur sur le même réseau.

Niveau de difficulté
--------------------

Intermédiaire. Il faut :

* ouvrir l'imprimante pour atteindre sa carte contrôleur ;
* brancher trois fils sur cette carte, et parfois souder des broches (un Raspberry Pi
  Zero est souvent vendu sans son connecteur) ;
* écrire un système sur une carte microSD ;
* ouvrir une session ``ssh`` et lancer un script.

Le câblage est la partie délicate : un fil sur la mauvaise broche peut détruire le
Raspberry Pi. Avec une imprimante que Meepearl peut piloter par le réseau, il n'y a rien à
ouvrir ni à câbler (voir ci-dessous).

Tout cela, câblage compris, se fait sous votre seule responsabilité, sans garantie ni
assistance : voir la note en haut de :doc:`install`.

L'imprimante
------------

Meepearl commande les imprimantes 3D à résine (MSLA) dont la carte contrôleur
(la carte mère de l'imprimante) est une carte ChiTu. La plupart des imprimantes
de ce type devraient fonctionner. La :doc:`liste des imprimantes testées
<supported-printers>` montre celles que la communauté de Mariner a confirmées.

Meepearl sait aussi parler à certaines imprimantes qui ont leur propre connexion au
réseau, ce qui n'a pas encore été essayé sur une vraie imprimante : voir
:ref:`Imprimantes jointes par le réseau`. Celles-là se passent aussi de Raspberry
Pi : n'importe quel ordinateur du même réseau qui peut faire tourner le paquet ou
Docker convient.

Le Raspberry Pi
---------------

Meepearl tourne sur un ordinateur monocarte que vous reliez à l'imprimante. Le
script d'installation fourni avec le paquet, ``meepearl-setup-pi`` (voir
:doc:`setup-script`), en accepte deux sortes :

* un **Raspberry Pi**, sous Raspberry Pi OS ;
* un autre ordinateur monocarte, sous **Armbian**.

Sur tout autre système, le script s'arrête et indique que la plateforme n'est
pas prise en charge. ``--force`` lui fait poursuivre malgré tout, à vos risques
et périls. Ce guide suit un Raspberry Pi sous Raspberry Pi OS.

Il lui faut trois choses :

* un port USB OTG, qui lui permet de se faire passer pour un disque USB. Tous
  les modèles n'en ont pas : cherchez le vôtre dans la `liste des
  caractéristiques des Raspberry Pi
  <https://en.wikipedia.org/wiki/Raspberry_Pi#Specifications>`_ (en anglais), ou
  dans la documentation de votre ordinateur ;
* un accès à votre réseau (ce guide utilise le Wi-Fi) ;
* un port série pour parler à l'imprimante.

Le paquet de Meepearl est construit pour les systèmes 64 bits (``arm64``) et
32 bits (``armhf``). Ce guide utilise Raspberry Pi OS 64 bits : voir
:doc:`flash-the-card`.

La carte microSD
----------------

La carte contient le système, Meepearl et les fichiers à imprimer. Ces fichiers
sont gardés dans un gros fichier, ``/piusb.bin``, que le Raspberry Pi montre à
l'imprimante comme un disque USB. Le script d'installation le crée à 2048 Mo
(2 Go) et l'écrit en entier d'un coup. La carte doit donc avoir de la place
pour :

#. le système et Meepearl (la taille de l'image du système est donnée là où vous
   la téléchargez) ;
#. plus 2048 Mo pour le disque montré à l'imprimante ;
#. plus une marge.

Pour un disque plus grand, donnez au script ``--size`` suivi d'un nombre de
mégaoctets : la carte doit alors avoir ce nombre de mégaoctets libres à la place
des 2048 Mo.

L'alimentation
--------------

Le Raspberry Pi peut être alimenté de trois façons, jamais deux à la fois :

* un bloc d'alimentation branché sur son port d'alimentation ;
* un convertisseur de 12 V en 5 V alimenté par l'alimentation de l'imprimante
  elle-même : mesurez d'abord cette tension, car toutes les imprimantes ne
  fonctionnent pas en 12 V ;
* le 5 V de la carte contrôleur de l'imprimante, avec un Raspberry Pi Zero W ou Zero
  2 W seulement. C'est une alimentation de moins, mais une carte contrôleur `donnerait
  environ 500 mA <https://github.com/rudetrooper/Octoprint-Chituboard>`_, ce qui
  laisse peu de marge, surtout avec une caméra. La page d'accueil le dit si le
  Raspberry Pi est en sous-tension pendant une impression (voir
  :ref:`help-under-voltage`). Éteindre l'imprimante éteint alors aussitôt le Raspberry Pi :
  attendez la fin d'un envoi de fichier ou d'une mise à jour.

Voir :doc:`hardware-setup` pour savoir où la brancher.

Les deux liaisons
-----------------

Deux liaisons relient le Raspberry Pi à l'imprimante :

* un **câble USB**, du port USB OTG du Raspberry Pi à une prise USB de la
  carte contrôleur de l'imprimante : c'est ainsi que l'imprimante voit les
  fichiers à imprimer. Il doit transporter des données : avec un câble qui ne
  transporte que le courant, l'imprimante ne voit aucun disque. Ses prises
  dépendent du modèle de Raspberry Pi ;
* une **liaison série**, trois fils entre le port série du Raspberry Pi et
  celui de la carte contrôleur de l'imprimante : c'est ainsi que Meepearl envoie
  ses commandes à l'imprimante.

Voir :doc:`hardware-setup` pour le détail des deux.

Un ordinateur sur le même réseau
--------------------------------

Un ordinateur sur le même réseau que le Raspberry Pi sert à trois choses :

* écrire le système sur la carte microSD : il lui faut un emplacement pour
  carte, ou un lecteur de cartes USB, et `Raspberry Pi Imager
  <https://www.raspberrypi.com/software/>`_ ;
* ouvrir la session ``ssh`` où se tapent les commandes des pages suivantes : il
  n'y a ni écran ni clavier à brancher sur le Raspberry Pi ;
* ouvrir la page de Meepearl dans un navigateur. Pour cela, une tablette ou un
  téléphone conviennent aussi.

Comment lire les commandes
--------------------------

Dans les commandes de ces pages, ``$`` représente l'invite du terminal : ne le
tapez pas. Les lignes qui n'en ont pas sont ce que la commande affiche. Un mot
entre ``<`` et ``>``, comme ``<name>``, est à remplacer, chevrons compris.

Le script d'installation vous demande de choisir un mot de passe pour Meepearl,
d'au moins 14 caractères. Le :doc:`glossaire <glossary>` définit les
termes techniques.

Page suivante : :doc:`hardware-setup`.
