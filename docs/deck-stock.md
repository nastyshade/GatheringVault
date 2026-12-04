# Stock des collections et des decks

Les collections représentent les exemplaires physiques. Une affectation à un deck réserve ces exemplaires dans leur collection. Les compteurs et la valeur du tableau de bord les comptent une seule fois.

- Depuis une collection, vous pouvez affecter une carte, une sélection ou toute la collection à un deck. Une carte qui existe dans plusieurs éditions peut être affectée depuis l’impression de votre choix.
- Le détail d’une carte permet de distinguer le stock total, les exemplaires disponibles et ceux utilisés par les decks.
- Déplacer une ligne entière vers une autre collection conserve ses affectations. Retirer une carte d’un deck ou supprimer le deck libère les exemplaires.
- Si vous supprimez une collection entière, les cartes concernées restent listées dans les decks, avec leurs exemplaires manquants signalés.
- Vous pouvez remplacer une impression dans un deck si les autres exemplaires sont disponibles. La nouvelle impression est réservée et les exemplaires de l’ancienne sont libérés.

## Import d’une liste externe

Dans **Imports & exports**, choisissez **Importer une liste de deck**, puis déposez le fichier ou collez le texte. L’aperçu indique les exemplaires disponibles avec leur collection, leur édition, leur langue et leur finition. Une impression précisée dans le fichier est prioritaire sur une ligne qui donne uniquement le nom de la carte.

| Source | Export à choisir |
| --- | --- |
| Magic Online | Le fichier `.dek` ou la liste TXT. Pour les anciens fichiers DEK sans nom de carte, une actualisation Scryfall doit avoir fourni les identifiants MTGO. |
| Archidekt | Une liste TXT avec les impressions et les catégories, ou un CSV de deck. |
| Moxfield | La liste texte avec les éditions et les finitions. Collez-la dans **Coller une liste** ou importez-la en `.txt`. |
| Deckstats | L’export texte `.txt` ou `.dec`. Le numéro d’impression est lu dans les mentions comme `[M21#273]`. |
| Autre CSV de deck | Laissez la détection automatique choisir les colonnes ou utilisez **Associer les colonnes du CSV**. Le nom et la quantité sont obligatoires. L’édition, le numéro, la langue, la finition et la section sont facultatifs. |

Après confirmation, les exemplaires disponibles sont réservés au nouveau deck. Le rapport des manquants reste affiché et peut être téléchargé. Si le stock a changé entre l’aperçu et la confirmation, actualisez l’aperçu. Les suggestions de la liste sont ignorées. Le principal, la réserve et le commandant sont identifiés dans l’aperçu, puis réunis dans le deck.

Pour **ajouter des exemplaires physiques**, passez par l’import CSV de collection avant d’utiliser l’affectation au deck. L’aperçu indique les nouvelles variantes, celles qui fusionneront avec la collection choisie, les doublons dans le fichier et les cartes introuvables. Cliquez sur le numéro d’une ligne pour la corriger dans l’éditeur CSV.
