"use client";
import {toast} from "./ui/toast";
import {useEffect,useState} from "react";
import {Copy,Share2,UserPlus} from "lucide-react";
import {Dialog,DialogContent,DialogHeader,DialogTitle,DialogDescription,DialogFooter} from "@/components/ui/dialog";
import {Input} from "@/components/ui/input";
import {Checkbox} from "@/components/ui/checkbox";

export async function sharingApi<T>(path:string,method="GET",body?:unknown):Promise<T>{
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), path === 'public/library' ? 45000 : 15000);
  try{
    const response=await fetch("/api/"+path,{method,signal:controller.signal,cache:"no-store",headers:{"content-type":"application/json"},body:body===undefined?undefined:JSON.stringify(body)});
    const value=await response.json().catch(() => null) as (T&{detail?:unknown}) | null;
    if (controller.signal.aborted || response.status === 504) throw new Error('Le serveur met trop de temps à répondre. Réessayez dans un instant.');
    if(!response.ok)throw Error(typeof value?.detail==="string"?value.detail:"La demande a été refusée. Réessayez dans un instant.");
    if (value === null) throw new Error('Le serveur a renvoyé une réponse illisible. Réessayez dans un instant.');
    return value;
  } catch (error) {
    if (controller.signal.aborted) throw new Error('Le serveur met trop de temps à répondre. Réessayez dans un instant.');
    throw error;
  }finally{clearTimeout(timeout)}
}
export function LinkField({link}:{link:string}){
  return <div className="share-link"><label>Lien à transmettre<Input readOnly value={link} onFocus={e=>e.target.select()}/></label><button className="dialog-secondary" onClick={async()=>{try{await navigator.clipboard.writeText(link);toast.add({type:"success",title:"Lien copié."})}catch{toast.add({type:"warning",title:"Sélectionnez le lien pour le copier manuellement."})}}}><Copy/>Copier</button></div>;
}
type Invitation={id:string;created_at:string;expires_at:string;status:"active"|"expired"|"used"|"revoked";max_uses:number;use_count:number};
export function InvitationSettings(){
  const [items,setItems]=useState<Invitation[]>([]),[busy,setBusy]=useState(false),[loading,setLoading]=useState(true),[error,setError]=useState(""),[hours,setHours]=useState(72),[link,setLink]=useState(""),[revoke,setRevoke]=useState<string|null>(null);
  const [maxUses,setMaxUses]=useState('1');
  async function load(){setLoading(true);try{setItems(await sharingApi<Invitation[]>("admin/invitations"))}catch(e){setError(e instanceof Error?e.message:"Chargement impossible.")}finally{setLoading(false)}}
  useEffect(()=>{void load()},[]);
  async function create(){setBusy(true);setError("");try{const data=await sharingApi<{token:string}>("admin/invitations","POST",{hours,max_uses:Number(maxUses)});setLink(location.origin+"/invitation#"+data.token);await load()}catch(e){setError(e instanceof Error?e.message:"Création impossible.")}finally{setBusy(false)}}
  async function remove(){if(!revoke)return;setBusy(true);setError("");try{await sharingApi("admin/invitations/"+revoke,"DELETE");setRevoke(null);setLink("");await load()}catch(e){setError(e instanceof Error?e.message:"Révocation impossible.")}finally{setBusy(false)}}
  return <section className="sharing-settings"><div className="maintenance-heading"><UserPlus/><h3>Invitations</h3></div><p>Choisissez combien de comptes ce lien pourra créer. Copiez le lien dès sa création, lorsqu’il est visible.</p>
    <form className="sharing-actions" onSubmit={(event)=>{event.preventDefault();void create()}}>
      <label>Validité<select disabled={busy} value={hours} onChange={e=>setHours(Number(e.target.value))}><option value={1}>1 heure</option><option value={24}>24 heures</option><option value={72}>3 jours</option><option value={168}>7 jours</option></select></label>
      <label>Nombre d’inscriptions<Input type="number" min={1} max={2147483647} step={1} value={maxUses} onChange={e=>setMaxUses(e.target.value)} required disabled={busy}/></label>
      <button className="primary" disabled={busy}><UserPlus/>{busy?"Patientez…":"Créer une invitation"}</button>
    </form>
    {error&&<p className="inline-notice error" role="alert">{error}</p>}{link&&<LinkField key={link} link={link}/>}
    {loading?<p role="status">Chargement des invitations…</p>:!items.length?<p>Aucune invitation créée.</p>:<ul className="invitation-list">{items.map(item=><li key={item.id}><div><b>{{active:"Disponible",expired:"Expirée",used:"Complète",revoked:"Révoquée"}[item.status]}</b><span>{item.use_count} / {item.max_uses} inscription(s) · expiration le {new Date(item.expires_at).toLocaleString("fr-FR")}</span></div>{item.status==="active"&&<button className="dialog-secondary" disabled={busy} onClick={()=>setRevoke(item.id)}>Révoquer</button>}</li>)}</ul>}
    <Dialog open={!!revoke} onOpenChange={open=>{if(!open&&!busy)setRevoke(null)}}><DialogContent className="vault-dialog inventory-editor"><DialogHeader><DialogTitle>Révoquer cette invitation ?</DialogTitle><DialogDescription>Le lien ne permettra plus de créer de compte.</DialogDescription></DialogHeader><DialogFooter><button className="dialog-secondary" disabled={busy} onClick={()=>setRevoke(null)}>Annuler</button><button className="danger" disabled={busy} onClick={remove}>Révoquer</button></DialogFooter></DialogContent></Dialog>
  </section>;
}
export function CollectionSharing({id,name}:{id:string;name:string}){
  const [open,setOpen]=useState(false),[status,setStatus]=useState<{enabled:boolean;show_prices:boolean}|null>(null),[prices,setPrices]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(""),[link,setLink]=useState("");
  async function show(){setOpen(true);setStatus(null);setError("");try{const data=await sharingApi<{enabled:boolean;show_prices:boolean}>("spaces/"+id+"/share");setStatus(data);setPrices(data.show_prices)}catch(e){setError(e instanceof Error?e.message:"Chargement impossible.")}}
  async function change(enabled:boolean){setBusy(true);setError("");try{
    if(enabled){const data=await sharingApi<{token:string;enabled:boolean;show_prices:boolean}>("spaces/"+id+"/share","POST",{show_prices:prices});setLink(location.origin+"/partage#"+data.token);setStatus(data)}
    else{await sharingApi("spaces/"+id+"/share","DELETE");setStatus({enabled:false,show_prices:false});setLink("");setPrices(false)}
  }catch(e){setError(e instanceof Error?e.message:"Modification impossible.")}finally{setBusy(false)}}
  return <><button onClick={show}><Share2/>Partager</button><Dialog open={open} onOpenChange={value=>{if(!busy)setOpen(value)}}><DialogContent className="vault-dialog inventory-editor"><DialogHeader><DialogTitle>Partager « {name} »</DialogTitle><DialogDescription>Les personnes disposant du lien pourront consulter les cartes et leurs quantités sans se connecter. Elles ne pourront rien modifier. Les notes et informations d’achat restent privées.</DialogDescription></DialogHeader>
    {!status&&!error&&<p role="status">Chargement…</p>}{error&&<p role="alert" className="inline-notice error">{error}</p>}
    {status&&<><p>Partage {status.enabled?"activé":"désactivé"}.</p><label className="share-check"><Checkbox checked={prices} onCheckedChange={value=>setPrices(value===true)} disabled={busy}/>Afficher aussi les estimations de prix</label><p className="share-help">{status.enabled?"Générer un nouveau lien applique ce choix et désactive le lien précédent.":"Les prix sont masqués par défaut."}</p>{link&&<LinkField key={link} link={link}/>}<DialogFooter>{status.enabled&&<button className="danger" disabled={busy} onClick={()=>change(false)}>Désactiver le partage</button>}<button className="primary" disabled={busy} onClick={()=>change(true)}>{busy?"Patientez…":status.enabled?"Générer un nouveau lien":"Activer et créer le lien"}</button></DialogFooter></>}
  </DialogContent></Dialog></>;
}
