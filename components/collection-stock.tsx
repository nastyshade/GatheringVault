'use client';
import { useState } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
type Line = {
  id: string;
  name: string;
  quantity: number;
  reserved_quantity?: number;
};
type Stock = {
  quantity: number;
  reserved: number;
  available: number;
  decks: { id: string; name: string; quantity: number }[];
};
export function CollectionStock({
  line,
  allowAdd = false,
  onSaved,
}: {
  line: Line;
  allowAdd?: boolean;
  onSaved?: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false),
    [stock, setStock] = useState<Stock | null>(null),
    [decks, setDecks] = useState<{ id: string; name: string }[]>([]),
    [target, setTarget] = useState(''),
    [quantity, setQuantity] = useState(1),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  async function show() {
    setOpen(true);
    setError('');
    setStock(null);
    setBusy(true);
    try {
      const response = await fetch('/api/inventory/' + line.id + '/decks');
      if (!response.ok) throw Error('Impossible de charger le stock.');
      setStock(await response.json());
      if (allowAdd) {
        const r = await fetch('/api/decks');
        if (!r.ok) throw Error('Impossible de charger les decks.');
        const items: typeof decks = await r.json();
        setDecks(items.sort((a, b) => a.name.localeCompare(b.name, 'fr')));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Chargement impossible.');
    } finally {
      setBusy(false);
    }
  }
  async function add() {
    setBusy(true);
    setError('');
    try {
      const r = await fetch('/api/inventory/' + line.id + '/decks', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ deck_id: target, quantity }),
      });
      const data = (await r.json()) as { detail?: unknown };
      if (!r.ok)
        throw Error(
          typeof data.detail === 'string'
            ? data.detail
            : 'Affectation refusée.',
        );
      setOpen(false);
      await onSaved?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Affectation impossible.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <span className="collection-stock" onClick={(e) => e.stopPropagation()}>
      <button type="button" className="stock-link" onClick={show}>
        {line.reserved_quantity || 0} dans des decks
        {allowAdd ? ' · Affecter au deck' : ''}
      </button>
      <Dialog open={open} onOpenChange={(value) => !busy && setOpen(value)}>
        <DialogContent className="vault-dialog inventory-editor stock-dialog">
          <DialogHeader>
            <DialogTitle>Stock · {line.name}</DialogTitle>
            <DialogDescription>
              Les exemplaires affectés restent dans la collection et ne sont
              comptés qu’une seule fois.
            </DialogDescription>
          </DialogHeader>
          {stock && (
            <>
              <p>
                {stock.quantity} exemplaire(s) · {stock.reserved} en decks ·{' '}
                <b>{stock.available} disponible(s)</b>
              </p>
              {stock.decks.length ? (
                <ul className="stock-decks">
                  {stock.decks.map((d) => (
                    <li key={d.id}>
                      <a href={'/?deck=' + encodeURIComponent(d.id)}>
                        {d.name} →
                      </a>
                      <b>× {d.quantity}</b>
                    </li>
                  ))}
                </ul>
              ) : (
                <p>Aucun exemplaire affecté à un deck.</p>
              )}
              {allowAdd && (
                <div className="dialog-form">
                  <label>
                    Deck
                    <select
                      value={target}
                      onChange={(e) => setTarget(e.target.value)}
                      disabled={busy}
                    >
                      <option value="">Choisir un deck</option>
                      {decks.map((d) => (
                        <option value={d.id} key={d.id}>
                          {d.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  {!decks.length && (
                    <p>Créez d’abord un deck dans le menu Decks.</p>
                  )}
                  <label>
                    Quantité
                    <input
                      type="number"
                      min={1}
                      max={Math.min(stock.available, 1000)}
                      value={quantity}
                      disabled={busy || stock.available === 0}
                      onChange={(e) => setQuantity(Number(e.target.value))}
                    />
                  </label>
                  <button
                    className="primary"
                    disabled={
                      busy ||
                      !target ||
                      !Number.isInteger(quantity) ||
                      quantity < 1 ||
                      quantity > Math.min(stock.available, 1000)
                    }
                    onClick={add}
                  >
                    Ajouter au deck
                  </button>
                </div>
              )}
            </>
          )}
          {busy && <p role="status">Chargement…</p>}
          {error && (
            <p role="alert" className="inline-notice error">
              {error}
            </p>
          )}
        </DialogContent>
      </Dialog>
    </span>
  );
}
