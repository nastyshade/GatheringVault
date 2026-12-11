'use client';

import { useEffect, useState } from 'react';
import { ExternalLink } from 'lucide-react';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from './ui/dialog';
import { ManaText } from './mana-text';
import { PriceHistory } from './price-history';
import { conditionLabels, finishLabels } from '@/lib/inventory-drilldown';

export type MarketCard = { id: string; name: string; set_code: string; lang: string; finish: string; price: string; image_uri?: string | null };
type CardDetail = {
  name: string; english_name: string; set_name?: string; collector_number: string; mana_cost?: string;
  image_uri?: string | null; type_line?: string; oracle_text?: string; flavor_text?: string; rarity?: string;
  artist?: string; released_at?: string; power?: string; toughness?: string; loyalty?: string; scryfall_uri?: string;
  price_eur?: string; price_eur_foil?: string; legalities?: Record<string, string>;
  card_faces?: { name?: string; mana_cost?: string; oracle_text?: string }[];
  decks?: { id: string; name: string; quantity: number; set_code: string; collector_number: string }[];
  owned?: { id: string; space: string; space_id: string; quantity: number; set_code: string; collector_number: string; lang: string; finish: string; condition: string }[];
};
const euro = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });

export function MarketCardDialog({ card, language, onClose }: { card: MarketCard; language: string; onClose: () => void }) {
  const [detail, setDetail] = useState<CardDetail | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const suffix = language === 'fr' || language === 'en' ? `?display_lang=${language}` : '';
    fetch(`/api/catalog/${card.id}${suffix}`, { signal: controller.signal })
      .then((response) => { if (!response.ok) throw Error(); return response.json() as Promise<CardDetail>; })
      .then((data) => { if (!controller.signal.aborted) setDetail(data); })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [card.id, language]);
  const image = detail?.image_uri ?? card.image_uri;
  const metadata = [
    ['Édition', detail?.set_name ?? card.set_code], ['Numéro', detail?.collector_number], ['Rareté', detail?.rarity],
    ['Artiste', detail?.artist], ['Parution', detail?.released_at], ['Force / endurance', detail?.power == null ? null : `${detail.power} / ${detail.toughness}`],
    ['Loyauté', detail?.loyalty], ['Prix Scryfall', detail?.price_eur == null ? null : euro.format(Number(detail.price_eur))],
    ['Prix foil Scryfall', detail?.price_eur_foil == null ? null : euro.format(Number(detail.price_eur_foil))],
  ];
  return <Dialog open onOpenChange={(open) => { if (!open) onClose(); }}>
    <DialogContent className="vault-dialog card-detail-dialog">
      <DialogHeader><DialogTitle>{detail?.name ?? card.name}</DialogTitle>
        <DialogDescription>{card.set_code} · {card.lang.toUpperCase()} · {finishLabels[card.finish] ?? card.finish} · {euro.format(Number(card.price))} estimés par exemplaire</DialogDescription>
      </DialogHeader>
      <div className="card-detail-layout">
        <div className="card-detail-art">{image && <img src={image} alt={detail?.name ?? card.name} />}</div>
        <div className="card-detail-data">
          <section>
            {error ? <p role="alert">Fiche indisponible.</p> : !detail ? <p role="status">Chargement de la fiche…</p> : <>
              {detail.english_name !== detail.name && <h3>{detail.english_name}</h3>}
              {detail.mana_cost && <ManaText text={detail.mana_cost} />}
              {detail.type_line && <p><b>{detail.type_line}</b></p>}
              {detail.oracle_text && <p className="oracle-text"><ManaText text={detail.oracle_text} /></p>}
              {detail.flavor_text && <blockquote>{detail.flavor_text}</blockquote>}
              {detail.card_faces?.map((face, index) => <div key={index}><h4>{face.name}</h4>{face.mana_cost && <ManaText text={face.mana_cost} />}{face.oracle_text && <p className="oracle-text"><ManaText text={face.oracle_text} /></p>}</div>)}
            </>}
          </section>
          <dl>{metadata.filter(([, value]) => value).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
          {detail?.owned?.length ? <section><h4>Mes éditions et exemplaires</h4><ul className="collection-tool-results">
            {detail.owned.map((item) => <li key={item.id}><span><a href={`/collections/${item.space_id}`}>{item.space}</a> · {item.set_code} n° {item.collector_number} · {item.lang.toUpperCase()} · {finishLabels[item.finish] ?? item.finish} · {conditionLabels[item.condition] ?? item.condition}</span><strong>×{item.quantity}</strong></li>)}
          </ul></section> : null}
          {!!detail?.decks?.length && <section><h4>Mes decks</h4><ul className="collection-tool-results">
            {detail.decks.map((item, index) => <li key={item.id + '-' + index}><span><a href={`/decks/${item.id}`}>{item.name}</a> · {item.set_code} nº {item.collector_number}</span><strong>×{item.quantity}</strong></li>)}
          </ul></section>}
          {detail?.legalities && <details><summary>Légalité par format</summary><dl>{Object.entries(detail.legalities).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl></details>}
          <PriceHistory title="Historique des prix Scryfall" url={`/api/history/price/${card.id}`} market />
          {detail?.scryfall_uri && <a className="dialog-secondary" href={detail.scryfall_uri} target="_blank" rel="noreferrer"><ExternalLink /> Voir sur Scryfall</a>}
        </div>
      </div>
    </DialogContent>
  </Dialog>;
}
