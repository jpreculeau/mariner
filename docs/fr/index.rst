Bienvenue dans la documentation de Meepearl
===========================================

Meepearl est un logiciel libre pour imprimantes 3D à résine : une page web, servie par un
Raspberry Pi, à ouvrir sur l'ordinateur ou le téléphone.

Meepearl est issu de `Mariner 2 <https://github.com/mariner3d/mariner>`_. Mariner a été lancé
par `Luiz Ribeiro <https://github.com/luizribeiro>`_ en 2020 ; Mariner 2, mené par Alejandro
Mora, le continue avec sa communauté. C'est à leur travail que Meepearl doit de savoir parler
aux imprimantes à carte ChiTu, celles de nombreuses marques comme Elegoo et Phrozen : un
Raspberry Pi relié à l'imprimante remplace la clé USB, et les fichiers arrivent par le réseau.

Meepearl part de là et prend sa propre direction : il ajoute des services à chaque étape d'une
impression, pour que vous ayez moins à faire. Il peut aussi joindre sans câble une imprimante
déjà en réseau, et piloter les équipements qui l'entourent.

|Screenshot|


Fonctionnalités
---------------

Ce qui vient de Mariner
~~~~~~~~~~~~~~~~~~~~~~~

- La page web, pour l'ordinateur et le téléphone, et ses thèmes.
- Envoi des fichiers depuis la page, ou directement depuis le trancheur : c'est
  :ref:`l'impression en réseau <Impression en réseau>`. SDCP v3.0.0 permet à Lychee Slicer et
  ChiTuBox de piloter l'imprimante comme si elle avait le réseau intégré, avec un historique
  de ses impressions, et UVtools est pris en charge directement.
- Lancement, pause, reprise et arrêt d'une impression ; suivi de l'avancement, de la couche en
  cours et du temps restant.
- Liste des fichiers prêts à imprimer, rangés en dossiers.
- Aperçu des fichiers ``.ctb`` (chiffrés ou non), ``.cbddlp``, ``.fdg`` et ``.photon`` :
  image, durée d'impression et réglages de tranchage.
- Les paquets, et le script qui prépare le Raspberry Pi : le disque USB et le port série.

Ce que Meepearl ajoute
~~~~~~~~~~~~~~~~~~~~~~

- Examen du contenu de chaque fichier à son arrivée : ce qui y paraît anormal est signalé avant
  l'impression.
- Impression finie à l'heure que vous choisissez, et heure de fin corrigée d'après la durée
  réelle de vos impressions passées.
- Une page d'historique, tenue même sans trancheur connecté, d'où relancer une impression.
- Caméra pour voir l'imprimante, et timelapse de chaque impression.
- Chauffage, ventilation, lumière et messages par Home Assistant. Suivi depuis Maison d'Apple,
  ou depuis tout programme qui parle MQTT.
- Rappels pour changer le film, l'écran ou le filtre.
- Pilotage d'une imprimante déjà en réseau : SDCP v3, avec les fichiers ``.goo`` d'ELEGOO en plus
  des ``.ctb``, ou bien Odyssey et la Prusa SL1 avec leurs fichiers ``.sl1`` et ``.sl1s``.
- Déposez vos fichiers tranchés depuis l'ordinateur ou le téléphone, dans un :doc:`dossier
  partagé <network-folder>` du réseau local (facultatif, avec son propre mot de passe).
- La page en français, un :doc:`mot de passe <password-and-settings>` pour l'ouvrir, et la
  sauvegarde des réglages dans un fichier.

Plusieurs de ces fonctions n'ont été essayées qu'avec des appareils simulés. La liste est dans
:ref:`Ce qui n'a pas encore été essayé sur une vraie impression` : restez près de l'imprimante
la première fois que vous vous en servez.

Pour installer Meepearl, commencez par :doc:`requirements`. C'est de difficulté
intermédiaire : il faut ouvrir l'imprimante et câbler un Raspberry Pi à sa carte contrôleur,
sauf si Meepearl peut piloter votre imprimante par le réseau. Pour imprimer, et pour chaque tâche en quelques
étapes, voyez :doc:`how-to`.

.. toctree::
   :hidden:

   supported-printers
   requirements
   hardware-setup
   flash-the-card
   install
   setup-script
   first-visit-and-first-print
   how-to
   screens
   password-and-settings
   https
   internet
   network-printing
   sdcp-clients
   network-folder
   home-assistant
   homekit
   mobile-apps
   mqtt
   robots
   cameras
   configuration
   commands
   errors
   troubleshooting
   upgrading-and-uninstalling
   glossary
   contributing

.. |Screenshot| image:: ../_static/screenshot.png
   :alt: L'interface web de Meepearl
