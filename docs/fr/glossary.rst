Glossaire
=========

Les mots que les autres pages emploient, et que vous ne connaissez peut-être pas
encore.

.. glossary::

   architecture
     Le type de processeur d'un ordinateur. Le paquet de Mariner est fait pour
     ``arm64`` (un Raspberry Pi sous Raspberry Pi OS 64 bits), ``amd64`` (un
     ordinateur 64 bits ordinaire) ou ``armhf`` (Raspberry Pi OS 32 bits). Voir
     :doc:`install`.

   box Internet (routeur)
     Votre box Internet (le routeur) relie votre réseau local à Internet. Sa
     propre page liste les appareils de votre réseau, avec leurs adresses. Voir
     :doc:`flash-the-card`.

   certificat
     Un fichier qui prouve à votre navigateur qui se trouve à l'autre bout d'une
     connexion. Mariner fabrique le sien : le navigateur avertit donc, au début,
     qu'il n'est pas de confiance. La connexion est chiffrée malgré tout. Voir
     :doc:`https`.

   clé d'accès (passkey)
     Un moyen de se connecter à Mariner depuis Internet avec votre téléphone ou
     votre ordinateur et son propre verrou (empreinte, visage ou code de
     déverrouillage). Elle remplace à la fois le mot de passe et le code à usage
     unique. Certains appareils l'appellent *passkey* : c'est la même chose sous un autre
     nom. Voir :doc:`password-and-settings`.

   code à usage unique
     Un code à six chiffres que vous donne une application de votre téléphone, et
     qui change toutes les trente secondes. Depuis Internet, vous le tapez après
     votre mot de passe. Voir :doc:`password-and-settings`.

   condensat (hash)
     Le résultat d'un calcul sur un mot de passe, qu'on ne peut pas retransformer
     en mot de passe. Mariner garde un condensat : il ne peut donc pas relire le
     mot de passe. Voir :doc:`password-and-settings`.

   couche
     Une tranche de l'objet dans une impression. La page montre la couche en
     cours et le nombre total de couches. Voir
     :doc:`first-visit-and-first-print`.

   .deb (fichier)
     Le format de fichier d'un paquet, celui que Debian et Raspberry Pi OS
     installent. Son nom dit pour quelle version et pour quelle architecture il
     est fait. Voir :doc:`install`.

   gadget USB (USB gadget)
     Un mode du Raspberry Pi dans lequel il présente un disque USB à l'appareil
     branché sur son port USB : c'est le disque USB que voit l'imprimante. Ici,
     elle voit le disque qui contient les
     fichiers à imprimer. Voir :doc:`setup-script`.

   HTTPS
     La façon dont un navigateur parle à la page de Mariner : la connexion est
     chiffrée, et ce qui passe sur le réseau ne peut donc pas être lu par
     d'autres. Voir :doc:`https`.

   nom de code (codename)
     Le nom court d'une version de Debian, comme ``bookworm`` (Debian 12) ou
     ``trixie`` (Debian 13). Le nom d'un fichier de paquet dit pour quel nom de
     code il est fait. Voir :doc:`install`.

   nom public
     Le nom, sur Internet, qui mène à votre box Internet, et de là à Mariner.
     Voir :doc:`password-and-settings`.

   paquet
     Un fichier qui contient un programme et ce dont il a besoin, prêt à être
     installé avec une seule commande. Mariner se présente sous forme de paquet.
     Voir :doc:`install`.

   pare-feu (firewall)
     Un ensemble de règles du système qui décide quelles connexions réseau sont
     acceptées et lesquelles sont refusées. Mariner peut en mettre un en place
     sur le Raspberry Pi qui le fait tourner, pour que, depuis l'extérieur du réseau local, seule sa
     page HTTPS réponde. Voir `Local network and Internet
     <https://jpreculeau.github.io/mariner/internet.html>`__ (en anglais).

   port
     Un numéro qui dit à un ordinateur à quel programme une connexion est
     destinée. Par défaut, Mariner répond sur le port 5443 pour sa page HTTPS et
     sur le port 5000 pour l'adresse sans HTTPS. Voir :doc:`https`.

   port série
     Une liaison qui envoie les données un bit après l'autre, sur quelques
     fils. Mariner parle à l'imprimante par un tel port : ``/dev/serial0`` sur le
     Raspberry Pi. Voir :doc:`hardware-setup`.

   Raspberry Pi
     Le petit ordinateur qui fait tourner Mariner et qui est relié à
     l'imprimante, ou tout ordinateur monocarte semblable. L'interface l'appelle
     « l'ordinateur qui fait tourner Mariner ». Voir :doc:`hardware-setup`.

   réseau local
     Le réseau de votre maison ou de votre atelier : les appareils qui partagent
     la même box Internet. Voir `Local network and Internet
     <https://jpreculeau.github.io/mariner/internet.html>`__ (en anglais).

   ssh
     Un moyen de taper des commandes sur un autre ordinateur par le réseau,
     depuis un terminal de votre propre ordinateur. Voir :doc:`flash-the-card`.

   sudo
     Une commande qui exécute la commande qui la suit avec les droits de
     l'administrateur. Elle peut vous demander le mot de passe de votre compte.
     Voir :doc:`install`.

   terminal
     Une fenêtre où l'on tape des commandes, au lieu de cliquer sur des
     boutons. Votre ordinateur en a un ; une session ``ssh`` ouvre un terminal sur
     le Raspberry Pi.

   TOTP
     La norme qu'utilise l'application de votre téléphone pour fabriquer le code
     à usage unique. Toute application qui parle TOTP convient. Voir :doc:`password-and-settings`.

   trancheur
     Le programme qui transforme un modèle 3D en fichier que lit une imprimante.
     Vous y choisissez le modèle de votre imprimante. Voir
     :doc:`first-visit-and-first-print`.
