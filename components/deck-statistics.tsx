"use client";
import {useState} from 'react';
import {deckStatistics,CARD_TYPES,COLOR_LABELS,COLOR_STYLE,TYPE_STYLE,type StatCard} from '@/lib/deck-statistics';

const EXTRA_TYPES:Record<string,string>={other:'Autres',unknown:'Non renseignés'};

export function DeckStatistics({cards,loading}:{cards:StatCard[];loading:boolean}){
  const [breakdown,setBreakdown]=useState<'color'|'type'>('color');
  if(loading)return <p role="status">Chargement des statistiques…</p>;
  const stats=deckStatistics(cards);
  if(!stats.total)return <p className="deck-stat-empty">Ajoutez des cartes pour afficher les statistiques du deck.</p>;
  const peak=Math.max(1,...stats.mana.map(([,count])=>count));
  const colorRows=Object.entries(stats.colors).filter(([,count])=>count>0).sort((a,b)=>b[1]-a[1]);
  const typeRows=[...CARD_TYPES.map(([key,label])=>[key,label,stats.types[key]] as const),['other','Autres',stats.otherTypes] as const,['unknown','Non renseignés',stats.unknownTypes] as const].filter(([, ,count])=>count>0).sort((a,b)=>b[2]-a[2]);
  const stackTotals=breakdown==='color'?Object.fromEntries(colorRows):Object.fromEntries(typeRows.map(([key,,count])=>[key,count]));
  const stackLabels=breakdown==='color'?COLOR_LABELS:{...Object.fromEntries(CARD_TYPES),...EXTRA_TYPES};
  const stackColors=breakdown==='color'?COLOR_STYLE:TYPE_STYLE;
  const stacks=breakdown==='color'?stats.colorStacks:stats.typeStacks;
  const stackKeys=Object.keys(stackTotals);
  return <details className="deck-statistics">
    <summary><span><strong>Le deck en chiffres</strong><small>{stats.total} exemplaires · {stats.lands} terrains</small></span><i aria-hidden="true"/></summary>
    <div className="deck-stat-panels">
      <article className="mana-panel"><div className="mana-panel-head"><div><h4>Courbe de mana</h4><p>Hors terrains, pondérée par les quantités.</p></div><div className="mana-mode" role="group" aria-label="Ventilation de la courbe de mana"><button className={breakdown==='color'?'active':''} aria-pressed={breakdown==='color'} onClick={()=>setBreakdown('color')}>Couleur</button><button className={breakdown==='type'?'active':''} aria-pressed={breakdown==='type'} onClick={()=>setBreakdown('type')}>Type</button></div></div>
        <div className="mana-legend">{stackKeys.map(key=><span key={key}><i style={{background:stackColors[key]}}/>{stackLabels[key]} <b>{stackTotals[key]}</b></span>)}</div>
        <dl className="mana-histogram stacked">{stats.mana.map(([value,total])=><div key={value}><dd><b>{total||''}</b><span className="mana-stack" style={{height:`${total/peak*150}px`}}>{stackKeys.map(key=>{const count=stacks[value]?.[key]||0;return count?<i key={key} title={`${stackLabels[key]} : ${count}`} style={{height:`${count/total*100}%`,background:stackColors[key]}}/>:null})}</span></dd><dt>{value}</dt></div>)}</dl>
        <footer><span>Moyenne <b>{stats.average==null?'—':stats.average.toLocaleString('fr-FR',{maximumFractionDigits:2})}</b></span><span>Total hors terrains <b>{stats.total-stats.lands-stats.unknownMana}</b></span></footer>
        {stats.unknownMana>0&&<p>{stats.unknownMana} exemplaire(s) exclus : valeur de mana non renseignée.</p>}
      </article>
      <article><h4>Couleurs des cartes</h4><p>Triées par quantité décroissante.</p><dl className="deck-distribution">{colorRows.map(([key,count])=><div key={key}><dt><i className="color-dot" style={{backgroundColor:COLOR_STYLE[key]}}/>{COLOR_LABELS[key]}</dt><dd><span aria-hidden="true" style={{width:`${count/stats.total*100}%`}}/><b>{count} <small>({Math.round(count/stats.total*100)} %)</small></b></dd></div>)}</dl></article>
      <article><h4>Types de cartes</h4><p>Triés par quantité décroissante.</p><dl className="deck-distribution">{typeRows.map(([key,label,count])=><div key={key}><dt>{label}</dt><dd><span aria-hidden="true" style={{width:`${count/stats.total*100}%`}}/><b>{count}</b></dd></div>)}</dl></article>
    </div>
    {(stats.colors.unknown>0||stats.unknownTypes>0)&&<p className="deck-stat-warning">Certaines informations manquent. Une actualisation Scryfall peut les compléter.</p>}
  </details>;
}
