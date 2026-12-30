Robots
======

Si vous avez fabriqué quelque chose qui ouvre le capot ou qui retire le plateau, Meepearl peut
le lui demander, puis attendre qu'il dise que c'est fait. C'est facultatif : Meepearl
ne demande rien à aucun appareil tant que vous n'en avez pas réglé un.

Un **robot** est ici tout ce qui fait quelque chose devant l'imprimante : une petite carte avec un
moteur, un bras, un relais. Meepearl le joint de l'une de ces deux façons :

* un **script de Home Assistant**, si Home Assistant le pilote déjà ;
* une **adresse** du réseau local à laquelle il répond lui-même, comme le décrit
  :ref:`help-robots-protocol`.

.. warning::

   Rien de tout cela n'a encore été essayé avec un vrai robot. **Meepearl ne peut pas arrêter un
   robot** : il ne peut que demander, et attendre. Donnez au vôtre un interrupteur à lui, qui coupe
   son courant, à portée de main, et restez à côté tant que vous ne lui faites pas confiance.

.. contents:: Sur cette page
   :local:
   :depth: 2

.. _help-robots-set-up:

En régler un
------------

#. Dans **Réglages**, **Équipements**, **Robots**, appuyez sur **Ajouter un robot**.
#. Dans **Ce qu'il fait**, écrivez le texte de son bouton, par exemple *Ouvrir le capot*.
#. Dans **Script ou adresse**, écrivez ``script.open_lid``, avec le nom de votre script, ou
   ``http://192.168.1.30/lid``, avec l'adresse de votre robot. Pour un script, Home Assistant doit
   d'abord être relié : voir :doc:`home-assistant`.
#. **Clé (facultative)** est pour un robot joint à une adresse : elle est envoyée avec chaque demande,
   pour qu'il puisse refuser toute autre. Elle n'est plus jamais montrée, et n'est envoyée à
   aucune autre adresse que celle pour laquelle elle a été donnée.
#. Dans **C'est fait en**, choisissez le temps qu'il peut prendre, avec un peu de marge.
#. Appuyez sur **Enregistrer**.

Six robots au plus. Ils se règlent et se commandent depuis le réseau local seulement.

.. _help-robots-ask:

Demander quelque chose
----------------------

Quand l'imprimante est au repos, la page d'accueil a un bouton pour chaque robot. Elle pose d'abord
une question : la voie est-elle libre, sans aucune main à proximité ?

Pendant que le robot travaille, la page d'accueil le dit, et Meepearl ne lance aucune
impression, ne bouge pas le plateau, ne se met pas à jour et ne demande rien à un autre robot.
Il ne peut pas retenir une impression lancée sur l'écran de l'imprimante.

Si le robot dit qu'il n'a pas réussi, ne répond plus, ou n'a pas dit à temps que c'était fait, la page
vous demande d'aller voir. Les impressions restent retenues jusqu'à ce que vous appuyiez sur **J'ai
vérifié**. Si Home Assistant est relié et qu'une notification y est nommée, il vous prévient
sur votre téléphone.

Si Meepearl lui-même redémarre entre-temps, il ne sait plus qu'un robot était au travail : regardez
avant d'imprimer.

.. _help-robots-after:

Après une impression, tout seul
-------------------------------

Avec **Le lui demander automatiquement**, Meepearl commande un robot quelque temps après une
impression, de 1 minute à 4 heures. Par défaut, il ne le fait jamais.

* Le temps compte depuis la fin d'une impression que Meepearl a vue commencer et aller à son terme.
  Après une impression arrêtée, ou dont la fin n'a pas été vue parce que l'imprimante ne répondait
  pas, rien n'est demandé. Meepearl doit pour cela suivre les impressions : voir ``[follow] enabled`` et
  ``[sdcp] history_enabled`` dans :doc:`configuration`.
* Laissez à la résine le temps de s'égoutter.
* Plusieurs robots sont commandés l'un après l'autre, dans l'ordre de la liste, chacun une fois que le
  précédent a fini. Si l'un échoue, rien n'est demandé aux suivants : un plateau ne se retire pas sous
  un capot qui ne s'est pas ouvert.
* Une nouvelle impression, ou un robot que vous commandez vous-même, annule ce qui restait à demander.
  Un changement dans les réglages des robots ou un redémarrage de Meepearl aussi.
* Si l'imprimante ne dit pas qu'elle est au repos le moment venu, rien n'est demandé, et la page
  d'accueil dit pourquoi.

Personne n'est là pour voir que la voie est libre. Ne le choisissez que pour un robot qui ne peut
blesser personne.

Un script de Home Assistant
---------------------------

Meepearl lance le script, et considère le travail fait quand le script est fini. Le script doit
donc durer aussi longtemps que le travail : faites-lui attendre un capteur, pas seulement donner
un ordre. Celui-ci, ``open_lid``, ouvre un capot et attend qu'il soit ouvert :

.. code-block:: yaml

   open_lid:
     mode: single
     sequence:
       - action: script.turn_on
         target:
           entity_id: script.open_lid_order
       - wait_template: "{{ is_state('cover.printer_lid', 'open') }}"
         timeout: "00:02:00"
       - if: "{{ not wait.completed }}"
         then:
           - delay: "01:05:00"

   open_lid_order:
     sequence:
       - action: cover.open_cover
         target:
           entity_id: cover.printer_lid

La fin d'un script ne dit pas si tout s'est bien passé : quelle qu'en soit la cause, Meepearl
considère le travail fait. C'est à cela que servent les dernières lignes : quand le capot ne
s'ouvre pas, le script dure plus longtemps que tout ce qui peut être choisi dans
**C'est fait en**, et Meepearl vous demande d'aller voir. L'ordre lui-même est dans un script à
part pour la même raison : si Home Assistant ne peut pas le donner, c'est ce script-là qui
finit, pas celui qui attend. Une fois que vous avez vérifié, arrêtez le script dans Home
Assistant, sinon la demande suivante le trouve encore en marche.

Si Home Assistant devient injoignable pendant que le script tourne, par exemple parce qu'il
redémarre, le script a pu être coupé : à moins de le voir tourner encore, Meepearl vous demande
d'aller voir. Un script qui tourne déjà n'est pas relancé, et la page le dit.

.. _help-robots-protocol:

Un robot qui répond lui-même
----------------------------

Le robot reçoit deux demandes à son adresse, et répond aux deux en JSON.

Pour lancer le travail, Meepearl envoie un ``POST`` :

.. code-block:: text

   POST /lid HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one
   Content-Type: application/json

   {"id": "9f2c4be17a03d586", "name": "Open the lid"}

Le robot commence, et répond aussitôt, sans attendre que le travail soit fini :

.. code-block:: json

   {"id": "9f2c4be17a03d586", "state": "working"}

Pour savoir où il en est, Meepearl envoie un ``GET`` avec le même ``id``, toutes les 2 secondes :

.. code-block:: text

   GET /lid?id=9f2c4be17a03d586 HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one

Le robot répond de la même façon. ``state`` vaut l'un de ces trois mots :

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ``state``
     - Ce qu'il veut dire
   * - ``working``
     - Le travail est en cours.
   * - ``done``
     - Le travail est fait, et plus rien ne gêne l'imprimante.
   * - ``failed``
     - Le travail a échoué. Quelqu'un doit aller voir.

Si vous en écrivez un :

* ``id`` change à chaque fois. Rendez celui du travail dont vous parlez : une réponse avec un
  autre ``id`` ne compte pas pour celui-ci, afin qu'un robot qui a redémarré ne dise pas *fait*
  à propos d'autre chose.
* Gardez le ``state`` du dernier travail jusqu'à la demande suivante : ``done`` peut être demandé un
  peu après avoir été atteint.
* Répondez en moins de 10 secondes, avec un statut de 200 à 299. 401 ou 403 dit que la clé n'est pas la
  bonne. Tout autre statut veut dire que le travail a échoué.
* Une réponse perdue pendant qu'il travaille est redemandée. Quand le ``POST`` lui-même reste sans
  réponse, Meepearl ne l'envoie pas une seconde fois, car le travail a pu commencer : il demande à
  quelqu'un d'aller voir.
* Une adresse hors du réseau local doit être en ``https``, avec un certificat que l'ordinateur
  reconnaît.

Si quelque chose ne va pas
--------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - La page d'accueil dit
     - Que faire
   * - *Rien ne répond à son adresse.*
     - Vérifiez que le robot est allumé, et que son adresse n'a pas changé : donnez-lui une adresse fixe
       dans votre routeur.
   * - *Il ne répond plus.*
     - Allez voir. Vérifiez ensuite qu'il est allumé, et toujours sur le réseau. Pour un script, c'est
       Home Assistant qui ne répond plus.
   * - *Il n'accepte pas la clé qui lui est donnée.*
     - Tapez de nouveau la clé dans les réglages.
   * - *Home Assistant ne répond pas comme il devrait.*
     - Vérifiez que Home Assistant est allumé, et que son adresse est juste dans les réglages.
   * - *Home Assistant n'a pas de script de ce nom, ou ne peut pas le lancer.*
     - Dans Home Assistant, cherchez son nom sous *Paramètres*, *Automatisations et scènes*,
       *Scripts*, puis corrigez-le dans les réglages de Meepearl.
   * - *Home Assistant n'accepte pas le jeton qui lui est donné.*
     - Reliez de nouveau Home Assistant, avec un autre jeton : voir :doc:`home-assistant`.
   * - *Il n'a pas dit à temps que c'était fait.*
     - Allez voir. S'il a bien fait son travail, choisissez un temps plus long dans **C'est fait en**.
   * - *Sa réponse n'est pas comprise.*
     - Voir :ref:`help-robots-protocol` : ``id`` et ``state`` sont tous deux nécessaires.
   * - *Il dit qu'il n'a pas réussi, ou n'en dit pas plus.*
     - Allez voir. Pour un script, regardez sa trace dans Home Assistant.
