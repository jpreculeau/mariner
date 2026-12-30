MQTT
====

MQTT permet aux appareils d'une maison d'échanger des messages par un seul programme, le
*courtier* (« broker » en anglais), `Mosquitto <https://mosquitto.org/>`_ par exemple. Relié à un courtier, Meepearl y dit ce que fait l'imprimante : openHAB, Node-RED,
Matterbridge, Home Assistant et bien d'autres peuvent l'écouter. Le lien est facultatif, et
coupé tant que vous ne le configurez pas.

**Meepearl ne fait qu'y parler.** Il n'écoute rien : ce qui est envoyé au courtier ne peut ni
faire bouger l'imprimante, ni lancer une impression.

Avec Home Assistant, il existe deux liens. Celui de la page :doc:`home-assistant` fait
davantage : messages sur le téléphone, chauffage, ventilation, lumière. Celui-ci donne à Home
Assistant l'état de l'imprimante, à afficher et à utiliser dans des automatisations. Les deux
peuvent être configurés ensemble.

.. contents:: Sur cette page
   :local:
   :depth: 2

.. _help-mqtt-link:

Relier Meepearl à un courtier
-----------------------------

#. Il vous faut un courtier sur le réseau local. Dans Home Assistant, c'est le module complémentaire
   **Mosquitto broker**.
#. Sur le courtier, créez un utilisateur pour Meepearl. Si le courtier permet de dire ce
   qu'un utilisateur a le droit de faire, laissez-le écrire sous ``meepearl/``, pour Home
   Assistant sous ``homeassistant/device/``, pour Matterbridge sous ``matterbridge/``, et ne
   rien lire.
#. Dans les réglages de Meepearl, onglet **Équipements**, partie **MQTT**, appuyez sur
   **Régler MQTT** et remplissez l'adresse du courtier, le port, l'utilisateur et le mot de
   passe.
#. Appuyez sur **Enregistrer et essayer**. La page affiche **Enregistré. Le courtier
   répond.**, ou ce qui ne va pas.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Réglage
     - Ce qu'il faut y mettre
   * - **Adresse du courtier**
     - Un nom ou une adresse seule, par exemple ``192.168.1.20``.
   * - **Port**
     - 1883, ou 8883 pour une connexion sécurisée.
   * - **Connexion sécurisée (TLS)**
     - Cochez-la si le courtier accepte ces connexions. Son certificat doit être reconnu par
       cet ordinateur, et fait pour le nom que vous avez donné.
   * - **Sujet**
     - Le préfixe de tout ce que dit Meepearl, ``meepearl`` par défaut. Si vous avez
       deux Meepearl, donnez à chacun le sien.
   * - **Apparaître tout seul dans Home Assistant**
     - Home Assistant crée alors de lui-même un appareil pour l'imprimante, si son
       intégration MQTT est configurée.
   * - **Apparaître dans Matterbridge, pour Matter**
     - Voir :ref:`help-matter`.

Une connexion non sécurisée ne se fait qu'avec une adresse du réseau local (voir
:ref:`Ce qui est local`) : le mot de passe y passe en clair. Toute autre adresse
demande la connexion sécurisée.

Le lien se configure depuis le réseau local seulement. **Retirer le lien** l'annule, et
supprime ce que Meepearl avait laissé sur le courtier, si le courtier répond à ce moment-là.

.. _help-matter:

Matter, avec Matterbridge
-------------------------

Matter est la norme que partagent les applications domotiques d'Apple, de Google, d'Amazon et
de Samsung pour parler aux appareils. `Matterbridge <https://matterbridge.io/>`_ est un
programme gratuit qui leur montre des appareils qui ne le parlent pas. Avec son `module MQTT
<https://github.com/Luligu/matterbridge-mqtt>`_, il fait de l'imprimante deux capteurs :

- l'un est actif tant qu'une impression est en cours, du départ à la fin, pauses comprises ;
- l'autre est actif une minute quand l'imprimante a besoin de vous : le tableau de
  :doc:`homekit` dit quand.

Matter n'a rien pour dire où en est une impression. Comme pour le reste de cette page, rien ne
peut être demandé à l'imprimante par là.

Matterbridge demande un autre ordinateur que celui de Meepearl, qui a trop peu de mémoire pour
les deux : celui du courtier, par exemple.

#. Reliez Meepearl à un courtier, comme ci-dessus.
#. Installez Matterbridge sur l'autre ordinateur, comme l'expliquent ses propres pages, puis
   ouvrez sa page : ``http://192.168.1.20:8283``, avec l'adresse de cet ordinateur.
#. Installez-y le module ``matterbridge-mqtt``. Dans ses réglages, donnez l'adresse du
   courtier, avec un utilisateur qui a le droit de lire sous ``matterbridge/``. Laissez son
   sujet tel quel, ``matterbridge``. Redémarrez Matterbridge.
#. Dans les réglages de Meepearl, onglet **Équipements**, partie **MQTT**, cochez
   **Apparaître dans Matterbridge, pour Matter** et appuyez sur **Enregistrer et essayer**.
   Les deux capteurs apparaissent sur la page de Matterbridge.
#. Dans votre application domotique, ajoutez un appareil et scannez ou tapez le code que montre la
   page de Matterbridge.

Quand Meepearl est arrêté, ou ne sait plus ce que fait l'imprimante, l'application dit que le
capteur ne répond pas. Après une coupure de courant ou de réseau, elle montre le capteur comme
il était, jusqu'au retour de Meepearl.

Si l'imprimante change de nom, les capteurs gardent celui qu'ils avaient jusqu'au redémarrage
de Matterbridge. Ils sont nommés dans la langue qu'avait la page quand le lien a été enregistré
pour la dernière fois. Après un changement de l'un ou de l'autre, redémarrez Matterbridge
plutôt que de décocher la case et de la recocher.

Chaque fois que quelque chose a changé dans le lien et que les capteurs n'apparaissent plus,
redémarrez Matterbridge : il était peut-être encore en train de les retirer quand ils sont
revenus.

Avec deux imprimantes et un Meepearl pour chacune, donnez à chaque imprimante son propre nom
dans les réglages : Matterbridge refuse un second capteur du même nom.

.. note::

   Essayé avec Matterbridge 3.11.9 et la version 1.0.3 du module, jusqu'aux capteurs sur sa
   page. Pas encore essayé avec une application domotique : dites-nous ce qu'il en est, sur
   `GitHub <https://github.com/jpreculeau/meepearl/issues>`_.

Avec un iPhone et pas d'autre application domotique que celle d'Apple, :doc:`homekit` fait la
même chose sans rien entre les deux.

Ce qui est dit
--------------

Avec le sujet ``meepearl`` :

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Sujet
     - Ce qu'il contient
   * - ``meepearl/availability``
     - ``online`` ou ``offline``. Le courtier dit ``offline`` de lui-même quand Meepearl se
       tait, parce que le courant a été coupé par exemple. Gardé par le courtier.
   * - ``meepearl/state``
     - Ce que fait l'imprimante, en JSON, à chaque changement. Gardé par le courtier.
   * - ``meepearl/event``
     - Ce qui vient de se passer, en JSON. Non gardé : c'est pour qui écoute à ce moment-là.

L'état :

.. code-block:: json

   {
     "state": "printing",
     "file": "dragon.ctb",
     "progress": 42.5,
     "layer": 850,
     "layers": 2000,
     "minutes_left": 193,
     "ends_at": "2027-01-04T18:40:00+00:00",
     "waiting": null,
     "starts_at": null
   }

``state`` vaut ``idle`` (au repos), ``starting`` (démarre), ``printing`` (imprime), ``paused``
(en pause) ou ``unreachable`` (ne répond pas). ``waiting`` est le fichier d'une impression
programmée, ou qui attend la bonne température ou que la résine soit remuée, et ``starts_at``
le moment où elle doit être lancée. Les heures sont en temps universel (UTC). Ce qui n'est pas
connu vaut ``null``.

Un événement a une sorte et, s'il y en a un, un fichier :

.. code-block:: json

   {"event_type": "print_finished", "file": "dragon.ctb"}

Les sortes sont celles données à un script de Home Assistant : le tableau est dans
:doc:`home-assistant`, sous :ref:`help-events`.

Si le courtier est injoignable, Meepearl réessaie tout seul, de moins en moins souvent, toutes
les 5 minutes au plus. Un événement qui n'a pas pu être dit dans les 5 minutes est
abandonné, pour ne pas passer pour une nouveauté. Rien de ce qui touche à la sécurité ne peut
reposer là-dessus seulement.

Une impression n'attend jamais le courtier. Les impressions doivent être suivies pour que les
événements soient dits : voir ``[follow] enabled`` et ``[sdcp] history_enabled`` dans
:doc:`configuration`.

Le mot de passe est gardé dans ``mqtt.json``, dans le dossier où Meepearl garde le sien, que
seul son compte peut lire. Il n'est plus affiché ensuite, ni écrit dans le journal, et il est
oublié quand l'adresse, le port ou le type de connexion change.
