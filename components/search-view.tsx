'use client';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Search, SlidersHorizontal, Plus, ChevronLeft, ChevronRight, LoaderCircle, X } from 'lucide-react';
import { useVault } from './vault-data';
import { toast } from './ui/toast';
import { CardSort } from './card-sort';
import type { CardSortKey } from '@/lib/card-sort';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from './ui/dialog';
import { MarketCardDialog } from './market-card-dialog';

type Card = {
  id: string; name: string; english_name: string; set_code: string; collector_number: string; lang: string;
  image_uri: string | null; price_eur: string | null; price_eur_foil: string | null;
  owned_quantity: number; deck_quantity?: number; exact_quantity?: number; finishes?: string[];
  locations?: { type: 'collection' | 'deck'; id: string; name: string; quantity: number }[];
};
type Results = { cards: Card[]; page: number; has_more: boolean; total: number; total_pages: number; warnings: string[] };
const money = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });
function operationId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = [...bytes].map(value => value.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
}
function navigate(query: string, mode: string, page = 1, sort: CardSortKey = "default", direction: "asc" | "desc" = "asc") {
  const params = new URLSearchParams({ q: query, mode, page: String(page), sort_by:sort, sort_direction:direction });
  window.history.pushState({}, '', '/recherche?' + params);
  window.dispatchEvent(new PopStateEvent('popstate'));
}

export function SearchView() {
  const { profile, spaces, refresh } = useVault();
  const [query, setQuery] = useState('');
  const [mode, setMode] = useState('vault');
  const [request, setRequest] = useState({ query: '', mode: 'vault', page: 1, sort:'default' as CardSortKey, direction:'asc' as 'asc' | 'desc' });
  const [recent, setRecent] = useState<{ query: string; scope: string }[]>([]);
  const [saved, setSaved] = useState<{ query: string; scope: string }[]>([]);
  const storageKey = `gv-search:${profile.username}`;
  useEffect(() => {
    const load = (suffix: string) => {
      try {
        const entries: unknown = JSON.parse(localStorage.getItem(storageKey + suffix) ?? '[]');
        return Array.isArray(entries) ? entries.filter(item => typeof item?.query === 'string' && ['vault','collections','decks','scryfall'].includes(item.scope)).slice(0,12) : [];
      } catch { return []; }
    };
    setRecent(load(':recent'));
    setSaved(load(':saved'));
  }, [storageKey]);
  const [results, setResults] = useState<Results | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [advanced, setAdvanced] = useState(false);
  const [selected, setSelected] = useState<Card | null>(null);
  const [pageInput, setPageInput] = useState('1');
  const [addCard, setAddCard] = useState<Card | null>(null);
  const [target, setTarget] = useState('collection');
  const [wishLoading, setWishLoading] = useState(false);
  const [wishError, setWishError] = useState('');
  const [collection, setCollection] = useState('');
  const [finish, setFinish] = useState('normal');
  const [quantity, setQuantity] = useState(1);
  const [adding, setAdding] = useState<string | null>(null);
  const operations = useRef(new Map<string, string>());
  const [fields, setFields] = useState({ name: '', text: '', type: '', color: '', set: '', rarity: '', mana: '', language: '', format: '' });
  useEffect(() => {
    const sync = () => {
      const params = new URLSearchParams(window.location.search);
      const q = params.get('q') ?? '';
      const mode = params.get('mode') === 'scryfall' ? 'scryfall' : 'vault';
      const page = Math.max(1, Math.min(10000, Number(params.get('page')) || 1));
      const rawSort = params.get('sort_by') ?? 'default';
      const supported = mode === 'scryfall' ? ['default','collector','mana','color','rarity','price'] : ['default','collector','mana','color','type','rarity','quantity','price'];
      const sort = (supported.includes(rawSort) ? rawSort : 'default') as CardSortKey;
      const direction = params.get('sort_direction') === 'desc' ? 'desc' : 'asc';
      setQuery(q); setMode(mode); setRequest({ query: q, mode, page, sort, direction });
      setPageInput(String(page));
    };
    sync();
    window.addEventListener('popstate', sync);
    return () => window.removeEventListener('popstate', sync);
  }, []);
  useEffect(() => {
    if (!request.query.trim()) { setResults(null); return; }
    const controller = new AbortController();
    setLoading(true); setError(''); setResults(null);
    const params = new URLSearchParams({ q: request.query, mode: request.mode, page: String(request.page), sort_by:request.sort, sort_direction:request.direction });
    if (profile.card_language !== 'original') params.set('display_lang', profile.card_language);
    fetch('/api/search/cards?' + params, { signal: controller.signal })
      .then(async response => {
        const payload = await response.json() as Results & { detail?: unknown };
        if (!response.ok) throw Error(typeof payload.detail === 'string' ? payload.detail : 'Recherche indisponible.');
        return payload as Results;
      })
      .then(payload => { if (!controller.signal.aborted) setResults(payload); })
      .catch(reason => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Recherche indisponible.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [request, profile.card_language]);
  useEffect(() => {
    if (!addCard || target !== 'wishlist') return;
    const controller = new AbortController();
    setWishLoading(true); setWishError('');
    fetch('/api/wishlist', { signal:controller.signal }).then(async response => {
      if (!response.ok) throw Error('Impossible de lire la liste de souhaits.');
      const wishes = await response.json() as { id:string;quantity:number }[];
      if (!controller.signal.aborted) setQuantity(wishes.find(item => item.id === addCard.id)?.quantity ?? 1);
    }).catch(reason => { if (!controller.signal.aborted) setWishError(reason.message); })
      .finally(() => { if (!controller.signal.aborted) setWishLoading(false); });
    return () => controller.abort();
  }, [addCard, target]);
  function openAdd(card: Card) {
    setAddCard(card); setTarget('collection'); setQuantity(1);
    setFinish(card.finishes?.includes('nonfoil') ? 'normal' : card.finishes?.includes('foil') ? 'foil' : 'etched');
    setWishError('');
  }
  const collections = [...spaces].sort((a,b) => a.name.localeCompare(b.name, 'fr'));
  const spaceId = collection || collections[0]?.id || '';
  function remember(kind: ':recent' | ':saved', value = query.trim(), source = mode) {
    if (!value) return;
    const entries = kind === ':recent' ? recent : saved;
    const next = [{ query:value, scope:source }, ...entries.filter(item => item.query !== value || item.scope !== source)].slice(0,12);
    if (kind === ':recent') setRecent(next); else setSaved(next);
    try { localStorage.setItem(storageKey + kind, JSON.stringify(next)); } catch {}
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    if (query.trim()) { remember(':recent'); navigate(query.trim(), mode); }
  }
  function advancedSearch(event: FormEvent) {
    event.preventDefault();
    const quote = (value: string) => '"' + value.replaceAll('"', '').trim() + '"';
    const terms = [
      fields.name ? quote(fields.name) : '', fields.text ? 'o:' + quote(fields.text) : '',
      fields.type ? 't:' + quote(fields.type) : '', fields.color ? 'c:' + fields.color : '',
      fields.set ? 'e:' + quote(fields.set) : '', fields.rarity ? 'r:' + fields.rarity : '',
      fields.mana ? 'mv=' + fields.mana : '', fields.language ? 'lang:' + fields.language : '',
      mode === 'scryfall' && fields.format ? 'f:' + fields.format : '',
    ].filter(Boolean).join(' ');
    if (terms) { remember(':recent',terms); setAdvanced(false); navigate(terms, mode); }
  }
  async function add(card: Card) {
    if (target === 'collection' && !spaceId) { toast.add({ type:'warning', title:'Créez d’abord une collection.' }); return; }
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 1000) { toast.add({ type:'warning', title:'Choisissez une quantité entre 1 et 1 000.' }); return; }
    const key = JSON.stringify([target, card.id, spaceId, finish, quantity]);
    const id = operations.current.get(key) ?? operationId();
    operations.current.set(key, id);
    setAdding(card.id);
    try {
      const response = await fetch(target === 'wishlist' ? '/api/wishlist/' + card.id : '/api/inventory/add', {
        method:target === 'wishlist' ? 'PUT' : 'POST', headers:{ 'content-type':'application/json' },
        body:JSON.stringify(target === 'wishlist' ? {quantity} : { operation_id:id, printing_id:card.id, space_id:spaceId, lang:card.lang, finish, quantity }) });
      const payload = await response.json().catch(() => ({})) as { detail?: unknown };
      if (!response.ok) throw Error(typeof payload.detail === 'string' ? payload.detail : 'Impossible d’ajouter cette carte.');
      operations.current.delete(key);
      setAddCard(null);
      toast.add({ type:'success', title:target === 'wishlist' ? 'Souhait enregistré.' : `${quantity} exemplaire(s) ajouté(s) à la collection.` });
      void refresh().catch(() => {});
    } catch (reason) { toast.add({ type:'error', title:reason instanceof Error ? reason.message : 'Ajout impossible.' }); }
    finally { setAdding(null); }
  }
  return <div className="content search-page">
    <div className="page-head"><div><span>EXPLORER LES CARTES</span><h2>Recherche</h2><p>Retrouvez vos cartes ou explorez le catalogue Scryfall.</p></div></div>
    <form className="search-page-form collection-tool-panel" onSubmit={submit}>
      <label>Rechercher dans<select value={mode} onChange={e => setMode(e.target.value)}><option value="vault">Collection</option><option value="scryfall">Scryfall</option></select></label>
      <div className="search-query"><label htmlFor="search-query">Nom ou <a href="/recherche/syntaxe">syntaxe Scryfall</a></label><input id="search-query" value={query} onChange={e => setQuery(e.target.value)} maxLength={500} placeholder='Foudre ou t:creature c:r mv<=3' required /></div>
      <button className="primary" type="submit"><Search size={18} />Rechercher</button>
      <button className="dialog-secondary" type="button" aria-expanded={advanced} onClick={() => setAdvanced(!advanced)}><SlidersHorizontal size={18} />Recherche avancée</button>
    </form>
    <div className="search-history">
      {query.trim() && <button className="dialog-secondary" onClick={() => remember(':saved')}><Plus size={16} />Enregistrer la recherche</button>}
      {[['Recherches enregistrées',saved],['Recherches récentes',recent]].map(([title,entries]) => (entries as typeof recent).length > 0 && <details key={title as string}><summary>{title as string}</summary>{(entries as typeof recent).map(item => <button className="dialog-secondary" key={item.scope+item.query} onClick={() => navigate(item.query,item.scope === 'scryfall' ? 'scryfall' : 'vault')}><Search size={16} />{item.query} · {item.scope === 'scryfall' ? 'Scryfall' : 'Collection'}</button>)}</details>)}
    </div>
    {advanced && <form className="collection-tool-panel search-advanced" onSubmit={advancedSearch}>
      <h3>Construire une recherche</h3>
      {([
        ['name','Nom de la carte'],['text','Texte de règles'],['type','Type ou sous-type (français ou anglais)'],['set','Code d’extension'],
      ] as const).map(([key,label]) => <label key={key}>{label}<input value={fields[key]} onChange={e => setFields({ ...fields, [key]:e.target.value })} /></label>)}
      <fieldset className="search-colors"><legend>Couleurs requises</legend>{[['w','Blanc'],['u','Bleu'],['b','Noir'],['r','Rouge'],['g','Vert'],['c','Incolore']].map(([value,label]) => <label key={value}><input type="checkbox" checked={fields.color.includes(value)} onChange={event => {
        const color = value === 'c' ? (event.target.checked ? 'c' : '') : (event.target.checked ? fields.color.replace('c','') + value : fields.color.replace(value,''));
        setFields({ ...fields,color });
      }} />{label}</label>)}</fieldset>
      <label>Rareté<select value={fields.rarity} onChange={e => setFields({ ...fields,rarity:e.target.value })}><option value="">Toutes</option>{[['common','Commune'],['uncommon','Peu commune'],['rare','Rare'],['mythic','Mythique']].map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>Valeur de mana<input type="number" min={0} step="0.5" value={fields.mana} onChange={e => setFields({ ...fields,mana:e.target.value })} /></label>
      <label>Langue<select value={fields.language} onChange={e => setFields({ ...fields,language:e.target.value })}><option value="">Toutes</option><option value="fr">Français</option><option value="en">Anglais</option></select></label>
      {mode === 'scryfall' && <label>Format<select value={fields.format} onChange={e => setFields({ ...fields,format:e.target.value })}><option value="">Tous</option>{['commander','standard','modern','pioneer','legacy','vintage','pauper'].map(format => <option key={format} value={format}>{format}</option>)}</select></label>}
      <button className="primary" type="submit"><Search size={18} />Appliquer les critères</button>
    </form>}

    {loading && <p role="status"><LoaderCircle className="spin" size={18} /> Recherche en cours…</p>}
    {error && <p role="alert">{error}</p>}
    {results && <><p role="status">{results.total.toLocaleString('fr-FR')} résultat(s) · {results.total_pages} page(s) · {request.mode === 'scryfall' ? 'Scryfall' : 'Collection'}</p>
      {results.warnings.map(warning => <p key={warning}>{warning}</p>)}
      {!results.cards.length && <p>Aucune carte trouvée pour cette recherche.</p>}
      <div className="search-result-toolbar"><CardSort value={request.sort} direction={request.direction} disabledKeys={request.mode === 'scryfall' ? ['type','quantity'] : []} onChange={sort => navigate(request.query,request.mode,1,sort,request.direction)} onDirection={direction => navigate(request.query,request.mode,1,request.sort,direction)} />{request.mode === 'scryfall' && <small>Type et quantité sont disponibles en mode Collection. Le numéro est trié par édition puis numéro sur Scryfall.</small>}</div>
      <div className="search-result-grid">{results.cards.map(card => <article className="collection-tool-panel search-result-card" key={card.id}>
        <button className="search-result-art" type="button" onClick={() => setSelected(card)} aria-label={`Voir ${card.name}`}>{card.image_uri ? <img src={card.image_uri} alt={card.name} loading="lazy" /> : <span>Visuel indisponible</span>}</button>
        <h3><button type="button" onClick={() => setSelected(card)}>{card.name}</button></h3>
        <p>{card.set_code} · nº {card.collector_number} · {card.lang.toUpperCase()}</p>
        <strong>{card.price_eur == null ? 'Sans prix' : money.format(Number(card.price_eur))}</strong>
        {request.mode === 'scryfall' && <button className="primary" type="button" onClick={() => openAdd(card)}>{adding === card.id ? <LoaderCircle className="spin" size={18} /> : <Plus size={18} />}Ajouter</button>}
      </article>)}</div>

      <nav className="search-pagination" aria-label="Pages des résultats"><button className="dialog-secondary" disabled={request.page <= 1 || loading} onClick={() => navigate(request.query,request.mode,request.page-1,request.sort,request.direction)}><ChevronLeft size={18} />Précédent</button><form onSubmit={event => {
        event.preventDefault();
        const next = Number(pageInput);
        if (Number.isInteger(next) && next >= 1 && next <= results.total_pages) navigate(request.query,request.mode,next,request.sort,request.direction);
      }}><label>Page <input type="number" aria-label="Accéder à la page" min={1} max={Math.max(1,results.total_pages)} step={1} value={pageInput} onChange={event => setPageInput(event.target.value)} required /></label><span>sur {Math.max(1, results.total_pages)}</span><button type="submit" className="dialog-secondary" disabled={!results.total_pages}><Search size={16} />Aller</button></form><button className="dialog-secondary" disabled={!results.has_more || loading || request.page >= 10000} onClick={() => navigate(request.query,request.mode,request.page+1,request.sort,request.direction)}>Suivant<ChevronRight size={18} /></button></nav>
    </>}
    <Dialog open={addCard !== null} onOpenChange={open => { if (!open && !adding) setAddCard(null); }}>
      <DialogContent className="vault-dialog search-add-dialog">
        <DialogHeader><DialogTitle>Ajouter {addCard?.name}</DialogTitle><DialogDescription>{addCard?.set_code} · nº {addCard?.collector_number} · {addCard?.lang.toUpperCase()}</DialogDescription></DialogHeader>
        <form onSubmit={event => { event.preventDefault(); if (addCard) void add(addCard); }}>
          <label>Destination<select value={target} disabled={!!adding} onChange={event => setTarget(event.target.value)}><option value="collection">Une collection</option><option value="wishlist">Liste de souhaits</option></select></label>
          {target === 'collection' && <><label>Collection<select value={spaceId} disabled={!!adding} onChange={event => setCollection(event.target.value)} required><option value="">Choisir une collection…</option>{collections.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          {!collections.length && <p>Créez une collection pour y ajouter des exemplaires, ou choisissez la liste de souhaits.</p>}
          <label>Finition<select value={finish} disabled={!!adding} onChange={event => setFinish(event.target.value)}><option value="normal" disabled={!addCard?.finishes?.includes('nonfoil')}>Normale</option><option value="foil" disabled={!addCard?.finishes?.includes('foil')}>Foil</option><option value="etched" disabled={!addCard?.finishes?.includes('etched')}>Foil gravée</option></select></label></>}
          <label>{target === 'wishlist' ? 'Quantité souhaitée au total' : 'Quantité à ajouter'}<input type="number" min={1} max={1000} step={1} value={quantity} disabled={!!adding || wishLoading} onChange={event => setQuantity(Number(event.target.value))} required /></label>
          {wishLoading && <p role="status">Lecture du souhait existant…</p>}{target === 'wishlist' && wishError && <p role="alert">{wishError}</p>}
          <div className="modal-actions"><button type="button" className="dialog-secondary" disabled={!!adding} onClick={() => setAddCard(null)}><X size={18} />Annuler</button><button type="submit" className="primary" disabled={!!adding || (target === 'collection' ? !spaceId || !addCard?.finishes?.includes(finish === 'normal' ? 'nonfoil' : finish) : wishLoading || !!wishError)}>{adding ? <LoaderCircle className="spin" size={18} /> : <Plus size={18} />}Confirmer</button></div>
        </form>
      </DialogContent>
    </Dialog>
    {selected && <MarketCardDialog card={{ ...selected,price:selected.price_eur ?? '0',finish:'normal' }} language={profile.card_language} onClose={() => setSelected(null)} />}
  </div>;
}
