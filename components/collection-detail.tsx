'use client';
import { useViewPreference } from './use-view-preference';
import { conditionLabels, drilldownLabel, finishLabels, languageLabels, readDrilldown, type Drilldown } from '@/lib/inventory-drilldown';
import { ResourceTags } from './tags-view';
import { CardSort } from './card-sort';
import { CardContextActions } from './card-context-actions';
import type { CardSortKey } from '@/lib/card-sort';
import { CollectionStock } from './collection-stock';
import { ScopedExport } from './scoped-export';
import { ManaText } from './mana-text';
import { InventoryEditor } from './inventory-editor';
import { BulkInventoryEditor } from './bulk-inventory-editor';
import { PriceHistory } from './price-history';
import { toast } from './ui/toast';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import {
  ArrowLeft,
  BookOpen,
  Camera,
  Edit3,
  Download,
  Sparkles,
  Zap,
  PawPrint,
  WandSparkles,
  Grid2X2,
  LayoutList,
  LoaderCircle,
  Layers3,
  ListChecks,
  ListX,
  MoveRight,
  Minus,
  Plus,
  Search,
  SlidersHorizontal,
  Trash2,
  X,
} from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { useVault } from './vault-data';

type Space = {
  id: string;
  name: string;
  note: string | null;
  unique_cards: number;
  total_cards: number;
  total_value: number;
};
type FilterOptions = { creature_types: string[]; mana_values: number[]; languages?: string[]; finishes?: string[]; conditions?: string[] };
type Line = {
  reserved_quantity?: number;
  available_quantity?: number;
  id: string;
  printing_id: string;
  oracle_id?: string | null;
  name: string;
  english_name: string;
  set_code: string;
  collector_number: string;
  lang: string;
  finish: string;
  condition: string;
  misprint: boolean;
  altered: boolean;
  quantity: number;
  space_id: string;
  space_name: string;
  image_uri: string | null;
  original_image_uri?: string | null;
  unit_price: string | null;
  priced_quantity?: number;
  total_value?: number;
  variant_count?: number;
  variants?: Line[];
  manual_price?: string | null;
  source_added_at: string | null;
  source_data: Record<string, string> | null;
};
type Detail = {
  id: string;
  name: string;
  english_name: string;
  set_code: string;
  set_name?: string;
  collector_number: string;
  lang: string;
  image_uri: string | null;
  price_eur: string | null;
  price_eur_foil: string | null;
  price_recovered?: boolean;
  mana_cost?: string;
  type_line?: string;
  oracle_text?: string;
  flavor_text?: string;
  power?: string;
  toughness?: string;
  loyalty?: string;
  defense?: string;
  colors?: string[];
  color_identity?: string[];
  rarity?: string;
  artist?: string;
  released_at?: string;
  legalities?: Record<string, string>;
  scryfall_uri?: string;
  card_faces?: Array<Record<string, unknown>>;
  owned: Array<{
    space: string;
    quantity: number;
    finish: string;
    lang: string;
    condition?: string;
    misprint?: boolean;
    altered?: boolean;
  }>;
};
const PAGE_SIZE = 40;
function withPrinting(group: Line, printing?: Line): Line {
  if (!printing) return group;
  const { printing_id, name, english_name, set_code, collector_number, lang, image_uri } = printing;
  return { ...group, printing_id, name, english_name, set_code, collector_number, lang, image_uri: printing.original_image_uri ?? image_uri };
}

function scanInto(id: string, name: string) {
  localStorage.setItem(
    'gv-scan-target',
    JSON.stringify({ type: 'collection', id, name }),
  );
  window.dispatchEvent(new Event('gv-open-scanner'));
}
function euro(value: number | string | null | undefined) {
  return Number(value || 0).toLocaleString('fr', {
    style: 'currency',
    currency: 'EUR',
  });
}
function label(value: string) {
  return value.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase());
}
export function CollectionDetail({
  selected,
  onBack,
  onEdit,
  onDeleteCollection,
  refreshVault,
  dialogs,
}: {
  selected: Space;
  onBack: () => void;
  onEdit: () => void;
  onDeleteCollection: () => void;
  refreshVault: () => Promise<void>;
  dialogs: React.ReactNode;
}) {
  const { profile } = useVault();
  const preferenceScope = JSON.stringify([profile.username, 'collection', selected.id]);
  const [drilldown, setDrilldown] = useState<Drilldown | null>(null);
  useEffect(() => {
    const read = () => setDrilldown(selected.id === 'all' ? readDrilldown(window.location.search) : null);
    read();
    window.addEventListener('popstate', read);
    return () => window.removeEventListener('popstate', read);
  }, [selected.id]);
  const filterScope = drilldown ? JSON.stringify([preferenceScope, drilldown.facet, drilldown.value]) : preferenceScope;
  function clearDrilldown() {
    const url = new URL(window.location.href);
    url.searchParams.delete('facet');
    url.searchParams.delete('facet_value');
    window.history.replaceState(window.history.state, '', url);
    setDrilldown(null);
  }
  const [sort, setSort] = useViewPreference<CardSortKey>(preferenceScope, "sort", 'default'),
    [direction, setDirection] = useViewPreference<'asc' | 'desc'>(preferenceScope, "direction", 'asc');
  const [stockError, setStockError] = useState('');
  const printingKey = `gv-collection-printings:${profile.username}:${selected.id}`;
  const [printingChoices, setPrintingChoices] = useState<{ key: string; values: Record<string, string> }>({ key: '', values: {} });
  const preferredPrintings = printingChoices.key === printingKey ? printingChoices.values : {};
  useEffect(() => {
    try {
      const stored = JSON.parse(localStorage.getItem(printingKey) || '{}');
      setPrintingChoices({ key: printingKey, values: stored && typeof stored === 'object' ? stored : {} });
    } catch {
      setPrintingChoices({ key: printingKey, values: {} });
    }
  }, [printingKey]);
  const allCards = selected.id === 'all';
  const [editing, setEditing] = useState<Line | null>(null);
  const [selecting, setSelecting] = useState(false),
    [chosen, setChosen] = useState<Set<string>>(new Set()),
    [bulkOpen, setBulkOpen] = useState(false),
    [deckBulkOpen, setDeckBulkOpen] = useState(false),
    [deckBulkScope, setDeckBulkScope] = useState<'selection' | 'collection'>('selection'),
    [decks, setDecks] = useState<{ id: string; name: string }[]>([]),
    [deckId, setDeckId] = useState(''),
    [deckBusy, setDeckBusy] = useState(false),
    [deckError, setDeckError] = useState('');

  function toggleChoice(id: string) {
    setChosen((old) => {
      const next = new Set(old);
      if (next.has(id)) next.delete(id);
      else if (next.size < 500) next.add(id);
      return next;
    });
  }
  const exactIds = (line: Line) =>
    (line.variants?.length ? line.variants : [line]).map(
      (variant) => variant.id,
    );
  const selectedInventoryItems = () => {
    const items = lines
      .filter((line) => chosen.has(line.id))
      .flatMap((line) => (line.variants?.length ? line.variants : [line]))
      .map((variant) => ({
        inventory_line_id: variant.id,
        quantity: variant.available_quantity ?? variant.quantity,
      }))
      .filter((item) => item.quantity > 0);
    return [...new Map(items.map((item) => [item.inventory_line_id, item])).values()];
  };
  const unavailableSelectedCards = () =>
    lines.filter((line) => {
      if (!chosen.has(line.id)) return false;
      const variants = line.variants?.length ? line.variants : [line];
      return variants.every(
        (variant) => (variant.available_quantity ?? variant.quantity) <= 0,
      );
    }).length;
  async function openDeckBulk(scope: 'selection' | 'collection' = 'selection') {
    setDeckError('');
    setDeckBulkScope(scope);
    setDeckBulkOpen(true);
    const response = await fetch('/api/decks');
    if (!response.ok) {
      setDeckError('Impossible de charger les decks.');
      return;
    }
    const items = (await response.json()) as { id: string; name: string }[];
    items.sort((a, b) => a.name.localeCompare(b.name, 'fr'));
    setDecks(items);
    setDeckId((current) => current || items[0]?.id || '');
  }
  async function addSelectionToDeck() {
    const items = selectedInventoryItems();
    if (!deckId || (deckBulkScope === 'selection' && !items.length)) return;
    setDeckBusy(true);
    setDeckError('');
    try {
      const response = await fetch(
        deckBulkScope === 'collection'
          ? `/api/spaces/${selected.id}/decks/${deckId}`
          : `/api/decks/${deckId}/cards/bulk`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        ...(deckBulkScope === 'selection' ? { body: JSON.stringify({ items }) } : {}),
      });
      const data = (await response.json().catch(() => ({}))) as {
        detail?: unknown;
        copies_added?: number;
      };
      if (!response.ok)
        throw Error(
          typeof data.detail === 'string'
            ? data.detail
            : 'Affectation impossible.',
        );
      setDeckBulkOpen(false);
      setChosen(new Set());
      setSelecting(false);
      await page(true);
      await refreshVault();
      window.dispatchEvent(new Event('gv-deck-refresh'));
      toast.add({
        type: 'success',
        title: `${data.copies_added ?? items.reduce((sum, item) => sum + item.quantity, 0)} exemplaire(s) affecté(s) au deck.`,
      });
    } catch (reason) {
      setDeckError(
        reason instanceof Error ? reason.message : 'Affectation impossible.',
      );
    } finally {
      setDeckBusy(false);
    }
  }
  const [lines, setLines] = useState<Line[]>([]),
    [loading, setLoading] = useState(true),
    [loadingMore, setLoadingMore] = useState(false),
    [hasMore, setHasMore] = useState(true),
    [view, setView] = useState<'list' | 'binder'>('list'),
    [binderColumns, setBinderColumns] = useState(5),
    [query, setQuery] = useViewPreference(filterScope, "query", '', !drilldown),
    [debouncedQuery, setDebouncedQuery] = useState(''),
    [cardType, setCardType] = useViewPreference(filterScope, "cardType", '', !drilldown),
    [creatureType, setCreatureType] = useViewPreference(filterScope, "creatureType", '', !drilldown),
    [manaValue, setManaValue] = useViewPreference(filterScope, "manaValue", '', !drilldown),
    [physicalLang, setPhysicalLang] = useViewPreference(filterScope, 'physicalLang', '', !drilldown),
    [finish, setFinish] = useViewPreference(filterScope, 'finish', '', !drilldown),
    [condition, setCondition] = useViewPreference(filterScope, 'condition', '', !drilldown),
    [availableOnly, setAvailableOnly] = useViewPreference(filterScope, 'availableOnly', '', !drilldown),
    [filterOptions, setFilterOptions] = useState<FilterOptions | null>(null),
    [detailLine, setDetailLine] = useState<Line | null>(null),
    [detail, setDetail] = useState<Detail | null>(null),
    [detailLoading, setDetailLoading] = useState(false),
    [removeLine, setRemoveLine] = useState<Line | null>(null),
    sentinel = useRef<HTMLDivElement>(null),
    offset = useRef(0),
    cursor = useRef<string | null>(null),
    fetching = useRef(false),
    request = useRef<AbortController | null>(null);
  useEffect(() => {
    setChosen(new Set());
    setBulkOpen(false);
  }, [selected.id, query, cardType, creatureType, manaValue, physicalLang, finish, condition, availableOnly, drilldown]);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery(query.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [query]);
  useEffect(() => {
    setFilterOptions(null);
    void fetch(
      allCards
        ? '/api/inventory/card-filters'
        : `/api/spaces/${selected.id}/card-filters`,
    )
      .then((r) => (r.ok ? r.json() : null))
      .then(
        (data) =>
          data &&
          setFilterOptions(
            data as FilterOptions,
          ),
      );
  }, [selected.id]);
  useEffect(() => {
    setView(profile.default_view || 'list');
    setBinderColumns(profile.binder_columns || 5);
  }, [profile.default_view, profile.binder_columns]);
  async function page(reset = false) {
    if (!reset && (fetching.current || !hasMore)) return;
    if (reset) request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    fetching.current = true;
    reset ? setLoading(true) : setLoadingMore(true);
    const next = reset ? 0 : offset.current;
    try {
      const params = new URLSearchParams({
        limit: String(PAGE_SIZE),
        sort_by: sort,
        sort_direction: direction,
      });
      const cursorPaging = sort === 'default';
      if (cursorPaging) {
        params.set('paging', 'cursor');
        if (!reset && cursor.current) params.set('cursor', cursor.current);
      } else params.set('offset', String(next));
      if (!allCards) params.set('space_id', selected.id);
      if (profile.card_language !== 'original')
        params.set('display_lang', profile.card_language);
      if (debouncedQuery) params.set('q', debouncedQuery);
      if (cardType) params.set('card_type', cardType);
      if (cardType === 'creature' && creatureType)
        params.set('creature_type', creatureType);
      if (manaValue) params.set('cmc', manaValue);
      if (physicalLang) params.set('physical_lang', physicalLang);
      if (finish) params.set('finish', finish);
      if (condition) params.set('condition', condition);
      if (availableOnly) params.set('available_only', 'true');
      if (drilldown) {
        params.set('facet', drilldown.facet);
        params.set('facet_value', drilldown.value);
      }
      const r = await fetch(`/api/inventory/grouped?${params}`, {
        signal: controller.signal,
      });
      if (!r.ok) throw Error('Impossible de charger les cartes. Réessayez.');
      const result = (await r.json()) as Line[] | { items: Line[]; next_cursor: string | null };
      const data = Array.isArray(result) ? result : result.items;
      if (controller.signal.aborted) return;
      setStockError('');
      setLines((current) =>
        reset
          ? data
          : [
              ...current,
              ...data.filter(
                (item) => !current.some((old) => old.id === item.id),
              ),
            ],
      );
      offset.current = next + data.length;
      cursor.current = Array.isArray(result) ? null : result.next_cursor;
      setHasMore(Array.isArray(result) ? data.length === PAGE_SIZE : !!result.next_cursor);
    } catch (error) {
      if (!controller.signal.aborted)
        setStockError(
          error instanceof Error ? error.message : 'Chargement impossible.',
        );
    } finally {
      if (request.current === controller) {
        fetching.current = false;
        setLoading(false);
        setLoadingMore(false);
      }
    }
  }
  useEffect(() => {
    offset.current = 0;
    setHasMore(true);
    void page(true);
    return () => request.current?.abort();
  }, [
    selected.id,
    profile.card_language,
    profile.valuation_method,
    debouncedQuery,
    cardType,
    creatureType,
    manaValue,
    physicalLang,
    finish,
    condition,
    availableOnly,
    drilldown,
    filterOptions,
    sort,
    direction,
  ]);
  useEffect(() => {
    const node = sentinel.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) void page(false);
      },
      { rootMargin: '500px 0px' },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [hasMore, lines.length, loading, sort, direction]);
  function changeView(next: 'list' | 'binder') {
    setView(next);
  }
  function changeColumns(value: number) {
    setBinderColumns(value);
  }
  async function openDetail(line: Line) {
    setDetailLine(line);
    setDetail(null);
    setDetailLoading(true);
    try {
      const r = await fetch(
        `/api/catalog/${line.printing_id}${profile.card_language !== 'original' ? `?display_lang=${profile.card_language}` : ''}`,
        { cache: 'no-store' },
      );
      if (r.ok) {
        const details: Detail = await r.json();
        setDetail(details);
        if (details.price_recovered) await Promise.all([page(true), refreshVault()]);
      }
    } finally {
      setDetailLoading(false);
    }
  }
  function choosePrinting(group: Line, printingId: string) {
    const values = { ...preferredPrintings };
    if (printingId) values[group.id] = printingId;
    else delete values[group.id];
    setPrintingChoices({ key: printingKey, values });
    try {
      localStorage.setItem(printingKey, JSON.stringify(values));
    } catch {
      // Keep the selection usable for this visit when storage is unavailable.
    }
    const original = lines.find((line) => line.id === group.id) ?? group;
    void openDetail(withPrinting(original, original.variants?.find((variant) => variant.printing_id === printingId)));
  }
  async function changeQuantity(line: Line, quantity: number) {
    if (quantity < 1) {
      setRemoveLine(line);
      return;
    }
    const r = await fetch(`/api/inventory/${line.id}`, {
      method: 'PATCH',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ quantity }),
    });
    if (!r.ok) {
      const data = (await r.json().catch(() => ({}))) as { detail?: unknown };
      toast.add({ type: 'error', title: typeof data.detail === 'string' ? data.detail : 'Modification refusée.' });
      return;
    }
    setStockError('');
    if (r.ok) {
      toast.add({ type: 'success', title: 'Quantité mise à jour' });
      setDetailLine(null);
      setDetail(null);
      await page(true);
      await refreshVault();
    }
  }
  async function confirmRemove() {
    if (!removeLine) return;
    const r = await fetch(`/api/inventory/${removeLine.id}`, {
      method: 'DELETE',
    });
    if (!r.ok) {
      const data = (await r.json().catch(() => ({}))) as { detail?: unknown };
      toast.add({ type: 'error', title: typeof data.detail === 'string' ? data.detail : 'Retrait refusé.' });
      setRemoveLine(null);
      return;
    }
    setStockError('');
    if (r.ok) {
      toast.add({ type: 'success', title: 'Carte retirée de la collection' });
      setDetailLine(null);
      setDetail(null);
      setRemoveLine(null);
      await page(true);
      await refreshVault();
    }
  }
  const renderCard = (line: Line) => {
    const price = line.priced_quantity === 0 || line.unit_price == null
      ? 'Sans prix'
      : euro(line.total_value ?? Number(line.unit_price) * line.quantity);
    return view === 'list' ? (
      <article
        className={
          'collection-list-card ' +
          (selecting ? 'selection-mode ' : '') +
          (chosen.has(line.id) ? 'is-selected' : '')
        }
        role={selecting ? 'button' : undefined}
        tabIndex={selecting ? 0 : undefined}
        aria-pressed={selecting ? chosen.has(line.id) : undefined}
        onKeyDown={(e) => {
          if (selecting && (e.key === 'Enter' || e.key === ' ')) {
            e.preventDefault();
            toggleChoice(line.id);
          }
        }}
        key={line.id}
        onClick={() => (selecting ? toggleChoice(line.id) : openDetail(line))}
      >
        {selecting && (
          <span className="selection-mark" aria-hidden="true">
            {chosen.has(line.id) ? '✓' : ''}
          </span>
        )}
        {line.image_uri ? (
          <>
            <img src={line.image_uri} alt="" />
            {!selecting && <span className="card-hover-preview" aria-hidden="true">
              <img src={line.image_uri} alt="" loading="lazy" />
            </span>}
          </>
        ) : (
          <div className="image-missing" />
        )}
        <div>
          <h3>{selecting ? line.name : <button className="card-title-button" onClick={(event) => {
            event.stopPropagation();
            openDetail(line);
          }}>{line.name}</button>}</h3>
          <div className="card-stock-badges">
            <span>{line.quantity} total</span>
            <span>{line.reserved_quantity || 0} en deck</span>
            <span>{line.available_quantity ?? line.quantity} disponible(s)</span>
          </div>
        </div>
        <strong>
          {price}
        </strong>
      </article>
    ) : (
      <article
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (
            e.target === e.currentTarget &&
            (e.key === 'Enter' || e.key === ' ')
          ) {
            e.preventDefault();
            selecting ? toggleChoice(line.id) : openDetail(line);
          }
        }}
        className={
          'binder-pocket ' +
          (selecting ? 'selection-mode ' : '') +
          (chosen.has(line.id) ? 'is-selected' : '')
        }
        aria-pressed={selecting ? chosen.has(line.id) : undefined}
        key={line.id}
        onClick={() => (selecting ? toggleChoice(line.id) : openDetail(line))}
      >
        {selecting && (
          <span className="selection-mark" aria-hidden="true">
            {chosen.has(line.id) ? '✓' : ''}
          </span>
        )}
        {line.image_uri ? (
          <img src={line.image_uri} alt={line.name} />
        ) : (
          <div className="image-missing" />
        )}
        <span>
          <b>{line.name}</b>
          <small>{line.set_code} · N° {line.collector_number}</small>
          <b aria-label={`Valeur estimée ${price}`}>{price}</b>
          <small>
            {line.variant_count || 1} édition(s) · {line.quantity} total ·{' '}
            {line.available_quantity ?? line.quantity} disponible(s)
          </small>
        </span>
        {line.quantity > 1 && <em>×{line.quantity}</em>}
      </article>
    );
  };
  const hasFilters = Boolean(query || cardType || creatureType || manaValue || physicalLang || finish || condition || availableOnly || drilldown);
  function card(line: Line) {
    line = withPrinting(line, line.variants?.find((variant) => variant.printing_id === preferredPrintings[line.id]));
    const entry = renderCard(line);
    if (selecting) return entry;
    const variant = line.variants?.length === 1 ? line.variants[0] : null;
    return <CardContextActions key={line.id} actions={[
      { label: 'Voir la fiche', run: () => void openDetail(line) },
      { label: variant ? 'Modifier ou déplacer' : 'Choisir une édition à modifier',
        run: () => { if (variant) setEditing(variant); else void openDetail(line); } },
      { label: 'Sélectionner cette carte', run: () => { setSelecting(true); setChosen(new Set([line.id])); } },
    ]}>{entry}</CardContextActions>;
  }
  const detailPrintings = [...new Map(detailLine?.variants?.map((variant) => [variant.printing_id, variant])).values()];
  return (
    <div className="content live-view collection-detail">
      {stockError && (
        <p role="alert" className="inline-notice error">
          {stockError}
        </p>
      )}
      {bulkOpen && (
        <BulkInventoryEditor
          ids={lines.filter((line) => chosen.has(line.id)).flatMap(exactIds)}
          onClose={() => setBulkOpen(false)}
          onSaved={async () => {
            setChosen(new Set());
            setSelecting(false);
            await page(true);
            await refreshVault();
            toast.add({ type: 'success', title: 'Sélection mise à jour.' });
          }}
        />
      )}
      <Dialog open={deckBulkOpen} onOpenChange={setDeckBulkOpen}>
        <DialogContent className="vault-dialog bulk-deck-dialog">
          <DialogHeader>
            <DialogTitle>
              {deckBulkScope === 'collection'
                ? 'Affecter toute la collection à un deck'
                : 'Affecter la sélection à un deck'}
            </DialogTitle>
            <DialogDescription>
              Tous les exemplaires disponibles de chaque carte {deckBulkScope === 'collection' ? 'de cette collection' : 'sélectionnée'} seront
              réservés dans le deck, avec leur édition, langue, finition et état.
              L’opération entière est annulée si le stock change entre-temps.
            </DialogDescription>
          </DialogHeader>
          <div className="dialog-form">
            <label>
              Deck
              <select value={deckId} onChange={(event) => setDeckId(event.target.value)}>
                <option value="">Choisir un deck</option>
                {decks.map((deck) => (
                  <option key={deck.id} value={deck.id}>{deck.name}</option>
                ))}
              </select>
            </label>
            {deckBulkScope === 'selection' && <p>
              {selectedInventoryItems().length} variante(s) physique(s) ·{' '}
              {selectedInventoryItems().reduce((sum, item) => sum + item.quantity, 0)}{' '}
              exemplaire(s) à affecter.
            </p>}
            {deckBulkScope === 'collection' && (
              <p>Le serveur reprendra toutes les variantes et quantités disponibles, y compris celles qui ne sont pas encore chargées à l’écran.</p>
            )}
            {deckBulkScope === 'selection' && unavailableSelectedCards() > 0 && (
              <p className="inline-notice error">
                {unavailableSelectedCards()} carte(s) sélectionnée(s) ne disposent
                plus d’exemplaire libre. Retirez-les de la sélection avant de continuer.
              </p>
            )}
            {!decks.length && !deckError && <p>Aucun deck disponible.</p>}
            {deckError && <p className="inline-notice error" role="alert">{deckError}</p>}
          </div>
          <DialogFooter>
            <button className="dialog-secondary" onClick={() => setDeckBulkOpen(false)} disabled={deckBusy}>
              <X /> Annuler
            </button>
            <button className="primary" onClick={addSelectionToDeck} disabled={deckBusy || !deckId || (deckBulkScope === 'selection' && (!selectedInventoryItems().length || unavailableSelectedCards() > 0))}>
              {deckBusy ? <LoaderCircle className="spin" /> : <Layers3 />}
              Affecter au deck
            </button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {editing && (
        <InventoryEditor
          key={editing.id}
          line={editing}
          onClose={() => setEditing(null)}
          onSaved={async () => {
            setDetailLine(null);
            setDetail(null);
            await page(true);
            await refreshVault();
          }}
        />
      )}
      <div className="page-head">
        <div>
          <button className="back-button" onClick={onBack}>
            <ArrowLeft />
            Toutes les collections
          </button>
          <span>COLLECTION</span>
          <h2>{selected.name}</h2>
          <p>
            {selected.note ||
              `${selected.unique_cards} cartes uniques sur ${selected.total_cards} exemplaires`}
          </p>
        </div>
        <div className="head-actions">
          {allCards ? (
            <a className="primary" href="/api/export/inventory.csv">
              <Download /> Exporter CSV
            </a>
          ) : (
            <ScopedExport kind="collections" id={selected.id} />
          )}
          <button
            hidden={allCards}
            className="primary"
            onClick={() => scanInto(selected.id, selected.name)}
          >
            <Camera />
            Scanner ici
          </button>
          <button hidden={allCards} onClick={onEdit}>
            <Edit3 />
            Modifier
          </button>
          {!allCards && (
            <button className="danger" onClick={onDeleteCollection}>
              <Trash2 />
              Supprimer
            </button>
          )}
        </div>
      </div>
      {!allCards && <ResourceTags key={selected.id} kind="collections" id={selected.id} />}
      <section className="collection-detail-stats">
        <div>
          <span>CARTES UNIQUES</span>
          <b>{selected.unique_cards.toLocaleString('fr')}</b>
        </div>
        <div>
          <span>EXEMPLAIRES</span>
          <b>{selected.total_cards.toLocaleString('fr')}</b>
        </div>
        <div>
          <span>VALEUR ESTIMÉE</span>
          <b>{euro(selected.total_value)}</b>
        </div>
      </section>
      <PriceHistory
        title="Historique de la valeur"
        url={allCards ? '/api/history/value' : `/api/history/value?space_id=${selected.id}`}
      />
      <div className="collection-filters">
        {drilldown && <div className="inventory-drilldown"><span>{drilldownLabel(drilldown)}</span><button type="button" className="dialog-secondary" onClick={clearDrilldown}><X /> Quitter ce filtre</button></div>}
        <label className="collection-search">
          <Search />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Rechercher dans cette collection…"
          />
          {query && (
            <button onClick={() => setQuery('')} aria-label="Effacer">
              <X />
            </button>
          )}
        </label>
        <div className="card-type-filters">
          <button
            className={!cardType ? 'active' : ''}
            onClick={() => {
              setCardType('');
              setCreatureType('');
            }}
          >
            <Layers3 /> Tous
          </button>
          <button
            className={cardType === 'creature' ? 'active' : ''}
            onClick={() => setCardType('creature')}
          >
            <PawPrint /> Créatures
          </button>
          <button
            className={cardType === 'sorcery' ? 'active' : ''}
            onClick={() => {
              setCardType('sorcery');
              setCreatureType('');
            }}
          >
            <WandSparkles /> Rituels
          </button>
          <button
            className={cardType === 'instant' ? 'active' : ''}
            onClick={() => {
              setCardType('instant');
              setCreatureType('');
            }}
          >
            <Zap /> Éphémères
          </button>
          <button
            className={cardType === 'enchantment' ? 'active' : ''}
            onClick={() => {
              setCardType('enchantment');
              setCreatureType('');
            }}
          >
            <Sparkles /> Enchantements
          </button>
        </div>
        <div className="collection-filter-selects">
          <SlidersHorizontal />
          {cardType === 'creature' && (
            <select
              value={creatureType}
              onChange={(e) => setCreatureType(e.target.value)}
              disabled={!filterOptions}
            >
              <option value="">Tous les types de créature</option>
              {filterOptions?.creature_types.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>
          )}
          <select
            value={manaValue}
            onChange={(e) => setManaValue(e.target.value)}
            disabled={!filterOptions}
          >
            <option value="">Toutes les valeurs de mana</option>
            {filterOptions?.mana_values.map((value) => (
              <option key={value} value={value}>
                Valeur de mana : {value}
              </option>
            ))}
          </select>
          {(query || cardType || creatureType || manaValue || physicalLang || finish || condition || availableOnly) && (
            <button
              className="clear-filters"
              onClick={() => {
                setQuery('');
                setCardType('');
                setCreatureType('');
                setManaValue('');
                setPhysicalLang('');
                setFinish('');
                setCondition('');
                setAvailableOnly('');
              }}
            >
              <X />
              Réinitialiser
            </button>
          )}
        </div>
        <div className="card-sort inventory-physical-filters">
          {([
            ['Langue physique', physicalLang, setPhysicalLang, filterOptions?.languages, languageLabels],
            ['Finition', finish, setFinish, filterOptions?.finishes, finishLabels],
            ['État', condition, setCondition, filterOptions?.conditions, conditionLabels],
          ] as const).map(([caption, value, change, options, labels]) => (
            <label key={caption}>{caption}<select value={value} onChange={(event) => change(event.target.value)}>
              <option value="">Tous</option>
              {[...new Set([...(options ?? []), ...(value ? [value] : [])])].map((option) => <option key={option} value={option}>{labels[option] ?? option.toUpperCase()}</option>)}
            </select></label>
          ))}
          <label><input type="checkbox" checked={!!availableOnly} onChange={(event) => setAvailableOnly(event.target.checked ? 'true' : '')} /> Disponibles uniquement</label>
        </div>
      </div>
      <div className="collection-action-groups">
        <section className="collection-action-panel" aria-labelledby="collection-actions-title">
          <div className="collection-action-heading">
            <h3 id="collection-actions-title"><BookOpen /> Gestion de collection</h3>
            {selecting && <span aria-live="polite">{chosen.size} sélectionnée(s) · maximum 500</span>}
          </div>
          <div className="collection-action-buttons">
            <button className="dialog-secondary" aria-pressed={selecting} onClick={() => {
              setSelecting(!selecting);
              setChosen(new Set());
            }}>
              {selecting ? <X /> : <ListChecks />}
              {selecting ? 'Terminer la sélection' : 'Sélectionner des cartes'}
            </button>
            {selecting && <>
              <button className="dialog-secondary" disabled={loading || !lines.length}
                onClick={() => setChosen(new Set(lines.slice(0, 500).map((line) => line.id)))}>
                <ListChecks /> Cartes chargées ({Math.min(lines.length, 500)})
              </button>
              <button className="dialog-secondary" disabled={!chosen.size} onClick={() => setChosen(new Set())}>
                <ListX /> Tout désélectionner
              </button>
              <button className="dialog-secondary bulk-move-action" disabled={!chosen.size} onClick={() => setBulkOpen(true)}>
                <MoveRight /> Modifier / déplacer ({chosen.size})
              </button>
            </>}
          </div>
        </section>
        {(!allCards || selecting) && (
          <section className="collection-action-panel collection-deck-actions" aria-labelledby="collection-deck-actions-title">
            <div className="collection-action-heading"><h3 id="collection-deck-actions-title"><Layers3 /> Attribution à un deck</h3></div>
            <div className="collection-action-buttons">
              {!allCards && <button className="dialog-secondary" onClick={() => openDeckBulk('collection')}>
                <Layers3 /> Affecter toute la collection
              </button>}
              {selecting && <button className="primary" disabled={!chosen.size} onClick={() => openDeckBulk('selection')}>
                <Layers3 /> Affecter la sélection ({chosen.size})
              </button>}
            </div>
          </section>
        )}
      </div>
      <div className="collection-viewbar">
        <span>{lines.length.toLocaleString('fr')} chargée(s)</span>
        <div className="collection-view-controls">
          <CardSort
            value={sort}
            direction={direction}
            onChange={setSort}
            onDirection={setDirection}
          />
          {view === 'binder' && (
            <label className="binder-density">
              <span>{binderColumns} par ligne</span>
              <input
                aria-label="Nombre de vignettes par ligne"
                type="range"
                min="2"
                max="8"
                step="1"
                value={binderColumns}
                onChange={(e) => changeColumns(Number(e.target.value))}
              />
            </label>
          )}
          <div className="view-switch">
            <button
              className={view === 'list' ? 'active' : ''}
              onClick={() => changeView('list')}
            >
              <LayoutList />
              Liste
            </button>
            <button
              className={view === 'binder' ? 'active' : ''}
              onClick={() => changeView('binder')}
            >
              <Grid2X2 />
              Classeur
            </button>
          </div>
        </div>
      </div>
      {loading ? (
        <div className="live-empty">
          <LoaderCircle className="spin" />
          <p>Chargement de la collection…</p>
        </div>
      ) : lines.length ? (
        <>
          <section
            className={
              view === 'list'
                ? 'inventory-grid collection-card-list'
                : 'binder-grid'
            }
            style={
              view === 'binder'
                ? ({ '--binder-columns': binderColumns } as CSSProperties)
                : undefined
            }
          >
            {lines.map(card)}
          </section>
          <div ref={sentinel} className="infinite-sentinel">
            {loadingMore ? (
              <>
                <LoaderCircle className="spin" />
                Chargement des cartes suivantes…
              </>
            ) : hasMore ? (
              'Faites défiler pour charger la suite'
            ) : (
              `Toutes les cartes sont affichées (${lines.length})`
            )}
          </div>
        </>
      ) : (
        <div className="live-empty">
          <BookOpen />
          <h3>
            {hasFilters
              ? 'Aucune carte ne correspond'
              : 'Cette collection est vide'}
          </h3>
          <p>
            {hasFilters
              ? 'Modifiez ou réinitialisez les filtres pour afficher d’autres cartes.'
              : 'Ajoutez une carte ou lancez le scanner ciblé.'}
          </p>
          {!allCards &&
            !hasFilters && (
              <button
                className="primary"
                onClick={() => scanInto(selected.id, selected.name)}
              >
                <Camera />
                Scanner dans {selected.name}
              </button>
            )}
        </div>
      )}
      <Dialog
        open={detailLine !== null}
        onOpenChange={(open) => {
          if (!open) {
            setDetailLine(null);
            setDetail(null);
          }
        }}
      >
        <DialogContent className="vault-dialog card-detail-dialog">
          <DialogHeader>
            <DialogTitle>{detailLine?.name}</DialogTitle>
            <DialogDescription>
              {detailLine?.variant_count || 1} édition(s) possédée(s) ·{' '}
              {detailLine?.quantity || 0} exemplaire(s)
            </DialogDescription>
          </DialogHeader>
          {detailLine && detailPrintings.length > 1 && (
            <div className="card-sort">
              <label>Édition affichée dans la collection
                <select
                  disabled={detailLoading}
                  value={detailPrintings.some((printing) => printing.printing_id === preferredPrintings[detailLine.id]) ? preferredPrintings[detailLine.id] : ''}
                  onChange={(event) => choosePrinting(detailLine, event.target.value)}
                >
                  <option value="">Automatique</option>
                  {detailPrintings.map((printing) => (
                    <option key={printing.printing_id} value={printing.printing_id}>
                      {printing.set_code.toUpperCase()} · N° {printing.collector_number} · {printing.lang.toUpperCase()}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}
          {detailLoading ? (
            <div className="card-detail-loading">
              <LoaderCircle className="spin" />
              Chargement des informations…
            </div>
          ) : (
            detailLine && (
              <div className="card-detail-layout">
                <div className="card-detail-art">
                  {detailLine.image_uri ? (
                    <img src={detailLine.image_uri} alt={detailLine.name} />
                  ) : (
                    <div className="image-missing" />
                  )}
                  <div>
                    <b>{detailLine.quantity} exemplaire(s) au total</b>
                    <span>{detailLine.variant_count || 1} édition(s)</span>
                    <span>
                      {detailLine.reserved_quantity || 0} dans des decks
                    </span>
                    <span>
                      {detailLine.available_quantity ?? detailLine.quantity}{' '}
                      disponible(s)
                    </span>
                  </div>
                </div>
                <div className="card-detail-data">
                  <section>
                    <h3>
                      {detail?.english_name &&
                      detail.english_name !== detail.name
                        ? `${detail.name} (${detail.english_name})`
                        : detail?.name || detailLine.name}
                    </h3>
                    {detail?.mana_cost && (
                      <strong className="mana-cost">
                        <ManaText text={detail.mana_cost} />
                      </strong>
                    )}
                    <p className="type-line">
                      {detail?.type_line || 'Type non disponible'}
                    </p>
                    {detail?.oracle_text && (
                      <p className="oracle-text">
                        <ManaText text={detail.oracle_text} />
                      </p>
                    )}
                    {detail?.flavor_text && (
                      <blockquote>{detail.flavor_text}</blockquote>
                    )}
                  </section>
                  <dl>
                    <div>
                      <dt>Extension</dt>
                      <dd>
                        {detail?.set_name || detailLine.set_code} (
                        {detailLine.set_code})
                      </dd>
                    </div>
                    <div>
                      <dt>Numéro</dt>
                      <dd>{detailLine.collector_number}</dd>
                    </div>
                    <div>
                      <dt>Rareté</dt>
                      <dd>{detail?.rarity ? label(detail.rarity) : '—'}</dd>
                    </div>
                    <div>
                      <dt>Artiste</dt>
                      <dd>{detail?.artist || '—'}</dd>
                    </div>
                    <div>
                      <dt>Parution</dt>
                      <dd>{detail?.released_at || '—'}</dd>
                    </div>
                    <div>
                      <dt>Langue</dt>
                      <dd>{detailLine.lang.toUpperCase()}</dd>
                    </div>
                    {detail?.power && (
                      <div>
                        <dt>Force / endurance</dt>
                        <dd>
                          {detail.power} / {detail.toughness}
                        </dd>
                      </div>
                    )}
                    {detail?.loyalty && (
                      <div>
                        <dt>Loyauté</dt>
                        <dd>{detail.loyalty}</dd>
                      </div>
                    )}
                    <div>
                      <dt>Prix Scryfall normal</dt>
                      <dd>
                        {detail?.price_eur ? euro(detail.price_eur) : '—'}
                      </dd>
                    </div>
                    <div>
                      <dt>Prix Scryfall foil</dt>
                      <dd>
                        {detail?.price_eur_foil
                          ? euro(detail.price_eur_foil)
                          : '—'}
                      </dd>
                    </div>
                  </dl>
                  {detail?.legalities && (
                    <section className="legalities">
                      <h4>Légalités</h4>
                      <div>
                        {Object.entries(detail.legalities).map(
                          ([format, status]) => (
                            <span className={status} key={format}>
                              {label(format)} · {label(status)}
                            </span>
                          ),
                        )}
                      </div>
                    </section>
                  )}
                  {detail?.scryfall_uri && (
                    <a
                      className="dialog-secondary card-external"
                      href={detail.scryfall_uri}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Voir la fiche Scryfall
                    </a>
                  )}
                  <section className="owned-printings">
                    <h4>Mes éditions et exemplaires</h4>
                    <div>
                      {(detailLine.variants?.length
                        ? detailLine.variants
                        : [detailLine]
                      ).map((variant) => (
                        <article key={variant.id} className="owned-printing">
                          {variant.image_uri ? (
                            <img src={variant.image_uri} alt="" />
                          ) : (
                            <span className="image-missing" />
                          )}
                          <div>
                            <b>
                              {variant.set_code.toUpperCase()} · N°{' '}
                              {variant.collector_number}
                            </b>
                            <small>
                              {variant.space_name} ·{' '}
                              {variant.lang.toUpperCase()} ·{' '}
                              {label(variant.finish)} ·{' '}
                              {label(variant.condition)}
                            </small>
                            <small>
                              {variant.quantity} total ·{' '}
                              {variant.reserved_quantity || 0} en deck ·{' '}
                              {variant.available_quantity ?? variant.quantity}{' '}
                              disponible(s)
                            </small>
                            <small>
                              Estimation par exemplaire · {variant.unit_price == null ? 'Sans prix' : euro(variant.unit_price)}
                            </small>
                            {variant.manual_price != null && (
                              <small>Prix manuel par exemplaire · {euro(variant.manual_price)}</small>
                            )}
                            <PriceHistory title="Historique des prix Scryfall" url={`/api/history/price/${variant.printing_id}`} market />
                            <CollectionStock
                              line={variant}
                              allowAdd
                              onSaved={async () => {
                                setDetailLine(null);
                                setDetail(null);
                                await page(true);
                                await refreshVault();
                              }}
                            />
                          </div>
                          <div className="owned-printing-actions">
                            <button
                              className="dialog-secondary"
                              onClick={() => setEditing(variant)}
                            >
                              <Edit3 /> Modifier
                            </button>
                            <button
                              className="dialog-secondary"
                              aria-label="Retirer un exemplaire"
                              onClick={() =>
                                changeQuantity(variant, variant.quantity - 1)
                              }
                            >
                              <Minus />
                            </button>
                            <button
                              className="primary"
                              aria-label="Ajouter un exemplaire"
                              onClick={() =>
                                changeQuantity(variant, variant.quantity + 1)
                              }
                            >
                              <Plus />
                            </button>
                          </div>
                        </article>
                      ))}
                    </div>
                  </section>
                </div>
              </div>
            )
          )}
        </DialogContent>
      </Dialog>
      <Dialog
        open={removeLine !== null}
        onOpenChange={(open) => !open && setRemoveLine(null)}
      >
        <DialogContent className="vault-dialog">
          <DialogHeader>
            <DialogTitle>Retirer « {removeLine?.name} » ?</DialogTitle>
            <DialogDescription>
              Cette impression sera entièrement retirée de la collection.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <button
              className="dialog-secondary"
              onClick={() => setRemoveLine(null)}
            >
              <X /> Annuler
            </button>
            <button className="danger" onClick={confirmRemove}>
              <Trash2 />
              Retirer
            </button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {dialogs}
    </div>
  );
}
