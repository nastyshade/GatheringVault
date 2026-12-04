'use client';
import { useViewPreference } from './use-view-preference';
import { BinderInterior, DeckboxObject } from './showcase-objects';
import { toast } from './ui/toast';
import { ScopedExport } from './scoped-export';
import { deckQuantityMessage } from '@/lib/deck-feedback';
import { deckEuro } from './deck-values';
import { ResourceTags, TagFilter, TagLabels, taggedResourceIds, useTagIndex } from './tags-view';
import { DeckCards } from './deck-cards';
import { InvitationSettings } from './sharing-controls';
import { AvatarSettings } from './account-import';
import { DisplaySettings, MaintenanceSettings } from './advanced-settings';
import { Changelog } from './changelog';
import { APP_VERSION } from '@/lib/releases';
import { FormEvent, useEffect, useRef, useState } from 'react';
import {
  Archive,
  ArrowLeft,
  BookOpen,
  Check,
  Download,
  Edit3,
  FolderOpen,
  Grid2X2,
  Grid3X3,
  Crown,
  RotateCcw,
  ImageOff,
  LoaderCircle,
  LogOut,
  Plus,
  RefreshCw,
  Search,
  Settings,
  Share2,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { Profile, useVault, type Space } from './vault-data';
import { THEMES } from './theme-config';
import { CollectionDetail } from './collection-detail';
import { AccountManagement } from './account-management';
import { ExternalDeckImport } from './decklist-import';
import { ManaboxImport } from './manabox-import';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';

const collectionSortOptions = [
  ['default', 'Ordre initial'],
  ['total_cards', 'Nombre de cartes'],
  ['name', 'Ordre alphabétique'],
  ['created_at', 'Date de création'],
  ['updated_at', 'Date de modification'],
  ['total_value', 'Valeur estimée'],
] as const;
type CollectionSort = (typeof collectionSortOptions)[number][0];
type Line = {
  id: string;
  name: string;
  english_name: string;
  set_code: string;
  collector_number: string;
  lang: string;
  finish: string;
  quantity: number;
  space_id: string;
  space_name: string;
  image_uri: string | null;
  unit_price: string;
};
type Notice = {
  kind: 'ok' | 'error';
  text: string;
} | null;
function setNotice(notice: Notice) {
  if (notice) toast.add({ type: notice.kind === 'ok' ? 'success' : 'error', title: notice.text });
}
export function InventoryView({
  initialCollectionId,
  onNavigate,
}: {
  initialCollectionId?: string;
  onNavigate?: (id?: string) => void;
}) {
  const { spaces, stats, activeTheme, createSpace, deleteSpace, refresh, profile } = useVault();
  const preferenceScope = JSON.stringify([profile.username, 'collections']);
  const [selectedId, setSelectedId] = useState<string | null>(
      initialCollectionId || null,
    ),
    [lines, setLines] = useState<Line[]>([]),
    [loading, setLoading] = useState(false),
    [collectionSort, setCollectionSort] = useViewPreference<CollectionSort>(preferenceScope, "collectionSort", 'default'),
    [sortDirection, setSortDirection] = useViewPreference(preferenceScope, "sortDirection", 'asc'),
    [createOpen, setCreateOpen] = useState(false),
    [editingSpace, setEditingSpace] = useState<Space | null>(null),
    [deleteOpen, setDeleteOpen] = useState(false),
    [deleteConfirmation, setDeleteConfirmation] = useState(''),
    [name, setName] = useState(''),
    [color, setColor] = useState('#d84b32'),
    [note, setNote] = useState(''),
    [cover, setCover] = useState(''),
    [coverFile, setCoverFile] = useState<File | null>(null),
    [coverRemoval, setCoverRemoval] = useState(false),
    [deleteLine, setDeleteLine] = useState<Line | null>(null);
  const coverInput = useRef<HTMLInputElement>(null);
  const collectionTags = useTagIndex('collections', !selectedId, profile.username);
  const [collectionTag, setCollectionTag] = useViewPreference(preferenceScope, 'tag', '');
  const allCards: Space = {
    id: 'all',
    name: 'Toutes les cartes',
    color: '#72778e',
    position: 0,
    archived: false,
    note: 'Toutes vos collections r\u00E9unies',
    cover_image: activeTheme.mascot,
    custom_cover_image: null,
    unique_cards: stats?.distinct_printings ?? 0,
    total_cards: stats?.total_cards ?? 0,
    total_value: stats?.estimated_value ?? 0,
  };
  const sortedSpaces = collectionSort === 'default' ? spaces : [...spaces].sort((a, b) => {
    const comparison = collectionSort === 'name'
      ? a.name.localeCompare(b.name, 'fr')
      : collectionSort === 'total_cards' || collectionSort === 'total_value'
        ? a[collectionSort] - b[collectionSort]
        : (a[collectionSort] ?? a.created_at ?? '').localeCompare(b[collectionSort] ?? b.created_at ?? '');
    return comparison * (sortDirection === 'asc' ? 1 : -1);
  });
  const displayedSpaces = [allCards, ...sortedSpaces];
  const taggedCollections = taggedResourceIds(collectionTags, collectionTag);
  const visibleSpaces = taggedCollections ? displayedSpaces.filter((space) => taggedCollections.has(space.id)) : displayedSpaces;
  const selected = displayedSpaces.find((s) => s.id === selectedId) || null;
  async function load(id: string) {
    setLoading(true);
    const r = await fetch('/api/inventory?space_id=' + id);
    setLines(r.ok ? ((await r.json()) as Line[]) : []);
    setLoading(false);
  }
  useEffect(() => {
    if (!selectedId) setLines([]);
  }, [selectedId]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      const made = await createSpace({ name, color, note: note || null });
      setName('');
      setNote('');
      setCreateOpen(false);
      setSelectedId(made.id);
      onNavigate?.(made.id);
      setNotice({ kind: 'ok', text: 'Collection cr\u00E9\u00E9e.' });
    } catch (e) {
      setNotice({
        kind: 'error',
        text: e instanceof Error ? e.message : 'Cr\u00E9ation impossible',
      });
    }
  }
  function openEdit(space: Space) {
    setName(space.name);
    setNote(space.note || '');
    setColor(space.color);
    setCover(space.custom_cover_image || '');
    setCoverFile(null);
    setCoverRemoval(false);
    if (coverInput.current) coverInput.current.value = '';
    setEditingSpace(space);
  }
  function chooseCover(file?: File) {
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setNotice({
        kind: 'error',
        text: 'L\u2019image de couverture doit peser moins de 5 Mo.',
      });
      return;
    }
    setCoverFile(file);
    setCoverRemoval(false);
    const reader = new FileReader();
    reader.onload = () => setCover(String(reader.result || ''));
    reader.readAsDataURL(file);
  }
  async function saveEdit(e: FormEvent) {
    e.preventDefault();
    const selected = editingSpace;
    if (!selected || !name.trim()) return;
    const r = await fetch('/api/spaces/' + selected.id, {
      method: 'PUT',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        name: name.trim(),
        note: note || null,
        color,
      }),
    });
    const data = (await r.json().catch(() => ({}))) as {
      detail?: string;
    };
    if (!r.ok) {
      setNotice({
        kind: 'error',
        text: data.detail || 'Modification impossible.',
      });
      return;
    }
    let coverResponse: Response | null = null;
    if (coverFile) {
      const form = new FormData();
      form.append('file', coverFile);
      coverResponse = await fetch('/api/spaces/' + selected.id + '/cover', {
        method: 'POST',
        body: form,
      });
    } else if (coverRemoval) {
      coverResponse = await fetch('/api/spaces/' + selected.id + '/cover', {
        method: 'DELETE',
      });
    }
    if (coverResponse && !coverResponse.ok) {
      const problem = (await coverResponse.json().catch(() => ({}))) as {
        detail?: string;
      };
      setNotice({
        kind: 'error',
        text: problem.detail || 'Modification de la couverture impossible.',
      });
      return;
    }
    await refresh();
    setEditingSpace(null);
    setNotice({ kind: 'ok', text: 'Collection modifi\u00E9e.' });
  }
  async function changeLine(line: Line, quantity: number) {
    if (quantity < 1) {
      setDeleteLine(line);
      return;
    }
    const r = await fetch('/api/inventory/' + line.id, {
      method: 'PATCH',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ quantity }),
    });
    if (r.ok && selected) {
      await load(selected.id);
      await refresh();
    }
  }
  async function removeLine() {
    if (!deleteLine || !selected) return;
    const r = await fetch('/api/inventory/' + deleteLine.id, {
      method: 'DELETE',
    });
    if (r.ok) {
      setDeleteLine(null);
      await load(selected.id);
      await refresh();
      setNotice({ kind: 'ok', text: 'Carte retir\u00E9e de la collection.' });
    }
  }
  async function remove() {
    if (!selected) return;
    try {
      await deleteSpace(selected.id, deleteConfirmation);
      setSelectedId(null);
      onNavigate?.();
      setDeleteOpen(false);
      setDeleteConfirmation('');
      setNotice({ kind: 'ok', text: 'Collection supprim\u00E9e.' });
    } catch (e) {
      setDeleteOpen(false);
      setNotice({
        kind: 'error',
        text: e instanceof Error ? e.message : 'Suppression impossible',
      });
    }
  }
  function dialogs() {
    return (
      <>
        <Dialog open={createOpen} onOpenChange={setCreateOpen}>
          <DialogContent className="vault-dialog entity-dialog">
            <DialogHeader>
              <DialogTitle>Nouvelle collection</DialogTitle>
              <DialogDescription>
                Créez un coffre permanent pour classer vos cartes.
              </DialogDescription>
            </DialogHeader>
            <form className="dialog-form collection-entity-form" onSubmit={submit}>
              <label>
                Nom
                <input
                  autoFocus
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ex. Commander, Unglued…"
                />
              </label>
              <label>
                Couleur
                <input
                  type="color"
                  value={color}
                  onChange={(e) => setColor(e.target.value)}
                />
              </label>
              <label>
                Description
                <textarea
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Description de la collection"
                />
              </label>
              <DialogFooter>
                <button
                  type="button"
                  className="dialog-secondary"
                  onClick={() => setCreateOpen(false)}
                >
                  <X /> Annuler
                </button>
                <button className="primary" disabled={!name.trim()}>
                  <Plus />
                  Créer
                </button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
        <Dialog open={editingSpace !== null} onOpenChange={(open) => { if (!open) setEditingSpace(null); }}>
          <DialogContent className="vault-dialog entity-dialog collection-edit-dialog">
            <DialogHeader>
              <DialogTitle>Modifier la collection</DialogTitle>
              <DialogDescription>
                Personnalisez son identité et sa couverture.
              </DialogDescription>
            </DialogHeader>
            {editingSpace && <ResourceTags key={editingSpace.id} kind="collections" id={editingSpace.id} />}
            <form className="dialog-form collection-entity-form" onSubmit={saveEdit}>
              <label>
                Nom
                <input value={name} onChange={(e) => setName(e.target.value)} />
              </label>
              <label>
                Couleur
                <input
                  type="color"
                  value={color}
                  onChange={(e) => setColor(e.target.value)}
                />
              </label>
              <label>
                Description
                <textarea
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
              </label>
              <label>
                Image de couverture
                <input
                  ref={coverInput}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => chooseCover(e.target.files?.[0])}
                />
              </label>
              {cover && (
                <div className="cover-preview">
                  <img src={cover} alt="Aperçu de la couverture" />
                  <button
                    type="button"
                    className="dialog-secondary"
                    onClick={() => {
                      setCover('');
                      setCoverFile(null);
                      setCoverRemoval(true);
                      if (coverInput.current) coverInput.current.value = '';
                    }}
                  >
                    <ImageOff /> Retirer l’image
                  </button>
                </div>
              )}
              {!cover && editingSpace?.cover_image && (
                <p className="cover-fallback-note">
                  Sans image personnalisée, une illustration de carte est utilisée automatiquement.
                </p>
              )}
              <DialogFooter>
                <button
                  type="button"
                  className="dialog-secondary"
                  onClick={() => setEditingSpace(null)}
                >
                  <X /> Annuler
                </button>
                <button className="primary" disabled={!name.trim()}>
                  <Check /> Enregistrer
                </button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
        <Dialog
          open={deleteLine !== null}
          onOpenChange={(o) => !o && setDeleteLine(null)}
        >
          <DialogContent className="vault-dialog">
            <DialogHeader>
              <DialogTitle>Retirer « {deleteLine?.name} » ?</DialogTitle>
              <DialogDescription>
                Cette impression sera entièrement retirée de la collection.
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <button
                className="dialog-secondary"
                onClick={() => setDeleteLine(null)}
              >
                <X /> Annuler
              </button>
              <button className="danger" onClick={removeLine}>
                <Trash2 />
                Retirer
              </button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
        <Dialog
          open={deleteOpen}
          onOpenChange={(open) => {
            setDeleteOpen(open);
            if (!open) setDeleteConfirmation('');
          }}
        >
          <DialogContent className="vault-dialog">
            <DialogHeader>
              <DialogTitle>Supprimer « {selected?.name} » ?</DialogTitle>
              <DialogDescription>
                Cette action supprime définitivement la collection et toutes ses cartes.
                Les cartes déjà utilisées dans un deck y resteront signalées comme absentes.
              </DialogDescription>
            </DialogHeader>
            <label className="danger-confirmation">
              Pour confirmer, saisissez <b>{selected?.name}</b>
              <input
                autoFocus
                value={deleteConfirmation}
                onChange={(event) => setDeleteConfirmation(event.target.value)}
                placeholder={selected?.name || ''}
                autoComplete="off"
              />
            </label>
            <DialogFooter>
              <button
                className="dialog-secondary"
                onClick={() => setDeleteOpen(false)}
              >
                <X /> Conserver
              </button>
              <button
                className="danger"
                onClick={remove}
                disabled={!selected || deleteConfirmation !== selected.name}
              >
                <Trash2 />
                Supprimer
              </button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </>
    );
  }
  if (!selected)
    return (
      <div className="content live-view collections-home">
        <div className="page-head">
          <div>
            <span>COLLECTIONS</span>
            <h2>Mes collections</h2>
            <p>Choisissez un coffre pour consulter et gérer ses cartes.</p>
          </div>
          <button
            className="primary"
            onClick={() => {
              setName('');
              setNote('');
              setColor('#d84b32');
              setCreateOpen(true);
            }}
          >
            <Plus />
            Créer une collection
          </button>
        </div>
        <div className="card-sort">
          <TagFilter index={collectionTags} value={collectionTag} onChange={setCollectionTag} />
          <label>Trier par
            <select aria-label="Trier les collections par" value={collectionSort} onChange={(event) => setCollectionSort(event.target.value as CollectionSort)}>
              {collectionSortOptions.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
          <label>Ordre
            <select value={sortDirection} disabled={collectionSort === 'default'} onChange={(event) => setSortDirection(event.target.value)}>
              <option value="asc">Croissant</option>
              <option value="desc">Décroissant</option>
            </select>
          </label>
        </div>
        {visibleSpaces.length ? (
          <section className="collection-showcase">
            {visibleSpaces.map((space) => (
              <div key={space.id} className="collection-cover-entry">
              <button
                className="collection-cover-card"
                onClick={() => {
                  setSelectedId(space.id);
                  onNavigate?.(space.id);
                }}
                style={{ '--space-color': space.color } as React.CSSProperties}
              >
                  <BinderInterior spaceId={space.id} total={space.total_cards} language={profile.card_language} />
                <div className="collection-cover-visual">
                  {space.cover_image ? (
                    <img src={space.cover_image} alt="" />
                  ) : (
                    <FolderOpen />
                  )}
                  <i />
                </div>
                <div className="collection-cover-info">
                  <span>COLLECTION</span>
                  <h3>{space.name}</h3>
                  <p>{space.note || 'Aucune description'}</p>
                  <TagLabels tags={collectionTags?.get(space.id)} />
                  <div>
                    <b>
                      {space.unique_cards.toLocaleString('fr')}/
                      {space.total_cards.toLocaleString('fr')} cartes
                    </b>
                    <strong>
                      {space.total_value.toLocaleString('fr', {
                        style: 'currency',
                        currency: 'EUR',
                      })}
                    </strong>
                  </div>
                </div>
              </button>
              {space.id !== 'all' && (
                <button type="button" className="dialog-secondary collection-list-edit" aria-label={`Modifier ${space.name}`} title="Modifier la collection" onClick={() => openEdit(space)}>
                  <Edit3 aria-hidden="true" />
                </button>
              )}
              </div>
            ))}
          </section>
        ) : (
          <div className="live-empty">
            <FolderOpen />
            <h3>Aucune collection</h3>
            <p>
              Créez votre premier coffre ou importez une collection ManaBox.
            </p>
            <button className="primary" onClick={() => setCreateOpen(true)}>
              <Plus />
              Créer une collection
            </button>
          </div>
        )}
        {dialogs()}
      </div>
    );
  return (
    <CollectionDetail
      selected={selected}
      onBack={() => {
        setSelectedId(null);
        onNavigate?.();
      }}
      onEdit={() => openEdit(selected)}
      onDeleteCollection={() => setDeleteOpen(true)}
      refreshVault={refresh}
      dialogs={dialogs()}
    />
  );
}
const deckFormats = [
  'Commander', 'Duel Commander', 'Standard', 'Pioneer', 'Modern', 'Legacy',
  'Vintage', 'Pauper', 'Pauper Commander', 'Premodern', 'Peasant',
  'Brawl', 'Historic', 'Alchemy', 'Timeless', 'Draft', 'Scellé', 'Casual',
];

type Deck = {
  id: string;
  name: string;
  format: string | null;
  description: string | null;
  note?: string | null;
  cover_image: string | null;
  custom_cover_image?: string | null;
  box_colors?: string[] | null;
  total_cards?: number;
  estimated_value?: string;
  unpriced_quantity?: number;
};
type DeckCard = {
  id: string;
  name: string;
  set_code: string;
  collector_number: string;
  lang: string;
  image_uri: string | null;
  quantity: number;
};
type SearchCard = {
  id: string;
  name: string;
  set_code: string;
  collector_number: string;
  lang: string;
  image_uri: string | null;
  inventory_line_id: string;
  quantity: number;
  available_quantity: number;
  finish: string;
  location_name: string;
};
export function DecksView({
  initialDeckId,
  onNavigate,
}: {
  initialDeckId?: string;
  onNavigate?: (id?: string) => void;
}) {
  const openedInitial = useRef(false);
  const { profile, activeTheme } = useVault();
  const [deckLayout, setDeckLayout] = useViewPreference<'simple' | 'detail'>(
    JSON.stringify([profile.username, 'decks']), 'layout', 'detail',
  );
  const [boxColors, setBoxColors] = useState<string[]>([]);
  const deckRequest = useRef(0),
    adding = useRef(false),
    currentDeck = useRef<string | null>(null);
  const [addingCard, setAddingCard] = useState(false);
  const [deckLoading, setDeckLoading] = useState(false);
  const [commanderSaving, setCommanderSaving] = useState(false);
  const [commanderId, setCommanderId] = useState<string | null>(null);
  const [decks, setDecks] = useState<Deck[]>([]),
    [loading, setLoading] = useState(true),
    [selected, setSelected] = useState<Deck | null>(null),
    [cards, setCards] = useState<DeckCard[]>([]),
    [editor, setEditor] = useState<Deck | null | 'new'>(null),
    [deleteOpen, setDeleteOpen] = useState(false),
    [name, setName] = useState(''),
    [format, setFormat] = useState('Commander'),
    [description, setDescription] = useState(''),
    [deckNote, setDeckNote] = useState(''),
    [deckCover, setDeckCover] = useState(''),
    [q, setQ] = useState(''),
    [results, setResults] = useState<SearchCard[]>([]);
  const deckTags = useTagIndex('decks', !loading && !selected, profile.username);
  const [deckTag, setDeckTag] = useViewPreference(JSON.stringify([profile.username, 'decks']), 'tag', '');
  const taggedDecks = taggedResourceIds(deckTags, deckTag);
  const visibleDecks = taggedDecks ? decks.filter((deck) => taggedDecks.has(deck.id)) : decks;
  async function load() {
    setLoading(true);
    const language = profile.card_language;
    const r = await fetch(language === 'original' ? '/api/decks' : `/api/decks?display_lang=${language}`);
    const items: Deck[] = r.ok ? await r.json() : [];
    setDecks(items);
    if (initialDeckId && !openedInitial.current) {
      openedInitial.current = true;
      const found = items.find((d) => d.id === initialDeckId);
      if (found) void openDeck(found);
    }
    setLoading(false);
  }
  async function openDeck(d: Deck, background = false) {
    if (background && currentDeck.current !== d.id) return false;
    if (!background) currentDeck.current = d.id;
    const request = ++deckRequest.current;
    if (!background) {
      onNavigate?.(d.id);
      setSelected(d);
      setDeckLoading(true);
      if (selected?.id !== d.id) {
        setCards([]);
        setCommanderId(null);
      }
    }
    try {
      const r = await fetch(
        '/api/decks/' +
          d.id +
          (profile.card_language !== 'original'
            ? '?display_lang=' + profile.card_language
            : ''),
      );
      if (!r.ok) throw Error('Impossible de charger ce deck.');
      const data = (await r.json()) as {
        cards: DeckCard[];
        commander_id: string | null;
      };
      if (request === deckRequest.current) {
        setCards(data.cards || []);
        setCommanderId(data.commander_id ?? null);
        return true;
      }
    } catch (error) {
      if (request === deckRequest.current) {
        if (background) {
          toast.add({
            type: 'warning',
            title: 'Modification enregistr\u00E9e',
            description:
              'Impossible d\u2019actualiser le deck. Rechargez-le avant de modifier \u00E0 nouveau les quantit\u00E9s.',
            timeout: 7000,
          });
        } else {
          setCards([]);
          setNotice({
            kind: 'error',
            text:
              error instanceof Error ? error.message : 'Chargement impossible',
          });
        }
        return false;
      }
    } finally {
      if (request === deckRequest.current) setDeckLoading(false);
    }
  }
  useEffect(() => {
    void load();
    return () => {
      ++deckRequest.current;
      currentDeck.current = null;
    };
  }, [profile.card_language]);
  useEffect(() => {
    if (selected) void openDeck(selected);
  }, [profile.card_language]);
  useEffect(() => {
    const refresh = () => {
      if (selected) void openDeck(selected, true);
    };
    window.addEventListener('gv-deck-refresh', refresh);
    return () => window.removeEventListener('gv-deck-refresh', refresh);
  }, [selected]);
  function edit(d?: Deck) {
    setEditor(d || 'new');
    setName(d?.name || '');
    setFormat(d ? d.format ?? '' : 'Commander');
    setDescription(d?.description || '');
    setDeckNote(d?.note || '');
    setDeckCover(d ? (d.custom_cover_image === undefined ? d.cover_image : d.custom_cover_image) ?? '' : '');
    setBoxColors(d?.box_colors ?? []);
  }
  async function saveCommander(deck: Deck, printingId: string) {
    setCommanderSaving(true);
    try {
      const response = await fetch(`/api/decks/${deck.id}/commander`, {
        method: 'PUT',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ printing_id: printingId || null }),
      });
      const data = await response.json() as { detail?: unknown; commander_id?: string | null };
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Impossible d’enregistrer le commandant.');
      if (currentDeck.current === deck.id) setCommanderId(data.commander_id ?? null);
      toast.add({ type: 'success', title: printingId ? 'Commandant enregistré' : 'Commandant retiré' });
    } catch (error) {
      toast.add({ type: 'error', title: error instanceof Error ? error.message : 'Impossible d’enregistrer le commandant.' });
    } finally {
      setCommanderSaving(false);
    }
  }
  function chooseDeckCover(file?: File) {
    if (!file) return;
    if (file.size > 2500000) {
      setNotice({ kind: 'error', text: 'Image trop lourde : maximum 2,5 Mo.' });
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setDeckCover(String(reader.result || ''));
    reader.readAsDataURL(file);
  }
  async function save(e: FormEvent) {
    e.preventDefault();
    const isNew = editor === 'new',
      url = isNew ? '/api/decks' : '/api/decks/' + (editor as Deck).id,
      r = await fetch(url, {
        method: isNew ? 'POST' : 'PUT',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          name: name.trim(),
          format: format || null,
          description: description || null,
          note: deckNote.trim() || null,
          cover_image: deckCover || null,
          box_colors: boxColors.length ? boxColors : null,
        }),
      });
    if (r.ok) {
      const saved = await r.json() as Deck;
      setEditor(null);
      await load();
      if (!isNew && selected?.id === saved.id) {
        setSelected(saved);
        if (saved.format?.trim().toLowerCase() !== 'commander') setCommanderId(null);
      }
      setNotice({
        kind: 'ok',
        text: isNew ? 'Deck cr\u00E9\u00E9.' : 'Deck modifi\u00E9.',
      });
    } else setNotice({ kind: 'error', text: 'Enregistrement impossible.' });
  }
  async function remove() {
    if (!selected) return;
    const r = await fetch('/api/decks/' + selected.id, { method: 'DELETE' });
    if (r.ok) {
      setSelected(null);
      onNavigate?.();
      setDeleteOpen(false);
      await load();
      setNotice({ kind: 'ok', text: 'Deck supprim\u00E9.' });
    }
  }
  async function search(v: string) {
    setQ(v);
    if (v.trim().length < 2) {
      setResults([]);
      return;
    }
    const r = await fetch(
      '/api/search/library?q=' +
        encodeURIComponent(v) +
        '&scope=collections&limit=30' + (profile.card_language === 'original' ? '' : `&display_lang=${profile.card_language}`),
    );
    setResults(r.ok ? await r.json() : []);
  }
  async function changeDeckCard(card: DeckCard, quantity: number) {
    if (!selected) return;
    if (quantity < 1) {
      await removeDeckCard(card);
      return;
    }
    const r = await fetch('/api/decks/' + selected.id + '/cards/' + card.id, {
      method: 'PATCH',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ quantity }),
    });
    if (!r.ok) {
      const data = (await r.json().catch(() => ({}))) as {
        detail?: unknown;
      };
      throw Error(
        typeof data.detail === 'string'
          ? data.detail
          : 'Modification refus\u00E9e par le serveur.',
      );
    }
    if (await openDeck(selected, true))
      toast.add({
        type: 'success',
        title: deckQuantityMessage(card.name, card.quantity, quantity),
      });
  }
  async function removeDeckCard(card: DeckCard) {
    if (!selected) return;
    const r = await fetch('/api/decks/' + selected.id + '/cards/' + card.id, {
      method: 'DELETE',
    });
    if (!r.ok) throw Error('Retrait refus\u00E9 par le serveur.');
    if (await openDeck(selected, true))
      toast.add({
        type: 'success',
        title: card.name + ' retir\u00E9e du deck.',
      });
  }
  async function add(card: SearchCard) {
    if (!selected || adding.current) return;
    adding.current = true;
    setAddingCard(true);
    try {
      const r = await fetch('/api/decks/' + selected.id + '/cards', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          inventory_line_id: card.inventory_line_id,
          quantity: 1,
        }),
      });
      if (!r.ok) {
        const data = (await r.json().catch(() => ({}))) as {
          detail?: unknown;
        };
        throw Error(
          typeof data.detail === 'string'
            ? data.detail
            : 'Ajout refus\u00E9 par le serveur.',
        );
      }
      if (await openDeck(selected, true))
        toast.add({
          type: 'success',
          title: card.name + ' ajout\u00E9e \u00E0 ' + selected.name + '.',
        });
    } catch (error) {
      toast.add({
        type: 'error',
        title: error instanceof Error ? error.message : 'Ajout impossible',
        timeout: 6000,
      });
    } finally {
      adding.current = false;
      setAddingCard(false);
    }
  }
  const commander = cards.find((card) => card.id === commanderId);
  if (selected)
    return (
      <div className="content live-view">
        <div className="page-head">
          <div>
            <button
              className="back-button"
              onClick={() => {
                ++deckRequest.current;
                currentDeck.current = null;
                setSelected(null);
                onNavigate?.();
                setResults([]);
                setQ('');
                void load();
              }}
            >
              <ArrowLeft />
              Tous les decks
            </button>
            <span>DECK BUILDER</span>
            <h2>{selected.name}</h2>
            <p>
              {selected.format || 'Sans format'} ·{' '}
              {cards.reduce((n, c) => n + c.quantity, 0)} carte(s)
            </p>
          </div>
          <div className="head-actions">
            <ScopedExport kind="decks" id={selected.id} />
            <button onClick={() => edit(selected)}>
              <Edit3 />
              Modifier
            </button>
            <button className="danger" onClick={() => setDeleteOpen(true)}>
              <Trash2 />
              Supprimer
            </button>
          </div>
        </div>
        {selected.format?.trim().toLowerCase() === 'commander' && (
          <section className="commander-feature" aria-labelledby="commander-heading">
            <div className="commander-art">{commander?.image_uri ? <img src={commander.image_uri} alt="" /> : <Crown aria-hidden="true" />}</div>
            <div className="commander-content">
              <h3 id="commander-heading"><Crown aria-hidden="true" /> Commandant</h3>
              {commander ? <><p className="commander-name">{commander.name}</p><p>{commander.set_code} · N° {commander.collector_number} · {commander.lang.toUpperCase()}</p></> : <p>{deckLoading ? 'Chargement…' : 'Choisis une carte du deck pour la désigner comme commandant.'}</p>}
              <label className="commander-picker">{commander ? 'Changer de commandant' : 'Choisir le commandant'}
                <select value={commanderId ?? ''} disabled={deckLoading || commanderSaving || !cards.length} onChange={(event) => void saveCommander(selected, event.target.value)}>
                  <option value="">Aucun commandant</option>
                  {[...cards].sort((a, b) => a.name.localeCompare(b.name, 'fr')).map((card) => (
                    <option key={card.id} value={card.id}>{card.name} · {card.set_code} N° {card.collector_number} · {card.lang.toUpperCase()}</option>
                  ))}
                </select>
              </label>
            </div>
          </section>
        )}
        <ResourceTags key={selected.id} kind="decks" id={selected.id} />
        <section className="deck-workspace enhanced-deck-workspace">
          <div className="deck-search-panel">
            {selected.note && (
              <details className="deck-private-note">
                <summary>Remarque privée</summary>
                <p>{selected.note}</p>
              </details>
            )}
            <h3>Ajouter depuis mes collections</h3>
            <p>
              Seuls les exemplaires disponibles dans vos collections peuvent
              être affectés à ce deck.
            </p>
            <label className="deck-search">
              <Search />
              <input
                value={q}
                onChange={(e) => search(e.target.value)}
                placeholder="Rechercher dans mes collections…"
              />
            </label>
            <div className="deck-results">
              {results.map((c) => (
                <button
                  key={c.inventory_line_id}
                  disabled={addingCard || c.available_quantity < 1}
                  onClick={() => add(c)}
                >
                  {c.image_uri ? <img src={c.image_uri} alt="" /> : <i />}
                  <span>
                    <b>{c.name}</b>
                    <small>
                      {c.set_code} · {c.collector_number} ·{' '}
                      {c.lang.toUpperCase()} · {c.finish}
                    </small>
                    <small>
                      {c.location_name} · {c.available_quantity}/{c.quantity}{' '}
                      disponible(s)
                    </small>
                  </span>
                  <Plus />
                </button>
              ))}
              {q.length >= 2 && !results.length && (
                <p>Aucun exemplaire trouvé dans vos collections.</p>
              )}
            </div>
          </div>
          <DeckCards
            key={selected.id}
            cards={cards}
            loading={deckLoading}
            onChange={changeDeckCard}
            onRemove={removeDeckCard}
            deckId={selected.id}
            onPrintingReplaced={() => { void openDeck(selected, true); }}
          />
        </section>
        {deckDialogs()}
      </div>
    );
  function deckDialogs() {
    return (
      <>
        <Dialog
          open={editor !== null}
          onOpenChange={(o) => !o && setEditor(null)}
        >
          <DialogContent className="vault-dialog entity-dialog deck-entity-dialog">
            <DialogHeader>
              <DialogTitle>
                {editor === 'new' ? 'Nouveau deck' : 'Modifier le deck'}
              </DialogTitle>
              <DialogDescription>
                Les cartes sont affectées depuis les exemplaires disponibles
                dans vos collections.
              </DialogDescription>
            </DialogHeader>
            {editor && editor !== 'new' && <ResourceTags key={editor.id} kind="decks" id={editor.id} />}
            <form className="dialog-form deck-entity-form" onSubmit={save}>
              <div className="deck-editor-fields">
              <label>
                Nom
                <input
                  autoFocus
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
              <label>
                Format
                <select
                  value={format}
                  onChange={(e) => setFormat(e.target.value)}
                >
                  <option value="">Sans format</option>
                  {editor !== 'new' && editor?.format && !deckFormats.includes(editor.format) && (
                    <option value={editor.format}>{editor.format}</option>
                  )}
                  {deckFormats.map((value) => <option key={value} value={value}>{value}</option>)}
                </select>
              </label>
              <label>
                Description
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </label>
              <label>
                Remarque privée
                <textarea
                  value={deckNote}
                  maxLength={4000}
                  rows={4}
                  onChange={(event) => setDeckNote(event.target.value)}
                />
              </label>
              </div>
              <div className="deck-editor-appearance">
              <label>
                Illustration de la deckbox
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => chooseDeckCover(e.target.files?.[0])}
                />
              </label>
              {deckCover && <button type="button" className="dialog-secondary" onClick={() => setDeckCover('')}><ImageOff /> Retirer l’image</button>}
              <fieldset>
                <legend>Couleurs de la deckbox</legend>
                <div className="deckbox-palette">
                  {boxColors.map((value, index) => (
                    <div key={index}>
                      <label>Couleur {index + 1}
                        <input type="color" value={value} onChange={(event) => {
                          const color = event.target.value;
                          setBoxColors((colors) => colors.map((old, position) => position === index ? color : old));
                        }} />
                      </label>
                      <button type="button" className="dialog-secondary" aria-label={`Retirer la couleur ${index + 1}`} onClick={() => setBoxColors((colors) => colors.filter((_, position) => position !== index))}><X /><span className="sr-only">Retirer</span></button>
                    </div>
                  ))}
                  <button type="button" className="dialog-secondary" disabled={boxColors.length >= 5} onClick={() => setBoxColors((colors) => [...colors, colors.length % 2 ? '#3964a3' : '#a44935'])}><Plus /> Ajouter une couleur</button>
                  {boxColors.length > 0 && <button type="button" className="dialog-secondary" onClick={() => setBoxColors([])}><RotateCcw /> Revenir au thème</button>}
                </div>
                {(deckCover || boxColors.length > 0) && <div className="real-decks deckbox-preview">
                  <DeckboxObject cover={deckCover || null} mascot={activeTheme.mascot} total={0} colors={boxColors} />
                </div>}
              </fieldset>
              </div>
              <DialogFooter>
                <button
                  type="button"
                  className="dialog-secondary"
                  onClick={() => setEditor(null)}
                >
                  <X /> Annuler
                </button>
                <button className="primary" disabled={!name.trim()}>
                  <Check /> Enregistrer
                </button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
        <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
          <DialogContent className="vault-dialog">
            <DialogHeader>
              <DialogTitle>Supprimer « {selected?.name} » ?</DialogTitle>
              <DialogDescription>
                Le deck et sa liste de cartes seront supprimés. Votre inventaire
                ne sera pas modifié.
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <button
                className="dialog-secondary"
                onClick={() => setDeleteOpen(false)}
              >
                <X /> Conserver
              </button>
              <button className="danger" onClick={remove}>
                <Trash2 />
                Supprimer
              </button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </>
    );
  }
  return (
    <div className="content live-view">
      <div className="page-head">
        <div>
          <span>DECK BUILDER</span>
          <h2>Mes decks</h2>
          <p>Ouvrez un deck pour y ajouter des cartes.</p>
        </div>
        <button className="primary" onClick={() => edit()}>
          <Plus />
          Nouveau deck
        </button>
      </div>
      {!loading && decks.length ? (
        <>
        <div className="card-sort deck-layout-switch" role="group" aria-label="Présentation des decks">
          <TagFilter index={deckTags} value={deckTag} onChange={setDeckTag} />
          <button type="button" aria-pressed={deckLayout === 'simple'} onClick={() => setDeckLayout('simple')}><Grid3X3 /> Affichage simple</button>
          <button type="button" aria-pressed={deckLayout === 'detail'} onClick={() => setDeckLayout('detail')}><Grid2X2 /> Affichage détaillé</button>
        </div>
        <div className={`real-decks decks-layout-${deckLayout}`}>
          {visibleDecks.map((d) => (
            <article
              className="deck-tile deckbox-tile"
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (
                  e.target === e.currentTarget &&
                  (e.key === 'Enter' || e.key === ' ')
                ) {
                  e.preventDefault();
                  void openDeck(d);
                }
              }}
              key={d.id}
              onClick={() => openDeck(d)}
            >
              <DeckboxObject
                cover={d.cover_image}
                mascot={activeTheme.mascot}
                total={d.total_cards || 0}
                colors={d.box_colors ?? undefined}
              />
              <div className="deckbox-info">
                <h3>{d.name}</h3>
                <TagLabels tags={deckTags?.get(d.id)} />
                <p>{d.format || 'Sans format'}</p>
                <div className="deck-tile-metrics">
                  <small>{d.total_cards || 0} carte(s)</small>
                  <strong className="deck-estimate">{deckEuro(d.estimated_value)}</strong>
                  {!!d.unpriced_quantity && <small>{d.unpriced_quantity} sans prix</small>}
                </div>
                {deckLayout === 'detail' && <>
                  {d.description && <section className="deck-tile-copy"><h4>Description</h4><p className="deck-tile-description">{d.description}</p></section>}
                  {d.note && <section className="deck-tile-copy"><h4>Remarque privée</h4><blockquote className="deck-tile-note">{d.note}</blockquote></section>}
                </>}
              </div>
              <button
                aria-label="Modifier"
                onClick={(e) => {
                  e.stopPropagation();
                  edit(d);
                }}
              >
                <Edit3 />
              </button>
            </article>
          ))}
        </div>
        </>
      ) : (
        <div className="live-empty">
          <BookOpen />
          <h3>Aucun deck</h3>
          <button className="primary" onClick={() => edit()}>
            <Plus />
            Créer un deck
          </button>
        </div>
      )}
      {deckDialogs()}
    </div>
  );
}
type ImportEntry = {
  id: string;
  filename: string;
  destination: string;
  quantity: number;
  unmatched: number;
  created_at: string;
};
export function TransferView() {
  const { refresh } = useVault();
  const [importLog, setImportLog] = useState<ImportEntry[]>([]);
  const [importLogError, setImportLogError] = useState(false);
  const [importLogRevision, setImportLogRevision] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    setImportLogError(false);
    fetch('/api/import/history', { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json() as Promise<ImportEntry[]>;
      })
      .then((entries) => { if (!request.signal.aborted) setImportLog(entries); })
      .catch(() => { if (!request.signal.aborted) setImportLogError(true); });
    return () => request.abort();
  }, [importLogRevision]);
  function onImported() {
    setImportLogRevision((revision) => revision + 1);
    void refresh().catch(() => {});
  }
  return (
    <div className="content live-view transfer-layout">
      <div className="page-head">
        <div>
          <span>DONNÉES</span>
          <h2>Imports & exports</h2>
          <p>
            Importez des collections et des decks ou exportez votre inventaire.
          </p>
        </div>
      </div>
      <div className="settings-grid transfer-grid">
        <ManaboxImport onImported={onImported} />
        <ExternalDeckImport onImported={onImported} />
        <article className="export-card">
          <Archive />
          <h3>Exporter mon inventaire</h3>
          <p>Impressions, langues, finitions, quantités et collections.</p>
          <a className="primary" href="/api/export/inventory.csv">
            <Download />
            Exporter en CSV
          </a>
        </article>
      </div>
      <section className="collection-tool-panel" aria-labelledby="import-history-heading">
        <h3 id="import-history-heading">Imports récents</h3>
        {importLogError ? <p role="alert">Historique indisponible.</p> : !importLog.length ? <p>Aucun import enregistré.</p> : (
          <ul className="collection-tool-results">
            {importLog.map((entry) => <li key={entry.id}>
              <strong>{entry.filename}</strong>
              <span>{entry.destination} · {entry.quantity} exemplaire(s){entry.unmatched ? ` · ${entry.unmatched} ligne(s) à vérifier` : ''}</span>
              <time dateTime={entry.created_at}>{new Date(entry.created_at).toLocaleDateString('fr-FR')}</time>
            </li>)}
          </ul>
        )}
      </section>
    </div>
  );
}
export function AdministrationView() {
  const { profile } = useVault();
  if (!profile.is_admin)
    return (
      <div className="content">
        <p>Cette page est réservée à l’administration.</p>
      </div>
    );
  return (
    <div className="content live-view settings-page administration-page">
      <div className="page-head">
        <div>
          <span>ADMINISTRATION</span>
          <h2>Gestion du site</h2>
          <p>Comptes, invitations, actualisations et sauvegardes.</p>
        </div>
      </div>
      <MaintenanceSettings adminOnly />
      <InvitationSettings />
      <AccountManagement />
    </div>
  );
}
export function SettingsView() {
  return <ProfileView />;
}
export function ProfileView() {
  const { profile, saveProfile, logout } = useVault(),
    [section, setSection] = useState('account'),
    [form, setForm] = useState<Profile>(profile),
    [saveError, setSaveError] = useState(''),
    [saving, setSaving] = useState(false);
  useEffect(() => setForm(profile), [profile]);
  async function save() {
    setSaving(true);
    setSaveError('');
    try {
      await saveProfile(form);
      toast.add({ type: 'success', title: 'Paramètres enregistrés' });
    } catch (error) {
      setSaveError(
        error instanceof Error ? error.message : 'Enregistrement impossible.',
      );
    } finally {
      setSaving(false);
    }
  }
  return (
    <div
      className="content live-view settings-page personal-settings"
      data-section={section}
    >
      <div className="page-head">
        <div>
          <span>MON COMPTE</span>
          <h2>Paramètres</h2>
          <p>Personnalisez votre identité et l’univers de GatheringVault.</p>
        </div>
      </div>
      <nav className="settings-sections" aria-label="Rubriques des paramètres">
        {[
          ['account', 'Compte'],
          ['appearance', 'Apparence'],
          ['cards', 'Cartes et prix'],
        ].map(([id, label]) => (
          <button
            key={id}
            aria-pressed={section === id}
            onClick={() => setSection(id)}
          >
            {label}
          </button>
        ))}
      </nav>
      <AvatarSettings />
      {section === 'account' && (
        <section className="collection-tool-panel">
          <h3>Mes données</h3>
          <p>Télécharge tes collections, decks, préférences, souhaits et historiques dans un fichier JSON.</p>
          <div><a className="dialog-secondary" href="/api/export/account.json">Télécharger les données de mon compte</a></div>
        </section>
      )}
      <section className="profile-page settings-profile">
        <div className="profile-fields">
          <label>
            Identifiant
            <input value={form.username} disabled />
          </label>
          <label>
            Nom d’affichage
            <input
              value={form.display_name || ''}
              onChange={(e) =>
                setForm({ ...form, display_name: e.target.value || null })
              }
            />
          </label>
        </div>
        <div className="language-settings">
          <div>
            <h3>Langue des cartes</h3>
            <p>
              Choisissez la langue utilisée pour les noms, types et textes des
              cartes.
            </p>
          </div>
          <div className="language-choice">
            <button
              type="button"
              className={form.card_language === 'original' ? 'selected' : ''}
              onClick={() => setForm({ ...form, card_language: 'original' })}
            >
              <b>Impression</b>
              <span>Langue de la carte possédée</span>
            </button>
            <button
              type="button"
              className={form.card_language === 'fr' ? 'selected' : ''}
              onClick={() => setForm({ ...form, card_language: 'fr' })}
            >
              <b>Français</b>
              <span>Traduction française si disponible</span>
            </button>
            <button
              type="button"
              className={form.card_language === 'en' ? 'selected' : ''}
              onClick={() => setForm({ ...form, card_language: 'en' })}
            >
              <b>English</b>
              <span>Nom et texte anglais</span>
            </button>
          </div>
        </div>
        <div className="theme-settings">
          <div>
            <h3>Thème de l’interface</h3>
            <p>Choisissez les couleurs et la mascotte de votre coffre.</p>
          </div>
          <div className="theme-grid profile-theme-grid">
            {THEMES.map((theme) => (
              <button
                type="button"
                key={theme.id}
                className={form.theme === theme.id ? 'selected' : ''}
                onClick={() => setForm({ ...form, theme: theme.id })}
              >
                <img src={theme.mascot} alt="" />
                <span>
                  <b>{theme.label}</b>
                  <i>
                    {theme.colors.map((color) => (
                      <em key={color} style={{ background: color }} />
                    ))}
                  </i>
                </span>
                {form.theme === theme.id && <Check />}
              </button>
            ))}
          </div>
        </div>
        <DisplaySettings value={form} onChange={setForm} />
        {saveError && (
          <p role="alert" className="inline-notice error">
            {saveError}
          </p>
        )}
        <div className="profile-actions">
          <button className="primary" disabled={saving} onClick={save}>
            <Check /> Enregistrer les paramètres
          </button>
          <button className="danger" onClick={logout}>
            <LogOut />
            Se déconnecter
          </button>
        </div>
      </section>
      <MaintenanceSettings />
    </div>
  );
}
export function ProfileButton({
  openProfile,
  openAdmin,
}: {
  openProfile: () => void;
  openAdmin: () => void;
}) {
  const { username, logout, activeTheme, profile } = useVault(),
    [open, setOpen] = useState(false),
    [historyOpen, setHistoryOpen] = useState(false);
  return (
    <div className="profile-wrap">
      <Changelog open={historyOpen} onOpenChange={setHistoryOpen} />
      <button className="profile" onClick={() => setOpen(!open)}>
        <i>
          {profile.avatar_data ? (
            <img className="account-avatar" src={profile.avatar_data} alt="" />
          ) : (
            username.slice(0, 2).toUpperCase()
          )}
        </i>
        <span>
          <b>{username}</b>
          <small>{activeTheme.label}</small>
        </span>
      </button>
      <button
        className="sidebar-version"
        aria-label={`Version ${APP_VERSION} : consulter le changelog`}
        onClick={() => {
          setOpen(false);
          setHistoryOpen(true);
        }}
      >
        Version {APP_VERSION}
      </button>
      {open && (
        <div className="profile-menu">
          <button
            onClick={() => {
              openProfile();
              setOpen(false);
            }}
          >
            <Settings />
            Paramètres
          </button>
          {profile.is_admin && (
            <button
              onClick={() => {
                openAdmin();
                setOpen(false);
              }}
            >
              <ShieldCheck />
              Administration
            </button>
          )}
          <button onClick={logout}>
            <LogOut />
            Se déconnecter
          </button>
        </div>
      )}
    </div>
  );
}
