const assert = require('node:assert/strict');
const { readFileSync, writeFileSync } = require('node:fs');
const { createRequire } = require('node:module');
const { resolve } = require('node:path');
const ts = require('typescript');

const root = resolve(__dirname, '..');
const read = (path) => readFileSync(resolve(root, path), 'utf8');
const metadata = JSON.parse(read('package.json'));
const source = resolve(root, 'lib/releases.ts');
const versions = { exports: {} };
const releaseSource = ts.transpileModule(read('lib/releases.ts'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, esModuleInterop: true },
}).outputText;
new Function('require', 'module', 'exports', releaseSource)(createRequire(source), versions, versions.exports);

const { APP_VERSION, RELEASE_CYCLE, releases } = versions.exports;
assert.match(APP_VERSION, /^\d+\.\d+\.\d+$/);
assert.equal(APP_VERSION, metadata.version);
assert.equal(releases[0]?.version, APP_VERSION, 'Ajoutez la nouvelle version en tête de lib/releases.ts.');
assert.equal(new Set(releases.map(({ version }) => version)).size, releases.length, 'Version dupliquée dans le journal.');

// Distinct names for minor versions, stable names for their patches.
const minorTitles = new Map();
for (const { version, title, retrospective } of releases) {
  const [major, minor] = version.split('.').map(Number);
  if (retrospective || major < 1 || (major === 1 && minor < 9)) continue;
  const family = major + '.' + minor;
  assert.ok(title.trim(), 'Nom de version manquant pour ' + version);
  if (minorTitles.has(family)) {
    assert.equal(title, minorTitles.get(family), 'Les correctifs de ' + family + ' doivent conserver le même nom.');
  } else {
    assert.ok(![...minorTitles.values()].includes(title), 'Choisissez un nom distinct pour ' + family + '.');
    minorTitles.set(family, title);
  }
}

const readme = read('README.md');
const badge = /\[!\[Version\]\(https:\/\/img\.shields\.io\/badge\/version-[\d.]+-d7553d\?style=for-the-badge\)\]\(lib\/releases\.ts\)/;
assert.match(readme, badge, 'Badge de version introuvable dans le README.');

const lock = JSON.parse(read('package-lock.json'));
lock.version = APP_VERSION;
lock.packages[''].version = APP_VERSION;

const history = [
  '# Journal des versions',
  '',
  'Ce fichier est généré depuis le journal intégré à GatheringVault.',
  '',
  'Cycle actuel · ' + RELEASE_CYCLE,
  '',
  ...releases.flatMap((release) => [
    '## ' + release.version + ' · ' + release.title,
    '',
    ...(release.retrospective ? ['Historique reconstitué.', ''] : []),
    ...release.changes.map((change) => '- ' + change),
    '',
  ]),
].join('\n');

const generated = {
  'server/app/version.py': '# Généré par npm run release:sync.\nAPP_VERSION = "' + APP_VERSION + '"\n',
  'CHANGELOG.md': history,
  'README.md': readme.replace(badge, '[![Version](https://img.shields.io/badge/version-' + APP_VERSION + '-d7553d?style=for-the-badge)](lib/releases.ts)'),
  'package-lock.json': JSON.stringify(lock, null, 2) + '\n',
};

let stale = false;
for (const [path, expected] of Object.entries(generated)) {
  let current;
  try {
    current = read(path).replace(/\r\n/g, '\n');
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
  if (current === expected.replace(/\r\n/g, '\n')) continue;
  if (process.argv.includes('--check')) {
    console.error(path + ' doit être synchronisé avec npm run release:sync.');
    stale = true;
  } else {
    writeFileSync(resolve(root, path), expected);
  }
}
if (stale) process.exitCode = 1;
else console.log('Version cohérente : ' + APP_VERSION);
