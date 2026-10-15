# Beeper Headless — expérimental

Beeper Server officiel, amd64, API accessible uniquement dans son conteneur.
Aucun accès à Home Assistant, au réseau hôte ou à Docker. Aucun compte n'est créé.

**Installation HAOS et image Docker non validées.** Téléchargement Server bloqué
par HTTP 403 / Cloudflare 1010 dans l'environnement de test le 15 octobre 2026.
Les tests source ne prouvent pas qu'une installation fonctionne.

`onboarding: false` par défaut : seul le Server reste actif. Le mode temporaire
`true` permet la connexion manuelle via l'action administrateur `hassio.app_stdin`.
Lire [la documentation complète](DOCS.md) avant de l'activer.

Aucun port n'est publié. L'app n'ajoute pas d'entités Home Assistant et ne
s'installe pas via HACS. Les données et sauvegardes peuvent contenir des secrets.
La télémétrie Beeper n'a pas de désactivation complète supportée identifiée.
