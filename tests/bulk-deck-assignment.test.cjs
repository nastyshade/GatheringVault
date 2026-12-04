const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const source = fs.readFileSync(
  path.resolve(__dirname, '../components/collection-detail.tsx'),
  'utf8',
);

test('collection selection exposes bulk deck assignment', () => {
  assert.match(source, /Affecter la sélection \(\{chosen\.size\}\)/);
  assert.match(source, /\/cards\/bulk/);
  assert.match(source, /body: JSON\.stringify\(\{ items \}\)/);
  assert.match(source, /variant\.available_quantity \?\? variant\.quantity/);
  assert.match(source, /Tous les exemplaires disponibles/);
  assert.doesNotMatch(source, /Quantité par carte/);
  assert.match(source, /Affecter toute la collection/);
  assert.match(source, /api\/spaces\/\$\{selected\.id\}\/decks\/\$\{deckId\}/);
});
