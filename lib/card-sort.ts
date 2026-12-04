export type CardSortKey="default"|"collector"|"mana"|"color"|"type"|"quantity"|"price"|"rarity";
type Sortable={id:string;name:string;collector_number?:string|null;cmc?:number|null;colors?:string[]|null;type_line?:string|null;rarity?:string|null;quantity:number;unit_price?:string|number|null;price_eur?:string|number|null};
export function colorRank(colors?:string[]|null){const mask=["W","U","B","R","G"].reduce((n,c,i)=>n+((colors||[]).includes(c)?2**i:0),0);return mask&&!(mask&(mask-1))?mask:mask?32+mask:0}
const rarityRanks = new Map([["common", 1], ["uncommon", 2], ["rare", 3], ["mythic", 4], ["special", 5], ["bonus", 6]]);
export function sortCards<T extends Sortable>(cards:T[],key:CardSortKey,direction:"asc"|"desc"):T[]{
 if(key==="default")return cards;
 const value=(card:T):number|string|null=>key==="collector"?(card.collector_number||null):key==="mana"?(card.cmc??null):key==="rarity"?(rarityRanks.get(card.rarity ?? "") ?? null):key==="color"?colorRank(card.colors):key==="type"?(card.type_line||null):key==="price"?(card.unit_price==null&&card.price_eur==null?null:Number(card.unit_price??card.price_eur)):card.quantity;
 return [...cards].sort((a,b)=>{const x=value(a),y=value(b);if(x===null&&y!==null)return 1;if(y===null&&x!==null)return -1;const delta=typeof x==="number"&&typeof y==="number"?x-y:String(x??"").localeCompare(String(y??""),"en",{numeric:key==="collector",sensitivity:"base"});return delta*(direction==="asc"?1:-1)||a.name.localeCompare(b.name,"fr")||a.id.localeCompare(b.id)});
}
