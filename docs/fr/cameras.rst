Caméras
=======

Meepearl peut montrer une image de l'imprimante sur sa page d'accueil, depuis une ou
plusieurs caméras, pour que vous voyiez où en est une impression sans vous déplacer. Les
caméras sont facultatives : tant que vous n'en ajoutez pas, Meepearl ne prend aucune image
et n'interroge aucun appareil.

.. contents:: Sur cette page
   :local:
   :depth: 2

Ce que vous voyez
-----------------

Chaque caméra a son image sur la page d'accueil, avec son nom et l'heure de la prise.
L'image est renouvelée toutes les 10 à 20 secondes tant que quelqu'un a la page ouverte ; une
demi-minute après le dernier regard, Meepearl cesse d'en prendre et oublie celles qu'il a.
Seule la dernière de chaque caméra est gardée : aucune n'est enregistrée, sauf si vous
demandez `Un timelapse de chaque impression`_, et aucune n'est envoyée ailleurs qu'à la
page.

C'est une image de temps en temps, pas une vidéo. La prendre ne retarde jamais
l'impression, ni la page : c'est fait à part, une caméra après l'autre, avec la priorité
la plus basse.

Quand une caméra ne donne pas d'image, la raison s'affiche à sa place, et Meepearl
réessaie au tour suivant.

Quand l'imprimante cesse de répondre pendant une impression, la page d'accueil dit
aussi ce que montrent les images, quelques minutes après son ouverture :

* **La caméra voit quelque chose bouger**, et quand pour la dernière fois :
  l'impression semble continuer.
* **La caméra ne voit rien bouger depuis** une certaine heure : c'est peut-être
  une longue couche, comme le sont les premières. Au bout d'un quart d'heure, si l'image
  montre le plateau, l'impression est sans doute arrêtée.
* **La caméra ne permet pas de dire si quelque chose bouge encore** : il fait trop
  sombre, la lumière change trop, ou les images sont trop peu nombreuses ou toujours
  les mêmes.

Ce n'est qu'un indice, tiré de ce qui change d'une image à l'autre : allez quand même voir
l'imprimante. Meepearl ne lance, ne met en pause ni n'arrête rien à cause de lui. Si la caméra
incruste l'heure dans ses images, désactivez cette option dans ses réglages : de grands
chiffres peuvent passer pour un mouvement. Les images sont comparées dans votre navigateur,
tant que la page est ouverte. Cela n'a pas encore été essayé sur une vraie impression.

Dirigez la caméra vers l'imprimante seule. Dans l'Union européenne, une caméra qui montre
aussi d'autres personnes que celles de votre foyer, dans un atelier partagé ou dans la
rue, relève des règles sur les données personnelles : dites-leur qu'elle est là, et ne
gardez pas d'images d'elles.

Une caméra sur le connecteur à nappe
------------------------------------

C'est un module caméra branché sur le connecteur caméra du Raspberry Pi. Un Raspberry Pi
Zero a un connecteur plus petit, à 22 contacts : il lui faut le câble vendu pour lui, pas
celui qui accompagne la plupart des modules.

#. Éteignez le Raspberry Pi et débranchez son alimentation, puis branchez la nappe aux deux
   bouts et rallumez-le.
#. Installez l'outil caméra de Raspberry Pi OS, s'il n'y est pas :

   .. code-block:: console

      $ sudo apt install rpicam-apps-lite

#. Vérifiez que la caméra est vue :

   .. code-block:: console

      $ rpicam-still --list-cameras

#. Dans **Réglages**, **Équipements**, **Caméras**, choisissez **Sur le connecteur à nappe du Raspberry
   Pi**, donnez un nom à la caméra, et ajoutez-la. Le numéro est 0, sauf si plusieurs
   caméras sont branchées : c'est celui que montre la commande ci-dessus. Si elle est montée
   à l'envers, cochez **La caméra est à l'envers** : son image est alors remise à l'endroit.

Le paquet permet au compte de Meepearl d'utiliser la caméra. Sur une installation faite à la
main, ajoutez ce compte au groupe ``video`` et redémarrez Meepearl.

Une caméra sur le réseau
------------------------

Tout appareil ou programme qui sert une seule image JPEG à une adresse convient : beaucoup
de caméras réseau, et des programmes tels que motion ou mjpg-streamer. Dans **Réglages**,
**Équipements**, **Caméras**, choisissez le réseau, puis donnez à la caméra un nom et cette
adresse, par exemple ``http://camera.local/picture.jpg``. Ouvrez d'abord l'adresse dans un
navigateur : elle doit montrer une seule image fixe, pas une page ni une vidéo.

- L'image doit faire 4 Mo au plus, et arriver en moins de 15 secondes.
- Une adresse hors de votre réseau local doit commencer par ``https://``.
- Les redirections ne sont pas suivies : donnez l'adresse finale.
- Un nom et un mot de passe avant l'hôte (``http://name:password@...``) ne sont pas
  acceptés. Un mot de passe après ``?`` l'est : Meepearl le garde alors pour son seul
  compte, ne le montre plus et ne l'écrit pas dans son journal.

Un timelapse de chaque impression
---------------------------------

L'une des caméras peut prendre les images d'un timelapse : une courte vidéo où l'on voit
l'impression grandir. Il est coupé tant que vous ne choisissez pas la caméra. Dans
**Réglages**, **Équipements**, **Caméras**, sous **Timelapse des impressions**, choisissez la **Caméra du
timelapse** et la **Durée de la vidéo, en secondes** (15 par défaut), puis enregistrez. Les
vidéos sont faites par un programme à installer une fois :

.. code-block:: console

   $ sudo apt install ffmpeg

Ensuite, il n'y a rien à faire. Pendant chaque impression, une image est prise toutes les
quelques couches, autant qu'en demande la durée choisie, plateau en haut de sa course, pour
que la pièce soit visible et reste au même endroit. L'impression n'est ni mise en pause ni
ralentie. Si l'imprimante ne dit pas à quelle hauteur est son plateau, les images sont
prises quand même, où que soit le plateau. Si Meepearl ne peut pas lire le fichier d'une
impression, une image est prise toutes les 30 secondes, quelle que soit la durée choisie.

Une fois l'impression finie, et si aucune autre n'est en cours, la vidéo est faite. Cela
prend quelques minutes sur un petit Raspberry Pi. La vidéo est vérifiée, puis les images
sont supprimées. **Voir la vidéo** la montre, dans l'historique et sur la page d'accueil
avec la dernière impression, et **Garder la vidéo** l'enregistre sur votre appareil. Une
impression arrêtée a sa vidéo aussi, si elle compte au moins dix images.

- **Place.** Les images d'une impression prennent environ 100 Mo sur le disque pour une
  vidéo de 15 secondes, et quatre fois plus pour une de 60, jusqu'à ce qu'elle soit
  faite. Une vidéo prend au plus 1 Mo par seconde, et ``ffmpeg`` lui-même environ
  400 Mo. S'il reste moins de 500 Mo, plus aucune image n'est prise, et la vidéo est
  faite avec celles qu'il y a.
- **Combien de temps les vidéos sont gardées.** Tant que leur impression est dans
  l'historique : les 50 dernières, sauf si ``[sdcp] history_limit`` dit autre chose (voir
  :doc:`configuration`). Gardez ailleurs celles auxquelles vous tenez.
- **Vitesse.** Le plateau ne reste en haut qu'un instant : une caméra qui donne son
  image en moins d'une seconde montre la pièce à la même hauteur à chaque fois.
- **Lumière.** La caméra doit voir à travers le capot, ou être dessous, et il faut une
  lumière qui ne durcit pas la résine.
- Meepearl doit suivre les impressions, ce qu'il fait sauf si ``[follow] enabled`` ou
  ``[sdcp] history_enabled`` vaut ``false``.

Qui peut les voir et les changer
--------------------------------

Toute personne connectée voit les images et les vidéos, depuis Internet aussi si vous y
avez ouvert Meepearl. Pensez à ce que la caméra voit d'autre.

Seule une personne connectée, sur le réseau local, peut ajouter ou retirer une caméra et
régler le timelapse, car Meepearl interroge ensuite les adresses qu'on lui a données.
Quatre caméras au plus. Pour en changer une, retirez-la et ajoutez-la de nouveau.

.. _help-no-picture:

Quand il n'y a pas d'image
--------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Ce que dit la page
     - Ce qu'il faut faire
   * - Le Raspberry Pi ne voit aucune caméra.
     - Vérifiez les deux bouts de la nappe, le Raspberry Pi éteint et débranché, et le sens
       des contacts. ``rpicam-still --list-cameras`` doit montrer la caméra.
   * - L'outil de la caméra manque.
     - Installez ``rpicam-apps-lite``, comme ci-dessus.
   * - La caméra est injoignable.
     - Vérifiez qu'elle est allumée, et ouvrez son adresse dans un navigateur sur le même
       réseau.
   * - Ce qui vient de cette adresse n'est pas une image JPEG.
     - L'adresse est celle d'une page ou d'une vidéo. Cherchez dans la notice de la caméra
       l'adresse d'une image fixe, souvent appelée *snapshot*.
   * - La caméra demande un mot de passe.
     - Donnez une adresse qui n'en demande pas, ou qui le contient après ``?`` si la caméra
       l'accepte là.
   * - La caméra n'a pas fini de répondre à temps.
     - Elle est peut-être occupée ou loin du Wi-Fi : Meepearl réessaie tout seul. Si cela
       dure, choisissez une image plus petite dans les réglages de la caméra.
   * - La caméra a donné une erreur.
     - Vérifiez l'adresse. Pour une caméra sur la nappe, vérifiez qu'aucun autre programme
       ne l'utilise.
