export type DeckStockVariant={inventory_line_id:string;space_id:string;space_name:string;lang:string;finish:string;condition:string;misprint:boolean;altered:boolean;quantity:number};
export type DeckCardData={price_eur?:string|null;price_eur_foil?:string|null;estimated_value?:string;unpriced_quantity?:number;foil_quantity?:number;allocated_quantity?:number;missing_quantity?:number;inventory_missing?:boolean;stock_variants?:DeckStockVariant[];id:string;name:string;english_name?:string;set_code:string;collector_number:string;lang:string;catalog_lang?:string;finish?:string;condition?:string;misprint?:boolean;altered?:boolean;image_uri:string|null;quantity:number;type_line?:string|null;rarity?:string|null;cmc?:number|null;creature_types?:string[];colors?:string[]|null};
export function filterDeck(cards:DeckCardData[],query:string,type:string,subtype:string,mana:string){
  const normalize=(value:string)=>value.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
  const needle=normalize(query.trim());
  return cards.filter(card=>(!needle||normalize(`${card.name} ${card.english_name||""}`).includes(needle))&&(!type||(card.type_line||"").split("//").some(face=>face.split("—")[0].split(/\W+/).includes(type)))&&(!subtype||(card.creature_types||[]).includes(subtype))&&(mana===""||(card.cmc!=null&&card.cmc===Number(mana))));
}
