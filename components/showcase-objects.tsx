"use client";
import {useEffect,useRef,useState,type CSSProperties} from "react";

/** A small real inventory preview, loaded when its binder approaches the viewport. */
export function BinderInterior({spaceId,total,language='original'}:{spaceId:string;total:number;language?:'original'|'fr'|'en'}){
 const root=useRef<HTMLSpanElement>(null);
 const [images,setImages]=useState<string[]>([]);
 useEffect(()=>{
  setImages([]);
  if(!total)return;
  const abort=new AbortController();
  let started=false;
  const load=()=>{
   if(started)return;started=true;
   const params=new URLSearchParams({limit:"6"});
   if(spaceId!=="all")params.set("space_id",spaceId);
   if(language!=='original')params.set('display_lang',language);
   void fetch("/api/inventory?"+params,{signal:abort.signal})
    .then(async r=>r.ok?await r.json() as {image_uri:string|null}[]:[])
    .then(rows=>{if(!abort.signal.aborted)setImages(rows.map(row=>row.image_uri).filter((url):url is string=>Boolean(url)))})
    .catch(()=>{});
  };
  const node=root.current;
  const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){load();observer.disconnect()}},{rootMargin:"120px"});
  if(node)observer.observe(node);
  return()=>{abort.abort();observer.disconnect()};
 },[spaceId,total,language]);
 return <span ref={root} className="binder-interior" aria-hidden="true">{Array.from({length:6},(_,i)=><span className="binder-sleeve" key={i}>{images[i]&&<img src={images[i]} alt="" loading="lazy" draggable={false}/>}</span>)}</span>;
}

/** All lid surfaces share one physical rear hinge; the body never moves. */
export function DeckboxObject({cover,mascot,total,colors=[]}:{cover:string|null;mascot:string;total:number;colors?:string[]}){
 const palette=colors.filter((color)=>/^#[0-9a-f]{6}$/i.test(color));
 const first=palette[0], last=palette.at(-1);
 const surface=first ? {
  '--box-color-start':first,
  '--box-color-end':last,
  '--box-palette':palette.length>1?`linear-gradient(to right, ${palette.map((color,index)=>
    `${color} ${12 + 76 * index / (palette.length - 1)}%`).join(', ')})`:'none',
 } as CSSProperties : undefined;
 return <span className="deckbox-stage" aria-hidden="true"><span className="deckbox-object articulated-box" data-custom-colors={surface ? '' : undefined} style={surface}>
  <span className="box-back"/>
  <span className="box-side box-left"/><span className="box-side box-right"/>
  <span className="box-floor"/>
  {Array.from({length:Math.min(8,Math.max(0,total))},(_,i)=><span className="box-card" key={i} style={{transform:`translateZ(${-32+i*8}px)`}}><img src={mascot} alt="" draggable={false}/></span>)}
  <span className="box-front">{cover?<img className="box-cover-art" src={cover} alt="" draggable={false}/>:<img className="box-cover-mascot" src={mascot} alt="" draggable={false}/>}</span>
  <span className="box-hinge"><span className="box-lid-top"/><span className="box-lid-flap"><span>GATHERINGVAULT</span></span></span>
 </span></span>;
}
