export function deckQuantityMessage(name:string,before:number,after:number){
  const delta=after-before;
  if(delta===0)return name+" : quantité inchangée.";
  const count=Math.abs(delta);
  return name+" : "+count+" exemplaire"+(count>1?"s":"")+" "+(delta>0?"ajouté":"retiré")+(count>1?"s":"")+" (total : "+after+").";
}
