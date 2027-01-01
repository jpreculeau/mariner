Référence de la configuration
=============================

Les réglages de Meepearl s'écrivent dans un seul petit fichier texte, et
chaque réglage a une valeur par défaut quand le fichier l'omet. Cette page les
liste tous : le nom de chaque réglage, sa valeur par défaut, ce qu'il fait, et les valeurs
qu'il accepte. La plupart des installations n'ont
jamais besoin d'en changer : les pages sur :doc:`HTTPS <https>`, sur :doc:`Internet <internet>`, sur
:doc:`l'impression en réseau <network-printing>` et
sur :doc:`le mot de passe et les réglages de la page
<password-and-settings>` disent lesquels changer, et quand.

Comment le fichier s'écrit
--------------------------

Le fichier est au format TOML. Quelques lignes en montrent presque tout :

.. code-block:: toml

   # A line that starts with a hash is a comment: Meepearl ignores it.
   log_level = "INFO"            # text goes in double quotes
   [http]                        # a section: its settings follow it
   port = 5000                   # a number is written as it is
   allowed_hosts = ["printer.example.org", "meepearl.home"]   # a list
   [https]
   enabled = true                # yes or no is written true or false

Les commentaires de cet exemple disent : une ligne qui commence par un dièse (#)
est un commentaire, que Meepearl ignore ; un texte s'écrit entre guillemets droits ;
``[http]`` ouvre une section, et ses réglages la suivent ; un nombre s'écrit tel
quel ; une liste s'écrit entre crochets ; oui ou non s'écrit ``true`` ou
``false``.

Les réglages qui appartiennent à une section (``[http]``, ``[https]`` et ainsi de
suite) s'écrivent sous la ligne qui la nomme. Les quelques-uns qui n'appartiennent
à aucune s'écrivent en haut du fichier, avant toute section. Sur cette page, un
réglage d'une section est nommé avec sa section devant, comme dans ``[http] port``.

Où les réglages sont gardés
---------------------------

Là où Meepearl est installé depuis le paquet, il lit
``/etc/meepearl/config.toml``. Pour changer un réglage, modifiez ce fichier :

.. code-block:: console

   $ sudo nano /etc/meepearl/config.toml

Les fichiers nommés ``*.toml`` dans ``/etc/meepearl/config.d`` sont lus après lui,
dans l'ordre de leurs noms : ``10-first.toml`` avant ``20-second.toml``. Chacun
ne change que ce qu'il règle, réglage par réglage ; le reste demeure comme les
fichiers précédents l'ont laissé. Une liste ou un texte qu'un fichier ultérieur
règle remplace le précédent en entier. Le dossier et chaque fichier qu'il contient
doivent appartenir à root, et personne d'autre ne doit pouvoir y écrire ; un nom
qui commence par un point, ou qui ne se termine pas par ``.toml``, n'est pas lu.
La partie certificat de :doc:`internet` laisse ses
réglages dans un fichier de ce dossier.

Là où Meepearl est lancé à la main, et non comme un service, il lit le premier de
``config.toml`` dans le dossier d'où il est lancé, ``~/.meepearl/config.toml``
dans le dossier personnel du compte sous lequel il tourne, et
``/etc/meepearl/config.toml``. Les fichiers de ``config.d`` ne sont lus qu'après
``/etc/meepearl/config.toml``. Les commandes comme ``sudo meepearl set-password``
agissent pour le service : elles lisent ``/etc/meepearl/config.toml``, puis les
fichiers de ``config.d``, et aucun autre.

Un fichier qui n'est pas correct
--------------------------------

Un fichier de ``config.d`` que Meepearl ne peut pas utiliser (il appartient à
quelqu'un d'autre, tout le monde peut y écrire, c'est un lien, ou ce n'est pas du
TOML valide) est écarté, et Meepearl démarre avec le reste. Le journal le dit au
démarrage, dans une ligne qui commence par « Configuration: », et :doc:`troubleshooting` montre
comment le lire. ``/etc/meepearl/config.toml`` lui-même doit être du TOML valide :
s'il ne l'est pas, Meepearl s'arrête aussitôt, et le service le relance toutes les
quelques secondes, pour qu'il s'arrête de nouveau. Son journal (``journalctl -u
meepearl -e``) montre alors, à chaque fois,
juste au-dessus des lignes de systemd sur l'arrêt, une ligne qui dit ce qui ne va
pas : le plus souvent ``TomlDecodeError``, avec la ligne et la colonne de
l'erreur. Corrigez-la, puis lancez ``sudo systemctl restart meepearl``.

Le traitement d'une valeur du mauvais type dépend du réglage.
Là où une entrée ci-dessous dit que la valeur est écartée ou qu'une autre
valeur est utilisée, Meepearl prend la valeur par défaut, et
le dit dans le journal au démarrage, pour qu'une erreur ne passe pas inaperçue.
Les autres ne sont pas vérifiés d'aussi près : écrivez les nombres comme des
nombres, true ou false sans guillemets, et une liste entre crochets. Sinon la
valeur peut être mal lue en silence : ``history_enabled = "false"``, entre
guillemets, laisse l'historique activé. Un ``[printer] baudrate`` illisible laisse
l'imprimante hors d'atteinte. Un nombre illisible sous ``[sdcp]`` empêche
l'interface SDCP de démarrer. Un ``[http] port`` illisible empêche Meepearl de
démarrer.

Prendre un changement en compte
-------------------------------

Meepearl lit les fichiers une seule fois, à son démarrage. Après un changement,
redémarrez-le :

.. code-block:: console

   $ sudo systemctl restart meepearl

Quelques réglages peuvent aussi être changés depuis la page de Meepearl une fois
connecté (``printer_display_name``, ``printer_profile``, ``printer_link``, ``uvtools_enabled``,
``sdcp_enabled``, ``assume_printer_off``, ``adhesion_check``, ``stir_before_print``, ``stir_after_hours``, ``octoprint_enabled`` et ``printer_later``, qui fait que la page
ne demande plus quelle est l'imprimante), comme l'explique :doc:`la page du mot de passe et des réglages <password-and-settings>`. Ce qui est changé là est gardé dans le dossier d'état et passe avant les
fichiers. Parmi eux, ``uvtools_enabled`` et ``sdcp_enabled`` sont lus au
démarrage de Meepearl : changés depuis la page, ils gardent l'ancienne valeur
jusqu'au redémarrage de Meepearl, et le journal les nomme. La page propose de
redémarrer Meepearl là où il tourne comme un service. Un certificat renouvelé par
un programme à part est pris en compte en quelques secondes, sans redémarrage
(voir :doc:`HTTPS <https>`).

Les réglages
------------

Chaque tableau ci-dessous donne le réglage, sa valeur par défaut,
et ce qu'il fait. Là où le fichier qu'installe le paquet donne à un réglage une
autre valeur que celle-là, l'entrée le dit. Les sections viennent dans l'ordre de
ce fichier.

Hors de toute section
~~~~~~~~~~~~~~~~~~~~~

Écrits en haut du fichier, avant la première section.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``files_directory``
     - ``"/mnt/usb_share"``
     - Le dossier où sont gardés les fichiers à imprimer : les fichiers envoyés depuis la page web ou depuis un trancheur arrivent ici, et la page les liste. C'est en général le dossier partagé avec l'imprimante par le gadget USB.
   * - ``log_level``
     - ``"INFO"``
     - La quantité de ce que Meepearl écrit dans son journal : l'un de ``"DEBUG"``, ``"INFO"``, ``"WARNING"``, ``"ERROR"`` ou ``"CRITICAL"``, en majuscules ou non. Toute autre valeur donne ``"INFO"``.

La section [printer]
~~~~~~~~~~~~~~~~~~~~

Comment Meepearl parle à l'imprimante. Voir :doc:`la page sur le branchement <hardware-setup>` pour le câblage.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[printer] display_name``
     - non défini
     - Le nom affiché pour l'imprimante dans l'état de l'impression, et le nom de modèle que les clients du réseau affichent, sauf si ``[sdcp] machine_name``, ou un modèle choisi dans les réglages de la page, dit autrement. Utile avec plusieurs imprimantes, chacune avec son propre Meepearl. Il peut aussi être réglé depuis la page, qui l'emporte alors ; vidé là, la valeur du fichier revient.
   * - ``[printer] serial_port``
     - ``"/dev/serial0"``
     - Le port série auquel la carte contrôleur de l'imprimante est reliée. La valeur par défaut convient sur un Raspberry Pi câblé comme le décrit la page sur le branchement.
   * - ``[printer] baudrate``
     - ``115200``
     - La vitesse de la liaison série, en nombre entier. Ne la changez que pour une imprimante qui utilise une autre vitesse.
   * - ``[printer] link``
     - ``"serial"``
     - Comment Meepearl joint l'imprimante : ``"serial"`` par le port série ci-dessus, ou par le réseau, ``"sdcp"``, ``"odyssey"``, ``"prusa_sl1"``, ``"sdcp_first"``, ``"halot"`` ou ``"anycubic"`` (voir :ref:`Imprimantes jointes par le réseau`). Il peut aussi être réglé depuis la page, qui l'emporte alors. Avec une autre valeur, l'imprimante passe pour une imprimante qui ne répond pas, et le journal le dit.
   * - ``[printer] address``
     - non défini
     - Le nom ou l'adresse IP d'une imprimante jointe par le réseau, sans ``http://`` ni port. Elle doit être sur le réseau local.

La section [http]
~~~~~~~~~~~~~~~~~

Où la page de Meepearl est servie, et ce qu'elle accepte. Les noms et les adresses sont expliqués dans :doc:`internet` et dans :doc:`HTTPS <https>`.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[http] host``
     - ``"0.0.0.0"``
     - L'adresse sur laquelle Meepearl écoute. ``"0.0.0.0"`` veut dire toutes les adresses de ce Raspberry Pi : ne l'utilisez que sur un réseau de confiance.
   * - ``[http] port``
     - ``5050``
     - Le port TCP sur lequel Meepearl écoute, pour la page et pour les trancheurs. Meepearl n'a pas le droit d'utiliser un port inférieur à 1024. Le fichier qu'installe Meepearl règle ``5000`` : avec le fichier tel qu'installé, la page est au port 5000, et non 5050. Là où la page est servie en HTTPS, les navigateurs sont renvoyés vers ``[https] port``.
   * - ``[http] allowed_hosts``
     - ``[]``
     - Les noms auxquels Meepearl répond, en plus de son adresse IP et des noms d'un réseau local. Nécessaire seulement pour le joindre sous un autre nom, donné sans port. Un texte seul à la place d'une liste compte comme une liste d'un élément ; ``"*"`` autorise n'importe quel nom.
   * - ``[http] allowed_origins``
     - ``[]``
     - Les adresses auxquelles la page de Meepearl est servie quand un relais (nginx, Caddy) se tient devant lui et demande sous un autre nom, un autre port ou un autre schéma (http ou https) que celui qu'a utilisé le navigateur. Chacune s'écrit comme le navigateur la montre, schéma compris, comme dans ``"https://printer.example.org"``.
   * - ``[http] max_upload_size_mb``
     - ``2048``
     - Le plus gros fichier accepté, en mégaoctets, depuis la page comme depuis les trancheurs. Ce doit être un nombre entier supérieur à zéro : toute autre valeur est écartée, 2048 est utilisé, et le journal le dit.
   * - ``[http] spool_directory``
     - ``"/var/tmp"``
     - L'endroit où un fichier est gardé pendant son arrivée, avant d'être placé dans le dossier des fichiers. Il doit être sur un disque : dans ``/tmp``, qui est tenu en mémoire sur beaucoup de systèmes, un gros fichier ne tiendrait pas.

La section [cache]
~~~~~~~~~~~~~~~~~~

Ce que Meepearl calcule sur les fichiers est gardé ici entre deux requêtes.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[cache] directory``
     - ``"/var/cache/meepearl"``
     - L'endroit où Meepearl garde ce qu'il calcule sur les fichiers, comme leurs détails et leurs vignettes. Il est vidé à chaque démarrage.

La section [https]
~~~~~~~~~~~~~~~~~~

Meepearl sert sa page en HTTPS tout seul. :doc:`La page HTTPS <https>` montre ce que dit le navigateur et comment utiliser un certificat à vous.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[https] enabled``
     - ``true``
     - Indique si Meepearl sert sa page en HTTPS. Seul ``false`` le désactive, et seulement là où autre chose chiffre déjà la connexion. Toute valeur qui n'est ni true ni false le laisse activé, et le journal le dit.
   * - ``[https] port``
     - ``5443``
     - Le port de la page HTTPS, un nombre entier de 1 à 65535. Toute autre valeur est écartée, 5443 est utilisé, et le journal le dit.
   * - ``[https] certificate``
     - non défini
     - Le chemin d'un certificat à vous, à la place de celui que Meepearl fabrique pour lui-même. Il va avec ``key`` : si un seul des deux est donné, Meepearl fabrique un certificat à lui et le journal le dit.
   * - ``[https] key``
     - non défini
     - Le chemin de la clé de ce certificat. Les deux fichiers doivent être lisibles par le compte de Meepearl, la clé par personne d'autre.
   * - ``[https] strict_transport``
     - ``false``
     - Dit aux navigateurs de n'aller à ``public_name`` qu'en HTTPS, pendant un an à compter de leur dernière visite. Lisez :ref:`Le nom public en HTTPS seulement` avant de l'activer. Toute autre valeur que ``true`` compte comme false, et le journal le dit.

La section [internet]
~~~~~~~~~~~~~~~~~~~~~

Ce qui est gardé pour le réseau local, et comment Meepearl est joint depuis Internet. :doc:`internet` explique tout, et ce qui est local.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[internet] local_networks``
     - ``[]``
     - Les réseaux à prendre pour locaux en plus des réseaux habituels, chacun comme une adresse ou un réseau tel que ``"100.64.0.0/10"`` (la plage que donne un VPN du genre de Tailscale). Une entrée qui n'est pas un réseau est écartée, et le journal le dit.
   * - ``[internet] not_local``
     - ``[]``
     - Les adresses ou les réseaux qui ne sont pas locaux quelle que soit leur apparence, là où Internet arrive sous une adresse locale : une box Internet (le routeur) qui fait suivre les connexions sous sa propre adresse, ou un tunnel ou un relais sur ce Raspberry Pi (alors ``"127.0.0.1"``). Une entrée qui n'est pas un réseau est écartée, et le journal le dit.
   * - ``[internet] host_commands``
     - ``false``
     - Indique si celui qui est connecté peut arrêter ou redémarrer le Raspberry Pi depuis Internet. Seul ``true`` l'autorise ; toute autre valeur est prise pour false, et le journal le dit.
   * - ``[internet] public_name``
     - non défini
     - Le nom sous lequel Meepearl est joint depuis Internet, comme dans ``"printer.example.org"``, sans ``https://`` ni port. Meepearl y répond en plus de son adresse et des noms locaux. Une valeur qui n'est pas un nom est écartée, et le journal le dit.
   * - ``[internet] public_port``
     - ``443``
     - Le port sur lequel la box attend les connexions HTTPS venues d'Internet, quand ce n'est pas le même que celui de Meepearl : un nombre entier de 1 à 65535. Toute autre valeur donne 443, et le journal le dit.

La section [state]
~~~~~~~~~~~~~~~~~~

Ce que Meepearl garde pour lui d'un démarrage au suivant.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[state] directory``
     - ``"/var/lib/meepearl"``
     - Le dossier où Meepearl garde ce qui doit survivre à un redémarrage, pour lui seul : la clé qui signe les sessions, le condensat du mot de passe (une empreinte qui ne permet pas de retrouver le mot de passe), les réglages changés depuis la page, l'historique des impressions montré aux trancheurs et sur la page. Le service reçoit le dossier par défaut. Pour faire tourner plusieurs instances sur un même Raspberry Pi, donnez à chacune un dossier à elle. Pour le détail, :doc:`la page du mot de passe et des réglages <password-and-settings>` dit ce qui y est gardé.

La section [uvtools]
~~~~~~~~~~~~~~~~~~~~

L'interface à laquelle UVtools envoie des fichiers et des commandes. Elle n'est pas derrière le mot de passe de Meepearl, parce que les trancheurs ne peuvent pas en donner un : désactivez ce que vous n'utilisez pas. Voir :doc:`la page sur l'impression en réseau <network-printing>`.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[uvtools] enabled``
     - ``true``
     - Indique si les routes qu'utilise UVtools sont servies, sur le port indiqué sous ``[http]``, même quand la page est servie en HTTPS sur un autre. Seul ``true`` les active ; toute autre valeur les désactive, et le journal le dit. Les réglages de la page passent d'abord, et un changement fait là attend un redémarrage.

La section [sdcp]
~~~~~~~~~~~~~~~~~

Le protocole que parlent Lychee Slicer et ChiTuBox. :doc:`La page sur l'impression en réseau <network-printing>` le décrit, et :doc:`la page sur l'impression par SDCP <sdcp-clients>` montre les clients. Rien ici n'est nécessaire pour qu'il fonctionne : chaque valeur ne fait que fixer ce qu'un client affiche.

Quand le modèle de l'imprimante est choisi dans les réglages de la page (voir :doc:`screens`), sa marque, ses noms, sa résolution et son volume d'impression passent avant ceux écrits ici.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[sdcp] enabled``
     - ``true``
     - Indique si l'interface SDCP est servie : la découverte sur le port UDP 3000, et le WebSocket et les envois sur le port TCP 3030. Seul ``true`` l'active ; toute autre valeur la désactive, et le journal le dit. Les réglages de la page passent d'abord, et un changement fait là attend un redémarrage.
   * - ``[sdcp] brand_name``
     - ``"CBD"``
     - La marque que les clients affichent pour l'imprimante, comme ``"ELEGOO"``.
   * - ``[sdcp] machine_name``
     - le nom de l'imprimante, ou Meepearl
     - Le nom de modèle que les clients affichent, comme ``"Mars 3"``. Omis, c'est le ``[printer] display_name``, ou Meepearl là où il n'est pas défini non plus.
   * - ``[sdcp] internal_machine_name``
     - vide : non envoyé
     - Le nom de modèle seul, sans la marque, que les clients utilisent pour choisir une image de l'imprimante. Laissé vide, le champ n'est pas envoyé.
   * - ``[sdcp] firmware_version``
     - vide : lue sur l'imprimante
     - La version du micrologiciel à signaler. Laissée vide, Meepearl la lit sur l'imprimante.
   * - ``[sdcp] resolution``
     - vide : tirée d'un fichier tranché
     - La résolution de l'écran, écrite ``"WIDTHxHEIGHT"`` comme dans ``"4098x2560"``. Laissée vide, elle est tirée d'un fichier tranché du dossier des fichiers. Renseignée, elle sert aussi à la page pour reconnaître un fichier prévu pour une autre imprimante.
   * - ``[sdcp] xyz_size``
     - vide : tiré d'un fichier tranché
     - Le volume d'impression en millimètres, écrit ``"XxYxZ"`` comme dans ``"143.43x89.6x175"``. Laissé vide, il est tiré d'un fichier tranché. Renseigné, sa largeur et sa profondeur servent aussi à la page pour reconnaître un fichier prévu pour une autre imprimante.
   * - ``[sdcp] mainboard_id``
     - non défini : fabriqué à partir du Raspberry Pi
     - L'identifiant de la carte contrôleur que les clients affichent comme numéro de série : 16 caractères, de 0 à 9 et de a à f. Il est envoyé tel qu'il est écrit : Meepearl ne le vérifie pas. Omis, Meepearl en fabrique un à partir du Raspberry Pi, qui reste le même d'un démarrage au suivant.
   * - ``[sdcp] optional_devices``
     - ``[]``
     - Le matériel monté sur cette machine dont les clients sont informés : ``"x_motor"`` et ``"rotate_motor"`` sont ceux que Meepearl connaît. Ce qui n'est pas listé est tout simplement omis du rapport.
   * - ``[sdcp] discovery_port``
     - ``3000``
     - Le port UDP de la découverte, un nombre entier. Les clients supposent 3000 : ne le changez que si vous savez que les vôtres ne le font pas.
   * - ``[sdcp] server_port``
     - ``3030``
     - Le port TCP du WebSocket et des envois, un nombre entier. Les clients supposent 3030 : ne le changez que si vous savez que les vôtres ne le font pas.
   * - ``[sdcp] poll_interval_secs``
     - ``3.0``
     - L'intervalle, en secondes, entre deux demandes d'état que Meepearl fait à l'imprimante pour le signaler (un nombre décimal est accepté). Un état lu il y a moins de deux secondes et demie, pour la page par exemple, est signalé sans rien redemander.
   * - ``[sdcp] history_enabled``
     - ``true``
     - Indique si Meepearl garde l'historique des impressions, qu'il montre aux clients comme des tâches passées et sur la page, dans Historique et comme la dernière impression. L'historique est tenu, et alimenté par ce que Meepearl lit lui-même sur l'imprimante, même avec ``[sdcp] enabled = false``. Écrivez ``false`` pour n'en garder aucune : après un redémarrage, Meepearl ne sait alors plus qu'une imprimante qui ne répond pas était en train d'imprimer, et ne le dit pas avant d'éteindre l'ordinateur.
   * - ``[sdcp] history_limit``
     - ``50``
     - Le nombre d'impressions les plus récentes que l'historique garde, en nombre entier : celles que la page liste et additionne. Toute valeur autre qu'un nombre entier à partir de 1 est ignorée, 50 est utilisé, et le journal le dit.
   * - ``[sdcp] history_path``
     - non défini : gardé dans le dossier d'état
     - Le fichier où l'historique est gardé, si vous le voulez ailleurs. Omis, il est gardé avec ce que Meepearl garde d'un démarrage au suivant (voir ``[state] directory``).

La section [octoprint]
~~~~~~~~~~~~~~~~~~~~~~

Des réponses pour les applications faites pour OctoPrint, afin qu'elles suivent une impression : voir :doc:`mobile-apps`.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[octoprint] enabled``
     - ``false``
     - Indique si Meepearl répond à ces applications. Changé depuis les réglages de la page, où il prend effet tout de suite, ce que dit la page passe avant.
   * - ``[octoprint] port``
     - ``5001``
     - Le port TCP où elles ont leur réponse, un nombre entier qu'aucune autre partie de Meepearl n'utilise. Il est en HTTPS là où la page l'est. Toute autre valeur est ignorée, 5001 est utilisé, et le journal le dit.

La section [resin]
~~~~~~~~~~~~~~~~~~

Ce que coûte la résine, pour que la page montre ce que coûte une impression dont le fichier dit combien de résine elle utilise. Le coût est montré dans la monnaie du lieu que nomme la locale du système, ou en nombre seul quand ce lieu n'est pas connu. Sans prix, aucun coût n'est montré.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[resin] price_per_litre``
     - non défini : aucun coût n'est montré
     - Le prix d'un litre de résine, en nombre supérieur à zéro. Le coût d'une impression est alors son volume de résine multiplié par ce prix. Toute autre valeur est ignorée, et le journal le dit.
   * - ``[resin] price_per_kg``
     - non défini : aucun coût n'est montré
     - Le prix d'un kilogramme de résine, en nombre supérieur à zéro. Le coût d'une impression est alors son poids de résine multiplié par ce prix, et passe avant le prix au litre quand les deux sont donnés. Toute autre valeur est ignorée, et le journal le dit.
   * - ``[resin] currency``
     - non défini : pris dans la locale du système
     - La monnaie dans laquelle le coût est montré, en code ISO 4217 comme ``"EUR"`` ou ``"GBP"``. Omis, elle suit le lieu que nomme la locale du système (``fr_FR`` donne des euros) ; si la monnaie de ce lieu n'est pas connue, le coût est montré en nombre seul. Si la page montre une autre monnaie que la vôtre, par exemple des livres sur un système resté en ``en_GB``, écrivez la vôtre ici.

La section [follow]
~~~~~~~~~~~~~~~~~~~

Comment Meepearl suit une impression que personne ne regarde. Tant que la page est ouverte ou qu'un trancheur est connecté, ce qu'ils lisent suffit, et rien de plus n'est demandé à l'imprimante. Sans historique (``[sdcp] history_enabled = false``), rien n'est suivi.

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[follow] enabled``
     - ``true``
     - Indique si Meepearl regarde l'imprimante de lui-même. Écrivez ``false`` pour que son état ne lui soit demandé que lorsque la page est ouverte ou qu'un trancheur est connecté : une impression qui finit sans l'un ni l'autre a alors une issue inconnue, et celle qui s'est déroulée sans eux n'est pas enregistrée.
   * - ``[follow] printing_secs``
     - ``5.0``
     - Les secondes entre deux regards pendant une impression, de 3 à 10. Plus ce temps est court, plus une impression arrêtée sur l'écran de l'imprimante près de sa fin se distingue d'une impression terminée. Toute autre valeur est ignorée, et le journal le dit.
   * - ``[follow] idle_secs``
     - ``15.0``
     - Les secondes entre deux regards quand l'imprimante est au repos, de 3 à 60, et jamais moins que ``printing_secs`` : une impression lancée sur l'écran de l'imprimante est remarquée d'autant plus tard. Une imprimante qui ne répond pas est interrogée de moins en moins souvent, jusqu'à toutes les 40 secondes. Toute autre valeur est ignorée, et le journal le dit.

La section [plate]
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[plate] stir_before_print``
     - ``0``
     - Pendant combien de minutes le plateau remue la résine avant une impression lancée depuis la page, jusqu'à 30 ; ``0`` pour ne pas le faire (voir :ref:`help-stir-first`). Modifié depuis les réglages de la page, c'est ce que dit la page qui l'emporte ; la question qui précède une impression peut dire autrement pour celle-là. Seulement sur une imprimante reliée par son câble. Toute autre valeur est ignorée, et le journal le dit.
   * - ``[plate] stir_after_hours``
     - ``0``
     - Après combien d'heures de repos la résine est remuée avant une impression, jusqu'à 720 ; ``0`` pour le faire avant chacune. Compté depuis la dernière impression ou le dernier brassage par le plateau ; quand cela n'est pas connu, le brassage est proposé. N'a d'effet qu'avec ``stir_before_print`` (voir :ref:`help-stir-first`). Modifié depuis les réglages de la page, c'est ce que dit la page qui l'emporte. Toute autre valeur est ignorée, et le journal le dit.
   * - ``[plate] stir_down_to_mm``
     - ``0.5``
     - Jusqu'à quelle distance du film le plateau descend pour remuer la résine, en millimètres, de 0,5 à 3. Sa vitesse a été calculée pour un plateau d'environ 192 x 120 mm et des résines courantes : écrivez plus pour un plateau plus grand ou une résine très épaisse. À 3, il ne descend plus lentement du tout, pour une imprimante qui ne sait pas le faire ; au-dessus de 2,6, 3 est utilisé. Au-dessus de 0,5, la page ne propose plus d'aller jusqu'au film. Toute autre valeur est ignorée, 3 est utilisé, et le journal le dit.

La section [adhesion_check]
~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 24 16 60

   * - Réglage
     - Défaut
     - Ce qu'il fait
   * - ``[adhesion_check] enabled``
     - ``false``
     - Indique si une impression lancée par Meepearl est mise en pause une seule fois, au début, dans ses supports, pour que vous vérifiiez qu'elle tient au plateau (voir :doc:`screens`). Modifié dans les réglages de la page, c'est ce que dit la page qui compte ; la question posée avant de lancer une impression peut dire autre chose pour celle-ci. Demande ``[follow] enabled`` et ``[sdcp] history_enabled``.
