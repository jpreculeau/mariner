Imprimantes prises en charge
============================

Notre communauté a confirmé que les imprimantes suivantes fonctionnent avec
Mariner :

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

D'autres imprimantes fonctionnent probablement avec Mariner, sans aucune
modification du logiciel. Dites-nous si vous réussissez à utiliser Mariner avec
une autre imprimante !

Profils d'imprimante
--------------------

Un profil dit ce qui est vrai de toutes les imprimantes d'un même modèle. Mariner est
fourni avec celui de la plupart des imprimantes ci-dessus, dans le dossier
``mariner/profiles`` de son dépôt, un fichier par modèle ; choisissez le vôtre dans les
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
  omettre s'il n'y a rien. Mariner ne demande alors rien à ce sujet dans sa liaison avec Home
  Assistant. Il ne le commande pas : aucun moyen documenté de le faire n'est connu ;
- ``sources`` : les adresses ``https`` où vérifier ces valeurs. Mariner ne les ouvre
  jamais.

Il ne peut rien contenir d'autre : un profil ne change aucun autre réglage.

Pour que le vôtre soit fourni avec Mariner, ouvrez une *pull request* qui ajoute son
fichier, nommé d'après la marque et le modèle (``elegoo-saturn-s.toml``). Chaque valeur
doit se trouver à l'une de ses ``sources`` : la page ou la notice du fabricant, ou les
profils d'imprimantes d'un trancheur. Pour la cuve, que les fabricants indiquent
rarement, une mesure jusqu'au repère MAX convient, si un commentaire du fichier le dit.
Ce qui ne peut pas être vérifié n'y est pas mis.

Page suivante : :doc:`requirements`.
