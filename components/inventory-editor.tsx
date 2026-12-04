"use client";
import {useState, type FormEvent} from "react";
import {Dialog,DialogContent,DialogHeader,DialogTitle,DialogDescription,DialogFooter} from "@/components/ui/dialog";
import { Check, X } from "lucide-react";
import {useVault} from "./vault-data";

export type EditableLine={id:string;name:string;quantity:number;space_id:string;lang:string;finish:string;condition:string;misprint:boolean;altered:boolean;manual_price?:string|null};
export function InventoryEditor({line,onClose,onSaved}:{line:EditableLine;onClose:()=>void;onSaved:()=>Promise<void>}) {
  const {spaces}=useVault();
  const [priceChoice,setPriceChoice]=useState("");
  const [form,setForm]=useState({...line,manual_price:line.manual_price??""});
  const [busy,setBusy]=useState(false),[error,setError]=useState("");
  async function save(event:FormEvent){
    event.preventDefault();setBusy(true);setError("");
    try {
      const response=await fetch(`/api/inventory/${line.id}${priceChoice?`?price_choice=${priceChoice}`:""}`,{method:"PUT",headers:{"content-type":"application/json"},body:JSON.stringify({quantity:form.quantity,space_id:form.space_id,lang:form.lang,finish:form.finish,condition:form.condition,misprint:form.misprint,altered:form.altered,manual_price:form.manual_price===""?null:form.manual_price})});
      const data=await response.json().catch(()=>({})) as {detail?:unknown};
      if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Vérifiez les informations saisies.");
      await onSaved();onClose();
    }catch(error){setError(error instanceof Error?error.message:"Enregistrement impossible.")}finally{setBusy(false)}
  }
  return <Dialog open onOpenChange={open=>{if(!open&&!busy)onClose()}}><DialogContent className="vault-dialog inventory-editor"><DialogHeader><DialogTitle>Modifier mes exemplaires</DialogTitle><DialogDescription>{line.name} · Les changements concernent toute cette ligne d’inventaire.</DialogDescription></DialogHeader><form className="dialog-form" onSubmit={save}><fieldset disabled={busy}>
    <label>Collection<select value={form.space_id} onChange={e=>setForm({...form,space_id:e.target.value})}>{spaces.filter(s=>!s.archived).map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
    {form.space_id!==line.space_id&&<p>Les {form.quantity} exemplaires seront déplacés dans la collection choisie.</p>}
    {form.space_id!==line.space_id&&<label>En cas de prix différents<select value={priceChoice} onChange={e=>setPriceChoice(e.target.value)}><option value="">Demander avant de fusionner</option><option value="destination">Garder le prix de la destination</option><option value="source">Garder le prix des exemplaires déplacés</option></select></label>}
    <label>Quantité<input required type="number" min="1" max="1000000" value={form.quantity} onChange={e=>setForm({...form,quantity:Number(e.target.value)})}/></label>
    <label>Langue physique de la carte<select value={form.lang} onChange={e=>setForm({...form,lang:e.target.value})}>{Array.from(new Set([line.lang,"fr","en","de","es","it","pt","ja","ko","ru","zhs","zht","he","la","grc","ar","sa","ph"])).map(lang=><option key={lang} value={lang}>{({fr:"Français",en:"Anglais",de:"Allemand",es:"Espagnol",it:"Italien",ja:"Japonais"} as Record<string,string>)[lang]||lang.toUpperCase()}</option>)}</select></label>
    <label>Finition<select value={form.finish} onChange={e=>setForm({...form,finish:e.target.value})}><option value="normal">Normale</option><option value="foil">Foil</option><option value="etched">Etched foil</option></select></label>
    <label>État<select value={form.condition} onChange={e=>setForm({...form,condition:e.target.value})}>{Array.from(new Set([line.condition,"mint","near_mint","excellent","good","light_played","played","poor"])).map(condition=><option key={condition} value={condition}>{condition.replaceAll("_"," ")}</option>)}</select></label>
    <label>Prix manuel par carte (€)<input type="number" min="0" max="9999999999.99" step="0.01" value={form.manual_price} onChange={e=>setForm({...form,manual_price:e.target.value})} placeholder="Vide : prix Scryfall"/></label>
    <p>Laisser le prix vide rétablit l’estimation Scryfall. Les informations d’import d’origine sont conservées.</p>
    <label className="editor-check"><input type="checkbox" checked={form.misprint} onChange={e=>setForm({...form,misprint:e.target.checked})}/>Erreur d’impression (misprint)</label>
    <label className="editor-check"><input type="checkbox" checked={form.altered} onChange={e=>setForm({...form,altered:e.target.checked})}/>Carte altérée</label>
  </fieldset>{error&&<p role="alert" className="inline-notice error">{error}</p>}<DialogFooter><button type="button" className="dialog-secondary" disabled={busy} onClick={onClose}><X /> Annuler</button><button className="primary" disabled={busy}><Check /> {busy?"Enregistrement…":"Enregistrer"}</button></DialogFooter></form></DialogContent></Dialog>;
}
