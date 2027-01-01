Visite des écrans
==================

Cette page passe en revue chaque écran de la page de Meepearl : ce qu'il montre, ce que fait
chaque bouton, ce qu'il demande avant d'agir et ce qui ne peut pas être annulé. Les écrans sont
décrits tels qu'un téléphone les affiche. La connexion est décrite dans :doc:`la première
visite et la première impression <first-visit-and-first-print>`, le mot de passe, le code à
usage unique et les clés d'accès dans :doc:`password-and-settings`, et les messages affichés
quand quelque chose ne va pas dans :doc:`errors`.

La barre de navigation
----------------------

.. figure:: ../_static/screens/home-computer.fr.webp
   :alt: La page d'accueil pendant une impression, sur un ordinateur : le menu en haut, l'avancement à gauche, la couche en cours à droite

En haut de chaque page se trouvent le nom de l'imprimante, ou son modèle si elle n'a pas de
nom, et un mot qui dit ce qu'elle fait : **Prête**, **En cours**, **En pause**, **En attente**
(de son heure, de la bonne température, ou de la fin de l'envoi du fichier), **En mouvement**
(son plateau, pour remuer la résine ou la faire égoutter), **Robot au travail**, **Hors ligne**
ou, pendant 12 heures après une impression, **Terminée** ou **Arrêtée**. Le menu a quatre
liens : **Accueil**, **Fichiers**, **Historique** et **Réglages**. Sur un téléphone ou une
tablette, il reste en bas de l'écran ; sur un ordinateur, il est dans la barre du haut. La page
où vous êtes est mise en évidence.

L'aide
~~~~~~

.. figure:: ../_static/screens/help.fr.webp
   :alt: Le guide, ouvert par-dessus la page
   :width: 300px

Le point d'interrogation en haut à droite, **Aide sur cet écran**, ouvre ce guide par-dessus la
page : d'abord la partie sur l'écran où vous êtes, puis **Tout le guide**. **Chercher dans
l'aide** trouve les passages qui contiennent tous les mots que vous tapez. **Fermer** vous
ramène à la page comme vous l'aviez laissée ; le bouton de retour du navigateur aussi, une
étape à la fois.

À côté d'un message d'erreur, **Que faire ?** ouvre le guide à l'entrée de ce message. Le guide
fait partie de Meepearl : il se lit sans Internet, dans la langue de la page, et correspond à
la version que vous avez.

.. _help-home:

La page d'accueil
-----------------

.. figure:: ../_static/screens/home-ready.fr.webp
   :alt: La page d'accueil au repos : Prête à imprimer, le bouton Choisir un fichier, et les interrupteurs des équipements
   :width: 300px

Elle montre ce qui compte sur le moment : un fichier qui vient d'arriver, une impression en
cours, ou comment s'est passée la dernière. La page se met à jour toutes les 5 secondes.
Jusqu'à la première réponse, elle affiche **Connexion à l'imprimante…**.

* Un fichier vient d'arriver et l'imprimante est au repos : son image, l'heure de son arrivée,
  l'heure à laquelle il **Finirait vers** s'il était lancé maintenant et la **Résine
  nécessaire**. **Imprimer** le lance, après une question (voir `Avant de lancer une
  impression`_) ; **Détails** ouvre la fenêtre du fichier (voir `Un fichier`_), et **Choisir un
  autre fichier** la liste des fichiers. Le fichier proposé est le plus récent du dossier de
  départ qui n'a pas été imprimé depuis son arrivée. Il est proposé pendant un jour, ou plus
  longtemps s'il est arrivé après le début de la dernière impression. Aucun fichier n'est
  proposé si l'historique des impressions n'est pas gardé (voir :doc:`configuration`).
* Une impression a fini il y a moins de 12 heures : son image, **Impression terminée**,
  **Impression arrêtée** ou **Impression finie, issue inconnue**, et l'heure de la fin.
  **Réimprimer** pose la même question. Dessous se trouvent sa durée, ses couches, et la résine
  utilisée quand le fichier dit combien, avec son coût si un prix est défini (voir
  :doc:`configuration`). Si un fichier est aussi arrivé, le plus récent des deux vient en
  premier. **Faire égoutter** fait vibrer le plateau pour que la résine tombe plus vite (voir
  `Faire bouger le plateau`_).
* Rien de nouveau : la page affiche **Prête à imprimer**, avec **Choisir un fichier**.
  Dessous, **Dernière impression** dit comment s'est passée la dernière, **Terminée** ou
  **Arrêtée**, et quand elle a fini.
* **En cours** : l'avancement en grand, au-dessus d'une barre de progression, avec l'objet à
  côté, éclairé à peu près jusqu'à la hauteur atteinte. Sous la barre, **Fin vers 10:50**, puis
  le temps qui reste et le nom du fichier. **Détails** montre le reste : la couche en cours,
  depuis combien de temps l'impression dure, et si l'heure de fin vient de la cadence observée,
  de la durée de vos impressions passées ou de l'estimation du trancheur (voir `Combien de
  temps dure une impression`_). Si l'imprimante n'indique pas son avancement, il n'y a pas de
  chiffre, et la page le dit.

  Deux boutons : **Pause** et **Arrêter**. **Pause** agit tout de suite, sans demander ; la
  page affiche **Impression en pause**.

  Dessous, ou à côté sur un ordinateur, l'impression en images : ce que voit chacune de vos
  caméras (voir :doc:`cameras`), et la **Couche** en cours, telle que l'écran de l'imprimante
  l'éclaire (fichiers ``.ctb`` et ``.goo`` seulement). L'une est en grand, avec toutes les images en petit
  dessous : appuyez sur l'une pour l'agrandir ; le navigateur retient votre choix. Une couche
  trop complexe n'est pas dessinée, et la page dit qu'elle ne peut pas être montrée.
* **En pause** : la même chose sans l'heure de fin, et **Reprendre** à la place de **Pause**.
  La page affiche **Impression reprise**.
* Si l'impression doit être mise en pause pour vérifier son accroche (voir `Vérifier l'accroche
  d'une impression`_), une ligne sous les chiffres dit où cela en est.
* **La caméra ne voit rien grandir sous le plateau** : quand cela a été remarqué, et un lien,
  **Voir les images**, vers ce que voient vos caméras. L'impression continue : allez la voir.
  **Vu** fait disparaître l'avis ; l'impression suivante aussi. Coupé tant que vous n'avez pas
  choisi de caméra pour cela, aveugle aux 45 premiers millimètres, et pas encore essayé sur
  une vraie impression : voir
  :ref:`help-not-growing`.
* **L'alimentation de l'ordinateur de Meepearl a faibli pendant cette impression**, ou,
  une fois finie, pendant la dernière : quand, combien de fois, et que faire. **Compris** la
  fait disparaître pour cette impression ; l'impression suivante aussi. L'impression n'est ni
  mise en pause ni arrêtée. Voir :ref:`help-under-voltage`.
* **Hors ligne** : la page affiche **L'imprimante ne répond pas**. Vérifiez que
  l'imprimante est allumée et bien reliée, par son câble ou par le réseau. **Voir le
  diagnostic** montre ce que Meepearl en a su en dernier.
* **Dernière nouvelle à 10:32** : l'imprimante, ou Meepearl, a cessé de répondre pendant une
  impression. **L'impression continue peut-être.** La page garde ce qu'elle savait :
  l'avancement, la couche, et l'heure approximative où l'impression devait finir. Il n'y a rien
  à presser tant que rien ne répond. Si l'imprimante reste muette, c'est affiché pendant 12
  heures. Avec une caméra, une ligne dit si quelque chose bouge encore (voir :doc:`cameras`).

Meepearl suit une impression jusqu'à sa fin, même quand cette page est fermée. Une impression
arrêtée depuis cette page ou depuis un trancheur est notée **Arrêtée** ; celle qui est arrêtée
sur l'écran de l'imprimante dans ses toutes dernières couches est notée **Terminée**. Si
Meepearl ne peut pas dire comment elle a fini, parce qu'il était éteint, parce que l'imprimante
ne répondait pas à ce moment-là, ou parce qu'il ne sait pas lire le fichier, il le dit et
montre le fichier seul.

**Réimprimer** est là dès qu'un fichier a été imprimé, tant qu'aucune impression n'attend. Il
montre les trois derniers fichiers imprimés qui sont encore là, chacun avec une image de ce
qu'il imprime et le nombre de fois où il l'a été. Appuyez sur l'un d'eux pour le réimprimer,
après la même question. **Tout voir** les liste dans la page des fichiers.

Les petites images d'un objet, ici, dans les fichiers et dans l'historique, sont dessinées
dans la couleur des boutons, en lignes comme les couches d'une impression. La fenêtre d'un
fichier montre l'image telle que le trancheur l'a faite : c'est là qu'on vérifie ce qui sera
imprimé.

Tant que le modèle de l'imprimante n'est pas choisi, et tant que rien ne s'imprime, la page
demande **Quelle est votre imprimante ?** Choisissez-la et appuyez sur **Utiliser ce modèle**,
ajoutez-la si elle n'est pas dans la liste, ou appuyez sur **Plus tard** : la question n'est
plus posée. La même liste est dans les réglages (voir `Réglages : Imprimante`_).

Quoi que fasse l'imprimante, une partie intitulée **Équipements** a un interrupteur pour le
chauffage, un pour la ventilation et un pour la lumière, une fois que vous les avez nommés dans
les réglages. Pendant une impression, elle se replie en une ligne, qui s'ouvre quand on appuie
dessus. Chaque interrupteur montre l'état donné par Home Assistant, **En marche**, **À
l'arrêt** ou **État inconnu**, et l'heure où il doit s'éteindre. Si l'état est inconnu, il y a
deux boutons à la place, **Allumer** et **Éteindre**. La page peut demander d'abord : **Allumer
le chauffage ?** depuis Internet, **Éteindre la ventilation ?** quand une impression est en
cours ou que le chauffage est allumé. Voir :doc:`home-assistant`.

Entre les impressions, une partie intitulée **Caméras** montre ce que voient vos
caméras, une fois que vous en avez ajouté une (voir :doc:`cameras`).

Si Meepearl lui-même ne répond pas et qu'aucune impression n'était en cours, la page affiche
**Meepearl est injoignable** et réessaie toute seule. Le mot qui dit l'état de l'imprimante
n'est alors pas affiché.

.. _help-plate:

Faire bouger le plateau
-----------------------

Pour une imprimante reliée par son câble, et seulement depuis le réseau local, la page
d'accueil a deux boutons qui font bouger le plateau en dehors d'une impression. Aucun n'a
encore été essayé sur une vraie imprimante : restez à côté, son interrupteur à portée de main.

* **Remuer la résine**, quand rien ne s'imprime. Le plateau descend d'abord chercher le fond de
  la cuve, puis monte et descend entre 3 et 15 mm au-dessus du film. Chaque fois qu'il est en
  bas, il vibre un peu, puis descend encore jusqu'à 0,5 mm, de plus en plus lentement, pour
  chasser vers les bords ce qui s'y est déposé. Il remonte aussi lentement.
* **Faire égoutter**, une fois une impression finie. Le plateau descend de 2 mm et remonte,
  puis vibre quelques secondes juste sous l'endroit où il est, de 0,5 mm de large à 5 fois par
  seconde jusqu'à 0,17 mm à 15 fois par seconde, puis l'inverse. Il se repose 20 secondes, puis
  recommence. Il ne descend pas jusqu'à la cuve, et ne fait rien s'il est à moins de 40 mm :
  faites-le alors à la main.

Chaque bouton demande pendant combien de temps, de 1 à 30 minutes, et vous fait confirmer ce
que Meepearl ne peut pas voir : qu'il n'y a rien sur le plateau ni dans la cuve, ou que la
pièce tient bien. Il rappelle aussi ce à quoi prendre garde, jusqu'à ce que vous cochiez **Ne
plus me le dire** ; la question, elle, est toujours posée, et chaque navigateur garde son
propre choix.

Pour remuer la résine, **Jusqu'où descendre** propose deux choix :

* **Sans toucher le film pendant le brassage**, le choix par défaut. Le film est quand même
  touché une fois, au début, pour que le plateau sache où il est.
* **Jusqu'au film, à vos risques**. Le plateau appuie jusqu'à trois fois sur le film, lentement,
  puis reste à 0,5 mm au-dessus. Un débris dur dans la cuve, même petit, peut percer le film et
  casser l'écran. Le bouton ne fait donc rien tant que vous n'avez pas coché **J'ai filtré la
  résine et passé une spatule en plastique sur le film : il ne reste rien de dur**. C'est
  demandé à chaque fois.

Ce choix n'est pas proposé quand ``stir_down_to_mm`` garde le plateau plus haut (voir
:doc:`configuration`).

Pendant que le plateau bouge, la page dit jusqu'à quand, et aucune impression ne peut être
lancée depuis Meepearl. Aucune heure de fin n'est annoncée tant que le plateau cherche le fond
de la cuve, avant de remuer. **Arrêter le plateau** le fait remonter, puis s'arrêter. S'il
s'arrête avant l'heure, la page dit pourquoi : une impression a commencé sur l'écran de
l'imprimante, l'imprimante ne disait plus où était son plateau (éteinte puis rallumée, par
exemple), le plateau n'était pas là où il était envoyé, il était trop bas pour vibrer, il
bougeait déjà, ou rien ne montre que l'imprimante va aussi lentement que demandé, ce qu'il faut
près du film. Dans ce dernier cas, faites remuer la résine de plus haut, avec
``stir_down_to_mm = 3`` (voir :doc:`configuration`).

Meepearl ne fait jamais bouger le plateau de lui-même, ni avant ni après une impression, sauf
si vous demandez que la résine soit remuée avant une impression (voir `Remuer la résine avant
une impression`_).

.. _help-robot:

Demander quelque chose à un robot
---------------------------------

Si un robot est réglé, la page d'accueil a un bouton pour lui tant que l'imprimante est au
repos. Pendant que le robot travaille, la page le dit et aucune impression ne démarre. Si la
page vous demande d'aller voir, appuyez sur **J'ai vérifié** une fois que rien ne gêne
l'imprimante. Voir :doc:`robots`.

.. _help-before-print:

Avant de lancer une impression
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/print-question.fr.webp
   :alt: La question avant une impression : la résine demandée, la température, l'heure de fin, la résine dans la cuve, et les boutons Oui, imprimer et Pas encore
   :width: 300px

Avant de lancer une impression, d'ici ou depuis les fichiers, la page pose une question. Avec
elle vient ce que Meepearl sait de l'impression : si le fichier est fait pour votre imprimante
ou pour une autre ; la résine qu'elle demande, et si une cuve pleine suffit quand la contenance
de la cuve est connue ; la température, si un capteur est nommé ; et l'heure où elle finirait.
Ce qui n'est pas connu est omis.

Si des résines ont été ajoutées (voir `Réglages : Résines`_), le menu **Résine dans la
cuve** montre la dernière indiquée : ne la changez que si la cuve a été remplie avec une
autre. Si le fichier a été imprimé avec une autre la dernière fois, la page affiche
**Dernière impression avec Aqua.**

La case **Faire une pause pour vérifier l'accroche** ne vaut que pour cette
impression : elle suit d'abord les réglages, et la changer ici ne change rien pour la
suivante. Voir `Vérifier l'accroche d'une impression`_.

La case **Remuer d'abord la résine** ne vaut elle aussi que pour cette impression : voir
`Remuer la résine avant une impression`_.

Vient ensuite ce que Meepearl ne peut pas voir : **Le plateau est vide, la cuve remplie et le
capot fermé ?** ou, s'il connaît la dernière impression, **La dernière impression (dragon.ctb)
est retirée du plateau, la cuve remplie et le capot fermé ?** **Oui, imprimer** lance
l'impression, **Pas encore** ne lance rien.

Si les impressions doivent attendre la bonne température (voir :doc:`home-assistant`) et qu'il
fait trop froid, les boutons sont **Chauffer puis imprimer** et **Imprimer maintenant** à la
place. La page d'accueil affiche ensuite **En attente de la bonne température**, avec la
température, l'heure jusqu'à laquelle l'impression attend, **Abandonner** et **Imprimer
maintenant**. Si l'impression n'est finalement pas lancée, la page d'accueil dit pourquoi
jusqu'à ce que vous appuyiez sur **Compris**.

Si une autre impression attend d'être lancée, la question prévient qu'imprimer ce fichier
l'abandonne.

Une fois l'impression lancée, la page affiche **Impression lancée**. Si une impression est déjà
en cours, ou si l'imprimante ne répond pas, la question le dit et ne lance rien. Si
l'imprimante ne peut pas démarrer pour une autre raison, la question reste ouverte et la page
dit pourquoi.

Une imprimante à laquelle Meepearl envoie le fichier par le réseau doit d'abord le recevoir :
la page affiche alors **Envoi du fichier à l'imprimante** à la place, et la page d'accueil montre
la part déjà envoyée. L'impression commence quand le fichier est entièrement arrivé.
**Abandonner** met fin à l'envoi, et l'impression n'est pas lancée.

.. _help-stir-first:

Remuer la résine avant une impression
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pour une imprimante reliée par son câble, et seulement depuis le réseau local, la question
avant une impression a la case **Remuer d'abord la résine**, avec le nombre de minutes. Elle
est cochée si les réglages le disent (voir `Réglages : Impressions`_), et ce que vous y changez
ne vaut que pour cette impression. Quand Meepearl peut le savoir, la question dit aussi depuis
combien de temps la résine repose.

* Le plateau remue la résine, en ne touchant le film qu'une fois, au début, puis l'impression
  part toute seule. La page d'accueil affiche **La résine est remuée** et ce qui est imprimé
  ensuite. L'heure de fin que montre la question en tient compte.
* Si l'impression attend la bonne température, la résine est remuée une fois celle-ci atteinte,
  juste avant le départ : une résine tiède se mélange mieux. S'il fait de nouveau trop froid à
  ce moment-là, l'impression attend encore. Celle qui doit finir à une heure donnée part
  d'autant plus tôt.
* **Arrêter le plateau** abandonne aussi l'impression.
* Si la résine n'est pas remuée jusqu'au bout, quelle qu'en soit la raison, l'impression ne
  part pas, et la page d'accueil le dit.
* La résine n'est jamais remuée pour une impression lancée depuis l'écran de l'imprimante, un
  trancheur ou Internet : de là, celle qui attend que la résine soit remuée ne peut être
  qu'abandonnée.

Si les réglages disent **Seulement si la résine a reposé assez longtemps**, la case est cochée
une fois ce nombre d'heures passé depuis la dernière impression, quelle qu'en soit la fin, ou
depuis que le plateau a remué la résine jusqu'au bout pour la dernière fois. Meepearl ne sait
pas ce que vous faites à la main : remuer, verser une autre résine, changer de cuve. Le temps
est compté au moment de la question : pour une impression programmée bien plus tard, cochez la
case vous-même.

La case est cochée aussi quand Meepearl ne peut pas le savoir : rien n'a encore été imprimé ni
remué, l'historique des impressions n'est pas gardé (voir :doc:`configuration`), ou l'horloge
est peut-être fausse. Un Raspberry Pi dont l'horloge n'a pas de pile perd l'heure quand le
courant est coupé ; tant qu'il ne l'a pas reprise sur Internet, la case est cochée avant chaque
impression. Seul ``systemd-timesyncd``, celui de Raspberry Pi OS, dit à Meepearl que l'horloge a
été réglée : avec un autre service de temps, la case est toujours cochée.

Ce que vous confirmez avant une impression vaut aussi pour le brassage : le plateau est vide,
et il n'y a rien de dur dans la cuve. Cela n'a pas encore été essayé sur une vraie imprimante :
lancez-le une première fois depuis la page d'accueil, en restant à côté.

.. _help-finish-at:

Finir à une heure choisie
~~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/print-finish-at.fr.webp
   :alt: La question avant une impression, avec Finir à une heure choisie cochée, l'heure, et le bouton Programmer
   :width: 300px

Pour qu'une impression finisse juste à votre lever ou à votre retour, cochez **Finir à une
heure choisie** dans la question posée avant une impression, et donnez l'heure sous **Finie
vers**. La page calcule quand lancer, et le dit : **Lancement vers 11:20, si l'imprimante est
prête.** Appuyez sur **Programmer** : la page affiche **Impression programmée**.

D'ici là, laissez l'imprimante allumée, le plateau vide et la cuve remplie. La page d'accueil
affiche **Impression programmée**, **Lancement vers 11:20, si l'imprimante est prête.**,
**Abandonner** et **Imprimer maintenant**. Une résine qui a reposé des heures se dépose :
cochez **Remuer d'abord la résine**, ou remuez-la le plus tard possible. Une fois la case
cochée, la page dit vers quelle heure la résine est remuée, un peu avant le lancement de
l'impression.

* Le lancement peut être au plus 24 heures plus tard, et une seule impression à la fois peut
  être programmée.
* Si les impressions attendent la bonne température (voir :doc:`home-assistant`), le
  chauffage s'allume jusqu'à une demi-heure avant le lancement s'il fait trop froid, et
  l'impression est lancée quand il fait assez chaud : un peu plus tard que prévu, s'il le
  faut.
* Une pause pour vérifier l'accroche empêcherait de finir à l'heure : la case se décoche quand
  vous choisissez une heure. Vous pouvez la cocher de nouveau ; la page le dit alors.
* Si quelque chose a changé d'ici là, l'impression n'est pas lancée, et la page d'accueil dit
  pourquoi : imprimante éteinte ou occupée, fichier remplacé, Meepearl redémarré. Il n'y a pas
  de second essai.
* C'est proposé seulement depuis le réseau local, et seulement pour un fichier qui dit combien
  de temps dure son impression.

.. _help-how-long:

Combien de temps dure une impression
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

La durée donnée par un trancheur est souvent fausse dans la même proportion, impression après
impression : le trancheur ne sait pas à quelle vitesse cette imprimante bouge vraiment. Une
fois que Meepearl a vu quelques impressions aller jusqu'au bout, il corrige la durée d'après ce
qu'elles ont vraiment pris : trois suffisent, et il se fonde sur les dix dernières. Pour un
fichier déjà imprimé, ce sont ses propres impressions qui comptent, et une seule suffit. La
fenêtre d'un fichier montre alors la durée corrigée, avec celle du trancheur à côté. Les
impressions arrêtées ou mises en pause, et celles de moins de cinq minutes, ne comptent pas. Il
n'y a rien à régler.

Pendant une impression, quelques couches après les premières, la fin est calculée d'après la
cadence de cette impression-là.

.. _help-stop:

Arrêter l'impression
~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/stop-question.fr.webp
   :alt: La question avant d'arrêter une impression, avec les boutons Arrêter l'impression et Continuer l'impression
   :width: 300px

**Arrêter** demande d'abord : **Arrêter cette impression ?**, avec le nom du fichier et
l'avancement. **Continuer l'impression** la laisse se poursuivre. **Arrêter l'impression**
l'arrête, et la page affiche **Impression arrêtée**. Cela ne peut pas être annulé : une
impression arrêtée ne peut que repartir de la première couche.

.. _help-files:

Les fichiers
------------

.. figure:: ../_static/screens/files.fr.webp
   :alt: La page des fichiers : un dossier et quatre fichiers, chacun avec son image, sa durée et sa taille
   :width: 300px

.. figure:: ../_static/screens/files-menu.fr.webp
   :alt: Le menu de la page des fichiers, ouvert : Calibration, Nouveau dossier, Faire de la place et Afficher les fichiers cachés
   :width: 300px

La page a pour titre **Fichiers** ; dans un dossier, le nom du dossier est sous le titre. À
côté du titre se trouvent **Envoyer un fichier** et le menu ``⋯`` (**Autres actions**), qui
contient ce qui sert moins souvent. Dessous, trois boutons choisissent quels fichiers sont
listés ; celui qui sert est en couleur :

* **Tous** : les dossiers et leurs fichiers, comme décrit ci-dessous.
* **Récents** : les fichiers déjà imprimés qui sont encore là, quel que soit
  leur dossier, le dernier imprimé d'abord, avec leur image.
* **Fréquents** : parmi eux, les fichiers imprimés plus d'une fois, le plus souvent imprimé
  d'abord.

Meepearl compte les impressions d'un fichier par son nom et son dossier, et continue de
compter si le fichier est tranché de nouveau sous le même nom. Il se souvient des 500
derniers fichiers imprimés, plus longtemps que l'historique. Aucun fichier n'est compté si
``[sdcp] history_enabled`` vaut ``false``.

Le champ **Chercher un nom** ne garde que les noms qui contiennent ce que vous tapez, sans
tenir compte des majuscules ni des accents, dans le dossier où vous êtes ou parmi les fichiers
déjà imprimés. Si rien ne correspond, la page affiche **Aucun nom ne contient cela ici.**

Sous **Tous**, le menu **Trier par** propose six choix : **Plus récents d'abord** (par défaut),
**Plus anciens d'abord**, **Nom, de A à Z**, **Nom, de Z à A**, **Plus gros d'abord** et **Plus
petits d'abord**. Dans le menu ``⋯``, la case **Afficher les fichiers cachés** est cochée par
défaut : les fichiers dont le nom commence par un point sont listés ; décochez-la pour les
masquer. Si vous les masquez et qu'il n'y a que des fichiers cachés, la page affiche **Il n'y a
ici que des fichiers cachés. Affichez-les pour les voir.** Le navigateur retient ces deux
choix. Les fichiers que macOS laisse pour lui-même (``.DS_Store``, ``._model.ctb``) ne sont
jamais listés.

Les dossiers viennent en premier, puis les fichiers. Un dossier affiche son nom et sa date ;
appuyez dessus pour l'ouvrir, et sur la première ligne, marquée ``..``, pour remonter d'un
niveau. Un fichier affiche une image de ce qu'il imprime (une forme grise s'il n'y en a pas
encore : les images ne sont pas faites pendant une impression), son nom, sa durée d'impression,
sa taille et sa date ; la date est masquée sur un téléphone. **Non imprimable** signale un
fichier que l'imprimante ne peut pas imprimer. Un dossier vide affiche **Ce dossier est vide.**
Pendant le chargement de la liste, la page affiche **Chargement des fichiers…**. Si la liste ne
peut pas être lue, la page affiche **Impossible d'afficher les fichiers**, avec le bouton
**Réessayer**.

**Nouveau dossier**, dans le menu ``⋯``, ouvre une fenêtre avec le champ **Nom du dossier** et
les boutons **Créer** (**Création…** pendant le travail) et **Annuler**. La page affiche
ensuite **Dossier créé**.

Dans un dossier, **Renommer ou déplacer ce dossier**, dans le menu ``⋯``, renomme le dossier ou
le déplace dans un autre, avec tout ce qu'il contient. La fenêtre qui s'ouvre est décrite sous
`Un fichier`_. Sous le dossier où vous êtes, la page dit la place qui reste sur le disque, par
exemple **2 Go libres**.

**Envoyer un fichier** ouvre le sélecteur de fichiers de votre appareil : vous pouvez choisir
plusieurs fichiers. Vous pouvez aussi déposer des fichiers sur la liste ; pendant qu'ils la
survolent, la liste affiche **Déposez des fichiers ici pour les envoyer**. Les fichiers vont
dans le dossier où vous êtes, l'un après l'autre. Une barre en haut de chaque page montre le
fichier en cours d'envoi, avec le bouton **Annuler l'envoi** et une ligne comme **1 autre
fichier en attente**. Quand un fichier est arrivé, la page affiche **benchy.ctb envoyé** ; si
vous avez annulé l'envoi, **Envoi annulé**. **Envoyer un fichier** ne fait rien pendant qu'un
fichier est envoyé. Fermer la page ou la recharger abandonne le fichier en cours d'envoi et
ceux qui attendent. Un navigateur demande en général confirmation avant ; sur un téléphone, il
peut ne pas le faire.

Un fichier qui porte le nom d'un fichier déjà présent le remplace sans demander, et l'ancien
est perdu pour de bon. Un fichier en cours d'impression n'est pas remplacé : la page dit
pourquoi. Si l'imprimante ne répond pas, la page ne peut pas savoir si elle imprime ce fichier,
et demande d'abord (**L'imprimante ne répond pas**) : **Remplacer quand même** continue,
**Annuler** garde le fichier en place. Ne continuez que si l'imprimante est éteinte : si elle
imprime le fichier, l'impression est ratée. Une imprimante à qui Meepearl envoie le fichier
imprime depuis sa propre mémoire : la page ne demande rien.

.. _help-make-room:

Faire de la place
~~~~~~~~~~~~~~~~~

Quand moins d'un dixième du disque est libre, ou moins de 1 Go sur un disque de plus de 10 Go,
la page affiche **Il reste peu de place sur le disque.**, avec le bouton **Faire de la place**.
La même entrée est à tout moment dans le menu ``⋯``, sous **Tous**.

La fenêtre liste les fichiers imprimés jusqu'au bout au moins une fois, celui imprimé il y a le
plus longtemps d'abord, chacun avec sa taille, la date de sa dernière impression et le nombre
de ses impressions. Si la place manque, les plus anciennement imprimés sont déjà cochés,
jusqu'à ce qu'il y en ait assez ; sinon, aucun ne l'est. Cochez et décochez comme vous voulez :
la fenêtre dit ce que cela libère. **Supprimer 3 fichiers** supprime ceux qui sont cochés, sans
autre question. Un fichier supprimé ne peut pas être récupéré ; ses impressions restent dans
l'historique. **Interrompre**, pendant la suppression, garde ceux qui restent.

Meepearl ne supprime jamais un fichier de lui-même. Ne sont pas dans la liste : un fichier
tranché ou envoyé de nouveau depuis qu'il a été imprimé jusqu'au bout, celui que l'imprimante
imprime ou a sélectionné, celui qui attend d'être imprimé, celui qui est encore en cours de
copie, et les liens. Meepearl ne connaît que les impressions qu'il a comptées (voir plus haut) ;
supprimez les autres à la main. Un fichier imprimé avant que cette liste existe y figure une
fois réimprimé.

Si un fichier ne peut pas être supprimé, la fenêtre dit lequel et pourquoi. Si l'imprimante ne
répond pas, la page demande d'abord, une fois pour tous les fichiers qui restent : **Supprimer
quand même** continue, seulement si l'imprimante est éteinte.

.. _help-test-pieces:

Calibration
-----------

.. figure:: ../_static/screens/test-pieces.fr.webp
   :alt: La page Calibration : la tour, avec les boutons Ajouter à mes fichiers et Télécharger le fichier 3D, et comment la trancher pour votre résine
   :width: 300px

**Calibration**, à côté d’**Envoyer un fichier** ou, sur un téléphone, dans le menu ``⋯`` sous
**Tous**, ouvre une page de pièces de test : des objets conçus pour montrer si une résine est
bien exposée. Imprimez-en une avec une résine que vous n'avez jamais utilisée, ou quand des
impressions échouent.

**La tour Meepearl** est livrée avec Meepearl : une pièce d'échecs ajourée, avec des parties
fines et un escalier à l'intérieur. Elle est adaptée de celle que Brad Hill a dessinée pour son
imprimante LittleRP (2014), puis pour le magazine Make: (2015), avec notre nom à la place des
leurs et une perle en haut, et garde la même licence, CC BY-SA.

Pour certaines imprimantes, elle est livrée déjà tranchée, en couches de 0,05 mm, avec des
temps publiés pour une résine standard : les Mars, Mars 2, Mars 2 Pro, Mars 3, Saturn et Saturn
S d'ELEGOO, les Sonic Mighty 4K et Sonic Mini 4K de Phrozen, et la Proxima 6 de Voxelab. Une
fois votre imprimante choisie dans les réglages :

#. Appuyez sur **Ajouter à mes fichiers**. La page dit pour quelle imprimante est le fichier,
   et ses temps.
#. Imprimez-le depuis les fichiers, comme n'importe quel autre. Si votre résine demande
   d'autres temps, ou si la tour sort mal, tranchez plutôt le fichier 3D avec les temps de
   cette résine, comme décrit plus bas.

Le bouton n'apparaît pas pour une imprimante que Meepearl suit seulement, ou qu'il joint d'une
façon qui demande d'autres fichiers (voir :doc:`supported-printers`).

Les auteurs de Meepearl n'ont pas encore imprimé ces fichiers : seuls leurs couches et leurs
réglages ont été vérifiés. Restez près de l'imprimante pour les premières couches. **Déjà
tranchée, par imprimante** les donne tous, à télécharger ; chacun ne convient qu'à son
imprimante. Les autres imprimantes n'en ont pas, car aucun temps publié pour une résine
standard n'a été trouvé pour elles.

**Pour votre propre résine** :

#. Appuyez sur **Télécharger le fichier 3D**.
#. Tranchez-le dans votre trancheur, avec les réglages de votre imprimante et de cette résine.
   Meepearl ne tranche pas, et un fichier tranché pour une autre résine en dit peu sur la
   vôtre.
#. Envoyez le fichier tranché à Meepearl, puis imprimez-le comme n'importe quel autre.

**Pour régler l'exposition** donne d'autres pièces, qui en disent plus, de la plus rapide à la
plus complète, chacune avec ce qu'elle vérifie. Meepearl n'en a pas de copie : chaque nom ouvre
le site de son auteur, qui donne le fichier et explique comment lire le résultat. Une façon de
s'y prendre :

#. Trouvez l'exposition approximative avec une pièce qui se lit à l'œil, comme Validation
   Matrix ou Cones of Calibration.
#. Affinez-la ensuite avec une pièce qui se mesure, comme Boxes of Calibration.
#. Changez un seul réglage à la fois, en gardant la résine à la même température : J3D-Tech
   conseille entre 20 et 26 °C.

.. _help-file:

Un fichier
----------

.. figure:: ../_static/screens/file.fr.webp
   :alt: La fenêtre d'un fichier : son image, ses couches, sa durée, sa hauteur et le bouton Imprimer
   :width: 300px

Appuyez sur un fichier de la liste : une fenêtre s'ouvre avec son nom. Pour un fichier que
l'imprimante peut imprimer, elle montre un aperçu de l'impression et ses chiffres :
**Couches**, **Durée d'impression**, **Hauteur**, l'heure à laquelle elle **Finirait vers** si
vous la lanciez maintenant et, si le fichier dit combien, la **Résine nécessaire**, avec le
**Coût de la résine** si un prix est défini (voir :doc:`configuration`). En bas, le menu ``⋯``,
avec **Renommer ou déplacer** et **Supprimer**, et, pour un fichier imprimable, **Imprimer**.
Ils restent en vue, si longue que soit la fenêtre.

Pour un fichier déjà imprimé, une ligne dit comment ses impressions se sont passées et
quand la dernière a fini, et, si le fichier a été remplacé depuis, **Le fichier a été
modifié depuis : le résultat peut différer.**

**Renommer ou déplacer** ouvre une fenêtre avec le champ **Nom**, le menu **Dossier**
(**Dossier de départ** pour aucun) et les boutons **Enregistrer** et **Annuler**. La fin du
nom, comme ``.ctb``, dit ce qu'est le fichier et ne peut pas être changée. La page affiche
ensuite **Enregistré sous /bustes/dragon.ctb**. L'historique et le compte des impressions
suivent le fichier. Rien n'est jamais remplacé : si le nom est déjà pris à cet endroit, la
fenêtre le dit. Un fichier en cours d'impression garde son nom et sa place jusqu'à la fin, de
même qu'un dossier où cette page envoie un fichier. Si un dossier est déplacé pendant qu'un
autre appareil y envoie un fichier, cet envoi est refusé et doit être refait. Si l'imprimante
ne répond pas, la page demande d'abord (**L'imprimante ne répond pas**), comme pour un fichier
remplacé (voir `Les fichiers`_) : **Enregistrer quand même** continue, à n'utiliser que si
l'imprimante est éteinte. Pour une imprimante à qui Meepearl envoie le fichier, la page ne
demande rien.

**Imprimer** pose la question décrite dans `Avant de lancer une impression`_, puis vous
mène à la page d'accueil.

Si le fichier a été tranché pour une imprimante dont l'écran est différent, la fenêtre affiche
**Ce fichier semble prévu pour une autre imprimante**, avec ce qui diffère, et dans la question
qui suit, le bouton qui lance l'impression devient **Imprimer quand même**. Il n'y a rien à
régler pour cela : Meepearl apprend l'écran de votre imprimante grâce aux impressions qui s'y
sont terminées. Avant la première, il n'avertit pas, sauf si le modèle de l'imprimante est
choisi (voir `Réglages : Imprimante`_) ou si ``[sdcp] resolution`` ou ``xyz_size`` est réglé.
Si vous déplacez Meepearl vers une imprimante dont l'écran est différent, il peut avertir à
tort jusqu'à ce qu'une première impression s'y termine : lancez-la quand même. L'avertissement
apparaît dans cette fenêtre et dans la question posée avant une impression, pas pour une
impression lancée depuis un trancheur ou sur l'écran de l'imprimante.

Si le modèle choisi indique la contenance de sa cuve et que l'impression demande plus
de résine, la fenêtre le dit : il faudra en rajouter en cours de route. L'impression se
lance comme d'habitude.

.. _help-file-check:

Un fichier est aussi vérifié à son arrivée, depuis la page, depuis un trancheur ou par le
:doc:`dossier partagé <network-folder>`. La fenêtre dit s'il est plus haut que ce que
l'imprimante peut imprimer, à condition que la taille de l'imprimante soit connue. Puis, tant
que rien ne s'imprime, Meepearl lit le fichier lui-même : il cherche une partie jamais écrite,
une couche abîmée et une couche vide entre deux autres. Il lit 16 couches en entier, réparties
de la première à la dernière, et chaque couche qui ne prend presque pas de place. Dans un
fichier ``.sl1``, les parties sont vérifiées, mais les couches vides ne sont pas cherchées.
Dans un fichier ``.goo``, chaque couche est lue et vérifiée. Dans un fichier ``.cbddlp``,
``.fdg`` ou ``.photon``, et dans un ``.ctb`` chiffré dont les couches ne peuvent pas être
lues, seules les parties jamais écrites sont cherchées. Tous les dommages ne sont pas
trouvés : un fichier sans avertissement peut tout de même être mauvais. Rien n'est refusé :
c'est vous qui décidez. Ce qui a été trouvé n'est pas gardé quand Meepearl s'arrête : il relit
le fichier quand vous l'ouvrez. Avec Home Assistant, un message peut vous dire qu'un fichier
est à regarder : voir :doc:`home-assistant`.

**Supprimer** demande d'abord : **Supprimer ce fichier ?** Le fichier est supprimé pour de bon.
**Supprimer le fichier** le fait, et la page affiche **benchy.ctb supprimé** ; **Annuler** le
garde. Un fichier en cours d'impression ne peut pas être supprimé. Si l'imprimante ne répond
pas, la page redemande (**L'imprimante ne répond pas**) et **Supprimer quand même** continue :
comme plus haut, seulement si l'imprimante est éteinte.

.. _help-holds:

Vérifier l'accroche d'une impression
------------------------------------

.. figure:: ../_static/screens/home-check.fr.webp
   :alt: La page demande si l'impression tient au plateau, avec les boutons Reprendre et Arrêter
   :width: 300px

Une impression qui se décolle du plateau le fait en général dans ses premiers millimètres, et
l'imprimante continue jusqu'au bout pour rien. Meepearl peut la mettre en pause une seule fois,
au début, pour que vous alliez voir. C'est désactivé par défaut : activez-le pour toutes les
impressions dans les réglages, ou pour une seule dans la question posée avant de la lancer.

* Où : quelques couches après le début des supports, parce qu'une pause peut laisser une marque
  sur la pièce. Meepearl reconnaît les supports à la forme des couches du fichier : un radeau,
  puis beaucoup de petites sections qui gardent leur taille et qui portent quelque chose.
* Quand il ne fait pas de pause : quand il n'est pas sûr. Une pièce posée à plat sur le
  plateau, ou dont de grandes surfaces montent en même temps que les supports, n'a pas de
  pause, et la page d'accueil le dit dans les minutes qui suivent le lancement. Les petites
  parties posées à plat, de 3 mm de large au plus, ne se distinguent pas toujours des
  supports : des picots sur une plaque qu'une partie plus large recouvre ensuite, ou des
  chevilles à côté d'une pièce sur supports. Pour elles, laissez la case décochée.
* Ce que vous faites : la page d'accueil demande **L'impression tient-elle au
  plateau ?** Allez voir. Si les supports tiennent partout, appuyez sur **Reprendre**. S'il en
  manque ou s'ils se sont décollés, appuyez sur **Arrêter**. L'impression
  reste en pause jusqu'à votre décision, et Meepearl ne la remet pas en pause.

Cela concerne les impressions lancées par Meepearl : depuis cette page ou, si le réglage
est activé, depuis un trancheur. Une impression lancée sur l'écran de l'imprimante n'est
pas mise en pause. Les fichiers autres que ``.ctb`` ou ``.goo`` non plus, et rien n'est
mis en pause si Meepearl redémarre entre-temps, si l'imprimante cesse de répondre une
demi-minute ou plus avant la pause, ou si ``[follow] enabled`` vaut ``false``.

.. _help-history:

L'historique
------------

.. figure:: ../_static/screens/history.fr.webp
   :alt: Une ligne de l'historique ouverte : sa durée, ses couches, sa résine et son coût
   :width: 300px

La page a pour titre **Historique des impressions**. Elle liste les impressions finies, la plus
récente d'abord, d'où qu'elles aient été lancées. Il n'y a rien à remplir : Meepearl note
chacune de lui-même. Celle qui est en cours est sur la page d'accueil.

* Chaque impression est une ligne, avec une image de ce qu'elle a imprimé tant que son fichier
  est encore là ; pour une impression arrêtée, l'image est éclairée à peu près jusqu'où elle
  s'est arrêtée. À côté se trouvent le nom de son fichier, **Terminée**, **Arrêtée** ou **Issue
  inconnue** comme sur la page d'accueil, le jour où elle a fini, sa durée et son coût.
* Appuyez sur une ligne pour l'ouvrir : le jour et l'heure de son début, ses couches, et le
  volume, le poids et le coût de la résine utilisée. **Réimprimer** relance le même fichier,
  après la question posée avant chaque impression.
* La résine est une estimation : ce que le trancheur a écrit dans le fichier ou, pour une
  impression arrêtée, cette quantité au prorata des couches atteintes. Elle est notée pendant
  l'impression et reste quand le fichier est supprimé. Si le fichier ne dit rien, ou pour une
  impression plus ancienne que cette page, elle n'est pas affichée.
* La température la plus basse et la plus haute pendant l'impression, si Home Assistant
  a un capteur pour cela (voir :doc:`home-assistant`).
* **Voir la vidéo**, quand un timelapse a été fait de l'impression (voir
  :doc:`cameras`).
* **Le fichier n'est plus là.**, s'il a été supprimé ou renommé depuis.
* **Totaux**, en haut, additionne ce qui est connu des impressions listées, et dit pour combien
  la résine n'est pas connue.
* Les coûts, y compris ceux des anciennes impressions, sont calculés avec le prix défini
  aujourd'hui (voir :doc:`configuration`) : si vous changez le prix, ils changent tous.

Les 50 dernières impressions sont gardées ; les plus anciennes disparaissent d'elles-mêmes, des
totaux aussi. ``[sdcp] history_limit`` change ce nombre. Si ``[sdcp] history_enabled`` vaut
``false``, la page affiche **Aucun historique n'est gardé**.

La page Réglages
----------------

La page a pour titre **Réglages** et a huit onglets : **Entretien**, **Imprimante**,
**Équipements**, **Résines**, **Fichiers**, **Accès**, **Apparence** et **Ordinateur**. Sur un
téléphone ou une tablette, ils sont en rangée sous le titre, et la rangée défile sur le côté ;
sur un ordinateur, en colonne à gauche. Un point sur **Entretien** dit qu'il y a quelque chose
à regarder.

Une modification est enregistrée quand vous appuyez sur son bouton ou cochez sa case, et la
page le dit. Ce que vous avez tapé dans un onglet sans l'enregistrer est encore là quand vous
revenez à cet onglet, tant que vous restez dans les réglages.

.. _help-settings-upkeep:

Réglages : Entretien
~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-upkeep.fr.webp
   :alt: L'onglet Entretien des réglages : une jauge pour le film de la cuve et une pour l'écran
   :width: 300px

.. figure:: ../_static/screens/home-upkeep.fr.webp
   :alt: La page d'accueil quand un rappel d'entretien est arrivé
   :width: 300px

Meepearl compte ici ce qui s'use, sans que vous ayez rien à faire.

- **Film de la cuve** : les couches imprimées, celles des impressions ratées ou arrêtées
  comprises, puisque chacune tire sur le film ; et les heures d'impression.
- **Écran** : combien de temps il a été allumé, ce qui l'use : l'exposition de chaque couche
  imprimée, les premières comprises, et non la durée des impressions.
- **Ventilation et filtre à charbon** : combien de temps la ventilation a tourné, si elle est
  réglée dans Home Assistant ou si c'est celle de l'imprimante (voir :doc:`home-assistant`).
  Quand Home Assistant n'a pas répondu depuis quelques heures, la page dit aussi jusqu'à quand
  va le compte.

Chaque compteur dit depuis quand il compte : l'usage antérieur n'est pas connu. Meepearl part
des impressions de son historique.

Pour avoir un rappel, appuyez sur **Ajouter un rappel**, tapez le compte auquel il doit venir,
puis appuyez sur **Enregistrer**. Choisissez ce nombre d'après ce que dit le fabricant de la
pièce. Comme repère pour le film, Anycubic indique pour les siens `environ dix mille couches en
FEP et trente mille en nFEP et ACF
<https://wiki.anycubic.com/en/resin-3d-printer/common/the-fep-film-is-damaged-or-the-end-of-expected-usage-life>`_.
Une jauge montre alors où en est le compte, et la page dit à combien le rappel viendra. Une
fois le nombre atteint, la page d'accueil le dit, avec **Voir l'entretien**, qui mène ici, et
la fenêtre d'un fichier prévient si le film l'atteindra pendant cette impression. C'est
seulement une invitation à aller regarder : un compte ne dit pas ce qui est usé, et aucune
impression n'est retenue. Laissez le champ vide pour ne pas avoir de rappel. **Modifier le
rappel** rouvre le même champ.

Quand le rappel arrive, ici et sur la page d'accueil, il y a deux boutons. Appuyez sur **Encore
bon** si vous avez regardé et qu'il n'y a rien à changer : le rappel revient un peu plus tard,
après un dixième de plus du nombre choisi. Appuyez sur **Je l'ai changé** une fois la pièce
changée : son compte repart de zéro. **Revenir en arrière** l'annule. **Je l'ai changé** est
aussi là le reste du temps. Le filtre a son bouton une fois qu'un rappel est enregistré pour
lui : avant, Meepearl ne sait pas qu'il y a un filtre.

Un programme peut lire tout cela à ``GET /api/upkeep``, et envoyer un changement à la fois à
``POST /api/upkeep/film``, ``screen`` ou ``filter`` : ``{"changed": true}``,
``{"good": true}``, ``{"undo": true}`` ou ``{"limit": 30000}``, en couches pour le film et en
heures pour les autres, ``null`` pour n'avoir aucun rappel.

.. _help-settings-printer:

Réglages : Imprimante
~~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-printer.fr.webp
   :alt: L'onglet Imprimante des réglages : son nom et son modèle
   :width: 300px

Le champ **Nom affiché pour l'imprimante** (64 caractères au plus) et le bouton **Enregistrer
le nom**. Le nom s'affiche en haut de chaque page. S'il est laissé vide, le nom du fichier de
configuration est utilisé.

En dessous, **Modèle de l'imprimante** : choisissez le vôtre dans la liste, vérifiez ses
caractéristiques et appuyez sur **Utiliser ce modèle**. Les trancheurs affichent alors la bonne
marque, le bon modèle, le bon écran et le bon volume d'impression, et un fichier prévu pour une
autre imprimante est signalé dès la première impression (voir `Un fichier`_). Un modèle choisi
passe avant ce que dit ``[sdcp]`` dans le fichier de configuration ; **Non choisi** y revient.

La liste est rangée par marque, puis par modèle. Si le vôtre n'y est pas, **Ajouter un modèle**
demande sa marque, son nom, les pixels de son écran, son volume d'impression et, si vous la
connaissez, la contenance de sa cuve ; **Ajouter et utiliser** fait les deux. Un champ dont la
valeur ne convient pas le dit, et les autres gardent ce que vous avez tapé. **Importer un
profil** prend la même chose dans un fichier, et montre ce qu'il contient avant de changer quoi
que ce soit. Ce que vous ajoutez porte la mention « (ajouté par vous) », et une mise à jour de
Meepearl n'y touche pas.

**Modifier ce modèle** corrige un modèle, même fourni avec Meepearl : votre version est alors
proposée à sa place. C'est ainsi qu'on donne la contenance de la cuve, pour que la page dise
quand une impression demande plus. Parmi les profils fournis avec Meepearl, seul celui de la
Saturn S la donne : 500 ml, mesurés par un utilisateur sur une Saturn et non publiés par
ELEGOO. **Retirer ce modèle** enlève ce que vous avez ajouté ; un modèle fourni avec Meepearl
redevient alors ce qu'il était. **Exporter ce profil** enregistre celui qui sert, pour le
transmettre. Le format d'un tel fichier est décrit dans :ref:`Profils d'imprimante`.

À la fin, **Liaison avec l'imprimante** : par son câble, ou par le réseau pour une imprimante
qui le permet (voir :ref:`Imprimantes jointes par le réseau`). Donnez l’**Adresse de
l'imprimante**, et le **Mot de passe de l'imprimante** s'il y en a un ; **Enregistrer et
essayer** dit alors aussitôt si l'imprimante répond. Cette partie ne s'affiche que sur le
réseau local.

.. _help-settings-prints:

Réglages : Impressions
~~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Imprimante**. Une première case, **Faire une pause pour vérifier l'accroche au
plateau**, décochée par défaut : voir `Vérifier l'accroche d'une impression`_.

Pour une imprimante reliée par son câble, une seconde case, **Remuer la résine avant
d'imprimer**, avec le nombre de minutes, décochée par défaut elle aussi. Une fois cochée,
**Quand** propose deux choix :

* **Avant chaque impression**, par défaut ;
* **Seulement si la résine a reposé assez longtemps**, avec un nombre d'heures, 12 pour
  commencer.

Voir `Remuer la résine avant une impression`_.

.. _help-settings-home-assistant:

Réglages : Home Assistant
~~~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-equipment.fr.webp
   :alt: L'onglet Équipements des réglages, à la liaison avec Home Assistant
   :width: 300px

Dans l'onglet **Équipements**. Le lien avec Home Assistant, qui vous envoie un message quand
une impression a besoin de vous, a huit champs : **Adresse de Home Assistant**, **Jeton d'accès
de longue durée**, **Notification à utiliser (facultatif)**, **Script à lancer à chaque
événement (facultatif)**, **Capteur de température (facultatif)**, **Chauffage à éteindre après
une impression (facultatif)**, **Ventilation à garder allumée avec l'imprimante (facultatif)**
et **Lumière près de l'imprimante (facultatif)**. Ils sont regroupés en six parties, chacune
sous son titre : la connexion, les messages, la température, le chauffage, la ventilation et la
lumière. Un capteur ajoute une case, **Attendre la bonne température avant de lancer une
impression**. Un chauffage ajoute un champ, **Minuterie qui limite le chauffage**, une case,
**Allumer le chauffage à l'arrivée d'un fichier**, et le temps pendant lequel il attend une
impression. Une ventilation ajoute **Minuterie qui éteint la ventilation** et le temps pendant
lequel elle continue après l'imprimante. Une lumière en couleur ajoute une case, pour lui
donner la couleur de l'impression. Rien n'est enregistré ici, cases comprises, tant que vous
n'avez pas appuyé sur **Enregistrer et essayer** : d'ici là, la page affiche **Modifications
non enregistrées**. Le bouton les enregistre, envoie un message d'essai et dit comment cela
s'est passé. Une fois relié, **Retirer le lien** l'annule, après une question. Depuis Internet,
il n'y a pas de champs. Voir :doc:`home-assistant`.

.. _help-settings-homekit:

Réglages : HomeKit
~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-homekit.fr.webp
   :alt: La partie des réglages qui affiche le code à taper sur l'iPhone
   :width: 300px

Dans l'onglet **Équipements**. Facultatif : montre l'imprimante dans l'application Maison d'un
iPhone ou d'un iPad, qui peut alors vous dire qu'une impression est finie ou que l'imprimante a
besoin de vous. Appuyez sur **Montrer dans Maison**, et tapez sur l'iPhone le code qui
s'affiche. **Retirer de Maison** l'annule, après une question si un téléphone est jumelé. Voir
:doc:`homekit`.

.. _help-settings-apps:

Réglages : Suivi dans une application mobile
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Équipements**. Facultatif : répond à des applications faites pour OctoPrint, comme
OctoApp et OctoPod, qui peuvent alors suivre une impression, la mettre en pause, la reprendre ou
l'arrêter. L'adresse à leur donner s'y affiche, avec les applications qui ont une clé et un bouton
pour retirer chacune. Celle qui demande à entrer s'affiche en haut de la page, quelle que soit la
page ouverte : **Refuser** ou **Autoriser**. Voir :doc:`mobile-apps`.

.. _help-settings-mqtt:

Réglages : MQTT
~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-mqtt.fr.webp
   :alt: La partie des réglages où se remplit la liaison avec un courtier MQTT
   :width: 300px

Dans l'onglet **Équipements**. Facultatif : Meepearl dit à un courtier MQTT ce que fait
l'imprimante, pour openHAB, Node-RED, Matterbridge ou Home Assistant. Appuyez sur **Régler
MQTT**, remplissez l'adresse du courtier, puis appuyez sur **Enregistrer et essayer** : la page
dit si le courtier répond. **Retirer le lien** l'annule. Depuis Internet, il n'y a pas de
champs. Voir :doc:`mqtt`.

.. _help-settings-robots:

Réglages : Robots
~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-robots.fr.webp
   :alt: La partie des réglages qui liste les robots, chacun avec ce qu'il fait et son adresse
   :width: 300px

Dans l'onglet **Équipements**. Facultatif : Meepearl demande à un appareil à vous d'ouvrir le
capot ou de retirer le plateau, et attend que ce soit fait. Appuyez sur **Ajouter un robot**,
dites ce qu'il fait et où il est, puis appuyez sur **Enregistrer** : il a alors un bouton sur
la page d'accueil. Depuis Internet, il n'y a pas de champs. Voir :doc:`robots`.

.. _help-settings-cameras:

Réglages : Caméras
~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-cameras.fr.webp
   :alt: La partie des réglages où une caméra s'ajoute
   :width: 300px

Dans l'onglet **Équipements**. Les caméras dont l'image est sur la page d'accueil, chacune avec
ce qu'elle voit en ce moment et un bouton pour la retirer. Pour en ajouter une, choisissez où
elle est, sur le réseau ou **Sur le connecteur à nappe du Raspberry Pi**, remplissez **Nom de
la caméra** et **Adresse de l'image**, ou **Numéro de la caméra**, puis appuyez sur **Ajouter
cette caméra**. Dessous, **Timelapse des impressions** fait une vidéo de chaque impression :
choisissez la **Caméra du timelapse**, puis appuyez sur **Enregistrer le timelapse**.
**Avertir quand une impression ne grandit plus** fait surveiller les impressions par l'une
d'elles : choisissez la **Caméra qui surveille les impressions**, puis appuyez sur
**Enregistrer la caméra qui surveille** ; dessous, la page dit si l'impression en cours est
comparée à sa première image. Depuis
Internet, rien de cela ne peut être changé. Voir :doc:`cameras`.

.. _help-settings-resins:

Réglages : Résines
~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-resins.fr.webp
   :alt: L'onglet Résines des réglages : la résine dans la cuve, et la liste des résines
   :width: 300px

Facultatif : rien sur les résines n'est montré ailleurs tant qu'aucune n'est ajoutée. Donnez le
**Nom de la résine** et sa **Couleur**, puis appuyez sur **Ajouter**. La première est
considérée comme étant dans la cuve. **Résine dans la cuve** dit laquelle y est ; changez-la
quand vous remplissez la cuve avec une autre, ici ou dans la question posée avant une
impression. Chaque impression garde le nom de la résine qui était dans la cuve quand elle a
fini : il est affiché avec la dernière impression et dans l'historique. Pour donner une autre
couleur à une résine, ajoutez-la de nouveau sous le même nom. **Retirer** l'enlève de la
liste ; les impressions faites avec elle gardent son nom. **Une nouvelle résine ? Imprimez une
pièce de test.** mène à `Calibration`_.

.. _help-settings-files:

Réglages : Fichiers
~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-files.fr.webp
   :alt: L'onglet Fichiers des réglages : les fichiers et les trancheurs
   :width: 300px

Une seule case, **Ne pas demander quand l'imprimante ne répond pas**. Quand elle est cochée, un
fichier est remplacé ou supprimé sans la question décrite sous `Les fichiers`_, même quand
l'imprimante est muette. Un fichier en cours d'impression reste protégé quand l'imprimante
répond.

.. _help-settings-slicers:

Réglages : Trancheurs
~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Fichiers**. Deux cases, **UVtools** et **Lychee et ChiTuBox (SDCP)** : chacune
permet à ces trancheurs d'envoyer des fichiers et des commandes sans mot de passe. Décochez
celles que vous n'utilisez pas ; voir :doc:`la page sur l'impression en réseau
<network-printing>`. Une modification prend effet au prochain redémarrage : un avis en haut
affiche **Ce changement prendra effet au prochain démarrage de Meepearl.** Il s'accompagne du
bouton **Redémarrer Meepearl**, qui redémarre sans demander ; le bouton affiche alors
**Redémarrage…**, la page affiche **Meepearl redémarre. Cette page revient toute seule.** et,
quand il est de nouveau là, **Meepearl est de retour.** Une impression en cours continue ; un
fichier en cours d'envoi est perdu. Si Meepearl ne tourne pas comme un service, la page demande
de le redémarrer de la façon dont il a été lancé.

.. _help-settings-password:

Réglages : Mot de passe
~~~~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-access.fr.webp
   :alt: L'onglet Accès des réglages, au changement du mot de passe
   :width: 300px

Dans l'onglet **Accès**. Trois champs, **Mot de passe actuel**, **Nouveau mot de passe** et
**Répéter le nouveau mot de passe**, et le bouton **Changer le mot de passe**. Une fois changé,
la page affiche **Mot de passe changé. Les autres navigateurs ont été déconnectés.** Ces
navigateurs se reconnectent avec le nouveau. **Se déconnecter** met fin tout de suite à la
session de ce navigateur, sans demander.

.. _help-settings-keys:

Réglages : Clés d'accès
~~~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Accès**. Liste vos clés d'accès, chacune avec son bouton **Supprimer**. Le
bouton **Ajouter une clé d'accès**, avec le champ **Nom de la clé (facultatif)**, n'apparaît
que sur la page ouverte au nom public de Meepearl, en HTTPS ; ailleurs, cette partie indique ce
qui manque : le nom, avec **Copier la commande** pour celle qui le met en place, le certificat,
ou l'endroit où mène le nom. La case **Clés d'accès seules depuis Internet** fait refuser le
mot de passe depuis là ; elle n'apparaît qu'une fois que Meepearl a un nom public. Ajouter une
clé, en supprimer une et changer cette case demandent le mot de passe. Voir
:doc:`password-and-settings`, et :doc:`internet` pour le nom public.

.. _help-settings-code:

Réglages : Code à usage unique
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Accès**. Indique si un code à usage unique est configuré ; depuis Internet, il
est demandé en plus du mot de passe (voir :doc:`internet`). **Configurer le code** vous guide,
avec l'application de votre téléphone. Une fois le code configuré, les boutons sont **Changer
de téléphone** et **Retirer le code**. Chacun demande le mot de passe. Retirer le code ne peut
pas être annulé, et personne ne se connecte alors depuis Internet avec le seul mot de passe.
Depuis Internet, il n'y a pas de boutons : la page affiche **Il se configure et se retire
uniquement depuis le réseau local.**

.. _help-settings-sign-ins:

Réglages : Connexions récentes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Accès**. Un tableau avec **Quand**, **Quoi** et **D'où**, ou **Rien pour
l'instant.** C'est là qu'il faut regarder si vous pensez que quelqu'un d'autre a essayé votre
mot de passe.

.. _help-settings-appearance:

Réglages : Apparence
~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-appearance.fr.webp
   :alt: L'onglet Apparence des réglages : le fond de la page et les couleurs
   :width: 300px

Chaque choix s'applique tout de suite, est signalé par une coche et retenu par le navigateur.

* **Fond de la page** : **Sombre** (par défaut), **Clair**, ou **Comme l'appareil**, qui suit
  le réglage de votre appareil.
* **Couleurs**, pour les boutons, la page où vous êtes, les interrupteurs et les jauges :
  **Nacre** (par défaut), **Turquoise**, **Orange**, **Jaune**, **Rouge**, **Vert**,
  **Arc-en-ciel**, **Ours** (les couleurs du drapeau de la communauté ours) ou **Grande
  lisibilité**. Ce dernier est fait pour les personnes malvoyantes : noir et blanc seulement,
  contours épais, lettres plus grandes, et ce qui est choisi est souligné.
* **Marques** : des couleurs approchantes de celles d’*Elegoo*, *Anycubic*, *Phrozen*,
  *Prusa* et *Formlabs*, sans lien avec ces marques.
* **Pour un fichier sans image**, ce qui est dessiné à sa place, dans les listes et pendant
  qu'il s'imprime : **Tour** (par défaut), ou **Figurine de Meepearl**.
* **Police de caractères** : *Outfit, Atkinson Hyperlegible* (**Des titres ronds, et un texte
  aux lettres qui ne se confondent pas**), *Atkinson Hyperlegible* (**Des lettres dessinées
  pour ne pas se confondre, titres compris**) ou *OpenDyslexic* (**Des lettres lestées, pour
  les lecteurs dyslexiques**).

Tant que vous n'avez pas choisi de couleurs, la page prend celles du modèle de l'imprimante,
s'il en a, plutôt que **Nacre** : orange pour une Elegoo Saturn, rouge pour une Mars, vert pour
une Anycubic Photon, et celles de la marque pour une Phrozen, une Prusa ou une Formlabs. Si
votre appareil demande plus de contraste, la page commence plutôt par **Grande lisibilité**.

**Langue** : *English* ou *Français* ; la première fois, la page utilise la langue de votre
navigateur si c'est l'une des deux. Avant la connexion, la palette en haut à droite offre les
mêmes choix.

.. _help-settings-version:

Réglages : Version de Meepearl
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Ordinateur**. **Chercher une nouvelle version**, puis **Mettre à jour** s'il y
en a une : voir :ref:`Mettre à jour depuis la page`. Cette partie n'est là que si Meepearl peut
être mis à jour depuis sa page.

.. _help-settings-computer:

Réglages : Ordinateur
~~~~~~~~~~~~~~~~~~~~~

.. figure:: ../_static/screens/settings-computer.fr.webp
   :alt: L'onglet Ordinateur des réglages, avec les boutons Redémarrer et Éteindre
   :width: 300px

C'est l'ordinateur qui fait tourner Meepearl (le Raspberry Pi). **Redémarrer** et
**Éteindre** demandent d'abord ; **Annuler** ne fait rien. La page affiche **L'ordinateur
redémarre. Cette page revient toute seule.** ou **L'ordinateur s'éteint.** Un Raspberry Pi
éteint ne peut pas être relancé depuis cette page.

Tant qu'une impression est en cours, ou l'était quand l'imprimante a cessé de répondre, la page
dit qu'elle serait perdue, et ne continue que si vous cochez **J'accepte que l'impression soit
perdue**. Une imprimante jointe par le réseau continue d'imprimer une fois qu'elle a reçu tout
le fichier : rien de plus n'est alors demandé. Aucun des deux boutons ne fonctionne pendant une
mise à jour de Meepearl. Depuis Internet, il n'y a pas de boutons, et la page affiche
**L'ordinateur s'arrête ou redémarre uniquement depuis le réseau local.**, sauf si
``host_commands`` est activé dans le fichier de configuration (voir :doc:`internet`).

.. _help-settings-backup:

Réglages : Sauvegarde des réglages
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Ordinateur**. **Sauvegarder les réglages** sauvegarde dans un fichier ce qui a
été réglé depuis la page, et **Remettre une sauvegarde** le remet en place. Le fichier ne
contient aucun mot de passe, jeton ni clé, sauf ceux écrits dans une adresse, avant un éventuel
``?``. Les deux se font seulement depuis le réseau local. Voir :ref:`Sauvegarder les réglages
et les remettre en place`.

.. _help-settings-diagnostics:

Réglages : Diagnostic
~~~~~~~~~~~~~~~~~~~~~

Dans l'onglet **Ordinateur**. Ce que Meepearl sait de l'imprimante et de l'ordinateur qui le
fait tourner, pour voir pourquoi l'imprimante ne répond pas ou refuse un fichier : la version
de Meepearl ; le modèle, le système et l'alimentation de l'ordinateur (**Sous-tension :
utilisez une alimentation prévue pour le Raspberry Pi.** ou **Pas de sous-tension en ce
moment** : c'est la valeur de l'instant ; une baisse pendant une
impression est dite sur la page d'accueil) ; le port
série et s'il s'est ouvert ; ce que l'imprimante a été vue faire en dernier et son
micrologiciel ; la place libre sur le disque des fichiers et dans le dossier où attendent les
envois. Elle se termine par deux tableaux, **Derniers échanges avec l'imprimante** et
**Derniers problèmes notés par Meepearl**, ou **Aucun depuis le démarrage de Meepearl.** Une
commande envoyée sans attendre de réponse, comme le redémarrage de l'imprimante, s'affiche
**(envoyée ; pas de réponse attendue)**.

Tout cela est lu à l'ouverture de l'onglet, et de nouveau quand vous appuyez sur **Relire** ;
la page dit quand. Pour cela, Meepearl n'interroge l'imprimante que si elle a été vue prête il
y a moins de 10 secondes, et jamais tant qu'il sait qu'une impression est en cours. Si le
micrologiciel manque, **Non demandé : l'imprimante n'a pas été vue ces derniers instants.
Ouvrez la page d'accueil, puis revenez aussitôt sur cette page.** dit comment l'obtenir ;
**Inconnu** veut dire qu'il n'y a rien à faire : une impression est en cours, l'imprimante est
éteinte, ou elle ne l'a pas donné. **Télécharger le rapport** enregistre la même chose dans un
fichier texte, en anglais, à joindre à une demande d'aide ; voir :ref:`Demander de l'aide`. La
page d'accueil y renvoie (**Voir le diagnostic**) quand l'imprimante ne répond pas. Depuis
Internet, cette partie n'est pas disponible ; voir :doc:`internet`.

Page suivante : :doc:`password-and-settings`.
