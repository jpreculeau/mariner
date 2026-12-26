Caméras
=======

Mariner peut montrer une image de l'imprimante sur son tableau de bord, depuis une ou
plusieurs caméras, pour que vous voyiez où en est une impression sans vous déplacer. Les
caméras sont facultatives : tant que vous n'en ajoutez pas, rien n'est pris et rien n'est
demandé à aucun appareil.

.. contents:: Sur cette page
   :local:
   :depth: 2

Ce que vous voyez
-----------------

Chaque caméra a son image sur le tableau de bord, avec son nom et l'heure de la prise.
L'image est renouvelée toutes les 20 secondes tant que quelqu'un a la page ouverte ; une
demi-minute après le dernier regard, Mariner cesse d'en prendre et oublie celles qu'il a.
Seule la dernière de chaque caméra est gardée : aucune n'est enregistrée, et aucune n'est
envoyée ailleurs qu'à la page.

C'est une image de temps en temps, pas une vidéo. La prendre ne retarde jamais
l'impression, ni la page : c'est fait à part, une caméra après l'autre, en passant après
tout le reste sur l'ordinateur.

Une caméra qui ne donne pas d'image dit pourquoi à la place, et elle est essayée de
nouveau au tour suivant.

Une caméra sur le connecteur à nappe
------------------------------------

C'est un module caméra branché sur le connecteur caméra du Raspberry Pi. Un Raspberry Pi
Zero a un petit connecteur de 22 contacts : il lui faut un câble vendu pour lui, pas celui
qui accompagne la plupart des modules.

#. Éteignez l'ordinateur et débranchez son alimentation, puis branchez la nappe aux deux
   bouts. Rallumez-le.
#. Installez l'outil caméra de Raspberry Pi OS, s'il n'y est pas :

   .. code-block:: console

      $ sudo apt install rpicam-apps-lite

#. Vérifiez que la caméra est vue :

   .. code-block:: console

      $ rpicam-still --list-cameras

#. Dans **Réglages**, **Caméras**, choisissez **Sur le connecteur à nappe du Raspberry
   Pi**, donnez un nom à la caméra, et ajoutez-la. Le numéro est 0, sauf si plusieurs
   caméras sont branchées : c'est celui que montre la commande ci-dessus.

Le paquet permet au compte de Mariner d'utiliser la caméra. Sur une installation faite à la
main, ajoutez ce compte au groupe ``video`` et redémarrez Mariner.

Une caméra sur le réseau
------------------------

C'est tout appareil ou programme qui donne une image seule, en JPEG, à une adresse :
beaucoup de caméras réseau le font, comme des programmes tels que motion ou mjpg-streamer.
Dans **Réglages**, **Caméras**, choisissez le réseau, donnez à la caméra un nom et cette
adresse, par exemple ``http://camera.local/picture.jpg``. Ouvrez d'abord l'adresse dans un
navigateur : elle doit montrer une seule image fixe, pas une page ni une vidéo.

- L'image fait 4 Mo au plus, et arrive en moins de 15 secondes.
- Une adresse hors de votre réseau local doit commencer par ``https://``.
- Une adresse qui renvoie vers une autre n'est pas suivie : donnez la dernière.
- Un nom et un mot de passe avant l'hôte (``http://name:password@...``) ne sont pas
  acceptés. Un mot de passe après ``?`` l'est : Mariner le garde alors pour son seul
  compte, ne le montre plus et ne l'écrit pas dans son journal.

Qui peut les voir et les changer
--------------------------------

Les images sont montrées à toute personne connectée, depuis Internet aussi si vous y avez
ouvert Mariner. Pensez à ce que la caméra voit d'autre.

Les caméras s'ajoutent et se retirent depuis le réseau local seulement, une fois connecté,
car Mariner interroge ensuite les adresses qu'on lui a données. Il y en a quatre au plus.
Pour en changer une, retirez-la et ajoutez-la de nouveau.

Quand il n'y a pas d'image
--------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Ce que dit la page
     - Ce qu'il faut faire
   * - Le Raspberry Pi ne voit aucune caméra.
     - Vérifiez les deux bouts de la nappe, l'ordinateur éteint et débranché, et le sens des
       contacts. ``rpicam-still --list-cameras`` doit montrer la caméra.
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
     - Elle est peut-être occupée ou loin du Wi-Fi : elle est essayée de nouveau toute
       seule. Si cela dure, choisissez une image plus petite dans la caméra.
   * - La caméra a donné une erreur.
     - Vérifiez l'adresse. Pour une caméra sur la nappe, vérifiez qu'aucun autre programme
       ne l'utilise.
