Relier le Raspberry Pi à l'imprimante
=====================================

À la fin de cette page, le Raspberry Pi sera relié à la carte contrôleur de
l'imprimante (la carte électronique qui la commande) par deux liaisons, USB et
série, et vous saurez d'où vient son alimentation. Il n'est pas encore démarré :
sa carte microSD se prépare à la page suivante.

À quoi servent les deux liaisons
--------------------------------

* **USB** : c'est ainsi que l'imprimante reçoit ses fichiers. Le Raspberry Pi
  montre à l'imprimante un disque USB, un fichier nommé ``/piusb.bin`` que
  Meepearl remplit avec les fichiers à imprimer. L'imprimante les lit comme elle
  le ferait sur une clé USB.
* **Série** : c'est ainsi que Meepearl parle à l'imprimante. Il envoie les
  commandes (lancer une impression, la mettre en pause, la reprendre,
  l'arrêter, etc.) et lit ce que l'imprimante répond. Sur le Raspberry Pi,
  c'est le port que le logiciel appelle ``/dev/serial0``, utilisé à la vitesse
  de ``115200`` bauds (bits par seconde).

Le câblage est le plus difficile, il vient donc en premier. Le reste se fait depuis votre
ordinateur : la carte microSD, le paquet, puis un script qui règle les deux liaisons sur
le Raspberry Pi (:doc:`setup-script`).

Les branchements
----------------

.. list-table::
   :header-rows: 1
   :widths: 14 28 28 30

   * - Liaison
     - Côté Raspberry Pi
     - Côté imprimante
     - Ce qu'elle transporte
   * - USB
     - Le port USB OTG (celui qui lui permet de se faire passer pour un disque
       USB)
     - Le port USB de la carte contrôleur
     - Les fichiers à imprimer, montrés comme un disque USB
   * - Série
     - Le port série
     - Le port série de la carte contrôleur
     - Les commandes envoyées à l'imprimante, et ses réponses
   * - Alimentation
     - Le port d'alimentation (le Raspberry Pi 4B fait exception : voir
       l'étape 1 ci-dessous)
     - Un bloc d'alimentation, ou un convertisseur de 12 V en 5 V alimenté par
       l'alimentation de l'imprimante elle-même ; pour un Zero W ou un
       Zero 2 W, voir aussi :doc:`requirements`
     - Le courant dont le Raspberry Pi a besoin pour fonctionner

Ce qu'il faut vérifier sur votre imprimante
-------------------------------------------

Les imprimantes ne sont pas toutes construites de la même façon, et cette page
ne peut pas donner un brochage (le rôle de chaque broche) qui convienne à
toutes. Avant de brancher quoi
que ce soit, cherchez dans la documentation de votre imprimante, ou dans le
brochage de sa carte contrôleur :

* où se trouvent le port USB et le port série de la carte contrôleur, et s'il
  faut ouvrir l'imprimante pour les atteindre ;
* quel fil du port série est lequel, et comment il rejoint la broche
  correspondante du port série du Raspberry Pi.

La documentation du Raspberry Pi donne la position de son port USB OTG, de son
port d'alimentation et de ses broches série.

Sur un Raspberry Pi proprement dit (les broches d'un autre ordinateur monocarte
peuvent différer), le port série ``/dev/serial0`` est sur la broche 8 (TX) et
la broche 10 (RX) du connecteur de 40 broches, et la broche 6 est une masse
(GND, la référence commune des tensions). Les fils se croisent : le TX du Raspberry Pi va au RX de l'imprimante, le
RX du Raspberry Pi au TX de l'imprimante, et les deux masses sont reliées. Les
broches du Raspberry Pi fonctionnent en 3,3 V. Vérifiez que le port de
l'imprimante fonctionne lui aussi en 3,3 V : du 5 V sur le RX du Raspberry Pi
l'endommage.

Sur une ELEGOO Saturn S, le port série est le connecteur J6 de la carte contrôleur : GND,
TX, RX et 5 V. Deux propriétaires y ont branché le leur, et l'un d'eux a `noté les fils
<https://github.com/Lippy1968/SaturnP4/blob/main/docs/BRINGUP.md>`_ (en anglais). Fiez-vous
à ce qui est inscrit sur votre carte, pas à la couleur des fils.

.. warning::

   Ne branchez pas la ligne 5 V de la liaison série, sauf si vous voulez que la
   carte contrôleur de l'imprimante alimente votre Raspberry Pi (cela peut
   marcher avec un Pi Zero W ou Zero 2 W ; les autres modèles n'y arriveront probablement
   pas). Il en va de même pour la ligne 5 V du câble USB : mettez un petit
   morceau de ruban adhésif sur le seul contact 5 V de la fiche USB pour
   l'isoler, et laissez les autres contacts à nu : ils transportent les données.
   Si le Raspberry Pi est alimenté par la carte contrôleur de l'imprimante, ne
   branchez pas en plus son port d'alimentation.

Ordre des opérations
--------------------

#. Choisissez le câble de la liaison USB. Il doit transporter des données : avec
   un câble qui ne transporte que le courant, l'imprimante ne voit aucun
   disque. Avec un Raspberry Pi 3A+, les deux bouts sont la grande prise USB
   rectangulaire (USB-A mâle vers USB-A mâle). Avec un Raspberry Pi Zero W ou
   Zero 2 W, le bout côté Raspberry Pi est en Micro-USB, dans la prise marquée
   ``USB``, pas dans celle marquée ``PWR IN``. Avec un Raspberry Pi 4B, c'est de
   l'USB-C : cette prise est à la fois son port d'alimentation et son port USB
   OTG ; une fois celle-ci reliée à l'imprimante, le Raspberry Pi prend donc
   son courant par son connecteur à broches : une alimentation 5 V de 3 A,
   ou un convertisseur de 12 V en 5 V qui donne 3 A, jamais la ligne 5 V de la
   liaison série. Mettez du ruban adhésif sur le seul contact 5 V de la fiche USB, comme
   le dit l'avertissement ci-dessus : deux alimentations ne doivent pas être
   reliées. Le + de cette alimentation (ou du convertisseur) va à la broche 2
   ou 4, son - à la broche 9 ou à une autre masse (la broche 6 porte la masse de
   la liaison série). Vérifiez deux fois avant de
   mettre sous tension : ces broches n'ont aucune protection, et des fils
   inversés détruisent le Raspberry Pi.
#. Faites la liaison série entre le port série du Raspberry Pi et le port série
   de la carte contrôleur de l'imprimante.
#. Faites la liaison USB, du port USB OTG du Raspberry Pi au port USB de la
   carte contrôleur. Lisez d'abord l'avertissement ci-dessus.
#. Décidez d'où vient l'alimentation, et ne la branchez sur le port
   d'alimentation du Raspberry Pi (sur un Raspberry Pi 4B, les broches de
   l'étape 1) qu'une fois prête la carte microSD de la page suivante.

Un guide extérieur
------------------

Cet `article de blog
<https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/>`_ (en anglais) de
Luiz Ribeiro, qui a commencé Mariner, est un guide extérieur. Il montre le même
câblage en détail pour une Elegoo Mars Pro, et peut servir d'exemple pour une
autre imprimante.

Page suivante : :doc:`flash-the-card`.
