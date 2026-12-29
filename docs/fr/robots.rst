Robots
======

Si vous avez fabriqué quelque chose qui ouvre le capot ou qui retire le plateau, Meepearl peut
le lui demander, puis attendre qu'il dise que c'est fait. C'est facultatif : rien n'est demandé à rien
tant que vous ne l'avez pas réglé.

Un **robot** est ici tout ce qui fait quelque chose devant l'imprimante : une petite carte avec un
moteur, un bras, un relais. Meepearl le joint de l'une de ces deux façons :

* un **script de Home Assistant**, si Home Assistant le pilote déjà ;
* une **adresse** du réseau local à laquelle il répond lui-même, comme il est dit dans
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

#. Dans les réglages de Meepearl, onglet **Équipements**, partie **Robots**, appuyez sur **Ajouter un
   robot**.
#. Dans **Ce qu'il fait**, écrivez les mots de son bouton, par exemple *Ouvrir le capot*.
#. Dans **Script ou adresse**, écrivez ``script.open_lid``, avec le nom de votre script, ou
   ``http://192.168.1.30/lid``, avec l'adresse de votre robot. Pour un script, Home Assistant doit
   d'abord être relié : voir :doc:`home-assistant`.
#. **Clé (facultative)** est pour un robot joint à une adresse : elle est envoyée avec chaque demande,
   pour qu'il puisse refuser les autres. Elle n'est plus jamais montrée, et n'est pas envoyée à une
   autre adresse que celle pour laquelle elle a été donnée.
#. Dans **C'est fait en**, choisissez le temps qu'il peut prendre, avec un peu de marge.
#. Appuyez sur **Enregistrer**.

Six robots au plus. Ils se règlent et se commandent depuis le réseau local seulement.

.. _help-robots-ask:

Demander quelque chose
----------------------

Quand l'imprimante est au repos, la page d'accueil a un bouton pour chaque robot. Elle pose d'abord
une question : la voie est-elle libre, sans les mains de personne à côté.

Pendant que le robot travaille, la page d'accueil le dit. Aucune impression ne démarre depuis Meepearl, le
plateau ne bouge pas, Meepearl ne se met pas à jour, et rien n'est demandé à un autre robot. Une
impression lancée sur l'écran de l'imprimante n'est pas retenue : Meepearl n'y peut rien.

Si le robot dit qu'il n'a pas réussi, ne répond plus, ou n'a pas dit à temps que c'était fait, la page
vous demande d'aller voir. Les impressions restent retenues jusqu'à ce que vous appuyiez sur **J'ai
vérifié**. Home Assistant vous prévient sur le téléphone, s'il est relié et qu'une notification y
est nommée.

Si Meepearl lui-même redémarre entre-temps, il ne sait plus qu'un robot était au travail : regardez
avant d'imprimer.

.. _help-robots-after:

Après une impression, tout seul
-------------------------------

**Le lui demander tout seul** fait commander un robot quelque temps après une impression, de
1 minute à 4 heures. Au départ, c'est jamais.

* Le temps compte depuis la fin d'une impression que Meepearl a vue commencer et aller à son terme.
  Après une impression arrêtée, ou dont la fin n'a pas été vue parce que l'imprimante ne répondait
  pas, rien n'est demandé. Les impressions doivent être suivies : voir ``[follow] enabled`` et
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

Meepearl lance le script, et considère que c'est fait quand il est fini. Le script doit donc durer
aussi longtemps que le travail : faites-lui attendre un capteur, pas seulement donner un ordre.
Celui-ci, ``open_lid``, fait ouvrir un capot, et attend qu'il soit ouvert :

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

La fin d'un script ne dit pas si tout s'est bien passé : quelle qu'en soit la cause, Meepearl considère
que c'est fait. C'est à cela que servent les dernières lignes. Quand le capot ne s'ouvre pas, le script
dure plus longtemps que tout ce qui peut être choisi dans **C'est fait en**, et Meepearl vous demande
d'aller voir. L'ordre lui-même est dans un script à part pour la même raison : si Home Assistant ne peut
pas le donner, c'est ce script-là qui finit, pas celui qui attend. Une fois que vous avez vérifié, arrêtez le script dans Home
Assistant, sinon la demande suivante le trouve en marche.

Si Home Assistant disparaît pendant que le script tourne, par exemple parce qu'il redémarre, le script a
pu être coupé : à moins de le voir tourner encore, Meepearl vous demande d'aller voir. Un script qui
tourne déjà n'est pas relancé, et la page le dit.

.. _help-robots-protocol:

Un robot qui répond lui-même
----------------------------

Il reçoit deux demandes à son adresse, et répond aux deux en JSON.

**Pour qu'on lui demande quelque chose**, un ``POST`` :

.. code-block:: text

   POST /lid HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one
   Content-Type: application/json

   {"id": "9f2c4be17a03d586", "name": "Open the lid"}

Il commence, et répond aussitôt, sans attendre que le travail soit fini :

.. code-block:: json

   {"id": "9f2c4be17a03d586", "state": "working"}

**Pour dire où il en est**, un ``GET`` avec le même ``id``, toutes les 2 secondes :

.. code-block:: text

   GET /lid?id=9f2c4be17a03d586 HTTP/1.1
   Authorization: Bearer the-key-if-there-is-one

Il répond de la même façon. ``state`` vaut l'un de ces trois mots :

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ``state``
     - Ce qu'il veut dire
   * - ``working``
     - Il y travaille.
   * - ``done``
     - C'est fait, et plus rien ne gêne l'imprimante.
   * - ``failed``
     - Il n'a pas réussi. Quelqu'un doit aller voir.

À savoir quand vous en écrivez un :

* ``id`` change à chaque fois. Rendez celui du travail dont vous parlez : une réponse avec un autre
  ``id`` n'est pas prise pour celle-ci, afin qu'un robot qui a redémarré ne dise pas *fait* d'autre
  chose.
* Gardez le ``state`` du dernier travail jusqu'à la demande suivante : ``done`` peut être demandé un
  peu après avoir été atteint.
* Répondez en moins de 10 secondes, avec un statut de 200 à 299. 401 ou 403 dit que la clé n'est pas la
  bonne. Tout autre veut dire qu'il n'a pas réussi.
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
     - Tapez la clé à nouveau dans les réglages.
   * - *Home Assistant ne répond pas comme il devrait.*
     - Vérifiez que Home Assistant est allumé, et que son adresse est juste dans les réglages.
   * - *Home Assistant n'a pas de script de ce nom, ou ne peut pas le lancer.*
     - Dans Home Assistant, cherchez son nom sous *Paramètres*, *Automatisations et scènes*,
       *Scripts*, puis corrigez-le dans les réglages de Meepearl.
   * - *Home Assistant n'accepte pas le jeton qui lui est donné.*
     - Reliez Home Assistant à nouveau, avec un autre jeton : voir :doc:`home-assistant`.
   * - *Il n'a pas dit à temps que c'était fait.*
     - Allez voir. S'il a bien fait son travail, choisissez un temps plus long dans **C'est fait en**.
   * - *Sa réponse n'est pas comprise.*
     - Voir :ref:`help-robots-protocol` : ``id`` et ``state`` sont tous deux nécessaires.
   * - *Il dit qu'il n'a pas réussi, ou n'en dit pas plus.*
     - Allez voir. Pour un script, regardez sa trace dans Home Assistant.
