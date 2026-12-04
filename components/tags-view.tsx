'use client';

import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from 'react';
import { BookOpen, Check, FolderOpen, Pencil, Plus, Tag as TagIcon, Trash2, X } from 'lucide-react';
import { toast } from './ui/toast';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from './ui/dialog';
import { vaultPath } from '@/lib/vault-routes';

type Resource = { id: string; name: string };
type Label = Resource & { color?: string | null };
type Tag = Label & { collections: Resource[]; decks: Resource[] };
type Kind = 'collections' | 'decks';

function TagLabel({ tag }: { tag: Label }) {
  const tint = Number.parseInt(tag.id.slice(-2), 16) % 5;
  return <span className="tag-pill" data-tint={tint} style={tag.color ? { '--tag-tint': tag.color } as CSSProperties : undefined}><TagIcon aria-hidden="true" /><span>{tag.name}</span></span>;
}

export function TagLabels({ tags }: { tags?: Label[] }) {
  if (!tags?.length) return null;
  return <span className="tag-labels" role="list" aria-label="Tags">{tags.map((tag) => <span key={tag.id} role="listitem"><TagLabel tag={tag} /></span>)}</span>;
}

export function TagFilter({ index, value, onChange }: { index?: Map<string, Label[]>; value: string; onChange: (value: string) => void }) {
  const tags = [...new Map([...index?.values() ?? []].flatMap((labels) => labels.map((tag) => [tag.id, tag] as const))).values()]
    .sort((a, b) => a.name.localeCompare(b.name, 'fr'));
  return <label>Tag<select value={tags.some((tag) => tag.id === value) ? value : ''} onChange={(event) => onChange(event.target.value)}>
    <option value="">Tous les tags</option>
    {tags.map((tag) => <option key={tag.id} value={tag.id}>{tag.name}</option>)}
  </select></label>;
}

export function taggedResourceIds(index: Map<string, Label[]> | undefined, tagId: string) {
  if (!tagId || !index) return null;
  const ids = new Set<string>();
  for (const [id, labels] of index) {
    if (labels.some((label) => label.id === tagId)) ids.add(id);
  }
  return ids.size ? ids : null;
}

const TAGS_CHANGED = 'gv-tags-changed';

function useTagRevision() {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const refresh = () => setRevision((value) => value + 1);
    window.addEventListener(TAGS_CHANGED, refresh);
    return () => window.removeEventListener(TAGS_CHANGED, refresh);
  }, []);
  return revision;
}

export function useTagIndex(kind: Kind, enabled: boolean, account: string) {
  const revision = useTagRevision();
  const [loaded, setLoaded] = useState<{ account: string; index: Map<string, Label[]> }>();
  useEffect(() => {
    if (!enabled) return;
    let ignore = false;
    requestTags<Tag[]>().then((tags) => {
      const index = new Map<string, Label[]>();
      for (const { id, name, color, [kind]: resources } of tags) {
        for (const resource of resources) {
          const labels = index.get(resource.id) ?? [];
          labels.push({ id, name, color });
          index.set(resource.id, labels);
        }
      }
      if (!ignore) setLoaded({ account, index });
    }).catch(() => { if (!ignore) setLoaded(undefined); });
    return () => { ignore = true; };
  }, [account, enabled, kind, revision]);
  return loaded?.account === account ? loaded.index : undefined;
}

async function requestTags<T>(path = '/api/tags', method = 'GET', body?: object): Promise<T> {
  const response = await fetch(path, {
    method,
    ...(body && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? data.detail : null;
    throw new Error(typeof detail === 'string' ? detail : 'Action impossible.');
  }
  return data as T;
}

export function TagsView() {
  const [tags, setTags] = useState<Tag[] | null>(null);
  const [editing, setEditing] = useState<Tag | null>(null);
  const [removing, setRemoving] = useState<Tag | null>(null);
  const [name, setName] = useState('');
  const [color, setColor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const nameInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    requestTags<Tag[]>().then(setTags).catch(() => setError('Impossible de charger les tags.'));
  }, []);

  async function save(event: FormEvent) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const saved = await requestTags<Label>(editing ? `/api/tags/${editing.id}` : '/api/tags', editing ? 'PUT' : 'POST', { name: name.trim(), color });
      setTags((current) => {
        const next = current ?? [];
        return (editing ? next.map((tag) => tag.id === saved.id ? { ...tag, ...saved } : tag)
          : [...next, { ...saved, collections: [], decks: [] }]).sort((a, b) => a.name.localeCompare(b.name, 'fr'));
      });
      setEditing(null);
      setName('');
      setColor(null);
      toast.add({ type: 'success', title: editing ? 'Tag modifié' : 'Tag créé' });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Enregistrement impossible.');
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!removing) return;
    setBusy(true);
    setError('');
    try {
      await requestTags(`/api/tags/${removing.id}`, 'DELETE');
      setTags((current) => current?.filter((tag) => tag.id !== removing.id) ?? []);
      if (editing?.id === removing.id) { setEditing(null); setName(''); setColor(null); }
      setRemoving(null);
      toast.add({ type: 'success', title: 'Tag supprimé' });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Suppression impossible.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="content live-view tags-page">
      <div className="page-head"><div><span>ORGANISATION</span><h2>Tags</h2><p>Regroupez vos decks et collections par thème, couleur ou projet.</p></div></div>
      <section className="collection-tool-panel tags-create">
        <form className="tag-create-form" onSubmit={save}>
          <label>{editing ? `Renommer « ${editing.name} »` : 'Nouveau tag'}
            <input ref={nameInput} value={name} placeholder="Ex. À jouer" maxLength={60} required onChange={(event) => setName(event.target.value)} />
          </label>
          <label>Couleur<input type="color" value={color ?? '#d7553d'} onChange={(event) => setColor(event.target.value)} /></label>
          <button className="primary" disabled={busy || !name.trim() || !tags}>{editing ? <><Check /> Enregistrer</> : <><Plus /> Créer le tag</>}</button>
          {editing && <button type="button" className="dialog-secondary" disabled={busy} onClick={() => { setEditing(null); setName(''); setColor(null); setError(''); }}><X /> Annuler</button>}
        </form>
        {error && !removing && <p role="alert" className="inline-notice error">{error}</p>}
        {!tags && !error && <p>Chargement…</p>}
      </section>
      {tags?.length === 0 && <section className="collection-tool-panel tags-empty">
        <TagIcon aria-hidden="true" />
        <h2>Crée ta première étiquette</h2>
        <p>Tu pourras ensuite l’ajouter depuis le détail d’un deck ou d’une collection.</p>
        <button className="dialog-secondary" onClick={() => nameInput.current?.focus()}><Pencil /> Nommer une étiquette</button>
      </section>}
      <div className="tag-grid">
      {tags?.map((tag) => (
        <section key={tag.id} className="collection-tool-panel tag-panel">
          <div className="tag-panel-heading">
            <h2><TagLabel tag={tag} /></h2>
            <div className="tag-actions">
              <button className="dialog-secondary" title="Modifier" aria-label={`Modifier ${tag.name}`} disabled={busy} onClick={() => { setEditing(tag); setName(tag.name); setColor(tag.color ?? null); setError(''); nameInput.current?.focus(); }}><Pencil aria-hidden="true" /></button>
              <button className="dialog-secondary" title="Supprimer" aria-label={`Supprimer ${tag.name}`} disabled={busy} onClick={() => { setRemoving(tag); setError(''); }}><Trash2 aria-hidden="true" /></button>
            </div>
          </div>
          {tag.collections.length || tag.decks.length ? <div className="tag-resources">
            {tag.collections.length > 0 && <div><h3><FolderOpen aria-hidden="true" /> Collections ({tag.collections.length})</h3>
              <ul>{tag.collections.map((item) => <li key={item.id}><a href={vaultPath('collection', item.id)}>{item.name}</a></li>)}</ul>
            </div>}
            {tag.decks.length > 0 && <div><h3><BookOpen aria-hidden="true" /> Decks ({tag.decks.length})</h3>
              <ul>{tag.decks.map((item) => <li key={item.id}><a href={vaultPath('decks', item.id)}>{item.name}</a></li>)}</ul>
            </div>}
          </div> : <p>Aucun deck ni collection associé.</p>}
        </section>
      ))}
      </div>
      <Dialog open={!!removing} onOpenChange={(open) => { if (!open && !busy) { setRemoving(null); setError(''); } }}>
        <DialogContent className="vault-dialog">
          <DialogHeader><DialogTitle>Supprimer « {removing?.name} »</DialogTitle>
            <DialogDescription>Le tag sera retiré des decks et des collections associés. Leurs cartes seront conservées.</DialogDescription>
          </DialogHeader>
          {error && <p role="alert" className="inline-notice error">{error}</p>}
          <DialogFooter><button className="dialog-secondary" disabled={busy} onClick={() => { setRemoving(null); setError(''); }}><X /> Annuler</button>
            <button className="danger" disabled={busy} onClick={() => void remove()}><Trash2 /> Supprimer le tag</button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export function ResourceTags({ kind, id }: { kind: Kind; id: string }) {
  const revision = useTagRevision();
  const [tags, setTags] = useState<Tag[] | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const attached = (tags ?? []).filter((tag) => tag[kind].some((item) => item.id === id));

  useEffect(() => {
    let ignore = false;
    requestTags<Tag[]>().then((data) => { if (!ignore) setTags(data); })
      .catch(() => { if (!ignore) setError('Impossible de charger les tags.'); });
    return () => { ignore = true; };
  }, [id, kind, revision]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await requestTags(`/api/tags/assign/${kind}/${id}`, 'PUT', { tag_ids: selected });
      setTags((current) => current?.map((tag) => {
        const items = tag[kind].filter((item) => item.id !== id);
        return { ...tag, [kind]: selected.includes(tag.id) ? [...items, { id, name: '' }] : items };
      }) ?? []);
      setOpen(false);
      window.dispatchEvent(new Event(TAGS_CHANGED));
      toast.add({ type: 'success', title: 'Tags enregistrés' });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Enregistrement impossible.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tag-editor">
      <button className="dialog-secondary" type="button" disabled={!tags} onClick={() => { setSelected(attached.map((tag) => tag.id)); setError(''); setOpen(true); }}><TagIcon /> Modifier les tags</button>
      <TagLabels tags={attached} />
      {!open && error && <p role="alert">{error}</p>}
      <Dialog open={open} onOpenChange={(value) => { if (!busy) setOpen(value); }}>
        <DialogContent className="vault-dialog">
          <DialogHeader><DialogTitle>Modifier les tags</DialogTitle><DialogDescription>Sélectionne les tags à associer.</DialogDescription></DialogHeader>
          <form onSubmit={save} className="dialog-form">
            {tags?.length ? <fieldset className="tag-choices" disabled={busy}>
              {tags.map((tag) => <label key={tag.id}><input type="checkbox" checked={selected.includes(tag.id)} onChange={(event) => {
                const checked = event.target.checked;
                setSelected((ids) => checked ? [...ids, tag.id] : ids.filter((id) => id !== tag.id));
              }} />{tag.name}</label>)}
            </fieldset> : <p>Crée d’abord un tag dans la <a href={vaultPath('tags')}>page Tags</a>.</p>}
            {error && <p role="alert" className="inline-notice error">{error}</p>}
            <DialogFooter><button type="button" className="dialog-secondary" disabled={busy} onClick={() => { setOpen(false); setError(''); }}><X /> Annuler</button>
              <button className="primary" disabled={busy || !tags?.length}><Check /> Enregistrer</button></DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
