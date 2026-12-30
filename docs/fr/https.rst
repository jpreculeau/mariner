HTTPS
=====

Meepearl sert sa page en HTTPS : ce qui circule entre votre navigateur et
Meepearl, à commencer par le mot de passe, ne peut pas être lu par ceux qui
partagent le réseau. Il n'y a rien à installer ni à régler.

Où se trouve la page
--------------------

La page est à l'adresse ``https://<address of the Pi>:5443/``, où
<address of the Pi> se remplace par l'adresse du Raspberry Pi. L'adresse sans ``https``
(``http://<address of the Pi>:5000/``) fonctionne toujours : elle renvoie le
navigateur vers celle en HTTPS.

La page elle-même ne répond plus en clair : ses adresses répondent ``403``
avec le code ``https_required``, et aucune session n'y est acceptée. Les
trancheurs font exception : Lychee, ChiTuBox et UVtools ne parlent rien d'autre,
et continuent donc d'utiliser les adresses données dans
:doc:`la page sur l'impression en réseau <network-printing>`.

L'avertissement du navigateur
-----------------------------

La première fois, le navigateur avertit que la connexion « n'est pas privée » ou
que le certificat « n'est pas approuvé ». C'est normal : Meepearl fabrique son
propre certificat à son premier démarrage, et aucune autorité ne se porte garante
d'une imprimante sur un réseau domestique. La connexion est chiffrée malgré tout.
Choisissez *Avancé*, puis *Continuer* (les mots changent d'un navigateur à
l'autre) ; le navigateur s'en souvient, pour cette adresse.

Les clés d'accès ne peuvent pas être créées sur une page pour laquelle le
navigateur affiche cet avertissement : il leur faut un certificat à vous pour le
nom public de Meepearl (voir *Votre propre certificat*, plus bas, et
:ref:`Clés d'accès`).

Cet avertissement signifie que le navigateur ne peut pas distinguer *cette*
imprimante d'un ordinateur qui prétendrait l'être. Pour qu'il vérifie, et
n'avertisse plus jamais, donnez-lui le certificat de Meepearl à approuver :

1. Copiez le certificat hors du Raspberry Pi. Il ne contient rien de secret. Sur le
   Raspberry Pi, créez le fichier ``meepearl.pem`` :

   .. code-block:: console

      $ sudo cat /var/lib/meepearl/https-certificate.pem > meepearl.pem

   Puis, sur votre ordinateur, récupérez-le :

   .. code-block:: console

      $ scp <account>@<name>.local:meepearl.pem .

2. Ajoutez ``meepearl.pem`` aux certificats que votre ordinateur approuve
   (« installer un certificat » dans les réglages du système ou du navigateur),
   pour l'identification de sites web. Certains systèmes, dont les téléphones,
   n'y acceptent que le certificat d'une *autorité de certification*, ce que
   celui-ci n'est pas : sur ceux-là, contentez-vous d'accepter l'avertissement,
   ou donnez à Meepearl un certificat à vous (plus bas).
3. Ouvrez la page sous un nom ou une adresse que le certificat énumère : le nom
   du Raspberry Pi (``printer.local`` s'il s'appelle ``printer``) ou l'adresse
   qu'il avait quand le certificat a été fabriqué.

Le certificat énumère le nom court du Raspberry Pi (``printer`` et
``printer.local`` pour un Raspberry Pi nommé ``printer.home.lan``) et ses
adresses. Un nom qui contient autre chose que des lettres, des chiffres et des
traits d'union est écarté, et le certificat n'énumère alors que les adresses.
Dans Docker, le nom et l'adresse sont ceux du conteneur, par lesquels rien
d'extérieur ne l'atteint : le navigateur avertit à chaque fois, sauf si vous
donnez à Meepearl un certificat à vous (plus bas), fait pour le nom de l'hôte.

Le port HTTPS doit être joignable
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Avec HTTPS, l'adresse en clair se contente de renvoyer les
navigateurs vers le port 5443 : si ce port n'est pas joignable, la page ne peut
plus s'ouvrir du tout, et le navigateur dit seulement que le site est
injoignable. C'est le cas d'un conteneur créé avant cette version, avec
le port 5000 seul : recréez-le avec les deux, comme dans :doc:`install`.
Publiez le port sous son propre numéro, ou réglez ``port`` sous
``[https]`` sur le numéro sous lequel il est publié : Meepearl renvoie les
navigateurs vers le port qu'on lui indique. Il en va de même d'un pare-feu, ou
d'un relais, qui ne laisse passer que le port 5000. Là où HTTPS n'est pas
joignable, réglez ``enabled = false`` sous ``[https]`` pour retrouver la page en
clair, comme avant.

Le certificat dure treize mois, le maximum que les navigateurs acceptent, et
Meepearl en fabrique un nouveau pendant son dernier mois, à un redémarrage :
l'avertissement revient alors une fois, et un certificat qui était approuvé doit
l'être de nouveau. Si le nom ou l'adresse du Raspberry Pi change, supprimez
``/var/lib/meepearl/https-certificate.pem`` et ``https-key.pem`` puis redémarrez
Meepearl, pour qu'il en fabrique un pour le nouveau nom.

Se connecter de nouveau
-----------------------

Un navigateur qui était connecté avant que Meepearl ait HTTPS doit se connecter de
nouveau, une fois : ce qu'il avait reçu alors est passé en clair, et n'est plus
accepté.

Votre propre certificat
-----------------------

Si vous avez un certificat pour le nom sous lequel on joint l'imprimante (de
votre propre autorité, ou d'une autorité publique), indiquez-le, avec sa clé,
dans ``/etc/meepearl/config.toml`` et redémarrez Meepearl :

.. code-block:: toml

   [https]
   certificate = "/etc/meepearl/printer.pem"
   key = "/etc/meepearl/printer.key"

C'est aussi ce qu'il faut pour les clés d'accès (voir :ref:`Clés d'accès`) : la
page ouverte au nom du certificat, qui est le ``public_name`` de Meepearl (voir
:doc:`internet`).

Un nom public est un nom qui mène d'Internet à votre box Internet (le routeur) :
un nom de domaine à vous, ou un nom qu'un service vous donne pour suivre une
connexion domestique dont l'adresse change. Le certificat qui lui correspond
vient d'une autorité de certification telle que Let's Encrypt, en général par un
programme comme certbot, qui le renouvelle tout seul. Le plus souvent, certbot
garde ses fichiers là où seul le compte de l'administrateur peut les lire, et
Meepearl tourne sous un compte à lui. Copiez donc les deux fichiers dans un
endroit que le compte de Meepearl peut lire, maintenant et après chaque
renouvellement ; ``certificate`` et ``key`` désignent alors les copies. Les
instructions de certbot disent comment faire lancer une commande après chaque
renouvellement. Meepearl prend la copie renouvelée sans redémarrage.

Sur un Raspberry Pi sous Debian 13, le script d'installation peut faire tout
cela, pour un nom tenu chez BookMyName ou chez un autre fournisseur DNS :
voir :ref:`Un certificat de Let's Encrypt`.

Les deux fichiers doivent être lisibles par le compte sous lequel Meepearl tourne
(``meepearl``), la clé par personne d'autre, et la clé ne doit pas être protégée
par un mot de passe : personne n'est là pour le taper quand Meepearl démarre. Le
fichier du certificat contient le certificat, suivi de ceux des autorités qui le
séparent de la racine, s'il y en a. Si la paire est inutilisable, Meepearl le dit
dans son journal et sert la page avec un certificat à lui plutôt qu'en clair.

Le nom public en HTTPS seulement
--------------------------------

Quelqu'un qui partage votre Wi-Fi, dans un café ou chez vous, peut répondre à la
place de Meepearl quand l'adresse est tapée sans ``https://``. On peut dire à un
navigateur de ne plus jamais y aller en clair :

.. code-block:: toml

   [https]
   strict_transport = true

Le navigateur n'en est informé qu'au ``public_name``, en HTTPS, et il s'y tient
pendant un an à compter de sa dernière visite. Avant de l'activer, sachez ce que
cela change :

- quand le certificat a expiré, ou n'est pas de ceux que les navigateurs
  acceptent, le navigateur ne propose plus de continuer quand même : ouvrez la page
  à l'adresse du Raspberry Pi, et remettez le certificat en ordre ;
- l'adresse en clair, avec son port (``http://``, le nom, ``:5000``), ne mène plus à
  la page sous ce nom : ouvrez celle en ``https://`` ;
- le désactiver ne suffit pas pour les navigateurs qui en ont été informés : faites
  oublier le site à chacun.

C'est pourquoi il est désactivé par défaut. L'adresse du
Raspberry Pi et son nom local ne sont jamais concernés.

Un autre port, ou pas de HTTPS
------------------------------

.. code-block:: toml

   [https]
   # The port of the page over HTTPS, 1024 or above: Meepearl may not use a lower one.
   port = 5443
   # Set to false to have Meepearl serve its page in the clear only.
   enabled = true

Les commentaires de cet exemple disent : le port de la page en HTTPS doit être
1024 ou plus, car Meepearl n'a pas le droit d'en utiliser un plus bas ; réglez
enabled sur false pour que Meepearl ne serve sa page qu'en clair.

Ne désactivez HTTPS que là où autre chose chiffre la connexion : un relais
(nginx, Caddy) devant Meepearl, sur le même Raspberry Pi, avec Meepearl qui n'écoute
que sur ``127.0.0.1`` (``host`` sous ``[http]``). En clair, le mot de passe et
tout le reste peuvent être lus et rejoués par n'importe quel appareil du réseau.

Meepearl sert aussi sa page en clair, et le dit dans son journal au démarrage,
quand il ne peut pas avoir de certificat : la commande ``openssl`` n'est pas
installée (``sudo apt install openssl``), ou les deux ports sont réglés sur le
même numéro. Un port qui n'est pas un nombre entier de 1 à 65535 est remplacé
par 5443, ce que le journal dit aussi.

Si un autre programme utilise déjà l'un des deux ports, Meepearl ne démarre pas du
tout, interfaces des trancheurs comprises : son journal le dit et nomme le port
(``journalctl -u meepearl``). Donnez à Meepearl un autre port sous ``[http]`` ou
``[https]``.

Là où Meepearl ne peut pas utiliser son dossier d'état (voir
:doc:`password-and-settings`), le certificat est gardé avec le reste de ce qu'il
utilise à la place, et refait à chaque démarrage si c'est un dossier temporaire.

La mauvaise adresse
-------------------

``http://`` avec le port de HTTPS (5443) reçoit pour réponse une ligne qui dit
que ce port parle HTTPS. ``https://`` avec le port en clair (5000) est coupé net :
le navigateur dit que la connexion a échoué.

Joindre le port HTTPS depuis un script
--------------------------------------

.. code-block:: console

   $ curl --cacert meepearl.pem https://printer.local:5443/api/csrf_token

``--cacert`` fait vérifier à ``curl`` qu'il parle bien à cette imprimante, avec
le certificat copié comme ci-dessus ; ``-k`` saute la vérification. Voir
:doc:`password-and-settings` pour la connexion.
