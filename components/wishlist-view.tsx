'use client';

import { useEffect, useState, type FormEvent } from 'react';
import { Check, Heart, ImageOff, LoaderCircle, Pencil, Search, Trash2 } from 'lucide-react';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from './ui/dialog';
import { toast } from './ui/toast';

type Printing = { id: string; name: string; set_code: string; collector_number: string; lang: string; set_name?: string | null; image_uri?: string | null };
type Wish = Printing & { quantity: number };

async function read<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const data = await response.json() as { detail?: unknown };
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Action impossible.');
  return data as T;
}

export function WishlistView() {
  const [items, setItems] = useState<Wish[]>([]);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<Printing[]>([]);
  const [selected, setSelected] = useState<Printing | null>(null);
  const [quantity, setQuantity] = useState(1);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [searched, setSearched] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    read<Wish[]>('/api/wishlist', { signal: controller.signal })
      .then((wishes) => { if (!controller.signal.aborted) setItems(wishes); })
      .catch(() => { if (!controller.signal.aborted) setError('Liste de souhaits indisponible.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, []);

  async function search(event: FormEvent) {
    event.preventDefault();
    const term = query.trim();
    if (term.length < 2) return;
    setBusy(true);
    setError('');
    setSelected(null);
    setSearched(false);
    setResults([]);
    try {
      setResults(await read<Printing[]>(`/api/wishlist/search?q=${encodeURIComponent(term)}`));
      setSearched(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Recherche impossible.');
    } finally {
      setBusy(false);
    }
  }

  async function update(card: Printing, amount?: number) {
    setBusy(true);
    setError('');
    try {
      await read(`/api/wishlist/${card.id}`, amount === undefined
        ? { method: 'DELETE' }
        : { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ quantity: amount }) });
      setItems((previous) => {
        const others = previous.filter((item) => item.id !== card.id);
        return amount === undefined ? others : [...others, { ...card, quantity: amount }].sort((a, b) => a.name.localeCompare(b.name, 'fr'));
      });
      if (amount !== undefined) setSelected(null);
      toast.add({ type: 'success', title: amount === undefined ? 'Souhait retiré.' : 'Souhait enregistré.' });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Action impossible.');
    } finally {
      setBusy(false);
    }
  }

  function choose(card: Printing) {
    setError('');
    setSelected(card);
    setQuantity(items.find((item) => item.id === card.id)?.quantity ?? 1);
  }

  function printingLabel(card: Printing) {
    return `${card.name} · ${card.set_code} #${card.collector_number} · ${card.lang.toUpperCase()}`;
  }

  return (
    <div className="content live-view">
      <div className="page-head"><div><span>CARTES À RECHERCHER</span><h2>Liste de souhaits</h2><p>Gardez une trace des éditions et des exemplaires que vous recherchez.</p></div></div>
      <section className="collection-tool-panel wishlist-search">
        <h2>Ajouter un souhait</h2>
        <form className="collection-tool-controls" onSubmit={search}>
          <label>Nom de la carte<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Ex. Forêt ou Forest" maxLength={120} /></label>
          <button className="primary" disabled={busy || query.trim().length < 2}>{busy && !selected ? <LoaderCircle className="spin" /> : <Search />} Rechercher</button>
        </form>
        {searched && !results.length && <p role="status">Aucune carte trouvée pour cette recherche.</p>}
        {!!results.length && (
          <label>Édition souhaitée
            <select value={results.some((card) => card.id === selected?.id) ? selected?.id : ''} onChange={(event) => {
              const card = results.find((item) => item.id === event.target.value);
              if (card) choose(card);
              else setSelected(null);
            }}>
              <option value="">Choisir une impression</option>
              {results.map((card) => <option key={card.id} value={card.id}>{printingLabel(card)}</option>)}
            </select>
          </label>
        )}
        {error && !selected && <p role="alert">{error}</p>}
      </section>
      <section aria-labelledby="wishlist-cards-title">
        <h2 id="wishlist-cards-title">Cartes souhaitées {!loading && `(${items.length})`}</h2>
        {loading ? <p role="status">Chargement…</p> : items.length === 0 ? <div className="collection-tool-panel wishlist-empty"><Heart /> <p>Ta liste est vide. Utilise la recherche pour ajouter une carte.</p></div> : (
          <ul className="wishlist-grid">
            {items.map((item) => <li key={item.id} className="wishlist-card">
              <header><h3>{item.name}</h3></header>
              <div className="wishlist-art">{item.image_uri ? <img src={item.image_uri} alt={item.name} loading="lazy" /> : <ImageOff aria-hidden="true" />}</div>
              <dl className="wishlist-info">
                <div><dt>Édition</dt><dd>{item.set_name ? `${item.set_name} (${item.set_code})` : item.set_code}</dd></div>
                <div><dt>Impression</dt><dd>N° {item.collector_number} · {item.lang.toUpperCase()}</dd></div>
                <div><dt>Quantité</dt><dd>{item.quantity} souhaité(s)</dd></div>
              </dl>
              <footer>
                <button className="dialog-secondary" disabled={busy} onClick={() => choose(item)}><Pencil /> Quantité</button>
                <button className="dialog-secondary" disabled={busy} onClick={() => void update(item)} aria-label={`Retirer ${item.name}`}><Trash2 /> Retirer</button>
              </footer>
            </li>)}
          </ul>
        )}
      </section>
      <Dialog open={selected !== null} onOpenChange={(open) => { if (!open && !busy) { setSelected(null); setError(''); } }}>
        <DialogContent className="vault-dialog entity-dialog">
          <DialogHeader><DialogTitle>{selected?.name}</DialogTitle><DialogDescription>{selected && printingLabel(selected)}</DialogDescription></DialogHeader>
          {selected && <form className="dialog-form" onSubmit={(event) => { event.preventDefault(); void update(selected, quantity); }}>
            <label>Quantité souhaitée<input type="number" required min={1} max={1000} value={quantity || ''} onChange={(event) => setQuantity(Number(event.target.value))} /></label>
            {error && <p role="alert">{error}</p>}
            <DialogFooter><button className="primary" disabled={busy}><Check /> Enregistrer</button></DialogFooter>
          </form>}
        </DialogContent>
      </Dialog>
    </div>
  );
}
