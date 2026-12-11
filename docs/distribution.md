# Installer une version publiée

GatheringVault se déploie avec Docker Compose sur un hôte Linux. Les images du projet sont publiées pour Linux amd64 dans [GitHub Packages](https://github.com/nastyshade?tab=packages&repo_name=GatheringVault). Les [releases GitHub](https://github.com/nastyshade/GatheringVault/releases) donnent le numéro de la version et les changements associés.

## Démarrer avec les images

Choisissez une release et récupérez ses sources. L’exemple ci-dessous utilise la version 1.12.3.

```bash
git clone --branch v1.12.3 --depth 1 https://github.com/nastyshade/GatheringVault.git
cd GatheringVault
cp .env.example .env
```

Dans `.env`, renseignez `POSTGRES_PASSWORD`, `APP_SECRET` et `ADMIN_PASSWORD`, puis ajoutez `GV_VERSION=1.12.3`. Le guide d’[installation](../README.md#installation) détaille les variables et le premier démarrage. Pour le mot de passe PostgreSQL, une chaîne hexadécimale générée avec `openssl rand -hex 24` évite les caractères réservés dans l’URL de connexion.

```bash
docker compose -f docker-compose.yml -f compose.release.yml pull
docker compose -f docker-compose.yml -f compose.release.yml up -d --no-build
```

Sur une base neuve, initialisez le compte administrateur après le démarrage.

```bash
docker compose -f docker-compose.yml -f compose.release.yml exec api python -m scripts.seed
```

Ouvrez l’interface sur le port 7642 et connectez-vous avec le compte administrateur configuré. Le premier import du catalogue peut prendre du temps. Le scanner est encore en bêta.

## Mettre à jour

Effectuez une [sauvegarde](../MAINTENANCE.md), puis récupérez les fichiers de la nouvelle release dans le même dossier de déploiement. Mettez `GV_VERSION` à jour dans `.env` et relancez les deux commandes Docker Compose. Conservez `.env`, les sauvegardes et les volumes existants.

## Construire les images sur votre machine

La procédure d’[installation depuis les sources](../README.md#installation) fonctionne avec le seul fichier `docker-compose.yml`. Utilisez-la si aucune image n’est disponible pour votre processeur.
