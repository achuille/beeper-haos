# Validation

## Résultats au 15 octobre 2026

| Contrôle | Résultat et limite |
| --- | --- |
| Compilation Python | Réussie |
| Contrôleur, intégrité, faux processus | 36 tests réussis ; aucun compte ni réseau Beeper |
| Métadonnées et invariants du dépôt | 10 tests ; parseur YAML, pas le schéma complet Supervisor |
| CLI officiel 0.6.2 | Archive/exécutable vérifiés, extraction et `--version` réussis |
| Cache CLI en lecture seule | `--version` réussit sans changement de fichiers ni réextraction ; image complète non testée |
| Server 4.3.176 | Archive et ELF inspectés le 14 octobre ; téléchargement actuel HTTP 403 / Cloudflare 1010 |
| Flux stable officiel | Relu le 15 octobre ; URL, version, taille et SHA512 toujours identiques |
| Base Debian | Digest du registre vérifié lors de la préparation du 14 octobre |
| Construction Docker | Non exécutée ; aucun moteur Docker, Podman ou Buildah dans l'environnement |
| Démarrage Server complet | Non validé ; aucune nouvelle exécution le 15 octobre faute d'archive |
| RAM, PSS, CPU et processus Server | Non mesurés |
| HAOS, connexion, SAS, synchronisation | Non testés |
| Sauvegarde, restauration, redémarrage HAOS | Non testés |

Les tests de cycle de vie utilisent de petits processus Python factices : arrêt
pendant une commande, Server factice qui meurt pendant l'attente stdin, descendant
restant après la sortie du leader, absence de CLI/Python contrôleur en mode normal,
fermeture des descripteurs et erreurs de nettoyage sans divulgation d'arguments.
Les tests de protocole utilisent des réponses simulées conformes au CLI épinglé.
Ils ne prouvent pas le comportement du service ou d'une vraie authentification.

## Reproduire les tests source

Linux, Python 3.10 ou plus récent :

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
python3 -m compileall -q beeper tests
python3 -m unittest discover -s beeper/tests -v
python3 -m unittest discover -s tests -v
```

La CI exécute seulement ces contrôles. Elle n'exécute pas Server, ne télécharge
pas ses binaires, ne construit ni ne publie d'image et n'utilise aucun secret.
L'action checkout officielle est épinglée par SHA ; ses identifiants temporaires
ne sont pas conservés dans le checkout.

## Étapes encore nécessaires avant un usage permanent

1. Obtenir l'archive exacte depuis la source officielle autorisée, vérifier sa
   taille, son SHA256 et le SHA512 publié. Ne jamais remplacer silencieusement
   la version ou affaiblir les contrôles si le fournisseur refuse le téléchargement.
2. Construire la recette dans un environnement amd64 adapté lorsque le
   téléchargement fonctionne. Commande prévue, **pas preuve d'un build réussi** :

   ```sh
   docker build --pull -t beeper-haos:experimental ./beeper
   ```

   Les paquets apt suivent les mises à jour de sécurité. Base et applications
   épinglées ne rendent donc pas l'image reproductible bit à bit. Aucune compilation
   upstream n'est faite sur HAOS ; les paquets officiels embarquent leurs runtimes.
   Clarifier les droits avant de distribuer une image contenant Server.
3. Vérifier les dépendances natives réellement chargées et la compatibilité CPU.
   `ldd` sur les exécutables externes n'inspecte pas tous les modules embarqués.
   Des dépendances optionnelles GUI existent dans le paquet : ne pas ajouter
   services, privilèges ou réseau hôte au hasard pour corriger un échec.
4. Tester sur une instance HAOS de validation : installation, démarrage/arrêt,
   journaux, action stdin réelle, renouvellement de code, annulation, SAS,
   extinction/redémarrage, cache, sauvegarde froide et restauration.
5. Seulement avec l'accord du propriétaire, connecter un compte existant et
   mesurer la première synchronisation puis la consommation stabilisée.

## Protocole de mesure prévu

Mesurer d'abord sans compte, dans un répertoire neuf, écoute boucle locale seule,
avec les exécutables épinglés. Respecter les conditions et la télémétrie upstream.
Conserver le même environnement pour un démarrage à froid et deux redémarrages
à chaud. Attendre une réponse API puis une phase de stabilisation ; échantillonner
au moins une minute au repos et mesurer également l'arrêt et le cache réutilisé.

Relever l'arbre de processus complet, le nombre de threads, les RSS/PSS via `/proc`,
les ticks CPU (pourcentage d'un cœur), les pics de démarrage échantillonnés et
les octets de fichiers. La somme RSS peut compter plusieurs fois des pages partagées ;
PSS et les statistiques cgroup du conteneur apportent des indications complémentaires.
Ne pas additionner les threads comme des processus indépendants. Distinguer les
fichiers logiques, blocs disque, cache mémoire du système et mémoire anonyme.

Un résultat cloud natif sans compte ne prédit pas la RAM du mini-PC sous HAOS,
ni les pics de synchronisation, médias, chiffrement ou plusieurs réseaux connectés.
La validation finale doit relever la mémoire cgroup, les limites/OOM, la charge HA,
la croissance disque et la réactivité du mini-PC, avec ses versions et son CPU.
Aucun plafond mémoire arbitraire n'est appliqué avant ces mesures.
