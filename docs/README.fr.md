# RadioDB — Français

[English](../README.md) · [Español](README.es.md) · [Português](README.pt.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Annuaire automatisé des radios Internet publiques. RadioDB publie des métadonnées et des liens, jamais des enregistrements audio. Les pull requests sont automatiquement fermées : seul le bot génère les données.

## Téléchargements

La [branche data](https://github.com/joaquinito2071-cloud/RadioDB/tree/data) contient M3U, M3U8, JSON, XML, CSV, PLS et XSPF, ainsi que leurs versions GZIP. Les fichiers sont regroupés par pays, catégorie et source, en anglais. Consultez `index.json` ; exemples : `countries/fr.m3u`, `categories/news.json.gz`.

## Sources et suggestions

Radio Browser et TuneIn OPML (exploration progressive, limitée). Utilisez TuneIn uniquement si l'accès et la redistribution sont autorisés. Les erreurs HTTP, les flux privés ou expirants et les pages HTML sont exclus. La disponibilité peut varier selon le pays et l'instant de vérification ; l'exhaustivité TuneIn n'est pas garantie.

Pour proposer une radio absente des deux annuaires, [ouvrez une demande](https://github.com/joaquinito2071-cloud/RadioDB/issues/new/choose) avec son nom, son URL publique autorisée et son pays. Les demandes sont vérifiées puis fermées, ou reportées si une source est indisponible. N'envoyez aucun mot de passe.

## Administration

Créez le secret Actions `RADIODB_DB_PASSWORD` (mot de passe aléatoire de 20 caractères minimum). Les bases manuelle et fournisseurs sont des archives TAR.GZ chiffrées par AES-256-GCM + scrypt, découpées en parties de 100 Mo maximum avec empreintes SHA-256. Les fichiers chiffrés sont publics, pas le mot de passe. Ne changez pas le secret sans migrer les archives.

Activez Actions et lancez [RadioDB update](https://github.com/joaquinito2071-cloud/RadioDB/actions/workflows/update.yml). La mise à jour est prévue toutes les deux heures à la minute 17 UTC ; GitHub peut la retarder. Consultez le [README anglais](../README.md) pour les détails techniques et la restauration.

## Redirections et retraits

Les redirections HTTP 301, 302, 303, 307 et 308 sont suivies (cinq sauts maximum), uniquement si le flux final est valide. Les issues en dehors des demandes d'ajout ou de retrait sont fermées. Utilisez le [formulaire de retrait](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=removal.yml) pour un retrait administratif (copyright, diffuseur ou autre motif légitime), sans décision juridique. L'URL et ses alias connus sont bloqués. Le retrait de toute la station exige une correspondance URL/nom/pays. La liste noire chiffrée `internal/blacklist.tar.gz.enc` utilise le même secret et des parties de 100 Mo maximum.

Toutes les requêtes OPML TuneIn (navigation, résolution et recherche) incluent `format=all`.

Les pull requests et les issues rejetés sont fermés et verrouillés (motif résolu). Les demandes acceptées sont fermées sans verrouillage. Les modérateurs autorisés peuvent déverrouiller les conversations.

Le workflow de modération contrôle les PR ouvertes toutes les cinq minutes (ou manuellement), sans `pull_request_target`, code de contributeurs ni secrets. GitHub peut retarder l’exécution.

**Fichiers volumineux :** tous les formats ordinaires et GZIP sont scindés séparément au-delà de 100 Mo (100 000 000 octets), avec des parties numérotées et un manifeste `.manifest.json` SHA-256. Les fichiers plus petits gardent leur nom. Téléchargez toutes les parties et le manifeste, puis utilisez `python -m radiodb.parts join all.json.manifest.json`. Les parties ne sont pas des documents autonomes. Voir `split_files` dans l'index.

**Rapports DMCA :** pour chaque demande Copyright / DMCA acceptée, Python génère un rapport Markdown en anglais dans [dmca/](../dmca/) sur la branche main, avec un lien vers l’issue d’origine. Il est publié après le retrait et avant la clôture de l’issue, sans ChatGPT ni clé API. Les URL bloquées et les données privées ne sont pas reproduites. Il ne s’agit pas d’une décision juridique.

**Paquets RadioDB :** la compilation est déclenchée uniquement par une modification du code `.py` dans `radiodb/` sur main. [GitHub Releases](https://github.com/joaquinito2071-cloud/RadioDB/releases) contient EXE/ZIP (Windows), DEB/RPM/PKG.TAR.ZST/TAR.GZ (Linux x64 et ARM64), APK Alpine Linux, wheel et archive source Python. Aucune publication sur PyPI. Les paquets ne sont pas signés ; vérifier SHA256SUMS. Voir le README anglais.


**CAPTCHA et restauration :** les demandes d’ajout, de retrait/DMCA et de restauration exigent une réponse de l’auteur de l’issue. Trois erreurs ferment et verrouillent l’issue. Trois tentatives d’un tiers entraînent une restriction du bot RadioDB (24 h, 7 jours, 1 mois, 6 mois, 1 an, puis permanente). L’état est chiffré sur la branche moderation, en parties de 100 Mo. Utilisez le [formulaire de restauration](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=recovery.yml) ; les cas protégés, anciens ou soumis par un tiers nécessitent l’approbation du propriétaire et la validation du flux.
