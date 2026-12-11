import metadata from '../package.json';

export const APP_VERSION = metadata.version;
export const RELEASE_CYCLE = 'Le Pacte de Clairforge';
export const releases = [
  {
    version: '1.12.3',
    title: 'Les Sentiers d’Orélys',
    retrospective: false,
    changes: [
      'La recherche propose un accès direct aux pages, des tris et une fenêtre d’ajout à une collection ou à la liste de souhaits.',
      'Le formulaire est aligné et le guide de syntaxe présente les exemples dans des fiches dépliables.',
    ],
  },
  {
    version: '1.12.2',
    title: 'Les Sentiers d’Orélys',
    retrospective: false,
    changes: [
      'La recherche affiche le nombre total de résultats et de pages, et déplace les emplacements et decks dans les fiches.',
      'Le mode local se nomme Collection. Une page dédiée explique la syntaxe depuis le label du champ de recherche.',
    ],
  },
  {
    version: '1.12.1',
    title: 'Les Sentiers d’Orélys',
    retrospective: false,
    changes: [
      'Les types et sous-types courants sont reconnus en français dans les recherches locales et Scryfall, notamment ondin, elfe et sorcier.',
    ],
  },
  {
    version: '1.12.0',
    title: 'Les Sentiers d’Orélys',
    retrospective: false,
    changes: [
      'Une page dédiée réunit la recherche dans les collections et decks, le moteur Scryfall et un formulaire avancé.',
      'Les résultats Scryfall indiquent les cartes possédées et permettent un ajout fiable depuis une adresse locale en HTTP.',
    ],
  },
  {
    version: '1.11.8',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'Les exports CSV de collection et d’inventaire incluent la rareté et la date d’ajout, en privilégiant la date d’origine importée.',
    ],
  },
  {
    version: '1.11.7',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'Les finitions et les états des cartes sont présentés dans deux graphiques interactifs distincts sur la page Statistiques.',
    ],
  },
  {
    version: '1.11.6',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'Le classement des cartes les plus chères affiche le total des prix unitaires du top 10.',
    ],
  },
  {
    version: '1.11.5',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'L’actualisation Scryfall complète par lots les cotes manquantes des cartes possédées.',
    ],
  },
  {
    version: '1.11.4',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'Une cote récupérée dans une autre langue pour la même impression est enregistrée et la collection se rafraîchit automatiquement.',
    ],
  },
  {
    version: '1.11.3',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'La fiche rétablit les cotes Scryfall manquantes de l’impression exacte dans le catalogue local.',
      'Le classement des cartes les plus chères regroupe les impressions de chaque carte et indique le nombre d’exemplaires.',
    ],
  },
  {
    version: '1.11.2',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'Les collections distinguent les cartes sans prix des exemplaires estimés à 0 €. La fiche affiche le prix retenu par exemplaire et les cotes Scryfall de la bonne impression.',
    ],
  },
  {
    version: '1.11.1',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'Les classements par valeur cumulée et par utilisation dans les decks ont été retirés pour alléger le chargement des statistiques.',
    ],
  },
  {
    version: '1.11.0',
    title: 'Les Trésors de Lumerive',
    retrospective: false,
    changes: [
      'Le classement par valeur cumulée affiche la quantité détenue, le prix unitaire et la valeur totale par impression, langue et finition.',
      'Le classement des cartes les plus utilisées compte les exemplaires affectés aux decks, toutes éditions confondues et hors terrains.',
    ],
  },
  {
    version: '1.10.0',
    title: 'Les Souhaits de Valombre',
    retrospective: false,
    changes: [
      'Le classement des prix affiche dix cartes sur deux colonnes lorsque l’écran le permet. Le graphique des éditions montre les neuf premières et les autres éditions.',
      'Les collections peuvent afficher uniquement les cartes qui ont au moins un exemplaire disponible.',
      'La liste de souhaits présente les cartes illustrées et utilise une recherche dédiée aux impressions.',
    ],
  },
  {
    version: '1.9.0',
    title: 'Les Archives en détail',
    retrospective: false,
    changes: [
      'Les listes de decks et de collections se filtrent par tag.',
      'Les statistiques ouvrent « Toutes les cartes » avec le filtre correspondant. Les collections se filtrent aussi par langue physique, finition et état.',
      'Le regroupement par édition utilise un anneau avec les dix éditions les plus représentées et une catégorie pour les autres.',
      'Le top des prix ouvre la fiche détaillée de chaque carte.',
    ],
  },
  {
    version: '1.8.0',
    title: 'Les Cartes en chiffres',
    retrospective: false,
    changes: [
      'Les decks et les collections se trient par rareté, dans les deux sens.',
      'Le top 5 des cartes les plus chères affiche leurs illustrations et utilise la langue d’affichage du compte.',
      'La recherche retrouve les impressions en stock ou en deck à partir d’un nom traduit connu du catalogue. Le nom et l’illustration suivent la langue d’affichage lorsqu’ils sont disponibles.',
    ],
  },
  {
    version: '1.7.3',
    title: 'Les Cartes en chiffres',
    retrospective: false,
    changes: [
      'Les illustrations des collections, decks et couvertures automatiques de deck suivent la langue d’affichage lorsqu’elle est disponible pour la même édition et le même numéro.',
    ],
  },
  {
    version: '1.7.2',
    title: 'Les Cartes en chiffres',
    retrospective: false,
    changes: [
      'La projection des deckbox est appliquée à un seul niveau. La pile de cartes apparaît pendant l’ouverture du couvercle pour éviter qu’elle transparaîsse lorsque la boîte est fermée.',
    ],
  },
  {
    version: '1.7.1',
    title: 'Les Cartes en chiffres',
    retrospective: false,
    changes: [
      'Les surfaces des deckbox restent opaques si le dégradé ne se dessine pas. Les couleurs claires et les extrémités de la palette sont plus visibles.',
    ],
  },
  {
    version: '1.7.0',
    title: 'Les Cartes en chiffres',
    retrospective: false,
    changes: [
      'La page Statistiques affiche la répartition des exemplaires par rareté. Une actualisation Scryfall renseigne les raretés du catalogue existant.',
      'Les terrains et les jetons sont exclus du graphique des couleurs.',
    ],
  },
  {
    version: '1.6.1',
    title: 'Les Cartes en chiffres',
    retrospective: false,
    changes: [
      'Les statistiques tiennent sur deux colonnes au maximum et les légendes passent sous le graphique dans les panneaux étroits. Les parts non nulles inférieures à 0,1 % sont signalées.',
    ],
  },
  {
    version: '1.6.0',
    title: 'Les Cartes en chiffres',
    retrospective: false,
    changes: [
      'Les statistiques ajoutent des graphiques dédiés aux langues physiques, aux types de cartes et aux exemplaires légendaires.',
      'Le survol et la sélection des secteurs ou de la légende mettent en évidence les pourcentages des graphiques en anneau.',
    ],
  },
  {
    version: '1.5.2',
    title: 'Les Couleurs de Clairforge',
    retrospective: false,
    changes: [
      'Les bibliothèques publiques disposent de plus de temps pour charger. La requête cible les ressources autorisées et un délai dépassé affiche un message explicite.',
    ],
  },
  {
    version: '1.5.1',
    title: 'Les Couleurs de Clairforge',
    retrospective: false,
    changes: [
      'Les tags sont accessibles depuis la fenêtre « Modifier » dans les listes des decks et des collections. Les étiquettes se mettent à jour après enregistrement.',
      'Le survol des collections retrouve un halo aux couleurs du thème. Les en-têtes Statistiques, Liste de souhaits et Tags reprennent le libellé coloré.',
    ],
  },
  {
    version: '1.5.0',
    title: 'Les Couleurs de Clairforge',
    retrospective: false,
    changes: [
      'La sélection et les déplacements se trouvent dans un panneau distinct de l’attribution aux decks.',
      'Les decks détaillés mettent en valeur le format, les chiffres, la description et la remarque privée. Le commandant dispose d’un encart illustré.',
      'La page Statistiques ajoute un diagramme des couleurs et des répartitions par finition et état, sans répéter les compteurs du tableau de bord.',
      'Les en-têtes des pages, le survol des classeurs et la taille des commandes de widgets ont été harmonisés.',
    ],
  },
  {
    version: '1.4.0',
    title: 'Les Tableaux de Clairforge',
    retrospective: false,
    changes: [
      'La page Statistiques réunit la répartition des exemplaires et les cartes les plus chères. Le classement des decks presque complets a été retiré du tableau de bord.',
      'Mes decks propose un affichage détaillé par défaut, avec deux colonnes, les descriptions et les remarques privées, ainsi qu’un affichage simple mémorisé.',
      'Les tags acceptent une couleur personnalisée. Les formulaires de deck et de collection ont été réorganisés et les actions de sélection se distinguent par leur style et leur icône.',
      'Le menu principal a été réordonné. Les confirmations d’opérations s’affichent en notifications temporaires sur les écrans concernés.',
    ],
  },
  {
    version: '1.3.1',
    title: 'Les Marque-pages de Clairforge',
    retrospective: false,
    changes: [
      'Les tags apparaissent sous forme d’étiquettes colorées sur les cartes des decks et des collections. La page Tags reprend ces étiquettes et met en avant les éléments associés.',
    ],
  },
  {
    version: '1.3.0',
    title: 'Les Marque-pages de Clairforge',
    retrospective: false,
    changes: [
      'Les decks et les collections peuvent recevoir plusieurs tags. La page Tags permet de les créer, de les renommer, de les supprimer et d’ouvrir les decks et collections associés.',
    ],
  },
  {
    version: '1.2.1',
    title: 'Le Sceau des commandants',
    retrospective: false,
    changes: [
      'La vue classeur des collections affiche de nouveau la valeur estimée sous le numéro de carte.',
    ],
  },
  {
    version: '1.2.0',
    title: 'Le Sceau des commandants',
    retrospective: false,
    changes: [
      'Le détail des decks s’ouvre en vue classeur. Les vues par type et en liste restent accessibles.',
      'Un deck au format Commander peut désigner l’une de ses cartes comme commandant. Le choix suit la carte quand son impression est remplacée intégralement.',
    ],
  },
  {
    version: '1.1.1',
    title: 'Les Reliures de Clairforge',
    retrospective: false,
    changes: [
      'Les collections de destination sont triées par ordre alphabétique dans la fenêtre « Modifier la sélection ».',
    ],
  },
  {
    version: '1.1.0',
    title: 'Les Reliures de Clairforge',
    retrospective: false,
    changes: [
      'L’import ManaBox utilise les prix Scryfall par défaut. La conservation des prix ManaBox reste disponible.',
      'La liste des collections se trie par nombre d’exemplaires, nom, date de création, date de modification ou valeur estimée. « Toutes les cartes » reste en tête.',
      'Le navigateur mémorise les filtres et les tris. La fiche d’une carte permet de choisir quelle édition et langue représentent le groupe dans la collection.',
      'Les déplacements fusionnent les lignes d’inventaire identiques et conservent leurs affectations aux decks. En cas de prix manuels différents, le déplacement demande lequel garder.',
      'Les decks sont triés par nom dans les sélecteurs de la collection. Leur éditeur propose une liste déroulante pour le format.',
      'Chaque deckbox peut recevoir jusqu’à cinq couleurs. Le rendu du thème peut être rétabli pour toutes les boîtes en conservant les palettes enregistrées.',
      'La liste de souhaits dispose de sa propre page. L’option des doublons excédentaires a été retirée de la page Collections et le menu Emplacement utilise l’icône Locate.',
      'Le build Docker de l’interface réutilise la couche des dépendances et copie uniquement le résultat compilé après une modification du code.',
    ],
  },
  {
    version: '1.0.0',
    title: 'Le Pacte de Clairforge',
    retrospective: false,
    changes: [
      'L’inventaire suit les exemplaires physiques, les souhaits et les doublons excédentaires. Le tableau de bord retrace les ajouts et déplacements et permet de régler les widgets et l’affichage des valeurs.',
      'L’historique conserve les estimations de la bibliothèque, des collections et des impressions. Les prix normaux, foil et manuels sont distingués.',
      'Les decks disposent de remarques privées, du remplacement d’impression, d’une analyse de mana et de pioche et d’une estimation des cartes manquantes.',
      'Les imports de collection et de deck se reprennent après une interruption. L’aperçu ManaBox permet de corriger les lignes et de vérifier les fusions avant validation.',
      'Les listes MTGO, Archidekt, Moxfield et Deckstats utilisent le stock disponible. Les manquants sont listés séparément et les colonnes des CSV peuvent être associées manuellement.',
      'La recherche avancée, les menus contextuels, l’affichage des collections et la cohérence des dialogues améliorent la navigation quotidienne.',
      'Les administrateurs gèrent les comptes, les sessions, les invitations et les quotas. La suppression d’un compte exige une sauvegarde préalable et une confirmation.',
      'Alembic versionne les migrations. La pagination et la mise en cache des statistiques accélèrent les lectures, et les contrôles de version et les tests sont automatisés.',
    ],
  },
  {
    version: '0.32.0',
    title: 'La transmutation des archives',
    retrospective: false,
    changes: [
      'L’affectation groupée reprend désormais tous les exemplaires disponibles de chaque carte sélectionnée, et non une quantité commune.',
      'Toutes les variantes physiques sélectionnées sont conservées : édition, langue, finition, état et collection de rangement.',
      'Le détail d’une carte de deck indique ses exemplaires physiques et leur collection actuelle, même après un déplacement.',
    ],
  },
  {
    version: '0.31.2',
    title: 'Le conseil des reliquaires',
    retrospective: false,
    changes: [
      'Le bouton de suppression est désormais visible pour toutes les collections réelles, même lorsqu’elles contiennent des cartes.',
      'La collection virtuelle « Toutes les cartes » reste protégée contre la suppression.',
    ],
  },
  {
    version: '0.31.1',
    title: 'Le conseil des reliquaires',
    retrospective: false,
    changes: [
      'Nettoyage des tests historiques liés à l’ancien import de decks et à l’édition indépendante de leur inventaire.',
      'Les tests confirment désormais que toutes les cartes, terrains de base compris, restent limitées au stock physique disponible.',
      'Correction de la déclaration interne servant à conserver les cartes de deck devenues absentes d’une collection.',
    ],
  },
  {
    version: '0.31.0',
    title: 'Le conseil des reliquaires',
    retrospective: false,
    changes: [
      'Le mode de sélection des collections permet désormais d’affecter jusqu’à 500 cartes à un deck en une seule opération.',
      'Le deck cible et une quantité commune par carte peuvent être choisis avant validation.',
      'L’affectation groupée est atomique : aucun changement n’est conservé si une carte sélectionnée manque de stock.',
    ],
  },
  {
    version: '0.30.0',
    title: 'Les reliques sans foyer',
    retrospective: false,
    changes: [
      'La suppression d’une collection, même non vide, est possible après confirmation par saisie exacte de son nom.',
      'Les cartes supprimées avec une collection restent visibles dans leurs decks, grisées et signalées comme absentes du stock.',
      'Les entrées de deck orphelines ne recréent plus automatiquement de cartes dans une collection au redémarrage.',
    ],
  },
  {
    version: '0.29.1',
    title: 'Les chroniques du prisme',
    retrospective: false,
    changes: [
      'Ajout d’un catalogue français secondaire pour les extensions dont MTGJSON ne fournit aucune traduction.',
      'Les traductions françaises officielles locales sont prioritaires et restent disponibles même si le service distant est indisponible.',
    ],
  },
  {
    version: '0.29.0',
    title: 'Les chroniques du prisme',
    retrospective: false,
    changes: [
      'Les noms des extensions suivent désormais la langue d’affichage choisie, avec les traductions françaises MTGJSON et un repli sur l’anglais.',
      'L’import d’une collection ManaBox permet de choisir explicitement une collection existante ou d’en créer une nouvelle.',
    ],
  },
  {
    version: '0.28.1',
    title: 'Les chroniques du prisme',
    retrospective: false,
    changes: [
      'Accélération de la liste des extensions grâce à une agrégation directe en base de données.',
      'Ajout du symbole officiel de chaque édition dans les cadres de la page Sets.',
    ],
  },
  {
    version: '0.28.0',
    title: 'Les chroniques du prisme',
    retrospective: false,
    changes: [
      'Ajout de la bibliothèque Sets avec toutes les extensions du catalogue Scryfall et leur progression de possession.',
      'Chaque extension distingue en couleur les cartes possédées et en noir et blanc les cartes manquantes.',
      'Ajout des vues liste et classeur, de la recherche, des filtres de possession, type, sous-type et mana, du tri et du défilement infini.',
      'Les cartes et traductions d’une même édition sont dédupliquées grâce à leur numéro de collection.',
    ],
  },
  {
    version: '0.27.2',
    title: 'Les arpenteurs du reliquaire',
    retrospective: false,
    changes: [
      'Ajout du tri par numéro de carte dans les collections et les decks.',
      'Les numéros de collection sont classés naturellement, y compris lorsqu’ils comportent un suffixe alphanumérique ou un symbole.',
    ],
  },
  {
    version: '0.27.1',
    title: 'Les arpenteurs du reliquaire',
    retrospective: false,
    changes: [
      'Correction du remplacement et de la suppression des images de couverture personnalisées des collections.',
      'Les illustrations automatiques de cartes sont désormais distinguées des couvertures choisies par l’utilisateur.',
      'Les nouvelles couvertures sont validées, nettoyées et compressées avant leur enregistrement.',
    ],
  },
  {
    version: '0.27.0',
    title: 'Les arpenteurs du reliquaire',
    retrospective: false,
    changes: [
      'Nouveau module Emplacement pour estimer le classeur, les doublons et les decks à partir du stock physique existant.',
      'Analyse CSV ManaBox strictement en lecture seule, avec regroupement multi-éditions par identité Scryfall et conservation des cartes non reconnues.',
      'Recherche manuelle française et anglaise, tri, filtre, détail des decks et signalement des incohérences de stock.',
    ],
  },
  {
    version: '0.26.1',
    title: 'Les pactes de l’arsenal',
    retrospective: false,
    changes: [
      'Les états du worker Scryfall et du service de sauvegarde ne sont plus réécrits toutes les cinq secondes lorsqu’ils sont inchangés.',
      'Le heartbeat reste renouvelé toutes les vingt secondes, avec publication immédiate de la progression, des succès et des erreurs.',
    ],
  },
  {
    version: '0.26.0',
    title: 'Les pactes de l’arsenal',
    retrospective: false,
    changes: [
      'Les decks ne possèdent plus d’inventaire indépendant : chaque carte affectée réserve désormais un exemplaire réel d’une collection.',
      'L’ajout à un deck propose uniquement les éditions possédées et disponibles ; augmenter une quantité est refusé lorsque le stock est insuffisant.',
      'Les collections regroupent les différentes éditions d’une même carte, puis détaillent chaque impression, son stock total, réservé et disponible.',
      'L’import de deck et le scanner ciblé vers un deck ont été retirés. Les anciens exemplaires de deck sans collection sont récupérés automatiquement dans une collection dédiée au démarrage.',
    ],
  },
  {
    version: '0.25.1',
    title: 'Les constellations du stratège',
    retrospective: false,
    changes: [
      'Le bloc de statistiques du deck est replié par défaut et conserve son résumé visible.',
      'Les couleurs propres à chaque segment des barres empilées sont désormais correctement affichées.',
    ],
  },
  {
    version: '0.25.0',
    title: 'Les constellations du stratège',
    retrospective: false,
    changes: [
      'La vue initiale d’un deck regroupe désormais les cartes en sections par type, tout en conservant les vues liste et classeur.',
      'Les répartitions par couleur et par type ignorent les valeurs nulles et sont classées par quantité décroissante.',
      'La courbe de mana utilise des barres empilées et peut être ventilée par couleur ou par type de carte.',
    ],
  },
  {
    version: '0.24.0',
    title: 'Les échos de la grande archive',
    retrospective: false,
    changes: [
      'La recherche du header peut interroger séparément les cartes des collections, celles des decks ou le catalogue Scryfall.',
      'Les résultats possédés indiquent leur collection ou leur deck et ouvrent directement la page correspondante.',
      'Les collections peuvent être triées par prix ; le prix unitaire apparaît sous chaque carte dans les vues liste et classeur.',
    ],
  },
  {
    version: '0.23.0',
    title: 'Les sceaux des exemplaires',
    retrospective: false,
    changes: [
      'Les cartes indépendantes d’un deck peuvent changer d’édition, de langue physique, de finition, d’état et de statut altéré ou misprint.',
      'Les exemplaires liés à une collection restent protégés : leurs caractéristiques se modifient depuis la collection afin de conserver un stock cohérent.',
      'Après chaque actualisation Scryfall, les prix EUR manquants des impressions localisées sont complétés depuis l’impression anglaise strictement équivalente.',
    ],
  },
  {
    version: '0.22.0',
    title: 'Les chemins du grimoire',
    retrospective: false,
    changes: [
      'Chaque rubrique dispose maintenant de sa propre URL et peut être ouverte ou actualisée directement.',
      'Les fiches de collection et de deck ont une URL dédiée ; les boutons Précédent et Suivant restaurent réellement l’écran précédent.',
      'Les anciens liens de deck sont automatiquement convertis vers les nouvelles adresses.',
    ],
  },
  {
    version: '0.21.0',
    title: 'Les repères de la voûte',
    retrospective: false,
    changes: [
      'Tableau de bord : date du jour, suivi Scryfall, espace dans le bandeau, compteurs des collections et navigation corrigée.',
      'Paramètres regroupés par rubrique ; maintenance et invitations dans Administration. Partage et imports dans la navigation principale ; version visible sous le compte.',
      'Cases à cocher du partage recentrées. Tri des cartes par mana, couleur, type et quantité dans les collections et decks, dans les deux vues.',
    ],
  },
  {
    version: '0.20.0',
    title: 'Les terres du courant tranquille',
    retrospective: false,
    changes: [
      'Modification des decks en arrière-plan : liste et nombre de cartes déjà affichées conservés, confirmations et erreurs par toast.',
      'Les terrains de base peuvent dépasser le stock lié : le surplus reste indépendant et ne modifie jamais le stock ni la valeur des collections.',
    ],
  },
  {
    version: '0.19.1',
    title: 'Les charnières du grimoire',
    retrospective: false,
    changes: [
      'Deckboxes : couvercle articulé sur une charnière arrière, ouverture au survol et au clavier, cartes à l’intérieur et image de couverture sur la face avant.',
      'Classeurs : aperçu de six cartes réelles de la collection dans les pochettes intérieures ; animation de couverture conservée.',
    ],
  },
  {
    version: '0.19.0',
    title: 'La bibliothèque des horizons',
    retrospective: false,
    changes: [
      'Toutes les cartes : vue globale permanente en tête des collections, avec filtres, vues liste/classeur, stock et défilement infini, sans duplication des exemplaires.',
      'Classeur à charnière fixe ; survol des deckboxes simplifié sans faux couvercle détaché, illustrations plus lisibles et mouvements réduits respectés.',
      'Bandeau scanner bêta recommandant ManaBox et les exports CSV/TXT.',
    ],
  },
  {
    version: '0.18.0',
    title: 'Les liens du coffre vivant',
    retrospective: false,
    changes: [
      'Import TXT de deck : ajout optionnel dans une collection existante ou nouvelle, puis affectation des exemplaires au deck. Option décochée par défaut, anciens decks inchangés.',
      'Stock réservé visible dans les collections, liste des decks concernés et ajout au deck depuis la fiche d’un exemplaire.',
      'Retirer une carte ou supprimer un deck libère ses exemplaires sans supprimer le stock ; protection contre les affectations et réductions de stock impossibles.',
      'Langue des paramètres prioritaire lors de l’import de deck, puis anglais ; alignement des boutons d’export corrigé.',
    ],
  },
  {
    version: '0.17.0',
    title: 'Les galeries du coffre étoilé',
    retrospective: false,
    changes: [
      'Partage centralisé dans le menu avatar : toutes les collections ou une sélection, decks choisis et lien révocable. Rien n’est publié automatiquement.',
      'Page publique aux thèmes GatheringVault, titre et mascotte choisis, widgets de quantités et de valeur optionnels ; nom et avatar du compte non publiés.',
      'Navigation publique par collection ou deck, recherche, filtres de type, sous-type de créature, couleur et mana, vues liste/classeur et chargement progressif.',
      'Suppression du bouton de partage par collection ; anciens liens conservés et désactivables depuis le nouveau panneau.',
      'Paramètres alignés sur une largeur cohérente ; imports collection et deck côte à côte, export sur une seconde ligne complète.',
    ],
  },
  {
    version: '0.16.0',
    title: 'Les balances du sortilège',
    retrospective: false,
    changes: [
      'Valeur estimée des decks et de chaque carte, calculée avec les prix Scryfall normaux et foil ; exemplaires sans prix signalés et total indépendant des filtres.',
      'Notifications de quantité corrigées : ajout ou retrait du nombre exact d’exemplaires, sans conserver un ancien message de suppression.',
      'Icônes plus et moins centrées dans les commandes des decks.',
    ],
  },
  {
    version: '0.15.0',
    title: 'Les visages du codex',
    retrospective: false,
    changes: [
      'Import des decks ManaBox au format TXT : prévisualisation, erreurs par ligne, correspondance exacte nom/édition/numéro et quantités foil conservées.',
      'Création, fusion ou copie distincte d’un deck ; import intégralement annulé en cas de ligne non reconnue, sans modifier les collections.',
      'Avatar téléversable dans les paramètres, enregistré sur le compte après validation et réduction à 256 × 256 pixels ; suppression possible.',
      'Suppression du menu Réglages en doublon : les paramètres restent accessibles depuis le menu avatar.',
    ],
  },
  {
    version: '0.14.0',
    title: 'Les clefs des mondes clos',
    retrospective: false,
    changes: [
      'Comptes séparés : les collections, decks et cartes existants sont attribués au compte administrateur ; chaque nouvel utilisateur possède son coffre privé.',
      'Invitations à usage unique dans les paramètres admin, avec expiration de 1 heure à 7 jours et révocation.',
      'Partage public en lecture seule d’une collection via un lien révocable ; les prix sont optionnels, les notes et informations d’achat restent privées.',
      'Maintenance réservée à l’administrateur ; les imports, exports, estimations et modifications ne portent que sur les données de leur propriétaire.',
    ],
  },
  {
    version: '0.13.0',
    title: 'Les prismes du grimoire',
    retrospective: false,
    changes: [
      'Export CSV d’une collection seule ou d’un deck complet, depuis leur page respective, indépendamment des filtres et de la pagination.',
      'Statistiques des decks : courbe et moyenne de mana hors terrains, couleurs des cartes et répartition par types, pondérées par les quantités.',
      'Données manquantes signalées ; couleurs complétées par la prochaine actualisation Scryfall. Les cartes à plusieurs types comptent dans chaque catégorie concernée.',
    ],
  },
  {
    version: '0.12.0',
    title: 'Les gardiens du registre',
    retrospective: false,
    changes: [
      'Paramètres du compte : taille du texte, vue liste/classeur et nombre de vignettes par ligne.',
      'Estimation au choix : Scryfall uniquement ou prix manuel prioritaire ; effacement des prix manuels avec confirmation.',
      'Import ManaBox : conserver les prix du fichier ou laisser les prix manuels vides pour utiliser Scryfall.',
      'Maintenance : derniers succès, résultats, prochaines exécutions, taille des sauvegardes et lancement à la demande avec suivi.',
      'Diagnostic API, base et scanner ; changement de mot de passe avec invalidation des anciennes sessions.',
    ],
  },
  {
    version: '0.11.0',
    title: 'L’atelier des invocations',
    retrospective: false,
    changes: [
      'Decks : vues liste et classeur, densité réglable et affichage progressif des cartes.',
      'Recherche dans le deck et filtres par type, sous-type de créature et valeur de mana.',
      'Fiches au clic avec textes, symboles de mana, caractéristiques, prix et légalités de la carte.',
      'Choix de langue appliqué aux noms des cartes du deck et confirmation avant retrait ; les collections restent inchangées.',
      'La validation complète des règles du deck (format, commandant, réserve) reste à venir.',
    ],
  },
  {
    version: '0.10.0',
    title: 'Les liens du coffre',
    retrospective: false,
    changes: [
      'Sélection multiple dans les vues liste et classeur, avec sélection explicite des lignes déjà chargées (500 maximum).',
      'Déplacement et modification groupés : langue, finition, état, prix manuel, misprint et altération ; quantités conservées.',
      'Opérations atomiques : une collision ou une erreur annule tout le lot, sans fusion automatique.',
      'Fenêtre Modifier / déplacer réorganisée : titre au-dessus, champs sur toute la largeur, deux colonnes sur grand écran et une sur mobile.',
    ],
  },
  {
    version: '0.9.0',
    title: 'Le registre du coffre',
    retrospective: false,
    changes: [
      'Version et historique accessibles depuis le menu avatar. Numérotation X.Y.Z : majeure, mineure, correctif.',
      'Suppression de Scanner dans le menu latéral ; les boutons de scan restent disponibles.',
      'Estimation de l’accueil alignée sur les collections : prix manuel prioritaire, puis prix Scryfall selon la finition.',
      'Élargissement du champ de valeur de mana et migration automatique pour corriger le dépassement numérique lors de l’import Scryfall.',
      'Correction de l’avertissement datetime.utcnow dans le script d’import.',
    ],
  },
  {
    version: '0.8.0',
    title: 'Protection du coffre',
    retrospective: true,
    changes: [
      'Sauvegardes PostgreSQL quotidiennes avec rotation et actualisation quotidienne du catalogue et des prix Scryfall.',
      'Modification des exemplaires : quantité, langue physique, finition, état, prix manuel, misprint et altération.',
      'Déplacement d’une ligne vers une autre collection, avec refus des collisions pour préserver les informations.',
    ],
  },
  {
    version: '0.7.0',
    title: 'Lecture et recherche',
    retrospective: true,
    changes: [
      'Choix de la langue d’affichage des cartes dans les paramètres.',
      'Recherche dans une collection, filtres par type, sous-type de créature et valeur de mana.',
      'Polices agrandies, symboles de mana dans les fiches, simplification de l’accueil et du header.',
    ],
  },
  {
    version: '0.6.0',
    title: 'Les pages du classeur',
    retrospective: true,
    changes: [
      'Fiches détaillées au clic avec textes, caractéristiques, prix et légalités.',
      'Vues liste et classeur, chargement progressif et réglage du nombre de vignettes par ligne.',
      'Corrections de la disposition des fiches et de leur adaptation aux petits écrans.',
    ],
  },
  {
    version: '0.5.0',
    title: 'Une place pour chaque collection',
    retrospective: true,
    changes: [
      'Accueil des collections sous forme de classeurs et des decks sous forme de deckbox.',
      'Couvertures personnalisées, descriptions, compteurs et estimations des collections.',
      'Présentation portrait et animations d’ouverture au survol.',
    ],
  },
  {
    version: '0.4.0',
    title: 'Passerelle ManaBox',
    retrospective: true,
    changes: [
      'Import CSV ManaBox avec aperçu et conservation des métadonnées.',
      'Détection d’une collection existante et choix entre fusion et collection distincte.',
      'Messages d’erreur d’import détaillés et travail sur les noms contenant virgules et guillemets ; export CSV de l’inventaire.',
    ],
  },
  {
    version: '0.3.0',
    title: 'Les couleurs du mana',
    retrospective: true,
    changes: [
      'Douze thèmes accompagnés de leurs mascottes.',
      'Paramètres accessibles depuis l’avatar : nom d’affichage, sélection visuelle du thème et déconnexion.',
      'Réorganisation du choix de thème pour éviter les commandes redondantes.',
    ],
  },
  {
    version: '0.2.0',
    title: 'Premiers scans',
    retrospective: true,
    changes: [
      'Accès caméra sur mobile en HTTPS et ajout ciblé dans une collection ou un deck.',
      'Améliorations successives de l’OCR : recadrage du titre, prétraitement, délais et journaux de diagnostic.',
      'Reconnaissance de texte partielle ; identification précise de l’illustration et de l’édition laissée en attente.',
    ],
  },
  {
    version: '0.1.0',
    title: 'Un inventaire réel',
    retrospective: true,
    changes: [
      'Remplacement des données de démonstration par les collections et decks enregistrés.',
      'Création et modification des collections/decks, ajout par recherche et gestion des quantités.',
      'Remplacement des boîtes JavaScript par des fenêtres intégrées et passage à une interface sombre.',
    ],
  },
  {
    version: '0.0.0',
    title: 'Fondation de GatheringVault',
    retrospective: true,
    changes: [
      'Création de l’interface et intégration de la mascotte noir et rouge.',
      'Installation Docker : frontend, API, PostgreSQL, worker et service scanner ; création du compte.',
      'Import initial Scryfall, passage au traitement en flux pour limiter la RAM et corrections du démarrage des services.',
    ],
  },
] as const;
