Mot de passe et Réglages
========================

Meepearl demande un mot de passe avant d'afficher sa page ou de faire quoi que ce
soit de ce que la page permet : lister, envoyer et supprimer des fichiers,
lancer, mettre en pause et arrêter une impression, éteindre le Raspberry Pi,
changer les réglages.

Choisir le mot de passe
-----------------------

La première fois que la page est ouverte, elle demande de choisir un mot de
passe : tapez-le deux fois, avec au moins 14 caractères. Trois ou quatre
mots sans rapport entre eux en font un bon. Ce que tout le monde essaie en premier
est refusé : une rangée de touches, quelques caractères répétés, ou un ou deux
mots courants, comme le nom d'une imprimante, avec quelques chiffres. Un mot de
passe plus court, choisi avec une version antérieure, ouvre toujours la page ; le prochain
mot de passe choisi devra être plus long. On le choisit depuis le réseau local
ou avec ``sudo mariner set-password``, jamais depuis Internet (voir
:doc:`internet`). La
première personne qui ouvre la page le choisit : faites-le donc juste après
avoir installé Meepearl, avant de laisser l'imprimante branchée sur le réseau.

Pour ne laisser aucune chance à personne d'autre, choisissez-le depuis un
terminal du Raspberry Pi qui fait tourner Meepearl, avant même d'ouvrir la page :

.. code-block:: console

   $ sudo mariner set-password
   New password for Meepearl:
   Again:
   The password was set (in /var/lib/mariner).
   Every browser that was signed in has to sign in again.

Le terminal répond en anglais : il demande le nouveau mot de passe (« New
password for Meepearl: »), puis une seconde fois (« Again: »), et confirme que le
mot de passe est choisi (« The password was set »). Chaque navigateur qui était
connecté doit se connecter de nouveau (« Every browser that was signed in has to
sign in again. »).

La même commande remplace un mot de passe à tout moment, et déconnecte tous les
navigateurs. Elle écrit le mot de passe dans le dossier que Meepearl lit, et dit
lequel. Là où Meepearl n'est pas installé comme service (un programme que le
système démarre tout seul) mais lancé à la main sous votre propre compte,
lancez-la avec ce compte (``mariner set-password``, sans ``sudo``), pour qu'elle
agisse sur le dossier que ce compte utilise. S'il n'y a pas encore de dossier où
écrire et que Meepearl est installé comme service, la commande dit « There is no
/var/lib/mariner yet: run sudo mariner3d-setup-pi --only password, which makes
it and asks for the password. » (il n'y a pas encore de /var/lib/mariner :
lancez sudo mariner3d-setup-pi --only password, qui crée ce dossier et demande
le mot de passe). Là où Meepearl n'est pas installé comme service, elle dit
plutôt « There is no /var/lib/mariner yet: start Meepearl once first, then run
this command again with sudo. If Meepearl runs by hand under an account of yours,
run this command as that account. » (il n'y a pas encore de /var/lib/mariner :
démarrez d'abord Meepearl une fois, puis relancez cette commande avec sudo. Si
Meepearl tourne à la main sous un de vos comptes, lancez cette commande avec ce
compte).

Là où le paquet est installé, les commandes agissent pour le service : lancées
en tant que root (l'administrateur, ce que donne sudo) ou avec le compte
``mariner``, elles lisent ``/etc/mariner/config.toml`` et aucun autre
``config.toml`` (ni un dans le dossier d'où vous les lancez, ni un dans le
dossier personnel de root), et n'utilisent pas de dossier de secours. Sans ce
compte, ou quand c'est un compte avec lequel quelqu'un se connecte (numéroté
1000 ou plus), Meepearl est lancé à la main : les commandes, même avec root,
lisent le premier trouvé de ``./config.toml``, ``~/.mariner/config.toml`` et
``/etc/mariner/config.toml``, comme le fait Meepearl.

Si un ancien mot de passe est resté dans le dossier de secours d'un Meepearl
lancé à la main (``~/.mariner/state``, voir `Où cela est gardé`_), la commande le
supprime et le dit, par exemple « The old password left in
/home/you/.mariner/state was removed. » (l'ancien mot de passe resté dans ce
dossier a été supprimé). Sinon Meepearl le relirait si le dossier qu'il utilise
disparaissait. Il en va de même d'un ancien ``session.key``, qu'elle appelle
« session key ».

Si le dossier appartient à un autre compte que celui sous lequel Meepearl
tourne, la commande n'y écrit pas. Elle affiche comment remettre les choses en
ordre, et rien n'est changé :

.. code-block:: console

   /var/lib/mariner belongs to another account than the one Meepearl
   runs under: Meepearl does not use it, its page stays shut.
   To put it right:
       sudo chown -R mariner:mariner /var/lib/mariner
       sudo chmod 700 /var/lib/mariner
   then run this command again.
   Nothing was changed.

Ce message dit que le dossier appartient à un autre compte que celui sous lequel
Meepearl tourne, que Meepearl ne l'utilise donc pas et que sa page reste fermée ;
puis il donne les deux commandes qui y remédient, demande de relancer la commande
et précise que rien n'a été changé.

La commande nomme le compte sous lequel Meepearl tourne : ``mariner`` là où ce
compte existe (le service), sinon votre propre compte.

Si ce dossier est atteint par un lien (un raccourci vers un autre dossier), la
commande le dit, vous demande de nommer le dossier lui-même sous ``[state]``
dans ``config.toml``, et ne change rien. Si le dossier de secours
(``~/.mariner/state``) est un lien ou appartient à un autre compte, il est
*laissé intact* : voir `Quand une commande laisse un dossier intact`_.

Le mot de passe n'est pas gardé tel qu'on le tape, mais sous forme de
*condensat* (*hash*), dont personne, pas même Meepearl, ne peut retrouver le mot
de passe. On peut le remplacer, jamais le retrouver.

Le code à usage unique
----------------------

Depuis Internet, le mot de passe ne suffit pas : Meepearl demande aussi un *code
à usage unique*, six chiffres qu'une application de votre téléphone donne et qui
changent toutes les trente secondes. Sur le réseau local, le mot de passe seul
suffit pour se connecter. Voir :doc:`internet` pour ce qui
change d'autre depuis l'extérieur. Une :ref:`clé d'accès <Clés d'accès>` tient
lieu du mot de passe et du code à la fois, depuis l'extérieur aussi.

Pour le configurer, au choix :

- dans la page, depuis le réseau local : **Réglages**, **Accès**, **Code à usage unique**,
  **Configurer le code**. La page affiche une clé. Dans
  l'application (Aegis, FreeOTP, Google Authenticator ou toute autre qui parle
  TOTP), ajoutez un compte et tapez la clé, ou ouvrez le lien sur le téléphone
  lui-même ; tapez ensuite le code que donne l'application, pour vérifier
  qu'elle a bien pris la clé ;
- ou depuis un terminal du Raspberry Pi qui fait tourner Meepearl :

  .. code-block:: console

     $ sudo mariner set-code

  Cette commande affiche la même clé et demande le même premier code. Elle garde
  le code dans le dossier que Meepearl lit, dit « The one-time code is set up (in
  /var/lib/mariner). » (le code à usage unique est configuré) et supprime un
  ancien code resté dans le dossier de secours, en disant « The old one-time
  code left in … was removed. » (l'ancien code resté dans … a été supprimé).
  Comme pour le mot de passe, un dossier d'un autre compte est refusé et la
  commande affiche comment y remédier.

**Changer de téléphone**, dans la même partie des réglages, demande le mot de
passe et configure le code sur un autre téléphone ; les codes de l'ancien
téléphone cessent de fonctionner dès que le premier code du nouveau est donné.
Pour se passer du code : **Retirer le code** (le mot de passe est
demandé aussi), ou ``sudo mariner reset-code``. Cette commande efface le code
dans tous les dossiers où Meepearl peut le garder, dit « The one-time code was
done away with (in …). » (le code à usage unique a été supprimé) pour chacun,
puis « Meepearl reads … » (Meepearl lit …), et, quand elle a retiré le code du
dossier que Meepearl lit, une ligne est ajoutée aux :ref:`connexions récentes
<Connexions récentes>` de la page. Sans code, personne ne se connecte depuis
Internet. Remplacé ou retiré, un code déconnecte pour de bon quiconque s'était
connecté depuis Internet avec lui : le navigateur d'un téléphone perdu ne revient
pas quand le code suivant est configuré.

Le code dépend de l'heure : l'horloge du Raspberry Pi et celle du téléphone
doivent être justes, à une demi-minute près environ. Un Raspberry Pi qui accède
à Internet règle son horloge tout seul ; un autre qui vient de démarrer sans
Internet peut refuser des codes justes tant qu'il ne l'a pas fait.

Un téléphone perdu n'enferme personne dehors quand on est chez soi :
connectez-vous depuis le réseau local, ou utilisez le terminal, et configurez le
code sur le nouveau téléphone.

Clés d'accès
------------

Une *clé d'accès* (les navigateurs disent *passkey*) permet à votre téléphone ou
à votre ordinateur de vous connecter avec son propre verrou : empreinte, visage
ou code de déverrouillage. Elle tient lieu du mot de passe et du code à usage
unique ensemble, depuis Internet aussi. Meepearl ne garde que ce qu'il lui faut
pour vérifier une clé, rien qui pourrait se connecter à sa place.

Chez vous, le mot de passe suffit pour se connecter : une clé d'accès évite de le
taper. Elle sert surtout quand Meepearl est joint depuis Internet.

Ce qu'il faut pour une clé d'accès
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- **Un nom public pour Meepearl** : ``public_name`` sous ``[internet]`` dans
  ``config.toml`` (voir :doc:`internet`) : un nom de domaine qui
  vous appartient (``printer.example.org``) ou un nom qu'un service vous donne
  pour suivre une connexion domestique dont l'adresse change. Pour joindre Meepearl
  depuis Internet, il mène à votre box Internet (le routeur), qui transmet la
  connexion. Pour ne l'utiliser que chez vous, c'est le DNS de la maison (la box,
  AdGuard Home, Pi-hole…) qui le fait mener à l'ordinateur qui fait tourner
  Meepearl : rien n'est ouvert sur Internet. Un navigateur
  crée une clé pour un nom, jamais pour une adresse : sans nom public, aucune clé ne peut être créée.
- **La page ouverte à ce nom, en HTTPS, avec un certificat que le navigateur
  accepte sans avertissement.** Cela veut dire un certificat délivré par une
  autorité pour ce nom (Let's Encrypt et ses semblables), pas celui que Meepearl
  fabrique pour lui-même, et un certificat que le compte de Meepearl peut lire :
  voir :doc:`la page HTTPS <https>`. Là où la box écoute sur un autre port que
  443, l'adresse contient le port (voir :doc:`internet`) ; le port
  HTTPS propre à Meepearl (5443 sauf réglage) convient aussi, et une clé créée sur tout autre port est refusée.
- **Le mot de passe**, demandé à chaque ajout ou suppression d'une clé, et à
  chaque changement du réglage « Clés d'accès seules depuis Internet ».
- **Un appareil qui garde la clé sur lui et vérifie que c'est bien vous** (un
  doigt, un visage ou son code de déverrouillage). Un téléphone, un ordinateur ou
  un gestionnaire de mots de passe le fait, tout comme une clé de sécurité USB
  récente avec un code PIN. Une ancienne clé de sécurité USB qui ne peut pas
  garder de clés est refusée par le navigateur. Un ordinateur sans verrou à lui
  peut souvent se servir d'un téléphone : le navigateur le propose, et le
  téléphone est alors l'appareil qui garde la clé.

**Réglages**, **Accès**, **Clés d'accès** dit ce qui manque, et ce qui le règle. Sans nom, la
page écrit la commande qui met en place le nom et son certificat ensemble : tapez
le nom dans **Nom pour Meepearl**, appuyez sur **Copier la commande**, et tapez-la
sur l'ordinateur qui fait tourner Meepearl (voir
:ref:`Un certificat de Let's Encrypt`).
La page ne demande jamais l'identifiant de votre fournisseur DNS : c'est la commande
qui le fait. Une fois le nom en place, et tant que la page
est ouverte à une autre adresse, **Ce qui est prêt** dit jusqu'à quand le
certificat est valable, et si le nom mène à Meepearl, d'après ce que sait
l'ordinateur qui le fait tourner ; votre téléphone peut recevoir une autre réponse.
Ouverte à ce nom, la page ne parle que d'un certificat qui ne convient pas.
Un appareil sans verrou ne se voit qu'à l'essai : voir :doc:`troubleshooting`.

Certaines box ne transmettent pas une réponse du DNS qui mène un nom public à une
adresse de la maison (« protection contre le DNS rebinding ») : ajoutez le nom aux
exceptions de la box, ou faites que les appareils utilisent directement le DNS de la
maison. Changer de nom plus tard rend inutiles les clés déjà ajoutées : elles sont
créées pour un seul nom.

Certaines box ne répondent pas à un ordinateur de la maison qui appelle, depuis
l'intérieur, le nom public de la maison. Si la page ne s'ouvre pas au nom public
depuis chez vous, ajoutez plutôt la clé depuis l'extérieur de la maison (un
téléphone en données mobiles, par exemple) : voir « Ajouter une clé d'accès »
plus bas.

Ajouter une clé d'accès
~~~~~~~~~~~~~~~~~~~~~~~

1. Ouvrez Meepearl à son nom public et connectez-vous. Si la page est ouverte à
   une autre adresse, **Réglages**, **Accès**, **Clés d'accès** dit « Pour ajouter une clé
   d'accès, ouvrez cette page à l'adresse » et donne l'adresse à ouvrir à la
   place. Si cette adresse ne s'ouvre pas depuis chez vous (voir plus haut),
   ouvrez-la depuis l'extérieur de la maison, en données mobiles par exemple, et
   connectez-vous avec le mot de passe et le code à usage unique : on peut aussi
   y ajouter une clé. Cela demande un code à usage unique configuré : s'il n'y en
   a pas, configurez-en un d'abord, chez vous (voir `Le code à usage unique`_).
2. Ouvrez **Réglages**, **Accès**, **Clés d'accès**.
3. Si vous le souhaitez, tapez un nom dans **Nom de la clé (facultatif)** (par
   exemple « Mon téléphone ») : c'est ce qui distingue les
   clés dans la liste. 40 caractères au plus, sur une seule ligne. Laissé vide,
   la page nomme la clé « Clé ajoutée le » suivi de la date.
4. Tapez le mot de passe dans **Mot de passe actuel**.
5. Appuyez sur **Ajouter une clé d'accès**. La page dit « En attente de l'appareil… » :
   suivez ce que demande le téléphone ou l'ordinateur (son verrou, et où garder
   la clé).
6. La page dit « La clé d'accès a été ajoutée. » et la clé apparaît dans la liste.

Ajoutez-en une pour chaque appareil depuis lequel vous vous connectez. Un
appareil qui détient déjà une clé pour Meepearl n'en reçoit pas une seconde (« Cet appareil détient déjà une clé d'accès pour Meepearl. »). Dix clés au plus : avec dix, la page
dit « Vous avez 10 clés d'accès, le maximum. Supprimez-en une pour en ajouter une autre. »

Une fois que vous appuyez sur « Ajouter une clé d'accès », l'appareil a trois minutes
pour servir : une clé laissée inachevée plus longtemps est refusée
(« Cette clé d'accès n'est plus en cours de création : cela a pris trop de temps, ou quelque chose a changé entre-temps. Recommencez. »), et rien n'est gardé. Appuyez de nouveau sur le
bouton.

Quand Meepearl refuse une clé à la dernière étape, après que le téléphone ou
l'ordinateur l'a créée, l'appareil peut encore en détenir sa moitié : une clé que
Meepearl ne connaît pas. Elle ne fait aucun mal si on la laisse, et on peut la
supprimer dans les réglages de l'appareil ou du gestionnaire de mots de passe. Si
l'appareil propose cette clé à la connexion, la page dit « Cette clé d'accès n'a pas été acceptée. » :
choisissez-en une autre.

Dans la liste, chaque clé montre son nom, « Ajoutée le » et la date, et
« Dernière utilisation le » et la date, ou « Jamais utilisée ». Sans
clé, la liste dit « Aucune clé d'accès pour le moment. »

Un téléphone qu'on remplace n'emporte pas toujours ses clés : certains les
copient sur le nouveau téléphone par le compte du téléphone, d'autres non. Si le
nouveau n'en a aucune pour Meepearl, ajoutez-en une depuis lui, puis supprimez la
clé de l'ancien.

Se connecter avec une clé d'accès
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Sur l'écran de connexion, **Utiliser une clé d'accès** se trouve au-dessus du mot de
passe, avec « ou avec le mot de passe » dessous. Appuyez dessus et suivez l'appareil. Ni le mot de passe ni le code à usage unique ne sont demandés, depuis Internet non plus, et une clé fonctionne depuis Internet même quand aucun code à usage unique
n'est configuré.

Le bouton n'apparaît que lorsqu'un mot de passe est choisi, que Meepearl garde au
moins une clé, que la page est ouverte au nom public et que le navigateur peut se
connecter avec une clé. S'il n'apparaît pas, voir :doc:`troubleshooting`.

Si l'appareil n'a pas de clé pour ce Meepearl, le navigateur le dit lui-même, ou la
page dit « Connexion non effectuée : annulée, refusée par le navigateur, ou l'appareil a mis trop de temps. » S'il propose une clé que Meepearl ne garde pas
(une clé supprimée depuis, par exemple), la page dit « Cette clé d'accès n'a pas été acceptée. » et,
là où le mot de passe peut servir, « Si cet appareil ne détient aucune clé d'accès pour ce Meepearl, utilisez le mot de passe ou un autre appareil. »

Supprimer une clé d'accès
~~~~~~~~~~~~~~~~~~~~~~~~~

Dans **Réglages**, **Accès**, **Clés d'accès**, appuyez sur **Supprimer** à
côté de la clé, tapez le mot de passe et appuyez sur
**Supprimer la clé**. Ensuite :

- Meepearl n'accepte plus la clé, et un navigateur qui s'était connecté avec elle
  n'obtient plus de réponse depuis Internet, quel que soit l'endroit où il
  s'était connecté. Chez vous, il reste connecté : pour le déconnecter partout,
  changez le mot de passe ;
- l'appareil garde la clé dans sa propre liste, où
  vous pouvez l'effacer (dans les réglages du téléphone, de l'ordinateur ou de
  son gestionnaire de mots de passe). Elle n'ouvre rien en attendant.

Clés d'accès seules depuis Internet
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Dans la même partie des réglages, la case **Clés d'accès seules depuis Internet** est pour
qui ne veut aucun mot de passe depuis l'extérieur. Quand elle est cochée :

- depuis Internet, le mot de passe et le code à usage unique sont refusés,
  quiconque les tape : seules les clés d'accès sont acceptées ;
- sur le réseau local, le mot de passe fonctionne toujours.

Avant de l'activer, ayez une clé sur deux appareils (un téléphone et un
ordinateur, par exemple) : avec une seule clé, perdre cet appareil ne laisse
plus personne se connecter de l'extérieur avant que le réglage soit désactivé
chez vous (voir `Téléphone perdu`_). Vérifiez aussi que vous pouvez ouvrir
Meepearl à son nom public depuis l'extérieur de la maison.

Pour l'activer, cochez la case, tapez le mot de passe et appuyez sur
**N'accepter que les clés**. Pour le désactiver, décochez la case, tapez
le mot de passe et appuyez sur **Accepter le mot de passe**. Quelques
autres choses à savoir :

- il ne peut être activé que si au moins une clé est gardée (« Ajoutez d'abord une clé d'accès. »)
  et que Meepearl a un nom public ;
- depuis Internet, il ne peut être activé que depuis une page connectée avec une
  clé d'accès ; sinon la page dit « Depuis Internet, cela vous déconnecterait de cette page : connectez-vous d'abord avec une clé d'accès, ou activez cette option depuis le réseau local. » ;
- l'activer déconnecte pour de bon tous les navigateurs qui s'étaient connectés
  depuis Internet avec le mot de passe et le code à usage unique. Sur le réseau
  local, un tel navigateur reste connecté (pour l'y déconnecter aussi,
  déconnectez-vous dans ce navigateur ou changez le mot de passe). Désactiver le
  réglage permet de nouveau au mot de passe et au code de se connecter depuis
  Internet, dans une nouvelle session : aucune session antérieure ne revient, et
  redémarrer Meepearl ou lancer ``mariner reset-passkeys`` n'en ramène aucune non
  plus. Les sessions ouvertes sur le réseau local et celles ouvertes avec une clé
  d'accès ne sont pas touchées ;
- tant qu'il est activé, la dernière clé ne peut pas être supprimée :
  « C'est la dernière clé d'accès, et depuis Internet seules les clés d'accès permettent de se connecter. Désactivez d'abord cette option, ou ajoutez une autre clé. » ;
- quiconque ouvre la page de Meepearl apprend si des clés d'accès sont utilisées
  et, vue d'Internet, si seules les clés d'accès sont acceptées : l'écran de
  connexion dit alors « Depuis Internet, Meepearl n'accepte que la connexion par clé d'accès. » Quelles clés existent n'est jamais
  dit.

Téléphone perdu
~~~~~~~~~~~~~~~

Supprimez sa clé : depuis chez vous, ou depuis un autre appareil connecté
(**Réglages**, **Accès**, **Clés d'accès**, **Supprimer**). La clé n'ouvre alors
plus rien.

Si « Clés d'accès seules depuis Internet » est activé et que le téléphone perdu détenait
votre seule clé, Meepearl ne laisse pas supprimer cette dernière clé tant que le
réglage est activé. Procédez donc dans cet ordre :

1. chez vous, connectez-vous avec le mot de passe et désactivez le réglage ;
2. ajoutez une clé sur un autre appareil. Si votre box ne vous laisse pas joindre
   le nom public depuis chez vous, faites-le depuis l'extérieur de la maison,
   connecté avec le mot de passe et le code à usage unique. Si aucun code n'est
   configuré, ou si le téléphone perdu était celui qui donnait les codes,
   configurez d'abord le code sur le téléphone que vous avez, chez vous (voir `Le
   code à usage unique`_) ;
3. supprimez la clé du téléphone perdu ;
4. réactivez le réglage, chez vous, ou depuis une page connectée avec la
   nouvelle clé.

Un téléphone perdu n'exige rien de plus : le mot de passe fonctionne toujours
chez vous.

Si le téléphone perdu était connecté depuis Internet avec le mot de passe et le
code à usage unique, activer « Clés d'accès seules depuis Internet » (avec une clé sur un
autre appareil) l'en déconnecte pour de bon ; remplacer ou retirer le code à
usage unique aussi. Chez vous, il reste connecté jusqu'à ce que le mot de passe
soit changé.

Pour effacer toutes les clés d'un coup, ou pour repartir de zéro quand Meepearl ne
peut pas utiliser son fichier de clés (voir plus bas) et que vous ne voulez pas
vous connecter d'abord, lancez ceci sur le Raspberry Pi qui fait tourner Meepearl
(voici ce qu'elle affiche quand le réglage était activé et qu'un code à usage
unique est configuré) :

.. code-block:: console

   $ sudo mariner reset-passkeys
   The access keys were removed (in /var/lib/mariner).
   Meepearl reads /var/lib/mariner.
   The password and the one-time code sign in from the Internet again.
   If too many wrong one-time codes had closed that, sign in
   once from the local network first.
   Browsers signed out when the setting was turned on stay signed out.
   The devices keep their own copy of each key: delete it there.

Le terminal répond en anglais : les clés ont été supprimées, Meepearl lit
/var/lib/mariner, et le mot de passe et le code à usage unique permettent de
nouveau de se connecter depuis Internet. Si trop de codes erronés avaient fermé
cette connexion, connectez-vous d'abord une fois depuis le réseau local. Les
navigateurs déconnectés quand le réglage a été activé le restent. Les appareils
gardent leur propre copie de chaque clé : effacez-la sur chacun.

Elle supprime le fichier de clés (même illisible), celui mis de côté sous le nom
``access-keys.unreadable`` s'il y en a un, et le réglage « Clés d'accès seules depuis Internet ».
Copiez d'abord ces fichiers si vous voulez les garder : rien ne les ramène.
Ensuite, aucune clé ne permet de se connecter. Si le réglage était activé, le mot
de passe et le code à usage unique sont de nouveau acceptés depuis Internet,
comme avant qu'une clé existe, à condition qu'un code à usage unique soit
configuré : s'il n'y en a pas, la commande le dit et donne la commande pour en
configurer un (``sudo mariner set-code``). Elle ne dit rien de tel quand le
réglage n'était pas activé, puisque rien n'a changé pour le mot de passe. Elle
laisse le mot de passe, le code à usage unique et le réseau local comme ils sont.
Elle ne termine aucune session d'elle-même : les navigateurs restent connectés
chez vous, mais un navigateur qui s'était connecté depuis Internet avec une clé
n'obtient plus de réponse de là, puisque la clé n'existe plus. Les navigateurs
que le réglage avait déconnectés le restent. Elle fonctionne que Meepearl tourne
ou non, et le dit quand il n'y avait rien à supprimer. Si elle ne peut pas tout
supprimer, elle le dit, ainsi que ce qui reste là où une partie a été supprimée
(les clés peuvent déjà avoir disparu, avec le réglage encore activé : personne ne
se connecte alors depuis Internet tant qu'il n'est pas supprimé ; relancez la
commande avec ``sudo``). Les appareils gardent leur propre copie de chaque clé, à
effacer dans les réglages du téléphone, de l'ordinateur ou de son gestionnaire de
mots de passe : elle n'ouvre rien en attendant. La commande efface les clés dans
tous les dossiers où Meepearl peut les garder, nomme chaque dossier, puis dit
« Meepearl reads … ». Quand elle a supprimé des clés du dossier que Meepearl lit,
une ligne est notée dans les :ref:`connexions récentes <Connexions récentes>` de
la page.

Clés d'accès et mot de passe effacé
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Effacer le mot de passe (``mariner reset-password``, ou le fichier vide sur la
partition de démarrage : voir plus bas) laisse les clés, et le réglage
« Clés d'accès seules depuis Internet », comme ils sont. Choisir ou changer le mot de
passe aussi. L'effacer déconnecte quand même tous les navigateurs, y compris ceux
qui étaient connectés avec une clé.

Tant qu'aucun mot de passe n'est choisi, les clés ne permettent pas de se
connecter : choisissez d'abord un mot de passe, depuis le réseau local ou avec
``sudo mariner set-password``. Les clés fonctionnent de nouveau dès qu'il est choisi.

Une clé ne remplace pas le mot de passe là où la page le demande : ajouter ou
supprimer une clé, activer ou désactiver « Clés d'accès seules depuis
Internet », remplacer ou retirer le code à usage unique, et changer le mot de
passe. Si vous oubliez le mot de passe alors que vos clés fonctionnent encore,
elles vous connectent, mais rien de cela ne peut être fait tant que vous n'avez
pas effacé le mot de passe et n'en avez pas choisi un nouveau (voir `Un mot de
passe perdu`_).

Les clés d'accès dans le journal des connexions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**Réglages**, **Accès**, **Connexions récentes** (voir plus bas) dit ce qui arrive aux clés,
dans ces mots :

- « Connexion avec une clé d'accès »
- « Clé d'accès ajoutée » et « Clé d'accès supprimée »
- « Clé d'accès refusée » : une clé qui n'a pas été acceptée, ou une
  connexion qui a pris trop de temps ou a reçu deux réponses. Comme les mots de
  passe erronés, ces lignes sont gardées à part du reste ;
- « Clé d'accès refusée : elle a peut-être été copiée »
- « Clés d'accès seules depuis Internet : activées » et « … : désactivées »

Celle qui vous demande quelque chose est « Clé d'accès refusée : elle a peut-être été copiée ». Sur la page,
cette ligne commence par « À vérifier : ». Une clé garde un compteur qui
augmente à chaque utilisation. Celui-ci n'a pas augmenté, ce qui peut signifier
que la clé a été copiée. La page dit « Le compteur de cette clé d'accès a reculé : il en existe peut-être une copie. Connectez-vous autrement, supprimez-la dans les réglages et enregistrez-la à nouveau. » Faites donc cela :
connectez-vous avec le mot de passe ou une autre clé, supprimez la clé dans
**Réglages**, **Accès**, **Clés d'accès**, et ajoutez-la de nouveau depuis l'appareil.
Meepearl ne supprime pas la clé de lui-même : c'est à vous de décider.

Quand Meepearl ne peut pas utiliser son fichier de clés
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl garde les clés dans le fichier ``access-keys`` de son dossier d'état
(voir `Où cela est gardé`_). S'il ne peut pas utiliser ce fichier (il est abîmé,
il appartient à un autre compte, ou il est ouvert à d'autres comptes), vos clés
ne permettent plus de se connecter, et la liste n'en montre aucune : « Aucune
clé d'accès pour le moment. » Là où le fichier appartient à un autre compte ou
est ouvert à d'autres comptes, le journal système de Meepearl (``journalctl -u
mariner3d``) dit qu'il peut être lu ou écrit par un autre compte et qu'il n'est
pas utilisé. Un fichier abîmé n'est signalé dans le journal que lorsque la
prochaine clé est ajoutée (voir plus bas).

Si le fichier est seulement sur le mauvais compte ou trop ouvert (après une
copie faite avec ``root``, par exemple), il n'est pas perdu. Rendez-le au compte
de Meepearl, fermé aux autres comptes, avant d'ajouter une clé :

.. code-block:: console

   $ sudo chown mariner:mariner /var/lib/mariner/access-keys
   $ sudo chmod 600 /var/lib/mariner/access-keys

(avec le dossier d'état et le compte de votre installation, s'ils sont
différents). Vos clés permettent de nouveau de se connecter aussitôt.

S'il est abîmé, Meepearl n'écrit pas par-dessus. Quand vous ajoutez une clé
ensuite, il met l'ancien fichier de côté sous le nom ``access-keys.unreadable``
dans le même dossier, fermé aux autres comptes, le dit dans son journal système
et commence un nouveau fichier. Il ne relit jamais l'ancien, et le supprime la
première fois que **Réglages**, **Accès**, **Clés d'accès** est ouvert au moins trente
jours plus tard. Gardez-en d'abord une copie ailleurs si vous voulez le
regarder. Les clés qu'il contenait doivent être ajoutées de nouveau.

Si « Clés d'accès seules depuis Internet » était activé à ce moment, il le reste : il est gardé
dans un fichier à lui (``access-keys-only``). Personne ne se connecte alors depuis
Internet, puisqu'aucune clé ne peut être lue, et le mot de passe et le code y sont
refusés. Chez vous, le mot de passe fonctionne toujours. Connectez-vous donc chez
vous, puis, au choix :

- désactivez le réglage (**Réglages**, **Accès**, **Clés d'accès**, le mot de passe), ce qui
  rend à Internet son mot de passe et son code ; ou
- ajoutez une nouvelle clé (le réglage reste activé), chez vous, si le nom public
  s'ouvre depuis chez vous : cela commence un nouveau fichier, et depuis Internet
  cette clé permet de se connecter. Si le nom public ne s'ouvre pas depuis chez
  vous, prenez plutôt la première voie : désactivez le réglage, ajoutez la clé
  depuis l'extérieur de la maison avec le mot de passe et le code à usage unique,
  puis réactivez le réglage.

Ou, depuis un terminal du Raspberry Pi, ``sudo mariner reset-passkeys`` supprime
le fichier et le réglage d'un coup (voir `Téléphone perdu`_).

Connexions récentes
-------------------

**Réglages**, **Accès**, **Connexions récentes** liste les dernières choses arrivées à
l'entrée (jusqu'à cinquante mots de passe erronés, clés d'accès refusées et
fermetures, et jusqu'à cinquante de tout le reste) : connexions, mots de passe
erronés, un bon mot de passe envoyé avec un mauvais code, le mot de passe ou le
code à usage unique changé, la connexion fermée depuis Internet, et ce qui
arrive aux :ref:`clés d'accès <Clés d'accès>` (clés utilisées, refusées,
ajoutées ou supprimées). Un mot de passe, un code à usage unique ou les clés
d'accès effacés depuis un terminal du Raspberry Pi sont listés aussi (« Mot de
passe effacé depuis un terminal de l'ordinateur », « Code à usage unique retiré
depuis un terminal de l'ordinateur », « Clés d'accès supprimées depuis un
terminal de l'ordinateur »), avec « Cet ordinateur » (le Raspberry Pi lui-même)
à la place d'une adresse. Des mots de passe erronés, ou des clés refusées,
envoyés l'un après l'autre depuis un même endroit ne font qu'une ligne, avec
leur nombre ; ils sont gardés à part du reste, pour qu'une foule d'entre eux ne
chasse pas la connexion que vous cherchez. Chaque ligne dit quand, et d'où : le
réseau local ou Internet, et l'adresse. Au-dessus de la liste, et dans un
message quand vous vous connectez, Meepearl dit combien de mots de passe erronés
ont été envoyés entre vos deux dernières visites (sans compter vos propres
erreurs juste avant de vous connecter) et, à part, combien de fois le bon mot de
passe est venu avec un mauvais code. Si ce n'était pas vous (un code mal saisi,
ou utilisé une seconde fois : un code ne sert qu'une fois, et le suivant arrive
dans la demi-minute), cela veut dire que quelqu'un d'autre connaît le mot de
passe. Ce qui a été tapé n'est jamais gardé.

Quelques mots de passe erronés depuis Internet sont le lot de tout ce qui est
joignable de là. Beaucoup, ou un seul depuis le réseau local qui n'est pas le
vôtre, méritent un coup d'œil : voir :doc:`internet`.

Se connecter et se déconnecter
------------------------------

Une fois connecté, un navigateur le reste pendant un mois à partir de sa dernière
visite, à travers les redémarrages de Meepearl et du Raspberry Pi. **Réglages**,
**Accès**, **Se déconnecter** met fin pour de bon à la session de ce navigateur : son
cookie ne sert plus à rien ensuite, même copié. Changer le mot de passe
(**Réglages**, **Accès**, **Mot de passe**) demande l'actuel et déconnecte tous les autres
navigateurs : faites-le si un navigateur auquel vous ne faites pas confiance a un
jour été connecté.

Après trois tentatives échouées, la suivante doit attendre : une seconde, puis
deux, quatre, et ainsi de suite jusqu'à trente. Un mot de passe erroné compte,
et une clé d'accès refusée aussi. Le compteur repart de zéro à la première
tentative réussie. Le compteur est tenu pour chaque ordinateur (par son
adresse), pour que les mots de passe erronés d'un autre ne vous fassent pas
attendre. Seuls quelques ordinateurs ont à la fois un compteur à eux ; au-delà,
les autres en partagent un. Là où Meepearl est réglé pour écouter en IPv6, les
ordinateurs d'un même réseau partagent un compteur : un ordinateur peut se
donner autant d'adresses IPv6 qu'il veut.

Ce que le mot de passe ne couvre pas
------------------------------------

Les trancheurs envoient des fichiers et lancent des impressions par le réseau, et
aucun ne sait donner de mot de passe. Leurs deux interfaces ne sont donc **pas**
derrière lui :

- UVtools, sur le port où Meepearl écoute en clair (``/uvtools/...``, port 5000
  sauf réglage contraire sous ``[http]``) ;
- SDCP, que parlent Lychee Slicer et ChiTuBox, sur le port UDP 3000 et le port TCP 3030.

Toute personne de votre réseau peut s'en servir tant qu'elles sont activées, et
ce qui y passe n'est pas chiffré (la page elle-même l'est : voir :doc:`la page
HTTPS <https>`). Désactivez celles que vous n'utilisez pas, sous **Réglages**,
**Fichiers**, **Trancheurs** (Meepearl doit alors être redémarré, ce que la page propose de
faire), ou dans ``config.toml`` :

.. code-block:: toml

   [uvtools]
   enabled = false

   [sdcp]
   enabled = false

Voir :ref:`Impression en réseau` pour ce à quoi sert chaque interface.

Les autres programmes du même Raspberry Pi
------------------------------------------

Un navigateur distingue les sites par leur nom, pas par leur port : le cookie qui
dit que vous êtes connecté à Meepearl est aussi envoyé à la page de tout autre
programme servi par le même Raspberry Pi (la page d'une caméra, un filtre
réseau). Pour qu'un tel programme ne puisse pas s'en servir, la connexion donne
aussi à la page de Meepearl une clé que le navigateur garde pour cette seule page
et qui accompagne chacune de ses requêtes ; le cookie sans la clé n'ouvre rien,
sauf l'aperçu d'un fichier. Dans un navigateur réglé pour ne rien garder, la clé
dure autant que l'onglet : recharger la page redemande le mot de passe.

Un mot de passe perdu
---------------------

Il ne peut pas être relu : on l'efface, et un nouveau est choisi à la visite
suivante. Pour l'effacer, il faut avoir le Raspberry Pi sous la main, et le faire de l'une de ces deux façons.

Depuis un terminal du Raspberry Pi qui fait tourner Meepearl (par SSH, par
exemple) :

.. code-block:: console

   $ sudo mariner reset-password
   The password was cleared (in /var/lib/mariner).
   Meepearl reads /var/lib/mariner.
   Until a new one is chosen, whoever opens Meepearl's page first chooses it. To choose it here instead, run: mariner set-password

- Quand elle a réussi, la commande dit où le mot de passe a été effacé, puis
  quel dossier Meepearl lit, comme ci-dessus. La dernière ligne dit que, tant
  qu'un nouveau mot de passe n'est pas choisi, la première personne qui ouvre la
  page le choisit, et que mariner set-password permet de le choisir ici.
- « No
  password was set (looked in …). » veut dire que ce compte n'en a trouvé aucun
  à effacer. Sauf si la page est fermée (voir plus bas), la commande dit alors
  « Open Meepearl's page to choose one, or run: mariner set-password » (ouvrez la
  page de Meepearl pour en choisir un, ou lancez cette commande) et « If Meepearl
  runs under another account than this one, run this command as that account. »
  (si Meepearl tourne sous un autre compte, lancez la commande avec ce compte).
  Si la page demande toujours de se connecter, Meepearl tourne sous un autre
  compte : pour une installation faite à la main, relancez la commande avec
  votre propre compte, sans ``sudo``.
- « … was left alone » est expliqué dans
  `Quand une commande laisse un dossier intact`_.

La commande efface le mot de passe dans tous les dossiers où Meepearl peut le
garder (voir `Où cela est gardé`_), dit où il a été effacé, puis quel dossier
Meepearl lit. Quand le dossier que Meepearl lit appartient à un autre compte, est
atteint par un lien, ou n'est pas un dossier du tout, la page reste fermée : la
commande le dit et affiche comment y remédier, au lieu de « Until a new one is
chosen… », puisque personne ne peut choisir de mot de passe là. Elle fait de même
quand elle n'a rien trouvé à effacer, à la place de l'invitation à ouvrir la page.

Tant qu'un nouveau n'est pas choisi, la première personne qui ouvre la page le
choisit. Pour le choisir vous-même du même coup, lancez plutôt
``sudo mariner set-password`` : elle remplace le mot de passe, que l'ancien soit
connu ou non.

Sans terminal : éteignez le Raspberry Pi, mettez sa carte microSD dans un autre
ordinateur, et créez un fichier vide nommé ``reset-password`` (ou
``reset-password.txt``) sur la première partition de la carte, la petite, que
tout système affiche (``bootfs``). Remettez la carte et démarrez le Raspberry
Pi : Meepearl efface le mot de passe. Installé comme service, il peut ne pas
avoir le droit d'écrire sur cette partition : il laisse alors le fichier là et
se souvient de lui avoir obéi, et le fichier est ignoré dès lors, jusqu'à ce que
vous le créiez de nouveau. Supprimez-le quand la carte sera de nouveau dans un
ordinateur.

Dans les deux cas, tous les navigateurs sont déconnectés.

Quand une commande laisse un dossier intact
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Les commandes ne regardent pas dans un dossier atteint par un lien ou appartenant
à un autre compte, et n'en suppriment rien. Elles le disent :

.. code-block:: console

   /home/you/.mariner/state was left alone: it belongs to another account.
   If Meepearl's records are there, remove them by hand.
   Everything else was done: only that folder was not touched.

Ce message dit que le dossier a été laissé intact parce qu'il appartient à un
autre compte, de supprimer à la main les fichiers de Meepearl qui s'y trouvent, et
que tout le reste a été fait : seul ce dossier n'a pas été touché.

(« it is reached through a link » à la place de « it belongs to another account »
pour un lien.) Cela n'est dit que du dossier de secours (``~/.mariner/state``).
Pour le dossier que Meepearl lit lui-même, la commande dit plutôt pourquoi sa page
est fermée et que faire, comme plus haut. La dernière ligne est là quand quelque
chose a été fait et que tout le reste s'est bien passé. Là où une commande laisse
un dossier intact, elle se termine en échec (code 1, ce qui ne compte que pour les
scripts), même si tout le reste a été fait. Regardez dans ce dossier. Si les
fichiers de Meepearl s'y trouvent (``password``, ``one-time-code``,
``access-keys``, ``access-keys.unreadable``, ``access-keys-only``,
``session.key``, ``https-key.pem``,
``home_assistant.json``, ``mqtt.json``, ``robots.json``, ``homekit.keys``, ``cameras.json``,
``settings.json``), supprimez-les
à la main : ils peuvent contenir un
mot de passe ou un autre secret. Les autres fichiers qui s'y trouvent
(``sign-ins``, ``signed-out.json``, ``sdcp_history.json``,
``printed_files.json``) ne font aucun mal et peuvent aussi être supprimés. Si c'est un lien que vous avez
fait pour garder les affaires de Meepearl ailleurs, nommez plutôt le vrai dossier
sous ``[state]`` dans ``config.toml`` : Meepearl ne suit pas les liens. Sinon,
supprimez le lien lui-même, pas ce vers quoi il mène : ``rm`` suivi de son nom,
sans ``/`` à la fin (par exemple ``rm /home/you/.mariner/state``).

Une commande qui ne peut pas du tout regarder dans le dossier (ce compte n'en a
pas le droit) dit « This account may not look into the folder Meepearl keeps
things in. » (ce compte n'a pas le droit de regarder dans le dossier où Meepearl
garde ses affaires) et « Nothing was changed. Run this command with sudo. »
(rien n'a été changé ; lancez cette commande avec sudo). Quand un fichier ne peut
pas être supprimé, la commande dit pourquoi et ce qui reste. Elle ajoute « Run
this command with sudo. » seulement quand le refus est une question de droits et
que le compte n'est pas root ; sinon, elle ajoute « Remove it by hand. »
(supprimez-le à la main).

Quand les commandes d'effacement ont supprimé quelque chose du dossier que
Meepearl lit, elles ajoutent une ligne aux :ref:`connexions récentes <Connexions
récentes>` de la page, avec « Cet ordinateur » comme lieu. Si le journal ne
peut pas être lu, il est laissé tel quel et la commande dit « This was not noted
in Meepearl's journal of sign-ins: it could not be read. » (cela n'a pas été noté
dans le journal des connexions de Meepearl : il n'a pas pu être lu).

Réglages
--------

*Réglages*, dans le menu, contient ce qui peut être changé sans ouvrir de
terminal :

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Réglage
     - Ce qu'il fait
   * - Nom affiché pour l'imprimante
     - Affiché en haut de chaque page. Vide, le nom de ``config.toml``
       (``display_name`` sous ``[printer]``) est utilisé.
   * - Modèle de l'imprimante
     - Dit aux trancheurs quelle est cette imprimante, et à la page quels fichiers sont
       prévus pour une autre : voir :doc:`screens`. Non choisi, c'est ce que dit
       ``config.toml`` sous ``[sdcp]`` qui sert.
   * - Liaison avec l'imprimante
     - Par son câble, ou par le réseau pour une imprimante qui le permet, avec son
       adresse et, si elle en a un, son mot de passe : voir :ref:`Imprimantes jointes
       par le réseau`. Montrée et modifiable sur le réseau local seulement.
   * - Faire une pause pour vérifier l'accroche au plateau
     - Met chaque impression lancée par Meepearl en pause une seule fois, au
       début, dans ses supports : voir :doc:`screens`. Désactivé au départ.
   * - Remuer la résine avant chaque impression
     - Le plateau remue la résine avant chaque impression lancée depuis la page, sur le
       réseau local, pendant le nombre de minutes que vous choisissez. Seulement sur une
       imprimante reliée par son câble. Désactivé au départ : voir :ref:`help-stir-first`.
   * - UVtools
     - Sert les adresses auxquelles UVtools envoie ses fichiers et ses
       commandes. Prend effet au prochain démarrage de Meepearl.
   * - Lychee et ChiTuBox (SDCP)
     - Répond à la découverte de Lychee Slicer et de ChiTuBox et prend leurs fichiers et leurs
       commandes. Prend effet au prochain démarrage de Meepearl.
   * - Ne pas demander quand l'imprimante ne répond pas
     - Remplacer ou supprimer un fichier quand l'imprimante est muette demande
       normalement si elle est éteinte, parce qu'une imprimante muette ne peut
       pas dire si elle imprime ce fichier. Avec ce réglage activé, Meepearl
       continue comme si vous aviez répondu oui. Un fichier qu'une imprimante
       qui, *elle*, répond est en train d'imprimer reste protégé.

Ce qui est changé ici passe avant ce que dit ``config.toml``. La page a aussi ses
propres onglets pour l'entretien, les équipements (Home Assistant, Maison d'Apple,
MQTT, robots et caméras), les résines et l'apparence : voir :doc:`screens`. Les
autres réglages de :doc:`configuration` se règlent dans ``config.toml`` seulement.

Là où Meepearl est installé comme service, *Redémarrer Meepearl* l'arrête et le
service le relance ; une impression en cours continue, un fichier en cours
d'envoi est perdu. Lancé à la main ou dans un conteneur, redémarrez-le de la
façon dont il a été lancé.

Réglages dans des fichiers séparés
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Là où le paquet est installé, Meepearl lit les fichiers nommés ``*.toml`` dans
``/etc/mariner/config.d`` après ``/etc/mariner/config.toml``, dans l'ordre de
leurs noms (``10-name.toml`` avant ``20-other.toml`` ; l'ordre est celui des
caractères, donc commencez chaque nom par deux chiffres : ``9-x.toml`` viendrait
après ``10-name.toml``). Chacun ne change que ce qu'il règle : une table qu'il
nomme est changée clé par clé, une liste qu'il règle remplace la liste d'avant, et
le dernier fichier l'emporte là où deux règlent la même clé. Par exemple
``/etc/mariner/config.d/10-name.toml`` :

.. code-block:: toml

   [http]
   port = 5000
   max_upload_size_mb = 4096

Rien d'autre dans ``config.toml`` ne change. Le service et les commandes
``sudo mariner ...`` les lisent de la même façon ; un Meepearl lancé à la main
avec un ``config.toml`` à lui (dans le dossier d'où il est lancé, ou dans
``~/.mariner``) ne lit aucun fichier de ce dossier.

Un fichier n'est lu que si c'est un fichier ordinaire (pas un lien), qu'il
appartient à root et qu'aucun autre compte ne peut y écrire ; le dossier doit aussi appartenir à root, et être fermé en écriture aux autres comptes. Les fichiers dont le
nom ne se termine pas par ``.toml`` ou commence par un point
(``10-name.toml.dpkg-old``, ``.draft.toml``) sont laissés de côté sans un mot. Un
fichier qui n'est pas lu pour une autre raison n'arrête pas Meepearl, qui démarre
avec le reste, et la raison est dite dans une ligne comme
« /etc/mariner/config.d/10-name.toml is not read: it does not belong to root »
(ce fichier n'est pas lu : il n'appartient pas à root) : dans le journal au
démarrage, sur une ligne qui commence par « Configuration: »
(``journalctl -u mariner3d``), et avant la sortie de chaque commande
``mariner``. Le paquet crée le dossier et n'y met aucun fichier, si bien qu'une
mise à jour du paquet ne pose jamais de question sur ces fichiers ; désinstaller
le paquet laisse ceux que vous avez ajoutés, à vous de les supprimer.

Sauvegarder les réglages et les remettre en place
-------------------------------------------------

Ce qui a été réglé depuis la page peut être sauvegardé dans un seul fichier,
puis remis plus tard : sur une autre carte, ou après une erreur. Les deux se
font dans **Réglages**, **Ordinateur**, sous **Sauvegarde des réglages**, par qui est
connecté, depuis le réseau local seulement. **Sauvegarder les réglages** donne un fichier nommé
comme ``meepearl-2026-12-29.json``. Pour le remettre, appuyez sur
**Remettre une sauvegarde** et choisissez ce fichier.

Ce que contient le fichier
~~~~~~~~~~~~~~~~~~~~~~~~~~

- les réglages changés depuis la page : le nom et le modèle de l'imprimante, la
  façon dont Meepearl la joint, sans son mot de passe, et les cases que vous
  avez cochées ;
- les modèles d'imprimante que vous avez ajoutés ;
- vos résines, et celle qui est dans la cuve ;
- l'entretien : quand une pièce a été changée, au bout de combien vous le
  rappeler, et combien de temps la ventilation a tourné ;
- le lien avec Home Assistant, sans son jeton ;
- le lien avec MQTT, sans son mot de passe ;
- les robots, sans leurs clés ;
- les caméras, et les réglages du timelapse ;
- l'historique des impressions, combien de fois chaque fichier a été imprimé, et
  les compteurs d'usure. Une impression qui n'est pas finie n'y est pas, ni les
  plus anciennes quand il y en a trop pour un seul fichier. Rien de tout cela n'est dans le fichier quand l'historique n'est pas gardé, ou l'est à
  un autre endroit (``[sdcp] history_enabled`` et ``history_path``, voir
  :doc:`configuration`).

Ce qui n'y est jamais
~~~~~~~~~~~~~~~~~~~~~

- le mot de passe de la page, les clés d'accès, le code à usage unique et la clé
  qui signe qui est connecté ;
- le jeton de Home Assistant, le mot de passe de MQTT, les clés des robots et le
  mot de passe de l'imprimante ;
- ce qui jumelle un iPhone dans l'application Maison d'Apple : sur une nouvelle
  carte, montrez l'imprimante dans Maison et jumelez-la de nouveau ;
- le journal des connexions ;
- ``config.toml`` et les autres fichiers de ``/etc/mariner`` ;
- les fichiers à imprimer et les vidéos de timelapse ;
- l'apparence de la page, que chaque navigateur garde pour lui.

Ce que fait la remise en place
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Chaque partie présente dans le fichier prend la place de ce qui est là. Elle ne
s'y ajoute pas : l'historique des impressions est remplacé lui aussi, et les
vidéos de timelapse des impressions qui n'y sont pas sont supprimées. C'est tout
ou rien : quand le fichier est refusé, rien n'est changé.

Un mot de passe, un jeton ou une clé déjà présents ici restent, quand ils vont
encore avec ce qui est remis : la même adresse, par exemple. Sinon, la page dit
ce qui est à saisir de nouveau :

- le mot de passe de l'imprimante, pour une imprimante jointe par le réseau ;
- le jeton de Home Assistant : le lien est coupé tant que vous ne l'avez pas
  saisi ;
- le mot de passe de MQTT : le lien est coupé tant que vous ne l'avez pas
  saisi ;
- la clé d'un robot : il n'est plus appelé après une impression tant que vous ne
  l'avez pas choisi à nouveau ;
- une caméra dont l'adresse portait après ``?`` quelque chose qui peut être un
  mot de passe. Elle est laissée de côté, et est à régler de nouveau.

Installé comme service, Meepearl s'arrête ensuite et est relancé tout seul.
Lancé à la main ou dans un conteneur, relancez-le comme il a été lancé.

Quand elle est refusée
~~~~~~~~~~~~~~~~~~~~~~

La remise en place attend que rien ne soit en cours. Elle est refusée pendant
qu'une impression est en cours ou attend, qu'un fichier est envoyé à
l'imprimante, que le plateau bouge, que le chauffage est allumé ou qu'un robot
travaille, et pendant une mise à jour de Meepearl. Une imprimante qui ne répond
pas ne l'empêche pas, sauf si elle imprimait la dernière fois qu'elle a donné de
ses nouvelles.

Un fichier est aussi refusé quand ce n'est pas une sauvegarde de Meepearl, quand
il dépasse 500 ko, quand une de ses parties ne peut pas être reprise, ou quand un
Meepearl plus récent l'a écrit : mettez d'abord celui-ci à jour.

.. warning::

   Gardez le fichier en lieu sûr. Il ne contient ni mot de passe, ni jeton, ni
   clé parmi ceux cités plus haut, mais il dit des noms, des adresses et
   l'historique de vos impressions. Ce qu'une adresse porte avant un ``?`` est
   gardé tel quel.

Où cela est gardé
-----------------

Dans le *dossier d'état*, ``/var/lib/mariner`` sauf si ``directory`` sous
``[state]`` dans ``config.toml`` en nomme un autre. Il appartient au compte sous
lequel Meepearl tourne et aucun autre compte ne peut le lire. Installé comme
service, Meepearl et les commandes ``sudo mariner ...`` lisent
``/etc/mariner/config.toml``, puis les fichiers de ``/etc/mariner/config.d``, et rien
d'autre ; lancé à la main, le premier trouvé de
``./config.toml``, ``~/.mariner/config.toml`` et ``/etc/mariner/config.toml``.

Meepearl n'utilise **qu'un** dossier, le dossier que Meepearl lit : ce dossier
d'état ou, quand le dossier d'état n'existe pas et ne peut pas être créé (Meepearl
lancé à la main, sans droit sur ``/var/lib``), le dossier de secours,
``~/.mariner/state``, dans le dossier personnel du compte sous lequel il tourne.
Le dossier de secours n'est utilisé que lorsque Meepearl est lancé à la main,
jamais par le service installé depuis le paquet ni par les commandes qui agissent
pour lui : un dossier qui existe mais que Meepearl ne peut pas utiliser n'est pas
abandonné pour lui (voir plus bas). Un dossier atteint par un lien, ou qui
appartient à un autre compte, n'est pas utilisé non plus : Meepearl ne suit pas le
lien, sa page reste fermée, et le mot de passe et les réglages ne sont lus dans
aucun autre dossier en attendant. Les commandes du terminal (``set-password``,
``set-code``, ``reset-password``, ``reset-code`` et ``reset-passkeys``)
suivent la même règle : elles écrivent là où Meepearl lit, et disent de quel
dossier il s'agit, dans une ligne comme « Meepearl reads /var/lib/mariner. »
Chacune supprime aussi, dans l'autre des deux dossiers, ce qu'un passage
précédent y a laissé sous les mêmes noms (``set-password`` un ancien ``password``
et ``session.key``, ``set-code`` un ancien ``one-time-code``, les commandes
d'effacement tout ce qu'elles effacent). Le dossier que Meepearl lit contient :

- ``password`` : le condensat du mot de passe ;
- ``session.key`` : la clé qui signe le cookie de la personne connectée.
  Supprimez-la et redémarrez Meepearl pour déconnecter tout le monde ;
- ``https-key.pem`` et ``https-certificate.pem`` : la clé et le certificat que
  Meepearl a faits pour son propre HTTPS (voir :doc:`https`). La clé est aussi
  secrète que le mot de passe ;
- ``signed-out.json`` : les sessions dont on s'est déconnecté, jusqu'au moment où elles se seraient terminées d'elles-mêmes ;
- ``settings.json`` : les réglages changés depuis la page, avec le mot de passe de
  l'imprimante s'il lui en a été donné un. Supprimez-le pour revenir à ``config.toml`` seul ;
- ``printer_models.json`` : les modèles d'imprimantes ajoutés depuis la page
  (voir :doc:`supported-printers`) ;
- ``home_assistant.json`` : le lien avec Home Assistant, avec son jeton (voir
  :doc:`home-assistant`) : il est aussi secret que le mot de passe ;
- ``homekit.json`` : si l'imprimante est montrée dans l'application Maison d'Apple, et
  ``homekit.keys``, ce qui prouve qu'un iPhone est appairé (voir :doc:`homekit`) : aussi secret
  que le mot de passe ;
- ``mqtt.json`` : le lien avec MQTT, avec son mot de passe (voir :doc:`mqtt`) ;
- ``robots.json`` : les robots, avec leurs clés (voir :doc:`robots`) ;
- ``cameras.json`` : les caméras (voir :doc:`cameras`), avec le mot de passe qu'une
  adresse peut contenir ;
- ``timelapse.json`` et le dossier ``timelapse`` : la caméra choisie pour le
  timelapse, les vidéos, et les images de celles qui restent à faire (voir
  :doc:`cameras`) ;
- ``heating`` : la prise du chauffage à éteindre une fois l'impression finie. Il
  n'est là que tant qu'il y en a une ;
- ``one-time-code`` : le secret du code à usage unique, avec le dernier code qui
  a servi et le nombre de codes erronés. Quiconque le lit peut fabriquer les
  codes : il est aussi secret que le mot de passe ;
- ``access-keys`` : les clés d'accès, avec ce dont Meepearl a besoin pour les
  vérifier et rien qui pourrait se connecter à leur place (voir :ref:`Clés d'accès`).
  ``access-keys.unreadable`` est le même fichier mis de côté quand Meepearl n'a pas
  pu l'utiliser, jusqu'à ce que trente jours aient passé ;
- ``access-keys-only`` : présent quand « Clés d'accès seules depuis Internet » est activé,
  et absent quand il est désactivé ;
- ``sign-ins`` : le journal des connexions et des tentatives ;
- ``sdcp_history.json`` : les impressions montrées au trancheur comme tâches
  passées et sur la page ;
- ``waiting`` : le nom de l'impression programmée, ou qui attend la bonne
  température ou que la résine soit remuée, s'il y en a une ;
- ``resins.json`` : les résines ajoutées, et celle qui est dans la cuve ;
- ``upkeep.json`` : quand le film, l'écran et le filtre ont été changés, après combien le
  rappeler, et combien de temps la ventilation a tourné ;
- ``wear.json`` : les couches imprimées, et combien de temps l'écran a été allumé ;
- ``printed_files.json`` : combien de fois chaque fichier a été imprimé, et avec quel
  résultat ;
- ``reset-seen`` : quel fichier ``reset-password`` de la première partition de la
  carte a déjà été suivi, quand Meepearl n'a pas pu le supprimer ;
- ``update-answer`` : la dernière réponse de Meepearl au service qui installe les
  mises à jour.

Gardez ce dossier quand vous déplacez une installation ; dans Docker, c'est un
volume.
Pour ne porter sur une autre carte que ce qui a été réglé depuis la page, voir
`Sauvegarder les réglages et les remettre en place`_.

Une copie de ce dossier est une porte d'entrée : avec ``session.key``, une
session peut être fabriquée sans connaître le mot de passe. Gardez les
sauvegardes et les images de la carte microSD là où vous garderiez le mot de
passe. Si une copie a pu tomber entre de mauvaises mains, changez le mot de
passe (depuis la page ou avec ``mariner set-password``) : Meepearl fabrique alors
une nouvelle clé de session (``session.key``) et toute session faite avec
l'ancienne est refusée. Ce dossier ne contient pas que le mot de passe : configurez
un nouveau code à usage unique, supprimez les clés d'accès que vous ne reconnaissez
pas, remplacez le jeton de Home Assistant et les mots de passe du courtier MQTT, des
caméras et de l'imprimante, retirez l'imprimante de l'application Maison et montrez-l'y de
nouveau (**Retirer de Maison**, puis **Montrer dans Maison** : cela fait de nouvelles
clés), supprimez ``https-certificate.pem`` et ``https-key.pem`` pour que
d'autres soient faits au prochain démarrage (un certificat à vous se redemande à
celui qui l'a délivré), et remplacez le mot de passe ou la clé de votre fournisseur
DNS si le script d'installation en a reçu un : il est gardé ailleurs sur la carte.

Si Meepearl ne peut pas utiliser ce dossier, ou le mot de passe qui s'y trouve
(ils appartiennent à un autre compte, après une copie faite avec ``root`` ou un
montage Docker ; le dossier a été déplacé ; ou, au démarrage de Meepearl, la
carte microSD (ou le support qui porte ce dossier) est en lecture seule), il ne
se rabat pas sur « pas encore de mot de passe » : sa page dit qu'elle ne peut
pas s'ouvrir et ne laisse entrer personne, et les interfaces des trancheurs
restent éteintes, jusqu'à ce que le dossier soit remis en ordre et Meepearl
redémarré. Le journal système (``journalctl -u mariner3d``) nomme le dossier.
Une carte ou un support qui passe en lecture seule pendant que Meepearl tourne ne
ferme pas la page — on peut toujours suivre et arrêter une impression — mais
plus rien ne peut être gardé : enregistrer un réglage ou changer le mot de passe
le dit. Par exemple :

.. code-block:: console

   $ sudo chown -R mariner:mariner /var/lib/mariner
   $ sudo chmod 700 /var/lib/mariner
   $ sudo systemctl restart mariner3d

Le service peut écrire sous ``/var/lib/mariner`` et ``/var/cache/mariner`` et lit
les dossiers personnels des utilisateurs sans y écrire. Il ne peut pas acquérir de
droits qu'il n'avait pas au démarrage (``NoNewPrivileges``) : éteindre le
Raspberry Pi depuis la page passe par les droits donnés au compte de Meepearl, pas par un appel à ``sudo``. Si vous réglez ``files_directory``, ``spool_directory`` ou le
dossier d'état sous ``/home``, autorisez-le avec un fichier complémentaire
(``sudo systemctl edit mariner3d``) :

.. code-block:: ini

   [Service]
   ReadWritePaths=/home/me/prints

Depuis un script
----------------

Un script se connecte comme le fait la page, et garde le cookie qu'on lui donne :

.. code-block:: console

   $ curl -s --cacert mariner.pem -c jar https://printer.local:5443/api/csrf_token
   {"csrf_token":"IjM4..."}
   $ curl -s --cacert mariner.pem -b jar -c jar -H 'X-CSRFToken: IjM4...' \
         -H 'Content-Type: application/json' \
         -d '{"password":"correct horse battery"}' \
         https://printer.local:5443/api/auth/login
   {"csrf_token":"ImE1...","page_key":"u3Jk...","success":true}
   $ curl -s --cacert mariner.pem -b jar -H 'X-Mariner-Key: u3Jk...' \
         https://printer.local:5443/api/print_status

``mariner.pem`` est le certificat de Meepearl, copié comme le dit :doc:`la page
HTTPS <https>`. La réponse à la connexion porte la clé à envoyer avec chaque
requête à partir de là (``X-Mariner-Key``), et le jeton à envoyer avec celles qui
changent quelque chose (``X-CSRFToken``). Sans le cookie et la clé ensemble, les
adresses de la page répondent ``401`` avec le code ``login_required``, ou
``password_not_set`` quand aucun mot de passe n'a encore été choisi. Autres
réponses auxquelles un script doit s'attendre : ``429`` ``too_many_attempts``
après des mots de passe erronés, avec le nombre de secondes à attendre dans
``Retry-After`` ; ``503`` ``state_unavailable`` tant que Meepearl ne peut pas
utiliser son dossier d'état ; ``500`` ``state_not_written`` quand un mot de passe
ou un réglage n'a pas pu y être gardé.
