'use client';
import { useViewPreference } from './use-view-preference';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { CardSort } from './card-sort';
import { CardContextActions } from './card-context-actions';
import { sortCards, type CardSortKey } from '@/lib/card-sort';
import { toast } from './ui/toast';
import {
  Plus,
  Minus,
  Grid2X2,
  LayoutList,
  LoaderCircle,
  Search,
  Trash2,
} from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { DeckValue, DeckCardValue } from './deck-values';
import { DeckStatistics } from './deck-statistics';
import { ManaText } from './mana-text';
import { PriceHistory } from './price-history';
import { PrintingReplacement } from './printing-replacement';
import { DeckAnalysis } from './deck-analysis';
import { useVault } from './vault-data';
import { filterDeck, type DeckCardData } from '@/lib/deck-filter';
import { CARD_TYPES, primaryType } from '@/lib/deck-statistics';

type Detail = {
  name: string;
  mana_cost?: string;
  type_line?: string;
  oracle_text?: string;
  flavor_text?: string;
  power?: string;
  toughness?: string;
  loyalty?: string;
  rarity?: string;
  artist?: string;
  set_name?: string;
  released_at?: string;
  price_eur?: string | null;
  price_eur_foil?: string | null;
  legalities?: Record<string, string>;
  scryfall_uri?: string;
};
const euro = (value?: string | null) =>
  value == null
    ? '—'
    : Number(value).toLocaleString('fr-FR', {
        style: 'currency',
        currency: 'EUR',
      });
export function DeckCards({
  cards,
  loading,
  onChange,
  onRemove,
  deckId,
  onPrintingReplaced,
}: {
  cards: DeckCardData[];
  loading: boolean;
  onChange: (card: DeckCardData, quantity: number) => Promise<void>;
  onRemove: (card: DeckCardData) => Promise<void>;
  deckId?: string;
  onPrintingReplaced?: () => void;
}) {
  const { profile } = useVault();
  const preferenceScope = JSON.stringify([profile.username, 'deck', deckId]);
  const [sort, setSort] = useViewPreference<CardSortKey>(preferenceScope, "sort", 'default'),
    [direction, setDirection] = useViewPreference<'asc' | 'desc'>(preferenceScope, "direction", 'asc');
  const [query, setQuery] = useViewPreference(preferenceScope, "query", ''),
    [type, setType] = useViewPreference(preferenceScope, "type", ''),
    [subtype, setSubtype] = useViewPreference(preferenceScope, "subtype", ''),
    [mana, setMana] = useViewPreference(preferenceScope, "mana", ''),
    [view, setView] = useState<'grouped' | 'list' | 'binder'>('binder'),
    [columns, setColumns] = useState(4),
    [visible, setVisible] = useState(40);
  const [active, setActive] = useState<string | null>(null),
    [detail, setDetail] = useState<Detail | null>(null),
    [detailLoading, setDetailLoading] = useState(false),
    [detailError, setDetailError] = useState(''),
    [remove, setRemove] = useState<DeckCardData | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const sentinel = useRef<HTMLDivElement>(null);
  const filtered = sortCards(
      filterDeck(cards, query, type, subtype, mana),
      sort,
      direction,
    ),
    card = cards.find((c) => c.id === active);
  const subtypes = [
    ...new Set(
      cards
        .filter((c) => (c.type_line || '').includes('Creature'))
        .flatMap((c) => c.creature_types || []),
    ),
  ].sort();
  const manaValues = [
    ...new Set(cards.flatMap((c) => (c.cmc == null ? [] : [c.cmc]))),
  ].sort((a, b) => a - b);
  useEffect(() => {
    setColumns(profile.binder_columns || 5);
  }, [profile.binder_columns]);
  useEffect(
    () => setVisible(40),
    [query, type, subtype, mana, sort, direction],
  );
  useEffect(() => {
    const node = sentinel.current;
    if (!node || visible >= filtered.length) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) setVisible((n) => n + 40);
      },
      { rootMargin: '300px' },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [visible, filtered.length, loading]);
  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setDetail(null);
    setDetailError('');
    setDetailLoading(true);
    fetch(
      `/api/catalog/${active}${profile.card_language !== 'original' ? `?display_lang=${profile.card_language}` : ''}`,
      { signal: controller.signal },
    )
      .then(async (response) => {
        if (!response.ok)
          throw Error('La fiche est indisponible. Fermez-la puis réessayez.');
        return (await response.json()) as Detail;
      })
      .then(setDetail)
      .catch((error) => {
        if (!controller.signal.aborted)
          setDetailError(
            error instanceof Error ? error.message : 'Fiche indisponible',
          );
      })
      .finally(() => {
        if (!controller.signal.aborted) setDetailLoading(false);
      });
    return () => controller.abort();
  }, [active, profile.card_language]);
  async function quantity(item: DeckCardData, n: number) {
    if (n < 1) {
      setRemove(item);
      return;
    }
    setBusy(true);
    setError('');
    try {
      await onChange(item, n);
    } catch (error) {
      toast.add({
        type: 'error',
        title:
          error instanceof Error ? error.message : 'Modification impossible',
        timeout: 6000,
      });
    } finally {
      setBusy(false);
    }
  }
  async function confirmRemove() {
    if (!remove) return;
    setBusy(true);
    setError('');
    try {
      await onRemove(remove);
      if (active === remove.id) setActive(null);
      setRemove(null);
    } catch (error) {
      toast.add({
        type: 'error',
        title:
          error instanceof Error ? error.message : 'Suppression impossible',
        timeout: 6000,
      });
    } finally {
      setBusy(false);
    }
  }
  const controls = (item: DeckCardData) => (
    <div className="quantity-control deck-quantity">
      <button
        disabled={busy || loading}
        aria-label={`Retirer un exemplaire de ${item.name}`}
        onClick={() => quantity(item, item.quantity - 1)}
      >
        <Minus aria-hidden="true" />
      </button>
      <b>{item.quantity}</b>
      <button
        disabled={busy || loading || item.quantity >= 1000}
        aria-label={`Ajouter un exemplaire de ${item.name}`}
        onClick={() => quantity(item, item.quantity + 1)}
      >
        <Plus aria-hidden="true" />
      </button>
      <button
        className="line-trash"
        disabled={busy || loading}
        aria-label={`Retirer ${item.name} du deck`}
        onClick={() => setRemove(item)}
      >
        <Trash2 />
      </button>
    </div>
  );
  const entry = (item: DeckCardData) => (
    <CardContextActions key={item.id} actions={[
      { label: 'Voir la fiche', run: () => setActive(item.id) },
      { label: 'Ajouter un exemplaire', run: () => void quantity(item, item.quantity + 1), disabled: busy || loading || item.quantity >= 1000 },
      { label: 'Retirer un exemplaire', run: () => void quantity(item, item.quantity - 1), disabled: busy || loading },
      { label: 'Retirer la carte du deck', run: () => setRemove(item), disabled: busy || loading, destructive: true },
    ]}>
    <article
      className={`deck-entry${item.inventory_missing ? ' deck-entry-missing' : ''}`}
    >
      <button
        className={view === 'binder' ? 'binder-pocket' : 'deck-entry-info'}
        onClick={() => setActive(item.id)}
      >
        {item.image_uri ? (
          <>
            <img src={item.image_uri} alt="" loading="lazy" />
            {view !== 'binder' && <span className="card-hover-preview" aria-hidden="true">
              <img src={item.image_uri} alt="" loading="lazy" />
            </span>}
          </>
        ) : (
          <span className="image-missing" />
        )}
        <span>
          <b>{item.name}</b>
          <small>
            {item.set_code} · {item.collector_number} ·{' '}
            {item.lang.toUpperCase()}
            {!!item.foil_quantity && <> · {item.foil_quantity} foil</>}
            {!!item.stock_variants?.length && (
              <> · {item.stock_variants.length} emplacement(s)</>
            )}
          </small>
          {item.inventory_missing && (
            <small className="deck-stock-missing">
              Absent dans la collection
              {!!item.missing_quantity && item.missing_quantity < item.quantity
                ? ` · ${item.missing_quantity} exemplaire(s) manquant(s)`
                : ''}
            </small>
          )}
        </span>
      </button>
      <DeckCardValue card={item} />
      {controls(item)}
    </article>
    </CardContextActions>
  );
  const shown = filtered.slice(0, visible),
    groupLabels = {
      ...Object.fromEntries(CARD_TYPES),
      other: 'Autres',
      unknown: 'Type non renseigné',
    } as Record<string, string>,
    groups = Object.entries(
      shown.reduce<Record<string, DeckCardData[]>>((result, item) => {
        const key = primaryType(item);
        (result[key] ??= []).push(item);
        return result;
      }, {}),
    ).sort(
      ([a], [b]) =>
        Object.keys(groupLabels).indexOf(a) -
        Object.keys(groupLabels).indexOf(b),
    );
  return (
    <section className="deck-browser">
      <DeckValue cards={cards} loading={loading} />
      <DeckStatistics cards={cards} loading={loading} />
      {deckId && !loading && cards.length > 0 && <DeckAnalysis cards={cards} deckId={deckId} />}
      <div className="collection-filters">
        <label className="collection-search">
          <Search />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Rechercher dans ce deck…"
            aria-label="Rechercher dans le deck"
          />
        </label>
        <div className="collection-filter-selects">
          <select
            aria-label="Type de carte"
            value={type}
            onChange={(e) => {
              setType(e.target.value);
              setSubtype('');
            }}
          >
            {[
              ['', 'Tous les types'],
              ['Creature', 'Créatures'],
              ['Sorcery', 'Rituels'],
              ['Instant', 'Éphémères'],
              ['Enchantment', 'Enchantements'],
              ['Artifact', 'Artefacts'],
              ['Land', 'Terrains'],
              ['Planeswalker', 'Planeswalkers'],
            ].map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          {type === 'Creature' && (
            <select
              aria-label="Type de créature"
              value={subtype}
              onChange={(e) => setSubtype(e.target.value)}
            >
              <option value="">Tous les types de créature</option>
              {subtypes.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          )}
          <select
            aria-label="Valeur de mana"
            value={mana}
            onChange={(e) => setMana(e.target.value)}
          >
            <option value="">Toutes les valeurs de mana</option>
            {manaValues.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
          {(query || type || subtype || mana) && (
            <button
              className="clear-filters"
              onClick={() => {
                setQuery('');
                setType('');
                setSubtype('');
                setMana('');
              }}
            >
              Réinitialiser
            </button>
          )}
        </div>
      </div>
      {cards.some((c) => !c.type_line) && (
        <p className="deck-data-note">
          Certains types ne sont pas encore renseignés : la prochaine
          actualisation du catalogue complétera les filtres.
        </p>
      )}
      <div className="collection-viewbar">
        <span>
          {filtered.reduce((n, c) => n + c.quantity, 0)} carte(s) ·{' '}
          {filtered.length} impression(s)
        </span>
        <div className="collection-view-controls">
          <CardSort
            value={sort}
            direction={direction}
            onChange={setSort}
            onDirection={setDirection}
          />
          {view === 'binder' && (
            <label className="binder-density">
              <span>{columns} par ligne</span>
              <input
                aria-label="Vignettes par ligne"
                type="range"
                min="2"
                max="8"
                value={columns}
                onChange={(e) => {
                  setColumns(Number(e.target.value));
                }}
              />
            </label>
          )}
          <div className="view-switch">
            {[
              ['grouped', 'Sections'],
              ['list', 'Liste'],
              ['binder', 'Classeur'],
            ].map(([value, label]) => (
              <button
                key={value}
                aria-label={label}
                aria-pressed={view === value}
                className={view === value ? 'active' : ''}
                onClick={() => setView(value as typeof view)}
              >
                {value === 'binder' ? <Grid2X2 /> : <LayoutList />}
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>
      {error && (
        <p role="alert" className="inline-notice error">
          {error}
        </p>
      )}
      {loading ? (
        <p className="live-empty">
          <LoaderCircle className="spin" />
          Chargement du deck…
        </p>
      ) : !filtered.length ? (
        <p className="live-empty">
          {cards.length
            ? 'Aucune carte ne correspond aux filtres.'
            : 'Deck vide : affectez une carte disponible depuis vos collections.'}
        </p>
      ) : view === 'grouped' ? (
        <div className="deck-sections">
          {groups.map(([key, items]) => (
            <section key={key} className="deck-type-section">
              <header>
                <h3>{groupLabels[key]}</h3>
                <span>
                  {items!.reduce((sum, item) => sum + item.quantity, 0)}{' '}
                  carte(s)
                </span>
              </header>
              <div className="deck-list-view">{items!.map(entry)}</div>
            </section>
          ))}
        </div>
      ) : (
        <div
          className={
            view === 'binder' ? 'binder-grid deck-binder' : 'deck-list-view'
          }
          style={{ '--binder-columns': columns } as CSSProperties}
        >
          {shown.map(entry)}
        </div>
      )}
      <div ref={sentinel} className="infinite-sentinel">
        {visible < filtered.length && (
          <button
            className="dialog-secondary"
            onClick={() => setVisible((n) => n + 40)}
          >
            Afficher les cartes suivantes
          </button>
        )}
      </div>
      <Dialog
        open={Boolean(card)}
        onOpenChange={(open) => {
          if (!open) setActive(null);
        }}
      >
        <DialogContent className="vault-dialog card-detail-dialog">
          <DialogHeader>
            <DialogTitle>{detail?.name || card?.name}</DialogTitle>
            <DialogDescription>
              {card?.set_code} · {card?.collector_number} · {card?.quantity}{' '}
              exemplaire(s) dans ce deck
              {!!card?.foil_quantity && <> · dont {card.foil_quantity} foil</>}
            </DialogDescription>
          </DialogHeader>
          {card && (
            <div className="card-detail-layout">
              <div className="card-detail-art">
                {card.image_uri && <img src={card.image_uri} alt={card.name} />}
              </div>
              <div className="card-detail-data">
                <DeckCardValue card={card} />
                <PriceHistory title="Historique des prix Scryfall" url={`/api/history/price/${card.id}`} market />
                {deckId && onPrintingReplaced && <PrintingReplacement
                  key={card.id} deckId={deckId} printingId={card.id} quantity={card.quantity}
                  onSaved={() => { setActive(null); onPrintingReplaced(); }}
                />}
                {!!card.stock_variants?.length && (
                  <section className="deck-stock-variants">
                    <h3>Exemplaires physiques</h3>
                    {card.stock_variants.map((variant) => (
                      <div key={variant.inventory_line_id}>
                        <b>{variant.space_name}</b>
                        <span>
                          × {variant.quantity} · {variant.lang.toUpperCase()} ·{' '}
                          {variant.finish} · {variant.condition}
                          {variant.misprint ? ' · misprint' : ''}
                          {variant.altered ? ' · altérée' : ''}
                        </span>
                      </div>
                    ))}
                  </section>
                )}
                {detailLoading ? (
                  <p>
                    <LoaderCircle className="spin" />
                    Chargement de la fiche…
                  </p>
                ) : detailError ? (
                  <p role="alert">{detailError}</p>
                ) : (
                  <>
                    <section>
                      <h3>{detail?.name || card.name}</h3>
                      {detail?.mana_cost && (
                        <strong className="mana-cost">
                          <ManaText text={detail.mana_cost} />
                        </strong>
                      )}
                      <p className="type-line">
                        {detail?.type_line ||
                          card.type_line ||
                          'Type non renseigné'}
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
                      {[
                        ['Extension', detail?.set_name || card.set_code],
                        ['Artiste', detail?.artist],
                        ['Rareté', detail?.rarity],
                        ['Parution', detail?.released_at],
                        [
                          'Force / endurance',
                          detail?.power
                            ? `${detail.power} / ${detail.toughness}`
                            : null,
                        ],
                        ['Loyauté', detail?.loyalty],
                        ['Prix normal', euro(detail?.price_eur)],
                        ['Prix foil', euro(detail?.price_eur_foil)],
                      ]
                        .filter(([, value]) => value)
                        .map(([label, value]) => (
                          <div key={label}>
                            <dt>{label}</dt>
                            <dd>{value}</dd>
                          </div>
                        ))}
                    </dl>
                    {detail?.legalities && (
                      <section className="legalities">
                        <h4>Légalités de la carte</h4>
                        <div>
                          {Object.entries(detail.legalities).map(
                            ([format, status]) => (
                              <span key={format} className={status}>
                                {format} · {status.replaceAll('_', ' ')}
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
                        Voir sur Scryfall
                      </a>
                    )}
                  </>
                )}
              </div>
            </div>
          )}
          <DialogFooter>
            {error && (
              <p role="alert" className="inline-notice error">
                {error}
              </p>
            )}
            {card && controls(card)}
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog
        open={remove !== null}
        onOpenChange={(open) => {
          if (!open && !busy) setRemove(null);
        }}
      >
        <DialogContent className="vault-dialog inventory-editor">
          <DialogHeader>
            <DialogTitle>Retirer {remove?.name} du deck ?</DialogTitle>
            <DialogDescription>
              Les {remove?.quantity} exemplaires seront retirés de ce deck. Vos
              collections ne seront pas modifiées.
            </DialogDescription>
          </DialogHeader>
          {error && <p role="alert">{error}</p>}
          <DialogFooter>
            <button
              className="dialog-secondary"
              disabled={busy}
              onClick={() => setRemove(null)}
            >
              Annuler
            </button>
            <button className="danger" disabled={busy} onClick={confirmRemove}>
              Retirer du deck
            </button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
