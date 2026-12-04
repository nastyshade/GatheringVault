'use client';

import { toast } from "./ui/toast";
import { useEffect, useRef, useState } from 'react';
import { Check, LoaderCircle, Upload } from 'lucide-react';
import { ImportDraftActions, readImportText, useImportDraft } from './import-draft';
import { useVault } from './vault-data';

type Row = { line: number; end_line: number };
type Preview = {
  existing_collection_id: string | null;
  suggested_distinct_name: string;
  rows: number;
  quantity: number;
  matched: number;
  matched_quantity: number;
  unmatched: number;
  unmatched_rows: (Row & { name: string })[];
  issues: (Row & { reason: string })[];
  issue_count: number;
  variant_count: number;
  merged_variants: number;
  duplicate_rows: number;
  target_id: string | null;
  already_imported: boolean;
  draft_id: string;
};
type Result = { collection_name: string; quantity: number; unmatched: number };
type Editor = { file: File; text: string; row?: Row };

async function post<T>(path: string, form: FormData, signal?: AbortSignal): Promise<T> {
  const response = await fetch('/api/import/manabox' + path, { method: 'POST', body: form, signal });
  const body = await response.json().catch(() => ({})) as { detail?: unknown };
  if (!response.ok) {
    throw Error((typeof body.detail === 'string' ? body.detail : 'Demande d’import impossible.') + ' [HTTP ' + response.status + ']');
  }
  return body as T;
}

function rowLabel(row: Row) {
  return row.line === row.end_line ? 'Ligne ' + row.line : 'Lignes ' + row.line + ' à ' + row.end_line;
}

function reportImport(result: Result) {
  toast.add({
    type: 'success',
    title: `${result.quantity} exemplaire(s) importé(s) dans « ${result.collection_name} ».`,
    description: result.unmatched ? `${result.unmatched} ligne(s) sans correspondance.` : undefined,
  });
}

export function ManaboxImport({ onImported }: { onImported: () => void }) {
  const { spaces } = useVault();
  const recovery = useImportDraft<Result>('manabox');
  const input = useRef<HTMLInputElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [targetId, setTargetId] = useState('');
  const [destination, setDestination] = useState<'new' | 'existing'>('new');
  const [name, setName] = useState('');
  const [price, setPrice] = useState<'manabox' | 'scryfall'>('scryfall');
  const [duplicate, setDuplicate] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [fusion, setFusion] = useState<{ id: string; merged?: number; failed?: boolean } | null>(null);
  const [revision, setRevision] = useState(0);
  const active = spaces.filter((space) => !space.archived);
  const draftId = preview?.draft_id;
  const needsFusion = destination === 'existing' && !!targetId && preview?.target_id !== targetId;
  const editRow = editor?.row;
  const editFileId = editor?.file;

  useEffect(() => {
    if (!editFileId || !textarea.current) return;
    const area = textarea.current;
    area.focus();
    if (!editRow) return;
    // Quoted CSV records can span several physical lines.
    const offsets = [0];
    for (const match of area.value.matchAll(/\n/g)) {
      offsets.push(match.index + 1);
      if (offsets.length > editRow.end_line) break;
    }
    area.setSelectionRange(offsets[editRow.line - 1] ?? 0, (offsets[editRow.end_line] ?? area.value.length + 1) - 1);
  }, [editRow, editFileId]);

  useEffect(() => {
    if (!draftId || !needsFusion) return;
    const controller = new AbortController();
    const form = new FormData();
    form.append('draft_id', draftId);
    form.append('collection_id', targetId);
    setFusion(null);
    post<Preview>('/preview', form, controller.signal)
      .then((data) => { if (!controller.signal.aborted) setFusion({ id: targetId, merged: data.merged_variants }); })
      .catch(() => { if (!controller.signal.aborted) setFusion({ id: targetId, failed: true }); });
    return () => controller.abort();
  }, [draftId, needsFusion, targetId, revision]);

  async function inspect(source: File | string, correction = false) {
    setBusy(true);
    setError('');
    setResult(null);
    const form = new FormData();
    if (typeof source === 'string') form.append('draft_id', source);
    else {
      form.append('file', source);
      form.append('keep_draft', 'true');
    }
    if (correction && destination === 'existing' && targetId) form.append('collection_id', targetId);
    if (!correction) {
      setPreview(null);
      setEditor(null);
      setFile(typeof source === 'string' ? null : source);
    }
    try {
      const data = await post<Preview>('/preview', form);
      setPreview(data);
      setEditor(null);
      setDuplicate(false);
      if (typeof source !== 'string') {
        setFile(source);
        recovery.setSaved({ id: data.draft_id, filename: source.name, result: null });
      }
      if (!correction || !preview) {
        setName(data.suggested_distinct_name);
        setDestination(data.existing_collection_id ? 'existing' : 'new');
        setTargetId(data.existing_collection_id || active[0]?.id || '');
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Analyse indisponible.');
    } finally {
      setBusy(false);
    }
  }

  async function openEditor(row?: Row) {
    setBusy(true);
    setError('');
    try {
      const source = file || (recovery.saved && await recovery.readFile(recovery.saved));
      if (!source) throw Error('Le fichier d’origine est indisponible.');
      setEditor({ file: source, text: await readImportText(source), row });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Impossible de relire le CSV.');
    } finally {
      setBusy(false);
    }
  }

  async function discard() {
    setBusy(true);
    try {
      await recovery.discard();
      setPreview(null);
      setFile(null);
      setEditor(null);
      setError('');
    } catch {
      setError('Impossible d’effacer le brouillon.');
    } finally {
      setBusy(false);
    }
  }

  async function commit() {
    if (!preview || preview.issue_count || editor) return;
    setBusy(true);
    setError('');
    const form = new FormData();
    form.append('draft_id', preview.draft_id);
    form.append('mode', destination === 'existing' ? 'merge' : 'distinct');
    form.append('price_policy', price);
    form.append('allow_duplicate', String(duplicate));
    if (destination === 'existing') form.append('collection_id', targetId);
    else form.append('collection_name', name.trim());
    try {
      const data = await post<Result>('', form);
      if (recovery.saved) recovery.setSaved({ ...recovery.saved, result: data });
      setResult(data);
      reportImport(data);
      setPreview(null);
      setFile(null);
      onImported();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Import impossible.');
    } finally {
      setBusy(false);
    }
  }

  const merged = destination === 'new' ? 0 : needsFusion
    ? fusion?.id === targetId ? fusion.merged : undefined
    : preview?.merged_variants;
  const fusionFailed = needsFusion && fusion?.id === targetId && fusion.failed;

  return <article className="import-card">
    <Upload />
    <h3>Importer une collection</h3>
    <p>Analysez un CSV ManaBox, puis choisissez sa collection de destination.</p>
    {recovery.error && <p role="alert">{recovery.error}</p>}
    {!preview && !result && recovery.saved && <ImportDraftActions draft={recovery.saved} busy={busy}
      onOpen={() => {
        if (!recovery.saved) return;
        if (recovery.saved.result) { setResult(recovery.saved.result); reportImport(recovery.saved.result); }
        else void inspect(recovery.saved.id);
      }} onDiscard={() => void discard()} />}
    <input ref={input} className="file-picker" type="file" accept=".csv,text/csv" onChange={(event) => {
      const selected = event.target.files?.[0];
      event.target.value = '';
      if (selected) void inspect(selected);
    }} />
    <button type="button" className="primary" disabled={busy || recovery.loading} onClick={() => input.current?.click()}>
      {busy ? <LoaderCircle className="spin" /> : <Upload />}
      {busy ? 'Traitement…' : 'Choisir un fichier CSV'}
    </button>
    {error && <p role="alert" className="inline-notice error">{error}</p>}
    {preview && <div className="import-preview">
      <div><span>Lignes reconnues</span><b>{preview.matched}/{preview.rows}</b></div>
      <div><span>Exemplaires à ajouter</span><b>{preview.matched_quantity}/{preview.quantity}</b></div>
      {!!preview.duplicate_rows && <p>{preview.duplicate_rows} ligne(s) en double. Les quantités seront additionnées.</p>}
      {!!preview.issue_count && <section>
        <strong>{preview.issue_count} ligne(s) à corriger avant l’import</strong>
        <ul className="import-issues">
          {preview.issues.map((issue) => <li key={issue.line}>
            <button type="button" className="dialog-secondary" disabled={busy} onClick={() => void openEditor(issue)}>{rowLabel(issue)}</button>
            <span>{issue.reason}</span>
          </li>)}
        </ul>
        {preview.issues.length < preview.issue_count && <p>Les {preview.issues.length} premières erreurs sont affichées.</p>}
      </section>}
      {!!preview.unmatched && <details>
        <summary>{preview.unmatched} ligne(s) sans correspondance</summary>
        <ul className="import-issues">
          {preview.unmatched_rows.map((row) => <li key={row.line}>
            <button type="button" className="dialog-secondary" disabled={busy} onClick={() => void openEditor(row)}>{rowLabel(row)}</button>
            <span>{row.name}</span>
          </li>)}
        </ul>
      </details>}
      <fieldset className="import-destination">
        <legend>Collection de destination</legend>
        <div className="setting-choices stacked">
          <button type="button" aria-pressed={destination === 'existing'} disabled={busy || !active.length}
            onClick={() => { setDestination('existing'); if (!targetId) setTargetId(active[0]?.id || ''); }}>Collection existante</button>
          <button type="button" aria-pressed={destination === 'new'} disabled={busy} onClick={() => setDestination('new')}>Nouvelle collection</button>
        </div>
        {destination === 'existing' ? <label>Collection
          <select value={targetId} disabled={busy} onChange={(event) => setTargetId(event.target.value)}>
            <option value="" disabled>Choisir une collection</option>
            {active.map((space) => <option key={space.id} value={space.id}>{space.name}</option>)}
          </select>
        </label> : <label>Nom de la nouvelle collection
          <input value={name} maxLength={120} disabled={busy} onChange={(event) => setName(event.target.value)} />
        </label>}
        {fusionFailed ? <p role="alert">Bilan de fusion indisponible. <button type="button" className="dialog-secondary" onClick={() => setRevision((n) => n + 1)}>Réessayer</button></p>
          : merged === undefined ? <p role="status">Calcul des fusions…</p>
          : <p>{preview.variant_count - merged} nouvelle(s) variante(s) · {merged} fusion(s)</p>}
      </fieldset>
      <fieldset className="import-price-policy">
        <legend>Prix des cartes importées</legend>
        <div className="setting-choices stacked">
          <button type="button" disabled={busy} aria-pressed={price === 'manabox'} onClick={() => setPrice('manabox')}>Conserver les prix ManaBox</button>
          <button type="button" disabled={busy} aria-pressed={price === 'scryfall'} onClick={() => setPrice('scryfall')}>Utiliser Scryfall</button>
        </div>
        {destination === 'existing' && <p>Ce choix s’applique aussi au prix manuel des lignes fusionnées.</p>}
      </fieldset>
      {preview.already_imported && <label className="import-duplicate-warning">
        <input type="checkbox" checked={duplicate} disabled={busy} onChange={(event) => setDuplicate(event.target.checked)} />
        Ce fichier a déjà été importé. Je confirme l’ajout de ses quantités une nouvelle fois.
      </label>}
      <div className="collection-tool-controls">
        <button type="button" className="primary" onClick={() => void commit()}
          disabled={busy || !!editor || !!preview.issue_count || !preview.matched || merged === undefined ||
            (preview.already_imported && !duplicate) || (destination === 'existing' ? !targetId : !name.trim())}>
          <Check /> Confirmer l’import
        </button>
        <button type="button" className="dialog-secondary" disabled={busy} onClick={() => void discard()}>Abandonner le brouillon</button>
      </div>
    </div>}
    {!editor && (preview || file) && <button type="button" className="dialog-secondary" disabled={busy}
      onClick={() => void openEditor()}>Corriger le CSV</button>}
    {editor && <div className="csv-import-editor">
      <label>Contenu de {editor.file.name}
        <textarea ref={textarea} rows={9} spellCheck={false} value={editor.text} disabled={busy}
          onChange={(event) => setEditor({ ...editor, text: event.target.value })} />
      </label>
      <div className="collection-tool-controls">
        <button type="button" className="dialog-secondary" disabled={busy}
          onClick={() => void inspect(new File([editor.text], editor.file.name), true)}>Analyser la correction</button>
        <button type="button" className="dialog-secondary" disabled={busy} onClick={() => setEditor(null)}>Fermer l’éditeur</button>
      </div>
    </div>}
  </article>;
}
