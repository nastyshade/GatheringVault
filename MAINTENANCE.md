# Maintenance et exemplaires

## Exports ciblés et statistiques (0.13.0)

Le bouton Exporter CSV d'une collection ou d'un deck exporte son contenu complet, indépendamment de la vue, des filtres et des cartes déjà chargées. Le fichier utilise UTF-8 avec BOM, des virgules et des guillemets CSV ; les champs susceptibles d'être interprétés comme formules par un tableur reçoivent une apostrophe de protection. Le format GatheringVault n'est pas présenté comme un export ManaBox réimportable. Aucun compte, mot de passe ni secret de configuration n'est exporté. L'accès conserve le modèle d'inventaire partagé authentifié de l'application. L'export global reste disponible dans Imports & exports.

Les statistiques portent sur le deck complet, pondéré par les quantités. Courbe et moyenne : cartes sans type Land, valeurs de mana connues ; tranche 7+ et valeurs fractionnaires conservées. Les types utilisent les deux faces lorsque présentes et peuvent se chevaucher. Les couleurs sont celles des cartes, pas leur identité couleur ; les multicolores forment une catégorie distincte, les cartes sans couleur une autre. Pour une carte double face sans champ colors global, les couleurs de ses faces sont réunies. Les valeurs absentes restent non renseignées, jamais incolores par défaut.

Après activation, lancer une actualisation Scryfall depuis Paramètres pour renseigner les couleurs du catalogue existant, puis rouvrir le deck. La migration ajoute uniquement une colonne nullable. Aucun inventaire ni deck n'est réinitialisé.

## Activer cette version

Depuis le dossier du projet sur le serveur :

```sh
docker compose up -d --build api frontend worker backup
docker compose logs backup worker --tail=50
```

Le port frontend 7642 est conservé. Aucune suppression ou réinitialisation de la base.

## Sauvegardes

Le service `backup` crée un dump PostgreSQL complet au premier démarrage, puis toutes les 24 heures (contrôle toutes les cinq secondes). Il contient les utilisateurs, collections, exemplaires, decks, couvertures et catalogue. Les sauvegardes sont privées (permissions 600) dans `./backups`, hors du volume PostgreSQL et exclues des images Docker.

La sauvegarde est publiée après succès de pg_dump et lecture de sa table des matières par pg_restore. Ce contrôle ne remplace PAS un test de restauration. Les snapshots automatiques de plus de 14 jours sont supprimés uniquement après une nouvelle sauvegarde réussie. Les autres noms de fichiers sont conservés. Surveiller l'espace disque et copier régulièrement une sauvegarde hors du serveur. Les dumps ne sont pas chiffrés.

Depuis 0.12.0, utiliser Paramètres → Sauvegarder maintenant, ou envoyer une demande au service en cours :

```sh
docker compose exec backup python3 /app/backup.py --once
```

Pour tester une restauration, utiliser une base TEMPORAIRE séparée, jamais la base active. Après copie d'un dump choisi dans un environnement de test, utiliser pg_restore avec `--exit-on-error --no-owner --no-acl`, vérifier les quantités et la connexion. La restauration de production reste manuelle et doit être précédée d'une sauvegarde de l'état courant.

## Paramètres et maintenance (0.12.0)

Le volume partagé `maintenance_control` transporte uniquement les demandes et les états JSON entre API, worker et backup. Aucun accès au socket Docker. Le service concerné doit fonctionner pour prendre en charge une demande. Les boutons coalescent les demandes répétées et les exécutants utilisent un verrou exclusif. Un état utile est publié immédiatement ; au repos, le heartbeat atomique est renouvelé toutes les 20 secondes au lieu de chaque boucle de contrôle. Un signal absent depuis plus de 60 secondes est indiqué comme ancien, sans annoncer un faux succès. Les étapes et le nombre d'impressions importées sont réels ; aucun pourcentage de téléchargement fictif. Les erreurs détaillées sont dans les logs Docker. Le résultat affiché concerne les exécutions gérées par le worker, pas une commande directe du script d'import lancée hors de ce suivi.

Les réglages d'affichage et d'estimation sont enregistrés par compte. La vue et la densité peuvent toujours être changées temporairement dans une collection ou un deck. Le mode Scryfall ignore les prix manuels sans les supprimer. Le bouton d'effacement exige de saisir EFFACER et retire uniquement la colonne de prix manuel ; les sources d'import, cartes et quantités sont conservées. L'inventaire étant partagé dans cette application, cet effacement concerne toutes ses collections. Faire une sauvegarde avant une suppression irréversible.

Lors d'un import ManaBox, le choix de prix vaut aussi pour les lignes correspondantes en cas de fusion : Scryfall vide leur prix manuel. Les prix bruts du CSV restent dans les métadonnées d'origine. Changer le mot de passe (12 caractères minimum) déconnecte toutes les sessions précédentes, y compris l'appareil courant.

## Catalogue et prix

Le worker actualise chaque jour le catalogue complet et les prix à partir de 03h UTC (05h en été / 04h en hiver en France). Si le démarrage survient après cet horaire, il rattrape la tâche. La date du dernier succès persiste dans le volume scryfall_cache ; un redémarrage ne relance pas une tâche déjà réussie le même jour. En cas d'échec, nouvelle tentative une heure après. Durée maximum : six heures.

L'import utilise le flux JSON/JSONL et des lots de 1 000, sans charger le catalogue complet en RAM. Il peut néanmoins consommer réseau, disque et CPU. Les imports manuel et automatique partagent un verrou. Les prix manuels des exemplaires ne sont pas écrasés. Les prix sont ceux du fichier bulk Scryfall, pas une cotation en temps réel.

L'horaire peut être changé avec `CATALOG_UPDATE_HOUR_UTC` dans l'environnement du worker. Logs : `docker compose logs worker --tail=100`.

## Modifier / déplacer une carte

Dans une collection, cliquer sur une carte puis sur « Modifier / déplacer ». Modifier la quantité, la collection, la langue physique, la finition, l'état, le prix manuel ou les indicateurs misprint/altérée. Le changement de collection déplace TOUTE la ligne ; le fractionnement n’est pas proposé, mais les opérations groupées sont disponibles depuis 0.10.0.

Un prix vide utilise Scryfall ; zéro reste un vrai prix nul. Une langue différente doit correspondre à la même édition et au même numéro dans le catalogue. Une collision avec une ligne identique retourne une erreur sans changement, pour conserver les métadonnées et prix distincts. La compatibilité de chaque finition avec l'édition n'est pas encore vérifiée.

## Sélection multiple (0.10.0)

Dans une collection, activer « Sélectionner des cartes », puis cliquer sur les lignes ou vignettes à traiter. « Sélectionner les cartes chargées » ne vise que les cartes déjà chargées, avec un plafond de 500 lignes. Faire défiler charge la suite sans la sélectionner automatiquement. Changer un filtre ou de collection efface la sélection ; changer de vue la conserve.

« Modifier / déplacer » ouvre un formulaire où tous les champs commencent sur « Ne pas modifier ». Les quantités sont conservées ; un déplacement porte sur tous les exemplaires des lignes choisies. La transaction est entièrement annulée si une ligne a disparu, une langue est indisponible ou une collision survient. Aucune fusion ni suppression automatique n'est effectuée.

## Tests

Depuis 0.11.0, les decks disposent de vues liste/classeur, de filtres (type, sous-type et mana), d'une recherche insensible aux accents, et de fiches détaillées au clic. La préférence de langue s'applique aux noms. Les images restent celles de l'impression choisie. Les cartes du deck sont chargées par l'API puis affichées progressivement par groupes de 40 ; les filtres portent sur tout le deck, pas seulement la partie visible. Si des métadonnées manquent, actualiser le catalogue. Retirer une carte du deck ne touche pas à la collection. Les règles de construction des formats, commandants et réserves ne sont pas validées automatiquement.

Tests des filtres et du rendu des decks : `node --test tests/deck-ui.test.cjs` depuis la racine du projet.

```sh
cd server
python -m unittest discover -s tests -p 'test_*.py'
```

Exécuter dans un environnement de développement avec les dépendances de `server/requirements.txt`. Les tests d'édition utilisent uniquement une base SQLite en mémoire ; ils ne remplacent pas un test PostgreSQL. Les vérifications d'exploitation (dump/restauration et import réseau réel) doivent être réalisées sur le serveur après activation.
