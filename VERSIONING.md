# Versions de GatheringVault

La version actuelle est définie dans `package.json`, reprise par le menu avatar. `lib/releases.ts` contient le changelog affiché dans le site. Le numéro de l’API et celui du paquet racine dans `package-lock.json` doivent suivre la version courante.

- X.Y.Z : X pour une mise à jour majeure, Y pour une nouvelle fonctionnalité, Z pour un correctif. Incrémenter X remet Y/Z à zéro ; incrémenter Y remet Z à zéro.
- Point de départ : 0.0.0. Les étapes 0.0.0 à 0.8.0 sont une reconstruction thématique rétrospective de nos échanges, pas des publications datées ou des tags Git existants.
- Première version avec un historique explicite : 0.9.0.
- Cycle 0.x : **Les Brumes d’Aetherive**. Chaque nouveau cycle majeur recevra un nom original évoquant un univers fantastique, sans reprendre les noms des éditions Magic.
- À partir de 1.9, chaque version mineure X.Y reçoit un nom original distinct. Les correctifs X.Y.Z conservent le nom de leur version mineure. Le cycle majeur reste défini par RELEASE_CYCLE. Le contrôle release:check vérifie cette cohérence.
- Chaque livraison ajoute son entrée en tête de `lib/releases.ts`, avec les ajouts, corrections et limites réelles. Ne pas présenter les fonctionnalités prévues comme déjà disponibles.

Le scanner reste partiel ; les changements de l’historique décrivent les étapes de travail et non une garantie que tous les essais intermédiaires étaient pleinement opérationnels.

## Publication sur GitHub

Créer un tag annoté `vX.Y.Z` sur un commit validé, en utilisant le numéro de `package.json`. Le workflow `Publication` relance les vérifications, construit les images Docker et crée la release. Vérifier que les quatre images sont accessibles sans compte GitHub avant d’annoncer la release. Si un package est privé, sa visibilité se règle dans GitHub Packages.
