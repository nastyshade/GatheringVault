# Partage de bibliothèque — 0.17.0

Depuis le menu avatar > Partage, chaque propriétaire configure son lien public.
Rien n’est activé automatiquement. Le bouton Enregistrer applique les choix :

- Toutes les collections (y compris futures), ou uniquement celles cochées.
- Decks cochés, indépendamment des collections. Les nouveaux decks restent privés.
- Widgets de compteurs et valeur optionnels ; les prix par carte suivent le widget de valeur.
- Titre public et thème dédiés ; le nom d’affichage, l’identifiant et l’avatar du compte ne sont pas publiés.

Les cartes affichent nom, image, édition, numéro, langue, finition et quantité.
Les notes, données d’achat, sources d’import et prix manuels bruts restent privés.
La valeur des collections suit la préférence d’estimation ; les decks utilisent Scryfall normal/foil.
Les totaux des deux catégories restent séparés. Unique signifie impression distincte.
Les filtres ne modifient pas les widgets globaux de la sélection publiée.

Le lien garde son adresse quand on modifie la sélection. Renouveler le lien invalide
l’ancien ; désactiver puis réactiver crée également un nouveau lien.
Les anciens liens par collection restent indépendants, listés et révocables depuis Partage.

## Déploiement

Reconstruire API et frontend. Le démarrage de l’API crée la nouvelle table
library_shares via le mécanisme existant Base.metadata.create_all.
Aucune ligne d’inventaire, aucun deck et aucun ancien lien ne sont supprimés.
Une sauvegarde avant mise à jour reste recommandée.

## Garanties techniques

Les routes privées /sharing exigent une session et valident chaque identifiant contre son propriétaire.
Le jeton aléatoire se transmet dans le fragment du lien puis dans un POST, jamais dans un paramètre URL.
Le jeton est conservé pour permettre au seul propriétaire authentifié de recopier son lien.
Les réponses sont no-store et noindex. Un lien diffusé reste accessible à son détenteur jusqu’à révocation.
Les lectures publiques utilisent une portée explicite propriétaire + sélections, pas une connexion en tant que propriétaire.
Les facettes, totaux et cartes utilisent cette même portée. La pagination est limitée à 100 lignes par requête.
Les widgets masqués ne sont pas sérialisés dans la réponse, et les mutations d’inventaire sont interdites à une session publique.
