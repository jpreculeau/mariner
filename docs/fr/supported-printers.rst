Imprimantes prises en charge
============================

La communauté de `Mariner <https://github.com/mariner3d/mariner>`_, sur lequel Meepearl est
bâti, a confirmé que ces imprimantes fonctionnent avec Mariner :

- Anycubic Photon
- Elegoo Mars
- Elegoo Mars Pro
- Elegoo Mars 2
- Elegoo Mars 2 Pro
- Elegoo Mars 3
- Elegoo Saturn
- Phrozen Sonic Mighty 4K
- Phrozen Sonic Mini 4K
- Creality LD-002H
- Creality LD-002R
- Voxelab Proxima
- Peopoly Phenom L
- EPAX E10/X10

Meepearl leur parle avec ce qu'il reprend de Mariner : elles devraient donc fonctionner aussi
avec lui, mais n'ont pas été réessayées. Meepearl lui-même n'a été essayé que sur une Elegoo
Saturn S, reliée à un Raspberry Pi.

D'autres imprimantes à carte ChiTu fonctionnent probablement sans aucune modification du
logiciel. Dites-nous comment cela s'est passé si vous utilisez Meepearl avec l'une d'elles,
qu'elle soit dans cette liste ou non !

Imprimantes jointes par le réseau
---------------------------------

Meepearl peut aussi parler à une imprimante qui a sa propre connexion au réseau, sans câble
entre les deux. **Cette liaison n'a encore été essayée sur aucune vraie imprimante** : les
échanges suivent le protocole publié et sont vérifiés avec une imprimante simulée. Restez à côté
de la vôtre pour la première impression, et dites-nous comment cela s'est passé.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Protocole
     - ``link``
     - Imprimantes
   * - SDCP v3
     - ``"sdcp"``
     - Celles dont le fabricant dit qu'elles parlent SDCP version 3.0.0, sur le port 3030. Outre les fichiers ``.ctb``,
       Meepearl accepte les ``.goo``, le format des imprimantes ELEGOO en réseau. C'est vérifié sur des fichiers faits par
       UVtools, pas sur un fichier du trancheur d'ELEGOO, et pas encore sur une imprimante
   * - Odyssey
     - ``"odyssey"``
     - Celles qui utilisent `Odyssey <https://github.com/Open-Resin-Alliance/Odyssey>`_, le micrologiciel
       libre de l'Open Resin Alliance, sur le port 12357. Elles impriment des fichiers ``.sl1``, et Meepearl ne prend alors que ceux-là
   * - Prusa SL1 et SL1S
     - ``"prusa_sl1"``
     - Celles de Prusa, par leur propre interface de réseau. La SL1 imprime des fichiers ``.sl1``, et la SL1S des
       fichiers ``.sl1s`` : tranchez pour la vôtre. Le mot de passe
       que leur écran montre avec les réglages de réseau se donne dans les réglages de la page : il est gardé dans le dossier d'état,
       jamais remontré, et seulement prouvé à l'imprimante, pas envoyé. Une impression peut y attendre que quelqu'un verse la
       résine, et une impression en pause doit être reprise avant de pouvoir être arrêtée

Choisissez-le dans les réglages de la page (voir :doc:`screens`) ou dans :doc:`le fichier de
configuration <configuration>`. Ensuite :

- l'imprimante imprime depuis sa propre mémoire. Meepearl lui envoie d'abord le fichier, ce
  qui prend de quelques secondes à quelques minutes ; la page d'accueil montre où il en est,
  et l'envoi peut être abandonné. L'impression commence quand le fichier est entièrement
  arrivé, si l'imprimante se dit toujours au repos ;
- la couche en cours est celle que l'imprimante annonce ;
- l'imprimante doit être sur le réseau local : Meepearl ne parle à aucune autre adresse.
  Donnez-lui une adresse fixe dans votre box ;
- Meepearl ne la redémarre pas, et ne montre pas sa caméra.

D'autres sont **seulement suivies** : ce qu'on sait de la façon de leur parler suffit pour dire ce
qu'elles font, pas pour être sûr de l'effet d'une commande. La page montre l'impression en cours,
sans bouton pour la lancer, la mettre en pause ou l'arrêter, ni pour envoyer un fichier.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Imprimante
     - ``link``
     - Ce que Meepearl montre
   * - Elegoo Saturn 3 Ultra, avec le premier SDCP
     - ``"sdcp_first"``
     - L'état, le fichier et la couche
   * - Creality Halot
     - ``"halot"``
     - L'état, le fichier et la couche. Elle demande le mot de passe choisi sur son écran, à donner dans les réglages de la page.
       Cette imprimante le fait envoyer sous une forme que toute personne sur votre réseau peut défaire : prenez-en un qui ne serve nulle part ailleurs
   * - Anycubic avec Wi-Fi
     - ``"anycubic"``
     - L'état, le fichier et, si les nombres qu'elle donne s'accordent entre eux, la couche

Profils d'imprimante
--------------------

Un profil dit ce qui est vrai de toutes les imprimantes d'un même modèle. Meepearl est
fourni avec celui de la plupart des imprimantes ci-dessus, dans le dossier
``meepearl/profiles`` de son dépôt, un fichier par modèle ; choisissez le vôtre dans les
réglages de la page, ou ajoutez-le (voir :doc:`screens`). Un fichier se présente ainsi :

.. code-block:: toml

   brand = "ELEGOO"
   model = "Saturn S"
   resolution = "4098x2560"
   xyz_size = "196.704x122.88x210"
   vat_ml = 500
   sources = ["https://example.com/the-page-that-says-so"]

- ``brand`` et ``model`` : la marque et le modèle que les trancheurs affichent,
  64 caractères au plus chacun ;
- ``resolution`` : les pixels de l'écran, tels que le trancheur les écrit dans ses
  fichiers ;
- ``xyz_size`` : le volume d'impression en millimètres ;
- ``vat_ml`` : la contenance de la cuve en millilitres de résine. À omettre si elle n'est
  pas connue ;
- ``built_in`` : ce que l'imprimante possède déjà, parmi ``"heater"`` (chauffage),
  ``"fan"`` (ventilation) et ``"light"`` (lumière), comme dans ``built_in = ["heater"]``. À
  omettre s'il n'y a rien. Meepearl ne demande alors rien à ce sujet dans sa liaison avec Home
  Assistant. Il ne le commande pas : aucun moyen documenté de le faire n'est connu ;
- ``sources`` : les adresses ``https`` où vérifier ces valeurs. Meepearl ne les ouvre
  jamais.

Il ne peut rien contenir d'autre : un profil ne change aucun autre réglage.

Pour que le vôtre soit fourni avec Meepearl, ouvrez une *pull request* qui ajoute son
fichier, nommé d'après la marque et le modèle (``elegoo-saturn-s.toml``). Chaque valeur
doit se trouver à l'une de ses ``sources`` : la page ou la notice du fabricant, ou les
profils d'imprimantes d'un trancheur. Pour la cuve, que les fabricants indiquent
rarement, une mesure jusqu'au repère MAX convient, si un commentaire du fichier le dit.
Ce qui ne peut pas être vérifié n'y est pas mis.

Page suivante : :doc:`requirements`.
