import { vaultPath } from './vault-routes';

const facets = {
  color: 'Couleur', set: 'Édition', type: 'Type', rarity: 'Rareté', legendary: 'Statut légendaire',
  lang: 'Langue physique', finish: 'Finition', condition: 'État',
};
export type InventoryFacet = keyof typeof facets;
export type Drilldown = { facet: InventoryFacet; value: string };

export const finishLabels: Record<string, string> = { normal: 'Normale', foil: 'Foil', etched: 'Foil gravée' };
export const conditionLabels: Record<string, string> = { mint: 'Neuve', near_mint: 'Quasi neuve', excellent: 'Excellente', good: 'Bonne', light_played: 'Légèrement jouée', played: 'Jouée', poor: 'Abîmée' };
export const languageLabels: Record<string, string> = { fr: 'Français', en: 'Anglais', de: 'Allemand', it: 'Italien', es: 'Espagnol', pt: 'Portugais', ja: 'Japonais', ko: 'Coréen', ru: 'Russe', zhs: 'Chinois simplifié', zht: 'Chinois traditionnel' };

export function drilldownPath(facet: InventoryFacet, value: string) {
  return `${vaultPath('collection', 'all')}?${new URLSearchParams({ facet, facet_value: value })}`;
}

export function readDrilldown(search: string): Drilldown | null {
  const params = new URLSearchParams(search);
  const facet = params.get('facet');
  const value = params.get('facet_value');
  return facet && Object.hasOwn(facets, facet) && value && value.length <= 100 ? { facet: facet as InventoryFacet, value } : null;
}

export function drilldownLabel({ facet, value }: Drilldown) {
  const name = facet === 'lang' ? languageLabels[value] : facet === 'finish' ? finishLabels[value] : facet === 'condition' ? conditionLabels[value] : facet === 'set' && value !== 'Autres éditions' ? value.toUpperCase() : value;
  return `${facets[facet]} · ${name ?? value}`;
}
