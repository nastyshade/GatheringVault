'use client';

import { useEffect, useState } from 'react';

type Kind = 'manabox' | 'decklist';
export type ImportDraft<T> = { id: string; filename: string; result: T | null; updated_at?: string };

export async function readImportText(file: File) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const encoding = bytes[0] === 255 && bytes[1] === 254 ? 'utf-16le'
    : bytes[0] === 254 && bytes[1] === 255 ? 'utf-16be' : 'utf-8';
  try {
    return new TextDecoder(encoding, { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder('windows-1252').decode(bytes);
  }
}

export function useImportDraft<T>(kind: Kind) {
  const [saved, setSaved] = useState<ImportDraft<T> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const path = `/api/import/drafts/${kind}`;
  useEffect(() => {
    const request = new AbortController();
    fetch(path, { signal: request.signal, cache: 'no-store' })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json() as Promise<ImportDraft<T> | null>;
      })
      .then((draft) => { if (!request.signal.aborted) setSaved(draft); })
      .catch(() => { if (!request.signal.aborted) setError('Impossible de retrouver le brouillon.'); })
      .finally(() => { if (!request.signal.aborted) setLoading(false); });
    return () => request.abort();
  }, [path]);

  async function discard() {
    if (!saved) return;
    const response = await fetch(`${path}/${saved.id}`, { method: 'DELETE' });
    if (!response.ok && response.status !== 404) throw Error('Impossible d’effacer le brouillon.');
    setSaved(null);
  }

  async function readFile(draft: ImportDraft<T>) {
    const response = await fetch(`${path}/${draft.id}/file`, { cache: 'no-store' });
    if (!response.ok) throw Error('Impossible de relire le fichier enregistré.');
    return new File([await response.blob()], draft.filename);
  }

  return { saved, setSaved, loading, error, discard, readFile };
}

export function ImportDraftActions<T>({ draft, busy, onOpen, onDiscard }: {
  draft: ImportDraft<T>; busy: boolean; onOpen: () => void; onDiscard: () => void;
}) {
  return <div className="import-preview">
    <p>{draft.result ? 'Dernier import terminé' : 'Import à reprendre'} · <strong>{draft.filename}</strong></p>
    <div className="collection-tool-controls">
      <button type="button" className="dialog-secondary" disabled={busy} onClick={onOpen}>
        {draft.result ? 'Afficher le résultat' : 'Reprendre l’import'}
      </button>
      <button type="button" className="dialog-secondary" disabled={busy} onClick={onDiscard}>
        {draft.result ? 'Masquer le résultat' : 'Abandonner le brouillon'}
      </button>
    </div>
  </div>;
}
