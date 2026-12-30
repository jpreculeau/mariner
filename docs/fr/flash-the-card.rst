Préparer la carte microSD
=========================

À la fin de cette page, le Raspberry Pi démarrera depuis une carte qui contient
Raspberry Pi OS, il aura rejoint votre réseau, et vous aurez ouvert une session
dessus avec ``ssh``. La page suivante y installe Meepearl.

Le système à mettre sur la carte
--------------------------------

Utilisez **Raspberry Pi OS Lite (64-bit)**, basé sur Debian 13 (``trixie``) : dans
Raspberry Pi Imager, il se trouve sous *Raspberry Pi OS (other)*. La version
complète convient aussi. Le paquet de Meepearl est fait aussi pour ``bookworm``,
mais l'obtention d'un certificat et la mise en place d'un pare-feu demandent
Debian 13 ou un système qui en dérive. Le système 64 bits prend le paquet
``arm64``.

Dans les réglages de Raspberry Pi Imager, réglez ces quatre éléments avant
d'écrire la carte : les pages suivantes s'appuient dessus.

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
       suivantes. Ne l'appelez pas ``meepearl`` : le paquet de Meepearl crée
       lui-même un compte de ce nom, et ne fonctionnera pas sous un compte que
       vous auriez créé.
   * - Le réseau Wi-Fi (son nom, son mot de passe et son pays)
     - C'est ainsi que le Raspberry Pi rejoint votre réseau, et donc que vous le
       joignez, sans câble. Un Raspberry Pi Zero W ou Zero 2 W ne rejoint qu'un
       réseau 2,4 GHz.
   * - ``ssh`` activé
     - Toutes les commandes des pages suivantes se tapent dans une session
       ouverte avec ``ssh``.

Écrivez la carte, puis mettez-la dans le Raspberry Pi.

Premier démarrage
-----------------

Une fois le câblage fait (voir :doc:`hardware-setup`), alimentez le Raspberry Pi,
et laissez-lui le temps de démarrer et de rejoindre le réseau Wi-Fi.

Retrouver le Raspberry Pi sur le réseau
---------------------------------------

Depuis votre ordinateur, ouvrez une session avec ``ssh``, en donnant le compte
et le nom d'hôte que vous avez réglés :

.. code-block:: console

   $ ssh <account>@<name>.local

Si ce nom ne reçoit aucune réponse, utilisez à sa place l'adresse numérique du
Raspberry Pi, comme dans ``ssh <account>@192.168.1.20`` : la page
d'administration de votre box (le routeur) la montre.

Laissez cette session ouverte pour la page suivante.

Page suivante : :doc:`install`.
