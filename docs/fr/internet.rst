Réseau local et Internet
========================

Meepearl est fait pour le réseau d'une maison ou d'un atelier. S'il doit tout de
même être joint depuis Internet, par un port que votre box Internet (le routeur)
redirige vers lui, une partie de ce qu'il fait reste réservée au réseau local.

.. warning::

   Être joignable depuis Internet est nouveau dans cette version, et n'a été
   essayé que sur peu d'installations. Un VPN reste le moyen le plus sûr de
   joindre Meepearl de l'extérieur. Si vous redirigez tout de même un port :

   - redirigez **le port HTTPS seul** (5443 sur le Raspberry Pi). Jamais le port
     en clair (5000), ni celui de SDCP (3030) : ils sont réservés au réseau
     local ;
   - configurez d'abord le code à usage unique, depuis le réseau local (voir
     plus bas) ;
   - lisez `Quand Internet passe pour le réseau local`_ : avec certaines box, et
     chez certains fournisseurs d'accès, des inconnus passent pour des
     ordinateurs de la maison ;
   - gardez l'horloge du Raspberry Pi à l'heure (elle l'est, sur un Raspberry Pi
     qui accède à Internet) : le code à usage unique en dépend ;
   - gardez le système lui-même à jour, pas seulement Meepearl : ``sudo apt
     update``, puis ``sudo apt full-upgrade``. Le paquet
     ``unattended-upgrades`` (``sudo apt install unattended-upgrades``) installe
     tout seul les corrections de sécurité.

Ce qui est réservé au réseau local
----------------------------------

- **Ce qui sert les trancheurs** : les adresses d'UVtools (``/uvtools/…``), SDCP
  (son port, et la réponse à un trancheur qui cherche des imprimantes). Les
  trancheurs ne donnent pas de mot de passe ; depuis Internet, ils seraient
  ouverts à n'importe qui.
- **Éteindre ou redémarrer le Raspberry Pi** (``/api/host/shutdown`` et
  ``/api/host/reboot``), même une fois connecté. ``host_commands = true`` sous
  ``[internet]`` l'autorise.
- **Le rapport de diagnostic** (``/api/diagnostics``), même une fois connecté : il
  dit ce que sont l'imprimante et l'ordinateur.
- **Sauvegarder les réglages et les remettre en place** (``/api/backup``), même
  une fois connecté : le fichier dit des noms, des adresses et l'historique des
  impressions (voir :ref:`Sauvegarder les réglages et les remettre en place`).
- **Le lien avec Home Assistant** (``/api/home_assistant``), même une fois connecté :
  il fait parler Meepearl à un autre ordinateur. Le chauffage et la ventilation qui y sont
  configurés se commandent depuis la page d'accueil pour qui est connecté, depuis
  Internet aussi : y allumer le chauffage demande alors une confirmation (voir
  :doc:`home-assistant`).
- **Le lien avec HomeKit** (``/api/homekit``), même une fois connecté : il montre le code qui
  appaire un iPhone (voir :doc:`homekit`).
- **Le lien avec MQTT** (``/api/mqtt``), même une fois connecté : lui aussi fait parler
  Meepearl à un autre ordinateur (voir :doc:`mqtt`).
- **Programmer une impression**, ou la faire attendre la bonne température : l'imprimante se
  lancerait sans personne à côté. Cette demande-là reçoit le code ``wait_local_only``, et le
  journal n'en dit rien.
- **Faire bouger le plateau** (``/api/plate``), même une fois connecté : il n'y aurait personne à
  côté de l'imprimante (voir :ref:`help-plate`). Faire remuer la résine avant une
  impression, ou lancer celle qui attend que la résine soit remuée, reçoit le code
  ``stir_local_only`` (voir :ref:`help-stir-first`).
- **Demander quelque chose à un robot**, et en régler un (``/api/robots``), même une fois
  connecté : il n'y aurait personne pour voir que la voie est libre (voir :doc:`robots`).
- **L'ajout et le retrait des caméras** (``/api/cameras/settings``), même une fois
  connecté : Meepearl interroge ensuite les adresses qu'on lui a données. Leurs images
  sont montrées à qui est connecté, depuis Internet aussi (voir :doc:`cameras`).
- **La mise à jour de Meepearl** depuis sa page, même une fois connecté. Cette demande-là
  reçoit le code ``update_local_only``, et le journal n'en dit rien (voir :ref:`Mettre à jour
  depuis la page`).
- **La façon dont Meepearl joint l'imprimante**, même une fois connecté : depuis Internet,
  elle n'est ni montrée ni modifiable, et le journal n'en dit rien (voir :doc:`screens`).

Depuis une adresse qui n'est pas locale, ces demandes reçoivent pour réponse
``403`` avec le code ``local_network_only`` (pour un fichier, avant que la
moindre partie en soit reçue), et le journal dit qui a été refusé. La page
elle-même, et tout le reste de ce qu'elle fait une fois connecté, reçoivent la
même réponse que sur le réseau local.

Sur une installation faite avec le paquet ``.deb`` ou ``.rpm``, les boutons
« Éteindre » et « Redémarrer » s'appuient sur ``polkit``, qui donne au compte
sous lequel Meepearl tourne le droit d'arrêter et de redémarrer le Raspberry Pi. Avec
le ``.deb``, il lui donne aussi le droit de lancer la mise à jour de Meepearl (voir
:ref:`Mettre à jour depuis la page`), et rien d'autre. Il est installé avec le paquet (le paquet de Meepearl recommande
``polkitd``, au sens d'apt : il est installé avec lui, sauf si l'installation des
paquets recommandés a été désactivée). Là où il
manque, ou quand le Raspberry Pi n'accepte pas la commande, la page dit
« L'ordinateur qui fait tourner Meepearl n'a pas accepté la commande. » (Meepearl
n'a peut-être pas le droit de l'arrêter ni de le redémarrer) et le journal en
donne la raison ; voir :doc:`troubleshooting`.

Le Raspberry Pi s'arrête ou redémarre alors tout de suite : les autres sessions
ouvertes sur lui, une connexion ssh comprise, sont fermées sans avertissement.
Pour retirer ce droit à Meepearl, créez le fichier
``/etc/polkit-1/rules.d/10-mariner3d-refused.rules`` avec les lignes ci-dessous
(``sudo nano /etc/polkit-1/rules.d/10-mariner3d-refused.rules``, collez-les,
enregistrez). Il est lu avant la règle que livre le paquet, et les deux boutons
sont de nouveau refusés, aussitôt :

.. code-block:: javascript

   polkit.addRule(function(action, subject) {
       var refused = [
           "org.freedesktop.login1.power-off",
           "org.freedesktop.login1.power-off-multiple-sessions",
           "org.freedesktop.login1.reboot",
           "org.freedesktop.login1.reboot-multiple-sessions"
       ];
       if (subject.user == "mariner" && refused.indexOf(action.id) >= 0) {
           return polkit.Result.NO;
       }
   });

Se connecter depuis Internet
----------------------------

- **Le mot de passe ne se choisit pas depuis là.** Sur un Meepearl qui n'en a pas
  encore, un visiteur venu d'Internet est refusé (``local_network_only``) :
  choisissez-le depuis le réseau local, ou avec ``sudo mariner set-password``.
- **Une clé d'accès remplace le mot de passe et le code à usage unique.** Là où
  la page est ouverte à son nom public, **Utiliser une clé d'accès**
  connecte avec le verrou du téléphone ou de l'ordinateur, et cela fonctionne
  même là où aucun code à usage unique n'est configuré. Pour en ajouter une,
  voir :ref:`Clés d'accès`.
- **Un code à usage unique est demandé en plus du mot de passe.** Six chiffres
  que donne une application du téléphone et qui changent toutes les trente
  secondes (toute application qui parle TOTP : Aegis, FreeOTP, Google
  Authenticator…). Un mot de passe deviné, ou lu quelque part, n'ouvre rien sans
  le téléphone. Tant qu'aucun code n'est configuré, aucun mot de passe ne
  connecte depuis Internet (``403`` ``code_not_set``) ; une clé d'accès, si. Le
  code se configure, et se retire, depuis le réseau local seulement, par une personne
  connectée, dans les réglages de la page (« Code à usage unique ») : la page
  donne une clé à taper dans l'application, ou un lien qui l'ouvre sur le
  téléphone, puis demande un premier code pour vérifier que le téléphone l'a bien
  pris. Un code ne sert qu'une fois. Il est envoyé à ``/api/auth/login`` sous le
  nom ``code``, à côté de ``password`` ; on ne dit pas lequel des deux était
  faux.
- **Être connecté chez soi ne suffit pas dehors.** Sur le réseau local, le mot
  de passe suffit ; une session ouverte ainsi se voit demander de se connecter de
  nouveau, avec le code, dès qu'elle arrive d'Internet (un téléphone qui quitte la maison, un
  cookie qui a été copié). Une session ouverte avec le code, ou avec une clé
  d'accès, tient partout, avec trois exceptions : une session ouverte avec une
  clé supprimée depuis, ou avec un code remplacé ou retiré depuis, n'obtient plus
  de réponse depuis Internet ; et activer « Clés d'accès seules depuis Internet »
  met fin, pour de bon, à toutes les sessions ouvertes depuis Internet avec le
  code : elles n'y obtiennent plus de réponse, même une fois le réglage
  désactivé (connectez-vous de nouveau).
- **La page ne propose pas ce qui serait refusé** : vue d'Internet, la partie
  « Ordinateur » des réglages dit que l'ordinateur s'arrête ou redémarre
  uniquement depuis le réseau local.
- **Les mots de passe erronés venus d'Internet sont comptés ensemble**, de
  quelque adresse qu'ils viennent, de même que les clés d'accès refusées. À 20 en
  une heure, la connexion depuis Internet est fermée jusqu'à ce que le plus
  ancien date d'une heure (``429`` ``sign_in_closed``, et une ligne dans le
  journal), avec une clé d'accès comme avec un mot de passe. Le bouton **Se
  connecter avec une clé d'accès** dit alors « Trop de connexions refusées depuis
  Internet : la connexion y est fermée pour l'instant. Réessayez plus tard, ou
  connectez-vous depuis le réseau local. » ; le formulaire du mot de passe dit
  que la connexion y est fermée pendant tant de minutes, et qu'elle reste
  possible depuis le réseau local. Quiconque est déjà connecté le reste, et la
  connexion depuis le réseau local continue comme avant, avec ses propres
  compteurs : un inconnu peut vous empêcher de vous connecter de l'extérieur
  pendant un moment, jamais chez vous. Ces compteurs sont oubliés au redémarrage
  de Meepearl.
- **Un bon mot de passe avec un mauvais code est compté à part, et gardé.** Sauf
  si c'était vous (un code mal saisi, ou utilisé une seconde fois : un code ne
  sert qu'une fois), cela veut dire que quelqu'un a le mot de passe et cherche le
  code. L'inconnu reçoit la réponse qu'on fait à un mauvais mot de passe ; la
  liste « Connexions récentes » dit la vérité. Après dix de ces échecs sans
  connexion entre-temps (se connecter avec une clé d'accès depuis Internet ne
  compte pas), la connexion depuis Internet est fermée (``403`` ``code_locked``)
  jusqu'à ce que quelqu'un se connecte depuis le réseau local, ou que le mot de
  passe soit remplacé autrement que depuis Internet (changé dans la page chez
  vous, choisi depuis un terminal, ou choisi de nouveau après
  ``reset-password``), ou qu'un nouveau code soit configuré depuis un terminal
  (``reset-code`` puis ``set-code``). Si les mauvais codes n'étaient pas les
  vôtres, changez le mot de passe : quelqu'un d'autre le connaît. Une clé d'accès
  connecte encore tant que la connexion est fermée de cette façon (pas quand
  elle l'est par vingt connexions échouées en une heure, plus haut). Téléphone
  perdu ou changé : voir :doc:`password-and-settings`.
- **Clés d'accès seules depuis Internet.** Une case à cocher dans les réglages de
  la page (**Réglages**, **Accès**, **Clés d'accès**) qui fait que Meepearl refuse le mot de
  passe et le code à usage unique depuis Internet, quiconque les tape : seules
  les clés d'accès y connectent. Sur le réseau local, le mot de passe fonctionne
  toujours. Les navigateurs connectés depuis Internet avec le mot de passe et le
  code y sont déconnectés pour de bon quand la case est cochée (sur le réseau
  local, ils restent connectés : pour les y déconnecter aussi, changez le mot de
  passe) ; la décocher permet de nouveau au mot de passe et au code de
  connecter, mais ne ramène aucune session antérieure. Voir
  :ref:`Clés d'accès seules depuis Internet` avant de l'activer.

Son nom et son certificat
-------------------------

.. code-block:: toml

   [internet]
   public_name = "printer.example.org"
   public_port = 443

   [https]
   # Copies that Meepearl's account can read: see "A certificate of your own"
   # in the page about HTTPS.
   certificate = "/etc/mariner/printer.example.org.fullchain.pem"
   key = "/etc/mariner/printer.example.org.privkey.pem"

Le commentaire de ce bloc dit : des copies que le compte de Meepearl peut lire ;
voir « Votre propre certificat » dans la page sur HTTPS.

- ``public_name`` est le nom que Meepearl a sur Internet. Meepearl répond à ce nom
  sans avoir à l'ajouter sous ``allowed_hosts``.
- ``public_port`` est le port sur lequel la box écoute, quand ce n'est pas celui
  vers lequel elle transmet (443 à l'extérieur, 5443 sur le Raspberry Pi, par
  exemple ; 443 est ce que dit l'exemple ci-dessus, et ce qui est pris quand le
  réglage est omis). Demandée en clair sous son nom public, la page est renvoyée
  vers ce port. Il fait aussi partie de l'adresse à laquelle les clés d'accès
  sont créées : avec ``public_port = 8443``, ouvrez la page à
  ``https://printer.example.org:8443`` pour ajouter une clé. Avec 443, le port ne
  s'écrit pas. Le port sur lequel Meepearl sert lui-même le HTTPS (``port`` sous
  ``[https]``, 5443 sauf réglage, ce qui donne
  ``https://printer.example.org:5443``) convient aussi pour ajouter une clé, là
  où il est joignable. Une clé créée alors que la page était ouverte à ce nom,
  mais avec un autre port, est refusée, et la page dit « La clé d'accès a été créée à une autre
  adresse que celle que Meepearl attend : son nom public, avec le port réglé dans
  public_port. Ouvrez la page à cette adresse, ou réglez public_port, sous
  [internet] dans la configuration de Meepearl, sur le port qu'écoute le routeur,
  redémarrez Meepearl, puis recommencez. » Certaines box ne répondent pas à un
  ordinateur de la maison qui appelle le nom public de la maison : depuis chez
  vous, l'adresse peut ne pas s'ouvrir même quand elle est juste, et la clé
  s'ajoute alors depuis l'extérieur de la maison (un téléphone en données
  mobiles, connecté avec le mot de passe et le code à usage unique, qu'il faut
  configurer d'abord). Derrière un relais qui chiffre devant Meepearl, les clés
  sont créées et utilisées à l'adresse que le navigateur affiche, qui est celle
  que fabrique ``public_port`` ; le relais doit transmettre à Meepearl le nom
  public tel que le navigateur l'a donné (``proxy_set_header Host $http_host;``
  pour nginx), sinon les clés ne sont pas proposées.
- Le certificat d'un nom public vient d'une autorité (Let's Encrypt et ses
  semblables) et est renouvelé tous les deux mois environ par un programme prévu pour cela.
  Meepearl relit les deux fichiers à quelques secondes d'intervalle et prend un
  certificat renouvelé sans être redémarré : les pages qui sont ouvertes restent
  ouvertes. Une paire inutilisable (écrite à moitié, une clé qui n'est pas celle
  du certificat) est signalée une fois dans le journal, et celle qui est en
  service est gardée. Le compte de Meepearl doit pouvoir lire les deux fichiers :
  voir :doc:`la page HTTPS <https>`, « Votre propre certificat », pour ce que le
  programme habituel (certbot) laisse à faire de ce côté. Le script d'installation
  peut aussi en obtenir un et le renouveler tout seul : voir
  `Un certificat de Let's Encrypt`_.

Un certificat de Let's Encrypt
------------------------------

Un certificat que les navigateurs acceptent sans avertissement, pour le nom par
lequel vous joignez Meepearl depuis Internet : c'est à cela qu'il sert. C'est
facultatif. Sans lui, Meepearl garde son propre certificat, qui fonctionne, avec
l'avertissement la première fois (voir :doc:`https`).

**Ce qu'il vous faut**

- un nom à vous (un domaine, ou un sous-domaine tel que
  ``printer.example.org``) dont le DNS est tenu chez BookMyName, ou chez un autre
  fournisseur que lego connaît (voir `Un autre fournisseur DNS`_). Pour joindre
  Meepearl depuis Internet, il a un enregistrement qui pointe vers l'adresse publique de
  votre domicile ; pour ne l'utiliser que chez vous, il n'en faut pas (voir
  :ref:`Ce qu'il faut pour une clé d'accès`). Garder cet
  enregistrement à jour quand l'adresse de votre domicile change n'est pas ce que
  fait Meepearl ;
- Debian 13 (trixie), ou une version de Raspberry Pi OS qui en est issue ;
- le mot de passe de Meepearl déjà choisi (``sudo mariner3d-setup-pi``, ou
  ``--only password``).

**La commande**

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only certificate --domain printer.example.org

Cette partie n'est jamais faite si vous ne la demandez pas. Elle a besoin d'un
terminal (par ssh, une session ordinaire en est un ; quand la commande est donnée
à ``ssh``, ajoutez ``-t``). Les options :

- ``--add-backports`` : permet au script d'ajouter la source ``trixie-backports``
  de Debian, dans ``/etc/apt/sources.list.d/mariner3d-backports.sources``, et
  d'y installer lego, lego seul. Sans elle, et là où lego 4.25.2 ou plus récent
  n'est pas installé, le script s'arrête, le dit, et n'a rien changé ;
- ``--email`` : une adresse e-mail donnée à Let's Encrypt avec le compte. Elle est
  facultative ;
- ``--dns-provider`` : l'endroit où le nom est tenu, comme lego le nomme. C'est
  ``bookmyname`` quand l'option est omise ;
- ``--dry-run`` : dit ce qui serait fait, ne demande rien et ne change rien.

**Ce qu'elle fait**, dans cet ordre :

#. Elle vérifie tout ce qu'elle peut avant de rien changer : le paquet, le mot de
   passe, le nom, la version de Debian, lego et les fichiers qui gardent
   l'identifiant du fournisseur DNS. S'il manque quelque chose, elle le dit et
   s'arrête : rien n'a été changé.
#. Elle installe lego, s'il n'était pas là et que ``--add-backports`` a été
   donné.
#. Pour BookMyName, elle demande dans le terminal l'identifiant et le mot de
   passe, et les garde dans des fichiers que seul root peut lire. Un identifiant
   et un mot de passe déjà gardés ne sont pas redemandés.
#. Elle fait d'abord un essai avec le service de test de Let's Encrypt. Prouver
   le nom par le DNS peut prendre jusqu'à dix minutes.
#. Elle obtient le certificat, et le met dans ``/etc/mariner/tls``.
#. Elle dit à Meepearl de l'utiliser, et redémarre Meepearl quand c'est nouveau.
#. Elle active le renouvellement quotidien.

Si une étape échoue, le programme le dit et s'arrête. Ce qui a été fait avant
reste (lego, les dossiers) : relancer la même commande reprend donc à partir de
là. L'identifiant et le mot de passe sont gardés une fois qu'un essai a réussi
avec eux, pour le fournisseur DNS de cet essai. Quand l'essai échoue avec des
valeurs avec lesquelles aucun essai n'a encore réussi, elles ne sont pas gardées
et sont redemandées (pour un autre fournisseur, les fichiers sont laissés tels
quels). Pour les taper de nouveau plus tard, supprimez les deux fichiers de
``/etc/mariner3d-acme/credentials`` et lancez la commande : l'essai est refait
aussitôt. Un essai ou un certificat qui n'a pas été obtenu ne met rien en place :
Meepearl garde le certificat qu'il avait, et les réglages du renouvellement sont
remis comme ils étaient (ou ne sont pas laissés du tout, quand il n'y en avait
pas). Si un certificat pour ce nom, valable 30 jours au moins, est déjà en place,
il n'est pas redemandé, sauf si l'identifiant ou le mot de passe est nouveau, ou
si le fournisseur DNS est un autre : cela est essayé aussitôt avec le service de
test. Une adresse e-mail omise lors d'un passage ultérieur reste celle qui avait été
donnée avant ; avec une autre adresse e-mail, le certificat est redemandé. Relancez la
commande, pour un autre nom, ou pour vérifier que tout est en place.

**Où les choses sont gardées**

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Fichier ou dossier
     - Ce qu'il contient, et qui peut le lire
   * - ``/etc/mariner3d-acme/renew.conf``
     - Le nom, le fournisseur DNS et l'adresse e-mail donnée, s'il y en a une. Root
       seulement.
   * - ``/etc/mariner3d-acme/credentials/``
     - L'identifiant et le mot de passe du fournisseur DNS, un fichier pour
       chacun. Root seulement.
   * - ``/etc/mariner3d-acme/credentials.verified``
     - Dit qu'un essai a réussi avec ce que contient le dossier, pour ce
       fournisseur DNS. Root seulement.
   * - ``/var/lib/mariner3d-acme/``
     - Ce que lego garde (son compte, le certificat et sa clé), et
       ``last.log``. Root seulement.
   * - ``/etc/mariner/tls/``
     - La copie que Meepearl lit : ``fullchain.pem`` et ``privkey.pem``. Root, et
       le compte de Meepearl.
   * - ``/etc/mariner/config.d/50-certificate.toml``
     - Dit à Meepearl d'utiliser cette paire, et règle ``public_name`` sur votre
       nom. Tout le monde peut le lire.

**Renouvellement**

Un minuteur regarde le certificat une fois par jour (à une heure du jour qui
varie de six heures au plus), et le fait renouveler quand il lui reste moins de
30 jours. Pour voir quand il passera la prochaine fois :

.. code-block:: shell-session

   $ systemctl list-timers mariner3d-acme-renew.timer

Pour renouveler à la main, et lire ce que le programme a dit :

.. code-block:: shell-session

   $ sudo systemctl start mariner3d-acme-renew.service
   $ journalctl -u mariner3d-acme-renew

Meepearl prend le certificat renouvelé sans être redémarré. Une copie de la
dernière sortie de lego est gardée dans ``/var/lib/mariner3d-acme/last.log``. Si
cela ne fonctionne pas, voir :doc:`troubleshooting`.

Un autre fournisseur DNS
~~~~~~~~~~~~~~~~~~~~~~~~

Nommez le fournisseur avec ``--dns-provider``, comme le fait lego, et mettez
d'abord ses valeurs dans ``/etc/mariner3d-acme/credentials`` : un fichier pour
chacune, nommé comme lego nomme la variable (``lego dnshelp -c NAME`` les
énumère, avec leurs noms en majuscules), lisible par root seul. Les valeurs sont
tapées, non écrites dans une commande : ainsi elles ne restent pas dans
l'historique des commandes.

.. code-block:: shell-session

   $ sudo install -d -m 0700 /etc/mariner3d-acme /etc/mariner3d-acme/credentials
   $ sudo bash -c 'umask 077; IFS= read -r -s -p "Value: " v; echo; printf "%s" "$v" > /etc/mariner3d-acme/credentials/NAME'

Remplacez ``NAME`` par le nom de la variable, tapez sa valeur (elle ne s'affiche
pas), et appuyez sur Entrée. Recommencez pour chaque variable. Lancez ensuite la
commande ci-dessus avec ``--dns-provider`` et le nom du fournisseur.

Revenir en arrière
~~~~~~~~~~~~~~~~~~

Pour que Meepearl utilise de nouveau son propre certificat :

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only certificate --undo

Cette commande n'accepte ni nom ni autre option. La page de Meepearl utilise de nouveau son
propre certificat : les navigateurs avertissent de nouveau. Le certificat n'est
plus renouvelé. Le nom public que la partie certificat avait réglé disparaît avec
le fichier : se connecter avec une clé d'accès, ou depuis Internet par ce nom, ne
fonctionne donc plus jusqu'à ce que la partie certificat soit relancée, ou que
``public_name`` soit écrit dans ``/etc/mariner/config.toml``. Si votre box
redirige un port vers ce Raspberry Pi pour Meepearl et que Meepearl ne doit plus
être joint, retirez la règle de redirection. L'identifiant et le mot de passe du
fournisseur DNS, les réglages et les certificats sont gardés : relancer la partie
certificat les reprend.

À la main, cela donne :

.. code-block:: shell-session

   $ sudo systemctl disable --now mariner3d-acme-renew.timer
   $ sudo rm /etc/mariner/config.d/50-certificate.toml
   $ sudo systemctl try-restart mariner3d

Le script ne redémarre Meepearl que si ce fichier était là, et seulement s'il
tourne. À la main, le redémarrage n'est nécessaire que si le fichier était là ;
``try-restart`` laisse Meepearl tranquille quand il est arrêté, comme le fait le
script.

Ce fichier réglait aussi ``public_name`` : mettez-le dans
``/etc/mariner/config.toml`` si vous voulez le garder. Le reste de ce qui a été
fabriqué peut être supprimé quand vous n'en avez plus besoin :
``/etc/mariner/tls``, ``/etc/mariner3d-acme``, ``/var/lib/mariner3d-acme`` et, si
le script l'a ajouté, ``/etc/apt/sources.list.d/mariner3d-backports.sources``.
Purger le paquet (``sudo apt purge mariner3d``) les supprime aussi.

La box et le code à usage unique
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le script se termine en disant ce qui reste à faire : rediriger le port 443 de la
box vers le port 5443 du Raspberry Pi (le port HTTPS seul), et configurer le code
à usage unique depuis chez vous. Les deux sont expliqués en haut de cette page et
dans `Se connecter depuis Internet`_.

Un pare-feu pour Internet
-------------------------

Meepearl peut mettre sur le Raspberry Pi un pare-feu qui lui est propre. C'est une
table du pare-feu du système (nftables) : depuis les adresses locales (voir `Ce
qui est local`_), sauf celles qui sont sous ``not_local``, tout se passe comme
avant ; depuis toute autre adresse, seule la page HTTPS de Meepearl répond. Le
pare-feu se règle sur l'adresse d'où vient une connexion, non sur le chemin
qu'elle emprunte : un VPN qui donne des adresses privées (un réseau WireGuard en
``10.x``, ou les adresses IPv6 de Tailscale) obtient tout, comme chez soi, sauf
si son réseau est sous ``[internet] not_local`` ; un VPN qui donne d'autres
adresses (comme les ``100.x`` de Tailscale) n'obtient que la page de Meepearl,
sauf si son réseau est sous ``[internet] local_networks``.
Pour ne donner que la page de Meepearl à un réseau d'adresses privées (pour les
adresses IPv6 de Tailscale : ``fd7a:115c:a1e0::/48``), mettez-le sous
``not_local``. Ainsi, une règle de la box qui redirige plus que prévu, ou une
adresse du Raspberry Pi qui peut être jointe sans la box (en IPv6), ne montre
rien d'autre de lui. C'est facultatif.

Il utilise la liste de `Ce qui est local`_ : les mêmes réseaux, avec ``[internet]
local_networks`` et ``not_local`` tels qu'ils sont. Il y a une différence. Les
ordinateurs de la maison qui joignent le Raspberry Pi par son adresse IPv6
d'Internet sont traités par le pare-feu comme Internet : ils obtiennent la page
de Meepearl, et tout le reste est refusé aussitôt (une connexion TCP est coupée
net, toute autre demande reçoit la réponse « administratively prohibited »,
c'est-à-dire « interdit par l'administration »), si bien que la plupart des
programmes essaient aussitôt l'adresse locale.

La commande du pare-feu
~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only firewall

Elle demande Debian 13 (trixie), ou une version de Raspberry Pi OS qui en est
issue, et nftables (``sudo apt install nftables``). Cette partie n'est jamais
faite si vous ne la demandez pas : le passage par défaut du script ne touche pas
au pare-feu. Avec ``--dry-run``, il affiche les règles et ne change rien.

Avant la mise en place du pare-feu
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Le script vérifie avant de rien changer. Quand il refuse, il le dit. Rien n'a été
changé. Voici une partie de ce qu'il vérifie, et ce qu'il faut faire quand il
refuse :

- **Un autre gestionnaire de pare-feu.** Si ufw est activé, ou si firewalld
  tourne, il dit « Another firewall manager (ufw) is in charge on this
  computer », c'est-à-dire qu'un autre gestionnaire de pare-feu s'occupe de ce
  Raspberry Pi, et vous demande d'y ajouter plutôt la règle de Meepearl. Deux
  programmes qui écrivent les règles se contrarieraient.
- **Des réglages illisibles.** Une entrée de ``[internet] local_networks`` ou de
  ``not_local`` qui n'est ni une adresse ni un réseau est énumérée sous
  « Meepearl's settings cannot be used as they are » (les réglages de Meepearl ne
  peuvent pas être utilisés tels quels), et le script s'arrête : le pare-feu
  l'écarterait. Écrivez chacune comme une adresse ou un réseau, tel que
  ``192.168.1.0/24``, dans ``/etc/mariner/config.toml`` (ou dans le fichier de
  ``/etc/mariner/config.d`` qui la contient).
- **Des règles que nft refuse.** Il dit « nft refused Meepearl's firewall
  rules. » (nft a refusé les règles du pare-feu de Meepearl).
- **Une connexion ouverte en ce moment que le pare-feu limiterait.** Il dit
  « A connection is open from » (une connexion est ouverte depuis) une adresse,
  et « new connections from there would be refused » (les nouvelles connexions
  venant de là seraient refusées). Trois cas sont nommés. Si c'est votre propre session depuis chez vous, elle est venue par
  l'adresse IPv6 d'Internet du Raspberry Pi : ouvrez une nouvelle session par
  l'adresse locale (par exemple ``ssh -4 pi@192.168.1.20``) et relancez la
  commande depuis là. Si c'est un autre réseau à vous (un VPN), ajoutez-le sous
  ``[internet] local_networks`` dans ``/etc/mariner/config.toml``. Si ce n'est
  pas le vôtre (un visiteur venu d'Internet), ne l'ajoutez pas : attendez que la
  connexion se soit fermée, ou fermez la redirection de ce port sur la box, puis
  relancez la commande. Une simple visite de la page de Meepearl depuis
  l'extérieur n'empêche pas le script de continuer.

Il vérifie aussi que le paquet est complet, que le système est Debian 13, que
nftables et systemd-run sont installés, et qu'il peut lire les connexions
ouvertes.

Deux choses qu'il se contente de dire. La première est « A VPN interface
(tailscale0) is here. The firewall goes by the address a connection comes from:
from a private address (10.x, 192.168.x, fd…) not under [internet] not_local,
nothing is limited, as at home; from another one (such as 100.x), Meepearl's page
alone, unless its network is under [internet] local_networks. » (avec le nom de
l'interface), c'est-à-dire : une interface de VPN est là ; le pare-feu se règle
sur l'adresse d'où vient une connexion ; depuis une adresse privée qui n'est pas
sous [internet] not_local, rien n'est limité, comme chez soi ; depuis une
autre, la page de Meepearl seulement, sauf si son réseau est sous
[internet] local_networks. La seconde est
« Ports published by containers
(Docker) are not covered by this firewall. » (les ports publiés par des
conteneurs (Docker) ne sont pas couverts par ce pare-feu) ; voir `Ce que le
pare-feu ne couvre pas`_.

L'essai du pare-feu
~~~~~~~~~~~~~~~~~~~

Le pare-feu n'est pas gardé tout de suite. Il est mis en place pendant 5 minutes,
à titre d'essai, pour qu'une erreur ne puisse pas vous enfermer dehors pour de
bon. Dans cet ordre :

#. Un pare-feu que vous aviez gardé, ainsi que le minuteur et la table d'un essai
   précédent, sont mis de côté.
#. Un minuteur de 5 minutes est lancé. Il retire le pare-feu tout seul quand il
   se termine.
#. La table est chargée.
#. Le script affiche ce qu'il faut faire ensuite. Voici ce qu'il affiche :

   .. code-block:: text

      The firewall is on for 5 minutes, as a trial.
      Open a NEW ssh session to this computer, and in it run:
        sudo mariner3d-setup-pi --only firewall --confirm
      Open it by this computer's local address (not its Internet one), and do not
      confirm from this session: it stays open whatever the firewall does.
      If the new session does not open, do nothing: after the 5 minutes the
      firewall is taken away by itself, and everything is as before.

   Ce message dit : le pare-feu est en place pour cinq minutes, à titre d'essai ;
   ouvrez une NOUVELLE session ssh vers ce Raspberry Pi, et lancez-y la commande
   donnée ; ouvrez-la par l'adresse locale du Raspberry Pi (pas par celle
   d'Internet), et ne confirmez pas depuis la session où vous venez de lancer le
   script : celle-là reste ouverte quoi que fasse le pare-feu, elle ne prouve donc
   pas que vous pourrez encore entrer ; si la nouvelle session ne s'ouvre pas, ne faites
   rien : après les cinq minutes, le pare-feu est retiré tout seul, et tout est
   comme avant.

   Quand l'essai porte sur un pare-feu que vous aviez gardé, le script dit
   d'abord « The firewall you had kept is on trial again, with the settings as
   they are now. » (le pare-feu que vous aviez gardé est de nouveau à l'essai,
   avec les réglages tels qu'ils sont maintenant), et ses dernières lignes sont
   « If the new session does not open, do nothing: after the 5 minutes the
   firewall is taken away by itself, the one you had kept too: there is then no
   firewall of Meepearl's. Find why the session did not open, then run this
   again. » (si la nouvelle session ne s'ouvre pas, ne faites rien : après les
   cinq minutes, le pare-feu est retiré tout seul, celui que vous aviez gardé
   aussi : il n'y a alors plus de pare-feu de Meepearl. Cherchez pourquoi la
   session ne s'est pas ouverte, puis relancez la commande).

Si la nouvelle session s'ouvre et que la commande s'exécute, le pare-feu est
gardé, et le script dit « The firewall is kept: from addresses that are not
local, only Meepearl's page answers. » (le pare-feu est gardé : depuis les
adresses qui ne sont pas locales, seule la page de Meepearl répond). Si vous ne
faites rien, le pare-feu est retiré tout seul après les 5 minutes. Un
redémarrage du Raspberry Pi pendant un essai ne laisse aucun pare-feu, même
quand l'essai portait sur un pare-feu que vous aviez gardé : relancez la partie
pare-feu et confirmez-la.

Quand le pare-feu est gardé
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Il est chargé à chaque démarrage du Raspberry Pi, avant que le réseau soit en
place, et refait chaque fois à partir des réglages de Meepearl. Après avoir changé
``[https] port``, ``local_networks`` ou ``not_local``, relancez ``sudo
mariner3d-setup-pi --only firewall``. Le script dit « The firewall you had kept
is on trial again, with the settings as they are now. » : il faut le confirmer de
nouveau ; sinon, il est retiré après les 5 minutes, et reste retiré.

Retirer le pare-feu
~~~~~~~~~~~~~~~~~~~

.. code-block:: shell-session

   $ sudo mariner3d-setup-pi --only firewall --undo

Cette commande retire le pare-feu, qu'il soit gardé ou à l'essai.

Ce que le pare-feu met en place
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Nom
     - Ce que c'est
   * - ``/usr/lib/mariner3d/firewall-load``
     - Le programme qui fabrique les règles à partir des réglages de Meepearl, les
       charge et les retire. Il vient avec le paquet.
   * - ``mariner3d-firewall.service``
     - Le service (un programme que le système démarre tout seul) qui charge la
       table à chaque démarrage. Il est activé quand le pare-feu est gardé.
   * - ``mariner3d-firewall-undo.service``
     - Ce que lance, au bout de 5 minutes, le minuteur d'un essai
       (``mariner3d-firewall-undo.timer``, présent pendant un essai seulement) :
       il retire un pare-feu qui n'a pas été confirmé.
   * - ``inet mariner3d``
     - La table elle-même, dans le noyau. Pour la voir :
       ``sudo nft list table inet mariner3d``.

Rien de tout cela n'est gardé dans un fichier à part : la table existe si le
service est activé, et elle est refaite chaque fois à partir des réglages.

Ce que le pare-feu ne couvre pas
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Les ports publiés par des conteneurs, et le trafic qui ne fait que traverser le
  Raspberry Pi.
- Seule la table de Meepearl est à Meepearl : les autres tables sont laissées telles
  quelles, et un autre gestionnaire de pare-feu est refusé.
- Arrêter le service à la main (``sudo systemctl stop mariner3d-firewall``, ou la
  même chose pour ``nftables``) retire la table jusqu'au prochain démarrage du
  Raspberry Pi. Il en va de même de tout ce qui vide toutes les tables du
  pare-feu, comme démarrer ``nftables`` alors qu'il ne tournait pas, ou ``nft
  flush ruleset``. ``mariner check-internet`` dit alors que le pare-feu est gardé
  mais pas chargé.
- Après ``sudo apt remove mariner3d``, la table est retirée. Le pare-feu peut
  rester marqué comme gardé, et une installation ultérieure du paquet le
  chargerait alors de nouveau au démarrage suivant : lancez ``--undo`` avant de
  désinstaller si vous ne le voulez pas. ``sudo apt purge mariner3d`` (qui
  supprime aussi Meepearl lui-même) l'oublie.

Vérifier depuis le Raspberry Pi
-------------------------------

.. code-block:: shell-session

   $ mariner check-internet

``sudo mariner3d-setup-pi --check`` fait la même chose. Cette vérification regarde seulement.
Elle ne change rien. Chaque ligne commence par l'un de ces trois mots, que le
programme écrit en anglais :

- ``ok:`` c'est en place ;
- ``to do:`` il reste quelque chose à faire, et la ligne dit quoi ;
- ``cannot tell from here:`` le Raspberry Pi ne peut pas le voir.

Elle se termine par le code 1 quand il reste quelque chose à faire, ou quand elle
ne peut pas s'exécuter, et par le code 0 sinon. Lancez-la avec ``sudo`` là où
elle dit qu'elle n'a peut-être pas le droit de regarder.

Ce que la vérification examine
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

#. Les réglages : qu'un nom public est réglé, et que HTTPS est activé.
#. Que Meepearl répond sur le Raspberry Pi, sur son port HTTPS.
#. Le certificat : que c'en est un auquel un navigateur fait confiance pour le
   nom public, et combien de jours il lui reste.
#. Le renouvellement : que son minuteur est activé, là où la partie certificat a
   servi.
#. La connexion : qu'un mot de passe est choisi, et un code à usage unique ou une
   clé d'accès.
#. Le nom : ce vers quoi mène le nom public. Une adresse privée, de rebouclage
   (loopback) ou de lien local (link-local) donne ``cannot tell from here:``, pas
   ``to do:`` : un DNS local, ou une ligne de ``/etc/hosts``, peut répondre ainsi
   à l'intérieur de la maison alors que l'enregistrement public est juste ;
   vérifiez depuis un téléphone en données mobiles qu'il mène à l'adresse
   publique de la box. Une adresse qu'un fournisseur partage entre ses clients
   donne ``to do:`` : elle ne peut pas être jointe depuis Internet.
#. Le pare-feu : si un essai attend d'être confirmé, s'il est gardé, s'il est
   chargé. Là où il l'est, la vérification ajoute : « After changing Meepearl's
   settings: ``sudo mariner3d-setup-pi --only firewall`` » (après avoir changé
   les réglages de Meepearl). Si le nom mène à l'adresse IPv6 propre du Raspberry
   Pi et qu'aucun pare-feu n'est gardé, c'est à faire.
#. Si un mot de passe erroné récent a été vu comme venant d'Internet : ``ok:`` si
   un mot de passe erroné quelconque des 30 dernières minutes a été vu comme
   venant d'Internet, quoi qu'il se soit passé après. Si tous les mots de passe
   erronés récents ont été pris pour locaux, c'est ``cannot tell from here:``,
   car ce peut avoir été votre téléphone en données mobiles derrière une box qui
   transmet les connexions sous sa propre adresse (voir `Quand Internet passe
   pour le réseau local`_). Une entrée datée du futur est ignorée.
#. La box, pour laquelle elle peut seulement dire quelle est la règle à avoir.

Rien n'est envoyé, sauf la recherche du nom public, que le système fait comme
pour n'importe quel nom ; la seule connexion est vers le Raspberry Pi lui-même.

Ce que la vérification ne voit pas
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Elle ne peut pas dire si la box redirige le port, ni si le nom mène à la box. Le
test qu'elle propose : depuis un téléphone en données mobiles (pas le Wi-Fi de la
maison), ouvrez ``https://`` suivi du nom public, tapez une fois un mot de passe
erroné, puis relancez la vérification. Voir aussi `Quand Internet passe pour le
réseau local`_.

Sous charge
-----------

Meepearl ne peut pas empêcher des inconnus de peser sur sa porte. Il les empêche
de vous fermer l'accès chez vous, et de faire tomber Meepearl :

- sur les 64 connexions qu'il accepte à la fois, Internet en occupe 24 au plus,
  et une adresse 8 : ce qui vient de là ne prend jamais la place du réseau
  local ;
- un appareil du réseau local en occupe 36 au plus, pour qu'un seul appareil
  déréglé ne ferme pas l'accès aux autres. Un relais installé sur un autre
  ordinateur de la maison compte pour un seul appareil, quels que soient ceux pour
  qui il parle : réglez-le pour garder ouvertes ses connexions à Meepearl, et en
  petit nombre ;
- une adresse ouvre 30 nouvelles connexions en dix secondes au plus, tout
  Internet 150 : chacune en HTTPS coûte un peu de travail au Raspberry Pi ;
- une connexion venue d'Internet qui ne demande rien en dix secondes est fermée,
  de même que celle qui met plus longtemps que cela à dire ce qu'elle demande ;
  une connexion qui a reçu sa réponse est fermée au bout de trente secondes si
  rien de plus n'est demandé ;
- en IPv6, où celui qui a une adresse en a des milliards, un réseau compte pour
  une seule adresse ;
- une connexion venue d'Internet qui envoie beaucoup de demandes d'un coup en
  voit quatre recevoir une réponse, puis est fermée ; un navigateur les envoie
  une par une ;
- celui à qui l'on envoie beaucoup et qui n'en lit rien est tenu pour parti, au
  bout de trois secondes depuis Internet et d'une minute sur le réseau local : il
  ne retient plus ce qui sert les autres ;
- un envoi de fichier venu d'Internet qui s'arrête plus de trente secondes est
  coupé.

Les connexions refusées sont comptées dans le journal, une ligne par minute au
plus. De tout cela, les adresses du réseau local ne connaissent que les 36
connexions d'un appareil et la minute accordée à un lecteur qui ne lit rien. Le
port de SDCP, auquel parlent les trancheurs, accepte 64 connexions, dont 16 d'un
même appareil, ferme celles qui ne demandent rien en une demi-minute, et reçoit
8 fichiers à la fois d'un même appareil.

Un petit ordinateur a tout de même ses limites : un flot assez large remplit la
ligne elle-même, et plus rien ne répond de l'extérieur tant qu'il ne s'arrête
pas. Chez vous, rien n'est touché, ni une impression en cours : l'imprimante lit
son fichier toute seule.

Ce qui est local
----------------

- le Raspberry Pi lui-même (``127.0.0.1``, ``::1``) ;
- les plages privées : ``10.x.x.x``, ``172.16.x.x`` à ``172.31.x.x``,
  ``192.168.x.x``, ``169.254.x.x`` ; en IPv6, ``fe80::…`` et ``fd…`` ;
- en IPv6, le réseau dans lequel le Raspberry Pi a sa propre adresse (ses 64
  premiers bits) : là, chaque ordinateur d'une maison a une adresse d'Internet.
  Là où ce réseau est partagé avec des inconnus (un hébergeur, une résidence
  étudiante), énumérez-le sous ``not_local``.

Une adresse qui ne peut pas être lue n'est pas locale.

**Pas** ``100.64.x.x`` à ``100.127.x.x``. Les VPN du genre de Tailscale donnent
de telles adresses, mais des fournisseurs qui partagent une adresse publique
entre leurs clients aussi, et ces clients seraient alors traités comme des
ordinateurs de votre maison. Si vous joignez
Meepearl par un tel VPN et voulez qu'il soit traité comme le réseau local,
dites-le : ``local_networks = ["100.64.0.0/10"]``. Laissé tel quel, un VPN qui
donne de telles adresses (les ``100.x`` de Tailscale) est traité comme Internet :
le code à usage unique est demandé, ce qui ne fait pas de mal, et le pare-feu, si
vous l'utilisez, ne laisse passer que la page de Meepearl. Un VPN qui donne des
adresses privées est local, comme chez soi, sauf si son réseau est sous
``[internet] not_local``.

.. code-block:: toml

   [internet]
   # Taken for local besides the above.
   local_networks = ["203.0.113.0/24"]
   # Not local, whatever they look like.
   not_local = ["192.168.1.1"]
   # Stopping and restarting the computer from anywhere, once signed in.
   host_commands = false

Les commentaires de ce bloc disent : pris pour local en plus de ce qui précède ;
pas local, quelle que soit leur apparence ; arrêter et redémarrer le Raspberry Pi
depuis n'importe où, une fois connecté.

Une entrée qui n'est ni une adresse ni un réseau est ignorée, et le journal le
dit au démarrage.

Quand Internet passe pour le réseau local
-----------------------------------------

Quatre configurations font passer des visiteurs pour des visiteurs locaux, et
``not_local`` est là pour elles. Pour savoir si la vôtre en est une : redirigez
le port, ouvrez la page depuis un téléphone **en données mobiles, pas sur le
Wi-Fi de la maison**, et regardez. Si la page demande le code à usage unique (ou
dit qu'aucun n'est configuré), tout va bien. Si elle ne demande que le mot de
passe, le téléphone a été pris pour un ordinateur de la maison. Tapez exprès un
mot de passe erroné sur le téléphone ; connectez-vous ensuite depuis le réseau
local, ouvrez **Réglages**, **Accès**, **Connexions récentes**, et lisez l'adresse d'où ce
mot de passe erroné est venu. La vérification décrite dans :ref:`Vérifier depuis
le Raspberry Pi` propose le même test.

- **Une box qui transmet les connexions sous sa propre adresse.** La plupart
  gardent l'adresse du visiteur ; certaines la remplacent par la leur
  (``192.168.1.1``, par exemple). Réglez ``not_local = ["192.168.1.1"]`` : les
  trancheurs du réseau local continuent de fonctionner, ils ne passent pas par la
  box.
- **Une box dont l'adresse extérieure est elle-même privée** : derrière un
  fournisseur qui partage les adresses, ou derrière une seconde box. Son adresse
  extérieure (affichée dans les pages de la box comme adresse « WAN » ou
  « Internet ») commence alors par ``10.``, ``172.16.`` à ``172.31.``,
  ``192.168.`` ou ``100.64.`` à ``100.127.``, et d'autres clients du fournisseur,
  ou les ordinateurs du réseau intermédiaire, arrivent avec de telles adresses.
  Énumérez ce réseau sous ``not_local`` (``not_local = ["10.0.0.0/8"]``, par
  exemple). Si c'est justement la plage que vos propres ordinateurs utilisent,
  Meepearl ne peut pas les distinguer des inconnus : ne redirigez pas de port là,
  et utilisez un VPN.
- **Un tunnel ou un relais sur ce Raspberry Pi même** (cloudflared, un proxy
  inverse) : tout arrive de ``127.0.0.1``. Réglez ``not_local = ["127.0.0.1"]``.
- **Docker, en IPv6.** Là où les ports sont publiés sans adresse
  (``-p 5443:5443``), un visiteur venu en IPv6 arrive avec l'adresse du pont de
  Docker lui-même, ``172.17.0.1`` le plus souvent. Publiez-les en IPv4 seulement,
  comme le fait :doc:`install` (``-p 0.0.0.0:5443:5443``). S'il vous faut IPv6,
  réglez ``not_local = ["172.17.0.1"]`` : les trancheurs qui viennent en IPv6 sont
  alors refusés aussi.
