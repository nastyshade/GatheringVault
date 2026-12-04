import { cardWords, type StatCard } from './deck-statistics';

type AnalysisCard = StatCard & {
  oracle_text?: string | null;
  produced_mana?: string[] | null;
  missing_quantity?: number;
  price_eur?: string | null;
  price_eur_foil?: string | null;
  quantity: number;
  foil_quantity?: number;
  stock_variants?: { finish: string; quantity: number }[];
};

export function chanceOfDrawing(total: number, hits: number, draws: number) {
  let chanceOfMissing = 1;
  for (let index = 0; index < Math.min(draws, total); index++) {
    chanceOfMissing *= Math.max(0, total - hits - index) / (total - index);
  }
  return 1 - chanceOfMissing;
}

export function analyzeDeck(cards: AnalysisCard[]) {
  const categories = { lands: 0, acceleration: 0, draw: 0, interaction: 0 };
  const producers: Record<string, number> = {};
  let total = 0, missing = 0, missingUnpriced = 0, missingCost = 0, unknownRules = 0;
  for (const card of cards) {
    const count = card.quantity;
    const land = cardWords(card).includes('Land');
    const text = card.oracle_text?.toLowerCase() ?? '';
    total += count;
    if (land) categories.lands += count;
    if (!text) unknownRules += count;
    if (!land && (
      card.produced_mana?.length || /\badd (?:\{|one mana|two mana)|create .*\btreasure tokens?\b|search your library for .*\bland/.test(text)
    )) categories.acceleration += count;
    if (/\b(draw|draws) (?:a card|one|two|three|four|x|that many|cards)/.test(text)) categories.draw += count;
    if (/(?:counter target|destroy (?:target|all)|exile (?:target|all)|returns? target|deals? .* damage to (?:target|any target)|target .* sacrifices)/.test(text)) {
      categories.interaction += count;
    }
    for (const mana of new Set(card.produced_mana ?? [])) producers[mana] = (producers[mana] ?? 0) + count;
    const absent = Math.max(0, card.missing_quantity ?? 0);
    const linkedFoil = (card.stock_variants ?? []).filter((item) => ['foil', 'etched'].includes(item.finish))
      .reduce((sum, item) => sum + item.quantity, 0);
    const absentFoil = Math.max(0, Math.min(absent, (card.foil_quantity ?? 0) - linkedFoil));
    missing += absent;
    for (const [quantity, price] of [[absent - absentFoil, card.price_eur], [absentFoil, card.price_eur_foil]] as const) {
      if (price == null) missingUnpriced += quantity;
      else missingCost += quantity * Number(price);
    }
  }
  return { total, categories, producers, missing, missingCost, missingUnpriced, unknownRules };
}
