'use client';

import { useEffect, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpRight, ImageOff } from 'lucide-react';
import { conditionLabels, drilldownPath, finishLabels, type InventoryFacet } from '@/lib/inventory-drilldown';
import { MarketCardDialog, type MarketCard } from './market-card-dialog';
import { useVault } from './vault-data';
import { useViewPreference } from './use-view-preference';

type Group = { label: string; quantity: number };
type Insights = {
  languages: Group[];
  colors: Group[];
  types: Group[];
  sets: Group[];
  finishes: Group[];
  conditions: Group[];
  legendary: Group[];
  rarities: Group[];
  highest_prices: (MarketCard & { quantity: number })[];
};
const titles = {
  distribution: 'Répartition des exemplaires',
  prices: 'Cartes les plus chères',
  copies: 'Finitions et états',
  languages: 'Langues physiques',
  legendary: 'Cartes légendaires',
  types: 'Types de cartes',
  rarities: 'Raretés',
};
type Widget = keyof typeof titles;
const defaultWidgets: Widget[] = ['distribution', 'languages', 'types', 'rarities', 'legendary', 'copies', 'prices'];
const quantities = new Intl.NumberFormat('fr-FR');
const euro = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });

export function StatisticsView() {
  const { profile } = useVault();
  const [hideValue, setHideValue] = useState(false);
  useEffect(() => {
    try { setHideValue(localStorage.getItem('gv-dashboard-hide-values') === 'true'); } catch {}
  }, []);
  return <div className="content">
    <div className="page-head"><div><span>VOTRE BIBLIOTHÈQUE EN CHIFFRES</span><h2>Statistiques</h2><p>Explorez la répartition, l’état et la valeur de vos cartes.</p></div></div>
    <CollectionInsights hideValue={hideValue} username={profile.username} language={profile.card_language} />
  </div>;
}

const manaPalette: Record<string, string> = { Blanc: '#eee5cf', Bleu: '#5599e2', Noir: '#797784', Rouge: '#e96c58', Vert: '#62b589', Multicolore: '#d6ae59', Incolore: '#a8adb9', 'Non renseigné': '#8a665c' };
const rarityPalette = { Communes: '#797784', 'Peu communes': '#aeb5c4', Rares: '#dfb361', Mythiques: '#ed8266', 'Autres raretés': '#b6a0ea', 'Rareté non renseignée': '#8a665c' };
const chartPalette = ['#65a7ea', '#ed8266', '#b6a0ea', '#65b692', '#dfb361', '#80bdd4', '#df96b1', '#aeb5c4', '#ba9f88', '#818392'];
const percent = new Intl.NumberFormat('fr-FR', { style: 'percent', maximumFractionDigits: 1 });
const formatShare = (quantity: number, total: number) => {
  const share = quantity / total;
  return share > 0 && share < 0.001 ? '< 0,1 %' : percent.format(share);
};
function FacetLink({ facet, value, label }: { facet: InventoryFacet; value: string; label: string }) {
  return <a className="stats-facet-link" href={drilldownPath(facet, value)} aria-label={`Voir les cartes : ${label}`} title={`Voir les cartes : ${label}`}><ArrowUpRight aria-hidden="true" /></a>;
}

function DistributionChart({ rows, palette, facet }: { rows: (Group & { value?: string })[]; palette?: Record<string, string>; facet: InventoryFacet }) {
  const [hovered, setHovered] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const total = rows.reduce((sum, row) => sum + row.quantity, 0);
  if (!total) return <p>Aucun exemplaire à compter.</p>;
  const active = rows.find((row) => row.label === (hovered ?? selected));
  const toggle = (label: string) => setSelected((old) => old === label ? null : label);
  let offset = 0;
  const segments = rows.map((row, index) => {
    const size = (row.quantity / total) * 100;
    const segment = { ...row, size, offset, tint: palette?.[row.label] ?? chartPalette[index % chartPalette.length] };
    offset += size;
    return segment;
  });
  return <div className="color-distribution">
    <div className="color-donut">
      <svg viewBox="0 0 120 120" aria-hidden="true" onPointerLeave={() => setHovered(null)}>
        <g transform="rotate(-90 60 60)">
          {segments.filter((row) => row.size > 0).map((row) => <circle key={row.label}
            className="donut-segment" data-selected={active?.label === row.label} data-muted={!!active && active.label !== row.label}
            cx="60" cy="60" r="46" pathLength="100" fill="none" stroke={row.tint}
            strokeDasharray={`${row.size} ${100 - row.size}`} strokeDashoffset={-row.offset}
            onPointerEnter={() => setHovered(row.label)} onClick={() => toggle(row.label)} />)}
        </g>
      </svg>
      <div className="donut-label" aria-live="polite">
        <strong>{active ? formatShare(active.quantity, total) : quantities.format(total)}</strong>
        <small>{active ? active.label : 'Exemplaires'}</small>
      </div>
    </div>
    <ul className="collection-tool-results donut-legend">
      {segments.map((row) => <li key={row.label}>
        <button type="button" aria-pressed={selected === row.label} onClick={() => toggle(row.label)}
          onPointerEnter={() => setHovered(row.label)} onPointerLeave={() => setHovered(null)}>
          <span className="color-legend-label"><i style={{ background: row.tint }} />{row.label}</span>
          <strong>{quantities.format(row.quantity)} · {formatShare(row.quantity, total)}</strong>
        </button>
        {row.quantity > 0 && <FacetLink facet={facet} value={row.value ?? row.label} label={row.label} />}
      </li>)}
    </ul>
  </div>;
}

function languageGroups(rows: Group[]) {
  const groups = { Français: 0, Anglais: 0, 'Autres langues': 0 };
  for (const { label, quantity } of rows) {
    const lang = label.toLowerCase();
    groups[lang === 'fr' ? 'Français' : lang === 'en' ? 'Anglais' : 'Autres langues'] += quantity;
  }
  return Object.entries(groups).filter(([label, quantity]) => label !== 'Autres langues' || quantity > 0)
    .map(([label, quantity]) => ({ label, quantity, value: label === 'Français' ? 'fr' : label === 'Anglais' ? 'en' : label }));
}

function CompositionList({ rows, labels, facet }: { rows: Group[]; labels: Record<string, string>; facet: InventoryFacet }) {
  const total = rows.reduce((sum, row) => sum + row.quantity, 0);
  if (!total) return <p>Aucun exemplaire à compter.</p>;
  return <ul className="collection-tool-results stats-composition-links">{rows.map((row) => (
    <li key={row.label}><span>{labels[row.label] ?? row.label}</span><strong>{quantities.format(row.quantity)} · {formatShare(row.quantity, total)}</strong><FacetLink facet={facet} value={row.label} label={labels[row.label] ?? row.label} /></li>
  ))}</ul>;
}

function CollectionInsights({ hideValue, username, language }: { hideValue: boolean; username: string; language: 'original' | 'fr' | 'en' }) {
  const [order, setOrder] = useState(defaultWidgets);
  const [hidden, setHidden] = useState<Widget[]>([]);
  const [storedFacet, setFacet] = useViewPreference(username, 'statistics-facet', 'colors');
  const facet = storedFacet === 'sets' ? 'sets' : 'colors';
  const [data, setData] = useState<Insights | null>(null);
  const [error, setError] = useState(false);
  const [activeCard, setActiveCard] = useState<MarketCard | null>(null);
  const preference = `gv-dashboard-widgets:${username}`;
  useEffect(() => {
    try {
      const value = JSON.parse(localStorage.getItem(preference) ?? 'null');
      const keys = Array.isArray(value?.order) ? value.order.filter((key: unknown) => defaultWidgets.includes(key as Widget)) : [];
      setOrder([...new Set<Widget>([...keys, ...defaultWidgets])]);
      setHidden(Array.isArray(value?.hidden) ? value.hidden.filter((key: unknown) => defaultWidgets.includes(key as Widget)) : []);
    } catch {
      setOrder(defaultWidgets);
      setHidden([]);
    }
  }, [preference]);
  useEffect(() => {
    const controller = new AbortController();
    setError(false);
    const params = new URLSearchParams({ values: String(!hideValue) });
    if (language !== 'original') params.set('display_lang', language);
    fetch(`/api/dashboard/insights?${params}`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json() as Promise<Insights>;
      })
      .then((result) => { if (!controller.signal.aborted) setData(result); })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [hideValue, language]);

  function save(next: Widget[], invisible: Widget[]) {
    setOrder(next);
    setHidden(invisible);
    localStorage.setItem(preference, JSON.stringify({ order: next, hidden: invisible }));
  }
  function move(index: number, position: number) {
    const next = order.slice();
    [next[index], next[position]] = [next[position]!, next[index]!];
    save(next, hidden);
  }
  return <>
    <details className="price-history statistics-settings">
      <summary>Personnaliser les widgets</summary>
      <ul className="collection-tool-results price-history-content">
        {order.map((key, index) => <li key={key}>
          <label><span><input type="checkbox" checked={!hidden.includes(key)} onChange={(event) => {
            save(order, event.target.checked ? hidden.filter((entry) => entry !== key) : [...hidden, key]);
          }} /> {titles[key]}</span></label>
          <div className="collection-tool-controls">
            <button className="dialog-secondary" disabled={index === 0} aria-label={`Monter ${titles[key]}`} onClick={() => move(index, index - 1)}><ArrowUp /> Monter</button>
            <button className="dialog-secondary" disabled={index === order.length - 1} aria-label={`Descendre ${titles[key]}`} onClick={() => move(index, index + 1)}><ArrowDown /> Descendre</button>
          </div>
        </li>)}
      </ul>
    </details>
    <div className="dashboard-insights">
      {order.filter((key) => !hidden.includes(key) && (!hideValue || key !== 'prices')).map((key) => (
        <section className={key === 'prices' ? 'collection-tool-panel insights-prices-panel' : 'collection-tool-panel'} key={key}>
          {key === 'prices' ? (
            <header className="insights-prices-heading">
              <h3>{titles[key]}</h3>
              {!error && data && data.highest_prices.length > 0 && (
                <strong>Total {euro.format(data.highest_prices.reduce((sum, card) => sum + Number(card.price), 0))}</strong>
              )}
            </header>
          ) : <h3>{titles[key]}</h3>}
          {error ? <p role="alert">Données indisponibles.</p> : !data ? <div className="vault-skeleton" role="status" aria-label="Chargement des données" /> : key === 'distribution' ? (
            <>
              <label>Regrouper par<select value={facet} onChange={(event) => setFacet(event.target.value as typeof facet)}>
                <option value="colors">Couleur</option><option value="sets">Édition</option>
              </select></label>
              {facet === 'colors' ? <><p>Terrains et jetons exclus.</p><DistributionChart key="colors" rows={data.colors} palette={manaPalette} facet="color" /></>
                : <DistributionChart key="sets" rows={data.sets.map((row) => ({ ...row, value: row.label, label: row.label === 'Autres éditions' ? row.label : row.label.toUpperCase() }))} facet="set" />}
            </>
          ) : key === 'languages' ? <DistributionChart rows={languageGroups(data.languages)} facet="lang" />
          : key === 'legendary' ? <DistributionChart rows={data.legendary ?? []} facet="legendary" palette={{ Légendaires: '#dfb361', 'Non légendaires': '#65a7ea', 'Type non renseigné': '#818392' }} />
          : key === 'types' ? <DistributionChart rows={data.types} facet="type" />
          : key === 'rarities' ? <>
            {(data.rarities ?? []).some((row) => row.label === 'Rareté non renseignée') && <p>Une actualisation Scryfall complète les raretés du catalogue.</p>}
            <DistributionChart rows={data.rarities ?? []} palette={rarityPalette} facet="rarity" />
          </>
          : key === 'copies' ? <div className="statistics-composition">
            <div><h4>Finitions</h4><CompositionList rows={data.finishes ?? []} labels={finishLabels} facet="finish" /></div>
            <div><h4>États des cartes</h4><CompositionList rows={data.conditions ?? []} labels={conditionLabels} facet="condition" /></div>
          </div> : data.highest_prices.length ? <ul className="collection-tool-results insights-prices">
            {data.highest_prices.map((card, index) => <li key={`${card.id}-${index}`}><button type="button" aria-haspopup="dialog" onClick={() => setActiveCard(card)}>
              <span className="insights-price-art">{card.image_uri ? <img src={card.image_uri} alt="" loading="lazy" /> : <ImageOff aria-hidden="true" />}</span>
              <span><b>{card.name}{card.quantity > 1 && <span className="insights-price-quantity" aria-label={`${card.quantity} exemplaires`}>×{quantities.format(card.quantity)}</span>}</b><small>{card.set_code} · {card.lang.toUpperCase()} · {finishLabels[card.finish] ?? card.finish}</small></span>
              <strong>{euro.format(Number(card.price))}</strong>
            </button></li>)}
          </ul> : <p>Aucune carte cotée.</p>}
        </section>
      ))}
    </div>
    {activeCard && !hideValue && <MarketCardDialog key={`${activeCard.id}:${language}`} card={activeCard} language={language} onClose={() => setActiveCard(null)} />}
  </>;
}
