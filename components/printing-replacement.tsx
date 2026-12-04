'use client';

import { useEffect, useState } from 'react';
import { toast } from './ui/toast';

type Candidate = {
  id: string; set_code: string; collector_number: string; space_name: string;
  lang: string; finish: string; condition: string; available: number;
};

export function PrintingReplacement({ deckId, printingId, quantity, onSaved }: {
  deckId: string; printingId: string; quantity: number; onSaved: () => void;
}) {
  const [open, setOpen] = useState(false);
  return <details className="price-history" onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Remplacer l’impression</summary>
    {open && <ReplacementForm url={`/api/decks/${deckId}/cards/${printingId}`} quantity={quantity} onSaved={onSaved} />}
  </details>;
}

function ReplacementForm({ url, quantity, onSaved }: { url: string; quantity: number; onSaved: () => void }) {
  const [options, setOptions] = useState<Candidate[]>([]);
  const [chosen, setChosen] = useState('');
  const [count, setCount] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const candidate = options.find((item) => item.id === chosen);
  const maximum = Math.min(candidate?.available ?? 0, quantity);
  useEffect(() => {
    const request = new AbortController();
    fetch(`${url}/replacements`, { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json() as Promise<Candidate[]>;
      })
      .then((values) => { if (!request.signal.aborted) setOptions(values); })
      .catch(() => { if (!request.signal.aborted) setError('Impossible de charger les impressions disponibles.'); })
      .finally(() => { if (!request.signal.aborted) setLoading(false); });
    return () => request.abort();
  }, [url]);
  return <div className="price-history-content">
    {error && <p role="alert">{error}</p>}
    {loading ? <p role="status">Recherche des impressions…</p> : options.length ? (
      <>
        <label>Impression disponible
          <select value={chosen} disabled={busy} onChange={(event) => { setChosen(event.target.value); setCount(1); }}>
            <option value="">Choisir une impression</option>
            {options.map((item) => <option key={item.id} value={item.id}>
              {item.set_code} #{item.collector_number} · {item.lang.toUpperCase()} · {item.finish} · {item.condition} · {item.space_name} · {item.available} libres
            </option>)}
          </select>
        </label>
        {candidate && <>
          <label>Quantité à remplacer
            <input type="number" min={1} max={maximum} value={count || ''} disabled={busy} onChange={(event) => setCount(Number(event.target.value))} />
          </label>
          <button type="button" className="primary" disabled={busy || !Number.isInteger(count) || count < 1 || count > maximum} onClick={async () => {
            setBusy(true);
            setError('');
            try {
              const response = await fetch(`${url}/replace`, {
                method: 'POST', headers: { 'content-type': 'application/json' },
                body: JSON.stringify({ inventory_line_id: chosen, quantity: count }),
              });
              if (!response.ok) {
                const data = await response.json().catch(() => ({})) as { detail?: unknown };
                throw Error(typeof data.detail === 'string' ? data.detail : 'Remplacement impossible.');
              }
              toast.add({ type: 'success', title: 'Impression remplacée.' });
              onSaved();
            } catch (reason) {
              setError(reason instanceof Error ? reason.message : 'Remplacement impossible.');
            } finally {
              setBusy(false);
            }
          }}>Remplacer dans le deck</button>
        </>}
      </>
    ) : !error && <p>Aucune autre impression disponible dans tes collections.</p>}
  </div>;
}
