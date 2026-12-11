<div align="center">

<img src="https://raw.githubusercontent.com/nastyshade/GatheringVault/main/public/mascot.png" alt="Mascotte de GatheringVault" width="180">

<a name="gatheringvault"></a>

# 🔮 GatheringVault

**Gestionnaire auto-hébergé de collections et de decks Magic: The Gathering**

[![Version](https://img.shields.io/badge/version-1.12.3-d7553d?style=for-the-badge)](lib/releases.ts)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](docker-compose.yml)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](package.json)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](server/requirements.txt)

Organisez vos cartes physiques, suivez leur valeur, construisez vos decks et partagez une vue publique de votre bibliothèque depuis votre propre serveur.

[ℹ️ Présentation](#présentation) · [🖼️ Showcase](#showcase) · [⭐ Fonctionnalités](#fonctionnalités) · [🏗️ Architecture](#architecture) · [⚙️ Installation](#installation) · [🤝 Contribution](#contribution) · [📖 Wiki](https://github.com/nastyshade/GatheringVault/wiki)

<img src="https://raw.githubusercontent.com/nastyshade/GatheringVault/main/public/readme/tableau-de-bord.jpg" alt="Tableau de bord de GatheringVault avec une bibliothèque de démonstration" width="1000">

</div>

---

<a name="sommaire"></a>

## 🧭 Sommaire

- [Présentation](#présentation)
- [Showcase](#showcase)
- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Premiers pas](#premiers-pas)
- [Imports et exports](#imports-et-exports)
- [Catalogue et prix](#catalogue-et-prix)
- [Journal des versions](CHANGELOG.md)
- [Sauvegardes](#sauvegardes)
- [Mise à jour](#mise-à-jour)
- [Tests](#tests)
- [Sécurité et partage](#sécurité-et-partage)
- [Documentation](#documentation)
- [Limites connues](#limites-connues)
- [Contribution](#contribution)
- [Mentions](#mentions)

<a name="présentation"></a>

## ℹ️ Présentation

GatheringVault est une application web personnelle conçue pour inventorier une collection physique de cartes Magic: The Gathering. Elle associe un catalogue Scryfall commun à un inventaire privé par utilisateur, tout en conservant les informations propres à chaque exemplaire : édition, langue, finition, état, prix manuel et emplacement.

L’application est pensée pour être déployée avec Docker Compose sur un serveur personnel. Toutes les données persistantes restent sous le contrôle de l’administrateur de l’instance.

<a name="showcase"></a>

## 🖼️ Showcase

Captures de GatheringVault avec des données de démonstration.

### 🗂️ Les collections

<img src="https://raw.githubusercontent.com/nastyshade/GatheringVault/main/public/readme/collections.jpg" alt="Les collections de démonstration présentées sous forme de classeurs" width="1000">

### 🃏 Les decks

<img src="https://raw.githubusercontent.com/nastyshade/GatheringVault/main/public/readme/decks.jpg" alt="Les decks de démonstration présentés dans leurs deckboxes personnalisées" width="1000">

<a name="fonctionnalités"></a>

## ⭐ Fonctionnalités

### 🗂️ Collections

- Collections personnalisées avec nom, description, couleur et image de couverture.
- Vue globale **Toutes les cartes** réunissant l’ensemble des collections.
- Affichages en liste ou sous forme de classeur.
- Recherche, filtres par type, sous-type, couleur et valeur de mana.
- Page de recherche dédiée, mode GatheringVault réunissant collections et decks, mode Scryfall en ligne et formulaire avancé.
- Filtres locaux de type Scryfall pour les noms, types, couleurs, éditions, raretés, mana et prix, avec groupes OR et exclusions. Le mode Scryfall donne accès à la syntaxe complète.
- Tri par nom, mana, couleur, type, quantité, prix ou numéro de collection.
- Défilement progressif pour les bibliothèques volumineuses.
- Regroupement d’une même carte avec accès aux éditions et variantes physiques possédées.
- Sélection multiple, modification et déplacement groupés.
- Suppression confirmée d’une collection, y compris lorsqu’elle n’est pas vide.

### 🃏 Decks

- Decks illustrés avec vues par sections, liste ou classeur.
- Courbe de mana empilée par couleur ou type de carte.
- Statistiques de couleurs, types, quantités et valeur estimée.
- Les cartes d’un deck réservent des exemplaires réels présents dans les collections.
- Affectation manuelle d’une carte ou affectation complète d’une collection à un deck.
- Affectation groupée conservant les quantités, éditions, langues, finitions et états.
- Traçabilité de la collection actuelle de chaque exemplaire utilisé dans un deck.
- Signalement visuel des cartes devenues absentes d’une collection sans les retirer du deck.

### 📚 Catalogue et extensions

- Catalogue Magic alimenté par les données Scryfall.
- Bibliothèque des extensions avec progression des cartes possédées.
- Cartes possédées en couleur et cartes manquantes en niveaux de gris.
- Noms d’extensions français lorsqu’une traduction est disponible.
- Fiches détaillées, symboles de mana, légalité et informations d’impression.

### 👥 Comptes et partage

- Instance multi-utilisateur sur invitation administrateur.
- Collections, decks, préférences et exports isolés par propriétaire.
- Page publique configurable : collections, decks, compteurs et valeur facultative.
- Liens révocables et renouvelables.
- Choix du thème, de la langue des cartes, de la taille du texte et de la vue par défaut.
- Avatar personnalisé et changement de mot de passe.

### 🛠️ Exploitation

- Tableau de bord avec quantités, valeur estimée et derniers ajouts.
- Actualisation Scryfall automatique ou manuelle avec suivi de progression.
- Diagnostic de l’API, de la base et du scanner.
- Sauvegardes PostgreSQL automatiques et déclenchement manuel.
- Journal des versions intégré à l’application.

<a name="architecture"></a>

## 🏗️ Architecture

| Service | Rôle | Exposition |
|---|---|---|
| `frontend` | Interface React/Vinext et passerelle vers l’API | Port hôte `7642` |
| `api` | API FastAPI, authentification et logique métier | Réseau Docker interne |
| `worker` | Actualisation planifiée du catalogue et des prix Scryfall | Interne |
| `scanner` | Reconnaissance expérimentale de cartes par caméra/OCR | Interne |
| `backup` | Sauvegardes PostgreSQL planifiées et manuelles | Interne |
| `db` | PostgreSQL 16 | `127.0.0.1:55432` uniquement |
| `redis` | Coordination technique du worker | Interne |

Les données sont conservées dans des volumes Docker nommés. Les dumps PostgreSQL sont écrits dans le dossier local `backups/`.

<a name="prérequis"></a>

## 📋 Prérequis

- Docker Engine avec le plugin Docker Compose.
- Une machine Linux ou un NAS capable d’exécuter les conteneurs du projet.
- Environ 4 Go de mémoire recommandés pendant la construction et l’import initial du catalogue.
- Un proxy inverse HTTPS pour une utilisation hors du réseau local.
- Un accès réseau sortant pour télécharger les images Docker, les dépendances et le catalogue Scryfall.

Node.js et Python ne sont nécessaires sur l’hôte que pour le développement ou l’exécution locale des tests.

<a name="installation"></a>

## ⚙️ Installation

[Installer une version publiée avec les images Docker](docs/distribution.md) ou suivre les étapes ci-dessous pour construire depuis les sources.

### 📝 1. Préparer la configuration

Depuis la racine du projet :

```bash
cp .env.example .env
```

Modifiez ensuite `.env` :

```dotenv
POSTGRES_USER=gatheringvault
POSTGRES_PASSWORD=un-mot-de-passe-fort
POSTGRES_DB=gatheringvault
APP_SECRET=une-cle-longue-aleatoire
ADMIN_USERNAME=admin
ADMIN_PASSWORD=un-autre-mot-de-passe-fort
```

Une clé peut par exemple être générée avec :

```bash
openssl rand -hex 32
```

> Ne publiez jamais votre fichier `.env`. Conservez également une copie sûre de ses secrets.

### 🐳 2. Construire et démarrer les services

```bash
docker compose up -d --build
```

### 🚦 3. Vérifier le démarrage

```bash
docker compose ps
docker compose logs api worker --tail=100
```

L’interface est alors disponible sur `http://adresse-du-serveur:7642`.

Pour un accès distant, placez ce port derrière un proxy inverse HTTPS. N’exposez pas directement PostgreSQL, Redis, l’API ou le scanner sur Internet.

<a name="premiers-pas"></a>

## 🚀 Premiers pas

1. Sur une base neuve, lancez `docker compose exec api python -m scripts.seed`.
2. Connectez-vous avec le compte administrateur défini dans `.env`.
3. Attendez la première actualisation du catalogue ou lancez-la depuis l’administration.
4. Créez une collection ou importez un fichier CSV ManaBox.
5. Vérifiez les langues, finitions, états et quantités importés.
6. Créez un deck, puis affectez-lui des cartes depuis vos collections.
7. Configurez vos préférences d’affichage et d’estimation.

Pour inviter d’autres personnes, générez un lien depuis l’administration en choisissant sa durée et le nombre de comptes qu’il permet de créer. Chaque compte possède son propre coffre privé.

<a name="imports-et-exports"></a>

## 🔄 Imports et exports

L’aperçu enregistre un brouillon privé par type d’import. Retrouvez-le dans **Imports & exports** après une coupure, y compris depuis un autre appareil connecté au même coffre. Le fichier reste dans le brouillon jusqu’à sa confirmation, son abandon ou son remplacement. Après confirmation, GatheringVault conserve le résultat et retire le fichier. Une confirmation répétée du même brouillon affiche ce résultat.

### 📥 Import ManaBox

L’import de collection accepte les exports CSV ManaBox. Il permet notamment de :

- créer une nouvelle collection ou utiliser une collection existante ;
- fusionner les lignes compatibles ;
- conserver les prix ManaBox comme prix manuels ou utiliser les prix Scryfall ;
- afficher précisément les lignes refusées et leurs erreurs de format.

Un flux pratique consiste à importer un scan ManaBox dans une collection de transit, affecter toute cette collection à un deck, puis déplacer les cartes vers leurs collections définitives à l’aide des filtres et de la sélection multiple.

### 📄 Listes de decks externes

L’import de listes de decks accepte les fichiers MTGO `.dek`, les listes `.txt` ou `.dec` et les CSV de deck. Il prend en compte l’édition, le numéro, la langue ou la finition quand le fichier les fournit. L’aperçu détaille les exemplaires proposés. La validation réserve les disponibles et affiche les manquants séparément. Les sections de la liste sont réunies dans le deck, sauf les suggestions. Le [guide des imports](docs/deck-stock.md) indique les formats à choisir et les champs reconnus.

### 📤 Exports

GatheringVault propose l’export global de l’inventaire, d’une collection ou d’un deck. Les fichiers CSV sont protégés contre l’interprétation accidentelle de formules par les tableurs.

Un export CSV ne remplace pas une sauvegarde complète de la base.

<a name="catalogue-et-prix"></a>

## 💶 Catalogue et prix

Le worker actualise automatiquement le catalogue complet et les prix Scryfall à partir de **03 h UTC**. Une actualisation manuelle peut être lancée depuis l’administration.

- Import par lots afin de limiter l’utilisation mémoire.
- Verrou partagé entre les exécutions manuelles et planifiées.
- Nouvelle tentative après une erreur.
- Conservation des prix manuels des exemplaires.
- Traductions françaises complétées par une source secondaire et des corrections locales.

Les prix Scryfall sont des estimations issues du catalogue importé, pas des cotations en temps réel.

Chaque actualisation réussie enregistre un relevé de la valeur globale, de chaque collection et des cotations des impressions possédées ou souhaitées. Les séries distinguent les prix Scryfall normal et foil des valeurs calculées à partir des prix manuels appliqués. Les relevés commencent au premier import réussi après la mise à jour.

<a name="sauvegardes"></a>

## 💾 Sauvegardes

Le service `backup` crée un dump PostgreSQL complet au démarrage puis quotidiennement. Les sauvegardes automatiques de plus de 14 jours sont supprimées uniquement après une nouvelle sauvegarde réussie.

Déclenchement manuel :

```bash
docker compose exec backup python3 /app/backup.py --once
```

Les dumps se trouvent dans `./backups`. Copiez-les régulièrement sur un autre support et testez leur restauration dans une base temporaire distincte.

> Les sauvegardes ne sont pas chiffrées. Protégez leur répertoire et ne les publiez jamais dans le dépôt.

<a name="mise-à-jour"></a>

## 🔧 Mise à jour

Avant toute mise à jour importante, déclenchez une sauvegarde et attendez sa réussite.

```bash
docker compose up -d --build frontend api worker backup
docker compose logs api worker backup --tail=100
```

Conservez le fichier `.env` et les volumes existants.

Pour une modification qui touche uniquement l’interface, reconstruisez le service `frontend` depuis le dossier du projet :

```bash
docker compose up -d --build --no-deps frontend
```

Docker réutilise la couche des dépendances tant que `package.json` et `package-lock.json` restent identiques. Le premier build après une modification du Dockerfile peut encore être plus long, le temps de créer cette couche.

> N’utilisez pas `docker compose down -v` pour une mise à jour : l’option `-v` supprime les volumes persistants et peut entraîner une perte de données.

<a name="tests"></a>

## 🧪 Tests

### 🖥️ Interface

```bash
node --test tests/*.test.cjs
npm run typecheck
npm run build
```

### 🐍 API dans Docker

```bash
docker compose run --rm --no-deps \
  -v "$PWD/server/tests:/app/tests:ro" \
  api python -m pytest tests -q
```

Les tests utilisent une base temporaire et ne remplacent pas une validation de sauvegarde/restauration sur PostgreSQL.

<a name="sécurité-et-partage"></a>

## 🔒 Sécurité et partage

- Utilisez HTTPS dès que l’application sort du réseau local.
- Choisissez des secrets différents et robustes pour PostgreSQL, l’administrateur et `APP_SECRET`.
- Ne publiez ni `.env`, ni `backups/`, ni les volumes Docker.
- Les pages publiques sont désactivées par défaut et restent accessibles à toute personne possédant leur lien après activation.
- Renouvelez ou désactivez immédiatement un lien diffusé par erreur.
- Les notes privées, données d’achat et sources d’import ne sont pas exposées sur les pages publiques.
- L’administrateur gère l’instance et les invitations, sans interface d’accès aux bibliothèques privées des autres comptes.

<a name="documentation"></a>

## 📖 Documentation

- [Maintenance, sauvegardes et catalogue](MAINTENANCE.md)
- [Comptes, invitations et partage](MULTIUSER.md)
- [Partage public de bibliothèque](LIBRARY-SHARING.md)
- [Format historique des imports de deck](DECK-TXT.md)
- [Politique de version](VERSIONING.md)
- [Migrations et validation PostgreSQL](docs/migrations.md)
- [Historique intégré des versions](lib/releases.ts)

<a name="limites-connues"></a>

## ⚠️ Limites connues

- Le scanner par caméra/OCR reste expérimental. Pour une saisie importante, le scan ManaBox suivi d’un import CSV est recommandé.
- La PWA ne propose pas de fonctionnement hors ligne complet.
- GatheringVault ne valide pas automatiquement toutes les règles de construction propres aux formats Magic.
- Les prix ne constituent ni une offre d’achat, ni une estimation professionnelle.

<a name="contribution"></a>

## 🤝 Contribution

Les contributions sont les bienvenues : correction de bugs, amélioration de l’interface, documentation ou tests.

1. Créez une branche dédiée.
2. Effectuez une modification ciblée.
3. Ajoutez ou adaptez les tests concernés.
4. Vérifiez la compilation.
5. Ouvrez une proposition de modification avec une description claire.

Avant de proposer un changement de modèle de données, prévoyez une migration compatible avec les installations existantes et sans suppression implicite d’inventaire.

<a name="mentions"></a>

## ⚖️ Mentions

GatheringVault est un projet indépendant et non affilié à Wizards of the Coast.

Magic: The Gathering, ses noms, symboles et illustrations appartiennent à leurs ayants droit respectifs. Les données de cartes et prix utilisées par l’application proviennent notamment de [Scryfall](https://scryfall.com/). Consultez les conditions des services et sources de données avant toute diffusion publique.

La structure de ce README est inspirée du projet [Document My Project](https://github.com/luisvent/document_my_project).

<p align="right"><a href="#gatheringvault">Retour en haut</a></p>
