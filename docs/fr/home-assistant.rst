Home Assistant
==============

`Home Assistant <https://www.home-assistant.io/>`_ est un logiciel de domotique qui
tourne sur un ordinateur à vous. Relié à lui, Meepearl peut envoyer un message sur votre
téléphone quand une impression a besoin de vous, relever la température pendant chaque
impression, éteindre un chauffage après elle, garder une ventilation allumée avec
l'imprimante, faire suivre l'impression par une lumière et lancer vos propres
automatisations : chaque fonction marche une fois que vous avez nommé dans les réglages ce
qu'elle utilise. Le chauffage, la
ventilation et la lumière ont chacun un interrupteur sur la page d'accueil. Le lien est
facultatif, et coupé tant que vous ne le configurez pas : Meepearl n'envoie rien avant.

.. contents:: Sur cette page
   :local:
   :depth: 2

Ce qui vous est annoncé
-----------------------

Un message est envoyé quand il y a quelque chose à faire, et quand une impression qui
attendait commence :

- un fichier reçu est à regarder avant de l'imprimer : il ne peut pas être lu,
  il est prévu pour une autre imprimante, il est trop haut ou demande plus de
  résine que la cuve n'en contient, une partie est abîmée, ou une couche ne
  porte rien (voir :ref:`help-file`). Une fois par arrivée ;
- une impression est terminée, et peut être retirée du plateau ;
- une impression programmée, ou qui attendait la bonne température ou que la résine soit
  remuée, a commencé ;
- une impression qui attendait, ou dont le fichier était d'abord envoyé à l'imprimante,
  n'a pas été lancée ;
- une impression s'est arrêtée avant la fin, autrement que depuis la page de Meepearl
  ou un trancheur ;
- une impression a été mise en pause pour que vous vérifiiez qu'elle tient sur le
  plateau (voir :doc:`screens`), ou cette pause n'a pas eu lieu et l'impression continue ;
- une caméra, si vous en avez choisi une pour cela, ne voit plus rien grandir sous le plateau.
  Une fois par impression (voir :ref:`help-not-growing`) ;
- l'imprimante ne répond plus depuis deux minutes en pleine impression ;
- l'alimentation de l'ordinateur qui fait tourner Meepearl a faibli pendant une impression,
  qui peut échouer pour cela. Une fois par impression (voir :ref:`help-under-voltage`) ;
- le chauffage, si vous en avez nommé un, ne se dit pas éteint ;
- la ventilation, si vous en avez nommé une, ne se dit pas allumée alors que le
  chauffage sert ou qu'une impression est en cours ;
- un robot, si vous en avez réglé un, n'a pas pu être commandé après une impression, n'a pas
  réussi, ou ne dit pas que c'est fait (voir :doc:`robots`).

Le message donne le nom du fichier, ou du robot. Il va de Meepearl à Home Assistant, qui le
transmet à sa façon : à l'application d'un téléphone, par les services du fabricant du
téléphone.

.. _help-home-assistant-link:

Le configurer
-------------

#. Dans Home Assistant, créez un utilisateur pour Meepearl sous **Paramètres**,
   **Personnes**, **Utilisateurs** : pas administrateur, et avec un accès local
   seulement.
#. Connecté avec cet utilisateur, ouvrez son profil, puis **Sécurité**, et créez un
   jeton d'accès de longue durée. Copiez-le : il n'est affiché qu'une fois.
#. Trouvez le nom de la notification à utiliser, par exemple ``notify.my_phone``. Les
   deux sortes conviennent : une entité de notification, ou une action plus ancienne
   comme ``notify.mobile_app_my_phone``.
#. Dans les réglages de Meepearl, sous **Home Assistant**, remplissez l'adresse, le jeton
   et la notification, et appuyez sur **Enregistrer et essayer**. Un message d'essai
   devrait vous parvenir.

Une adresse sans protocole ni port, comme ``homeassistant.local``, est comprise comme
``http://homeassistant.local:8123``. En ``http://``, le jeton ne va qu'à une adresse du
réseau local (voir :ref:`Ce qui est local`) ; toute autre demande ``https://``, avec un
certificat que ce Raspberry Pi reconnaît. Si votre Home Assistant répond sur le port
habituel du web et non sur le 8123, écrivez l'adresse en entier :
``http://homeassistant.local`` est prise telle quelle.

Le lien se configure depuis le réseau local seulement. **Retirer le lien** l'annule, après
confirmation : l'adresse, le jeton et les noms sont effacés. Le jeton reste valable dans Home
Assistant tant que vous ne l'y supprimez pas.

La température
--------------

La résine s'imprime mal dans le froid. Nommez un capteur de température de Home
Assistant dans les réglages, par exemple ``sensor.workshop_temperature``, et Meepearl le
lit chaque minute pendant une impression, jamais autrement. La plus basse et la plus
haute sont affichées avec l'impression, sur la page d'accueil et dans l'historique. Ce
sont celles de l'air là où est le capteur, pas celles de la résine.

Les degrés sont affichés tels que le capteur les donne, Celsius ou Fahrenheit. Quand il ne dit
rien, comme avec une pile vide, rien n'est noté, et l'impression continue quand même.
**Enregistrer et essayer** dit ce qu'il lit.

Le chauffage
------------

.. warning::

   Meepearl n'est pas un organe de sécurité, et Home Assistant non plus. Un logiciel
   s'arrête, un réseau tombe, une prise reste collée. Ce qui chauffe l'imprimante doit
   être fait pour rester allumé sans surveillance, avec un thermostat et une protection
   contre la surchauffe à lui, qui ne dépendent ni de l'un ni de l'autre, sur une prise
   qui supporte sa puissance. Tenez-le loin de la résine et de l'alcool, avec un
   détecteur de fumée à proximité.

Nommez la prise du chauffage dans les réglages, par exemple
``switch.printer_heater``, et Meepearl la fait éteindre quand une impression est
finie : terminée, arrêtée, ou finie sans que Meepearl ait vu comment. Elle est aussi
éteinte quand l'imprimante n'a pas été vue en train d'imprimer depuis deux minutes.
Elle n'est pas rallumée d'elle-même pendant une impression. Meepearl le demande
jusqu'à ce que la prise se dise éteinte ; si elle ne le dit toujours pas après trois
demandes, vous êtes prévenu, à condition qu'une notification ou un script soit
nommé.

Tant qu'aucune impression ne commence, Meepearl ne touche pas à une prise que vous allumez à
la main dans Home Assistant.

La minuterie qui le limite
~~~~~~~~~~~~~~~~~~~~~~~~~~

Si Meepearl s'arrête pendant une impression, plus rien ne demande l'extinction du
chauffage. Le chauffage a donc besoin d'une minuterie de Home Assistant. Tant que le
chauffage est voulu, Meepearl lance cette minuterie pour 20 minutes, et la relance toutes
les 5 minutes. Dès qu'il ne le fait plus, la minuterie arrive à son terme et Home
Assistant éteint le chauffage de lui-même. Ajoutez cette partie vous-même, dans
``configuration.yaml``, avec vos propres noms :

.. code-block:: yaml

   timer:
     printer_heater:
       duration: "00:20:00"

   automation printer_heater:
     - alias: "Printer heater: off when the timer runs out"
       triggers:
         - trigger: event
           event_type: timer.finished
           event_data:
             entity_id: timer.printer_heater
       actions:
         - repeat:
             sequence:
               - action: switch.turn_off
                 continue_on_error: true
                 target:
                   entity_id: switch.printer_heater
               - delay: "00:01:00"
             until: >-
               {{ is_state('switch.printer_heater', 'off')
                  or is_state('timer.printer_heater', 'active') }}
     - alias: "Printer heater: limited again after a restart"
       triggers:
         - trigger: homeassistant
           event: start
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_heater

Le mot après ``automation`` les sépare des automatisations que vous avez déjà, qui
restent telles quelles. Redémarrez Home Assistant pour qu'elles soient prises en compte.

La première redemande l'extinction chaque minute jusqu'à ce que la prise se dise éteinte,
pour qu'une prise injoignable un instant ne reste pas allumée. Elle s'arrête si la minuterie
est relancée entre-temps.

La seconde sert quand Home Assistant redémarre : il oublie alors une minuterie en cours. Le
chauffage est donc éteint 20 minutes après chaque redémarrage de Home Assistant, même si vous
l'avez allumé à la main, sauf si Meepearl voit une impression.

Essayez-la avant de vous y fier. Dans Home Assistant, allumez le chauffage, puis lancez
la minuterie pour dix secondes depuis les outils de développement : le chauffage doit
s'éteindre. Meepearl peut voir que la minuterie tourne, pas que l'automatisation existe.

Si vous voulez aussi une limite quand le chauffage est allumé à la main dans Home
Assistant, ou sur la prise, ajoutez celle-ci. Elle ne touche pas à ce que Meepearl
allume, dont la minuterie tourne déjà :

.. code-block:: yaml

   automation printer_heater_limit:
     - alias: "Printer heater: an hour at most when switched on by hand"
       triggers:
         - trigger: state
           entity_id: switch.printer_heater
           to: "on"
       conditions:
         - condition: state
           entity_id: timer.printer_heater
           state: idle
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_heater
           data:
             duration: "01:00:00"

L'allumer à l'arrivée d'un fichier
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Allumer le chauffage à l'arrivée d'un fichier** est un choix à part, décoché par défaut.
Le chauffage est alors allumé pendant que vous préparez l'imprimante, et éteint si aucune
impression n'a commencé après un temps que vous fixez : 60 minutes par défaut, de 5 à 240. Il
n'est pas allumé si la minuterie ne tourne pas, ni pendant une impression. Chaque fichier
qui arrive fait repartir ce temps. Pendant que la résine est remuée avant une impression
(voir :ref:`help-stir-first`), le chauffage reste allumé jusqu'à la fin du brassage, et
quelques minutes de plus.

Ne cochez cette case que si le chauffage peut s'allumer sans danger quand personne n'est
là : quiconque envoie un fichier à Meepearl l'allume.

Si Meepearl redémarre pendant qu'il attend une impression, le chauffage est éteint
quelques minutes plus tard.

Imprimer une fois la bonne température atteinte
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Si un capteur est nommé, vous pouvez cocher **Attendre la bonne température avant de lancer
une impression** dans les réglages ; la case est décochée par défaut. Vous choisissez alors
les températures auxquelles vous imprimez, de 22 à 35 °C par défaut, et combien de minutes
elles doivent être tenues, 5 par défaut. C'est l'air qui est mesuré : la résine se réchauffe
plus lentement.

Rien ne change quand il fait assez chaud : l'impression part tout de suite. Sinon, la
page demande quoi faire :

- **Chauffer puis imprimer** : Meepearl allume le chauffage, et lance l'impression tout seul
  une fois la bonne température tenue assez longtemps. Sans chauffage, le bouton est
  **Attendre puis imprimer**. Vérifiez d'abord que le plateau est vide, la cuve remplie et
  le capot fermé : Meepearl ne les voit pas, et l'imprimante part sans personne à côté.
- **Imprimer maintenant** : quelle que soit la température. C'est le seul choix proposé quand il
  fait trop chaud, quand le capteur ne dit rien, et depuis Internet.

La page d'accueil montre l'impression en attente, avec **Abandonner** et **Imprimer
maintenant**. Une seule impression attend à la fois, aussi longtemps que le chauffage peut
rester allumé pour une impression, et jamais plus d'une heure, sans compter le temps du
brassage de la résine s'il est demandé. Depuis Internet, une impression qui attend que la
résine soit remuée ne peut être qu'abandonnée.

Dès que Meepearl n'est pas sûr, il ne lance pas l'impression. Un message vous le dit, et
la page d'accueil dit pourquoi :

- il a fait trop chaud, ou la température n'a pas été atteinte ou tenue à temps ;
- le capteur, l'imprimante ou le chauffage n'a pas répondu, trois fois de suite ;
- le fichier a été remplacé, déplacé ou supprimé, ou ces réglages ont été changés ;
- le chauffage a été éteint, ici ou ailleurs, ou une autre impression a été lancée ;
- Meepearl a été arrêté : une impression qui attendait n'est jamais lancée ensuite.

Meepearl ne réessaie pas, et un chauffage allumé pour cette impression est éteint, sauf si
une autre impression est en cours.

Cela vaut pour les impressions lancées depuis la page : un trancheur qui lance une
impression le fait tout de suite. Une impression ne peut être mise en attente que depuis le
réseau local.

Pendant l'égouttage
~~~~~~~~~~~~~~~~~~~

Une résine tiède coule mieux. Quand vous faites égoutter une impression (voir
:doc:`screens`), **Chauffer pendant ce temps. Le chauffage est coupé à la fin.** est coché par
défaut ; la page se souvient de votre choix. Le chauffage est alors allumé aussi longtemps
que le plateau vibre, sa minuterie est lancée d'abord, et la ventilation va avec lui. Il
s'éteint une minute environ après la fin ou l'arrêt du plateau, et jusqu'à deux minutes après
la fin de l'impression elle-même, sauf s'il sert à autre chose. S'il ne peut pas être allumé,
le plateau vibre quand même, et la page le dit.

Ce que l'imprimante possède déjà
--------------------------------

Certaines imprimantes ont leur propre chauffage, leur propre ventilation ou leur propre
lumière, et s'en occupent elles-mêmes. Cochez-les sous **Ce que l'imprimante possède déjà**
quand vous ajoutez ou modifiez le modèle de votre imprimante (voir :doc:`screens`) : rien
n'est alors demandé à leur sujet ici. Meepearl ne les commande pas : il n'existe pas de moyen
documenté de le faire, et rien ne couperait un tel chauffage si Meepearl s'arrêtait.

La ventilation
--------------

Nommez la prise de ce qui évacue les vapeurs, par exemple ``switch.printer_fan`` (une
entité ``fan.`` convient aussi), et Meepearl la fait allumer quand quelque chose
commence : l'imprimante répond, le chauffage s'allume, une impression démarre. Si elle ne
se dit pas allumée, elle est demandée trois fois.

Meepearl ne l'éteint jamais de lui-même : il peut être alimenté par l'imprimante, et s'éteindre
avec elle. Une minuterie de Home Assistant s'en charge, que Meepearl relance toutes les
5 minutes tant que l'imprimante répond ou que le chauffage sert. Une fois l'imprimante
éteinte, la minuterie arrive à son terme, et Home Assistant éteint la ventilation. Vous fixez
ce temps, de 5 à 240 minutes, 30 par défaut ; la ventilation peut tourner jusqu'à 5 minutes de
plus. Un câble débranché un instant ne change rien.

Cette minuterie est nécessaire, et distincte de celle du chauffage. Ajoutez-la dans
``configuration.yaml``, avec vos propres noms. S'il y a déjà ``timer:`` dans ce fichier,
ajoutez ``printer_fan`` dessous : cette clé ne peut y figurer qu'une fois.

.. code-block:: yaml

   timer:
     printer_fan:
       duration: "00:35:00"

   automation printer_fan:
     - alias: "Printer fan: off when the timer runs out"
       triggers:
         - trigger: event
           event_type: timer.finished
           event_data:
             entity_id: timer.printer_fan
       actions:
         - repeat:
             sequence:
               - action: homeassistant.turn_off
                 continue_on_error: true
                 target:
                   entity_id: switch.printer_fan
               - delay: "00:01:00"
             until: >-
               {{ is_state('switch.printer_fan', 'off')
                  or is_state('timer.printer_fan', 'active') }}
     - alias: "Printer fan: limited again after a restart"
       triggers:
         - trigger: homeassistant
           event: start
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_fan

Éteinte à la main, la ventilation le reste jusqu'à ce qu'autre chose commence : une autre
impression, le chauffage, l'imprimante rallumée après deux minutes d'arrêt, ou Meepearl
redémarré alors que l'imprimante est allumée.

Si autre chose allume déjà votre ventilation avec l'imprimante, comme l'application du
fabricant de la prise, gardez l'un des deux : le premier qui demande l'extinction
l'éteindrait malgré l'autre.

La lumière
----------

Nommez une lumière près de l'imprimante, par exemple ``light.printer_strip``, et la
page d'accueil a un interrupteur pour elle. Une lampe sur une prise (``switch.``)
convient aussi.

Pour une lumière en couleur, une case des réglages, décochée par défaut, lui fait prendre
la couleur de l'impression :

- **ambre** tant que l'impression dure ;
- **rouge** quand l'imprimante a besoin de vous : l'impression est en pause, elle s'est
  arrêtée avant la fin, ou l'imprimante ne répond plus depuis deux minutes en pleine
  impression ;
- **verte** une fois l'impression finie.

Une seconde case lui fait alors prendre une couleur proche de celle de la résine de la
cuve, à la place de l'ambre (voir :doc:`screens`). Le rouge et le vert gardent leur sens :
une résine rouge donne un orangé rougeâtre, une verte un vert jaune. Avec une résine bleue,
violette, blanche, grise ou noire, la lumière reste ambre, pour la raison donnée plus bas.

La fin est montrée pendant une demi-heure. La lumière est ensuite remise comme elle était
avant l'impression, éteinte ou avec sa propre couleur. Si vous l'éteignez ou lui donnez
une autre couleur entre-temps, Meepearl n'y touche plus jusqu'à la prochaine impression.
La lumière suit l'impression en moins de 10 secondes.

Aucune de ces couleurs ne contient de bleu, et aucune n'est blanche : la résine de ces
imprimantes durcit à la lumière violette, et ce qui la fait durcir absorbe beaucoup moins
la lumière de longueur d'onde plus grande. Gardez tout de même le capot en place.

Après un redémarrage, Meepearl ne sait plus comment était la lumière : une impression alors
en cours se termine en général lumière éteinte, et une lumière qui montrait la fin d'une
impression reste comme elle est jusqu'à ce que vous la changiez. Il ne rétablit pas non plus
un effet, ni la lumière si vous retirez le lien pendant une impression.

Si Meepearl est alimenté par l'imprimante, il s'éteint avec elle, et la lumière reste comme
elle est. Cette automatisation de Home Assistant l'éteint alors, avec vos propres noms :

.. code-block:: yaml

   automation printer_light:
     - alias: "Printer light: off with the printer"
       triggers:
         - trigger: state
           entity_id: switch.printer
           to: "off"
       actions:
         - action: light.turn_off
           target:
             entity_id: light.printer_strip

.. _help-switches:

Les interrupteurs de la page d'accueil
--------------------------------------

Dès qu'un chauffage, une ventilation ou une lumière est nommé, la page d'accueil a une partie
intitulée **Équipements**, avec un interrupteur pour chacun. Un interrupteur montre ce que Home
Assistant dit de la prise, peu importe qui l'a commandée, et non ce qui vient d'être demandé ;
à côté, quand elle doit s'éteindre, et la température si un capteur est nommé. Une prise qui ne
dit rien est en **État inconnu**, avec un bouton pour l'allumer et un pour l'éteindre.

- **Allumer le chauffage** : sa minuterie est lancée d'abord, et il n'est pas allumé si
  elle ne tourne pas. Il s'éteint à la fin de l'impression, ou si aucune n'a commencé
  après le temps que vous avez fixé (60 minutes par défaut). La ventilation s'allume avec
  lui. Depuis Internet, une confirmation vous est demandée.
- **Éteindre le chauffage** : tout de suite, quoi que fasse sa minuterie, pendant une
  impression aussi. L'extinction est redemandée jusqu'à ce que la prise se dise éteinte, et
  Meepearl ne le rallume pas pendant cette impression.
- **Allumer la ventilation** : sa minuterie est lancée aussi, pour qu'elle ne reste pas
  allumée indéfiniment. Si la minuterie ne démarre pas, la ventilation s'allume quand
  même, et la page le dit.
- **Éteindre la ventilation** : une confirmation vous est demandée si une impression est en
  cours ou si le chauffage est allumé.
- **La lumière** : allumée ou éteinte, sans rien demander.

Home Assistant n'est interrogé que pendant que la page est ouverte et visible, toutes les
10 secondes, une fois pour tous ceux qui regardent. Meepearl ne reçoit aucun nom de la
page : seul ce qui est configuré peut être commandé. Contrairement au lien lui-même, les
interrupteurs marchent aussi depuis Internet, pour qui est connecté.

.. _help-events:

Vos propres automatisations
---------------------------

Un script de Home Assistant, nommé dans les réglages, est lancé à chaque événement, avec
deux variables : ``meepearl_event`` et ``meepearl_file``, le nom du fichier.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - ``meepearl_event``
     - Quand
   * - ``file_received``
     - Un fichier est arrivé, depuis la page, un trancheur ou le dossier partagé.
   * - ``file_to_see``
     - Un fichier reçu est à regarder avant de l'imprimer. Une fois par arrivée. Voir :ref:`help-file`.
   * - ``print_started``
     - Une impression a commencé, d'où qu'elle ait été lancée.
   * - ``print_launched``
     - Une impression programmée, ou qui attendait la bonne température ou que la résine soit remuée, a été lancée par Meepearl.
   * - ``print_not_launched``
     - Une impression qui attendait, ou dont le fichier était d'abord envoyé à l'imprimante, n'a pas été lancée. La page d'accueil dit pourquoi.
   * - ``print_finished``
     - Elle est arrivée à sa fin.
   * - ``print_stopped``
     - Elle s'est arrêtée avant la fin, peu importe qui l'a arrêtée.
   * - ``print_ended``
     - Elle est finie, et Meepearl n'a pas vu comment : il était éteint, par exemple.
   * - ``check_pause``
     - Elle a été mise en pause pour vérifier son accroche au plateau.
   * - ``check_missed``
     - Elle devait l'être, ne l'a pas été, et continue. Si Meepearl a été redémarré entre-temps, ce n'est pas annoncé.
   * - ``print_not_growing``
     - Une caméra ne voit plus rien grandir sous le plateau. L'impression continue, et la caméra peut se tromper. Une fois par impression. Voir :ref:`help-not-growing`.
   * - ``printer_silent``
     - L'imprimante ne répond plus en pleine impression.
   * - ``under_voltage``
     - L'alimentation de l'ordinateur qui fait tourner Meepearl a été en sous-tension pendant une impression. Une fois par impression. Voir :ref:`help-under-voltage`.
   * - ``heater_not_off``
     - Le chauffage a reçu l'ordre de s'éteindre, et ne dit pas l'avoir fait. Il n'y a
       pas de fichier.
   * - ``fan_not_on``
     - La ventilation a reçu l'ordre de s'allumer, pour le chauffage ou une impression, et
       ne dit pas l'avoir fait. Il n'y a pas de fichier.
   * - ``robot_not_done``
     - Un robot n'a pas pu être commandé après une impression, n'a pas fait ce qu'il devait faire, ou ne dit pas l'avoir
       fait. À la place du fichier, il y a son nom. Voir :doc:`robots`.

Par exemple, dans ``scripts.yaml``, un script qui allume une lampe quand une impression
est terminée :

.. code-block:: yaml

   printer:
     mode: queued
     sequence:
       - if: "{{ meepearl_event == 'print_finished' }}"
         then:
           - action: light.turn_on
             target:
               entity_id: light.workshop

``mode: queued`` fait passer l'un après l'autre deux événements rapprochés.
**Enregistrer et essayer** vérifie que le script existe, sans le lancer.

Un événement peut arriver en retard, ou pas du tout : quand Home Assistant est
injoignable, Meepearl réessaie après 10 secondes, puis après 60, puis abandonne. Rien de
ce qui touche à la sécurité ne peut reposer là-dessus seulement.

Ce que Meepearl en fait
-----------------------

Meepearl appelle l’`API REST <https://developers.home-assistant.io/docs/api/rest/>`_ de
Home Assistant avec le jeton, ce qui ne demande rien de plus d'un côté ni de l'autre.
:doc:`MQTT <mqtt>` est un autre lien : il demande un courtier en plus de Home Assistant, et
dit seulement ce que fait l'imprimante.

Les seules actions appelées sont la notification, ``script.turn_on`` pour le script et pour
ceux des :doc:`robots <robots>`, ``switch.turn_on`` et ``switch.turn_off`` pour le chauffage,
``homeassistant.turn_on`` et ``homeassistant.turn_off`` pour la ventilation et pour
l'interrupteur de la lumière, ``light.turn_on`` et ``light.turn_off`` pour une lumière qui
suit l'impression, et ``timer.start`` et ``timer.cancel`` pour leurs minuteries. Meepearl ne
lit que ce qui est nommé dans les réglages. Il ne déclenche pas d'événements propres à Home
Assistant, ce qui demanderait le jeton d'un administrateur.

Le jeton est gardé dans ``home_assistant.json``, dans le dossier où Meepearl garde son mot
de passe, que son compte est seul à pouvoir lire. Il n'est plus affiché, ni écrit dans le
journal, et il est oublié quand l'adresse change.

Une impression n'attend jamais Home Assistant. Tout ceci, sauf l'arrivée d'un fichier,
demande que les impressions soient suivies : voir ``[follow] enabled`` et
``[sdcp] history_enabled`` dans :doc:`configuration`.
