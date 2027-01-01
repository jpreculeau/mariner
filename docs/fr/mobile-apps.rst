Applications mobiles
====================

Des applications faites pour suivre OctoPrint depuis un téléphone, comme **OctoApp** (iPhone et
Android) et **OctoPod** (iPhone), peuvent suivre une impression de Meepearl. Elles sont faites par
des tiers, sans lien avec Meepearl. C'est désactivé tant que vous ne le demandez pas.

Meepearl n'est pas OctoPrint et n'en contient rien : il donne, sur un port à part, les réponses que
ces applications attendent. Cela a été écrit d'après la documentation de l'API d'OctoPrint, comparé
au code source d'OctoPod, et **pas encore essayé avec les applications elles-mêmes**.

.. contents:: Sur cette page
   :local:
   :depth: 2

Ce qu'elles montrent et ce qu'elles peuvent faire
-------------------------------------------------

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Dans l'application
     - Avec Meepearl
   * - État, avancement, temps restant, couche
     - Oui. Le temps restant est celui de la page de Meepearl.
   * - Fichiers
     - Listés ; le détail d'un fichier dit combien de temps il prend. Ni envoyés, ni déplacés, ni
       supprimés depuis là.
   * - Pause, reprise, arrêt
     - Oui, sauf pour une imprimante que Meepearl ne fait que suivre (voir
       :ref:`Imprimantes jointes par le réseau`).
   * - Lancer une impression
     - Non. La page de Meepearl demande d'abord si le plateau est vide et ce que l'impression doit
       attendre ; une application passerait outre.
   * - Température
     - Seulement celle que mesure Home Assistant, si une mesure est réglée (voir
       :doc:`home-assistant`), montrée comme celle de l'enceinte. Une imprimante à résine n'a ni
       buse ni plateau chauffant.
   * - Caméra
     - La première de la page de Meepearl (voir :doc:`cameras`).
   * - Mouvements, G-code, commandes à l'ordinateur, extensions
     - Non, quoi que l'application envoie.

Une partie de ce que montrent les applications ne fait rien ici : connecter et déconnecter,
redémarrer, imprimer ou supprimer un fichier, et les lignes de l'extrudeur et du plateau chauffant.

.. _help-apps-link:

Laisser entrer une application
------------------------------

#. Dans les réglages de Meepearl, onglet **Équipements**, partie **Suivi dans une application
   mobile**, cochez **Répondre à ces applications**. L'adresse à donner à l'application s'affiche.
#. Dans l'application, sur le même réseau, ajoutez une imprimante ou un serveur à cette adresse : le
   port compte, ce n'est pas celui de la page. Les applications ne trouvent pas Meepearl toutes
   seules : tapez l'adresse, avec le nom de l'ordinateur ou son adresse IPv4.
#. Faites-lui demander l'accès. En haut de la page de Meepearl, une question montre le nom que
   l'application se donne et d'où elle demande. Appuyez sur **Autoriser** si c'est la vôtre. La
   question attend cinq minutes. Si l'application ouvre une page du navigateur, cette page mène à
   celle de Meepearl.

Si l'application demande plutôt une clé, ouvrez **Si l'application demande une clé**, écrivez un nom
sous **Nom de l'application**, appuyez sur **Créer une clé**, et tapez la clé dans l'application. Elle
n'est montrée qu'une fois.

**Retirer la clé** ferme la porte à une application, tout de suite. Celle qui est autorisée et doit
encore venir chercher sa clé est dans la même liste.

Refusé, un appareil n'est plus écouté pendant une heure. Si c'était une erreur, décochez **Répondre à
ces applications**, cochez de nouveau, et refaites la demande depuis l'application : les clés déjà
données restent.

Si cela ne marche pas
---------------------

- La partie des réglages dit quand le port est pris. Choisissez-en un autre sous ``[octoprint]``
  (voir :doc:`configuration`), puis redémarrez Meepearl.
- Là où la page de Meepearl est en HTTPS, cette adresse l'est aussi, avec le même certificat. Une
  application peut en refuser un qu'aucune autorité connue du téléphone n'a signé : voir
  :doc:`https`.
- Un pare-feu sur cet ordinateur doit laisser le réseau local joindre le port 5001 (TCP). Celui de
  Meepearl le fait. Avec Docker, ajoutez ``-p 5001:5001``.
- À travers un VPN ou un serveur mandataire, la demande peut ne pas avoir l'air de venir du réseau
  local : elle est alors refusée.

Notifications
-------------

Ce qu'une application montre quand elle est ouverte vient de Meepearl. Les notifications qu'elle
envoie quand elle est fermée passent par un service à elle, sur Internet, alimenté par une extension
d'OctoPrint : Meepearl ne l'alimente pas, et elles n'arrivent pas. Pour savoir qu'une impression est
finie, prenez les notifications de :doc:`home-assistant`, ou :doc:`homekit`.

Clés et sécurité
----------------

- Seul le réseau local reçoit une réponse. N'ouvrez pas le port 5001 vers l'extérieur sur votre
  routeur.
- Chaque application a sa clé, 20 au plus. Meepearl en garde un condensat, jamais la clé elle-même,
  dans ``app-keys.json``.
- Sans HTTPS, la clé et tout ce qui se dit circulent en clair sur votre réseau, comme la page : qui
  y écoute pourrait prendre la clé, et s'en servir pour mettre une impression en pause ou l'arrêter.
- Le mot de passe de Meepearl n'est ni demandé ni accepté sur ce port. Le changer laisse les clés
  comme elles sont ; s'il est effacé, elles n'ouvrent rien tant qu'un autre n'est pas choisi.
- Désactiver ferme le port et garde les clés pour la prochaine fois.
- Les clés ne sont pas dans la sauvegarde des réglages : laissez de nouveau entrer les applications
  sur une autre carte.
- La liste des connexions récentes dit quand une clé a été donnée ou retirée.
