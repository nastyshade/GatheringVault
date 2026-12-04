'use client';

import { useState } from 'react';
import { toast } from './ui/toast';
import { ImportDraftActions, readImportText, useImportDraft } from './import-draft';
import { DeckCsvMapping, type ColumnMapping } from './deck-csv-mapping';

type Row = {
  line: number; name: string; section: string; quantity: number; available: number;
  missing: number; ignored?: boolean;
  assignments: { set_code: string; collector_number: string; space_name: string; lang: string; finish: string; quantity: number }[];
};
type Preview = {
  name: string; rows: Row[]; errors: { line: number; reason: string }[];
  already_imported: boolean; preview_token: string; draft_id: string;
  column_mapping: ColumnMapping | null;
};
type Imported = { deck_id: string; name: string; quantity: number; missing: Row[] };

async function post<T>(path: string, form: FormData): Promise<T> {
  const response = await fetch('/api/import/decklist' + path, { method: 'POST', body: form });
  const data = await response.json().catch(() => ({})) as { detail?: unknown };
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Import impossible.');
  return data as T;
}

export function ExternalDeckImport({ onImported }: { onImported: () => void }) {
  const recovery = useImportDraft<Imported>('decklist');
  const [preview, setPreview] = useState<Preview | null>(null);
  const [imported, setImported] = useState<Imported | null>(null);
  const [name, setName] = useState('');
  const [duplicate, setDuplicate] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [draft, setDraft] = useState<string | null>(null);
  const [pasted, setPasted] = useState('');
  const [sourceFile, setSourceFile] = useState<File | null>(null);
  const available = preview?.rows.reduce((total, row) => total + row.available, 0) ?? 0;
  const missing = preview?.rows.filter((row) => row.missing > 0) ?? [];

  async function inspect(input: File | string, keepName = false, mapping: ColumnMapping | null = null) {
    setBusy(true);
    setError('');
    setPreview(null);
    setImported(null);
    setDraft(null);
    setDuplicate(false);
    try {
      const form = new FormData();
      if (typeof input === 'string') {
        form.append('draft_id', input);
        setSourceFile(null);
      }
      else {
        setSourceFile(input);
        form.append('file', input);
        form.append('keep_draft', 'true');
        if (mapping) form.append('column_mapping', JSON.stringify(mapping));
      }
      const data = await post<Preview>('/preview', form);
      setPreview(data);
      if (typeof input !== 'string') recovery.setSaved({ id: data.draft_id, filename: input.name, result: null });
      if (!keepName || !name.trim()) setName(data.name);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Aperçu indisponible.');
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    if (!preview) return;
    const form = new FormData();
    form.append('draft_id', preview.draft_id);
    form.append('name', name.trim());
    form.append('preview_token', preview.preview_token);
    form.append('allow_duplicate', String(duplicate));
    setBusy(true);
    setError('');
    try {
      const result = await post<Imported>('', form);
      setImported(result);
      setPreview(null);
      setSourceFile(null);
      if (recovery.saved) recovery.setSaved({ ...recovery.saved, result });
      onImported();
      toast.add({ type: 'success', title: `${result.quantity} exemplaire(s) affecté(s) au deck.` });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Import impossible.');
    } finally {
      setBusy(false);
    }
  }

  async function discardDraft() {
    setBusy(true);
    setError('');
    try {
      await recovery.discard();
      setPreview(null);
      setDraft(null);
      setSourceFile(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Impossible d’effacer le brouillon.');
    } finally {
      setBusy(false);
    }
  }

  async function currentFile() {
    if (sourceFile) return sourceFile;
    if (recovery.saved) return recovery.readFile(recovery.saved);
    throw Error('Le fichier d’origine est indisponible.');
  }

  async function editList() {
    setBusy(true);
    setError('');
    try {
      setDraft(await readImportText(await currentFile()));
    } catch {
      setError('Impossible de relire le fichier.');
    } finally {
      setBusy(false);
    }
  }

  const filename = sourceFile?.name ?? recovery.saved?.filename ?? '';
  const editingAllowed = !!sourceFile || !!preview;
  return <article className="deck-text-import collection-tool-panel">
    <h3>Importer une liste de deck</h3>
    <p>Liste de deck TXT, DEC, DEK ou CSV. GatheringVault réserve les exemplaires libres et signale les manquants.</p>
    {recovery.error && <p role="alert">{recovery.error}</p>}
    {!preview && !imported && recovery.saved && <ImportDraftActions draft={recovery.saved} busy={busy}
      onOpen={() => {
        if (!recovery.saved) return;
        if (recovery.saved.result) setImported(recovery.saved.result);
        else void inspect(recovery.saved.id);
      }} onDiscard={() => void discardDraft()} />}
    <label>Fichier à analyser
      <input type="file" accept=".txt,.dec,.dek,.csv,text/plain,text/csv" disabled={busy || recovery.loading} onChange={(event) => {
        const input = event.target.files?.[0];
        event.target.value = '';
        if (input) void inspect(input);
      }} />
    </label>
    {editingAllowed && filename.toLowerCase().endsWith('.csv') && <DeckCsvMapping
      key={preview?.draft_id ?? filename + sourceFile?.lastModified} readFile={currentFile}
      mapping={preview?.column_mapping ?? null} blocked={busy}
      onApply={(file, mapping) => void inspect(file, true, mapping)} />}
    {!preview && <details>
      <summary>Coller une liste</summary>
      <label>Quantité et nom de chaque carte<textarea value={pasted} rows={5} disabled={busy}
        placeholder={'4 Forêt\n1 Anneau solaire'} onChange={(event) => setPasted(event.target.value)} /></label>
      <button type="button" className="dialog-secondary" disabled={busy || recovery.loading || !pasted.trim()}
        onClick={() => void inspect(new File([pasted], 'Liste de deck.txt'))}>Analyser la liste</button>
    </details>}
    {busy && <p role="status">Traitement de la liste…</p>}
    {error && <p role="alert" className="inline-notice error">{error}</p>}
    {draft === null && editingAllowed && <div>
      <button type="button" className="dialog-secondary" disabled={busy} onClick={() => void editList()}>Corriger la liste</button>
    </div>}
    {draft !== null && editingAllowed && <div className="csv-import-editor">
      <label>Contenu du fichier<textarea value={draft} rows={8} onChange={(event) => setDraft(event.target.value)} /></label>
      <button type="button" className="dialog-secondary" disabled={busy} onClick={() => {
        void inspect(new File([draft], filename), true, preview?.column_mapping);
      }}>Analyser la correction</button>
    </div>}
    {preview && <>
      <label>Nom du nouveau deck<input value={name} maxLength={120} onChange={(event) => setName(event.target.value)} /></label>
      <p><strong>{available} exemplaire(s) disponibles</strong> · {missing.reduce((total, row) => total + row.missing, 0)} manquant(s)</p>
      {preview.errors.length > 0 && <ul className="collection-tool-results">
        {preview.errors.map((error) => <li key={error.line}>Ligne {error.line} · {error.reason}</li>)}
      </ul>}
      {preview.rows.some((row) => row.section !== 'Principal' && !row.ignored) && (
        <p>Les sections de la liste sont visibles dans l’aperçu et seront réunies dans le deck.</p>
      )}
      <details>
        <summary>Exemplaires à réserver</summary>
        <ul className="collection-tool-results">
          {preview.rows.filter((row) => row.available > 0).map((row) => <li key={row.line}>
            <strong>{row.available} × {row.name} · {row.section}</strong>
            <div>{row.assignments.map((item, index) => <div key={index}>
              {item.quantity} × {item.set_code} #{item.collector_number} · {item.lang.toUpperCase()} · {item.finish} · {item.space_name}
            </div>)}</div>
          </li>)}
        </ul>
      </details>
      <MissingList rows={missing} />
      {preview.rows.some((row) => row.ignored) && (
        <p>{preview.rows.filter((row) => row.ignored).length} ligne(s) de suggestions laissée(s) de côté.</p>
      )}
      {preview.already_imported && <label className="import-duplicate-warning">
        <span><input type="checkbox" checked={duplicate} onChange={(event) => setDuplicate(event.target.checked)} /> Confirmer la réutilisation de ce fichier.</span>
      </label>}
      <div className="collection-tool-controls">
        <button className="dialog-secondary" disabled={busy} onClick={() => void inspect(preview.draft_id, true)}>Actualiser l’aperçu</button>
        <button className="dialog-secondary" disabled={busy} onClick={() => void discardDraft()}>Abandonner le brouillon</button>
        <button className="primary" onClick={() => void submit()}
          disabled={busy || draft !== null || !available || !!preview.errors.length || !name.trim() || (preview.already_imported && !duplicate)}>
          Créer le deck avec les exemplaires disponibles
        </button>
      </div>
    </>}
    {imported && <div aria-live="polite">
      <p><a href={`/decks/${imported.deck_id}`}>Ouvrir {imported.name}</a> · {imported.quantity} exemplaire(s) affecté(s)</p>
      <MissingList rows={imported.missing} />
    </div>}
  </article>;
}

function MissingList({ rows }: { rows: Row[] }) {
  if (!rows.length) return null;
  function download() {
    const names = rows.map((row) => `${row.missing} ${row.name}`).join('\n');
    const url = URL.createObjectURL(new Blob([names + '\n'], { type: 'text/plain;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'cartes-manquantes.txt';
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <section>
    <h4>Cartes manquantes</h4>
    <ul className="collection-tool-results">
      {rows.map((row) => <li key={row.line}>
        <strong>{row.missing} × {row.name}</strong><span>{row.section} · ligne {row.line}</span>
      </li>)}
    </ul>
    <button type="button" className="dialog-secondary" onClick={download}>Télécharger les manquants</button>
  </section>;
}
