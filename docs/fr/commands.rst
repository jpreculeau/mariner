Référence des commandes
=======================

Meepearl est livré avec deux programmes en ligne de commande. ``meepearl`` est le
programme lui-même : seul, il démarre Meepearl ; suivi d'un mot, il définit ou
efface le mot de passe, le code à usage unique ou les clés d'accès, ou regarde
ce qu'il reste à faire pour être joint depuis Internet. ``meepearl-setup-pi``
est le script d'installation livré avec le paquet : il prépare le Raspberry Pi,
demande le mot de passe, démarre Meepearl et, sur demande, obtient un certificat
ou met un pare-feu en place. Cette page liste chaque commande et chaque option
des deux, et renvoie à la page qui explique chaque sujet.

La commande ``meepearl``
------------------------

Lancé à la main, ``meepearl`` accepte un mot au plus. Tout autre chose n'est pas
une commande : il affiche la liste des commandes et s'arrête (voir `Codes de
sortie de meepearl`_).

Les commandes
~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Commande
     - Ce qu'elle fait
   * - ``meepearl``
     - Démarre Meepearl et reste en marche. C'est ce que fait le service : le
       service du paquet lance ``/usr/bin/meepearl`` sous le compte nommé
       ``meepearl``, et le relance quand il s'arrête, sauf si un port dont il a
       besoin est déjà pris ou n'est pas permis : il reste alors arrêté (voir
       :doc:`troubleshooting`). Vous le lancez rarement vous-même.
   * - ``meepearl set-password``
     - Choisit le mot de passe de Meepearl, tapé dans ce terminal. Voir
       :ref:`Choisir le mot de passe`.
   * - ``meepearl reset-password``
     - Efface un mot de passe perdu. Tant qu'un nouveau n'est pas choisi, la
       première personne qui ouvre la page de Meepearl le choisit. Voir
       :ref:`Un mot de passe perdu`.
   * - ``meepearl set-code``
     - Met en place le code à usage unique qui est demandé, en plus du mot de
       passe, pour se connecter depuis Internet. Voir
       :ref:`Le code à usage unique`.
   * - ``meepearl reset-code``
     - Supprime le code à usage unique. Tant qu'un autre n'est pas mis en place,
       personne ne se connecte depuis Internet.
   * - ``meepearl reset-passkeys``
     - Supprime toutes les clés d'accès, ainsi que le réglage qui n'accepte que
       les clés d'accès depuis Internet. Voir :ref:`Clés d'accès`.
   * - ``meepearl check-internet``
     - Regarde, sans rien modifier, ce qu'il reste à faire pour être joint
       depuis Internet. Voir :ref:`Vérifier depuis le Raspberry Pi`.
   * - ``meepearl --version``
     - Dit quelle version est installée.

Qui les lance
~~~~~~~~~~~~~

Les commandes qui concernent le mot de passe, le code à usage unique et les clés
d'accès sont pour celui qui a le Raspberry Pi sous la main. Lancées avec
``sudo``, ou sous le compte ``meepearl``, elles agissent sur le dossier où le
service garde ses données (``/var/lib/meepearl``, sauf si les réglages en
désignent un autre : voir :doc:`la référence de la configuration
<configuration>`), quel que soit le compte qui les a tapées. Lancées par un autre
compte, sans ``sudo``, elles agissent sur le dossier qu'utilise le Meepearl propre
à ce compte : le dossier que désignent les réglages et, là où il ne peut pas être
créé, ``~/.meepearl/state`` dans le dossier personnel de ce compte. Pour le
service installé, utilisez ``sudo``. Si une commande ne peut pas lire le
dossier, ou ne peut pas y écrire, elle le dit, dit si ``sudo`` aiderait, et ne
change rien.

Aucune n'a besoin que Meepearl soit en marche, et aucune ne le démarre. Avant de
faire quoi que ce soit, chacune, sauf ``--version``, dit quels fichiers de
réglages elle a écartés, s'il y en a (voir :doc:`la référence de la configuration <configuration>`).

Ce que chaque commande demande et fait
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``meepearl set-password``
   Demande « New password for Meepearl: » (nouveau mot de passe pour Meepearl) et
   « Again: » (encore une fois). Rien ne s'affiche pendant que vous tapez. Le mot
   de passe compte au moins 14 caractères ; si les deux saisies ne sont pas
   identiques, ou si le mot de passe n'est pas permis, la commande le dit et ne
   change rien. Une fois le mot de passe gardé, chaque navigateur qui était
   connecté doit se connecter de nouveau. Si un ancien mot de passe reste dans un
   dossier que Meepearl ne lit plus, il est supprimé lui aussi. Quand le service
   n'a pas encore de dossier, la commande renvoie à ``sudo meepearl-setup-pi
   --only password``, qui crée le dossier et demande le mot de passe.

``meepearl reset-password``
   Ne demande rien. Supprime le mot de passe de tous les dossiers où Meepearl peut
   le garder, et met fin aux sessions ouvertes. Le prochain visiteur de la page de
   Meepearl choisit un nouveau mot de passe ; vous pouvez aussi lancer
   ``meepearl set-password``.
   Une ligne est ajoutée au journal des connexions de Meepearl.

``meepearl set-code``
   Affiche une clé, et une adresse, à donner à une application qui fabrique des
   codes à usage unique (Aegis, FreeOTP, Google Authenticator et d'autres). Elle
   demande ensuite « Code given by the phone: » (code donné par le téléphone),
   jusqu'à trois fois. Le code n'est gardé qu'une fois qu'un code du téléphone a
   été tapé correctement : d'ici là, rien n'est modifié, si bien qu'un téléphone
   qui n'a jamais pris la clé ne peut empêcher personne de se connecter depuis
   Internet.

``meepearl reset-code``
   Ne demande rien. Supprime le code à usage unique de tous les dossiers où
   Meepearl peut le garder, et ajoute une ligne au journal des connexions.

``meepearl reset-passkeys``
   Ne demande rien. Supprime les clés d'accès, puis le réglage qui n'accepte que
   les clés d'accès depuis Internet, et ajoute une ligne au journal des
   connexions. Chaque appareil garde sa propre copie de chaque clé : supprimez-la
   là aussi. Si un code à usage unique est configuré, le mot de passe et le code
   permettent de nouveau de se connecter depuis Internet ; sinon, la commande le
   dit et renvoie à ``meepearl set-code``.

``meepearl check-internet``
   Ne demande rien et n'écrit rien. Elle affiche une ou deux lignes simples par
   vérification, chacune commençant par ``ok:``, ``to do:`` ou ``cannot tell from
   here:`` (« ok », « à faire », « impossible de le dire d'ici »), puis le nombre
   de choses à faire. Rien n'est envoyé, hormis la recherche du nom public, que le
   système fait comme pour n'importe quel nom ; la seule connexion est celle vers
   le Raspberry Pi lui-même. Lancez-la avec ``sudo``, comme les autres, pour
   qu'elle regarde le dossier qu'utilise le service. ``sudo meepearl-setup-pi
   --check`` lance cette même commande.

Ce que les commandes gardent
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Ce sont les fichiers, dans le dossier décrit plus haut, que les commandes
écrivent ou suppriment.

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Fichier
     - Écrit ou supprimé par
   * - ``password``
     - Écrit par ``set-password`` ; supprimé par ``reset-password``.
   * - ``session.key``
     - Supprimé par ``set-password`` et ``reset-password`` : Meepearl en fabrique
       un nouveau à son prochain démarrage, si bien que toutes les sessions
       ouvertes prennent fin.
   * - ``one-time-code``
     - Écrit par ``set-code`` ; supprimé par ``reset-code``.
   * - ``access-keys``
     - Supprimé par ``reset-passkeys``, avec ``access-keys.unreadable`` et
       ``access-keys-only``.
   * - ``sign-ins``
     - Le journal que la page montre sous « Connexions récentes » (voir :ref:`Connexions récentes`) : les commandes de remise à zéro y ajoutent une ligne,
       indiquée comme venant du terminal.

Codes de sortie de meepearl
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Chaque commande se termine par le code 0 quand elle a fait ce qu'on lui
demandait, ou quand il n'y avait rien à faire. Elle se termine par le code 1
quand quelque chose n'a pas été fait : les deux mots de passe n'étaient pas
identiques, le dossier ne peut pas être lu ou écrit, un fichier n'a pas pu être
supprimé, un dossier a été laissé tel quel parce qu'il appartient à un autre
compte ou qu'on y accède par un lien, ou, pour ``check-internet``, il reste
quelque chose à faire. Un mot qui n'est pas une commande affiche la liste des
commandes et se termine par le code 2.

``meepearl`` seul, qui démarre Meepearl, se termine par le code 75 quand un port
dont il a besoin est déjà pris ou n'est pas permis.

Le script ``meepearl-setup-pi``
-------------------------------

Le script se lance en root, donc avec ``sudo`` ; lancé par un autre compte, il
le dit et ne change rien. Il peut être
relancé à tout moment : ce qui est déjà fait est laissé tel quel. Voir :ref:`Mise
en place automatique` pour sa place dans l'installation.

Sans ``--only``, il met en place le disque USB et le port série, puis demande le
mot de passe de Meepearl (au moins 14 caractères, tapés deux fois, non affichés)
et démarre Meepearl. Il lui faut un terminal : quand la commande est passée à
``ssh``, ajoutez ``-t``. Le certificat, le pare-feu et le dossier partagé ne se
font que s'ils sont demandés avec ``--only``.

Les options
~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Ce qu'elle fait
   * - ``--only PART``
     - Ne fait qu'une partie. Les parties sont dans `Les parties`_. À donner une
       seule fois.
   * - ``--size MB``
     - La taille du fichier-disque USB ``/piusb.bin``, en mégaoctets (2048 quand
       l'option est omise). Un nombre entier. Utilisée par la partie USB, seulement
       quand le fichier-disque est fabriqué. Voir :ref:`Mise en place
       automatique`.
   * - ``--dry-run``
     - Affiche ce qui serait fait sans rien modifier, et ne demande rien. Va avec
       chaque partie.
   * - ``--force``
     - Saute la vérification que l'ordinateur est un Raspberry Pi ou une carte
       Armbian. La partie USB est alors faite comme pour un Raspberry Pi.
   * - ``--domain NAME``
     - Avec ``--only certificate`` : le nom du Raspberry Pi sur Internet, en
       minuscules. Il est obligatoire pour la partie certificat. Voir :ref:`Un certificat de Let's Encrypt`.
   * - ``--dns-provider NAME``
     - Avec ``--only certificate`` : le fournisseur DNS chez qui le nom est tenu
       (``bookmyname`` quand l'option est omise), en minuscules. Votre
       identifiant et votre mot de passe chez ce fournisseur sont demandés dans le
       terminal et gardés pour les renouvellements. Voir :ref:`Un autre fournisseur DNS`.
   * - ``--email ADDRESS``
     - Avec ``--only certificate`` : une adresse donnée à Let's Encrypt avec le
       compte. Facultative ; sans espaces.
   * - ``--add-backports``
     - Avec ``--only certificate`` : permet au script d'ajouter la source
       ``trixie-backports`` de Debian et d'y installer ``lego``, quand ``lego``
       4.25.2 ou plus récent n'est pas encore là.
   * - ``--confirm``
     - Avec ``--only firewall`` : garde le pare-feu qui est à l'essai, pour qu'il
       reste en place après un redémarrage. À lancer dans la nouvelle session
       ssh. Voir :ref:`L'essai du pare-feu`.
   * - ``--undo``
     - Avec ``--only firewall``, ``--only certificate`` ou ``--only share`` : retire
       cette partie. Voir :ref:`Retirer le pare-feu`, :ref:`Revenir en arrière` et
       :ref:`L'arrêter`.
   * - ``--check``
     - Regarde, sans rien modifier, ce qu'il reste à faire pour être joint depuis
       Internet : il lance ``meepearl check-internet``. À donner seule. Voir
       :ref:`Vérifier depuis le Raspberry Pi`.
   * - ``-h``, ``--help``
     - Affiche l'aide, et se termine par le code 0.

Les parties
~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Partie
     - Ce qu'elle fait
   * - ``usb``
     - Met en place le disque USB que voit l'imprimante et le port série. Un
       redémarrage est nécessaire ensuite. Voir :ref:`Mise en place automatique`.
   * - ``password``
     - Demande le mot de passe de Meepearl (il n'est pas redemandé une fois
       choisi), puis démarre Meepearl et donne l'adresse à ouvrir.
   * - ``certificate``
     - Obtient un certificat de Let's Encrypt pour le nom donné avec
       ``--domain``, le met dans la page de Meepearl et le renouvelle tout seul.
       Fait seulement sur demande, une fois le mot de passe choisi. Voir :ref:`Un certificat de Let's Encrypt`.
   * - ``firewall``
     - Met en place un pare-feu pour Internet, à l'essai pendant 5 minutes : il se
       retire tout seul, sauf s'il est gardé avec ``--confirm``. Fait seulement
       sur demande. Voir :ref:`Un pare-feu pour Internet`.
   * - ``share``
     - Partage le dossier des fichiers de l'imprimante sur le réseau local, avec
       Samba, sous un mot de passe propre à ce dossier, qu'elle demande. Fait
       seulement sur demande. Voir :doc:`network-folder`.

Ce que le script refuse
~~~~~~~~~~~~~~~~~~~~~~~

Le script vérifie les options avant de rien modifier. Quand une combinaison est
refusée, il affiche une de ces lignes, puis son texte d'aide, et se termine par le
code 1. Quand la ligne se termine par une liste d'options, cette liste est celle
des options qui ont été données. Le script écrit ces lignes en anglais ; elles
sont citées telles quelles, avec ce qu'elles veulent dire.

.. list-table::
   :header-rows: 1
   :widths: 46 54

   * - Ce qui a été donné
     - Ce que dit le script
   * - ``--size`` sans nombre entier
     - ``--size takes a whole number of megabytes`` : la taille se donne en
       nombre entier de mégaoctets.
   * - ``--only`` deux fois
     - ``--only is given once`` : cette option ne se donne qu'une fois.
   * - ``--only`` avec un autre mot qu'une partie
     - ``unknown part:`` : partie inconnue, suivie du mot donné.
   * - ``--dns-provider`` avec autre chose que des lettres minuscules et des
       chiffres
     - ``--dns-provider takes a name in lower case, such as bookmyname`` : ce nom
       se donne en minuscules, comme bookmyname.
   * - ``--email`` sans adresse, avec des espaces, ou commençant par un tiret
     - ``--email takes an address, without spaces`` : cette option demande une
       adresse, sans espaces.
   * - Une option qui n'est pas dans `Les options`_
     - ``unknown option:`` : option inconnue, suivie de ce qui a été donné.
   * - ``--check`` avec toute autre option
     - ``--check is given alone`` : cette option se donne seule.
   * - ``--confirm`` sans ``--only firewall``
     - ``Not without --only firewall: --confirm`` : l'option de confirmation ne va
       pas sans « --only firewall ».
   * - ``--undo`` avec une partie autre que firewall, certificate ou share
     - ``Nothing to take back for this part: --undo is for --only firewall, --only certificate or --only share.`` :
       il n'y a rien à retirer pour cette partie ; l'option de retrait vaut pour
       « --only firewall », « --only certificate » ou « --only share ».
   * - ``--undo`` avec ``--confirm``
     - ``--undo and --confirm are not given together`` : ces deux options ne se
       donnent pas ensemble.
   * - ``--undo`` avec ``--only certificate`` et l'une des options ``--size``,
       ``--force``, ``--domain``, ``--dns-provider``, ``--email`` ou
       ``--add-backports``
     - ``Not with --undo:`` : pas avec l'option de retrait, suivi des options
       données en plus.
   * - ``--domain``, ``--dns-provider``, ``--email`` ou ``--add-backports``
       sans ``--only certificate``
     - ``Only with --only certificate:`` : seulement avec « --only certificate »,
       suivi des options données.
   * - ``--size`` ou ``--force`` avec ``--only firewall``
     - ``Not with --only firewall:`` : pas avec « --only firewall », suivi des
       options données.
   * - ``--size`` ou ``--force`` avec ``--only share``
     - ``Not with --only share:`` : pas avec « --only share », suivi des options
       données.

``--only certificate`` sans ``--domain``, ou avec un nom qui n'est pas un nom en
minuscules, est refusé un peu plus tard, avant que rien ne soit modifié, avec
« ``--domain takes a name such as printer.example.org, in lower case.`` » (le
nom se donne comme printer.example.org, en minuscules).

Toute autre erreur dans la ligne se termine de la même façon : rien n'est
modifié. ``--dry-run`` peut être ajouté à toute ligne acceptée, sauf ``--check``.

Codes de sortie du script
~~~~~~~~~~~~~~~~~~~~~~~~~

Code 0 quand le travail est fait, et pour ``--help``. Code 1 quand une ligne est
refusée, quand le script n'est pas lancé en root, ou quand une partie ne peut
pas être menée à bien : le script en donne la raison. Quand une commande que le
script lance échoue, comme ``apt-get``, le code peut être celui de cette
commande. Code 130 quand il est interrompu pendant l'obtention du certificat.
``--check`` se termine avec le code de ``meepearl check-internet`` : 0 quand il
ne reste rien à faire, 1 quand il reste quelque chose.

Ces sujets sont replacés dans l'installation complète par :doc:`le script
d'installation <setup-script>`, :doc:`internet` et :doc:`troubleshooting` ; ce
que la page demande du mot de passe est dans :doc:`la page du mot de passe et
des réglages <password-and-settings>`, et le certificat que la page utilise dans
:doc:`HTTPS <https>`.
