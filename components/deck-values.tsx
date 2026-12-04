import type {DeckCardData} from "@/lib/deck-filter";

export const deckEuro=(value:string|number|null|undefined)=>value==null?"—":Number(value).toLocaleString("fr-FR",{style:"currency",currency:"EUR"});
export function DeckCardValue({card}:{card:DeckCardData}){
  const foil=Math.min(card.foil_quantity||0,card.quantity),normal=card.quantity-foil;
  const missing=card.unpriced_quantity??card.quantity;
  return <div className="deck-card-value"><strong>{deckEuro(card.estimated_value)} <small>au total</small></strong><span>{normal>0&&<>Normal : {deckEuro(card.price_eur)} / carte</>}{normal>0&&foil>0&&<br/>}{foil>0&&<>Foil : {deckEuro(card.price_eur_foil)} / carte</>}</span>{missing>0&&<small>{missing} exemplaire(s) sans prix</small>}</div>;
}
export function DeckValue({cards,loading}:{cards:DeckCardData[];loading:boolean}){
  const cents=cards.reduce((sum,c)=>sum+Math.round(Number(c.estimated_value||0)*100),0);
  const missing=cards.reduce((sum,c)=>sum+(c.unpriced_quantity??c.quantity),0);
  return <section className="deck-value-summary" aria-label="Valeur estimée du deck"><div><span>VALEUR ESTIMÉE DU DECK</span><strong>{loading?"Chargement…":deckEuro(cents/100)}</strong></div><p>Prix Scryfall · exemplaires normaux et foil · deck complet, hors filtres.{!loading&&missing>0&&<span className="deck-unpriced">{missing} exemplaire(s) sans prix disponible : estimation partielle.</span>}</p></section>;
}
