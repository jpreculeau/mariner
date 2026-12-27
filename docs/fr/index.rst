Bienvenue dans la documentation de Mariner 2
============================================

Mariner 2 est une interface web pour commander à distance les imprimantes 3D
MSLA équipées de `contrôleurs ChiTu <https://www.chitusystems.com/>`_.
Ces contrôleurs équipent les imprimantes 3D de nombreuses marques, comme Elegoo
et Phrozen : Mariner convient donc à un grand nombre de modèles.

|Screenshot|


Fonctionnalités
---------------

Mariner 2 offre les fonctionnalités suivantes :

- Compatible avec un :ref:`grand nombre d'imprimantes 3D MSLA
  <Imprimantes prises en charge>`.
- Interface web pour ordinateur et pour téléphone, protégée par un
  :doc:`mot de passe <password-and-settings>`.
- Envoi des fichiers à imprimer par le navigateur, en Wi-Fi.
- :ref:`Impression en réseau` : vos fichiers partent directement du trancheur,
  par le réseau. Mariner parle SDCP v3.0.0 : Lychee Slicer et ChiTuBox le
  découvrent et le pilotent comme si l'imprimante avait le réseau intégré, et UVtools est pris en charge
  directement.
- Suivi à distance de l'impression : avancement, couche en cours, temps
  restant.
- Commande à distance de l'imprimante : lancer une impression, la mettre en
  pause, la reprendre ou l'annuler.
- Liste des fichiers prêts à être imprimés.
- Aperçu des fichiers ``.ctb``, ``.cbddlp``, ``.fdg`` et ``.photon``, et ``.sl1`` et ``.sl1s`` pour les imprimantes qui les impriment : image,
  durée d'impression, réglages de tranchage et autres informations.

Pour installer Mariner, commencez par :doc:`requirements`.

.. toctree::
   :hidden:

   supported-printers
   requirements
   hardware-setup
   flash-the-card
   install
   setup-script
   first-visit-and-first-print
   screens
   password-and-settings
   https
   internet
   network-printing
   sdcp-clients
   home-assistant
   cameras
   configuration
   commands
   errors
   troubleshooting
   upgrading-and-uninstalling
   glossary
   contributing

.. |Screenshot| image:: ../_static/screenshot.png
   :alt: L'interface web de Mariner 2
