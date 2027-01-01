Ce que dit la page quand quelque chose ne va pas
================================================

Quand une demande n'aboutit pas, la page de Meepearl dit pourquoi en quelques mots, à côté de
ce que vous faisiez : dans un petit message qui reste jusqu'à ce que vous le fermiez, ou sous
le formulaire que vous remplissiez. Cette page liste ces mots, avec ce qu'il faut faire
ensuite.

Les mots donnés ici sont ceux de l'interface en français, tels que la page les
affiche. Quand l'interface est réglée en anglais, elle dit la même chose en
anglais, souvent un peu plus en détail : les messages anglais nomment le fichier
ou donnent un nombre.

Pour trouver un message, cherchez ses premiers mots dans cette page. Une partie de message qui
change d'une fois à l'autre, comme un nombre ou une liste, est écrite en *italique* ici. Le
code à côté de chaque message est ce qu'un script ou un journal en montre ; le code dit de quoi
parle le message, même quand ses mots diffèrent un peu.


La connexion
~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Ce que dit la page
     - Code
     - Que faire

   * - Ce n'est pas le mot de passe.

       Ce n'est pas le mot de passe, ou pas le code du moment. Un code ne sert qu'une fois : s'il a déjà servi, attendez le suivant.
     - ``wrong_password``
     - Retapez le mot de passe. Depuis Internet, le code à usage unique est demandé lui aussi. Si le mot de passe est perdu, voir :ref:`Un mot de passe perdu`.

   * - Trop de tentatives échouées. Réessayez dans *un nombre* s.
     - ``too_many_attempts``
     - Attendez le temps indiqué, puis réessayez. Voir :ref:`Se connecter et se déconnecter`.

   * - Depuis Internet, la connexion demande un code à usage unique en plus du mot de passe, et aucun n'est configuré. Configurez-le depuis le réseau local, dans les réglages de Meepearl.
     - ``code_not_set``
     - Connectez-vous depuis le réseau local et configurez le code à usage unique dans les réglages, ou lancez ``sudo meepearl set-code`` sur le Raspberry Pi. Voir :ref:`Le code à usage unique`.

   * - La connexion depuis Internet avec le mot de passe est fermée, après trop de tentatives échouées, jusqu'à ce que quelqu'un se connecte depuis le réseau local. Une clé d'accès permet toujours de se connecter ; les autres moyens d'en sortir sont dans la documentation, rubrique Dépannage.
     - ``code_locked``
     - Connectez-vous depuis le réseau local : la connexion depuis Internet avec le mot de passe se rouvre alors. Entre-temps, une clé d'accès permet toujours de se connecter. Voir :ref:`Le code à usage unique`.

   * - Ce n'est pas le code du moment. Vérifiez que le téléphone a bien enregistré la clé et que son horloge est à l'heure.
     - ``wrong_code``
     - Vérifiez que l'horloge du téléphone est à l'heure, puis tapez le code qu'il affiche maintenant. Voir :ref:`Le code à usage unique`.

   * - Trop de tentatives de connexion ont échoué depuis Internet. La connexion depuis Internet est fermée pendant *un nombre* min ; elle reste possible depuis le réseau local.
     - ``sign_in_closed``
     - Attendez le temps indiqué, ou connectez-vous depuis le réseau local. Voir :ref:`Se connecter depuis Internet`.

   * - Connectez-vous d'abord.
     - ``login_required``
     - Connectez-vous avec le mot de passe, puis recommencez. Voir :ref:`Se connecter et se déconnecter`.

   * - Aucun mot de passe n'a encore été choisi.
     - ``password_not_set``
     - Ouvrez la page de Meepearl dans un navigateur et choisissez-y un mot de passe, ou lancez ``sudo meepearl set-password`` sur le Raspberry Pi. Voir :ref:`Choisir le mot de passe`.

   * - Un mot de passe a déjà été choisi. Connectez-vous avec celui-ci.
     - ``password_already_set``
     - Connectez-vous avec le mot de passe. S'il est perdu, voir :ref:`Un mot de passe perdu`.

   * - Aucun mot de passe n'a été donné.
     - ``password_missing``
     - Tapez le mot de passe et réessayez. Un script l'envoie sous forme de texte, dans un objet JSON. Voir :ref:`Choisir le mot de passe`.

   * - Ce mot de passe contient autre chose que du texte. Choisissez-en un autre.
     - ``password_not_text``
     - Choisissez un mot de passe fait de caractères ordinaires, tapés au clavier. Voir :ref:`Choisir le mot de passe`.

   * - Ce mot de passe fait partie des premiers que n'importe qui essaierait. Choisissez-en un autre.
     - ``password_too_common``
     - Choisissez un mot de passe moins facile à deviner. Voir :ref:`Choisir le mot de passe`.

   * - Un mot de passe compte au plus 1024 caractères.
     - ``password_too_long``
     - Choisissez un mot de passe d'au plus 1024 caractères. Voir :ref:`Choisir le mot de passe`.

   * - Un mot de passe compte au moins 14 caractères.
     - ``password_too_short``
     - Choisissez un mot de passe plus long : au moins 14 caractères. Voir :ref:`Choisir le mot de passe`.

   * - Ce navigateur est déconnecté, mais Meepearl n'a pas pu l'enregistrer : le dossier où il garde son mot de passe et ses réglages ne peut pas être écrit. Le disque est peut-être plein ou en lecture seule.
     - ``signed_out_not_kept``
     - Libérez de la place sur le disque où Meepearl garde son mot de passe et ses réglages, ou rendez ce dossier accessible en écriture, puis déconnectez-vous de nouveau. Voir :doc:`password-and-settings`.

   * - Meepearl ne peut pas utiliser le dossier où il garde son mot de passe, ou le mot de passe qui s'y trouve : sa page reste fermée.
     - ``state_unavailable``
     - Sur le Raspberry Pi qui fait tourner Meepearl, le journal de Meepearl indique le dossier : faites de ce dossier, et de tout ce qu'il contient, la propriété du compte sous lequel tourne Meepearl (il se nomme meepearl), vérifiez qu'il est accessible en écriture, puis redémarrez Meepearl. Voir :doc:`password-and-settings`.

   * - Cette page n'est plus à jour. Rechargez-la et réessayez.
     - ``token_refused``
     - Rechargez la page et réessayez. Un script demande d'abord un jeton à /api/csrf_token, et l'envoie dans X-CSRFToken avec le cookie qui l'accompagne. Voir :doc:`troubleshooting`.

   * - Cette clé d'accès est déjà enregistrée.
     - ``passkey_already_there``
     - Il n'y a rien à faire : la clé est dans la liste, sous Réglages. Voir :ref:`Ajouter une clé d'accès`.

   * - Le compteur de cette clé d'accès a reculé : il en existe peut-être une copie. Connectez-vous autrement, supprimez-la dans les réglages et enregistrez-la à nouveau.
     - ``passkey_copied``
     - Connectez-vous autrement, supprimez la clé dans Réglages et ajoutez-la de nouveau. Voir :ref:`Les clés d'accès dans le journal des connexions`.

   * - Ce nom ne peut pas être utilisé : *un nombre* caractères au plus, sur une seule ligne, sans caractère invisible ni trop récent (certains émojis).
     - ``passkey_name_invalid``
     - Donnez un nom de 40 caractères au plus, sur une seule ligne, avec des caractères ordinaires. Voir :ref:`Ajouter une clé d'accès`.

   * - Cette clé d'accès n'est plus enregistrée.
     - ``passkey_not_found``
     - Regardez la liste des clés sous Réglages : la clé est peut-être déjà supprimée. Voir :ref:`Supprimer une clé d'accès`.

   * - Cette clé d'accès n'est plus en cours de création : cela a pris trop de temps, ou quelque chose a changé entre-temps. Recommencez.
     - ``passkey_not_started``
     - Appuyez de nouveau sur « Ajouter une clé d'accès ». Voir :ref:`Ajouter une clé d'accès`.

   * - Cette clé d'accès n'a pas été acceptée.
     - ``passkey_refused``
     - Connectez-vous autrement, regardez la liste des clés sous Réglages, et ajoutez de nouveau la clé si elle n'y est pas. Voir :ref:`Clés d'accès et connexion`.

   * - Depuis Internet, cela vous déconnecterait de cette page : connectez-vous d'abord avec une clé d'accès, ou activez cette option depuis le réseau local.
     - ``passkey_session_needed``
     - Connectez-vous d'abord avec une clé d'accès, ou activez le réglage depuis le réseau local. Voir :ref:`Clés d'accès seules depuis Internet`.

   * - Cette connexion a pris trop de temps, ou a déjà servi. Recommencez.
     - ``passkey_sign_in_expired``
     - Appuyez de nouveau sur « Utiliser une clé d'accès ». Voir :ref:`Clés d'accès et connexion`.

   * - Le nombre maximal d'applications ayant une clé est atteint. Retirez-en une d'abord.
     - ``app_keys_full``
     - 20 applications ont une clé. Retirez-en une qui ne sert plus, puis laissez entrer la nouvelle. Voir :ref:`help-apps-link`.

   * - Cette application n'attend plus de réponse. Refaites la demande depuis l'application.
     - ``app_request_gone``
     - Elle a attendu plus de cinq minutes, a eu sa réponse depuis une autre page, ou Meepearl a redémarré. Refaites la demande depuis l'application. Voir :ref:`help-apps-link`.

   * - *un nombre* clés d'accès sont déjà enregistrées, le maximum. Supprimez-en une d'abord.
     - ``passkeys_full``
     - Supprimez une clé que vous n'utilisez plus, puis ajoutez la nouvelle. Voir :ref:`Supprimer une clé d'accès`.

   * - Ajoutez d'abord une clé d'accès : sans elle, personne ne pourrait se connecter depuis Internet.
     - ``passkeys_none``
     - Ajoutez d'abord une clé d'accès, puis activez le réglage. Voir :ref:`Clés d'accès seules depuis Internet`.

   * - Une clé d'accès se crée et s'utilise avec la page ouverte à son nom public en HTTPS, pas à une adresse.
     - ``passkeys_not_here``
     - Ouvrez la page au nom public de Meepearl en HTTPS, puis utilisez ou ajoutez la clé. Voir :ref:`Ce qu'il faut pour une clé d'accès`.

   * - Depuis Internet, vous ne pouvez vous connecter à Meepearl qu'avec une clé d'accès. Utilisez-en une, ou connectez-vous depuis le réseau local.
     - ``passkeys_only``
     - Connectez-vous avec une clé d'accès, ou depuis le réseau local avec le mot de passe. Voir :ref:`Clés d'accès et connexion`.

   * - C'est la dernière clé d'accès, et depuis Internet seules les clés d'accès permettent de se connecter. Désactivez d'abord cette option, ou ajoutez une autre clé.
     - ``passkeys_only_last_key``
     - Désactivez d'abord « Clés d'accès seules depuis Internet », ou ajoutez une autre clé. Voir :ref:`Clés d'accès seules depuis Internet`.

   * - Les clés d'accès exigent un nom public pour Meepearl, écrit comme printer.example.org : sans https://, sans port, et pas un numéro comme 192.168.1.20. Réglez public_name sous [internet] dans sa configuration, puis redémarrez Meepearl.
     - ``passkeys_unavailable``
     - Réglez ``public_name`` sous ``[internet]`` dans le fichier de configuration, puis redémarrez Meepearl. Voir :ref:`La section [internet]`.

   * - La clé d'accès a été créée à une autre adresse que celle que Meepearl attend : son nom public, avec le port réglé dans public_port. Ouvrez la page à cette adresse, ou réglez public_port, sous [internet] dans la configuration de Meepearl, sur le port qu'écoute le routeur, redémarrez Meepearl, puis recommencez.
     - ``passkey_wrong_origin``
     - Ouvrez la page au nom public, ou réglez ``public_port``, redémarrez Meepearl et recommencez. Voir :ref:`Ce qu'il faut pour une clé d'accès`.

   * - La clé d'accès a été créée pour un autre nom que celui de Meepearl. Recommencez depuis son nom public.
     - ``passkey_wrong_site``
     - Recommencez depuis le nom public de Meepearl. Voir :ref:`Ce qu'il faut pour une clé d'accès`.

   * - La clé d'accès ne répond pas à ce qui était demandé. Recommencez.
     - ``passkey_wrong_challenge``
     - Recommencez. Voir :ref:`Ajouter une clé d'accès`.

   * - Ce que le navigateur a envoyé était destiné à autre chose. Recommencez.
     - ``passkey_wrong_type``
     - Recommencez. Voir :ref:`Ajouter une clé d'accès`.

   * - Ce que le navigateur a envoyé pour la clé d'accès est illisible. Recommencez.
     - ``passkey_malformed``
     - Recommencez. Voir :ref:`Ajouter une clé d'accès`.

   * - L'appareil n'a pas vérifié qui était là (empreinte, visage ou code). Utilisez-en un qui le fait, ou activez son verrouillage.
     - ``passkey_user_not_verified``
     - Utilisez un appareil qui vérifie qui est là par une empreinte, un visage ou un code, ou activez le verrouillage de celui-ci. Voir :ref:`Ce qu'il faut pour une clé d'accès`.

   * - Cet appareil crée un type de clé que Meepearl n'accepte pas. Essayez-en un autre.
     - ``passkey_key_not_supported``
     - Essayez un autre appareil. Voir :ref:`Ce qu'il faut pour une clé d'accès`.


Fichiers et envois
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Ce que dit la page
     - Code
     - Que faire

   * - Ce fichier dépasse la taille que Meepearl accepte.
     - ``file_too_large``
     - Envoyez un fichier plus petit. La taille maximale se règle avec ``max_upload_size_mb`` sous ``[http]``. Voir :doc:`configuration`.

   * - Cette demande dépasse la taille que Meepearl accepte.
     - ``request_too_large``
     - Envoyez les fichiers uniquement aux adresses prévues pour les envois ; un script doit indiquer à l'avance la taille de ce qu'il envoie. Voir :doc:`troubleshooting`.

   * - Il n'y a pas assez de place pour enregistrer ce fichier. Libérez de la place et envoyez-le de nouveau.
     - ``upload_not_stored``
     - Libérez de la place à deux endroits, puis envoyez de nouveau le fichier : sur le disque où sont gardés les fichiers à imprimer (voir :ref:`help-make-room`), et sur le disque du Raspberry Pi qui fait tourner Meepearl, où le fichier attend pendant son arrivée (``/var/tmp`` sauf si ``spool_directory`` sous ``[http]`` désigne un autre endroit). À cet endroit, un fichier envoyé depuis la page web demande deux fois sa taille, un fichier envoyé par un trancheur, sa taille. Voir :doc:`troubleshooting`.

   * - Les dossiers ne peuvent pas être imbriqués plus profondément.
     - ``folder_too_deep``
     - Créez le dossier moins profondément, c'est-à-dire dans un dossier plus proche de la liste principale des fichiers. Voir :ref:`Noms de fichiers`.

   * - Un dossier ou un fichier porte déjà ce nom.
     - ``folder_exists``
     - Donnez un autre nom au dossier. Voir :ref:`Noms de fichiers`.

   * - Ce n'est pas noté : Meepearl ne l'a pas accepté. Rechargez la page et réessayez.
     - ``upkeep_not_valid``
     - Rechargez la page et réessayez. Un programme qui le demande trouve comment dans
       :doc:`screens`.

   * - Meepearl ne suit pas cela pour cette imprimante.
     - ``upkeep_not_found``
     - Réglez d'abord la ventilation (voir :doc:`home-assistant`), ou faites garder à
       Meepearl l'historique des impressions (voir :doc:`configuration`).

   * - Rien n'a été changé : une résine a un nom, pas trop long, et une couleur.
     - ``resin_not_valid``
     - Donnez à la résine un nom de 1 à 60 caractères, et une couleur. Voir :doc:`screens`.

   * - Rien n'a été changé : ce fichier ne peut pas être remis.
     - ``backup_not_valid``
     - Choisissez un fichier sauvegardé avec **Sauvegarder les réglages**. Voir :ref:`Sauvegarder les réglages et les remettre en place`.

   * - Rien n'a été changé : cette sauvegarde vient d'un Meepearl plus récent. Mettez d'abord celui-ci à jour.
     - ``backup_too_new``
     - Voir :doc:`upgrading-and-uninstalling`, puis remettez la sauvegarde.

   * - Rien n'a été changé : les réglages ne peuvent être remis que quand rien ne s'imprime, n'attend d'être imprimé, ne bouge ni ne chauffe.
     - ``restore_not_now``
     - Attendez que rien ne soit en cours, puis réessayez. Voir :ref:`Sauvegarder les réglages et les remettre en place`.

   * - Une autre couche vient d'être dessinée. La suivante arrive dans un instant.
     - ``layer_later``
     - Rien : la page redemande toute seule. Voir :doc:`screens`.

   * - Les couches de ce fichier ne peuvent pas être montrées.
     - ``layer_not_shown``
     - Rien : l'impression n'est pas concernée. Regardez une autre image. Voir :doc:`screens`.

   * - Rien n'a été changé : il y a déjà trop de résines. Retirez-en une d'abord.
     - ``resins_full``
     - Retirez une résine que vous n'avez plus, puis ajoutez celle-ci. Voir :doc:`screens`.

   * - Cette résine n'est plus dans la liste.
     - ``resin_not_found``
     - Ajoutez-la de nouveau si vous l'avez toujours. Voir :doc:`screens`.

   * - Un fichier ou un dossier porte déjà ce nom à cet endroit, et rien n'a été changé. Choisissez un autre nom ou un autre dossier.
     - ``name_taken``
     - Choisissez un autre nom ou un autre dossier. Voir :ref:`Noms de fichiers`.

   * - La fin du nom, après son dernier point, dit ce qu'est le fichier : laissez-la telle quelle.
     - ``kind_changed``
     - Gardez la fin du nom, comme ``.ctb``. Voir :ref:`Noms de fichiers`.

   * - Un dossier ne peut pas être déplacé dans lui-même, ni dans un dossier qu'il contient.
     - ``folder_into_itself``
     - Choisissez un dossier en dehors de lui. Voir :ref:`Noms de fichiers`.

   * - Un fichier est en cours d'envoi dans ce dossier. Réessayez une fois qu'il y est.
     - ``transfer_in_progress``
     - Attendez que le fichier soit arrivé, puis réessayez. Voir :ref:`Noms de fichiers`.

   * - Le nom ou le dossier n'a pas pu être changé : le nom est peut-être trop long, ou le disque en lecture seule. Le journal de Meepearl en dit plus.
     - ``not_moved``
     - Essayez un nom plus court. Si cela ne change rien, regardez le journal de Meepearl. Voir :ref:`Noms de fichiers`.

   * - Ce nom ne peut pas être utilisé. Évitez les apostrophes, les barres obliques et ces caractères : \\ : \* ? \" < > \| ; ne le terminez pas par un point, et restez sous 255 caractères.
     - ``name_not_allowed``
     - Renommez le fichier ou le dossier, puis envoyez-le de nouveau. Voir :ref:`Noms de fichiers`.

   * - Ce fichier est encore en cours de copie. Réessayez une fois la copie terminée.
     - ``file_being_written``
     - Attendez la fin de la copie, puis réessayez. Voir :doc:`network-folder`.

   * - Ce nom est celui d'un dossier, pas d'un fichier.
     - ``name_is_a_folder``
     - Donnez un autre nom au fichier. Voir :ref:`Noms de fichiers`.

   * - Meepearl n'a pas répondu après l'envoi du fichier. Regardez la liste : le fichier y est peut-être.
     - ``upload_unanswered``
     - Regardez la liste des fichiers : le fichier y est peut-être. S'il n'y est pas, envoyez-le de nouveau. Voir :ref:`Noms de fichiers`.

   * - Cette imprimante est seulement suivie : Meepearl montre ce qu'elle fait, et ne lui envoie rien. Servez-vous de son écran, ou du logiciel fourni avec elle.
     - ``only_watched``
     - Lancez, suspendez ou arrêtez l'impression depuis son propre écran. Voir :ref:`Imprimantes jointes par le réseau`.

   * - Ce n'est pas un fichier que l'imprimante sait imprimer. Elle accepte : *les types de fichiers acceptés*.
     - ``type_not_supported``
     - Envoyez un fichier d'un des types que le message énumère. Voir :ref:`Noms de fichiers`.

   * - Ce dossier n'est plus là : il a été supprimé ou renommé depuis l'affichage de la liste.
     - ``folder_gone``
     - Rechargez la liste des fichiers et réessayez. Voir :ref:`Noms de fichiers`.

   * - Un autre fichier a pris ce nom depuis l'affichage de la liste : rien n'a été supprimé.
     - ``file_replaced``
     - Regardez le fichier qui est là maintenant, et supprimez-le si vous n'en avez plus besoin. Voir :ref:`help-make-room`.

   * - Ce fichier n'est plus là : il a été supprimé ou renommé depuis l'affichage de la liste.
     - ``file_gone``
     - Rechargez la liste des fichiers et réessayez. Voir :ref:`Noms de fichiers`.

   * - Le dossier n'a pas pu être créé : son nom est peut-être trop long, ou le disque plein.
     - ``folder_not_created``
     - Utilisez un nom plus court, ou libérez de la place sur le disque, puis réessayez. Le journal de Meepearl en dit plus. Voir :ref:`Autres problèmes`.

   * - Ce fichier ne peut pas être lu comme un fichier à imprimer.
     - ``file_unreadable``
     - Transférez de nouveau le fichier depuis le trancheur. Voir :ref:`Autres problèmes`.

   * - Ce fichier n'a pas pu être lu sur le disque.
     - ``file_read_failed``
     - Réessayez. Si cela échoue encore, le journal de Meepearl dit pourquoi : ``sudo journalctl -u meepearl``. Voir :ref:`Autres problèmes`.


L'impression et l'imprimante
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Ce que dit la page
     - Code
     - Que faire

   * - L'imprimante n'a pas répondu : impossible de savoir si ce fichier est en cours d'impression. Il n'a pas été modifié.
     - ``printer_not_answering``
     - Vérifiez que l'imprimante est allumée et bien reliée, par son câble ou par le réseau, puis réessayez. Voir :doc:`troubleshooting`.

   * - Meepearl n'a pas obtenu de réponse claire de l'imprimante : ce fichier n'a pas été modifié. Réessayez dans un instant.
     - ``printer_answer_unclear``
     - Réessayez dans un instant. Si cela dure, voir :ref:`Autres problèmes`.

   * - L'imprimante imprime déjà. Attendez la fin de l'impression ou arrêtez-la d'abord.
     - ``print_in_progress``
     - Attendez la fin de l'impression, ou arrêtez-la, puis réessayez. Voir :doc:`troubleshooting`.

   * - Une impression est en cours et a besoin de cet ordinateur : elle serait perdue.
     - ``print_would_be_lost``
     - Attendez la fin de l'impression avant d'éteindre ou de redémarrer. Un programme ajoute ``?lose_print=true`` à l'adresse pour le faire quand même. Voir « Réglages : Ordinateur » dans :doc:`screens`.

   * - Une impression vient d'être lancée. Les fichiers sont protégés pendant une demi-minute après un lancement, même si l'impression a été arrêtée. Réessayez dans un instant.
     - ``print_just_started``
     - Réessayez une demi-minute plus tard. Voir :doc:`troubleshooting`.

   * - Le plateau ne se commande d'ici que sur une imprimante reliée par son câble.
     - ``plate_by_cable_only``
     - Faites bouger le plateau depuis l'écran de l'imprimante. Voir :ref:`help-plate`.

   * - Le plateau bouge déjà. Attendez la fin, ou arrêtez-le.
     - ``plate_moving``
     - Attendez la fin, ou appuyez sur **Arrêter le plateau** sur la page d'accueil. Voir :ref:`help-plate`.

   * - La résine ne se remue qu'avec un plateau vide. Retirez d'abord la dernière impression, et dites-le.
     - ``plate_not_empty``
     - Retirez la dernière impression, puis redemandez. Un script le dit avec ``plate_empty``. Voir :ref:`help-plate`.

   * - Un débris dur dans la cuve peut percer le film et casser l'écran quand le plateau y descend. Filtrez la résine, passez une spatule en plastique sur le film, et dites-le.
     - ``vat_not_checked``
     - Filtrez la résine et regardez le film, puis redemandez en cochant la case qui le dit. Un script le dit avec ``vat_checked``. Voir :ref:`help-plate`.

   * - Le plateau est gardé plus haut que d'habitude pour remuer la résine : on ne peut pas lui demander d'aller jusqu'au film.
     - ``film_out_of_reach``
     - Faites remuer la résine sans aller jusqu'au film, ou retirez ``stir_down_to_mm`` de la configuration. Voir :doc:`configuration`.

   * - La résine ne peut être remuée avant une impression que si elle est lancée depuis le réseau local. Rien n'a été lancé.
     - ``stir_local_only``
     - Lancez l'impression depuis le réseau local, ou sans faire remuer la résine. Voir :ref:`help-stir-first`.

   * - L'imprimante ne se dit pas au repos : le plateau n'a pas bougé. Vérifiez qu'elle est allumée et au repos, et réessayez dans un instant.
     - ``plate_not_ready``
     - Vérifiez l'imprimante, puis redemandez. Voir :ref:`help-plate`.

   * - Rien n'a été changé. Il peut y avoir six robots au plus. Il faut à chacun un nom à lui, un script ou une adresse comme ceux montrés sous le champ, et une clé sans accent.
     - ``robots_not_valid``
     - Corrigez ce que dit le message. Voir :ref:`help-robots-set-up`.

   * - Rien n'a été changé : les robots ont été modifiés entre-temps depuis une autre page. Réessayez.
     - ``robots_changed``
     - Regardez les robots tels qu'ils sont maintenant, puis recommencez. Voir :ref:`help-robots-set-up`.

   * - Meepearl n'attend plus ce robot.
     - ``robot_over``
     - Rien : c'était fait, ou quelqu'un s'en est déjà occupé. Voir :doc:`robots`.

   * - Ce robot n'est plus réglé. Rechargez la page.
     - ``robot_unknown``
     - Rechargez la page. Voir :doc:`robots`.

   * - L'imprimante ne dit pas qu'elle est au repos : rien n'a été demandé au robot. Vérifiez que l'imprimante est allumée et au repos, puis réessayez dans un instant.
     - ``robot_not_ready``
     - Vérifiez que l'imprimante est allumée et n'imprime rien, puis réessayez. Voir :doc:`robots`.

   * - Un robot est au travail devant l'imprimante. Attendez que ce soit fait, ou allez le voir, puis dites-le sur la page d'accueil.
     - ``robot_at_work``
     - Attendez. Si la page d'accueil vous demande d'aller voir, appuyez sur **J'ai vérifié** quand plus rien ne gêne. Voir :doc:`robots`.

   * - Le plateau ne bouge plus.
     - ``plate_over``
     - Rien : il s'était déjà arrêté. Voir :ref:`help-plate`.

   * - Une autre impression attend déjà d'être lancée. Abandonnez-la d'abord, sur la page d'accueil.
     - ``already_waiting``
     - Abandonnez la première sur la page d'accueil, ou laissez-la être imprimée. Voir :doc:`home-assistant`.

   * - L'impression dure plus longtemps que cela. Choisissez une heure plus tardive, ou lancez-la maintenant.
     - ``finish_too_soon``
     - Choisissez une autre heure dans la fenêtre de lancement. Voir :doc:`screens`.

   * - Une impression ne peut pas être lancée plus de 24 heures à l'avance. Choisissez une heure plus proche.
     - ``finish_too_late``
     - Choisissez une heure plus proche, ou lancez l'impression plus tard. Voir :doc:`screens`.

   * - Le fichier ne dit pas combien de temps dure l'impression : l'heure de fin ne peut pas être choisie.
     - ``finish_unknown``
     - Lancez l'impression tout de suite, ou tranchez le fichier à nouveau. Voir :doc:`screens`.

   * - L'attente de la bonne température n'est pas réglée. Voir Réglages, Équipements, Home Assistant.
     - ``wait_not_set_up``
     - Voir :doc:`home-assistant`.

   * - Une impression ne peut être mise en attente que depuis le réseau local.
     - ``wait_local_only``
     - Demandez-le depuis le réseau local, ou lancez maintenant. Voir :doc:`home-assistant`.

   * - L'imprimante ne se dit pas prête, ou une impression vient de finir : aucune impression ne peut attendre. Vérifiez qu'elle est allumée et au repos, et réessayez dans un instant.
     - ``printer_not_ready``
     - Vérifiez que l'imprimante est allumée, au repos et qu'elle répond. Voir :doc:`troubleshooting`.

   * - Le chauffage n'a pas pu être allumé, et rien n'a été lancé. Voir Réglages, Équipements, Home Assistant.
     - ``wait_no_heater``
     - Essayez le lien dans les réglages. Voir :doc:`home-assistant`.

   * - L'impression a été abandonnée, mais le chauffage n'a pas pu être éteint. Allez le voir.
     - ``wait_heater_left``
     - Éteignez le chauffage à la main. Voir :doc:`home-assistant`.

   * - Cette impression n'attend plus.
     - ``wait_over``
     - Regardez de nouveau la page d'accueil. Voir :doc:`home-assistant`.

   * - Trop tard : l'impression a commencé.
     - ``wait_started``
     - Arrêtez l'impression si vous n'en voulez plus. Voir :doc:`home-assistant`.

   * - Le fichier n'est plus celui qui devait être imprimé. Relancez-le depuis les fichiers.
     - ``wait_file_changed``
     - Ouvrez le fichier et relancez-le. Voir :doc:`home-assistant`.

   * - Il fait trop froid pour imprimer.
     - ``too_cold``
     - Attendez, ou lancez maintenant. Voir :doc:`home-assistant`.

   * - Il fait trop chaud pour imprimer.
     - ``too_hot``
     - Laissez refroidir, ou lancez maintenant. Voir :doc:`home-assistant`.

   * - Le capteur ne dit pas quelle température il fait.
     - ``temperature_unknown``
     - Regardez le capteur dans Home Assistant, ou lancez maintenant. Voir :doc:`home-assistant`.

   * - Ce fichier est en cours d'impression : il ne peut pas être modifié avant la fin de l'impression.
     - ``file_in_use``
     - Attendez la fin de l'impression, ou arrêtez-la. Un fichier peut aussi être enregistré sous un autre nom. Voir :doc:`troubleshooting`.

   * - L'imprimante imprime mais n'indique pas quel fichier : celui-ci n'a pas été modifié. Réessayez dans un instant.
     - ``print_file_unknown``
     - Attendez la fin de l'impression, ou arrêtez-la. Un fichier peut aussi être enregistré sous un autre nom. Voir :doc:`troubleshooting`.

   * - Cette imprimante n'arrête pas une impression en pause. Reprenez l'impression, puis arrêtez-la ; ou arrêtez-la depuis l'écran de l'imprimante.
     - ``paused_cannot_stop``
     - Reprenez l'impression, puis arrêtez-la. Voir :ref:`Imprimantes jointes par le réseau`.

   * - Meepearl ne se met à jour que depuis le réseau local.
     - ``update_local_only``
     - Demandez-le depuis le réseau local. Voir :ref:`Mettre à jour depuis la page`.

   * - Ce Meepearl ne peut pas être mis à jour depuis sa page.
     - ``update_not_possible``
     - Installez à la main le fichier plus récent. Voir :ref:`Mettre à jour depuis la page`.

   * - Meepearl se met à jour. Attendez que ce soit fini.
     - ``update_under_way``
     - Attendez quelques minutes. Voir :ref:`Mettre à jour depuis la page`.

   * - L'imprimante imprime. Mettez Meepearl à jour quand ce sera fini.
     - ``update_printing``
     - Attendez la fin de l'impression. Voir :ref:`Mettre à jour depuis la page`.

   * - Une impression attend de commencer. Mettez Meepearl à jour quand elle sera finie, ou abandonnez-la, sur la page d'accueil.
     - ``update_print_waiting``
     - Attendez, ou abandonnez l'impression en attente sur la page d'accueil. Voir :ref:`Mettre à jour depuis la page`.

   * - Le plateau bouge. Mettez Meepearl à jour quand ce sera fini, ou arrêtez-le, sur la page d'accueil.
     - ``update_plate_moving``
     - Attendez, ou appuyez sur **Arrêter le plateau** sur la page d'accueil. Voir :ref:`Mettre à jour depuis la page`.

   * - Un robot est au travail devant l'imprimante. Mettez Meepearl à jour quand ce sera fait.
     - ``update_robot_at_work``
     - Attendez, ou allez le voir. Voir :ref:`Mettre à jour depuis la page`.

   * - Le chauffage est allumé. Éteignez-le, puis mettez Meepearl à jour.
     - ``update_heater_on``
     - Éteignez le chauffage sur la page d'accueil. Voir :ref:`Mettre à jour depuis la page`.

   * - L'imprimante ne se dit pas au repos. Vérifiez qu'elle est allumée, puis réessayez.
     - ``update_printer_silent``
     - Vérifiez l'imprimante, puis réessayez. Voir :ref:`Mettre à jour depuis la page`.

   * - L'ordinateur qui fait tourner Meepearl n'a pas lancé la mise à jour.
     - ``update_not_started``
     - Vérifiez que ``polkitd`` est installé. Voir :ref:`Mettre à jour depuis la page`.

   * - Meepearl cherche déjà une nouvelle version. Attendez un instant, puis réessayez.
     - ``update_looking``
     - Attendez un instant. Voir :ref:`Mettre à jour depuis la page`.

   * - Meepearl n'a pas pu chercher de nouvelle version. Vérifiez que l'ordinateur qui le fait tourner a accès à Internet.
     - ``update_unreachable``
     - Vérifiez la connexion, puis réessayez. Voir :ref:`Mettre à jour depuis la page`.

   * - Ce qui a été trouvé n'est pas signé par les auteurs de Meepearl. Rien n'a été installé.
     - ``update_untrusted``
     - Ne l'installez pas à la main. Réessayez plus tard. Voir :ref:`Mettre à jour depuis la page`.

   * - L'imprimante n'est pas encore prête : après une pause, elle finit de relever le plateau. Réessayez dans quelques secondes.
     - ``printer_busy``
     - Attendez quelques secondes, puis réessayez. Voir :doc:`troubleshooting`.

   * - L'imprimante n'a pas accepté la commande. Vérifiez qu'elle est allumée et bien reliée, par son câble ou par le réseau.
     - ``printer_error``
     - Vérifiez que l'imprimante est allumée et bien reliée, par son câble ou par le réseau, puis réessayez. Si cela arrive au lancement d'une impression, voir « Le journal dit “File is not existed or empty” » sous Impression dans :doc:`troubleshooting` ; sinon, voir :ref:`Autres problèmes`.


Changer les réglages
~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Ce que dit la page
     - Code
     - Que faire

   * - Ce réglage n'a pas été pris en compte.
     - ``setting_not_valid``
     - Choisissez une valeur que le réglage accepte, puis enregistrez de nouveau. Rien n'a été modifié. Voir :doc:`password-and-settings`.

   * - Ce fichier n'est pas un profil d'imprimante lisible par Meepearl. Rien n'a été changé.
     - ``profile_not_valid``
     - Corrigez ce qui a été saisi, ou le fichier, puis recommencez. Voir :ref:`Profils d'imprimante`.

   * - Rien n'a été changé : il y a déjà un modèle de cette marque et de ce nom. Modifiez-le, ou donnez un autre nom à celui-ci.
     - ``profile_exists``
     - Choisissez ce modèle dans la liste, puis **Modifier ce modèle**. Voir :ref:`Réglages : Imprimante`.

   * - Rien n'a été changé : trop de modèles sont déjà ajoutés. Retirez-en un d'abord.
     - ``profiles_full``
     - Choisissez dans la liste un modèle ajouté par vous, puis **Retirer ce modèle**. Voir :ref:`Réglages : Imprimante`.

   * - Ce modèle n'est plus parmi ceux qui ont été ajoutés.
     - ``profile_not_found``
     - Il a été retiré ou renommé ailleurs : rechargez la page. Voir :ref:`Réglages : Imprimante`.

   * - Aucun modèle n'est choisi : il n'y a pas de profil à exporter.
     - ``profile_not_chosen``
     - Choisissez d'abord le modèle de l'imprimante dans les réglages de la page. Voir :doc:`screens`.

   * - Cet équipement n'est pas configuré dans les réglages de Meepearl.
     - ``equipment_not_set_up``
     - Le chauffage ou la ventilation a été retiré des réglages entre-temps. Rechargez la page, ou nommez-le de nouveau. Voir :doc:`home-assistant`.

   * - Dites s'il faut allumer ou éteindre.
     - ``equipment_not_valid``
     - Seul un programme qui appelle Meepearl voit ceci : ``on`` doit valoir ``true`` ou ``false``. Voir :doc:`home-assistant`.

   * - Rien n'a été changé. Vérifiez l'adresse, le jeton et les noms.
     - ``home_assistant_not_valid``
     - Vérifiez l'adresse, le jeton et les noms, puis enregistrez de nouveau. Voir :doc:`home-assistant`.

   * - Rien n'a été changé. Vérifiez l'adresse, le port, l'utilisateur et le sujet.
     - ``mqtt_not_valid``
     - Vérifiez l'adresse, le port, l'utilisateur et le sujet, puis enregistrez de nouveau. Voir :doc:`mqtt`.

   * - Rien n'a été changé. Vérifiez le nom et l'adresse de la caméra ; l'adresse n'accepte pas de nom ni de mot de passe avant l'hôte.
     - ``camera_not_valid``
     - Vérifiez le nom et l'adresse de la caméra, puis ajoutez-la de nouveau. Voir :doc:`cameras`.

   * - Le timelapse n'a pas été changé. Vérifiez la caméra et la durée.
     - ``timelapse_not_valid``
     - Vérifiez la caméra et la durée, puis enregistrez de nouveau. Voir :doc:`cameras`.

   * - La caméra qui surveille les impressions n'a pas été changée. Choisissez-en une de la liste.
     - ``growth_not_valid``
     - Choisissez une caméra de la liste, puis enregistrez de nouveau. Si elle a été retirée entre-temps, rechargez la page. Voir :ref:`help-not-growing`.

   * - Il n'y a plus de vidéo de cette impression.
     - ``no_timelapse``
     - Elle disparaît avec son impression, quand celle-ci sort de l'historique. Voir :doc:`cameras`.

   * - Il n'y a pas d'image de cette caméra pour le moment.
     - ``no_picture``
     - Attendez quelques secondes, ou voyez sur la page d'accueil ce qui ne va pas. Voir :doc:`cameras`.

   * - Meepearl ne tourne pas ici comme un service : redémarrez-le de la façon dont il a été lancé.
     - ``restart_not_available``
     - Redémarrez Meepearl vous-même, de la façon dont il a été lancé. Voir :ref:`Prendre un changement en compte`.

   * - Meepearl n'a pas pu l'enregistrer : le dossier où il garde son mot de passe et ses réglages ne peut pas être écrit. Le disque est peut-être plein ou en lecture seule. Rien n'a été modifié.
     - ``state_not_written``
     - Libérez de la place sur le disque, ou rendez le dossier accessible en écriture, puis recommencez : rien n'a été modifié. Voir :doc:`password-and-settings`.


Le Raspberry Pi qui fait tourner Meepearl
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Ce que dit la page
     - Code
     - Que faire

   * - L'ordinateur qui fait tourner Meepearl n'a pas accepté la commande.
     - ``host_command_refused``
     - Le journal de Meepearl donne la raison : ``sudo journalctl -u meepearl``. Avec le paquet, le droit d'arrêter et de redémarrer le Raspberry Pi passe par ``polkit`` : vérifiez que ``polkitd`` est installé. Voir :doc:`internet`.


Imprimer depuis un trancheur
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Ce que dit la page
     - Code
     - Que faire

   * - Cette adresse est réservée aux trancheurs, pas à un navigateur web.
     - ``browser_not_served``
     - Utilisez un trancheur (logiciel de découpe) ou UVtools à cette adresse, pas un navigateur web. Un script doit se donner un nom bien à lui (User-Agent) et omettre les en-têtes Accept-Language, Range, Icy-MetaData, Purpose et Sec-Purpose. Voir :ref:`Impression en réseau`.


Autres
~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 50 18 32

   * - Ce que dit la page
     - Code
     - Que faire

   * - La page de Meepearl est servie en HTTPS et ne répond plus en clair. Ouvrez-la à son adresse en https://.
     - ``https_required``
     - Ouvrez la page de Meepearl à son adresse en https://. Voir :doc:`https`.

   * - Cela se fait uniquement depuis le réseau local, pas depuis Internet.
     - ``local_network_only``
     - Faites-le depuis un ordinateur du réseau local. Voir :ref:`Ce qui est local`.

   * - Meepearl a refusé cette demande car elle semble venir d'un autre site.
     - ``cross_site_request``
     - Ouvrez la page de Meepearl elle-même et faites-le depuis celle-ci. Voir :doc:`https`.

   * - Meepearl ne répond pas au nom sous lequel cette page a été ouverte.
     - ``host_not_allowed``
     - Ouvrez la page par l'adresse de Meepearl ou par un nom du réseau local, ou ajoutez le nom à ``allowed_hosts`` sous ``[http]``. Voir :ref:`La section [http]`.

   * - Ce qui a été envoyé n'est pas ce que Meepearl attend. Rechargez la page et réessayez.
     - ``malformed``
     - Rechargez la page et réessayez. Un script envoie ce qu'il donne sous forme de texte, dans un objet JSON. Voir :doc:`troubleshooting`.

   * - Meepearl a rencontré une erreur. Son journal en dit plus.
     - ``internal_error``
     - Le journal de Meepearl en dit plus : ``sudo journalctl -u meepearl``. Voir :ref:`Autres problèmes`.

   * - Meepearl est injoignable. Vérifiez que l'ordinateur qui le fait tourner est allumé et relié au réseau.
     - ``network``
     - Vérifiez que le Raspberry Pi qui fait tourner Meepearl est allumé et relié au réseau. Voir :doc:`troubleshooting`.

   * - Une erreur s'est produite (erreur *un nombre*).
     - ``unknown``
     - Rechargez la page et réessayez. Si cela dure, voir :ref:`Autres problèmes`.
