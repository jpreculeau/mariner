Bienvenue dans la documentation de Meepearl
===========================================

Meepearl donne un accès réseau complet aux imprimantes à résine à carte ChiTu. Il
offre aussi d'autres services, qui s'intègrent dans le déroulement d'une impression
pour faciliter la vie.

Pour les imprimantes déjà en réseau, il pilote les équipements de l'imprimante et
ceux qui l'entourent, pour faciliter les impressions.

Les `cartes ChiTu <https://www.chitusystems.com/>`_ équipent les imprimantes de
nombreuses marques, comme Elegoo et Phrozen.

|Screenshot|


Fonctionnalités
---------------

Meepearl offre les fonctionnalités suivantes :

- Compatible avec un :ref:`grand nombre d'imprimantes 3D MSLA
  <Imprimantes prises en charge>`.
- Interface web pour ordinateur et pour téléphone, protégée par un
  :doc:`mot de passe <password-and-settings>`.
- Envoi des fichiers à imprimer par le navigateur, en Wi-Fi.
- :ref:`Impression en réseau` : vos fichiers partent directement du trancheur,
  par le réseau. Meepearl parle SDCP v3.0.0 : Lychee Slicer et ChiTuBox le
  découvrent et le pilotent comme si l'imprimante avait le réseau intégré, et UVtools est pris en charge
  directement.
- Suivi à distance de l'impression : avancement, couche en cours, temps
  restant.
- Commande à distance de l'imprimante : lancer une impression, la mettre en
  pause, la reprendre ou l'arrêter.
- Liste des fichiers prêts à être imprimés.
- Aperçu des fichiers ``.ctb``, ``.cbddlp``, ``.fdg`` et ``.photon``, et ``.sl1`` et ``.sl1s`` pour les imprimantes qui les impriment : image,
  durée d'impression, réglages de tranchage et autres informations.

Pour installer Meepearl, commencez par :doc:`requirements`. Pour imprimer, et pour chaque
tâche en quelques étapes, voyez :doc:`how-to`.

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
   home-assistant
   homekit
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
