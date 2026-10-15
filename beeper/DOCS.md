# Utilisation et validation HAOS

## Statut et prérequis

App expérimentale pour **amd64 uniquement**, Home Assistant OS avec Supervisor.
Le Dockerfile est une recette candidate ; ni sa construction ni son fonctionnement
sous HAOS n'ont été validés. Le téléchargement de Server 4.3.176 reçoit actuellement
HTTP 403 / Cloudflare 1010 dans l'environnement de test. Ne pas contourner un
contrôle d'accès ni remplacer l'archive par un miroir non vérifié.

La méthode prévue est l'ajout de `https://github.com/achuille/beeper-haos` aux
[dépôts du magasin d'apps](https://developers.home-assistant.io/docs/apps/repository/).
Ce n'est pas HACS. Aucun jeton Home Assistant à transmettre ou à configurer.
Ne pas activer le démarrage automatique avant les tests décrits dans
[TESTING.md](../TESTING.md).

## Fonctionnement et options

Seule option : `onboarding`, booléen, `false` par défaut.

- `false` : Python exécute puis laisse la place à Beeper Server avec `nice +10`.
- `true` : un petit contrôleur stdin reste actif et appelle ponctuellement le CLI.
  À réserver à la connexion/vérification manuelle puis à désactiver.

Configuration prévue : API `127.0.0.1:23373` à l'intérieur du conteneur. Aucun port publié, Ingress,
réseau hôte, API HA/Supervisor/Docker, privilège ou montage supplémentaire.
L'app ne communique pas avec Home Assistant Core pour créer des entités.
`nice` réduit la priorité relative en cas de concurrence ; ce n'est pas une
limite de consommation. Le Server peut créer ses propres workers.

## Première connexion manuelle

Cette procédure reste à tester sur HAOS avec un compte existant et un autre
appareil Beeper déjà fiable. Ne jamais saisir de mot de passe, jeton, clé de
récupération ou code dans les options de l'app, un ticket GitHub ou un chat public.
Le contrôleur n'accepte pas ces secrets, hormis le code e-mail éphémère pendant
la commande prévue.

1. Activer `onboarding: true`, démarrer l'app, puis attendre le message
   `onboarding_enabled` et le démarrage de Server.
2. Ouvrir **Outils de développement → Actions** avec un compte administrateur.
3. Remplacer `VOTRE_SLUG_beeper_headless` ci-dessous par le slug exact de l'app
   installée, visible dans son URL ou ses informations Supervisor. Ne pas deviner
   le préfixe du dépôt.
4. Exécuter manuellement une action à la fois. `input` est un **objet YAML**,
   pas une chaîne contenant du JSON. Ne pas enregistrer de script/automatisation.

```yaml
action: hassio.app_stdin
data:
  app: VOTRE_SLUG_beeper_headless
  input:
    command: status
```

Sur une version antérieure où seule `hassio.addon_stdin` existe, utiliser cette
action avec la clé `addon` à la place de `app`. Vérifier les champs affichés par
l'interface de cette version plutôt que mélanger les deux conventions.

Pour recevoir un code sur l'adresse de votre **compte Beeper existant** :

```yaml
action: hassio.app_stdin
data:
  app: VOTRE_SLUG_beeper_headless
  input:
    command: login_start
    email: votre-adresse@example.invalid
```

Attendre `email_code_sent`, puis remplacer le dernier objet `input` par :

```yaml
input:
  command: login_finish
  code: "CODE_RECU"
```

Garder le code entre guillemets, notamment pour préserver les zéros initiaux.
Après chaque commande, lire l'événement `status` dans les journaux de l'app.
Un `command_failed` n'affiche volontairement ni l'entrée ni l'erreur brute.
L'e-mail et le code peuvent rester dans l'interface, son historique ou des
traces HA : cette surface n'est pas garantie sans rétention. Les journaux upstream
Beeper ne sont pas filtrés par ce contrôleur.

### Reprise, expiration et doublons

- `login_start` est refusé si une demande est déjà en mémoire ; un double clic
  ne déclenche pas volontairement un deuxième e-mail.
- Un code refusé conserve la demande en mémoire : corriger le code puis réessayer.
- Après redémarrage du contrôleur, la demande mémoire est perdue. Après expiration
  ou si un nouveau code est nécessaire, utiliser explicitement `login_restart`
  avec `email` pour demander un **nouveau** code. L'ancien identifiant mémoire est
  abandonné ; ne pas réutiliser l'ancien code.
- `login_restart` n'est accepté qu'en `needs-login` ou `login-in-progress`. Il ne
  reconnecte pas silencieusement un compte déjà prêt. Le comportement du service
  lors d'une demande renouvelée reste à valider en réel.
- Un deuxième `login_finish` après succès est refusé. Si le réseau a échoué après
  l'envoi mais avant la réponse, demander `status` avant toute nouvelle tentative.

### Vérification avec un appareil fiable

Commandes exactes, à placer dans l'objet `input` :

| Commande | Champs supplémentaires | Condition |
| --- | --- | --- |
| `status` | aucun | Consulter l'état |
| `verify_start` | aucun | Vérification nécessaire, aucun défi courant |
| `verify_accept` | `id` | ID courant, action `accept` disponible |
| `verify_sas` | `id` | ID courant, action `sas.start` disponible |
| `verify_confirm` | `id`, `matches: true` | SAS déjà affiché, encore identique |
| `verify_cancel` | `id` | ID courant, action `cancel` disponible |

Recopier `verification_id` affiché, sans inventer `active`. Comparer
**personnellement** les emojis/nombres avec l'appareil déjà fiable avant d'envoyer
`matches: true`. Ne jamais automatiser cette confirmation. Le contrôleur rejette
une chaîne `"true"`, un ID périmé ou un défi modifié. En cas de désaccord, annuler
avec `verify_cancel` lorsque l'action est disponible, puis reprendre explicitement.
Après un redémarrage, refaire `status` pour afficher le défi avant de le confirmer.
Si l'état demande une clé de récupération ou des secrets non pris en charge,
s'arrêter et utiliser la procédure officielle Beeper ; ne pas transmettre la clé ici.

Après `ready`, remettre `onboarding: false`, redémarrer puis vérifier la persistance.
Un état prêt ou `/v1/info` accessible ne remplace pas un test de synchronisation réelle.

## Données, caches et sauvegardes

- `/data/server` : état Beeper, bases de données et données d'authentification.
- `/data/cli` : cible CLI et authentification. Une cible valide existante est conservée.
- `/data/home` : HOME privé.
- `/data/beeper_runtime_cache` : fichiers régénérables de Server et temporaires.
  Cache upstream versionné ; conservé entre redémarrages pour éviter une extraction
  à chaque démarrage. Les anciens caches peuvent rester après une mise à jour.
- `/opt/beeper/cli-cache` : charge CLI pré-extraite dans l'image candidate, en lecture seule.

Répertoires privés en `0700`, umask `077`. Les identifiants HA présents dans
l'environnement sont retirés avant le lancement de Beeper. Aucun code e-mail n'est
stocké par notre contrôleur ; Beeper gère sa propre authentification persistante.

Sauvegardes **froides** : Supervisor arrête l'app pour éviter de copier des bases
en cours d'écriture. Le motif `*_beeper_headless/beeper_runtime_cache` exclut
seulement le dossier cache à la racine de cette app. `/data/server` et `/data/cli`
restent sauvegardés. Une sauvegarde reste donc **sensible** et doit être protégée.
Une restauration provoque une nouvelle extraction du cache manquant. Ne pas
supprimer manuellement les bases, les sessions ou tous les dossiers nommés `cache`.
La sauvegarde/restauration réelle reste à tester sur une instance de test.

`tmpfs: false` conserve les gros temporaires sur disque. Prévoir de l'espace pour
les archives, l'extraction et les données. Mesures de fichiers, pas de RAM :

| Élément | Octets logiques observés |
| --- | ---: |
| Archive Server 4.3.176 | 190 861 662 |
| Exécutable Server | 274 730 176 |
| Charge extraite Server observée | 385 168 613 |
| Archive CLI 0.6.2 | 95 226 985 |
| Exécutable CLI | 154 019 968 |
| Charge extraite CLI observée | 254 832 670 |

Somme des tailles apparentes relevées (liens suivis) : 1 068 751 427 octets,
environ 1,07 Go décimal, avant Debian, données, médias et temporaires.
Ce n'est pas l'espace disque réellement alloué. Le cache CLI actuel compte
46 214 fichiers réguliers totalisant 254 687 871 octets, plus 56 liens symboliques.
`du -s -B1` relève **423 718 912 octets alloués** sur le filesystem cloud de test,
à cause notamment des petits fichiers. Le filesystem de HAOS peut différer.
L'occupation allouée Server et la taille de l'image Docker n'ont pas été mesurées
dans cet environnement.
Le Server embarque Node ; le bootstrap CLI utilise Bun et extrait son propre
runtime Node. Aucun runtime supplémentaire n'est installé sur l'hôte HAOS.

## Télémétrie et conditions

Le logiciel officiel peut contacter `es.beeper-tools.com` pour l'analytique et
`o248881.ingest.us.sentry.io` pour les erreurs. Les métadonnées observées incluent
identifiant anonyme, OS, version et contexte technique des événements. Avec un
compte connecté, certaines données associées au compte peuvent s'y ajouter.
Aucune désactivation complète supportée de la télémétrie headless n'est établie.
Une option Sentry seule ne désactive pas nécessairement l'analytique.

Consulter les [conditions Beeper](https://www.beeper.com/terms) avant utilisation.
La licence MIT du CLI ne couvre pas le Server. Ce dépôt distribue uniquement
notre source ; aucune image Server n'est publiée. Voir [NOTICE.md](../NOTICE.md).

## Sources de référence

- [Configuration des apps HA](https://developers.home-assistant.io/docs/apps/configuration/)
- [Communication avec les apps](https://developers.home-assistant.io/docs/apps/communication/)
- [Connexion officielle Beeper CLI](https://github.com/beeper/cli/blob/v0.6.2/packages/cli/docs/setup.md)
- [CLI épinglé 0.6.2](https://github.com/beeper/cli/releases/tag/v0.6.2)
