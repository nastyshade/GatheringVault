'use client';

import { useState } from 'react';

const fields = {
  name: 'Nom de la carte', quantity: 'Quantité', edition: 'Édition',
  collector_number: 'Numéro de carte', finish: 'Finition', lang: 'Langue', section: 'Section',
} as const;
type Column = keyof typeof fields;
export type ColumnMapping = { delimiter: ',' | ';' | '\t'; columns: Record<Column, number | null> };

export function DeckCsvMapping({ readFile, mapping, blocked, onApply }: {
  readFile: () => Promise<File>;
  mapping: ColumnMapping | null;
  blocked: boolean;
  onApply: (file: File, mapping: ColumnMapping) => void;
}) {
  const [data, setData] = useState<{ file: File; headers: string[]; mapping: ColumnMapping } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function open() {
    setLoading(true);
    setError('');
    try {
      const file = await readFile();
      const form = new FormData();
      form.append('file', file);
      const response = await fetch('/api/import/decklist/csv-columns', { method: 'POST', body: form });
      const result = await response.json() as ColumnMapping & { headers: string[]; detail?: unknown };
      if (!response.ok) throw Error(typeof result.detail === 'string' ? result.detail : 'Colonnes introuvables.');
      setData({ file, headers: result.headers, mapping: mapping ?? { delimiter: result.delimiter, columns: result.columns } });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Impossible de lire l’en-tête CSV.');
    } finally {
      setLoading(false);
    }
  }

  if (!data) return <div>
    <button type="button" className="dialog-secondary" disabled={blocked || loading} onClick={() => void open()}>
      {loading ? 'Lecture de l’en-tête…' : 'Associer les colonnes du CSV'}
    </button>
    {error && <p role="alert">{error}</p>}
  </div>;

  const selections = Object.values(data.mapping.columns).filter((index) => index != null);
  const valid = data.mapping.columns.name != null && data.mapping.columns.quantity != null &&
    new Set(selections).size === selections.length;

  return <fieldset className="csv-column-mapping">
    <legend>Correspondance des colonnes</legend>
    <div>
      {(Object.keys(fields) as Column[]).map((field) => <label key={field}>{fields[field]}
        <select disabled={blocked} value={data.mapping.columns[field] ?? ''} onChange={(event) => {
          const index = event.target.value === '' ? null : Number(event.target.value);
          setData({ ...data, mapping: { ...data.mapping, columns: { ...data.mapping.columns, [field]: index } } });
        }}>
          <option value="">{field === 'name' || field === 'quantity' ? 'Choisir une colonne' : 'Ignorer'}</option>
          {data.headers.map((header, index) => <option key={index} value={index}>{index + 1}. {header || 'Sans nom'}</option>)}
        </select>
      </label>)}
    </div>
    <div className="collection-tool-controls">
      <button type="button" className="dialog-secondary" disabled={blocked || !valid} onClick={() => {
        onApply(data.file, data.mapping);
        setData(null);
      }}>Analyser avec ces colonnes</button>
      <button type="button" className="dialog-secondary" disabled={blocked} onClick={() => setData(null)}>Fermer</button>
    </div>
    {new Set(selections).size < selections.length && <p role="status">Choisissez une colonne différente pour chaque champ.</p>}
  </fieldset>;
}
