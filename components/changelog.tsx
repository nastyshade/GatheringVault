"use client";
import {Dialog,DialogContent,DialogHeader,DialogTitle,DialogDescription} from "@/components/ui/dialog";
import {APP_VERSION,RELEASE_CYCLE,releases} from "@/lib/releases";

export function Changelog({open,onOpenChange}:{open:boolean;onOpenChange:(open:boolean)=>void}){
  return <Dialog open={open} onOpenChange={onOpenChange}><DialogContent className="vault-dialog changelog-dialog"><DialogHeader><DialogTitle>GatheringVault · {APP_VERSION}</DialogTitle><DialogDescription>Cycle {RELEASE_CYCLE} · Journal des mises à jour</DialogDescription></DialogHeader><div className="changelog-content"><p className="changelog-note">X : mise à jour majeure · Y : ajout de fonctionnalités · Z : correctif.<br/>L’historique antérieur à 0.9.0 a été reconstitué depuis les étapes du projet. Les versions sont attribuées rétrospectivement, sans dates de publication certifiées.</p>{releases.map(release=><article key={release.version}><div className="release-heading"><b>{release.version}</b><span>{release.version===APP_VERSION?"Version actuelle":release.retrospective?"Historique reconstitué":"Livraison"}</span></div><h3>{release.title}</h3><ul>{release.changes.map(change=><li key={change}>{change}</li>)}</ul></article>)}</div></DialogContent></Dialog>;
}
