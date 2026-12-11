export type VaultView="syntax"|"search"|"dashboard"|"statistics"|"collection"|"tags"|"wishlist"|"scanner"|"decks"|"sets"|"locations"|"transfer"|"profile"|"sharing"|"admin";
export type VaultLocation={view:VaultView;collectionId?:string;deckId?:string;setCode?:string};

const viewPaths:Record<VaultView,string>={
  dashboard:"/",
  search:"/recherche",
  syntax:"/recherche/syntaxe",
  statistics:"/statistiques",
  collection:"/collections",
  tags:"/tags",
  wishlist:"/liste-de-souhaits",
  scanner:"/scanner",
  decks:"/decks",
  sets:"/sets",
  locations:"/emplacements",
  transfer:"/imports-exports",
  profile:"/parametres",
  sharing:"/gestion-partage",
  admin:"/administration",
};

function validId(value?:string){return value==="all"||!!value&&/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(value)}

export function readVaultLocation(pathname:string,search=""):VaultLocation{
  const parts=pathname.replace(/^\/+|\/+$/g,"").split("/").filter(Boolean);
  if(!parts.length){
    const legacyDeck=new URLSearchParams(search).get("deck")||undefined;
    return legacyDeck&&validId(legacyDeck)?{view:"decks",deckId:legacyDeck}:{view:"dashboard"};
  }
  if(parts[0]==="recherche"&&parts[1]==="syntaxe")return {view:"syntax"};
  if(parts[0]==="collections")return validId(parts[1])?{view:"collection",collectionId:parts[1]}:{view:"collection"};
  if(parts[0]==="decks")return validId(parts[1])?{view:"decks",deckId:parts[1]}:{view:"decks"};
  if(parts[0]==="sets")return parts[1]&&/^[a-z0-9]{2,12}$/i.test(parts[1])?{view:"sets",setCode:parts[1].toLowerCase()}:{view:"sets"};
  const found=(Object.entries(viewPaths) as Array<[VaultView,string]>).find(([,path])=>path===`/${parts[0]}`);
  return found?{view:found[0]}:{view:"dashboard"};
}

export function vaultPath(view:VaultView,detailId?:string){
  if(view==="collection"&&detailId&&validId(detailId))return `/collections/${encodeURIComponent(detailId)}`;
  if(view==="decks"&&detailId&&validId(detailId))return `/decks/${encodeURIComponent(detailId)}`;
  if(view==="sets"&&detailId&&/^[a-z0-9]{2,12}$/i.test(detailId))return `/sets/${encodeURIComponent(detailId.toLowerCase())}`;
  return viewPaths[view];
}
