'use client';

import { useEffect, useState } from 'react';

type Series = 'total' | 'normal' | 'foil' | 'manual';
type PricePoint = { day: string; unpriced?: number } & Partial<Record<Series, string | null>>;

const labels: Record<Series, string> = {
  total: 'Valeur estimée',
  normal: 'Scryfall normal',
  foil: 'Scryfall foil',
  manual: 'Prix manuels appliqués',
};
const currency = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });
const displayDate = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeZone: 'UTC' });
const dateLabel = (day: string) => displayDate.format(new Date(day));

export function PriceHistory({ title, url, market = false, initialDays = 90 }: {
  title: string; url: string; market?: boolean; initialDays?: 30 | 90 | 365;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details className="price-history" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>{title}</summary>
      {open && <ValueChart key={url} url={url} market={market} initialDays={initialDays} />}
    </details>
  );
}

function ValueChart({ url, market, initialDays }: { url: string; market: boolean; initialDays: number }) {
  const [days, setDays] = useState(initialDays);
  const [points, setPoints] = useState<PricePoint[]>([]);
  const [series, setSeries] = useState<Series>(market ? 'normal' : 'total');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const keys: Series[] = market ? ['normal', 'foil'] : ['total', 'normal', 'foil', 'manual'];

  useEffect(() => {
    const request = new AbortController();
    setLoading(true);
    setError(false);
    fetch(`${url}${url.includes('?') ? '&' : '?'}days=${days}`, { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json() as Promise<PricePoint[]>;
      })
      .then((data) => { if (!request.signal.aborted) setPoints(data); })
      .catch(() => { if (!request.signal.aborted) setError(true); })
      .finally(() => { if (!request.signal.aborted) setLoading(false); });
    return () => request.abort();
  }, [days, url]);

  const values = points.map((point) => point[series] == null ? null : Number(point[series]));
  const datedValues = values.filter((value): value is number => value != null);
  const min = Math.min(...datedValues);
  const max = Math.max(...datedValues);
  const dates = points.map((point) => Date.parse(point.day));
  const first = dates.at(0) ?? 0;
  const last = dates.at(-1) ?? first;
  const coords = values.map((value, index) => value == null ? null : {
    x: first === last ? 250 : 12 + (dates[index]! - first) / (last - first) * 476,
    y: min === max ? 64 : 116 - (value - min) / (max - min) * 104,
  });
  const latest = points.at(-1);

  return (
    <div className="price-history-content">
      <div className="collection-tool-controls">
        <label>Série<select value={series} onChange={(event) => setSeries(event.target.value as Series)}>
          {keys.map((key) => <option key={key} value={key}>{labels[key]}</option>)}
        </select></label>
        <label>Période<select value={days} onChange={(event) => setDays(Number(event.target.value))}>
          {[30, 90, 365].map((period) => <option key={period} value={period}>{period} jours</option>)}
        </select></label>
      </div>
      {loading ? <p role="status">Chargement de l’historique…</p> :
        error ? <p role="alert">Impossible de charger l’historique.</p> :
        !datedValues.length ? <p>Aucun relevé pour cette période. Les relevés sont enregistrés après une actualisation Scryfall réussie.</p> : (
          <>
            <div className="price-history-caption">
              <strong>{latest?.[series] == null ? 'Prix indisponible au dernier relevé' : currency.format(Number(latest[series]))}</strong>
              {latest && <span>{dateLabel(latest.day)}{latest.unpriced ? ` · ${latest.unpriced} sans prix` : ''}</span>}
            </div>
            <svg viewBox="0 0 500 128" role="img" aria-label={`Courbe ${labels[series]}, de ${currency.format(min)} à ${currency.format(max)}`}>
              <path d="M12 12H488 M12 64H488 M12 116H488" className="price-history-grid" />
              {coords.map((point, index) => {
                const previous = coords[index - 1];
                return point && <g key={points[index]!.day}>
                  {previous && <line x1={previous.x} y1={previous.y} x2={point.x} y2={point.y} />}
                  <circle cx={point.x} cy={point.y} r={2.4}><title>{dateLabel(points[index]!.day)} · {currency.format(values[index]!)}</title></circle>
                </g>;
              })}
            </svg>
            {points.length > 1 && <div className="price-history-caption">
              <span>{dateLabel(points[0]!.day)}</span><span>{dateLabel(latest!.day)}</span>
            </div>}
            <details>
              <summary>Consulter les relevés</summary>
              <ul className="collection-tool-results">
                {points.map((point) => <li key={point.day}><span>{dateLabel(point.day)}</span>
                  <span>{point[series] == null ? 'Indisponible' : currency.format(Number(point[series]))}</span></li>)}
              </ul>
            </details>
          </>
        )}
    </div>
  );
}
