Lancer le script d'installation
===============================

À la fin de cette page, le Raspberry Pi montrera à l'imprimante un disque USB,
se servira de son port série pour parler à l'imprimante, et Meepearl tournera avec
le mot de passe que vous avez choisi. Le paquet contient un script,
``mariner3d-setup-pi``, qui fait tout cela ; la fin de cette page donne les
mêmes étapes à la main.

Avant de le lancer
------------------

* Le paquet est installé (voir :doc:`install`). Le script vient avec lui : si le
  terminal répond ``command not found`` (commande introuvable), le paquet n'est pas
  installé.
* Le Raspberry Pi, ou l'autre ordinateur monocarte, tourne sous Raspberry Pi OS
  ou Armbian. Sur tout autre système, le script s'arrête à sa première partie, le
  disque et le port série, et indique que la plateforme n'est pas prise en charge ;
  ``--force`` le fait poursuivre comme pour un Raspberry Pi, à vos risques et périls,
  et il s'arrête encore s'il n'y a pas de ``config.txt`` dans le dossier de démarrage.
  Sur un ordinateur ordinaire, ou avec le ``.rpm``, créez le dossier des fichiers,
  ``sudo install -d -o mariner -g mariner /mnt/usb_share``, puis tapez ``sudo
  mariner3d-setup-pi --only password`` : le script demande le mot de passe et démarre
  Meepearl.
* Vous avez un mot de passe en tête : au moins 14 caractères, qui ne s'affichent
  pas pendant que vous les tapez. Le script le demande. Quelques mots font un bon
  mot de passe.
* Vous êtes dans un terminal. Le mot de passe se tape dans un terminal, et une
  session ``ssh`` en est un. Si vous donnez une commande à ``ssh`` au lieu
  d'ouvrir une session, utilisez ``ssh -t``, qui demande un terminal :

  .. code-block:: console

     $ ssh -t <account>@<name>.local sudo mariner3d-setup-pi

  Remplacez <account> par le nom du compte et <name> par le nom d'hôte.

  Sans terminal, le script s'arrête avant de rien modifier, et le dit.

Mise en place automatique
-------------------------

Dans la session ``ssh``, tapez :

.. code-block:: console

   $ sudo mariner3d-setup-pi

``sudo`` demande le mot de passe de votre compte. Le script fait ensuite, dans
cet ordre :

#. **Le disque et le port série.** Il ajoute aux fichiers de démarrage les lignes
   qui activent le gadget USB (le mode où le Raspberry Pi se présente à
   l'imprimante comme un disque USB) et le port série, crée le fichier ``/piusb.bin``
   (2048 Mo, le disque que voit l'imprimante) et le dossier ``/mnt/usb_share``,
   active le service ``mariner-usb-gadget.service`` (une « unité » systemd : un
   programme que le système lance au démarrage), et empêche le Raspberry Pi
   d'utiliser son port série comme console. Il choisit les bons fichiers pour un
   Raspberry Pi ou pour Armbian, et le bon dossier de démarrage (``/boot/firmware``
   ou ``/boot``) ; sur un Raspberry Pi 3A+, il utilise le mode périphérique.
#. **Le mot de passe.** Il demande le mot de passe de Meepearl, deux fois : au moins
   14 caractères, non affichés pendant la frappe.
#. **Le démarrage.** Il démarre Meepearl, et l'active à chaque démarrage du
   Raspberry Pi. Il donne ensuite l'adresse à ouvrir.

Il écrit une ligne pour chaque chose qu'il fait. Voici des exemples des premières
lignes ; d'autres lignes du même genre suivent, une par modification :

.. code-block:: console

   [mariner-setup] platform: Raspberry Pi (<model of the board>)
   [mariner-setup] boot partition: <folder of the boot files>
   [mariner-setup] backed up <file> -> <file>.mariner.bak
   [mariner-setup] added to <file>: <line added>
   [mariner-setup] creating /piusb.bin (<size> MB)

La fabrication du disque prend un moment : ``dd`` affiche un compteur de ce qu'il
a déjà écrit. Ne l'interrompez pas. Au premier lancement, le script peut aussi
afficher ``couldn't start mariner-usb-gadget.service now``, comme dans la ligne
ci-dessous. C'est normal : les fichiers de démarrage ne sont lus qu'au démarrage
du Raspberry Pi, et le redémarrage demandé à la fin de cette page met ce service en route :

.. code-block:: console

   [mariner-setup] couldn't start mariner-usb-gadget.service now — a reboot will apply it (see: journalctl -u mariner-usb-gadget.service)

Puis le mot de passe :

.. code-block:: console

   [mariner-setup] Choose Meepearl's password: at least 14 characters, typed twice, not shown.
   New password for Meepearl:
   Again:

Le mot de passe est tapé auprès de Meepearl lui-même : il ne passe pas par le
script. Meepearl indique ensuite que le mot de passe est défini, et que chaque
navigateur qui était connecté doit se reconnecter :

.. code-block:: console

   The password was set (in <folder>).
   Every browser that was signed in has to sign in again.

D'autres lignes, venues des programmes lancés par le script, peuvent apparaître
avant la fin. Le script se termine par ces deux lignes :

.. code-block:: console

   Meepearl is running: open <address> from a computer or phone on this network (the browser warns once about the certificate) and sign in with the password you chose.
   Reboot to apply the boot-time changes: sudo reboot

La première tient sur une seule ligne : elle rappelle l'avertissement du navigateur,
et le mot de passe avec lequel se connecter. ``<address>`` est l'adresse de la page :
``https://<name>.local:5443/``, avec le nom d'hôte du Raspberry Pi, celui que vous avez donné
dans Raspberry Pi Imager. Le script prend le port dans les réglages de Meepearl :
il affiche donc celui que vous avez réglé. La même adresse en ``http``, avec le
port 5000 (``http://<name>.local:5000/``), renvoie le navigateur vers elle. La
page suivante l'ouvre.

Redémarrer
~~~~~~~~~~

Les fichiers de démarrage ont changé, et le Raspberry Pi ne les lit qu'au
démarrage. Redémarrez-le :

.. code-block:: console

   $ sudo reboot

La session ``ssh`` se ferme. Attendez une minute ou deux, puis ouvrez une nouvelle
session avec la même commande ``ssh`` qu'avant. Une fois le Raspberry Pi revenu,
l'imprimante voit le disque, et Meepearl tourne.

Une simulation
~~~~~~~~~~~~~~

Pour voir ce que le script ferait avant de le faire, ajoutez ``--dry-run`` :

.. code-block:: console

   $ sudo mariner3d-setup-pi --dry-run

Rien n'est demandé et rien n'est modifié : chaque modification est affichée
comme elle serait faite, dans une ligne qui commence par ``[dry-run]``, par
exemple :

.. code-block:: console

   [dry-run] append to <file>: <line>

La dernière ligne dit ``Dry run: nothing was changed.``

Les options utiles
~~~~~~~~~~~~~~~~~~

Les trois exemples ci-dessous, dans l'ordre : un disque de 4 Go au lieu de 2 Go ;
le disque et le port série seulement ; le mot de passe et le démarrage seulement.

.. code-block:: console

   $ sudo mariner3d-setup-pi --size 4096   # a 4 GB drive instead of 2 GB
   $ sudo mariner3d-setup-pi --only usb    # the drive and the serial port only
   $ sudo mariner3d-setup-pi --only password  # the password and the start only
   $ sudo mariner3d-setup-pi --help

* ``--size`` donne la taille du disque en mégaoctets, en nombre entier. Elle ne
  compte que lors de la fabrication du disque : une fois ``/piusb.bin`` présent,
  le script le laisse tel quel. Choisissez-la avant le premier lancement, et
  gardez en tête la place qu'elle prend (voir :doc:`requirements`).
* ``--only`` ne fait qu'une partie. ``usb`` fait le disque et le port série,
  ``password`` fait le mot de passe et le démarrage ; les deux tournent quand
  ``--only`` est omis. ``certificate`` et ``firewall`` ne tournent que si on les
  demande, comme le dit la section `Les parties pour Internet`_ plus bas.
* ``--dry-run`` est décrit ci-dessus, ``--force`` est dans `Avant de le lancer`_,
  et ``--help`` affiche l'aide. :doc:`commands` liste toutes les options.

Relancer le script
~~~~~~~~~~~~~~~~~~

Le script peut être relancé à tout moment : il ne fait que ce qui n'est pas
encore fait.

* Une ligne d'un fichier de démarrage déjà présente est laissée telle quelle, et
  le script affiche ``already present in <file>: <line>``.
* ``/piusb.bin`` n'est pas fabriqué de nouveau (le script dit qu'il existe déjà et
  qu'il le laisse tel quel), et les fichiers qu'il contient ne sont pas touchés.
* Un mot de passe déjà choisi n'est pas redemandé : le script le dit, et indique
  que ``sudo mariner set-password`` le change.
* Avant de modifier un fichier pour la première fois, le script en garde une copie
  à côté, sous le nom ``<file>.mariner.bak``. Une relance ne remplace jamais cette
  copie. Pour remettre un fichier comme il était, recopiez sa sauvegarde par-dessus :

  .. code-block:: console

     $ sudo cp /boot/firmware/config.txt.mariner.bak /boot/firmware/config.txt

  Cela annule ce que le script a ajouté à ``config.txt`` : après le prochain
  redémarrage, l'imprimante ne voit plus le disque, et le port série n'est plus
  activé. Avant Bookworm, le dossier est ``/boot`` à la place de ``/boot/firmware``.

Les parties pour Internet
~~~~~~~~~~~~~~~~~~~~~~~~~

Deux autres parties ne sont faites que si vous les demandez avec ``--only``, et
seulement une fois le mot de passe choisi. Aucune n'est nécessaire pour utiliser Meepearl chez
vous.

* ``--only certificate`` obtient un certificat de Let's Encrypt pour le nom par
  lequel vous joignez Meepearl depuis Internet, sur Debian 13 (trixie) ou sur
  une version de Raspberry Pi OS qui en est issue. Voir :ref:`Un certificat de Let's Encrypt`.
* ``--only firewall`` met un pare-feu sur ce Raspberry Pi pour Internet : depuis
  les adresses qui ne sont pas locales, seule la page de Meepearl répond. Il est mis
  en place pendant 5 minutes, à titre d'essai, puis gardé avec
  ``--only firewall --confirm`` depuis une nouvelle session ssh. Voir :ref:`Un pare-feu pour Internet`.

``--check`` ne modifie rien : ``sudo mariner3d-setup-pi --check`` regarde seulement
ce qu'il reste à faire pour être joint depuis Internet. Voir :ref:`Vérifier depuis le Raspberry Pi`. Ce
que le script refuse, et pourquoi, est décrit dans :ref:`Ce que le script refuse`.

Faire la même chose à la main
-----------------------------

Le script ne fait rien que vous ne puissiez faire vous-même. Voici ses étapes, à
taper si vous préférez le faire ainsi, ou si le script s'arrête sur votre
Raspberry Pi. Chacune est la même que celle du script, et c'est le script qui fait
foi si elles diffèrent.

.. note::
   Le paquet contient un service systemd ``mariner-usb-gadget.service`` qui charge
   ``g_mass_storage`` au démarrage. Si vous avez suivi auparavant les instructions
   à la main et utilisé ``/etc/rc.local``, supprimez-y la ligne
   ``modprobe g_mass_storage`` : le service s'en charge désormais.

Configuration du gadget USB
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pour que l'imprimante voie les fichiers envoyés à Meepearl, il faut configurer le
`pilote USB Gadget <https://www.kernel.org/doc/html/latest/driver-api/usb/gadget.html>`_
en périphérique de stockage de masse (*Mass Storage*). Cette section vous guide
dans cette étape.

Raspberry Pi OS
^^^^^^^^^^^^^^^

Gardez une copie de chaque fichier avant de le modifier, comme le fait le script.
Le ``-n`` laisse une copie qui existe déjà : c'est le fichier tel qu'il était au
départ. (Avant Bookworm, les fichiers sont dans ``/boot``.)

.. code-block:: console

   $ sudo cp -n /boot/firmware/cmdline.txt /boot/firmware/cmdline.txt.mariner.bak
   $ sudo cp -n /boot/firmware/config.txt /boot/firmware/config.txt.mariner.bak

Une erreur dans ``cmdline.txt`` peut empêcher le Raspberry Pi de démarrer depuis
la carte microSD, d'où l'importance de la copie. Pour modifier un fichier, ouvrez-le
avec ``sudo nano <file>`` ; Ctrl+O puis Entrée l'enregistre, et Ctrl+X quitte.

Activez le pilote gadget USB en ajoutant une ligne à ``/boot/firmware/config.txt``
(ou ``/boot/config.txt`` avant Bookworm).

Sur un Raspberry Pi 3A+, il faut imposer le mode périphérique, car son port ne sait
pas détecter tout seul s'il doit jouer le rôle de disque USB ou celui d'ordinateur :

.. code-block:: text

   dtoverlay=dwc2,dr_mode=peripheral

Pour tout autre modèle, comme un Zero W, un Zero 2 W ou un 4B :

.. code-block:: text

   dtoverlay=dwc2

Placez la ligne avant tout en-tête de section du fichier, comme ``[pi4]``, ou sous
``[all]`` : une ligne placée sous l'en-tête d'un modèle ne s'applique qu'à ce
modèle.

Activez le module noyau dwc2 en ajoutant ce qui suit à
``/boot/firmware/cmdline.txt`` (ou ``/boot/cmdline.txt`` avant Bookworm), juste
après ``rootwait``. Le fichier tient sur une seule ligne : gardez-la ainsi. Si
la ligne n'a pas de ``rootwait``, le module va à la fin de la ligne, comme le
fait le script.

.. code-block:: text

   modules-load=dwc2

Armbian
^^^^^^^

Ajoutez l'overlay et le chargement du module dans ``/boot/armbianEnv.txt`` :

.. code-block:: text

   overlays=dwc2
   extraargs=modules-load=dwc2

Si une ligne ``overlays=`` ou ``extraargs=`` existe déjà, ajoutez la valeur à la
fin, après un espace, plutôt que de créer une ligne en double.

.. note::
   La prise en charge du gadget USB exige du matériel compatible OTG. Tous les ordinateurs
   monocartes Armbian ne gèrent pas le mode gadget ``dwc2`` : vérifiez la
   documentation de votre ordinateur monocarte.

Fichier-disque et point de montage
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Créez le fichier-disque FAT32 que l'imprimante verra comme un disque USB. Si
``/piusb.bin`` existe déjà, sautez les deux commandes suivantes : elles
effaceraient le disque et les fichiers qu'il contient. La valeur de ``count=`` est
en Mo ; utilisez des multiples de 1024 pour des gigaoctets entiers :

.. code-block:: console

   $ sudo dd bs=1M if=/dev/zero of=/piusb.bin count=2048
   $ sudo mkdosfs /piusb.bin -F 32 -I

Créez le point de montage :

.. code-block:: console

   $ sudo mkdir -p /mnt/usb_share

**Armbian uniquement** — ajoutez une entrée ``/etc/fstab`` pour que le fichier-disque
soit monté au démarrage (remplacez ``<gid>`` par le GID numérique du groupe
``mariner``, que vous obtenez avec ``getent group mariner | cut -d: -f3``) :

.. code-block:: text

   /piusb.bin /mnt/usb_share vfat users,gid=<gid>,umask=002,utf8 0 2

Sur Raspberry Pi OS, le service ``mariner-usb-gadget.service`` monte le fichier
directement avec ``losetup`` : aucune entrée fstab n'est nécessaire.

Activer le service
^^^^^^^^^^^^^^^^^^^^^^^

Le paquet contient un service ``mariner-usb-gadget.service`` qui tourne au
démarrage pour mettre en place le périphérique de bouclage (*loop device*), monter
``/piusb.bin`` et charger ``g_mass_storage``. Activez-le une fois :

.. code-block:: console

   $ sudo systemctl enable --now mariner-usb-gadget.service

Après un redémarrage, l'imprimante devrait voir le contenu de ``/mnt/usb_share``.

Configurer le port série
~~~~~~~~~~~~~~~~~~~~~~~~

D'abord, activez l'UART en ajoutant ceci à ``/boot/firmware/config.txt`` (ou
``/boot/config.txt`` avant Bookworm)::

   enable_uart=1

Pour que le Raspberry Pi communique avec la carte contrôleur de l'imprimante (la
carte électronique qui la commande) par la liaison série, il faut aussi désactiver sur ce port la console du Raspberry Pi :

.. code-block:: console

   $ sudo systemctl stop serial-getty@ttyS0
   $ sudo systemctl disable serial-getty@ttyS0

Enfin, retirez la console de ``/boot/firmware/cmdline.txt`` (ou
``/boot/cmdline.txt`` avant Bookworm) : retirez-en le texte suivant, sans toucher
au reste de la ligne::

   console=serial0,115200

Sous Armbian, la console est réglée dans ``/boot/armbianEnv.txt`` : si ce fichier contient
une ligne ``console=serial``, remplacez-la par ``console=display``. Un ordinateur
monocarte dont la console est sur un autre port série que ``ttyS0`` doit désactiver
le service ``serial-getty@<name>.service`` de ce port, à la place de celui ci-dessus.

Le mot de passe et le démarrage
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl garde son mot de passe dans un dossier à lui, et il se choisit avant le
premier démarrage de Meepearl : sinon, la première personne qui ouvre la page le
choisirait. Créez le dossier s'il n'existe pas encore, choisissez le mot de passe
(au moins 14 caractères, tapés deux fois, non affichés), puis démarrez Meepearl et
activez-le à chaque démarrage du Raspberry Pi :

.. code-block:: console

   $ sudo install -d -o mariner -g mariner -m 0700 /var/lib/mariner
   $ sudo mariner set-password
   $ sudo systemctl enable --now mariner3d.service

Les fichiers de démarrage ne sont lus qu'au démarrage du Raspberry Pi : redémarrez-le.

.. code-block:: console

   $ sudo reboot

Page suivante : :doc:`first-visit-and-first-print`.
