Lancer le script d'installation
===============================

À la fin de cette page, le Raspberry Pi montrera à l'imprimante un disque USB,
se servira de son port série pour parler à l'imprimante, et Meepearl tournera avec
le mot de passe que vous avez choisi. Le paquet contient un script,
``meepearl-setup-pi``, qui fait tout cela ; la fin de cette page donne les
mêmes étapes à la main.

Avant de le lancer
------------------

* Le paquet est installé (voir :doc:`install`) : le script vient avec lui.
* Le Raspberry Pi, ou l'autre ordinateur monocarte, tourne sous Raspberry Pi OS
  ou Armbian. Sur tout autre système, le script s'arrête à sa première partie, le
  disque et le port série, et indique que la plateforme n'est pas prise en charge ;
  ``--force`` le fait poursuivre comme pour un Raspberry Pi, à vos risques et périls,
  et il s'arrête encore s'il n'y a pas de ``config.txt`` dans le dossier de démarrage.
  Sur un ordinateur ordinaire, ou avec le ``.rpm``, créez le dossier des fichiers,
  ``sudo install -d -o meepearl -g meepearl /mnt/usb_share``, puis tapez ``sudo
  meepearl-setup-pi --only password`` : le script demande le mot de passe et démarre
  Meepearl.
* Vous avez un mot de passe prêt : au moins 14 caractères. Quelques mots font un
  bon mot de passe.
* Le mot de passe se tape dans un terminal. Une session ``ssh`` en est un ; si
  vous passez plutôt la commande à ``ssh``, utilisez ``ssh -t`` :

  .. code-block:: console

     $ ssh -t <account>@<name>.local sudo meepearl-setup-pi

  Sans terminal, le script s'arrête avant de rien modifier.

Mise en place automatique
-------------------------

.. code-block:: console

   $ sudo meepearl-setup-pi

Le script fait trois choses, dans cet ordre :

#. **Le disque et le port série.** Il ajoute aux fichiers de démarrage les lignes
   qui activent le gadget USB et le port série, crée le fichier ``/piusb.bin``
   (2048 Mo, le disque que voit l'imprimante) et le dossier ``/mnt/usb_share``,
   active le service ``meepearl-usb-gadget.service``, et empêche le Raspberry Pi
   d'utiliser son port série comme console. Il choisit les bons fichiers pour un
   Raspberry Pi ou pour Armbian, et le bon dossier de démarrage (``/boot/firmware``
   ou ``/boot``) ; sur un Raspberry Pi 3A+, il utilise le mode périphérique.
#. **Le mot de passe.** Il demande le mot de passe de Meepearl, deux fois : au moins
   14 caractères, non affichés pendant la frappe.
#. **Le démarrage.** Il démarre Meepearl, l'active au démarrage du Raspberry Pi
   et donne l'adresse à ouvrir.

Il affiche une ligne par modification. Voici des exemples des premières :

.. code-block:: console

   [meepearl-setup] platform: Raspberry Pi (<model of the board>)
   [meepearl-setup] boot partition: <folder of the boot files>
   [meepearl-setup] backed up <file> -> <file>.meepearl.bak
   [meepearl-setup] added to <file>: <line added>
   [meepearl-setup] creating /piusb.bin (<size> MB)

La création du disque prend un moment : ``dd`` affiche un compteur de ce qu'il
a déjà écrit. Ne l'interrompez pas. Au premier lancement, le script peut aussi
afficher la ligne ci-dessous. C'est attendu : le Raspberry Pi ne lit ses fichiers
de démarrage qu'au démarrage, et le redémarrage de la fin de cette page met ce
service en route.

.. code-block:: console

   [meepearl-setup] couldn't start meepearl-usb-gadget.service now: a reboot will apply it (see: journalctl -u meepearl-usb-gadget.service)

Puis le mot de passe :

.. code-block:: console

   [meepearl-setup] Choose Meepearl's password: at least 14 characters, typed twice, not shown.
   New password for Meepearl:
   Again:

C'est Meepearl lui-même qui lit le mot de passe, pas le script. Il confirme ensuite :

.. code-block:: console

   The password was set (in <folder>).
   Every browser that was signed in has to sign in again.

D'autres lignes, venues des programmes lancés par le script, peuvent apparaître
avant la fin. Le script se termine par ces deux lignes :

.. code-block:: console

   Meepearl is running: open <address> from a computer or phone on this network (the browser warns once about the certificate) and sign in with the password you chose.
   Reboot to apply the boot-time changes: sudo reboot

``<address>`` est l'adresse de la page : ``https://<name>.local:5443/``, avec le nom
d'hôte donné dans Raspberry Pi Imager et le port des réglages de Meepearl. La
même adresse en ``http``, avec le port 5000 (``http://<name>.local:5000/``),
redirige vers elle. La page suivante l'ouvre.

Redémarrer
~~~~~~~~~~

Les modifications des fichiers de démarrage prennent effet au prochain
démarrage :

.. code-block:: console

   $ sudo reboot

La session ``ssh`` se ferme. Une fois le Raspberry Pi revenu, une minute ou deux
plus tard, l'imprimante voit le disque et Meepearl tourne.

Une simulation
~~~~~~~~~~~~~~

Pour voir ce que le script ferait sans rien modifier, ajoutez ``--dry-run`` :

.. code-block:: console

   $ sudo meepearl-setup-pi --dry-run

Rien n'est demandé : chaque modification qui serait faite est affichée dans une
ligne qui commence par ``[dry-run]``, par exemple :

.. code-block:: console

   [dry-run] append to <file>: <line>

La dernière ligne dit ``Dry run: nothing was changed.`` (rien n'a été modifié).

Les options utiles
~~~~~~~~~~~~~~~~~~



.. code-block:: console

   $ sudo meepearl-setup-pi --size 4096   # a 4 GB drive instead of 2 GB
   $ sudo meepearl-setup-pi --only usb    # the drive and the serial port only
   $ sudo meepearl-setup-pi --only password  # the password and the start only
   $ sudo meepearl-setup-pi --only share  # the shared folder, on the local network
   $ sudo meepearl-setup-pi --help

* ``--size`` donne la taille du disque en mégaoctets, en nombre entier. Elle ne
  compte que lors de la fabrication du disque : une fois ``/piusb.bin`` présent,
  le script le laisse tel quel. Choisissez-la avant le premier lancement, et
  gardez en tête la place qu'elle prend (voir :doc:`requirements`).
* ``--only`` ne fait qu'une partie. ``usb`` fait le disque et le port série,
  ``password`` fait le mot de passe et le démarrage ; les deux tournent quand
  ``--only`` est omis. ``certificate`` et ``firewall`` ne tournent que si on les
  demande, comme le dit la section `Les parties pour Internet`_ plus bas. De même
  pour ``share``, qui partage le dossier des fichiers sur le réseau local (voir
  :doc:`network-folder`).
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
  que ``sudo meepearl set-password`` le change.
* Avant de modifier un fichier pour la première fois, le script en garde une copie
  à côté, sous le nom ``<file>.meepearl.bak`` (``<file>.mariner.bak`` si elle date
  d'avant le paquet ``meepearl``). Une relance ne remplace jamais cette
  copie. Pour remettre un fichier comme il était, recopiez sa sauvegarde par-dessus :

  .. code-block:: console

     $ sudo cp /boot/firmware/config.txt.meepearl.bak /boot/firmware/config.txt

  Cela annule ce que le script a ajouté à ``config.txt`` : après le prochain
  redémarrage, l'imprimante ne voit plus le disque, et le port série n'est plus
  activé. Avant Bookworm, le dossier est ``/boot`` à la place de ``/boot/firmware``.

Les parties pour Internet
~~~~~~~~~~~~~~~~~~~~~~~~~

Deux autres parties ne sont faites que si vous les demandez avec ``--only``, une
fois le mot de passe choisi. Aucune n'est nécessaire pour utiliser Meepearl chez
vous.

* ``--only certificate`` obtient un certificat de Let's Encrypt pour le nom par
  lequel vous joignez Meepearl depuis Internet, sur Debian 13 (trixie) ou sur
  une version de Raspberry Pi OS qui en est issue. Voir
  :ref:`Un certificat de Let's Encrypt`.
* ``--only firewall`` met un pare-feu sur ce Raspberry Pi pour Internet : depuis
  les adresses qui ne sont pas locales, seule la page de Meepearl répond. Il est
  mis en place pendant 5 minutes, à titre d'essai, puis gardé avec
  ``--only firewall --confirm`` depuis une nouvelle session ssh. Voir
  :ref:`Un pare-feu pour Internet`.

``--check`` ne modifie rien : ``sudo meepearl-setup-pi --check`` regarde seulement
ce qu'il reste à faire pour être joint depuis Internet. Voir
:ref:`Vérifier depuis le Raspberry Pi`. Ce que le script refuse, et pourquoi, est
décrit dans :ref:`Ce que le script refuse`.

Faire la même chose à la main
-----------------------------

Voici les étapes du script, si vous préférez les taper vous-même ou si le script
s'arrête sur votre Raspberry Pi. Si elles venaient à différer, c'est le script
qui fait foi.

.. note::
   Le paquet contient un service systemd ``meepearl-usb-gadget.service`` qui charge
   ``g_mass_storage`` au démarrage. Si vous avez suivi auparavant les instructions
   à la main et utilisé ``/etc/rc.local``, supprimez-y la ligne
   ``modprobe g_mass_storage`` : le service s'en charge désormais.

Configuration du gadget USB
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pour que l'imprimante voie les fichiers envoyés à Meepearl, le Raspberry Pi doit
se présenter comme un périphérique de stockage USB (*Mass Storage*), grâce au
`pilote USB Gadget <https://www.kernel.org/doc/html/latest/driver-api/usb/gadget.html>`_.

Raspberry Pi OS
^^^^^^^^^^^^^^^

Gardez une copie de chaque fichier avant de le modifier, comme le fait le script.
Le ``-n`` laisse une copie qui existe déjà : c'est le fichier tel qu'il était au
départ. (Avant Bookworm, les fichiers sont dans ``/boot``.)

.. code-block:: console

   $ sudo cp -n /boot/firmware/cmdline.txt /boot/firmware/cmdline.txt.meepearl.bak
   $ sudo cp -n /boot/firmware/config.txt /boot/firmware/config.txt.meepearl.bak

Une erreur dans ``cmdline.txt`` peut empêcher le Raspberry Pi de démarrer : d'où
la copie.

Activez le pilote gadget USB en ajoutant une ligne à ``/boot/firmware/config.txt``
(ou ``/boot/config.txt`` avant Bookworm).

Sur un Raspberry Pi 3A+, dont le port ne détecte pas seul son rôle OTG, imposez le
mode périphérique :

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
   Le gadget USB exige du matériel compatible OTG. Tous les ordinateurs monocartes
   sous Armbian ne gèrent pas le mode gadget ``dwc2`` : vérifiez la documentation
   du vôtre.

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

**Armbian uniquement** : ajoutez une entrée ``/etc/fstab`` pour que le fichier-disque
soit monté au démarrage (``<gid>`` est le GID numérique du groupe ``meepearl``,
donné par ``getent group meepearl | cut -d: -f3``) :

.. code-block:: text

   /piusb.bin /mnt/usb_share vfat users,gid=<gid>,umask=002,utf8 0 2

Sur Raspberry Pi OS, le service ``meepearl-usb-gadget.service`` monte le fichier
directement avec ``losetup`` : aucune entrée fstab n'est nécessaire.

Activer le service
^^^^^^^^^^^^^^^^^^

Le paquet contient un service ``meepearl-usb-gadget.service`` qui tourne au
démarrage pour mettre en place le périphérique de bouclage (*loop device*), monter
``/piusb.bin`` et charger ``g_mass_storage``. Activez-le une fois :

.. code-block:: console

   $ sudo systemctl enable --now meepearl-usb-gadget.service

Après un redémarrage, l'imprimante devrait voir le contenu de ``/mnt/usb_share``.

Configurer le port série
~~~~~~~~~~~~~~~~~~~~~~~~

D'abord, activez l'UART en ajoutant ceci à ``/boot/firmware/config.txt`` (ou
``/boot/config.txt`` avant Bookworm)::

   enable_uart=1

Pour que le Raspberry Pi parle à la carte contrôleur de l'imprimante par la liaison
série, désactivez aussi la console sur ce port :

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

Choisissez le mot de passe avant le premier démarrage de Meepearl : sinon, la
première personne qui ouvre la page le choisit. Créez le dossier qui le garde
s'il n'existe pas encore, choisissez le mot de passe (au moins 14 caractères,
tapés deux fois, non affichés), puis démarrez Meepearl et activez-le au
démarrage du Raspberry Pi :

.. code-block:: console

   $ sudo install -d -o meepearl -g meepearl -m 0700 /var/lib/meepearl
   $ sudo meepearl set-password
   $ sudo systemctl enable --now meepearl.service

Les fichiers de démarrage ne sont lus qu'au démarrage du Raspberry Pi : redémarrez-le.

.. code-block:: console

   $ sudo reboot

Page suivante : :doc:`first-visit-and-first-print`.
