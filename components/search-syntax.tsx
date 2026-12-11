import { ArrowLeft, ExternalLink, Search, Layers3, Palette, Coins, ScrollText, BookOpen, Gem, SlidersHorizontal, ChevronDown } from 'lucide-react';

const topics = [
  { id: 'noms', title: 'Rechercher par nom', text: 'Saisissez un nom français ou anglais. Plusieurs mots doivent tous être présents. Les guillemets recherchent une expression, et un point d’exclamation devant un nom entre guillemets demande un nom exact.', examples: ['Foudre', '"anneau solaire"', '!"Counterspell"'] },
  { id: 'types', title: 'Types et sous-types', text: 'Utilisez t: ou type:. Les types et sous-types français courants sont traduits automatiquement dans les deux modes. Une expression composée demande tous les types indiqués.', examples: ['t:ondin', 'type:"créature ondin"', 't:enchantement', '-t:terrain'] },
  { id: 'couleurs', title: 'Couleurs', text: 'Les lettres W, U, B, R et G correspondent au blanc, bleu, noir, rouge et vert. c:rg exige le rouge et le vert. Le signe = demande exactement ces couleurs, <= les limite aux couleurs indiquées, et >= exige au moins les couleurs indiquées. c:c recherche les cartes incolores et c:m les multicolores.', examples: ['c:r', 'c=wu', 'c<=br', 'c:c', 'c:m'] },
  { id: 'mana', title: 'Valeur de mana et prix', text: 'mv ou cmc filtre la valeur de mana. eur ou price filtre le prix Scryfall normal en euros. Les comparaisons =, <, <=, > et >= sont acceptées. Une carte sans prix ne correspond pas à une comparaison de prix.', examples: ['mv<=3', 'cmc=2', 'eur>10', 'price:<=2.50'] },
  { id: 'texte', title: 'Texte de règles', text: 'o:, oracle: ou text: recherche dans le texte de règles anglais du catalogue. Pour ce champ, saisissez les mots anglais de la règle, même si les noms des cartes sont affichés en français.', examples: ['o:"draw a card"', 'text:flying'] },
  { id: 'editions', title: 'Éditions, numéros et langues', text: 'e:, s: ou set: accepte le code de l’édition. cn: ou number: filtre le numéro de collection. lang: filtre la langue physique dans le mode Collection et la langue de l’impression dans Scryfall.', examples: ['e:m21', 'set:fbb cn:267', 'lang:fr'] },
  { id: 'raretes', title: 'Raretés et types particuliers', text: 'r: ou rarity: accepte common, uncommon, rare et mythic, ainsi que c, u, r et m. Les comparaisons suivent cet ordre. is:legendary et is:token recherchent les cartes légendaires et les jetons.', examples: ['r:rare', 'r>=uncommon', 'is:legendary', 'is:token'] },
  { id: 'combiner', title: 'Combiner et exclure', text: 'Un espace signifie ET. OR accepte l’une ou l’autre condition. Les parenthèses regroupent les conditions. - ou NOT exclut un terme. Placez les phrases et les noms de decks entre guillemets.', examples: ['t:ondin c:u mv<=3', '(t:ondin OR t:elfe) -c:r', 'NOT t:terrain', 'deck:"Mon deck"'] },
];
export function SearchSyntax() {
  return <div className="content search-help">
    <div className="page-head"><div><span>GUIDE DE RECHERCHE</span><h2>Syntaxe de recherche</h2><p>Construisez une recherche par nom, caractéristiques ou combinaison de filtres.</p></div></div>
    <a className="dialog-secondary" href="/recherche"><ArrowLeft size={18} />Revenir à la recherche</a>
    <div className="syntax-intro">
      <section className="collection-tool-panel"><Layers3 size={24} /><h3>Collection</h3><p>Vos collections et decks, avec les filtres présentés ici.</p></section>
      <section className="collection-tool-panel"><Search size={24} /><h3>Scryfall</h3><p>Tout le catalogue et la syntaxe complète du moteur officiel.</p></section>
    </div>
    <p className="syntax-tip">Essayez un exemple en cliquant dessus. Les types courants sont reconnus en français. Le texte de règles se recherche en anglais.</p>
    <div className="syntax-guide-grid">{topics.map((topic, index) => {
      const Icon = [Search, Layers3, Palette, Coins, ScrollText, BookOpen, Gem, SlidersHorizontal][index];
      return <section id={topic.id} className="collection-tool-panel syntax-topic-card" key={topic.id}>
        <header><Icon size={22} /><h3>{topic.title}</h3></header>
        <div className="syntax-examples">{topic.examples.map(example => <a key={example} href={'/recherche?'+new URLSearchParams({mode:'vault',q:example})}><code>{example}</code></a>)}</div>
        <details><summary><ChevronDown size={16} />Comprendre ces filtres</summary><p>{topic.text}</p></details>
      </section>;
    })}</div>
    <section className="collection-tool-panel"><h3>Aller plus loin avec Scryfall</h3><p>Formats, identité couleur, coût de mana, force, endurance… Retrouvez les filtres spécialisés dans la référence officielle.</p><a href={'/recherche?'+new URLSearchParams({mode:'scryfall',q:'f:commander id:wu mv<=3'})}>Essayer une recherche Commander blanc et bleu</a><p><a href="https://scryfall.com/docs/syntax" target="_blank" rel="noreferrer">Référence complète de Scryfall <ExternalLink size={16} /></a></p></section>
  </div>;
}
