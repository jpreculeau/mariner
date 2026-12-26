Home Assistant
==============

`Home Assistant <https://www.home-assistant.io/>`_ est un logiciel de domotique qui
tourne sur un ordinateur à vous. Relié à lui, Mariner lui fait envoyer un message sur
votre téléphone quand une impression a besoin de vous, peut relever la température
pendant chaque impression, peut faire éteindre un chauffage après elle, et peut lancer
vos propres automatisations. Le lien est facultatif, et coupé tant que vous ne le
configurez pas : Mariner n'envoie rien avant.

.. contents:: Sur cette page
   :local:
   :depth: 2

Ce qui vous est annoncé
-----------------------

Un message n'est envoyé que s'il y a quelque chose à faire :

- une impression est terminée, et peut être retirée du plateau ;
- une impression s'est arrêtée avant la fin, autrement que depuis la page de Mariner
  ou un trancheur ;
- une impression a été mise en pause pour que vous vérifiiez qu'elle tient sur le
  plateau (voir :doc:`screens`) ;
- l'imprimante ne répond plus depuis deux minutes en pleine impression ;
- le chauffage, si vous en avez nommé un, ne se dit pas éteint.

Le message donne le nom du fichier. Il va de Mariner à Home Assistant, qui le transmet à
sa façon : à l'application d'un téléphone, par les services du fabricant du téléphone.

Le configurer
-------------

#. Dans Home Assistant, créez un utilisateur pour Mariner sous **Paramètres**,
   **Personnes**, **Utilisateurs** : pas administrateur, et avec un accès local
   seulement.
#. Connecté avec cet utilisateur, ouvrez son profil, puis **Sécurité**, et créez un
   jeton d'accès de longue durée. Copiez-le : il n'est affiché qu'une fois.
#. Trouvez le nom de la notification à utiliser, par exemple ``notify.my_phone``. Les
   deux sortes conviennent : une entité de notification, ou une action plus ancienne
   comme ``notify.mobile_app_my_phone``.
#. Dans les réglages de Mariner, sous **Home Assistant**, remplissez l'adresse, le jeton
   et la notification, et appuyez sur **Enregistrer et essayer**. Un message d'essai
   devrait vous parvenir.

Une adresse sans protocole ni port, comme ``homeassistant.local``, est comprise comme
``http://homeassistant.local:8123``. En ``http://``, le jeton ne va qu'à une adresse du
réseau local (voir :ref:`Ce qui est local`) ; toute autre demande ``https://``, avec un
certificat que ce Raspberry Pi reconnaît.

Cela se configure depuis le réseau local seulement. **Retirer le lien et son jeton**
l'annule. Le jeton reste valable dans Home Assistant tant que vous ne l'y supprimez pas.

La température
--------------

La résine s'imprime mal dans le froid. Nommez un capteur de température de Home
Assistant dans les réglages, par exemple ``sensor.workshop_temperature``, et Mariner le
lit chaque minute pendant une impression, jamais autrement. La plus basse et la plus
haute sont affichées avec l'impression, sur le tableau de bord et dans l'historique. Ce
sont celles de l'air là où est le capteur, pas celles de la résine.

Le capteur donne des degrés, Celsius ou Fahrenheit, et ils sont affichés tels qu'il les
donne. Quand il ne dit rien, comme avec une pile vide, rien n'est noté, et l'impression
continue de la même façon. **Enregistrer et essayer** dit ce qu'il lit.

Le chauffage
------------

.. warning::

   Mariner n'est pas un organe de sécurité, et Home Assistant non plus. Un logiciel
   s'arrête, un réseau tombe, une prise reste collée. Ce qui chauffe l'imprimante doit
   être fait pour rester allumé sans surveillance, avec un thermostat et une protection
   contre la surchauffe à lui, qui ne dépendent ni de l'un ni de l'autre, sur une prise
   qui supporte sa puissance. Tenez-le loin de la résine et de l'alcool, avec un
   détecteur de fumée à proximité.

Nommez la prise du chauffage dans les réglages, par exemple
``switch.printer_heater``, et Mariner la fait éteindre quand une impression est
finie : terminée, arrêtée, ou finie sans que Mariner ait vu comment. Elle est aussi
éteinte quand l'imprimante n'a pas été vue en train d'imprimer depuis deux minutes.
Elle n'est pas rallumée d'elle-même pendant une impression. Mariner le demande
jusqu'à ce que la prise se dise éteinte ; si elle ne le dit toujours pas après trois
demandes, vous êtes prévenu, à condition qu'une notification ou un script soit
nommé.

Mariner laisse tranquille une prise que vous allumez à la main, tant qu'aucune impression
ne commence.

La minuterie qui le limite
~~~~~~~~~~~~~~~~~~~~~~~~~~

Si Mariner s'arrête pendant une impression, plus personne ne demande l'extinction du
chauffage. Une minuterie de Home Assistant est donc nécessaire avec lui. Tant que le
chauffage est voulu, Mariner lance cette minuterie pour 20 minutes, et la relance toutes
les 5 minutes. Dès qu'il ne le fait plus, la minuterie arrive à son terme et Home
Assistant éteint le chauffage de lui-même. Cette partie est à ajouter par vous, dans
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
         - action: switch.turn_off
           target:
             entity_id: switch.printer_heater
     - alias: "Printer heater: limited again after a restart"
       triggers:
         - trigger: homeassistant
           event: start
       actions:
         - action: timer.start
           target:
             entity_id: timer.printer_heater

Le mot après ``automation`` les sépare des automatisations que vous avez déjà, qui
restent telles quelles. Redémarrez Home Assistant pour qu'elles comptent.

La seconde automatisation sert quand Home Assistant redémarre : il oublie alors une
minuterie en cours. Le chauffage est donc éteint 20 minutes après chaque redémarrage de
Home Assistant, même si vous l'avez allumé à la main, sauf si Mariner voit une
impression.

Essayez-la avant de vous y fier. Dans Home Assistant, allumez le chauffage, puis lancez
la minuterie pour dix secondes depuis les outils de développement : le chauffage doit
s'éteindre. Mariner peut voir que la minuterie tourne, pas que l'automatisation existe.

L'allumer à l'arrivée d'un fichier
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Allumer le chauffage à l'arrivée d'un fichier** est un choix à part, coupé au départ.
Le chauffage est alors allumé pendant que vous préparez l'imprimante, et éteint si aucune
impression n'a commencé après un temps que vous fixez : 60 minutes, ou de 5 à 240. Il
n'est pas allumé si la minuterie ne tourne pas, ni pendant une impression. Chaque fichier
qui arrive fait repartir ce temps.

Ne cochez cette case que si le chauffage peut s'allumer sans danger en l'absence de tout
le monde : quiconque envoie un fichier à Mariner l'allume.

Si Mariner redémarre pendant qu'il attend une impression, le chauffage est éteint
quelques minutes plus tard.

Vos propres automatisations
---------------------------

Un script de Home Assistant, nommé dans les réglages, est lancé à chaque événement, avec
deux variables : ``mariner_event`` et ``mariner_file``, le nom du fichier.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - ``mariner_event``
     - Quand
   * - ``file_received``
     - Un fichier est arrivé, depuis la page ou un trancheur.
   * - ``print_started``
     - Une impression a commencé, d'où qu'elle ait été lancée.
   * - ``print_finished``
     - Elle est arrivée à sa fin.
   * - ``print_stopped``
     - Elle s'est arrêtée avant la fin, qui que ce soit qui l'ait arrêtée.
   * - ``print_ended``
     - Elle est finie, et Mariner n'a pas vu comment : il était éteint, par exemple.
   * - ``check_pause``
     - Elle a été mise en pause pour vérifier son accroche au plateau.
   * - ``printer_silent``
     - L'imprimante ne répond plus en pleine impression.
   * - ``heater_not_off``
     - Le chauffage a reçu l'ordre de s'éteindre, et ne dit pas l'avoir fait. Il n'y a
       pas de fichier.

Par exemple, dans ``scripts.yaml``, un script qui allume une lampe quand une impression
est terminée :

.. code-block:: yaml

   printer:
     mode: queued
     sequence:
       - if: "{{ mariner_event == 'print_finished' }}"
         then:
           - action: light.turn_on
             target:
               entity_id: light.workshop

``mode: queued`` fait passer l'un après l'autre deux événements rapprochés.
**Enregistrer et essayer** vérifie que le script existe, sans le lancer.

Un événement peut arriver en retard, ou pas du tout : quand Home Assistant est
injoignable, Mariner réessaie après 10 secondes, puis après 60, puis abandonne. Rien de
ce qui touche à la sécurité ne peut reposer là-dessus seulement.

Ce que Mariner en fait
----------------------

Mariner appelle l'`API REST <https://developers.home-assistant.io/docs/api/rest/>`_ de
Home Assistant avec le jeton. MQTT, l'autre voie, demande un courtier en plus de Home
Assistant ; ici, il ne faut rien de plus d'un côté ni de l'autre. Aucune autre action
n'est appelée que la notification, ``script.turn_on`` pour le script,
``switch.turn_on`` et ``switch.turn_off`` pour le chauffage, et ``timer.start`` et
``timer.cancel`` pour sa minuterie. De ce
que Home Assistant connaît, seul ce qui est nommé dans les réglages est demandé. Mariner
ne déclenche pas d'événements propres à Home Assistant, ce qui demanderait le jeton d'un
administrateur.

Le jeton est gardé dans ``home_assistant.json``, dans le dossier où Mariner garde son mot
de passe, que son compte est seul à pouvoir lire. Il n'est plus affiché, ni écrit dans le
journal, et il est oublié quand l'adresse change.

Une impression n'attend jamais Home Assistant. Pour tout ceci, sauf l'arrivée d'un
fichier, les impressions doivent être suivies : voir ``[follow] enabled`` et
``[sdcp] history_enabled`` dans :doc:`configuration`.
