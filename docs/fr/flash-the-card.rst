Préparer la carte microSD
=========================

À la fin de cette page, le Raspberry Pi démarrera depuis une carte qui contient
Raspberry Pi OS, il aura rejoint votre réseau, et vous aurez ouvert une session
dessus avec ``ssh``. La page suivante y installe Meepearl.

Le système à mettre sur la carte
--------------------------------

Utilisez **Raspberry Pi OS Lite (64-bit)**, basé sur Debian 13 (``trixie``) : le
Raspberry Pi tourne sans écran, la version Lite suffit donc, et la version
complète convient aussi. Dans Raspberry Pi Imager, il se trouve sous *Raspberry
Pi OS (other)* (les autres versions de Raspberry Pi OS). Le paquet de Meepearl
est fait pour ``trixie`` et pour ``bookworm``, et les parties de Meepearl qui
obtiennent un certificat et mettent en place un pare-feu ont besoin de Debian 13
ou d'un système qui en dérive : ``trixie`` est le choix qui ne laisse rien de
côté. Le système 64 bits est celui qui prend le paquet ``arm64``.

Raspberry Pi Imager écrit le système sur la carte. Ses réglages permettent de
remplir quelques informations avant l'écriture de la carte, pour que le
Raspberry Pi soit prêt dès son premier démarrage, sans écran ni clavier. Réglez
ces quatre éléments, car les pages suivantes s'appuient dessus :

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Ce qu'il faut régler
     - Pourquoi les pages suivantes en ont besoin
   * - Le nom d'hôte
     - Il donne le nom par lequel vous joignez le Raspberry Pi : un Raspberry Pi
       nommé ``printer`` se joint à l'adresse ``printer.local``. La page de Meepearl est
       alors à ``https://printer.local:5443/`` (voir :doc:`HTTPS <https>`), et
       vous tapez ce nom dans ``ssh``.
   * - Le compte (un nom d'utilisateur et un mot de passe)
     - C'est le compte avec lequel vous vous connectez par ``ssh``, et celui
       dont ``sudo`` demande le mot de passe dans les commandes des pages
       suivantes. Ne l'appelez pas ``mariner`` : le paquet de Meepearl crée
       lui-même un compte de ce nom, et ne fonctionnera pas sous un compte que
       vous auriez créé.
   * - Le réseau Wi-Fi (son nom, son mot de passe et son pays)
     - C'est ainsi que le Raspberry Pi rejoint votre réseau, et donc que vous le
       joignez, sans câble. Un Raspberry Pi Zero 2 W ne rejoint qu'un réseau
       2,4 GHz.
   * - ``ssh`` activé
     - Toutes les commandes des pages suivantes se tapent dans une session
       ouverte avec ``ssh``.

Écrivez la carte, puis mettez-la dans le Raspberry Pi.

Premier démarrage
-----------------

Une fois le câblage fait (voir :doc:`hardware-setup`), alimentez le Raspberry Pi.
Laissez-lui le temps de finir de démarrer : avec le réseau Wi-Fi réglé sur la
carte, il le rejoint tout seul.

Retrouver le Raspberry Pi sur le réseau
---------------------------------------

Depuis votre ordinateur, ouvrez une session avec ``ssh``, en donnant le compte
et le nom d'hôte que vous avez réglés :

.. code-block:: console

   $ ssh <account>@<name>.local

Remplacez <account> par le nom du compte et <name> par le nom d'hôte.

La première fois, ``ssh`` demande si vous êtes sûr de vouloir continuer à vous
connecter (*Are you sure you want to continue connecting*) : tapez ``yes`` et
appuyez sur Entrée. Il demande ensuite le mot de passe du compte.

Pour un Raspberry Pi nommé ``printer``, le nom est ``printer.local``. Si ce nom
ne reçoit aucune réponse, utilisez à sa place l'adresse numérique du Raspberry
Pi, comme dans ``ssh <account>@192.168.1.20`` : la page d'administration de
votre box Internet (le routeur), ou n'importe quel outil qui liste les appareils de votre réseau,
la montre.

Quand la session s'ouvre, vous êtes sur le Raspberry Pi, et les commandes que
vous tapez s'exécutent là. Laissez cette session ouverte pour la page suivante.

Page suivante : :doc:`install`.
