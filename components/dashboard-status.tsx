"use client";
import {useEffect,useState} from "react";
export function CurrentDate(){
  const [today,setToday]=useState("");
  useEffect(()=>{const update=()=>setToday(new Date().toLocaleDateString("fr-FR",{weekday:"long",day:"numeric",month:"long",year:"numeric"}));update();const timer=setInterval(update,30000);document.addEventListener("visibilitychange",update);return()=>{clearInterval(timer);document.removeEventListener("visibilitychange",update)}},[]);
  return <>{today}</>;
}
type Schedule={last_success?:string|null;next_run?:string|null;status?:string;queued?:boolean;unavailable?:boolean};
export function scheduleDate(value?:string|null){if(!value)return "Non disponible";const date=new Date(value);return Number.isNaN(date.getTime())?"Non disponible":date.toLocaleString("fr-FR",{dateStyle:"short",timeStyle:"short"})}
export function ScryfallSchedule(){
  const [state,setState]=useState<Schedule|null>(null),[error,setError]=useState(false);
  useEffect(()=>{let active=true;const controller=new AbortController();async function poll(){try{const response=await fetch("/api/settings/scryfall-status",{signal:controller.signal});if(!response.ok)throw Error();const data=await response.json() as Schedule;if(active){setState(data);setError(false)}}catch{if(active)setError(true)}}void poll();const timer=setInterval(poll,60000);return()=>{active=false;clearInterval(timer);controller.abort()}},[]);
  return <footer className="hero-schedule">{error?"Suivi Scryfall momentanément indisponible.":!state?"Chargement du suivi Scryfall…":<><span>Scryfall · Dernière actualisation réussie : {scheduleDate(state.last_success)}</span><span>{state.unavailable?"Planification à confirmer · service sans signal récent":state.status==="running"?"Actualisation en cours":state.queued?"Actualisation en attente":`Prochaine actualisation : ${scheduleDate(state.next_run)}`}</span></>}</footer>;
}

export function MaintenanceAlerts() {
  const [alerts, setAlerts] = useState<string[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/settings/maintenance', { signal: controller.signal })
      .then((response) => response.ok ? response.json() as Promise<{ backup: Schedule; scryfall: Schedule }> : null)
      .then((state) => {
        if (controller.signal.aborted || !state) return;
        const warnings = [];
        if (state.scryfall?.status === 'error') warnings.push('La dernière actualisation Scryfall a échoué.');
        if (state.backup?.status === 'error') warnings.push('La dernière sauvegarde a échoué.');
        const backupDate = Date.parse(state.backup?.last_success ?? '');
        if (state.backup?.unavailable || !Number.isFinite(backupDate) || Date.now() - backupDate > 48 * 60 * 60 * 1000) {
          warnings.push('Aucune sauvegarde récente n’a pu être confirmée.');
        }
        setAlerts(warnings);
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  return alerts.length ? <aside className="inline-notice error" aria-label="Alertes de maintenance">
    <div>{alerts.map((alert) => <p key={alert}>{alert}</p>)}
      <a href="/administration">Ouvrir l’administration</a>
    </div>
  </aside> : null;
}
