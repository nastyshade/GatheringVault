"use client";
import {useState} from 'react';

function ManaSymbol({symbol,label}:{symbol:string;label:string}) {
  const [failed,setFailed]=useState(false);
  return failed ? <>{label}</> : <img className="mana-symbol" src={`/mana/${symbol}.svg`} alt={label} title={label} onError={()=>setFailed(true)}/>;
}

export function ManaText({text}:{text:string}) {
  return <>{text.split(/(\{[^{}]+\})/g).map((part,index)=>{
    if (!/^\{[^{}]+\}$/.test(part)) return part;
    const symbol=part.slice(1,-1).toUpperCase().replaceAll('/','');
    if(!/^[A-Z0-9]+$/.test(symbol)) return part;
    return <ManaSymbol key={`${index}-${symbol}`} symbol={symbol} label={part}/>;
  })}</>;
}
