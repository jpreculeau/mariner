Contribuer
==========

.. highlight:: bash

Les contributions à Meepearl sont les bienvenues ! Le code comme la
documentation sont hébergés dans notre `dépôt GitHub
<https://github.com/jpreculeau/meepearl>`_. Si vous ne connaissez pas GitHub ni
les Pull Requests (les demandes de fusion), nous vous conseillons de lire `la
documentation de GitHub
<https://docs.github.com/en/github/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/about-pull-requests>`_
(en anglais).

Ce document vous guide dans la mise en place de votre environnement de
développement, pour :ref:`développer Meepearl lui-même <Développement>` et pour
:ref:`écrire de la documentation <Documentation>`.

Avant de passer aux sections ci-dessous, assurez-vous d'avoir une copie du
`dépôt git <https://github.com/jpreculeau/meepearl>`_ :

::

   $ git clone https://github.com/jpreculeau/meepearl.git


Développement
-------------

Meepearl est développé en grande partie avec `Python
<https://www.python.org/>`_, `TypeScript <https://www.typescriptlang.org/>`_ et
`React <https://reactjs.org/>`_.

Si vous voulez aider au développement, assurez-vous d'abord que `Python 3.11 (ou
plus récent) <https://www.python.org/downloads/>`_ est installé. Nous utilisons
aussi `Poetry <https://python-poetry.org/>`_ pour gérer les dépendances : il
doit donc être installé lui aussi.

Pour développer le frontend, installez aussi `node.js <https://nodejs.org/en/>`_
22.13 ou plus récent (qui inclut ``npm``).

Une fois ces outils installés, créez votre environnement virtuel avec toutes les
dépendances Python requises, grâce à ``poetry`` :

::

   $ poetry install


Backend
~~~~~~~

Le code du backend de Meepearl répond aux requêtes HTTP du frontend et
communique avec l'imprimante. C'est le cœur de tout, et il est écrit en Python.
Tout le code se trouve dans le dossier ``mariner`` du dépôt Git.

Pour lancer Meepearl en local, utilisez la commande suivante :

::

   $ poetry run mariner

.. note::
   Avant de lancer Meepearl en local, il faut d'abord construire les ressources
   statiques du frontend. Suivez les instructions de la section :ref:`Frontend
   <Frontend>` ci-dessous.

Le Pi Zero est un peu trop lent pour le développement : nous vous conseillons de
développer depuis une autre machine, ou d'utiliser un Raspberry Pi 4 sur votre
imprimante, ce qui aide beaucoup, puisque ces modèles prennent en charge OTG.

Nous utilisons `green <https://github.com/CleanCut/green>`_ pour lancer les
tests du backend. Poetry l'installe avec les dépendances de développement : vous
lancez donc les tests du backend simplement avec cette commande :

::

   $ poetry run green

En plus des tests, vérifiez que votre code :

* passe tous les contrôles de `Flake8 <https://flake8.pycqa.org/en/latest/>`_ :
  ``poetry run flake8``
* est mis en forme automatiquement par `Black
  <https://black.readthedocs.io/en/stable/>`_ : ``poetry run black --check .``
* est vérifié en types par `pyre <https://pyre-check.org/>`_ : ``poetry run
  pyre``

Si vous ne connaissez pas le typage de Python, il est recommandé de vous y
familiariser d'abord, car le code de Meepearl est `strictement typé
<https://pyre-check.org/docs/types-in-python/#strict-mode>`_ (en anglais). La
`PEP 484 <https://www.python.org/dev/peps/pep-0484/>`_ (en anglais) donne un bon
aperçu des bases, et la `documentation du module
<https://docs.python.org/3/library/typing.html>`_ ``typing`` (en anglais) est
elle aussi une excellente ressource.


Frontend
~~~~~~~~

Le code du frontend de Meepearl est surtout écrit en `TypeScript
<https://www.typescriptlang.org/>`_ avec `React <https://reactjs.org/>`_.
L'interface est construite avec `Tailwind CSS <https://tailwindcss.com/>`_ et
les composants `shadcn/ui <https://ui.shadcn.com/>`_. Les données sont
récupérées par `React Query <https://tanstack.com/query>`_. Nous utilisons
`Vite <https://vitejs.dev/>`_ comme outil de construction et ``npm`` pour gérer
les dépendances du frontend.

Tout le code source du frontend se trouve dans le dossier ``frontend``.
Placez-vous donc dans ce dossier avec ``cd`` et installez les dépendances JS
avec :

::

   $ npm install

Pour lancer ``mariner`` en local, il faut empaqueter le code du frontend en une
ressource statique que le backend peut servir. Faites-le avec :

::

   $ npm run build

Si tout se passe bien, les fichiers construits sont produits sous
``frontend/dist``. L'aide de la page est cette documentation, sauf la page que
vous lisez. Construisez-la une fois la page construite, dans le même dossier,
avec Sphinx installé (``pip install -r docs/requirements.txt``) :

::

   $ docs/_guide/build.sh

Vous pouvez alors lancer Meepearl en local avec ``poetry run
mariner``, comme le décrit la section :ref:`Backend <Backend>`.

Pour le développement, vous pouvez lancer le serveur de développement de Vite,
qui fait passer les requêtes d'API au backend Flask :

::

   $ npm run dev

Le serveur de développement parle à Meepearl en clair, ce que Meepearl refuse dès
qu'il sert sa page en HTTPS, et il envoie ses requêtes au port 5050. Le
``config.toml`` à la racine du dépôt, d'où vous lancez Meepearl, est celui
qu'installe le paquet : port 5000, en HTTPS. (Meepearl lancé à la main lit le
premier fichier trouvé parmi ``./config.toml``, ``~/.mariner/config.toml`` et
``/etc/mariner/config.toml`` ; sur un ordinateur où le paquet est installé, un
lancement en root lit ``/etc/mariner/config.toml``, puis les fichiers de
``/etc/mariner/config.d``, et rien d'autre, comme le fait le
service. Le paquet est considéré comme installé là où il existe un compte
système nommé ``mariner``, celui qu'il crée ; un compte de ce nom avec lequel
quelqu'un se connecte ne change rien.) Pour le développement, réglez le port
sous ``[http]`` sur 5050, et sous ``[https]`` mettez ``enabled = false`` à la
place de la ligne ``#enabled = true`` (sans le ``#``). N'ajoutez pas ces tables
une seconde fois : une table écrite deux fois est refusée. Ne commitez pas ce
changement. Les deux tables contiennent alors :

::

   [http]
   port = 5050
   [https]
   enabled = false

Chaque texte de la page est dans ``frontend/src/lib/i18n/en.ts``, et en français
dans ``fr.ts`` ; un test échoue quand les deux ne contiennent pas les mêmes
textes. Pour ajouter une langue, ajoutez son fichier à côté d'eux et listez-le
dans ``core.ts``. Un refus du serveur est mis dans la langue de la page grâce à
son code (``error.<code>``) : un test lit le source du serveur et échoue quand
un code n'a pas de texte.

La page ne charge rien depuis un autre site. Ses polices viennent des paquets
``@fontsource`` et sont listées dans ``frontend/src/lib/fonts.ts`` ; la
construction les copie à côté de la page. Celles dont la graisse varie sont
importées dans ``frontend/src/main.tsx`` ; OpenDyslexic est déclarée dans
``frontend/src/index.css``, avec un ``@font-face`` par graisse, pour que seuls
ses fichiers ``woff2`` soient embarqués. Pour en ajouter une, ajoutez son
paquet, importez ou déclarez les graisses utilisées (un test échoue si un
ancien fichier ``.woff`` vient avec), listez-la, et copiez sa licence dans
``frontend/public/licenses/`` : la SIL Open Font License demande qu'elle
accompagne la police.

Vous pouvez lancer les tests du frontend avec la commande suivante :

::

   $ npm test

Comme pour le backend, nous utilisons quelques outils pour tenir les règles de
style et les bonnes pratiques du code. Faites donc ces vérifications sur votre
code :

* les problèmes relevés par `ESLint <https://eslint.org/>`_ : ``npm run lint``


Hooks pre-commit
~~~~~~~~~~~~~~~~

Nous lançons automatiquement les tests et les vérifications de style et de
typage sur tous les commits et toutes les pull requests, avec une `GitHub
Action <https://docs.github.com/en/actions>`_. Vous pouvez aussi les lancer en
local avant chaque commit, avec `pre-commit <https://pre-commit.com/>`_. Pour en
savoir plus, voir les `instructions d'installation
<https://pre-commit.com/#installation>`_ de pre-commit (en anglais). Une fois
``pre-commit`` installé, mettez en place le hook de mariner en lançant ceci
depuis votre dépôt local :

::

   $ pre-commit install

Une fois le hook installé, chaque commit dans votre dépôt Meepearl local lance
les vérifications de style, ESLint, Prettier et tsc ;
``pre-commit install --hook-type pre-push`` ajoute les vérifications plus lentes
avant chaque push. pyre et green ne tournent que dans la GitHub Action.


Construire le paquet Debian
~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pour essayer une branche sur un Raspberry Pi, on peut construire un ``.deb`` sans
publier de version. Poussez une branche nommée ``build-deb/<anything>``, ou
utilisez le bouton « Run workflow » de « Build .deb on demand » sous *Actions*
(il apparaît une fois le workflow sur la branche par défaut), puis choisissez la
version de Debian et l'architecture : ``trixie`` et ``arm64`` conviennent à un
Raspberry Pi sous Raspberry Pi OS 64 bits. Le paquet se trouve sur la page de
l'exécution, gardé 7 jours, avec une version telle que ``2.0.0~dev42``. Le
télécharger demande d'être connecté à GitHub ; il arrive sous forme de ``.zip``
à décompresser. Installez le paquet depuis le dossier où il se trouve :

::

   $ sudo apt install ./mariner3d_<version>-1+trixie_arm64.deb

Une version publiée est faite par le même script, ``dist/build-deb.sh``.

Publier une version
~~~~~~~~~~~~~~~~~~~

Une version est signée avec une clé qui ne va jamais sur GitHub : quelqu'un qui
s'emparerait du compte ne pourrait pas faire installer à un Meepearl ce qu'il a
fabriqué. Deux clés sont créées une fois, sur un ordinateur à vous, chacune sous un
mot de passe, la seconde gardée ailleurs pour le jour où la première est perdue :

::

   $ openssl genpkey -algorithm ed25519 -aes256 -out meepearl-1.key
   $ openssl pkey -in meepearl-1.key -pubout -out meepearl-1.pem

Une YubiKey avec PIV fait mieux : elle crée la clé à l'intérieur et ne la livre jamais.
Changez d'abord son PIN, son PUK et sa clé de gestion s'ils sont d'usine, et
vérifiez que l'emplacement 9c est vide, car cette commande remplacerait ce qu'il contient :

::

   $ ykman piv keys generate --algorithm ECCP256 --pin-policy ALWAYS --touch-policy ALWAYS 9c meepearl-1.pem

``ykman piv info`` dit les deux. Faites de même avec une seconde YubiKey, pour
``meepearl-2.pem``.

Seuls les fichiers ``.pem``, qui sont publics, vont dans ``dist/update-keys``. Sans
aucun, le paquet d'une version ne se fabrique pas.

Avant la première version, cherchez dans :doc:`install`, dans les deux langues, et dans les
deux fichiers README ce qui dit qu'il n'y a pas encore de version, et corrigez-le.

Envoyer une étiquette comme ``v2.0.0`` lance toutes les vérifications, fabrique les
paquets et laisse une version **en brouillon**, que personne d'autre ne voit.
Téléchargez-y ``mariner3d-update.txt``, vérifiez d'où il vient, puis signez-le :

::

   $ gh attestation verify mariner3d-update.txt --repo jpreculeau/meepearl
   $ openssl pkeyutl -sign -rawin -inkey meepearl-1.key -in mariner3d-update.txt -out mariner3d-update.txt.sig

Avec une YubiKey, la seconde commande est celle-ci. Elle demande le PIN, puis attend
quelques secondes que vous touchiez la YubiKey, et dit ``Authentication error`` si vous ne
l'avez pas fait :

::

   $ yubico-piv-tool -a verify-pin --sign -s 9c -A ECCP256 -H SHA256 -i mariner3d-update.txt -o mariner3d-update.txt.sig

Dans les deux cas, assurez-vous que la vérification que fait Meepearl répond
``Signature Verified Successfully`` avec le fichier ``.pem`` de la clé qui a signé :

::

   $ openssl pkeyutl -verify -rawin -pubin -inkey meepearl-1.pem -in mariner3d-update.txt -sigfile mariner3d-update.txt.sig

Ajoutez ``mariner3d-update.txt.sig`` au brouillon et publiez-le : c'est seulement
alors que les Meepearl installés la trouvent, et que l'image Docker de cette version
est fabriquée et publiée. La signature est celle des paquets ; elle ne couvre pas
l'image.

Ce qui sert à fabriquer les paquets est figé : Poetry et son module à une version, et
ce dont Meepearl dépend aux fichiers mêmes que nomme ``poetry.lock``, par leurs
empreintes. Les paquets pour ``armhf`` font exception : leurs éléments viennent
compilés pour le Pi Zero W de `piwheels <https://www.piwheels.org/>`_, dont les
fichiers ne sont pas ceux du verrou ; seules leurs versions sont figées.


Reprendre les travaux du projet d'origine
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Meepearl est un outil à part entière, qui s'est appuyé sur `Mariner 2
<https://github.com/mariner3d/mariner>`_ et lui doit énormément. Ce qui s'y fait et
sert ici est repris par une fusion, pour que ses auteurs restent dans l'historique :

::

   $ git remote add upstream https://github.com/mariner3d/mariner.git
   $ git fetch upstream
   $ git log --oneline HEAD..upstream/master
   $ git merge upstream/master

Les noms à l'intérieur sont encore ceux de Mariner : le paquet ``mariner3d``, la commande ``mariner``,
les dossiers, les réglages et les noms dans le code. Ils doivent le rester pour que
ces fusions soient faciles, et pour ceux qui mettent à jour. Quand une fusion apporte
le nom Mariner dans un texte de la page, d'un message ou de la documentation,
écrivez Meepearl à la place, sauf là où le texte dit ce qui vient de Mariner ou a été
essayé avec lui : les premières lignes, la liste des imprimantes et la page des clients
SDCP. ``git grep -w "Mariner 2"`` en trouve la plupart.
Les anciennes entrées du journal des modifications, les remerciements et la
licence le gardent aussi.

``CLAUDE.md``, à la racine du dépôt, dit quels fichiers doivent rester proches de
ceux de l'original, et ce qui va dans des fichiers à part.


La partie de HAP-python gardée ici
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Ce qui parle à l'app Maison d'Apple est une partie de `HAP-python
<https://github.com/ikalchev/HAP-python>`_, dans ``mariner/vendor/pyhap``, sans les
bibliothèques qu'elle demande et dont Meepearl n'a pas l'usage. Les avis de
sécurité connus la concernant sont cherchés avec ceux des bibliothèques, mais rien
n'avertit de lui-même d'une nouvelle version. Rien n'y est modifié à la main. Pour en reprendre
une, avec son numéro à la place de ``6.0.1`` :

::

   $ pip download --no-deps HAP-python==6.0.1
   $ python dist/take-hap-python.py hap_python-6.0.1-py3-none-any.whl

Lisez ensuite ce qui a changé avec ``git diff``, comparez ce qu'elle demande avec
``pyproject.toml``, lancez les essais de ``mariner/server/tests/test_homekit.py``, et
appairez de nouveau un téléphone : une partie de ce que Meepearl y ajoute, dans
``mariner/server/homekit_accessory.py``, dépend de la façon dont HAP-python est fait à
l'intérieur.


Documentation
-------------

Toute la documentation de Meepearl (ce document compris !) est hébergée dans le
dépôt lui-même, sous le dossier ``docs/``, au format
`reStructuredText
<https://www.sphinx-doc.org/en/master/usage/restructuredtext/basics.html>`_
(en anglais). Elle est en deux langues : l'anglais dans ``docs/``, le français
dans ``docs/fr/``, avec les mêmes noms de fichiers. Une page en français dit ce
que dit la page anglaise : les tests vérifient que les titres, les commandes et
les liens sont les mêmes. La documentation est publiée sur GitHub Pages, en
anglais à la racine de https://jpreculeau.github.io/meepearl/ et en français sous
``/fr/``, par le workflow ``.github/workflows/docs-pages.yaml``, chaque fois
qu'un changement de ``docs/`` arrive sur ``master``.

Si vous voulez modifier la documentation, vous pouvez le faire depuis
l'interface de GitHub elle-même et proposer vos changements en Pull Requests,
sans aucun développement local.

Vous pouvez aussi modifier la documentation et la prévisualiser en local. Il
vous faut seulement une copie locale du dépôt de GitHub et `Python
3.11 (ou plus récent) <https://www.python.org/downloads/>`_. Installez les outils
qui construisent la documentation, depuis la racine du dépôt, dans un
environnement virtuel (sous Windows, activez-le avec
``.venv\Scripts\activate``) :

::

   $ python3 -m venv .venv
   $ . .venv/bin/activate
   $ pip install -r docs/requirements.txt

Pour construire la documentation en local, lancez simplement les commandes
suivantes :

::

   $ cd docs
   $ make html
   $ sphinx-build -b html fr _build/html/fr

Ouvrez ensuite ``docs/_build/html/index.html`` dans votre navigateur ; le lien
en haut de chaque page mène à la même page dans l'autre langue.

Sous Windows, un fichier ``make.bat`` existe : vous pouvez le lancer à la place
de ``make html``.

Le wiki du dépôt est une copie de ce guide, pour qui regarde là d'abord. Rien ne s'y
écrit à la main : modifiez ``docs/``, puis refaites la copie, avec
`pandoc <https://pandoc.org/>`_ installé :

::

   $ git clone https://github.com/jpreculeau/meepearl.wiki.git /tmp/wiki
   $ docs/_guide/build.sh /tmp/guide
   $ docs/_guide/wiki.py /tmp/guide /tmp/wiki

Regardez ce qui a changé dans ``/tmp/wiki``, puis validez et poussez depuis là.
