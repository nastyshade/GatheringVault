"use client";
import {LibrarySharing} from "@/components/library-sharing";
import {CurrentDate,MaintenanceAlerts,ScryfallSchedule} from "@/components/dashboard-status";
import {useEffect,useState} from "react";
import {SearchSyntax} from "@/components/search-syntax";
import {SearchView} from "@/components/search-view";
import {CatalogSearch} from "@/components/catalog-search";
import {ScannerView} from "@/components/scanner-view";
import {PriceHistory} from "@/components/price-history";
import {StatisticsView} from "@/components/dashboard-insights";
import {TagsView} from "@/components/tags-view";
import {WishlistView} from "@/components/wishlist-view";
import {LocationView} from "@/components/location-view";
import {SetBrowser} from "@/components/set-browser";
import {AdministrationView,DecksView,InventoryView,ProfileButton,ProfileView,TransferView} from "@/components/live-views";
import {useVault} from "@/components/vault-data";
import {readVaultLocation,vaultPath,type VaultLocation,type VaultView} from "@/lib/vault-routes";
import {Archive,BarChart3,BookOpen,Camera,FolderOpen,Layers3,Locate,Menu,Share2,ShieldCheck,Coins,X,LibraryBig,Heart,Tags,ChartPie} from "lucide-react";

function browserLocation():VaultLocation{return typeof window==="undefined"?{view:"dashboard"}:readVaultLocation(window.location.pathname,window.location.search)}

export default function Home(){
 const[location,setLocation]=useState<VaultLocation>({view:"dashboard"}),[nav,setNav]=useState(false);const{spaces,activeTheme}=useVault();
 useEffect(()=>{const sync=()=>{const next=browserLocation();if(window.location.pathname==="/"&&window.location.search&&next.deckId)window.history.replaceState({view:"decks",id:next.deckId},"",vaultPath("decks",next.deckId));setLocation(next)};sync();window.addEventListener("popstate",sync);return()=>window.removeEventListener("popstate",sync)},[]);
 useEffect(()=>{if("serviceWorker"in navigator)navigator.serviceWorker.register("/sw.js").catch(()=>0)},[]);
 function navigate(view:VaultView,id?:string,replace=false){const path=vaultPath(view,id);if(window.location.pathname!==path||window.location.search)window.history[replace?"replaceState":"pushState"]({view,id},"",path);setLocation(view==="collection"?{view,collectionId:id}:view==="decks"?{view,deckId:id}:view==="sets"?{view,setCode:id}:{view});setNav(false);window.scrollTo({top:0,behavior:"auto"})}
 useEffect(()=>{const scan=()=>navigate("scanner");window.addEventListener("gv-open-scanner",scan);return()=>window.removeEventListener("gv-open-scanner",scan)},[]);
 const links=[["dashboard",BarChart3,"Tableau de bord"],["statistics",ChartPie,"Statistiques"],["collection",FolderOpen,"Collection"],["decks",BookOpen,"Decks"],["sets",LibraryBig,"Sets"],["wishlist",Heart,"Liste de souhaits"],["locations",Locate,"Emplacement"],["tags",Tags,"Tags"],["sharing",Share2,"Partage"],["transfer",Archive,"Imports & exports"]]as const;
 const labels:Record<VaultView,string>={syntax:"Syntaxe de recherche",search:"Recherche",dashboard:"Vue d’ensemble",statistics:"Statistiques",collection:"Ma collection",wishlist:"Liste de souhaits",scanner:"Scanner continu",decks:"Mes decks",tags:"Tags",sets:"Sets",locations:"Emplacement",transfer:"Imports & exports",profile:"Paramètres",sharing:"Partage",admin:"Administration"};const view=location.view;
 return <main><aside className={"sidebar "+(nav?"open":"")}><button className="close" onClick={()=>setNav(false)}><X/></button><div className="brand"><img src={activeTheme.mascot} alt=""/><div><b>Gathering<span>Vault</span></b><small>COLLECTION PERSONNELLE</small></div></div><nav>{links.map(([key,Icon,title])=><button className={view===key?"active":""} onClick={()=>navigate(key)} key={key}><Icon/>{title}</button>)}</nav><div className="side-bottom"><ProfileButton openProfile={()=>navigate("profile")} openAdmin={()=>navigate("admin")}/></div></aside>{nav&&<div className="scrim" onClick={()=>setNav(false)}/>}<section className="workspace"><header><button className="menu" onClick={()=>setNav(true)}><Menu/></button><div><small><CurrentDate/></small><h1>{labels[view]}</h1></div><CatalogSearch/><button className="primary" onClick={()=>navigate("scanner")}><Camera/>Scanner</button></header>{view==="syntax"&&<SearchSyntax/>}{view==="search"&&<SearchView/>}{view==="dashboard"&&<Dashboard scan={()=>navigate("scanner")} collections={()=>navigate("collection")}/>} {view==="collection"&&<InventoryView key={location.collectionId||"collections"} initialCollectionId={location.collectionId} onNavigate={id=>navigate("collection",id)}/>} {view==="scanner"&&<ScannerView/>} {view==="statistics"&&<StatisticsView/>} {view==="sets"&&<SetBrowser initialSetCode={location.setCode} onNavigate={code=>navigate("sets",code)}/>} {view==="decks"&&<DecksView key={location.deckId||"decks"} initialDeckId={location.deckId} onNavigate={id=>navigate("decks",id)}/>} {view==="locations"&&<LocationView/>} {view==="wishlist"&&<WishlistView/>} {view==="tags"&&<TagsView/>} {view==="transfer"&&<TransferView/>} {view==="profile"&&<ProfileView/>}{view==="sharing"&&<LibrarySharing/>}{view==="admin"&&<AdministrationView/>}</section></main>
}
function Dashboard({ scan, collections }: { scan: () => void; collections: () => void }) {
 const { stats, spaces, username, loading, activeTheme, profile } = useVault();
 const [hideValue, setHideValue] = useState(false);
 useEffect(() => setHideValue(localStorage.getItem("gv-dashboard-hide-values") === "true"), []);
 const count = new Intl.NumberFormat("fr-FR");
 const euro = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });
 const total = stats?.total_cards ?? 0;
 const distinct = stats?.distinct_printings ?? 0;
 const value = spaces.reduce((sum, space) => sum + Math.round(space.total_value * 100), 0) / 100;
 const metrics = [
   { Icon: Layers3, label: "Exemplaires", value: count.format(total) },
   { Icon: FolderOpen, label: "Cartes uniques", value: count.format(distinct) },
   { Icon: ShieldCheck, label: "Collections", value: count.format(stats?.spaces ?? 0) },
   ...(!hideValue ? [{ Icon: Coins, label: "Valeur estimée", value: euro.format(value) }] : []),
 ];
 return <div className="content">
   <div className="page-head"><div><h2>Tableau de bord</h2><p>Retrouvez les chiffres clés et les ajouts récents de votre bibliothèque.</p></div></div>
   <section className="hero">
     <div>
       <h2>Bienvenue {username}</h2>
       <p>Ton coffre contient <b>{count.format(total)} exemplaires</b>.</p>
       <button className="primary gold" onClick={scan}><Camera />Démarrer une session de scan</button>
     </div>
     <img src={activeTheme.mascot} alt="" />
     <ScryfallSchedule />
   </section>
   {profile.is_admin && <MaintenanceAlerts />}
   <section className="metrics" aria-label="Chiffres de la bibliothèque">
     {metrics.map(({ Icon, label, value: metric }, index) => <article key={label}>
       <i className={`m${index}`}><Icon /></i>
       <p>{label}</p>
       <b>{loading ? "…" : metric}</b>
       {label === "Valeur estimée" && <small>{profile.valuation_method === "scryfall" ? "Prix Scryfall" : "Prix manuels prioritaires"}</small>}
     </article>)}
   </section>
   <div className="bulk-toolbar dashboard-preferences">
     <label><input type="checkbox" checked={hideValue} onChange={(event) => {
       setHideValue(event.target.checked);
       localStorage.setItem("gv-dashboard-hide-values", String(event.target.checked));
     }} /> Masquer les valeurs financières ici</label>
   </div>
   {!hideValue && <PriceHistory title="Évolution de la valeur de la bibliothèque" url="/api/history/value" initialDays={30} />}
   <div className="grid">
     <Panel title="Vos collections" onViewAll={collections}>
       {spaces.slice(0, 5).map((space) => <a className="space-row dashboard-collection-link" href={vaultPath("collection", space.id)} key={space.id}>
         <i style={{ background: space.color }} />
         <div><b>{space.name}</b>{(!hideValue || space.archived) && <small>
           {space.archived && (hideValue ? "Archivée" : "Archivée · ")}
           {!hideValue && euro.format(space.total_value)}
         </small>}</div>
         <strong>{count.format(space.total_cards)} cartes</strong>
       </a>)}
       {!spaces.length && !loading && <p className="empty-live">Aucune collection enregistrée.</p>}
     </Panel>
     <Panel title="Derniers ajouts et déplacements"><RecentAdditions /></Panel>
   </div>
 </div>;
}
type RecentCard = {
 id: string; name: string; set_code: string; collector_number: string;
 quantity: number; space_name: string; space_id: string; image_uri: string | null;
 activity?: 'added' | 'moved';
};

function RecentAdditions() {
 const [lines, setLines] = useState<RecentCard[]>([]);
 const [loading, setLoading] = useState(true);
 const [error, setError] = useState(false);
 useEffect(() => {
   const controller = new AbortController();
   fetch("/api/dashboard/recent-additions", { signal: controller.signal })
     .then((response) => {
       if (!response.ok) throw Error();
       return response.json() as Promise<RecentCard[]>;
     })
     .then((records) => { if (!controller.signal.aborted) setLines(records); })
     .catch(() => { if (!controller.signal.aborted) setError(true); })
     .finally(() => { if (!controller.signal.aborted) setLoading(false); });
   return () => controller.abort();
 }, []);
 if (loading) return <div className="vault-skeleton" role="status" aria-label="Chargement des cartes récentes" />;
 if (error) return <p role="alert" className="empty-live">Impossible de charger les cartes récentes.</p>;
 if (!lines.length) return <p className="empty-live">Aucune activité pour le moment.</p>;
 return <>{lines.map((line) => <a className="card-row dashboard-collection-link" key={line.id} href={vaultPath("collection", line.space_id)}>
   {line.image_uri ? <img className="recent-card-image" src={line.image_uri} alt="" /> : <i className="recent-card-image" />}
   <div><b>{line.name}</b><small>{line.set_code} · {line.collector_number} · {line.activity === 'moved' ? 'Déplacée vers ' : ''}{line.space_name}</small></div>
   <strong>× {line.quantity}</strong>
 </a>)}</>;
}
function Panel({title,sub,children,onViewAll}:{title:string;sub?:string;children:React.ReactNode;onViewAll?:()=>void}){return <section className="panel"><div className="panel-head"><div><h3>{title}</h3>{sub&&<p>{sub}</p>}</div>{onViewAll&&<button onClick={onViewAll}>Voir tout →</button>}</div>{children}</section>}
