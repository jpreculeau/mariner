<div align="center">

<img src="docs/_static/logo.png" alt="Logo de Meepearl" width="140">

# Meepearl

**Logiciel libre pour imprimantes 3D à résine.**

Une page web, servie par un Raspberry Pi, à ouvrir sur l'ordinateur ou le téléphone.

[![CI](https://img.shields.io/github/actions/workflow/status/jpreculeau/meepearl/ci.yaml?branch=master&label=CI&labelColor=232a36)](https://github.com/jpreculeau/meepearl/actions/workflows/ci.yaml)
[![Documentation](https://img.shields.io/badge/docs-GitHub%20Pages-0e9f92?labelColor=232a36)](https://jpreculeau.github.io/meepearl/)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-e9dfee?labelColor=232a36)](https://www.python.org/downloads/)
[![Licence MIT](https://img.shields.io/badge/license-MIT-e9dfee?labelColor=232a36)](LICENSE.txt)

[Documentation](https://jpreculeau.github.io/meepearl/fr/) ·
[Installation](https://jpreculeau.github.io/meepearl/fr/install.html) ·
[Imprimantes prises en charge](https://jpreculeau.github.io/meepearl/fr/supported-printers.html) ·
[Dépannage](https://jpreculeau.github.io/meepearl/fr/troubleshooting.html) ·
[English](README.md)

<img src="docs/_static/screenshot.png" alt="Interface web de Meepearl" width="860">

</div>

**Meepearl est issu de** [Mariner 2](https://github.com/mariner3d/mariner). Mariner a été
lancé par [Luiz Ribeiro](https://github.com/luizribeiro) en 2020 ; Mariner 2, mené par
Alejandro Mora, le continue avec sa communauté. C'est à leur travail que Meepearl doit de
savoir parler aux imprimantes à carte ChiTu, celles de nombreuses marques comme Elegoo et
Phrozen : un Raspberry Pi relié à l'imprimante remplace la clé USB, et les fichiers arrivent
par le réseau.

Meepearl part de là et prend sa propre direction : il ajoute des services à chaque étape d'une
impression, pour que vous ayez moins à faire. Il peut aussi joindre sans câble une imprimante
déjà en réseau, et piloter les équipements qui l'entourent.

## Fonctionnalités

### Ce qui vient de Mariner

- La page web, pour l'ordinateur et le téléphone, et ses thèmes.
- Envoi des fichiers depuis la page, ou directement depuis le trancheur. SDCP v3.0.0 permet à
  Lychee Slicer et ChiTuBox de piloter l'imprimante comme si elle avait le réseau intégré,
  avec un historique de ses impressions, et UVtools est pris en charge directement.
- Lancement, pause, reprise et arrêt d'une impression ; suivi de l'avancement, de la couche en
  cours et du temps restant.
- Liste des fichiers prêts à imprimer, rangés en dossiers.
- Aperçu des fichiers `.ctb` (chiffrés ou non), `.cbddlp`, `.fdg` et `.photon` : image, durée
  d'impression et réglages de tranchage.
- Les paquets, et le script qui prépare le Raspberry Pi : le disque USB et le port série.

### Ce que Meepearl ajoute

- Examen du contenu de chaque fichier à son arrivée : ce qui y paraît anormal est signalé avant
  l'impression.
- Impression finie à l'heure que vous choisissez, et heure de fin corrigée d'après la durée
  réelle de vos impressions passées.
- Une page d'historique, tenue même sans trancheur connecté, d'où relancer une impression.
- Caméra pour voir l'imprimante, et timelapse de chaque impression.
- Chauffage, ventilation, lumière et messages par Home Assistant. Suivi depuis Maison d'Apple,
  ou depuis tout programme qui parle MQTT.
- Rappels pour changer le film, l'écran ou le filtre.
- Pilotage d'une imprimante déjà en réseau : SDCP v3, avec les fichiers `.goo` d'ELEGOO en plus
  des `.ctb`, ou bien Odyssey et la Prusa SL1 avec leurs fichiers `.sl1` et `.sl1s`.
- Déposez vos fichiers tranchés depuis l'ordinateur ou le téléphone, dans un dossier partagé
  du réseau local (facultatif, avec son propre mot de passe).
- La page en français, un mot de passe pour l'ouvrir, et la sauvegarde des réglages dans
  un fichier.

Plusieurs de ces fonctions n'ont été essayées qu'avec des appareils simulés : la fin
d'[Imprimer pas à pas](https://jpreculeau.github.io/meepearl/fr/how-to.html) en donne la
liste. Restez près de l'imprimante la première fois que vous vous en servez.

Vous n'avez jamais imprimé en résine ?
[Imprimer pas à pas](https://jpreculeau.github.io/meepearl/fr/how-to.html) vous mène du
trancheur au plateau, puis reprend chaque tâche en quelques étapes. La
[documentation](https://jpreculeau.github.io/meepearl/fr/) détaille le reste.

## Imprimantes prises en charge

La communauté de Mariner a confirmé que Mariner fonctionne avec un grand nombre d'imprimantes
MSLA, et Meepearl leur parle de la même façon. Ce sont des modèles de ces marques :

| | | |
| --- | --- | --- |
| Anycubic | Creality | EPAX |
| Elegoo | Peopoly | Phrozen |
| Voxelab | | |

La [liste des imprimantes](https://jpreculeau.github.io/meepearl/fr/supported-printers.html)
donne les modèles.

## Sans garantie ni assistance

Meepearl est un logiciel libre, fourni gratuitement et en l'état, sans garantie d'aucune sorte.
Vous l'installez et l'utilisez sous votre seule responsabilité, y compris pour les dommages causés
à l'imprimante, au matériel relié, aux impressions ou aux données. Dans toute la mesure permise
par la loi applicable, ses auteurs et contributeurs, ceux de Mariner compris, ne peuvent en être
tenus responsables ; rien ici n'écarte une garantie ou une responsabilité que la loi interdit d'exclure.

Aucune assistance n'est fournie : les tickets sont les bienvenus, sans engagement de réponse ni
de correction. La [licence MIT](LICENSE.txt) s'applique.

## Appel à l'aide : essayez-le sur votre imprimante

Ce que Meepearl ajoute à Mariner est fait par une seule personne, qui n'a qu'une imprimante :
une Elegoo Saturn S. Le reste est écrit d'après des protocoles publiés et vérifié avec des
imprimantes simulées. **Si vous avez l'un des appareils de ce tableau, un essai chez vous en
apprendra plus que ces simulations.** Il n'est pas nécessaire de savoir programmer.

| Ce que vous avez | Ce qu'on ne sait pas encore |
| --- | --- |
| Une imprimante qui parle **SDCP v3** par le réseau, une qui utilise **Odyssey**, ou une **Prusa SL1** ou **SL1S** | Si une impression peut être envoyée, lancée, suivie, mise en pause, reprise et arrêtée |
| Une **Elegoo Saturn 3 Ultra** avec le premier SDCP, une **Creality Halot**, ou une **Anycubic** avec Wi-Fi | Si la page donne le même état, le même fichier et la même couche que l'écran de l'imprimante. Meepearl ne fait que les suivre : avec votre aide, il pourrait les piloter |
| Une imprimante à carte ChiTu, par son câble, qui **n'est pas dans la liste** de celles qui ont été essayées | Si elle répond et imprime |
| Une **caméra sur le connecteur à nappe** d'un Raspberry Pi, ou un **Pi Zero W** ou un **Pi 1** | Si les images, le timelapse et le paquet y fonctionnent |
| Une **caméra** qui voit le plateau, quelle qu'elle soit | Si elle [avertit](https://jpreculeau.github.io/meepearl/fr/cameras.html) d'une impression décollée, et laisse les autres tranquilles |
| Un **iPhone** ou un **iPad**, et Meepearl sur un système 64 bits | Si l'imprimante peut être ajoutée à Maison, et si Maison prévient d'une impression : [comment faire](https://jpreculeau.github.io/meepearl/fr/homekit.html) |
| Un téléphone avec **OctoApp** ou **OctoPod** | Si l'application peut entrer, et si elle suit une impression : [comment faire](https://jpreculeau.github.io/meepearl/fr/mobile-apps.html) |
| Une maison qui parle **Matter** (Apple, Google, Amazon, Samsung) et un courtier MQTT | Si l'imprimante y apparaît par Matterbridge : [comment faire](https://jpreculeau.github.io/meepearl/fr/mqtt.html) |
| Un **robot** qui ouvre le capot ou retire le plateau | Si Meepearl peut le lui demander et l'attendre : [comment faire](https://jpreculeau.github.io/meepearl/fr/robots.html) |
| N'importe quelle imprimante à résine | Ce que contient sa cuve et les chiffres de son écran, pour [son profil](https://jpreculeau.github.io/meepearl/fr/supported-printers.html) |

Une imprimante jointe par le réseau ne demande ni Raspberry Pi ni câblage : un ordinateur
du même réseau suffit, avec [Docker](https://docs.docker.com/get-started/get-docker/).

```shell
git clone https://github.com/jpreculeau/meepearl.git
cd meepearl
docker build -t meepearl .
docker run --rm --name meepearl \
    --tmpfs /mnt/usb_share:mode=1777 \
    -p 0.0.0.0:5000:5000 \
    -p 0.0.0.0:5443:5443 \
    meepearl
```

1. Ouvrez `https://localhost:5443`, acceptez le certificat et choisissez un mot de passe.
2. Dans **Réglages**, onglet **Imprimante**, choisissez comment Meepearl joint l'imprimante,
   donnez son adresse et appuyez sur **Enregistrer et essayer**.
3. Regardez si la page d'accueil dit la même chose que l'écran de l'imprimante.
4. Envoyez un petit fichier, tranché pour votre imprimante. Lancez-le, mettez-le en pause,
   reprenez-le, puis arrêtez-le. Si tout s'est bien passé, laissez-en un autre aller jusqu'au
   bout. Une imprimante que Meepearl ne fait que suivre n'a aucun de ces boutons : lancez
   l'impression depuis son propre écran, et regardez si la page donne le même état, le même
   fichier et la même couche, jusqu'à la fin.

**Restez à côté de l'imprimante**, comme pour toute première impression, avec son écran et son
interrupteur à portée de main. Rien n'est gardé après Ctrl+C : ni les fichiers, ni les réglages.

Ensuite, [racontez comment cela s'est passé](https://github.com/jpreculeau/meepearl/issues/new?template=printer_test.md),
que tout ait fonctionné ou non. Votre imprimante se joint d'une façon qui n'est pas citée
ici ? Dites-le aussi, avec un lien vers ce que son fabricant publie à ce sujet.

## Installation

Meepearl tourne sur un Raspberry Pi (ou un ordinateur monocarte semblable) relié à
l'imprimante. Le [guide](https://jpreculeau.github.io/meepearl/fr/requirements.html)
vous conduit de ce qu'il faut acheter jusqu'à la première
impression : le Raspberry Pi et les câbles, le câblage, la carte microSD, le
paquet, le disque USB et le port série, puis la première visite.

Difficulté : intermédiaire. Il faut ouvrir l'imprimante, brancher trois fils sur sa carte
contrôleur (parfois après avoir soudé des broches sur le Raspberry Pi), écrire une carte
microSD, ouvrir une session ssh et lancer un script. Le câblage est la partie délicate. Avec
une imprimante que Meepearl peut piloter par le réseau (pas encore essayé sur une vraie), il
n'y a rien à ouvrir ni à câbler.

Aucune version de Meepearl n'est encore publiée. D'ici la première, prenez le `.deb`
que fabrique une exécution du workflow sur GitHub, ou fabriquez l'image Docker depuis les
sources : la page
[Installer Meepearl](https://jpreculeau.github.io/meepearl/fr/install.html) dit comment.

Quand il y en aura une, téléchargez le paquet de votre système sur la
[page des versions](https://github.com/jpreculeau/meepearl/releases) du projet,
puis installez-le depuis le fichier.

**Debian / Raspberry Pi OS**

Prenez le `.deb` fait pour votre version de Debian (`bookworm` ou `trixie`,
voir `VERSION_CODENAME` dans `/etc/os-release`) et pour votre architecture. Un
Raspberry Pi sous Raspberry Pi OS 64 bits demande `arm64` ; un Raspberry Pi OS
32 bits et les premiers modèles (Pi Zero W et Pi 1) demandent `armhf` :
`dpkg --print-architecture` le dit. Le fichier s'appelle
`meepearl_<version>-1+<codename>_<arch>.deb`. Installez-le depuis le dossier où
il se trouve, ici pour un Raspberry Pi sous trixie :

```shell
sudo apt install ./meepearl_<version>-1+trixie_arm64.deb
```

Le paquet de Mariner, `mariner3d`, est installé ? Installez celui-ci par-dessus : il prend
sa place et reprend vos réglages. Faites-le quand aucune impression n'est en cours : voir
[Venir de Mariner](https://jpreculeau.github.io/meepearl/fr/upgrading-and-uninstalling.html).

**Rocky Linux / RHEL / AlmaLinux 9**

Prenez le `.rpm` de votre architecture (`x86_64` ou `aarch64`) et installez-le.

```shell
sudo dnf install ./meepearl-<version>-1.el9.<arch>.rpm
```

**Docker**

```shell
docker run -d \
    --name meepearl \
    --device /dev/ttyUSB0:/dev/serial0 \
    -v /mnt/usb_share:/mnt/usb_share \
    -v meepearl-state:/var/lib/meepearl \
    -p 0.0.0.0:5000:5000 \
    -p 0.0.0.0:5443:5443 \
    ghcr.io/jpreculeau/meepearl
```

L'image est publiée sur GitHub Container Registry sous le nom
`ghcr.io/jpreculeau/meepearl`. Le volume `meepearl-state` garde le mot de passe et
les réglages de Meepearl ; remplacez `/dev/ttyUSB0` par votre port série.

Une fois le paquet installé, le script d'installation configure la partition de
démarrage, le disque USB et le port série sous Raspberry Pi OS et Armbian, puis
demande le mot de passe de Meepearl (il faut un terminal ;
une session SSH ordinaire convient), démarre Meepearl et donne l'adresse à ouvrir.
Lancez-le ainsi, puis redémarrez le Raspberry Pi :

```shell
sudo meepearl-setup-pi
```

`--only usb` ne fait que le disque et le port série, `--only password` que le
mot de passe et le démarrage. `--only certificate` obtient auprès de Let's
Encrypt un certificat pour le nom par lequel vous joignez Meepearl depuis
Internet. `--only firewall` met un pare-feu en route pour 5 minutes, à l'essai
(rendu définitif par
`--only firewall --confirm` depuis une nouvelle session ssh, retiré
par `--only firewall --undo`) : depuis les adresses qui ne sont pas locales,
seule la page de Meepearl répond. `--check` regarde seulement ce qui reste à
faire pour que Meepearl soit joignable depuis Internet. Voir [Réseau local et
Internet](https://jpreculeau.github.io/meepearl/fr/internet.html).

## Développement

Installez les dépendances Python et lancez le serveur. Depuis la racine du dépôt,
il lit le `config.toml` qui s'y trouve ; pour l'interface de développement, mettez-y
le port 5050 et désactivez HTTPS, comme le dit le guide de contribution :

```shell
poetry install
poetry run meepearl
```

Lancez l'interface, sur le port 3000 ; elle renvoie `/api` vers le port 5050 :

```shell
cd frontend/
npm install
npm run dev
```

Tests, vérification du style et des types :

```shell
poetry run green && poetry run black . && poetry run flake8 && poetry run pyre check
```

Le [guide de contribution](https://jpreculeau.github.io/meepearl/fr/contributing.html)
décrit tout le travail de développement.

## Documentation

La documentation est publiée sur [GitHub
Pages](https://jpreculeau.github.io/meepearl/fr/) et couvre le matériel,
l'installation, le dépannage et la contribution.

[Cet article de blog](https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/) de Luiz
Ribeiro, qui a lancé Mariner, explique en anglais l'installation de bout en bout, avec des
photos des modifications faites à une Elegoo Mars Pro.

## Remerciements et licence

Meepearl est développé par [jpreculeau](https://github.com/jpreculeau) à partir du code de
[Mariner 2](https://github.com/mariner3d/mariner), dont les travaux utiles continuent d'être
repris. Merci à [Luiz Ribeiro](https://github.com/luizribeiro), à Alejandro Mora, à [tous ceux
qui y ont contribué](https://github.com/mariner3d/mariner/graphs/contributors) et à la
communauté qui a essayé Mariner sur ses imprimantes.

Ce que Meepearl ajoute est réalisé avec Claude, l'IA d'Anthropic.

Licence MIT, comme Mariner. Voir [LICENSE.txt](LICENSE.txt).
