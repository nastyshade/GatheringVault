"use client";
import {useState,type FormEvent} from "react";
import {Dialog,DialogContent,DialogHeader,DialogTitle,DialogDescription,DialogFooter} from "@/components/ui/dialog";
import { Check, X } from "lucide-react";
import {useVault} from "./vault-data";

export function BulkInventoryEditor({ids,onClose,onSaved}:{ids:string[];onClose:()=>void;onSaved:()=>Promise<void>}){
  const {spaces}=useVault();
  const [priceChoice,setPriceChoice]=useState("");
  const [changes,setChanges]=useState<Record<string,string|boolean|null>>({});
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  function choose(key:string,value:string){setChanges(old=>{const next={...old};if(value==="")delete next[key];else next[key]=value;return next})}
  async function submit(event:FormEvent){event.preventDefault();setBusy(true);setError("");try{
    const response=await fetch("/api/inventory/bulk-edit",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({line_ids:ids,changes,price_choice:priceChoice||null})});
    const data=await response.json().catch(()=>({})) as {detail?:unknown};
    if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Opération refusée. Vérifiez les valeurs.");
    await onSaved();onClose();
  }catch(error){setError(error instanceof Error?error.message:"Serveur inaccessible.")}finally{setBusy(false)}}
  const choices:Record<string,[string,Array<[string,string]>]>={
    space_id:["Déplacer vers",spaces.filter(s=>!s.archived).sort((a,b)=>a.name.localeCompare(b.name,'fr')).map(s=>[s.id,s.name])],
    lang:["Langue physique",[["fr","Français"],["en","Anglais"],["de","Allemand"],["es","Espagnol"],["it","Italien"],["ja","Japonais"]]],
    finish:["Finition",[["normal","Normale"],["foil","Foil"],["etched","Etched foil"]]],
    condition:["État",[["mint","Neuf (Mint)"],["near_mint","Quasi neuf"],["excellent","Excellent"],["good","Bon"],["light_played","Légèrement joué"],["played","Joué"],["poor","Très abîmé"]]]
  };
  return <Dialog open onOpenChange={open=>{if(!open&&!busy)onClose()}}><DialogContent className="vault-dialog inventory-editor"><DialogHeader><DialogTitle>Modifier la sélection</DialogTitle><DialogDescription>{ids.length} ligne(s) sélectionnée(s). Seuls les champs choisis seront appliqués ; toutes les quantités sont conservées.</DialogDescription></DialogHeader><form className="dialog-form" onSubmit={submit}><fieldset disabled={busy}>{Object.entries(choices).map(([key,[title,options]])=><label key={key}>{title}<select value={String(changes[key]??"")} onChange={e=>choose(key,e.target.value)}><option value="">Ne pas modifier</option>{options.map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>)}
    <label>Prix manuel par exemplaire<select value={!("manual_price" in changes)?"keep":changes.manual_price===null?"auto":"set"} onChange={e=>setChanges(old=>{const next={...old};if(e.target.value==="keep")delete next.manual_price;else next.manual_price=e.target.value==="auto"?null:"0";return next})}><option value="keep">Ne pas modifier</option><option value="auto">Rétablir le prix Scryfall</option><option value="set">Définir un prix commun</option></select></label>
    {changes.manual_price!=null&&<label>Prix commun (€)<input required type="number" min="0" max="9999999999.99" step="0.01" value={String(changes.manual_price)} onChange={e=>setChanges({...changes,manual_price:e.target.value})}/></label>}
    {[["misprint","Erreur d’impression"],["altered","Carte altérée"]].map(([key,title])=><label key={key}>{title}<select value={key in changes?String(changes[key]):""} onChange={e=>setChanges(old=>{const next={...old};if(e.target.value==="")delete next[key];else next[key]=e.target.value==="true";return next})}><option value="">Ne pas modifier</option><option value="true">Oui</option><option value="false">Non</option></select></label>)}
    {changes.space_id&&<label>En cas de prix différents<select value={priceChoice} onChange={e=>setPriceChoice(e.target.value)}><option value="">Demander avant de fusionner</option><option value="destination">Garder le prix de la destination</option><option value="source">Garder le prix des exemplaires déplacés</option></select></label>}
    <p>Les exemplaires identiques sont regroupés dans la collection de destination, avec leurs affectations aux decks.</p>
  </fieldset>{error&&<p className="inline-notice error" role="alert">{error}</p>}<DialogFooter><button className="dialog-secondary" type="button" disabled={busy} onClick={onClose}><X /> Annuler</button><button className="primary" disabled={busy||!Object.keys(changes).length}><Check /> {busy?"Application…":`Appliquer à ${ids.length} ligne(s)`}</button></DialogFooter></form></DialogContent></Dialog>;
}
