Imprimer, et faire tout le reste
================================

Cette page s'adresse à qui n'a jamais imprimé en résine, et à qui veut faire une chose
précise sans tout lire. La première partie mène un modèle de l'ordinateur au plateau, une
étape après l'autre. Chacune des suivantes est une tâche, en quelques étapes. Meepearl doit
être installé et vous devez pouvoir vous connecter : sinon, commencez par :doc:`requirements`,
puis :doc:`first-visit-and-first-print`. Chaque bouton est décrit dans :doc:`screens`.

.. contents:: Sur cette page
   :local:
   :depth: 1

Imprimer un modèle, du trancheur au plateau
-------------------------------------------

Une imprimante à résine éclaire une résine liquide à travers un écran, une fine couche à la
fois. Le modèle pend la tête en bas sous un plateau qui monte un peu après chaque couche. Un
*trancheur* est le logiciel qui découpe votre modèle en couches : Lychee Slicer, ChiTuBox
et d'autres.

.. warning::

   La résine liquide irrite la peau et les yeux. Chaque fois que vous en manipulez, portez des
   gants en nitrile et des lunettes de protection, et aérez la pièce. L'alcool qui lave un
   modèle s'enflamme facilement : tenez-le loin des flammes, des étincelles et des chauffages.
   Ne versez ni résine ni liquide de lavage dans l'évier : faites durcir les restes au soleil,
   dehors, dans un récipient ouvert et loin de toute flamme, puis jetez-les selon les règles
   de votre commune. Ce que dit le fabricant de la résine passe avant tout.

1. Trancher le modèle
~~~~~~~~~~~~~~~~~~~~~

Sur votre ordinateur, ouvrez le modèle dans le trancheur et
choisissez le modèle exact de votre imprimante : le fichier est fait pour son écran.
Choisissez la résine, ou tapez les temps d'exposition que donne son fabricant. Inclinez le
modèle et ajoutez des supports, qui le tiennent au plateau, puis tranchez.

2. Envoyer le fichier
~~~~~~~~~~~~~~~~~~~~~

Dans Lychee Slicer, ouvrez les réglages de l'imprimante et appuyez sur *Discover* à côté de
*Ethernet/Wifi* : Lychee trouve Meepearl. Cela se fait une seule fois. Ensuite,
*Send wirelessly to* envoie le fichier. :doc:`sdcp-clients` montre chaque étape en images,
pour ChiTuBox aussi. Depuis un autre trancheur, enregistrez le fichier et
envoyez-le depuis la page de Meepearl : **Fichiers**, **Envoyer un fichier**.

3. Préparer l'imprimante
~~~~~~~~~~~~~~~~~~~~~~~~

Vérifiez que le plateau est propre, vide et bien vissé, que la cuve ne contient aucun
morceau durci et qu'elle est remplie, sous son repère, d'une résine bien secouée. Fermez le
capot. La première fois, réglez le plateau comme le dit le manuel de l'imprimante.

4. Ouvrir Meepearl
~~~~~~~~~~~~~~~~~~

Le fichier qui vient d'arriver est sur la page d'accueil, avec l'heure à laquelle son
impression finirait et la résine nécessaire.

.. figure:: ../_static/screens/home-received.fr.webp
   :alt: La page d'accueil avec un fichier qui vient d'arriver : la tour Meepearl, l'heure de fin, la résine nécessaire et le bouton Imprimer
   :width: 300px

5. Lancer l'impression
~~~~~~~~~~~~~~~~~~~~~~

Appuyez sur **Imprimer**. La page montre ce qu'elle sait, et demande ce qu'elle ne voit
pas : que la dernière impression est retirée, la cuve remplie et le capot fermé. Allez voir,
puis appuyez sur **Oui, imprimer**.

.. figure:: ../_static/screens/print-question.fr.webp
   :alt: La question avant une impression : la résine demandée, la température, l'heure de fin, la résine dans la cuve, et les boutons Oui, imprimer et Pas encore
   :width: 300px

6. Suivre d'où vous êtes
~~~~~~~~~~~~~~~~~~~~~~~~

La page d'accueil montre où en est l'impression et quand elle finit. Vous pouvez fermer la
page : l'impression continue sans elle.

.. figure:: ../_static/screens/home-printing.fr.webp
   :alt: La page d'accueil pendant une impression : 41 %, l'heure de fin, le temps restant, et les boutons Pause et Arrêter
   :width: 300px

7. Voir qu'elle est finie
~~~~~~~~~~~~~~~~~~~~~~~~~

Quand l'impression est finie, la page d'accueil affiche **Impression terminée**.

.. figure:: ../_static/screens/home-ended.fr.webp
   :alt: La page d'accueil après une impression : Impression terminée, sa durée, ses couches et la résine utilisée
   :width: 300px

8. Retirer le modèle
~~~~~~~~~~~~~~~~~~~~

Gardez vos gants. Laissez le modèle égoutter, dévissez le plateau et décollez
le modèle avec une spatule. Lavez-le comme le dit le fabricant de la résine, laissez-le
sécher, retirez les supports, puis durcissez-le sous une lumière ultraviolette. Refermez le
capot : la lumière du jour durcit la résine restée dans la cuve.

9. Regarder la cuve avant l'impression suivante
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

S'il manque un morceau au modèle, il est souvent collé au fond de la cuve, où l'impression
suivante l'écraserait, percerait le film et abîmerait l'écran. Avec vos gants et vos
lunettes, videz la cuve à travers un filtre, puis décollez le morceau doucement, avec une
spatule en plastique, sans rayer le film.

Refaire une impression
----------------------

1. Sur la page d'accueil, sous **Réimprimer**, appuyez sur l'une des trois dernières
   impressions. Pour une plus ancienne, appuyez sur **Tout voir**, ou ouvrez **Historique**,
   la ligne de l'impression, puis **Réimprimer**.
2. Répondez à la question, comme pour une première impression.

.. figure:: ../_static/screens/history.fr.webp
   :alt: Une ligne de l'historique ouverte : sa durée, ses couches, sa résine et son coût
   :width: 300px

Vérifier tôt que l'impression tient
-----------------------------------

Une impression qui se décolle du plateau le fait dans ses premiers millimètres. Meepearl peut
faire une pause, une seule fois, dans les supports, pour que vous alliez voir.

1. Dans la question avant l'impression, cochez **Faire une pause pour vérifier l'accroche**. Pour l'avoir
   cochée à chaque impression : **Réglages**, **Imprimante**.
2. Quand la page demande **L'impression tient-elle au plateau ?**, allez regarder sous le
   plateau.
3. Si les supports sont tous là, appuyez sur **Reprendre**. Sinon, appuyez sur **Arrêter** : vous
   économisez la résine et les heures qui restaient.

.. figure:: ../_static/screens/home-check.fr.webp
   :alt: La page demande si l'impression tient au plateau, avec les boutons Reprendre et Arrêter
   :width: 300px

C'est pour les fichiers ``.ctb`` et ``.goo``, et Meepearl ne fait pas de pause là où il ne
peut pas être sûr d'être dans les supports.

Finir une impression à l'heure voulue
-------------------------------------

Meepearl peut calculer quand la lancer, pour que l'impression soit tout juste finie quand vous
vous levez ou rentrez.

1. Préparez l'imprimante comme pour toute impression, le plus tard possible : une résine qui
   repose des heures se dépose.
2. Dans la question avant l'impression, cochez **Finir à une heure choisie**, et donnez
   l'heure sous **Finie vers**. La page dit quand l'impression serait lancée.
3. Appuyez sur **Programmer**, et laissez l'imprimante allumée.
4. Jusqu'au lancement, la page d'accueil affiche **Impression programmée**.
   **Imprimer maintenant** la lance aussitôt, **Abandonner** l'annule.

Si quelque chose a changé entre-temps, par exemple une imprimante éteinte ou un fichier
remplacé, l'impression n'est pas lancée et la page d'accueil dit pourquoi. Voir
:ref:`help-finish-at`.

.. figure:: ../_static/screens/print-finish-at.fr.webp
   :alt: La question avant une impression, avec Finir à une heure choisie cochée, l'heure, et le bouton Programmer
   :width: 300px

Mettre en pause ou arrêter
--------------------------

* **Pause** agit tout de suite, et **Reprendre** continue. Une pause peut laisser une ligne sur
  le modèle : faites-la dans les supports plutôt que dans le modèle.
* **Arrêter** demande confirmation. Une impression arrêtée ne peut pas être reprise : il
  faut la relancer depuis la première couche.

.. figure:: ../_static/screens/stop-question.fr.webp
   :alt: La question avant d'arrêter une impression, avec les boutons Arrêter l'impression et Continuer l'impression
   :width: 300px

Imprimer quand il fait froid
----------------------------

Une résine froide est épaisse, et les impressions ratent. Avec un capteur et une prise que
commande Home Assistant, Meepearl peut chauffer d'abord et imprimer une fois qu'il fait bon.

.. warning::

   Meepearl n'est pas un dispositif de sécurité. Prenez un chauffage fait pour rester allumé
   sans surveillance, avec son propre thermostat, et tenez-le loin de la résine et de l'alcool.

1. Une seule fois : reliez Home Assistant, comme dans `Être prévenu sur son téléphone`_.
   Puis, dans **Réglages**, **Équipements**, nommez le capteur, le chauffage et la
   **Minuterie qui limite le chauffage**, qui le coupe si Meepearl s'arrête. Cochez
   **Attendre la bonne température avant de lancer une impression**, et appuyez sur **Enregistrer et essayer**.
   :doc:`home-assistant` montre comment faire la minuterie.
2. Ensuite, quand il fait trop froid, la question avant une impression propose
   **Chauffer puis imprimer**.
3. La page d'accueil montre la température pendant que l'impression attend. S'il ne fait pas
   assez chaud à temps, une heure au plus, l'impression n'est pas lancée et la page dit
   pourquoi. **Abandonner** met fin à l'attente.

.. figure:: ../_static/screens/print-cold.fr.webp
   :alt: La question quand il fait trop froid : elle dit la température, avec les boutons Chauffer puis imprimer, Imprimer maintenant et Pas encore
   :width: 300px

.. figure:: ../_static/screens/home-waiting.fr.webp
   :alt: La page d'accueil pendant que l'impression attend la bonne température
   :width: 300px

Changer de résine
-----------------

1. Mettez des gants et des lunettes. L'imprimante éteinte ou au repos, reversez la résine à
   travers un filtre, et nettoyez la cuve.
2. Remplissez la cuve avec l'autre résine.
3. Dans **Réglages**, **Résines**, choisissez-la sous **Résine dans la cuve**, ou faites-le dans
   la question avant la prochaine impression. Si elle n'est pas encore dans la liste, donnez
   son nom et sa couleur, puis appuyez sur **Ajouter**.

Chaque impression garde alors le nom de sa résine dans l'historique.

.. figure:: ../_static/screens/settings-resins.fr.webp
   :alt: L'onglet Résines des réglages : la résine dans la cuve, et la liste des résines
   :width: 300px

Remuer la résine
----------------

Une résine restée des heures au repos se dépose : ses pigments descendent au fond, et les
impressions sortent inégales. Le plateau peut la remuer pour vous, en montant et en descendant
dans la cuve. C'est pour une imprimante reliée par son câble. Cela n'a pas encore été essayé
sur une vraie imprimante : restez à côté, son interrupteur à portée de main.

1. Vérifiez qu'il n'y a rien sur le plateau et rien de dur dans la cuve : ce serait poussé à
   travers le film.
2. Sur la page d'accueil, appuyez sur **Remuer la résine**, et choisissez pendant combien de
   minutes : 5 suffisent d'habitude pour une résine restée une nuit au repos.
3. Répondez à la question par **Oui, remuer**. Le plateau cherche d'abord le fond, puis monte
   et descend, vibre chaque fois qu'il est en bas, et s'approche très lentement du film,
   jusqu'à 0,5 mm.
4. **Arrêter le plateau** y met fin avant l'heure : le plateau remonte, puis s'arrête.

Ce qui s'est déposé dans les coins n'est pas atteint : remuez-le à la main, avec une spatule
en plastique.

Pour le faire avant chaque impression, cochez **Remuer d'abord la résine** dans la question
avant une impression, ou **Remuer la résine avant d'imprimer** dans les réglages, onglet
**Imprimante**, qui peut aussi ne le faire que si la résine a reposé tant d'heures. Voir :ref:`help-stir-first`.

Si la résine est restée dans la cuve des semaines ou des mois :

1. Décollez à la main ce qui tient au film, avec une spatule en plastique souple : le plateau
   n'enlève pas une croûte.
2. Versez la résine à travers un filtre, et regardez le film : un morceau dur serait écrasé
   contre l'écran. Remettez-la dans la cuve.
3. Remuez-la 10 minutes, regardez, et recommencez autant de fois qu'il le faut, jusqu'à ce que
   la couleur soit la même partout. Une fois sûr qu'il ne reste rien de dur, vous pouvez choisir
   **Jusqu'au film, à vos risques**.

Mieux vaut ne pas laisser de résine dans la cuve : remettez-la dans une bouteille opaque
quand vous n'imprimez pas pendant quelques jours.

.. figure:: ../_static/screens/plate-stir.fr.webp
   :alt: La question avant de remuer la résine : pendant combien de minutes, ce à quoi prendre garde, et les boutons Oui, remuer et Pas encore
   :width: 300px

Égoutter une impression plus vite
---------------------------------

1. L'impression finie, laissez-la sur le plateau, au-dessus de la cuve.
2. Sur la page d'accueil, appuyez sur **Faire égoutter**, choisissez pendant combien de
   minutes, puis appuyez sur **Oui, vibrer**. Le plateau vibre là où il est, quelques
   secondes à la fois, et la page dit environ combien de fois par seconde. Le nombre réel
   peut être plus bas, si l'imprimante va plus lentement que demandé. Si un chauffage est réglé, il
   peut être allumé pendant ce temps : laissez la case cochée.
3. Laissez égoutter encore un moment, puis retirez-la comme d'habitude.

Là aussi, c'est pour une imprimante reliée par son câble, et cela n'a pas encore été essayé
sur une vraie imprimante. Une pièce qui tient mal peut tomber dans la cuve, et les
vibrations peuvent à la longue desserrer les vis du plateau : regardez-les de temps en temps.

D'après le calcul, les vibrations font gagner peu, car un plateau est lent, et elles ne
projettent pas de résine. C'est l'attente qui fait le plus : après une dizaine de minutes,
il ne vient plus grand-chose. La chaleur donne le même résultat plus tôt : à
30 °C, un film de résine met environ un quart de temps en moins à s'amincir qu'à 25 °C. Ce
qui reste entre les supports, dans les petits détails et dans les creux ne descend pas tout
seul : inclinez le plateau à la main au-dessus de la cuve, ou lavez la pièce.

Ranger les fichiers
-------------------

1. Ouvrez **Fichiers**. **Récents** et **Fréquents** montrent ce qui a été imprimé ; le champ
   **Chercher un nom** retrouve un fichier par son nom.
2. Appuyez sur un fichier pour voir son image et ses détails.
3. Le menu ``⋯`` de sa fenêtre contient **Renommer ou déplacer** et **Supprimer**. Un fichier supprimé
   ne peut pas être récupéré.
4. Le menu ``⋯`` de la page contient **Nouveau dossier**, et **Faire de la place**, qui liste
   les fichiers déjà imprimés pour que vous choisissiez lesquels supprimer (voir
   :ref:`help-make-room`).

.. figure:: ../_static/screens/files.fr.webp
   :alt: La page des fichiers : un dossier et quatre fichiers, chacun avec son image, sa durée et sa taille
   :width: 300px

.. figure:: ../_static/screens/file.fr.webp
   :alt: La fenêtre d'un fichier : son image, ses couches, sa durée, sa hauteur et le bouton Imprimer
   :width: 300px

Savoir qu'un fichier est entier
-------------------------------

Un transfert interrompu, ou une carte qui faiblit, peut laisser un fichier qui s'imprime
mal. Meepearl examine chaque fichier à son arrivée.

1. Envoyez le fichier, depuis le trancheur ou depuis la page.
2. Ouvrez **Fichiers** et appuyez sur le fichier. Sa fenêtre dit ce qui a été trouvé : le
   fichier est **Non imprimable** (il ne peut pas être lu), est prévu pour une autre
   imprimante, est trop haut, demande plus de résine que la cuve n'en contient, est en partie
   abîmé, ou a une couche vide.

3. Si quelque chose est abîmé, envoyez de nouveau le fichier. Pour une couche vide, tranchez
   de nouveau le modèle et regardez ses supports.

Tous les dommages ne sont pas trouvés : un fichier sans remarque peut tout de même être
mauvais. Meepearl ne refuse rien : c'est vous qui décidez. Pour en être averti sur votre
téléphone, voir `Être prévenu sur son téléphone`_. Voir aussi :ref:`help-file`.

Entretenir l'imprimante
-----------------------

Meepearl compte ce qui s'use : le film de la cuve, l'écran et, si une ventilation est
reliée, son filtre.

1. Dans **Réglages**, **Entretien**, appuyez sur **Ajouter un rappel** sous une pièce, indiquez au
   bout de combien d'usage vous voulez être prévenu, puis appuyez sur **Enregistrer**.
2. Quand le rappel arrive, allez regarder. Appuyez sur **Encore bon** pour être prévenu plus
   tard, ou sur **Je l'ai changé** une fois la pièce changée.

.. figure:: ../_static/screens/settings-upkeep.fr.webp
   :alt: L'onglet Entretien des réglages : une jauge pour le film de la cuve et une pour l'écran
   :width: 300px

Voir l'imprimante depuis une autre pièce
----------------------------------------

1. Prenez une caméra qui donne une image sur le réseau, ou un module caméra pour Raspberry
   Pi : éteignez le Raspberry Pi et débranchez son alimentation avant de brancher le module.
   :doc:`cameras` montre les deux.
2. Dans **Réglages**, **Équipements**, sous **Caméras**, donnez son nom et l'endroit où elle
   est, puis appuyez sur **Ajouter cette caméra**.
3. Son image est sur la page d'accueil. Pour une vidéo de chaque impression, choisissez la
   **Caméra du timelapse** et appuyez sur **Enregistrer le timelapse**. Il faut pour cela un
   programme à installer une fois : voir :doc:`cameras`.

.. figure:: ../_static/screens/settings-cameras.fr.webp
   :alt: La partie des réglages où une caméra s'ajoute
   :width: 300px

Être prévenu sur son téléphone
------------------------------

Avec Home Assistant et son application sur votre téléphone, Meepearl envoie un message quand
une impression est finie, s'arrête d'elle-même, vous attend, ou quand l'imprimante ne répond
plus.

1. Dans Home Assistant, créez un utilisateur réservé à Meepearl, qui ne soit pas
   administrateur, et un jeton d'accès pour cet utilisateur.
2. Dans **Réglages**, **Équipements**, remplissez **Adresse de Home Assistant**,
   **Jeton d'accès de longue durée** et **Notification à utiliser (facultatif)**.
3. Appuyez sur **Enregistrer et essayer** : un message d'essai arrive sur votre téléphone.

:doc:`home-assistant` dit où trouver chacun d'eux.

Avec un iPhone et sans Home Assistant, l'imprimante peut être montrée dans Maison, d'Apple, qui en
dit moins : voir :doc:`homekit`. Pour d'autres programmes, voir :doc:`mqtt`.
Pour regarder une impression depuis une application du téléphone, voir :doc:`mobile-apps`.
Pour qu'un robot ouvre le capot ou retire le plateau, voir :doc:`robots`.

.. figure:: ../_static/screens/settings-equipment.fr.webp
   :alt: L'onglet Équipements des réglages, à la liaison avec Home Assistant
   :width: 300px

Mettre la page sur l'écran d'accueil du téléphone
-------------------------------------------------

* Sur un iPhone, dans Safari : le bouton de partage, puis *Sur l'écran d'accueil*.
* Sur Android, dans Chrome : le menu, puis *Ajouter à l'écran d'accueil*.

La page s'ouvre alors depuis son icône. Dans **Réglages**, **Apparence**, choisissez son
fond, clair ou sombre, ses couleurs, sa police et sa langue ; le navigateur de chaque
appareil garde ses propres choix.

.. figure:: ../_static/screens/settings-appearance.fr.webp
   :alt: L'onglet Apparence des réglages : le fond de la page et les couleurs
   :width: 300px

Quand quelque chose ne va pas
-----------------------------

La page affiche un message
   Appuyez sur **Que faire ?** à côté : le guide s'ouvre au bon endroit. Le point
   d'interrogation en haut l'ouvre à l'écran où vous êtes.

L'imprimante ne répond pas
   Vérifiez qu'elle est allumée, puis son câble. **Voir le diagnostic** montre ce que
   Meepearl en a su en dernier.

Elle a cessé de répondre pendant une impression
   La page garde où en était l'impression. Allez voir avant d'éteindre quoi que ce soit :
   l'imprimante imprime peut-être encore.

L'impression est ratée
   Meepearl ne peut pas voir qu'un modèle s'est décollé du plateau : vous seul le pouvez.
   Arrêtez l'impression, mettez des gants et des lunettes, videz la cuve à travers un filtre,
   et regardez les supports, les premières couches et la température.

.. figure:: ../_static/screens/home-offline.fr.webp
   :alt: La page d'accueil quand l'imprimante ne répond pas, avec le bouton Voir le diagnostic
   :width: 300px

.. figure:: ../_static/screens/home-silent.fr.webp
   :alt: La page d'accueil quand l'imprimante a cessé de répondre pendant une impression : l'heure de la dernière nouvelle, et où elle en était
   :width: 300px

:doc:`troubleshooting` va plus loin.

Changer de carte, ou repartir après une erreur
----------------------------------------------

1. Dès maintenant, tant que tout va bien : dans **Réglages**, **Ordinateur**,
   sous **Sauvegarde des réglages**, appuyez sur **Sauvegarder les réglages**. Gardez le fichier sur votre
   ordinateur, en lieu sûr. Sauvegardez de nouveau après avoir changé vos
   réglages.
2. Préparez la nouvelle carte, ou le Raspberry Pi, comme la première fois,
   installez Meepearl et choisissez un mot de passe.
3. Quand rien ne s'imprime, allez au même endroit, appuyez sur **Remettre une sauvegarde**
   et choisissez votre fichier.
4. Saisissez de nouveau ce que la page demande. Réglez de nouveau ce qui n'est
   pas dans le fichier : le code à usage unique, les clés d'accès,
   l'application Maison d'Apple et ce que disait ``config.toml``.

Les fichiers à imprimer et les vidéos de timelapse ne sont pas dans le fichier.
Ce qu'il contient, et quand il est refusé :
:ref:`Sauvegarder les réglages et les remettre en place`.

Tout éteindre
-------------

1. Attendez la fin de l'impression.
2. Dans **Réglages**, **Ordinateur**, appuyez sur **Éteindre**, et attendez que le voyant du
   Raspberry Pi ne clignote plus.
3. Éteignez l'imprimante. Si elle alimente le Raspberry Pi, cela le coupe aussi : l'étape 2
   évite d'abîmer sa carte.

.. figure:: ../_static/screens/settings-computer.fr.webp
   :alt: L'onglet Ordinateur des réglages, avec les boutons Redémarrer et Éteindre
   :width: 300px

Ce qui n'a pas encore été essayé sur une vraie impression
---------------------------------------------------------

Ces parties n'ont été essayées qu'avec des appareils simulés. Restez près de l'imprimante la
première fois que vous vous en servez :

* remuer la résine, depuis la page d'accueil ou avant une impression ;
* faire égoutter une impression en faisant vibrer le plateau ;
* la pause pour vérifier que l'impression tient ;
* le chauffage avant une impression ;
* une impression programmée pour finir à une heure choisie ;
* une caméra, le timelapse, et ce que la caméra dit d'une imprimante qui ne répond plus ;
* la lumière qui suit une impression ;
* les robots, MQTT, Matter, et l'app Maison d'Apple avec un iPhone ;
* les imprimantes jointes par le réseau (voir :doc:`supported-printers`) ;
* le dossier partagé (voir :doc:`network-folder`).

Page suivante : :doc:`screens`.
