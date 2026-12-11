'use client';
import { useState } from 'react';
import { Search } from 'lucide-react';

export function CatalogSearch() {
  const [query, setQuery] = useState('');
  return <form className="catalog-search" action="/recherche" method="get">
    <label className="search">
      <select className="search-scope" name="mode" aria-label="Rechercher dans">
        <option value="vault">Collection</option>
        <option value="scryfall">Scryfall</option>
      </select>
      <input name="q" value={query} onChange={event => setQuery(event.target.value)} aria-label="Rechercher une carte" placeholder="Nom ou syntaxe Scryfall…" maxLength={500} required />
      <button type="submit" aria-label="Lancer la recherche"><Search size={20} /></button>
    </label>
  </form>;
}
