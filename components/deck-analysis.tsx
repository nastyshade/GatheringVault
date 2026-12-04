'use client';

import { useEffect, useState } from 'react';
import { analyzeDeck, chanceOfDrawing } from '@/lib/deck-analysis';
import { ManaText } from './mana-text';
import type { DeckCardData } from '@/lib/deck-filter';

type Overlap = { id: string; name: string; missing: number; stock_conflict: boolean; decks: { id: string; name: string; quantity: number }[] };
const categories = [
  ['lands', 'Terrains'], ['acceleration', 'Accélérateurs'],
  ['draw', 'Effets de pioche'], ['interaction', 'Interactions'],
] as const;
const percent = new Intl.NumberFormat('fr-FR', { style: 'percent', maximumFractionDigits: 1 });
const euro = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });

export function DeckAnalysis({ cards, deckId }: { cards: DeckCardData[]; deckId: string }) {
  const [open, setOpen] = useState(false);
  return <details className="price-history" onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Analyse de pioche et disponibilité</summary>
    {open && <Analysis cards={cards} deckId={deckId} />}
  </details>;
}

function Analysis({ cards, deckId }: { cards: DeckCardData[]; deckId: string }) {
  const [turn, setTurn] = useState(3);
  const [drawFirst, setDrawFirst] = useState(false);
  const [overlap, setOverlap] = useState<Overlap[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(false);
    fetch(`/api/decks/${deckId}/overlap`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json() as Promise<Overlap[]>;
      })
      .then((data) => { if (!controller.signal.aborted) setOverlap(data); })
      .catch(() => { if (!controller.signal.aborted) setError(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [cards, deckId]);

  const stats = analyzeDeck(cards);
  const draws = 7 + Math.max(0, turn - (drawFirst ? 0 : 1));
  return <div className="price-history-content">
    <div className="collection-tool-controls">
      <label>Tour<select value={turn} onChange={(event) => setTurn(Number(event.target.value))}>
        <option value={0}>Main de départ</option>
        {Array.from({ length: 10 }, (_, index) => <option key={index + 1} value={index + 1}>Tour {index + 1}</option>)}
      </select></label>
      <label><span><input type="checkbox" checked={drawFirst} onChange={(event) => setDrawFirst(event.target.checked)} /> Piocher au premier tour</span></label>
    </div>
    <p>Probabilité d’en voir au moins un parmi {Math.min(draws, stats.total)} cartes, avec une main de départ de 7 et sans mulligan. Les rôles sont estimés à partir du texte de règle et peuvent se recouper.</p>
    <ul className="collection-tool-results">
      {categories.map(([key, label]) => <li key={key}>
        <strong>{label}</strong><span>{stats.categories[key]} · {percent.format(chanceOfDrawing(stats.total, stats.categories[key], draws))}</span>
      </li>)}
    </ul>
    {!!Object.keys(stats.producers).length && <div>
      <h4>Producteurs de mana</h4>
      <div className="collection-tool-controls">
        {Object.entries(stats.producers).sort((a, b) => b[1] - a[1]).map(([mana, count]) => (
          <span key={mana}><ManaText text={`{${mana}}`} /> {count}</span>
        ))}
      </div>
      <p>Une source qui produit plusieurs couleurs figure dans chacune.</p>
    </div>}
    {stats.unknownRules > 0 && <p>{stats.unknownRules} exemplaire(s) sans texte de règle exploitable. Actualise Scryfall pour compléter les données du catalogue.</p>}
    {stats.missing > 0 && <p>
      {stats.missing} exemplaire(s) manquant(s) · {stats.missingUnpriced === stats.missing ? 'coût indisponible' : `coût estimé ${euro.format(stats.missingCost)}`}
      {stats.missingUnpriced > 0 ? ` · ${stats.missingUnpriced} sans cotation` : ''}
    </p>}
    <h4>Cartes communes et conflits de stock</h4>
    {loading ? <p role="status">Recherche des cartes communes…</p> : error ? <p role="alert">Recherche indisponible.</p> :
      overlap.length === 0 ? <p>Aucune carte commune avec un autre deck.</p> : <ul className="collection-tool-results">
        {overlap.map((card) => <li key={card.id}>
          <strong>{card.name}{card.missing > 0 && ` · ${card.missing} non affecté(s) dans ce deck`}
            {card.stock_conflict && ' · plus de réservations que d’exemplaires physiques'}
          </strong>
          <span>{card.decks.map((deck) => <a className="deck-analysis-link" key={deck.id} href={`/decks/${deck.id}`}>{deck.name} ×{deck.quantity}</a>)}</span>
        </li>)}
      </ul>}
  </div>;
}
