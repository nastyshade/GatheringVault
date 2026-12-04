export type StatCard={quantity:number;cmc?:number|null;type_line?:string|null;colors?:string[]|null};

export const CARD_TYPES=[['Creature','Créatures'],['Instant','Éphémères'],['Sorcery','Rituels'],['Enchantment','Enchantements'],['Artifact','Artefacts'],['Land','Terrains'],['Planeswalker','Planeswalkers'],['Battle','Batailles']] as const;
export const COLOR_LABELS:Record<string,string>={W:'Blanc',U:'Bleu',B:'Noir',R:'Rouge',G:'Vert',multi:'Multicolore',C:'Incolore',unknown:'Non renseigné'};
export const COLOR_STYLE:Record<string,string>={W:'#f1e7c6',U:'#4395d7',B:'#595861',R:'#ec625d',G:'#68b94d',multi:'#d3ae63',C:'#a4a7aa',unknown:'#777b82'};
export const TYPE_STYLE:Record<string,string>={Creature:'#ed6562',Instant:'#4995d2',Sorcery:'#7e6bd2',Enchantment:'#e7bd4f',Artifact:'#9aa0a8',Land:'#9b7659',Planeswalker:'#d0ad69',Battle:'#d16f9d',other:'#81858b',unknown:'#62666c'};

export function cardWords(card:StatCard){return (card.type_line||'').split('//').flatMap(face=>face.split('—')[0].split(/\W+/)).filter(Boolean)}
export function primaryType(card:StatCard){const words=cardWords(card);return CARD_TYPES.find(([type])=>words.includes(type))?.[0]||(card.type_line?'other':'unknown')}
export function colorGroup(card:StatCard){const unique=card.colors==null?null:[...new Set(card.colors)];return unique==null||unique.some(color=>!['W','U','B','R','G'].includes(color))?'unknown':unique.length>1?'multi':unique[0]||'C'}

export function deckStatistics(cards:StatCard[]){
  const manaKeys=['0','1','2','3','4','5','6','7+'];
  const mana:Record<string,number>=Object.fromEntries(manaKeys.map(key=>[key,0]));
  const colors:Record<string,number>=Object.fromEntries(Object.keys(COLOR_LABELS).map(key=>[key,0]));
  const types:Record<string,number>=Object.fromEntries(CARD_TYPES.map(([key])=>[key,0]));
  const colorStacks:Record<string,Record<string,number>>=Object.fromEntries(manaKeys.map(key=>[key,{}]));
  const typeStacks:Record<string,Record<string,number>>=Object.fromEntries(manaKeys.map(key=>[key,{}]));
  let total=0,lands=0,unknownMana=0,unknownTypes=0,otherTypes=0,manaSum=0,manaCount=0;
  for(const card of cards){
    const quantity=card.quantity;total+=quantity;
    const words=cardWords(card),isLand=words.includes('Land'),mainType=primaryType(card),color=colorGroup(card);
    if(isLand)lands+=quantity;
    if(!card.type_line)unknownTypes+=quantity;
    else{let matched=false;for(const [type] of CARD_TYPES){if(words.includes(type)){types[type]+=quantity;matched=true}}if(!matched)otherTypes+=quantity}
    colors[color]+=quantity;
    if(!isLand){
      if(!card.type_line||card.cmc==null||!Number.isFinite(card.cmc)||card.cmc<0)unknownMana+=quantity;
      else{const key=card.cmc>=7?'7+':String(card.cmc);mana[key]=(mana[key]||0)+quantity;colorStacks[key]??={};typeStacks[key]??={};colorStacks[key][color]=(colorStacks[key][color]||0)+quantity;typeStacks[key][mainType]=(typeStacks[key][mainType]||0)+quantity;manaSum+=card.cmc*quantity;manaCount+=quantity}
    }
  }
  return {total,lands,unknownMana,unknownTypes,otherTypes,colors,types,colorStacks,typeStacks,average:manaCount?manaSum/manaCount:null,mana:Object.entries(mana).sort(([a],[b])=>parseFloat(a)-parseFloat(b))};
}
