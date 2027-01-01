HomeKit
=======

Meepearl peut montrer l'imprimante dans **Maison**, l'application domotique d'Apple sur
l'iPhone et l'iPad, sans rien entre les deux : ni autre programme, ni autre appareil. C'est
facultatif, et coupé tant que vous ne le demandez pas.

Maison n'a aucun type d'accessoire pour une imprimante 3D : ni avancement, ni image. Meepearl
lui donne deux capteurs, ce qui suffit pour vous prévenir et lancer vos automatisations :

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Dans Maison
     - Quand il s'active
   * - **Impression en cours**
     - Une impression est en cours, même en pause. Il se désactive quand elle est finie.
       Tant que l'imprimante ne répond pas, il reste comme il était, et Maison le dit inactif.
   * - **Imprimante à voir**
     - Pendant une minute, quand il y a quelque chose à faire ou à voir : une impression est
       finie ou a été arrêtée ; elle est en pause pour que vous vérifiiez son accroche, ou ne s'y est pas mise comme prévu ; une caméra ne voit plus rien grandir sous le plateau (voir :ref:`help-not-growing`) ; une
       impression qui attendait, ou dont le fichier était d'abord envoyé à l'imprimante, n'a
       pas été lancée ; l'imprimante ne répond plus en pleine impression ; ou le chauffage, la
       ventilation ou un robot ne fait pas ce qui lui a été demandé.

**Rien dans Maison ne peut faire bouger l'imprimante ni lancer une impression.** Pour cela, il y
a la page de Meepearl.

.. contents:: Sur cette page
   :local:
   :depth: 2

.. _help-homekit-link:

Montrer l'imprimante dans Maison
--------------------------------

#. Dans les réglages de Meepearl, onglet **Équipements**, partie **HomeKit**, appuyez sur
   **Montrer dans Maison**. Après quelques secondes, un code de huit chiffres s'affiche.
#. Sur l'iPhone, relié au même réseau que l'imprimante, ouvrez Maison, touchez **+**, puis
   l'ajout d'un accessoire, puis les options pour celui qui n'a pas de code à scanner.
   Choisissez l'imprimante dans la liste.
#. Tapez le code. Maison dit que l'accessoire n'est pas certifié : c'est le cas de tout ce qui
   n'est pas vendu avec le label d'Apple. Ajoutez-le quand même.
#. La page de Meepearl dit alors que l'imprimante est dans Maison.

Pour être prévenu sur le téléphone, ouvrez l'accessoire dans Maison, puis ses réglages, et
activez les notifications des capteurs que vous voulez.

Loin de la maison, l'application a besoin d'un concentrateur pour joindre les accessoires : une
Apple TV ou un HomePod qui reste sur place. Sans lui, tout fonctionne, mais chez vous seulement.

Si vous utilisez déjà Home Assistant
------------------------------------

Son propre pont vers HomeKit peut montrer dans Maison tout ce qu'il connaît, chauffage et
lumière compris. Relier Meepearl à Home Assistant par :doc:`mqtt` est alors un autre chemin vers
le même endroit. Choisissez l'un des deux : sinon, vous seriez prévenu deux fois.

Si l'imprimante n'est pas dans la liste
---------------------------------------

- L'iPhone et l'ordinateur de l'imprimante doivent être sur le même réseau. Un réseau pour les
  invités, ou une box qui sépare le Wi-Fi du câble, cache l'un à l'autre.
- Un pare-feu sur cet ordinateur doit laisser le réseau local joindre les ports 51827 (TCP) et
  5353 (UDP). Celui de Meepearl le fait.
- Avec Docker, le conteneur doit être sur le réseau de sa machine hôte : ``--network host`` à la
  place des deux options ``-p``, sous Linux. Lancé comme le dit :doc:`install`, il est sur un
  réseau à lui, où aucun iPhone ne le trouve.
- Désactivez puis réactivez : **Retirer de Maison**, puis **Montrer dans Maison**. Le code
  change, et ceux qui avaient l'imprimante dans Maison doivent l'ajouter de nouveau.
- Le journal de Meepearl dit pourquoi quand cela ne fonctionne pas (voir
  :doc:`troubleshooting`).

Ce qui est gardé, et ce que cela demande
----------------------------------------

Meepearl ne parle qu'à l'iPhone, sur le réseau local, et à personne sur Internet : n'ouvrez
pas le port 51827 vers l'extérieur sur votre box. Le code ne sert qu'une fois : quand un
téléphone est jumelé, aucun autre ne peut l'être avec lui, et c'est depuis Maison que vous
partagez l'imprimante. Retirée de Maison, l'imprimante reçoit un autre code pour le téléphone
suivant. Après cinq codes erronés, plus aucun n'est accepté pendant une minute.

Ce qui prouve le jumelage est gardé dans ``homekit.keys``, dans le dossier où Meepearl garde
son mot de passe, que seul son compte peut lire. **Retirer de Maison** le supprime, pour tous
les téléphones. Supprimez aussi l'accessoire dans Maison : le téléphone ne le fait pas de
lui-même.

Il faut un système 64 bits, et environ 20 Mo de mémoire : presque rien tant que ce n'est pas
activé, et elle est libérée au redémarrage de Meepearl qui suit la désactivation. Les
impressions doivent être suivies pour que les capteurs disent ce qui se passe : voir
``[follow] enabled`` et ``[sdcp] history_enabled`` dans :doc:`configuration`.

Cela a été essayé avec un programme qui se comporte comme un iPhone, pas encore avec un vrai
iPhone.
