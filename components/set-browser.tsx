'use client';
import { useViewPreference } from './use-view-preference';
import { useVault } from './vault-data';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, Grid2X2, LayoutList, Search, X } from 'lucide-react';
import { CardSort } from './card-sort';
import type { CardSortKey } from '@/lib/card-sort';
type SetItem = {
  code: string;
  name: string;
  set_type: string | null;
  released_at: string | null;
  total_cards: number;
  owned_cards: number;
  progress: number;
  cover_image: string | null;
  icon_uri: string | null;
};
type SetCard = {
  id: string;
  name: string;
  english_name: string;
  set_code: string;
  collector_number: string;
  lang: string;
  image_uri: string | null;
  type_line: string | null;
  cmc: number;
  colors: string[];
  price_eur: string | null;
  quantity: number;
  owned: boolean;
};
const PAGE = 40;
const euro = (v: string | null) =>
  v
    ? Number(v).toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })
    : 'Prix indisponible';
export function SetBrowser({
  initialSetCode,
  onNavigate,
}: {
  initialSetCode?: string;
  onNavigate: (code?: string) => void;
}) {
  const preferenceScope = JSON.stringify([useVault().profile.username, 'sets']);
  const [sets, setSets] = useState<SetItem[]>([]),
    [loading, setLoading] = useState(true),
    [query, setQuery] = useViewPreference(preferenceScope, "query", ''),
    [order, setOrder] = useViewPreference(preferenceScope, "order", 'newest');
  useEffect(() => {
    fetch('/api/sets')
      .then((r) => (r.ok ? r.json() as Promise<SetItem[]> : Promise.reject()))
      .then(setSets)
      .catch(() => setSets([]))
      .finally(() => setLoading(false));
  }, []);
  const selected = sets.find((s) => s.code === initialSetCode?.toLowerCase());
  const visible = useMemo(
    () =>
      sets
        .filter((s) =>
          `${s.name} ${s.code}`.toLowerCase().includes(query.toLowerCase()),
        )
        .sort((a, b) =>
          order === 'name'
            ? a.name.localeCompare(b.name, 'fr')
            : order === 'oldest'
              ? (a.released_at || '9999').localeCompare(b.released_at || '9999')
              : order === 'progress'
                ? b.progress - a.progress
                : (b.released_at || '').localeCompare(a.released_at || ''),
        ),
    [sets, query, order],
  );
  if (initialSetCode && !loading)
    return (
      <SetDetail
        set={
          selected || {
            code: initialSetCode,
            name: initialSetCode.toUpperCase(),
            set_type: null,
            released_at: null,
            total_cards: 0,
            owned_cards: 0,
            progress: 0,
            cover_image: null,
            icon_uri: null,
          }
        }
        onBack={() => onNavigate()}
      />
    );
  return (
    <div className="content sets-page">
      <section className="sets-hero page-head">
        <div>
          <span>ARCHIVES DE MAGIC</span>
          <h2>Sets</h2>
          <p>
            Explorez le catalogue et suivez votre progression carte par carte.
          </p>
        </div>
        <div className="sets-total">
          <b>{sets.length}</b>
          <small>extensions cataloguées</small>
        </div>
      </section>
      <section className="set-toolbar">
        <label>
          <Search />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Rechercher une extension…"
          />
        </label>
        <select
          value={order}
          onChange={(e) => setOrder(e.target.value)}
          aria-label="Trier les extensions"
        >
          <option value="newest">Plus récentes</option>
          <option value="oldest">Plus anciennes</option>
          <option value="name">Nom</option>
          <option value="progress">Progression</option>
        </select>
      </section>
      {loading ? (
        <p className="set-empty">Chargement des extensions…</p>
      ) : (
        <section className="set-grid">
          {visible.map((item) => (
            <button
              className="set-tile"
              key={item.code}
              onClick={() => onNavigate(item.code)}
            >
              {item.icon_uri ? (
                <img className="set-symbol" src={item.icon_uri} alt={`Symbole ${item.name}`} />
              ) : (
                <span className="set-symbol-fallback">{item.code.slice(0, 2).toUpperCase()}</span>
              )}
              <div className="set-art">
                {item.cover_image && <img src={item.cover_image} alt="" />}
                <span>{item.code.toUpperCase()}</span>
              </div>
              <div className="set-copy">
                <small>
                  {item.released_at
                    ? new Date(
                        item.released_at + 'T12:00:00',
                      ).toLocaleDateString('fr-FR', {
                        year: 'numeric',
                        month: 'long',
                      })
                    : item.set_type || 'Extension'}
                </small>
                <h3>{item.name}</h3>
                <div className="set-progress">
                  <i style={{ width: `${item.progress}%` }} />
                </div>
                <p>
                  <b>{item.owned_cards}</b> / {item.total_cards} cartes{' '}
                  <strong>{item.progress.toLocaleString('fr-FR')} %</strong>
                </p>
              </div>
            </button>
          ))}
        </section>
      )}
      {!loading && !visible.length && (
        <p className="set-empty">
          Aucune extension ne correspond à cette recherche.
        </p>
      )}
    </div>
  );
}
function SetDetail({ set, onBack }: { set: SetItem; onBack: () => void }) {
  const preferenceScope = JSON.stringify([useVault().profile.username, 'set', set.code]);
  const [cards, setCards] = useState<SetCard[]>([]),
    [total, setTotal] = useState(0),
    [loading, setLoading] = useState(true),
    [more, setMore] = useState(true),
    [query, setQuery] = useViewPreference(preferenceScope, "query", ''),
    [debounced, setDebounced] = useState(''),
    [ownership, setOwnership] = useViewPreference(preferenceScope, "ownership", 'all'),
    [cardType, setCardType] = useViewPreference(preferenceScope, "cardType", ''),
    [creatureType, setCreatureType] = useViewPreference(preferenceScope, "creatureType", ''),
    [cmc, setCmc] = useViewPreference(preferenceScope, "cmc", ''),
    [sort, setSort] = useViewPreference<CardSortKey>(preferenceScope, "sort", 'collector'),
    [direction, setDirection] = useViewPreference<'asc' | 'desc'>(preferenceScope, "direction", 'asc'),
    [view, setView] = useState<'list' | 'binder'>('binder'),
    [columns, setColumns] = useState(5),
    [filters, setFilters] = useState<{
      creature_types: string[];
      mana_values: number[];
    }>({ creature_types: [], mana_values: [] }),
    [detail, setDetail] = useState<SetCard | null>(null);
  const sentinel = useRef<HTMLDivElement>(null),
    busy = useRef(false),
    count = useRef(0),
    hasMore = useRef(true);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(query.trim()), 300);
    return () => clearTimeout(id);
  }, [query]);
  useEffect(() => {
    fetch(`/api/sets/${encodeURIComponent(set.code)}/filters`)
      .then((r) => (r.ok ? r.json() as Promise<typeof filters> : null))
      .then((v) => v && setFilters(v))
      .catch(() => setFilters({ creature_types: [], mana_values: [] }));
  }, [set.code]);
  async function load(reset: boolean) {
    if (busy.current || (!reset && !hasMore.current)) return;
    busy.current = true;
    if (reset) setLoading(true);
    const offset = reset ? 0 : count.current;
    const p = new URLSearchParams({
      limit: String(PAGE),
      offset: String(offset),
      q: debounced,
      ownership,
      card_type: cardType,
      creature_type: creatureType,
      sort_by: sort,
      sort_direction: direction,
    });
    if (cmc) p.set('cmc', cmc);
    try {
      const r = await fetch(
        `/api/sets/${encodeURIComponent(set.code)}/cards?${p}`,
      );
      if (!r.ok) return;
      const data = await r.json() as { items?: SetCard[]; total?: number };
      const next = data.items || [];
      count.current = offset + next.length;
      hasMore.current = count.current < (data.total || 0);
      setCards((old) => (reset ? next : [...old, ...next]));
      setTotal(data.total || 0);
      setMore(hasMore.current);
    } finally {
      busy.current = false;
      setLoading(false);
    }
  }
  useEffect(() => {
    count.current = 0;
    hasMore.current = true;
    setCards([]);
    setMore(true);
    void load(true);
  }, [
    set.code,
    debounced,
    ownership,
    cardType,
    creatureType,
    cmc,
    sort,
    direction,
  ]);
  useEffect(() => {
    const node = sentinel.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      (x) => x[0].isIntersecting && void load(false),
      { rootMargin: '300px' },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [more, cards.length]);
  return (
    <div className="content set-detail">
      <button className="set-back" onClick={onBack}>
        <ArrowLeft />
        Toutes les extensions
      </button>
      <section className="set-detail-head page-head">
        <div>
          <span>{set.code.toUpperCase()}</span>
          <h2>{set.name}</h2>
          <p>
            {set.owned_cards} cartes possédées sur {set.total_cards} ·{' '}
            {set.progress.toLocaleString('fr-FR')} %
          </p>
        </div>
        <div className="set-head-progress">
          <i style={{ width: `${set.progress}%` }} />
        </div>
      </section>
      <section className="set-filters">
        <label className="set-search">
          <Search />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Rechercher une carte dans l’extension…"
          />
        </label>
        <div className="ownership-tabs">
          {[
            ['all', 'Toutes'],
            ['owned', 'Possédées'],
            ['missing', 'Manquantes'],
          ].map(([key, label]) => (
            <button
              className={ownership === key ? 'active' : ''}
              onClick={() => setOwnership(key)}
              key={key}
            >
              {label}
            </button>
          ))}
        </div>
        <select value={cardType} onChange={(e) => setCardType(e.target.value)}>
          <option value="">Tous les types</option>
          <option value="creature">Créatures</option>
          <option value="sorcery">Rituels</option>
          <option value="instant">Éphémères</option>
          <option value="enchantment">Enchantements</option>
        </select>
        {cardType === 'creature' && (
          <select
            value={creatureType}
            onChange={(e) => setCreatureType(e.target.value)}
          >
            <option value="">Tous les sous-types</option>
            {filters.creature_types.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        )}
        <select value={cmc} onChange={(e) => setCmc(e.target.value)}>
          <option value="">Tous les manas</option>
          {filters.mana_values.map((x) => (
            <option key={x} value={x}>
              {x} mana{x > 1 ? 's' : ''}
            </option>
          ))}
        </select>
        <CardSort
          allowRarity={false}
          value={sort}
          direction={direction}
          onChange={setSort}
          onDirection={setDirection}
        />
        <div className="set-view-buttons">
          <button
            className={view === 'list' ? 'active' : ''}
            onClick={() => setView('list')}
          >
            <LayoutList />
          </button>
          <button
            className={view === 'binder' ? 'active' : ''}
            onClick={() => setView('binder')}
          >
            <Grid2X2 />
          </button>
        </div>
        {view === 'binder' && (
          <label className="set-density">
            Vignettes
            <input
              type="range"
              min="2"
              max="8"
              value={columns}
              onChange={(e) => setColumns(Number(e.target.value))}
            />
            <b>{columns}</b>
          </label>
        )}
      </section>
      <p className="set-result-count">
        {total} carte{total > 1 ? 's' : ''}
      </p>
      {loading ? (
        <p className="set-empty">Chargement des cartes…</p>
      ) : (
        <section
          className={view === 'binder' ? 'set-card-grid' : 'set-card-list'}
          style={{ '--set-columns': columns } as React.CSSProperties}
        >
          {cards.map((card) => (
            <button
              className={'set-card ' + (!card.owned ? 'missing' : '')}
              key={card.id}
              onClick={() => setDetail(card)}
            >
              {card.image_uri ? (
                <img src={card.image_uri} alt={card.name} />
              ) : (
                <div className="set-placeholder">{card.name}</div>
              )}
              <div>
                <b>{card.name}</b>
                <small>
                  n° {card.collector_number} · {euro(card.price_eur)}
                </small>
                <span>
                  {card.owned ? `Possédée ×${card.quantity}` : 'Manquante'}
                </span>
              </div>
            </button>
          ))}
        </section>
      )}
      <div ref={sentinel} />
      {!loading && !cards.length && (
        <p className="set-empty">Aucune carte ne correspond à ces filtres.</p>
      )}
      {detail && (
        <div className="set-modal" role="dialog" aria-modal="true">
          <button
            className="set-modal-backdrop"
            onClick={() => setDetail(null)}
          />
          <article>
            <button className="set-modal-close" onClick={() => setDetail(null)}>
              <X />
            </button>
            {detail.image_uri && (
              <img src={detail.image_uri} alt={detail.name} />
            )}
            <div>
              <small>
                {set.name} · n° {detail.collector_number}
              </small>
              <h2>{detail.name}</h2>
              {detail.english_name !== detail.name && (
                <p>{detail.english_name}</p>
              )}
              <strong>
                {detail.owned
                  ? `Vous en possédez ${detail.quantity}`
                  : 'Carte manquante'}
              </strong>
              <dl>
                <div>
                  <dt>Type</dt>
                  <dd>{detail.type_line || 'Non renseigné'}</dd>
                </div>
                <div>
                  <dt>Valeur de mana</dt>
                  <dd>{detail.cmc}</dd>
                </div>
                <div>
                  <dt>Prix Scryfall</dt>
                  <dd>{euro(detail.price_eur)}</dd>
                </div>
                <div>
                  <dt>Langue affichée</dt>
                  <dd>{detail.lang.toUpperCase()}</dd>
                </div>
              </dl>
            </div>
          </article>
        </div>
      )}
    </div>
  );
}
