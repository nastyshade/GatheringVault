"use client";
import {useEffect,useState,type FormEvent} from "react";
import {sharingApi} from "./sharing-controls";
import {Input} from "@/components/ui/input";

function useLinkToken(){
  const [token,setToken]=useState<string|null>(null);
  useEffect(()=>{const read=()=>setToken(location.hash.slice(1));read();window.addEventListener("hashchange",read);return()=>window.removeEventListener("hashchange",read)},[]);
  return token;
}
export function InvitationPage(){
  const token=useLinkToken(),[username,setUsername]=useState(""),[password,setPassword]=useState(""),[confirm,setConfirm]=useState(""),[busy,setBusy]=useState(false),[error,setError]=useState(""),[done,setDone]=useState(false);
  async function submit(event:FormEvent){event.preventDefault();if(password!==confirm){setError("Les mots de passe ne correspondent pas.");return}setBusy(true);setError("");try{await sharingApi("auth/register","POST",{token,username,password});setDone(true);setPassword("");setConfirm("");history.replaceState(null,"","/invitation")}catch(e){setError(e instanceof Error?e.message:"Inscription impossible.")}finally{setBusy(false)}}
  return <main className="public-shell"><a href="/" className="public-brand">GatheringVault</a><section className="public-signup"><h1>{done?"Votre coffre est prêt":"Créer votre compte"}</h1>{done?<><p>Votre compte a été créé. Vos collections et decks sont privés et séparés de ceux des autres membres.</p><a className="primary" href="/">Se connecter</a></>:token===null?<p>Chargement…</p>:!token?<p role="alert">Le lien d’invitation est incomplet. Demandez un nouveau lien à l’administrateur.</p>:<><p>Vous avez été invité à rejoindre GatheringVault.</p><form onSubmit={submit}><label>Identifiant<Input required autoComplete="username" minLength={3} maxLength={40} pattern="[a-zA-Z0-9_.\-]+" value={username} onChange={e=>setUsername(e.target.value)}/><small>3 à 40 caractères : lettres, chiffres, point, tiret ou souligné.</small></label><label>Mot de passe<Input required type="password" autoComplete="new-password" minLength={12} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)}/><small>12 caractères minimum.</small></label><label>Confirmer le mot de passe<Input required type="password" autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)}/></label>{error&&<p role="alert" className="inline-notice error">{error}</p>}<button className="primary" disabled={busy}>{busy?"Création du compte…":"Créer mon compte"}</button></form></>}</section></main>;
}
export {PublicLibrary as PublicCollectionPage} from './library-public';
