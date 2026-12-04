# Comptes et partage — 0.14.0

## Déploiement depuis le coffre mono-utilisateur

1. Dans les paramètres actuels, lancer une sauvegarde et attendre son succès. Conserver cette sauvegarde hors du serveur si possible.
2. Vérifier que ADMIN_USERNAME dans le fichier .env désigne le compte administrateur existant. Ne pas modifier son mot de passe pour la migration.
3. Reconstruire les services : docker compose up -d --build api frontend worker
4. Contrôler docker compose logs api --tail=80 avant de créer une invitation.

Au démarrage de l’API, une transaction attribue les collections et decks sans propriétaire à ADMIN_USERNAME, sans changer les cartes, quantités, prix, préférences ou identifiants. Si un seul compte existe, il est reconnu comme administrateur. Si plusieurs comptes existent et que le propriétaire ne peut pas être identifié, le démarrage s’arrête sans attribution arbitraire. Les redémarrages ne réattribuent pas les données déjà rattachées.

Ne pas relancer l’import Scryfall, le seed ou une suppression de volumes pour cette mise à jour. Un retour à l’ancienne API mono-utilisateur après ouverture des invitations serait dangereux : elle ne respecte pas les propriétaires. Garder les nouvelles protections ou restaurer la sauvegarde pré-migration avant tout retour en arrière.

## Invitations

Ouvrez **Administration → Invitations** pour choisir une durée et un nombre d’inscriptions. Par défaut, un lien est à usage unique. Le compteur augmente quand un nouveau compte est créé. Un nom déjà pris laisse le compteur inchangé. Copiez le lien à sa création. La base conserve son empreinte. Les nouveaux comptes démarrent avec un coffre vide et les droits de membre.

## Gestion des membres

Dans **Administration → Comptes utilisateurs**, les limites sur les collections, les decks et les exemplaires physiques sont facultatives. Laisser un champ vide retire la limite. Une limite inférieure au stock actuel empêche de l’augmenter et permet de continuer à le consulter ou à le réduire.

Pour supprimer un compte, bloquez sa connexion, lancez une sauvegarde dans la section **Maintenance** et attendez sa réussite. Saisissez l’identifiant exact du compte pour confirmer. Le journal d’administration conserve la trace de la suppression. En cas de restauration, utilisez un environnement séparé pour éviter d’écraser les changements des autres comptes.

## Partages

Ouvrir une collection > Partager. Le partage est désactivé par défaut. Son activation expose à toute personne ayant le lien le nom, la couverture et les cartes avec leurs quantités, éditions, langues et finitions. Les notes, données d’import et d’achat ne sont jamais renvoyées. Les estimations de prix nécessitent une activation explicite et suivent la préférence d’estimation du propriétaire.

Générer un nouveau lien invalide l’ancien. Désactiver le partage bloque les nouvelles consultations ; cela ne retire pas les copies déjà faites par les visiteurs. Les pages demandent aux moteurs de ne pas les indexer, sans considérer cette consigne comme une protection d’accès.

Les secrets des liens sont placés après # dans l’URL, puis envoyés dans le corps JSON à l’API : ils ne figurent pas dans les journaux HTTP d’URL. Utiliser HTTPS. Ne pas activer la journalisation des corps de requêtes sur le proxy.

## Isolation et validation

La session SQL des requêtes filtre systématiquement collections, decks et exemplaires par propriétaire, y compris les agrégats et exports. Les insertions SQL d’inventaire/deck vérifient explicitement leur destination. Le catalogue Scryfall seul reste commun. L’administrateur gère invitations et maintenance mais n’a pas d’interface d’accès aux coffres privés des membres.

Tests automatisés : server/tests/test_sharing.py. Les tests locaux utilisent une base temporaire en mémoire ; le script de migration PostgreSQL n’est pas exécuté sur les données réelles par ces tests.
