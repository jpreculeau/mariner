Relier le Raspberry Pi à l'imprimante
=====================================

À la fin de cette page, le Raspberry Pi sera relié à la carte contrôleur de
l'imprimante par deux liaisons, USB et série, et vous saurez d'où vient son
alimentation. Il n'est pas encore démarré : sa carte microSD se prépare à la
page suivante.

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
     - Le port USB OTG
     - Le port USB de la carte contrôleur
     - Les fichiers à imprimer : l'imprimante les lit comme sur une clé USB
   * - Série
     - Le port série, ``/dev/serial0``, utilisé à ``115200`` bauds
     - Le port série de la carte contrôleur
     - Les commandes envoyées à l'imprimante (lancer, mettre en pause, arrêter,
       etc.), et ses réponses
   * - Alimentation
     - Le port d'alimentation (le Raspberry Pi 4B fait exception : voir
       `Alimenter un Raspberry Pi 4B`_)
     - Un bloc d'alimentation, ou un convertisseur de 12 V en 5 V alimenté par
       l'alimentation de l'imprimante elle-même ; pour un Zero W ou un
       Zero 2 W, voir aussi :doc:`requirements`
     - Le 5 V du Raspberry Pi

Ce qu'il faut vérifier sur votre imprimante
-------------------------------------------

Aucun brochage ne vaut pour toutes les imprimantes. Avant de brancher quoi que
ce soit, cherchez dans la documentation de votre imprimante, ou de sa carte
contrôleur :

* où se trouvent le port USB et le port série de la carte contrôleur ;
* quelle broche du port série est TX, laquelle est RX et laquelle est la masse,
  et à quelle tension elles fonctionnent.

Sur un Raspberry Pi, le port série est sur la broche 8 (TX) et la broche 10 (RX)
du connecteur de 40 broches, et la broche 6 est une masse (GND) ; un autre
ordinateur monocarte donne les siennes dans sa documentation. Les fils se
croisent : le TX du Raspberry Pi va au RX de l'imprimante, le RX du Raspberry
Pi au TX de l'imprimante, et les deux masses sont reliées. Les broches du
Raspberry Pi fonctionnent en 3,3 V. Vérifiez que le port de l'imprimante
fonctionne lui aussi en 3,3 V : du 5 V sur le RX du Raspberry Pi l'endommage.

Sur une Elegoo Saturn S, le port série est le connecteur J6 de la carte contrôleur : GND,
TX, RX et 5 V. Deux propriétaires y ont branché le leur, et l'un d'eux a `noté les fils
<https://github.com/Lippy1968/SaturnP4/blob/main/docs/BRINGUP.md>`_ (en anglais). Fiez-vous
à ce qui est inscrit sur votre carte, pas à la couleur des fils. L'ordinateur
de ce propriétaire a sa propre alimentation, et le 5 V de J6 y reste non branché :
l'avertissement ci-dessous dit quand il peut servir.

.. warning::

   Une seule alimentation doit alimenter le Raspberry Pi. Ne laissez passer aucun
   5 V venant de l'imprimante, sauf si sa carte contrôleur doit alimenter un
   Raspberry Pi Zero W ou Zero 2 W (les autres modèles demandent probablement
   plus qu'elle ne donne) :

   * laissez la broche 5 V du port série non branchée ;
   * mettez un petit morceau de ruban adhésif sur le seul contact 5 V de la
     fiche USB, et laissez les autres contacts à nu : ils transportent les
     données.

   Si le Raspberry Pi est alimenté par la carte contrôleur de l'imprimante, ne
   branchez pas en plus son port d'alimentation.

Ordre des opérations
--------------------

#. Débranchez l'imprimante du secteur, puis ouvrez-la.
#. Faites la liaison série : trois fils entre le port série du Raspberry Pi et
   celui de la carte contrôleur de l'imprimante.
#. Faites la liaison USB, du port USB OTG du Raspberry Pi au port USB de la
   carte contrôleur, son contact 5 V couvert comme le dit l'avertissement
   ci-dessus. Le câble dépend du modèle :

   * Raspberry Pi 3A+ : USB-A mâle vers USB-A mâle ;
   * Raspberry Pi Zero W ou Zero 2 W : Micro-USB côté Raspberry Pi, dans la
     prise marquée ``USB``, pas dans celle marquée ``PWR IN`` ;
   * Raspberry Pi 4B : USB-C côté Raspberry Pi.

#. Décidez d'où vient l'alimentation, et ne la branchez sur le port
   d'alimentation du Raspberry Pi (sur un Raspberry Pi 4B, sur son connecteur
   à broches) qu'une fois prête la carte microSD de la page suivante.

Alimenter un Raspberry Pi 4B
----------------------------

La prise USB-C d'un Raspberry Pi 4B est à la fois son port d'alimentation et
son port USB OTG. Une fois celle-ci reliée à l'imprimante, il prend son courant
par son connecteur à broches : une alimentation 5 V de 3 A, ou un convertisseur
de 12 V en 5 V qui donne 3 A, jamais le 5 V du port série. Le + de cette
alimentation (ou du convertisseur) va à la broche 2 ou 4, son - à la broche 9
ou à une autre masse (la broche 6 porte la masse de la liaison série). Mettez
du ruban adhésif sur le contact 5 V de la fiche USB, comme le dit
l'avertissement ci-dessus : deux alimentations ne doivent pas être reliées.

Vérifiez deux fois avant de mettre sous tension : ces broches n'ont aucune
protection, et des fils inversés détruisent le Raspberry Pi.

Un guide extérieur
------------------

Cet `article de blog
<https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/>`_ (en anglais) de
Luiz Ribeiro, qui a lancé Mariner, montre le même câblage en détail pour une
Elegoo Mars Pro, et peut servir d'exemple pour une autre imprimante.

Page suivante : :doc:`flash-the-card`.
