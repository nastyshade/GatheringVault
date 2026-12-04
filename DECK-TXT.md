# Import des decks ManaBox (0.15.0)

Dans Imports & exports, choisir « Importer un deck ManaBox (.txt) ». Le nom du fichier propose le nom du deck. La prévisualisation montre les quantités, les exemplaires foil et les erreurs avec leur numéro de ligne.

Format accepté : quantité Nom de carte (CODE) numéro, suivi éventuellement de *F* pour foil. Les lignes vides et les fins de ligne Windows sont acceptées ; les guillemets et apostrophes font partie du nom. UTF-8 avec ou sans BOM et Windows-1252 sont reconnus.

Le fichier fourni Controle.txt sert de test de régression (25 lignes). La recherche utilise exactement le nom, le code d’édition et le numéro : aucune correspondance approximative. Le TXT n’indique pas la langue ; l’impression anglaise est préférée. Une correspondance restant ambiguë est signalée.

Les sections de réserve/commandant et variantes de syntaxe non prises en charge apparaissent en erreur, sans être ignorées. Une seule erreur bloque tout l’import. Limites : 1 Mo, 2 000 lignes et 1 000 exemplaires maximum par impression dans le deck final.

En cas de nom existant pour ce compte : fusion (addition des quantités) ou copie distincte. Les collections ne sont jamais modifiées. Les versions normales et foil d’une impression restent sur une ligne de deck, avec un compteur « dont N foil » visible dans les deux vues et la fiche, également présent dans l’export CSV. Si la quantité est réduite sous le nombre de foils, ce compteur est plafonné à la nouvelle quantité.

## Avatar

Dans Paramètres : téléverser une image PNG, JPEG ou WebP fixe de 2 Mo maximum, au plus 4096 pixels par côté et 16 millions de pixels. Le serveur vérifie le contenu réel, applique l’orientation, recadre au centre en carré de 256 pixels et enlève les métadonnées. L’avatar est enregistré dans la base, donc inclus dans les sauvegardes. Cette action est immédiate et indépendante du bouton d’enregistrement des autres paramètres.

## Déploiement

Après sauvegarde : docker compose up -d --build api frontend worker

L’API ajoute automatiquement les colonnes avatar_data et foil_quantity. Les données existantes sont conservées. Aucun nouvel import Scryfall n’est imposé ; une impression absente du catalogue sera signalée dans la prévisualisation.
