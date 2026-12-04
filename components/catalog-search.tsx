'use client';
import { useViewPreference } from './use-view-preference';
import { toast } from './ui/toast';
import { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  LoaderCircle,
  Plus,
  Search,
  X,
} from 'lucide-react';
import { useVault } from './vault-data';

type Scope = 'collections' | 'decks' | 'scryfall';
type Card = {
  id: string;
  inventory_line_id?: string;
  name: string;
  english_name: string;
  set_code: string;
  collector_number: string;
  lang: string;
  image_uri: string | null;
  price_eur: string | null;
  price_eur_foil: string | null;
  quantity?: number;
  finish?: string;
  location_id?: string;
  location_name?: string;
  location_type?: 'collection' | 'deck';
  owned?: { space: string; quantity: number; finish: string; lang: string }[];
};
const scopeLabels: Record<Scope, string> = {
  collections: 'Mes collections',
  decks: 'Mes decks',
  scryfall: 'Scryfall',
};
type SearchEntry = { scope: Scope; query: string };
const examples = ['type:créature', 'color:noir', 'set:m21', 'price:>10', 'lang:fr', 'deck:"Mon deck"', 'text:"draw a card"', 'absent:oui'];

function searchList(entries: SearchEntry[], current: SearchEntry) {
  return [current, ...entries.filter((item) => item.scope !== current.scope || item.query !== current.query)].slice(0, 12);
}

export function CatalogSearch() {
  const { spaces, refresh, profile } = useVault();
  const preferenceScope = JSON.stringify([profile.username, 'catalog-search']);
  const [q, setQ] = useState(''),
    [scope, setScope] = useViewPreference<Scope>(preferenceScope, "scope", 'collections'),
    [cards, setCards] = useState<Card[]>([]),
    [open, setOpen] = useState(false),
    [loading, setLoading] = useState(false),
    [space, setSpace] = useState(''),
    [selected, setSelected] = useState<Card | null>(null);
  const [error, setError] = useState('');
  const [recent, setRecent] = useState<SearchEntry[]>([]);
  const [saved, setSaved] = useState<SearchEntry[]>([]);
  const storageKey = `gv-search:${profile.username}`;
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null),
    request = useRef(0), pending = useRef<AbortController | null>(null);
  useEffect(() => {
    function load(key: string): SearchEntry[] {
      try {
        const data = JSON.parse(localStorage.getItem(storageKey + key) ?? '[]');
        return Array.isArray(data) ? data.filter((item) =>
          typeof item?.query === 'string' && Object.hasOwn(scopeLabels, item.scope)) : [];
      } catch {
        return [];
      }
    }
    setRecent(load(':recent'));
    setSaved(load(':saved'));
  }, [storageKey]);
  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
    pending.current?.abort();
  }, []);
  useEffect(() => {
    if (spaces.length && !space) setSpace(spaces[0].id);
  }, [spaces, space]);
  function searchFor(value: string, nextScope: Scope = scope) {
    setQ(value);
    if (timer.current) clearTimeout(timer.current);
    pending.current?.abort();
    setError('');
    const current = ++request.current;
    const query = value.trim();
    if (query.length < 2) {
      setCards([]);
      setOpen(true);
      setLoading(false);
      return;
    }
    setLoading(true);
    setOpen(true);
    timer.current = setTimeout(async () => {
      const url =
        nextScope === 'scryfall'
          ? `/api/catalog/search?q=${encodeURIComponent(query)}&limit=30`
          : `/api/search/library?q=${encodeURIComponent(query)}&scope=${nextScope}&limit=30`;
      const controller = new AbortController();
      pending.current = controller;
      try {
        const language = profile.card_language;
        const response = await fetch(language === 'original' ? url : `${url}&display_lang=${language}`, { signal: controller.signal });
        const data = await response.json().catch(() => ({}));
        if (current !== request.current || controller.signal.aborted) return;
        if (!response.ok) {
          const detail = (data as { detail?: unknown }).detail;
          throw Error(typeof detail === 'string' ? detail : 'Recherche indisponible.');
        }
        setCards(Array.isArray(data) ? data as Card[] : []);
      } catch (reason) {
        if (current === request.current && !controller.signal.aborted) {
          setError(reason instanceof Error ? reason.message : 'Recherche indisponible.');
          setCards([]);
        }
      } finally {
        if (current === request.current && !controller.signal.aborted) setLoading(false);
      }
    }, 250);
  }
  function remember(kind: ':recent' | ':saved') {
    const query = q.trim();
    if (query.length < 2) return;
    const items = searchList(kind === ':recent' ? recent : saved, { query, scope });
    if (kind === ':recent') setRecent(items);
    else setSaved(items);
    localStorage.setItem(storageKey + kind, JSON.stringify(items));
  }
  function recall(item: SearchEntry) {
    setScope(item.scope);
    searchFor(item.query, item.scope);
  }
  function changeScope(next: Scope) {
    setScope(next);
    setCards([]);
    setSelected(null);
    if (q.trim().length >= 2) searchFor(q, next);
  }
  async function detail(card: Card, openLocation = false) {
    remember(':recent');
    if (openLocation && card.location_id) {
      const path =
        card.location_type === 'deck'
          ? `/decks/${card.location_id}`
          : `/collections/${card.location_id}`;
      window.history.pushState({}, '', path);
      window.dispatchEvent(new PopStateEvent('popstate'));
      setOpen(false);
      setQ('');
      return;
    }
    setSelected(card);
    try {
      const language = profile.card_language;
      const result = await fetch('/api/catalog/' + card.id + (language === 'original' ? '' : `?display_lang=${language}`));
      if (!result.ok) return;
      const detail = await result.json() as Partial<Card>;
      setSelected((current) => current?.id === card.id ? { ...card, ...detail } : current);
    } catch {
      // The selected search result remains available when the detailed request fails.
    }
  }
  async function add(card: Card, finish = 'normal') {
    if (!space) {
      toast.add({ type: 'warning', title: 'Créez d’abord une collection.' });
      return;
    }
    const response = await fetch('/api/inventory/add', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        operation_id: crypto.randomUUID(),
        printing_id: card.id,
        space_id: space,
        lang: card.lang,
        finish,
        quantity: 1,
      }),
    });
    if (response.ok) {
      await refresh();
      toast.add({ type: 'success', title: 'Carte ajoutée à la collection.' });
    } else toast.add({ type: 'error', title: 'Ajout impossible.' });
  }
  return (
    <div className="catalog-search">
      <label className="search">
        <select
          className="search-scope"
          aria-label="Rechercher dans"
          value={scope}
          onChange={(event) => changeScope(event.target.value as Scope)}
        >
          <option value="collections">Collections</option>
          <option value="decks">Decks</option>
          <option value="scryfall">Scryfall</option>
        </select>
        <ChevronDown className="search-scope-chevron" aria-hidden="true" />
        <input
          value={q}
          aria-label="Rechercher une carte"
          maxLength={120}
          onFocus={() => setOpen(true)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') { event.preventDefault(); remember(':recent'); }
            if (event.key === 'Escape') setOpen(false);
          }}
          onChange={(event) => searchFor(event.target.value)}
          placeholder={`Rechercher dans ${scopeLabels[scope].toLowerCase()}…`}
        />
        {loading ? (
          <LoaderCircle className="spin" />
        ) : (
          <Search aria-hidden="true" />
        )}
      </label>
      {open && (
        <div className="catalog-popover">
          <header>
            <div>
              <b>{scopeLabels[scope]}</b>
              {q.trim().length >= 2 && <small>{cards.length} résultat(s)</small>}
            </div>
            {scope === 'scryfall' && (
              <label>
                Collection{' '}
                <select
                  value={space}
                  onChange={(event) => setSpace(event.target.value)}
                >
                  <option value="">Choisir…</option>
                  {spaces.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
                <ChevronDown />
              </label>
            )}
            <button aria-label="Fermer" onClick={() => setOpen(false)}>
              <X />
            </button>
          </header>
          <section>
            {q.trim().length < 2 ? <div className="catalog-search-history">
              {saved.length > 0 && <div><b>Recherches enregistrées</b>
                {saved.map((item) => <div key={item.scope + item.query}>
                  <button onClick={() => recall(item)}>{item.query} · {scopeLabels[item.scope]}</button>
                  <button aria-label={`Retirer ${item.query}`} onClick={() => {
                    const next = saved.filter((entry) => entry !== item);
                    setSaved(next);
                    localStorage.setItem(storageKey + ':saved', JSON.stringify(next));
                  }}><X /></button>
                </div>)}
              </div>}
              {recent.length > 0 && <div><b>Recherches récentes</b>
                {recent.map((item) => <button key={item.scope + item.query} onClick={() => recall(item)}>{item.query} · {scopeLabels[item.scope]}</button>)}
              </div>}
              <div><b>Filtres de recherche</b>
                {examples.map((example) => <button key={example} onClick={() => recall({
                  query: example, scope: example.startsWith('absent:') ? 'scryfall' : scope,
                })}>{example}</button>)}
              </div>
            </div> : error ? <p className="catalog-empty" role="alert">{error}</p> : cards.length
              ? cards.map((card) => (
                  <article
                    key={`${card.location_type || 'catalog'}-${card.location_id || 'all'}-${card.id}-${card.inventory_line_id || card.finish || ''}`}
                    onClick={() => detail(card)}
                  >
                    <div className="catalog-art">
                      {card.image_uri && <img src={card.image_uri} alt="" />}
                    </div>
                    <div>
                      <button type="button" className="catalog-result-name" onClick={(event) => {
                        event.stopPropagation();
                        void detail(card);
                      }}>{card.name}</button>
                      <p>
                        {card.set_code} · {card.collector_number} ·{' '}
                        {card.lang.toUpperCase()}
                      </p>
                      {card.location_name && (
                        <small>
                          {card.location_type === 'deck'
                            ? 'Deck'
                            : 'Collection'}{' '}
                          · {card.location_name} · {card.quantity} exemplaire(s)
                        </small>
                      )}
                    </div>
                    <strong>
                      {card.price_eur
                        ? Number(card.price_eur).toLocaleString('fr-FR', {
                            style: 'currency',
                            currency: 'EUR',
                          })
                        : '—'}
                    </strong>
                    {scope === 'scryfall' ? (
                      <button
                        onClick={(event) => {
                          event.stopPropagation();
                          void add(card);
                        }}
                      >
                        <Plus />
                        <span>Ajouter</span>
                      </button>
                    ) : (
                      <button type="button" className="search-open-result" onClick={(event) => {
                        event.stopPropagation();
                        void detail(card, true);
                      }}>Ouvrir {card.location_type === 'deck' ? 'le deck' : 'la collection'}</button>
                    )}
                  </article>
                ))
              : !loading && (
                  <p className="catalog-empty">
                    Aucune carte trouvée dans {scopeLabels[scope].toLowerCase()}
                    .
                  </p>
                )}
          </section>
          {q.trim().length >= 2 && !error && <div className="catalog-search-history">
            <button className="dialog-secondary" type="button" onClick={() => remember(':saved')}>Enregistrer cette recherche</button>
          </div>}
        </div>
      )}
      {selected && (
        <div className="card-modal-backdrop" onClick={() => setSelected(null)}>
          <section
            className="card-modal"
            onClick={(event) => event.stopPropagation()}
          >
            <button className="modal-close" onClick={() => setSelected(null)}>
              <X />
            </button>
            {selected.image_uri && (
              <img src={selected.image_uri} alt={selected.name} />
            )}
            <div>
              <span>FICHE IMPRESSION</span>
              <h2>{selected.name}</h2>
              {selected.name !== selected.english_name && (
                <p>{selected.english_name}</p>
              )}
              <dl>
                <div>
                  <dt>Extension</dt>
                  <dd>{selected.set_code}</dd>
                </div>
                <div>
                  <dt>Numéro</dt>
                  <dd>{selected.collector_number}</dd>
                </div>
                <div>
                  <dt>Langue</dt>
                  <dd>{selected.lang.toUpperCase()}</dd>
                </div>
                <div>
                  <dt>Normal</dt>
                  <dd>
                    {selected.price_eur ? selected.price_eur + ' €' : '—'}
                  </dd>
                </div>
                <div>
                  <dt>Foil</dt>
                  <dd>
                    {selected.price_eur_foil
                      ? selected.price_eur_foil + ' €'
                      : '—'}
                  </dd>
                </div>
              </dl>
              <h3>Ajouter à une collection</h3>
              <select
                value={space}
                onChange={(event) => setSpace(event.target.value)}
              >
                <option value="">Choisir une collection…</option>
                {spaces.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
              <div className="modal-actions">
                <button onClick={() => add(selected)}>
                  <Plus />
                  Normal
                </button>
                <button onClick={() => add(selected, 'foil')}>
                  <Plus />
                  Foil
                </button>
              </div>
              {selected.owned?.length ? (
                <div className="owned-list">
                  <b>Possédée dans</b>
                  {selected.owned.map((owned, index) => (
                    <p key={index}>
                      {owned.space} · {owned.quantity} × {owned.finish}
                    </p>
                  ))}
                </div>
              ) : (
                <p className="not-owned">Aucun exemplaire possédé.</p>
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
