# Beeper Headless pour Home Assistant OS

App expérimentale amd64 pour héberger le **Beeper Server officiel**, sans interface
Desktop. Projet indépendant, non affilié à Beeper ou à Home Assistant.

**État : source testée, installation non validée.** Le 15 octobre 2026, le
serveur de téléchargement officiel refuse l'archive Server depuis l'environnement
de test (HTTP 403 / Cloudflare 1010). Le flux stable confirme pourtant la même
version 4.3.176. La construction Docker, le démarrage complet, la consommation
RAM/CPU et l'intégration HAOS restent à valider. Ne pas déployer en production.

## Où l'installer ensuite ?

Ce projet est une **app du magasin Home Assistant** (anciennement add-on),
[pas une intégration HACS](https://hacs.dev/docs/faq/addons/).
Le dépôt à ajouter au magasin, une fois la validation terminée, est :

`https://github.com/achuille/beeper-haos`

Il héberge un processus Beeper ; il n'ajoute aucune entité Home Assistant.
Aucun jeton Home Assistant longue durée n'est nécessaire. L'API Beeper reste
sur la boucle locale du conteneur et n'est accessible ni au LAN ni à Internet.

## Sobriété et sécurité

Choix de configuration, à confirmer par les essais réels HAOS :

- En fonctionnement normal, le lanceur Python se remplace par Beeper Server.
  Aucun CLI, navigateur, serveur web supplémentaire ou LLM local permanent.
- Priorité CPU `nice +10`, sans prétendre plafonner RAM ou CPU.
- Aucun port exposé, réseau hôte, accès HA/Supervisor/Docker, montage hôte ou privilège.
- Cache Server persistant, versionné et exclu précisément des sauvegardes froides.
- Cache CLI pré-extrait à la construction ; extraction évitée lors de l'onboarding.
- Versions, URL et empreintes des archives **et** exécutables épinglées.

La somme des tailles logiques observées des exécutables et charges extraites
est d'environ **1,07 Go**, avant Debian et les données. L'occupation disque réelle
peut être supérieure : le cache CLI seul occupe environ **424 Mo de blocs**
sur le filesystem de test pour environ 255 Mo de contenu. Ces chiffres ne mesurent
ni une image Docker ni la RAM.
Beeper embarque ses propres runtimes et workers ; « headless » ne signifie pas
« minuscule ». La télémétrie upstream demeure présente.

## Documentation

- [Utilisation, connexion et sauvegarde](beeper/DOCS.md)
- [Validation et mesures restant à effectuer](TESTING.md)
- [Sécurité et confidentialité](SECURITY.md)
- [Versions, empreintes et observations](beeper/artifacts.json)
- [Historique](beeper/CHANGELOG.md)

Le code de ce dépôt est sous [licence MIT](LICENSE). Les composants Beeper gardent
leurs propres conditions. Aucun binaire, cache ou compte n'est redistribué ici ;
aucune image contenant Beeper Server n'est publiée. Voir [les notices](NOTICE.md).
