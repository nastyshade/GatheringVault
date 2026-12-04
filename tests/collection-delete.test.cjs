const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const root = path.resolve(__dirname, '..');

test('collection deletion requires its exact name and warns about deck entries', () => {
  const view = fs.readFileSync(path.join(root, 'components/live-views.tsx'), 'utf8');
  const detail = fs.readFileSync(path.join(root, 'components/collection-detail.tsx'), 'utf8');
  assert.match(view, /deleteConfirmation !== selected\.name/);
  assert.match(view, /saisissez <b>\{selected\?\.name\}<\/b>/);
  assert.match(view, /Les cartes déjà utilisées dans un deck y resteront signalées comme absentes/);
  assert.doesNotMatch(detail, /!allCards && selected\.total_cards === 0/);
  assert.match(detail, /\{!allCards && \(/);
});

test('missing deck stock stays visible with a dedicated visual state', () => {
  const deck = fs.readFileSync(path.join(root, 'components/deck-cards.tsx'), 'utf8');
  const css = fs.readFileSync(path.join(root, 'app/globals.css'), 'utf8');
  assert.match(deck, /deck-entry-missing/);
  assert.match(deck, /Absent dans la collection/);
  assert.match(css, /\.deck-entry-missing[\s\S]*grayscale\(1\)/);
});
