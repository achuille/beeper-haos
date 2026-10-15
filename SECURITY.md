# Sécurité

Projet expérimental, sans garantie de disponibilité ni d'aptitude à la production.
Les tests de défense du contrôleur ne remplacent pas un audit de Beeper Server.

## Modèle de confiance

- Seuls les administrateurs Home Assistant peuvent appeler le stdin de l'app.
  Il permet la connexion au compte Beeper : garder l'accès administrateur privé.
- Les exécutables officiels épinglés sont du code de confiance exécuté localement.
  Les contrôles d'intégrité détectent un changement ; ils ne constituent pas un audit.
- Aucun accès API HA/Supervisor/Docker, port exposé ou réseau hôte n'est demandé.
  Le port 23373 écoute seulement la boucle locale du conteneur.
- Une confirmation SAS exige la comparaison humaine avec un appareil déjà fiable.
- Les sauvegardes, données d'authentification, journaux upstream et diagnostics
  peuvent contenir des informations sensibles. Ne pas les publier.
- Le Server conserve sa télémétrie upstream ; voir `beeper/DOCS.md`.

Ne jamais inclure d'e-mail personnel, code, jeton, clé de récupération, données
`/data`, cache ou journal brut dans une issue ou une pull request. Fournir seulement
un cas reproductible avec des valeurs fictives, versions et messages expurgés.
Pour une faille sensible, utiliser le canal privé de signalement GitHub du dépôt
s'il est disponible ; sinon demander un canal privé sans publier les détails.

Toute exposition réseau, intégration HA authentifiée ou augmentation de privilèges
nécessite une conception et une revue distinctes. Ne pas élargir les permissions
pour masquer une erreur liée à un environnement de test.
