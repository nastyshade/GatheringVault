# Migrations de GatheringVault

Les révisions Alembic sont dans [`server/migrations/versions/`](../server/migrations/versions/). L’API les applique au démarrage. Le script d’initialisation du compte et l’import Scryfall utilisent également ce mécanisme. Sur PostgreSQL, ces opérations partagent un verrou pour qu’un seul processus modifie le schéma à la fois.

La première révision crée le schéma sur une base neuve. Sur une ancienne installation, elle adopte les tables existantes et ajoute les colonnes manquantes. Si des collections ou des decks ont encore besoin d’un propriétaire, elle utilise `ADMIN_USERNAME` ou l’unique compte existant.

Avant la première mise à jour qui introduit Alembic, sauvegardez la base et conservez le fichier `.env`. Effectuez le redémarrage lorsque Scryfall et les sauvegardes sont au repos. L’API et le worker utilisent la même image serveur, qu’il faut reconstruire pour chacun.

```bash
docker compose build api worker frontend
docker compose up -d api worker frontend
docker compose exec api python -m alembic current
docker compose logs api worker --tail=100
```

Pour remonter avant la révision initiale, restaurez la sauvegarde antérieure dans un environnement séparé. La révision initiale peut avoir adopté des données existantes, donc Alembic refuse de la supprimer.

## Développement

Avec les dépendances Python installées, exécutez les commandes depuis `server/` et renseignez `DATABASE_URL` avec une base de développement.

```bash
python -m alembic upgrade head
python -m alembic current
python -m alembic revision --autogenerate -m "Description du changement"
```

Relisez la révision générée et vérifiez son comportement sur une base neuve et sur une copie d’un schéma précédent. Les tests PostgreSQL créent un schéma temporaire pour chaque scénario. Lancez-les avec un serveur réservé aux tests en renseignant `GV_TEST_POSTGRES_URL`.

```bash
python -m pytest tests/test_migrations.py -q
```

Pour suivre les requêtes lentes de l’API, renseignez par exemple `DATABASE_SLOW_QUERY_MS=250` dans `.env` et recréez le service API. Les journaux donnent la durée, le type d’opération et une empreinte permettant de reconnaître une même requête. Une valeur de `0` désactive la mesure.

## Inventaire et statistiques

| Index | Utilisation |
| --- | --- |
| `ix_storage_spaces_owner_id` et `ix_inventory_lines_space_id` | Restreindre et joindre l’inventaire aux collections du compte. |
| `ix_card_printings_oracle_id` | Rechercher les impressions et traductions rattachées à une même carte. |
| `ix_card_printings_set_index` | Rechercher par langue, extension et numéro de carte. |
| `ix_deck_allocations_inventory_line_id` et `ix_deck_allocations_deck_card_id` | Compter les exemplaires réservés et retrouver leur deck. |

Une recherche de texte partiel peut parcourir plusieurs lignes malgré les index sur les noms. Pour contrôler le plan retenu pour une installation précise, utilisez `EXPLAIN (ANALYZE, BUFFERS)` dans une base de test avec un catalogue et un inventaire représentatifs.

La vue par défaut de l’inventaire récupère les groupes suivant le dernier résultat, triés par date de modification décroissante puis par identifiant. Les variantes de chaque carte restent ensemble. Les tris personnalisés utilisent encore la pagination classique.

L’API garde certains agrégats en mémoire pendant 30 secondes. Les écritures d’un compte invalident ses agrégats après validation. Les valeurs du catalogue actualisées par le worker se retrouvent au prochain renouvellement. Les liens publics et leur périmètre sont vérifiés avant chaque lecture du cache.

## Préparer une version

Modifiez `version` dans `package.json` et ajoutez une entrée en tête du journal dans `lib/releases.ts`. Exécutez `npm run release:sync` pour mettre à jour le verrou de dépendances, l’API, le badge du README et `CHANGELOG.md`. La vérification `npm run release:check` détecte une différence entre ces fichiers. La publication du dépôt et le déploiement restent des opérations distinctes.
