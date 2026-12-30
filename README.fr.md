<div align="center">

<img src="docs/_static/logo.png" alt="Logo de Meepearl" width="140">

# Meepearl

**Commande à distance des imprimantes 3D à résine MSLA équipées de contrôleurs ChiTu.**

Suivez, envoyez et lancez vos impressions en Wi-Fi, depuis n'importe quel navigateur.

[![CI](https://github.com/jpreculeau/meepearl/actions/workflows/ci.yaml/badge.svg)](https://github.com/jpreculeau/meepearl/actions/workflows/ci.yaml)
[![Documentation](https://img.shields.io/badge/docs-GitHub%20Pages-blue)](https://jpreculeau.github.io/meepearl/)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)](https://www.python.org/downloads/)
[![Licence MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE.txt)

[Documentation](https://jpreculeau.github.io/meepearl/fr/) ·
[Installation](https://jpreculeau.github.io/meepearl/fr/install.html) ·
[Imprimantes prises en charge](https://jpreculeau.github.io/meepearl/fr/supported-printers.html) ·
[Dépannage](https://jpreculeau.github.io/meepearl/fr/troubleshooting.html) ·
[English](README.md)

<img src="docs/_static/screenshot.png" alt="Interface web de Meepearl" width="860">

</div>

Meepearl donne un accès réseau complet aux imprimantes à résine à carte ChiTu. Il
offre aussi d'autres services, qui s'intègrent dans le déroulement d'une impression
pour faciliter la vie.

Pour les imprimantes déjà en réseau, il pilote les équipements de l'imprimante et
ceux qui l'entourent, pour faciliter les impressions.

## Fonctionnalités

- Interface web pour l'ordinateur comme pour le téléphone.
- Envoi des fichiers à imprimer par l'interface web, en Wi-Fi.
- Suivi à distance de l'impression : avancement, couche en cours, temps
  restant.
- Commande à distance de l'imprimante : lancer une impression, la mettre en
  pause, la reprendre ou l'arrêter.
- Impression finie à l'heure que vous choisissez, et heure de fin corrigée par la durée réelle
  de vos impressions passées. Pas encore essayé sur une vraie impression : restez près de la
  première.
- Liste des fichiers prêts à être imprimés, et réimpression depuis l'historique.
- Imprimante vue par une caméra, et timelapse de chaque impression.
- Chauffage, ventilation, lumière et messages par Home Assistant, ou suivi depuis Maison
  d'Apple ou tout programme qui parle MQTT. Maison a été essayée avec un programme qui se
  comporte comme un iPhone, pas encore avec un iPhone.
- Rappels pour changer le film, l'écran ou le filtre.
- Sauvegardez vos réglages dans un fichier, sans vos mots de passe, et remettez-les sur une autre carte.
- Faites examiner chaque fichier à son arrivée, pour ce qui peut y être trouvé d'anormal.
- Aperçu des fichiers `.ctb`, `.cbddlp`, `.fdg` et `.photon` : image, durée
  d'impression et réglages de tranchage.
- Aperçu des fichiers `.ctb` chiffrés.
- Pilotage par le réseau aussi : SDCP v3, ou Odyssey et la Prusa SL1 avec
  leurs fichiers `.sl1` et `.sl1s`.
  Pas encore essayé sur une vraie imprimante : voyez plus bas comment aider.
- Impression en réseau : vos fichiers partent directement du trancheur.
  Meepearl parle SDCP v3.0.0 : Lychee Slicer et ChiTuBox le découvrent et le
  pilotent comme si l'imprimante avait le réseau intégré, et UVtools est pris en charge
  directement.

Vous n'avez jamais imprimé en résine ?
[Imprimer pas à pas](https://jpreculeau.github.io/meepearl/fr/how-to.html) va du trancheur au
plateau, puis donne chaque tâche en quelques étapes. Pour en savoir plus sur les
fonctionnalités, lisez la [documentation](https://jpreculeau.github.io/meepearl/fr/).

## Imprimantes prises en charge

Meepearl fonctionne avec un grand nombre d'imprimantes MSLA, dont des modèles
de ces marques :

| | | |
| --- | --- | --- |
| Anycubic | Creality | EPAX |
| Elegoo | Peopoly | Phrozen |
| Voxelab | | |

La [liste des imprimantes prises en
charge](https://jpreculeau.github.io/meepearl/fr/supported-printers.html) donne les modèles qui ont été essayés.

## Appel à l'aide : essayez-le sur votre imprimante

Meepearl est l'œuvre d'une seule personne, qui n'a qu'une imprimante : une Elegoo Saturn S.
Le reste est écrit d'après des protocoles publiés et vérifié avec des imprimantes simulées. **Si vous
avez l'une de celles-ci, une demi-heure de votre temps en apprend plus que tout cela.** Il
n'est pas nécessaire de savoir programmer.

| Ce que vous avez | Ce qu'on ne sait pas encore |
| --- | --- |
| Une imprimante qui parle **SDCP v3** par le réseau, une qui utilise **Odyssey**, ou une **Prusa SL1** ou **SL1S** | Si une impression peut être envoyée, lancée, suivie, mise en pause, reprise et arrêtée |
| Une **Elegoo Saturn 3 Ultra** avec le premier SDCP, une **Creality Halot**, ou une **Anycubic** avec Wi-Fi | Si la page donne le même état, le même fichier et la même couche que l'écran de l'imprimante. Meepearl ne fait que les suivre : avec votre aide, il pourrait les piloter |
| Une imprimante à carte ChiTu, par son câble, qui **n'est pas dans la liste** de celles qui ont été essayées | Si elle répond et imprime |
| Une **caméra sur le connecteur à nappe** d'un Raspberry Pi, ou un **Pi Zero W** ou un **Pi 1** | Si les images, le timelapse et le paquet y fonctionnent |
| Un **iPhone** ou un **iPad**, et Meepearl sur un système 64 bits | Si l'imprimante peut être ajoutée à Maison, et si Maison prévient d'une impression : [comment faire](https://jpreculeau.github.io/meepearl/fr/homekit.html) |
| Une maison qui parle **Matter** (Apple, Google, Amazon, Samsung) et un courtier MQTT | Si l'imprimante y apparaît par Matterbridge : [comment faire](https://jpreculeau.github.io/meepearl/fr/mqtt.html) |
| Un **robot** qui ouvre le capot ou retire le plateau | Si Meepearl peut le lui demander et l'attendre : [comment faire](https://jpreculeau.github.io/meepearl/fr/robots.html) |
| N'importe quelle imprimante à résine | Ce que contient sa cuve et les chiffres de son écran, pour [son profil](https://jpreculeau.github.io/meepearl/fr/supported-printers.html) |

Une imprimante jointe par le réseau ne demande ni Raspberry Pi ni branchement : un ordinateur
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
même si tout a fonctionné, et plus encore si ce n'est pas le cas. Votre imprimante se joint d'une façon
qui n'est pas citée ici ? Dites-le aussi, avec un lien vers ce que son fabricant publie à ce sujet.

## Installation

Meepearl tourne sur un Raspberry Pi (ou un ordinateur monocarte semblable) relié à
l'imprimante. Le [guide](https://jpreculeau.github.io/meepearl/fr/requirements.html)
vous conduit de ce qu'il faut acheter jusqu'à la première
impression : le Raspberry Pi et les câbles, le branchement, la carte microSD, le
paquet, le disque USB et le port série, puis la première visite.

Aucune version de Meepearl n'est encore publiée. D'ici la première, prenez le `.deb`
d'une exécution, ou fabriquez l'image Docker depuis les sources : la page
[Installer Meepearl](https://jpreculeau.github.io/meepearl/fr/install.html) dit comment.

Quand il y en aura une, téléchargez le paquet de votre système sur la
[page des versions](https://github.com/jpreculeau/meepearl/releases) de ce fork,
puis installez-le depuis le fichier.

**Debian / Raspberry Pi OS**

Prenez le `.deb` fait pour votre version de Debian (`bookworm` ou `trixie`,
voir `VERSION_CODENAME` dans `/etc/os-release`) et pour votre architecture. Un
Raspberry Pi sous Raspberry Pi OS 64 bits demande `arm64` ; un Raspberry Pi OS
32 bits et les premiers modèles (Pi Zero W et Pi 1) demandent `armhf` :
`dpkg --print-architecture` le dit. Le fichier s'appelle
`mariner3d_<version>-1+<codename>_<arch>.deb`. Installez-le depuis le dossier où
il se trouve, ici pour un Raspberry Pi sous trixie :

```shell
sudo apt install ./mariner3d_<version>-1+trixie_arm64.deb
```

Vous aviez le paquet d'origine, installé depuis son propre dépôt ? Installez
celui-ci par-dessus, comme ci-dessus : vos réglages dans `/etc/mariner`
restent (si apt demande quoi faire de `config.toml`, appuyez sur Entrée pour
garder le vôtre). Une fois celui-ci installé, retirez le trousseau de clés de ce
dépôt, pour qu'un prochain `apt upgrade` ne ramène pas le paquet d'origine :

```shell
sudo apt purge alejandro-md-keyring
```

apt montre ce qu'il va retirer : le trousseau seul. S'il liste aussi
`mariner3d`, répondez `n` : le `mariner3d` installé est encore celui d'origine,
installez donc d'abord ce paquet-ci.

**Rocky Linux / RHEL / AlmaLinux 9**

Prenez le `.rpm` de votre architecture (`x86_64` ou `aarch64`) et installez-le.

```shell
sudo dnf install ./mariner3d-<version>-1.el9.<arch>.rpm
```

**Docker**

```shell
docker run -d \
    --name mariner \
    --device /dev/ttyUSB0:/dev/serial0 \
    -v /mnt/usb_share:/mnt/usb_share \
    -v mariner-state:/var/lib/mariner \
    -p 0.0.0.0:5000:5000 \
    -p 0.0.0.0:5443:5443 \
    ghcr.io/jpreculeau/meepearl
```

L'image est publiée sur GitHub Container Registry sous le nom
`ghcr.io/jpreculeau/meepearl`. Le volume `mariner-state` garde le mot de passe et
les réglages de Meepearl ; remplacez `/dev/ttyUSB0` par votre port série.

Une fois le paquet installé, le script d'installation configure la partition de
démarrage, le disque USB et le port série sous Raspberry Pi OS et Armbian, puis
demande le mot de passe de Meepearl (il faut un terminal ;
une session SSH ordinaire convient), démarre Meepearl et donne l'adresse à ouvrir.
Lancez-le ainsi, puis redémarrez le Raspberry Pi :

```shell
sudo mariner3d-setup-pi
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
poetry run mariner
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

[Cet article de
blog](https://l9o.dev/posts/controlling-an-elegoo-mars-pro-remotely/) (en
anglais) explique l'installation de bout en bout, avec des photos des
modifications faites à une Elegoo Mars Pro.

## Remerciements et licence

Meepearl est un outil à part entière, développé par
[jpreculeau](https://github.com/jpreculeau). Il s'est appuyé sur
[Mariner 2](https://github.com/mariner3d/mariner) et va dans une autre direction. Il
doit énormément à Mariner, lancé par
[Luiz Ribeiro](https://github.com/luizribeiro) en 2020, et à tous ceux qui y ont
travaillé depuis. Merci à eux.

Le code de Meepearl est réalisé avec Claude, l'IA d'Anthropic.

Licence MIT, comme Mariner. Voir [LICENSE.txt](LICENSE.txt).
