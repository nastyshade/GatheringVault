"use client";
import {useState} from 'react';
import {Download,LoaderCircle} from 'lucide-react';
export function ScopedExport({kind,id}:{kind:'collections'|'decks';id:string}){
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  async function download(){setBusy(true);setError('');try{
    const response=await fetch(`/api/export/${kind}/${id}.csv`);
    if(!response.ok)throw Error(response.status===401?'Votre session a expiré. Reconnectez-vous.':'Export impossible. Réessayez dans quelques instants.');
    const disposition=response.headers.get('content-disposition')||'';
    const encoded=disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
    const filename=encoded?decodeURIComponent(encoded):'gatheringvault-export.csv';
    const url=URL.createObjectURL(await response.blob()),link=document.createElement('a');link.href=url;link.download=filename;document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),10000);
  }catch(e){setError(e instanceof Error?e.message:'Export impossible.')}finally{setBusy(false)}}
  return <div className="scoped-export"><button className="dialog-secondary" disabled={busy} onClick={download} title="Exporter toutes les cartes, sans tenir compte des filtres">{busy?<LoaderCircle className="spin"/>:<Download/>}{busy?'Export…':'Exporter CSV'}</button>{error&&<p role="alert">{error}</p>}</div>;
}
