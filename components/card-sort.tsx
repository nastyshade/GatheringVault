"use client";
import {ArrowDownWideNarrow,ArrowUpWideNarrow} from "lucide-react";
import type {CardSortKey} from "@/lib/card-sort";
const options:[CardSortKey,string][]=[["default","Ordre initial"],["collector","Numéro de carte"],["mana","Mana"],["color","Couleur"],["type","Type"],["rarity","Rareté"],["quantity","Quantité"],["price","Prix"]];
export function CardSort({value,direction,onChange,onDirection,allowRarity=true,disabledKeys=[]}:{disabledKeys?:CardSortKey[];allowRarity?:boolean;value:CardSortKey;direction:"asc"|"desc";onChange:(value:CardSortKey)=>void;onDirection:(value:"asc"|"desc")=>void}){
 return <div className="card-sort"><label>Trier par<select aria-label="Trier les cartes par" value={value} onChange={event=>onChange(event.target.value as CardSortKey)}>{options.filter(([key])=>allowRarity||key!=="rarity").map(([key,label])=><option key={key} value={key} disabled={disabledKeys.includes(key)}>{label}</option>)}</select></label><button type="button" disabled={value==="default"} aria-label={direction==="asc"?"Ordre croissant : passer en décroissant":"Ordre décroissant : passer en croissant"} title={direction==="asc"?"Ordre croissant":"Ordre décroissant"} onClick={()=>onDirection(direction==="asc"?"desc":"asc")}>{direction==="asc"?<ArrowUpWideNarrow/>:<ArrowDownWideNarrow/>}<span>{direction==="asc"?"Croissant":"Décroissant"}</span></button></div>;
}
