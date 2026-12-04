const assert = require('node:assert/strict');
const { readFileSync, existsSync } = require('node:fs');
const { join } = require('node:path');
const test = require('node:test');

const root = join(__dirname, '..');
const readme = readFileSync(join(root, 'README.md'), 'utf8');

test('README references existing repository files and section headings', () => {
  const headings = new Set(
    [...readme.matchAll(/^#{1,6} (.+)$/gm)].map(([, heading]) =>
      heading.toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, '').replaceAll(' ', '-'),
    ),
  );
  for (const [, anchor] of readme.matchAll(/<a name="([^"]+)"><\/a>/g)) headings.add(anchor);
  for (const [, markdown, html] of readme.matchAll(/\]\(([^)\s]+)\)|\b(?:src|href)="([^"]+)"/g)) {
    const url = markdown || html;
    if (!url || /^https?:\/\//.test(url)) continue;
    const [path, anchor] = url.split('#');
    if (path) assert.ok(existsSync(join(root, decodeURIComponent(path))), url);
    else if (anchor) assert.ok(headings.has(decodeURIComponent(anchor)), url);
  }
});
