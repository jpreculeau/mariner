La première visite et la première impression
============================================

À la fin de cette page, vous aurez ouvert la page de Meepearl, vous serez connecté,
vous aurez vu que l'imprimante répond, vous aurez envoyé un fichier et lancé une
impression : vous l'aurez lancée, suivie, mise en pause et arrêtée. Les commandes
des pages précédentes ne servent pas ici : vous travaillez dans un navigateur.

Ouvrir la page
--------------

Depuis un ordinateur ou un téléphone sur le même réseau que le Raspberry Pi,
ouvrez un navigateur et tapez l'adresse que vous a donnée le script :

.. code-block:: text

   https://<name>.local:5443/

``<name>`` est le nom d'hôte du Raspberry Pi, celui que vous lui avez donné dans
Raspberry Pi Imager. Si ce nom ne mène nulle part, mettez à sa
place son adresse numérique, comme ``https://192.168.1.20:5443/``. La même
adresse en ``http`` et avec le port 5000 renvoie le navigateur vers celle-ci.

La première fois, le navigateur avertit que la connexion n'est pas privée, ou que
le certificat n'est pas approuvé. C'est normal : Meepearl fabrique son propre
certificat, et la connexion est chiffrée malgré tout. La page :doc:`HTTPS <https>` explique comment continuer, à la section
:ref:`L'avertissement du navigateur`, et comment faire pour que le navigateur
cesse d'avertir.

Si le navigateur affirme qu'il ne peut pas du tout joindre la page, allez à `Si
quelque chose ne se passe pas comme prévu`_ à la fin de cette page.

Se connecter
------------

.. figure:: ../_static/screens/sign-in.fr.webp
   :alt: La page qui demande le mot de passe
   :width: 300px

La page affiche **Connexion à Meepearl**. Dans le champ **Mot de passe**, tapez le
mot de passe choisi dans le terminal, puis appuyez sur **Se connecter**. Un mot
de passe qui n'est pas le bon reçoit pour réponse **Ce n'est pas le mot de passe.**,
et vous pouvez le taper de nouveau.

Si la page affiche **Choisir un mot de passe** à la place, aucun mot de passe n'a
encore été choisi : c'est la personne qui ouvre la page en premier qui le choisit.
Choisissez-le depuis le terminal avant tout le monde, avec ``sudo mariner
set-password`` : voir :doc:`password-and-settings`.

.. _help-printer-answers:

Vérifier que l'imprimante répond
--------------------------------

.. figure:: ../_static/screens/home-ready.fr.webp
   :alt: La page d'accueil au repos : Prête à imprimer, le bouton Choisir un fichier, et les interrupteurs des équipements
   :width: 300px

Une fois connecté, vous êtes sur la page **Accueil**. Le menu, en bas de l'écran sur un
téléphone et en haut sur un ordinateur, propose **Accueil**, **Fichiers**, **Historique** et
**Réglages**. En haut à droite de la page, un mot indique ce que fait l'imprimante :

* **Prête** : l'imprimante répond et ne fait rien. La page affiche **Prête à
  imprimer** et propose un bouton, **Choisir un fichier**. C'est ce que vous voulez
  voir.
* **Hors ligne** : l'imprimante ne répond pas. La page affiche **L'imprimante ne
  répond pas** : vérifiez que l'imprimante est allumée et que le câble de la
  liaison série, entre elle et le Raspberry Pi, est branché. Si cela dure, voir
  :doc:`troubleshooting`.
* **En cours** et **En pause** désignent une impression en cours.

La première fois, la page demande aussi **Quelle est votre imprimante ?** Choisissez le
modèle et appuyez sur **Utiliser ce modèle** : Meepearl peut alors vous signaler un fichier
qui semble prévu pour une autre imprimante. S'il n'est pas dans la liste, ajoutez-le, ou
appuyez sur **Plus tard** : vous pourrez le choisir à tout moment dans les réglages.

Si la page affiche **Meepearl est injoignable**, le Raspberry Pi n'est pas allumé ou
n'est pas sur le réseau. La page réessaie toute seule, à quelques secondes d'intervalle.

Chaque écran de la page, bouton par bouton, est décrit dans :doc:`la visite des
écrans <screens>`. Ce guide est aussi dans Meepearl : le point d'interrogation en haut de la
page l'ouvre là où vous êtes.

Envoyer un fichier
------------------

Appuyez sur **Fichiers** dans la navigation. La page liste les fichiers que Meepearl
garde, et affiche **Ce dossier est vide.** lorsqu'il n'y en a aucun. Pour envoyer un
fichier, appuyez sur **Envoyer un fichier** et choisissez le fichier sur votre
ordinateur, ou déposez un ou plusieurs fichiers sur la liste (**Déposez des
fichiers ici pour les envoyer**). La page montre l'avancement de l'envoi.

Meepearl accepte quatre sortes de fichiers : ``.ctb``, ``.cbddlp``, ``.fdg`` et
``.photon``. Une imprimante ne lit pourtant qu'une seule de ces sortes. Dans votre
trancheur (le logiciel, comme ChiTuBox ou Lychee Slicer, qui découpe le modèle en
couches), choisissez le modèle de votre imprimante : le trancheur produit alors la
sorte de fichier que cette imprimante lit. Tranchez votre modèle, puis envoyez le
fichier obtenu. Pour toute autre sorte, la page dit que ce n'est pas un fichier que
l'imprimante peut imprimer. Certaines imprimantes jointes par le réseau
en prennent d'autres : voir :doc:`supported-printers`.

Une fois envoyé, le fichier figure dans la liste, avec sa durée d'impression, sa
taille et, sauf sur un téléphone, sa date. Un fichier que l'imprimante ne peut pas imprimer porte la mention
**Non imprimable**.

Lancer une impression
---------------------

.. figure:: ../_static/screens/print-question.fr.webp
   :alt: La question avant une impression : la résine demandée, la température, l'heure de fin, la résine dans la cuve, et les boutons Oui, imprimer et Pas encore
   :width: 300px

Préparez l'imprimante comme le dit son manuel (la résine et le plateau compris).
Appuyez sur le fichier dans la liste. Une fenêtre s'ouvre avec le nom du fichier,
un aperçu de l'impression et ses chiffres : **Couches**, **Durée d'impression**,
**Hauteur**, l'heure à laquelle elle **Finirait vers** si vous la lanciez maintenant
et, si le fichier l'indique, la **Résine nécessaire**. Appuyez sur **Imprimer** : la page demande
si le plateau est vide, la cuve remplie et le capot fermé. Appuyez sur **Oui, imprimer**. La
page affiche **Impression lancée** et vous ramène à la page d'accueil.

Suivre l'impression
-------------------

.. figure:: ../_static/screens/home-printing.fr.webp
   :alt: La page d'accueil pendant une impression : 41 %, l'heure de fin, le temps restant, et les boutons Pause et Arrêter
   :width: 300px

La page d'accueil affiche l'état **En cours**, l'avancement au-dessus d'une barre de
progression, vers quelle heure elle finit, le temps qui reste et le nom du fichier imprimé.
**Détails** s'ouvre sur le reste, comme la couche où elle en est. Elle se met à
jour toute seule toutes les 5 secondes, sur un téléphone comme sur un ordinateur.

Mettre en pause et reprendre
----------------------------

Appuyez sur **Pause**. La page affiche **Impression en pause** et l'état
devient **En pause**. Le bouton affiche alors **Reprendre** : appuyez dessus pour
continuer, et la page affiche **Impression reprise**.

Arrêter une impression
----------------------

Appuyez sur **Arrêter**. La page demande **Arrêter cette impression ?**
et indique où en est l'impression : une impression arrêtée ne peut pas être reprise,
elle doit être relancée depuis la première couche. **Continuer l'impression** la laisse
se poursuivre. **Arrêter l'impression** l'arrête, et la page affiche **Impression
arrêtée**.

Si quelque chose ne se passe pas comme prévu
--------------------------------------------

* La page dit en quelques mots ce qui a mal tourné, à côté de ce que vous faisiez.
  :doc:`errors` liste ces messages, avec ce qu'il faut faire pour chacun.
* Pour une imprimante qui ne répond pas, un disque USB que l'imprimante ne voit pas,
  ou une impression qui s'arrête, voir :doc:`troubleshooting`.
* Si la page ne s'ouvre pas, vérifiez que Meepearl fonctionne. Dans la session
  ``ssh`` :

  .. code-block:: console

     $ systemctl status mariner3d

  Le texte affiche ``active (running)`` lorsque Meepearl fonctionne. S'il affiche
  ``inactive`` ou ``failed``, le journal dit pourquoi : ``journalctl -u mariner3d
  -e`` en montre les dernières lignes ; appuyez sur ``q`` pour en sortir. Un
  navigateur qui n'arrive pas à joindre la page alors que Meepearl fonctionne relève
  du cas de :doc:`HTTPS <https>`, à la section :ref:`Le port HTTPS doit être
  joignable`.
* Le mot de passe est perdu : :doc:`la page du mot de passe et des réglages <password-and-settings>` explique comment en
  choisir un autre.

Page suivante : :doc:`how-to`.
