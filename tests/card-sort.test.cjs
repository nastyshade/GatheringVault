const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),ts=require('typescript');
function load(file){const mod={exports:{}};const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,'..',file),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;new Function('require','module','exports',code)(require,mod,mod.exports);return mod.exports}
const {sortCards,colorRank}=load('lib/card-sort.ts');
const cards=[{id:'b',name:'B',collector_number:'10',cmc:3,colors:['U'],type_line:'Instant',quantity:5,unit_price:'3'},{id:'a',name:'A',collector_number:'2',cmc:0,colors:[],type_line:'Basic Land',quantity:10,unit_price:'1'},{id:'c',name:'C',collector_number:'100a',cmc:null,colors:['W','U'],type_line:null,quantity:1}];
test('all sort modes, directions, missing values and input immutability',()=>{
 const ids=(key,dir='asc')=>sortCards(cards,key,dir).map(c=>c.id);
 assert.deepEqual(ids('default'),['b','a','c']);assert.deepEqual(ids('mana'),['a','b','c']);assert.deepEqual(ids('mana','desc'),['b','a','c']);
 assert.deepEqual(ids('color'),['a','b','c']);assert.deepEqual(ids('quantity'),['c','b','a']);assert.deepEqual(ids('quantity','desc'),['a','b','c']);assert.deepEqual(ids('type'),['a','b','c']);
 assert.deepEqual(ids('price'),['a','b','c']);assert.deepEqual(ids('price','desc'),['b','a','c']);
 assert.deepEqual(ids('collector'),['a','b','c']);assert.deepEqual(ids('collector','desc'),['c','b','a']);
 assert.deepEqual(cards.map(c=>c.id),['b','a','c']);assert.equal(colorRank(['U','W']),colorRank(['W','U']));assert.ok(colorRank(['G'])<colorRank(['W','U']));
});
test('dashboard dates never fabricate timestamps',()=>{const {scheduleDate}=load('components/dashboard-status.tsx');assert.equal(scheduleDate(null),'Non disponible');assert.equal(scheduleDate('bad-date'),'Non disponible');assert.notEqual(scheduleDate('2026-09-04T12:00:00Z'),'Non disponible')});
test('rarity follows catalogue order and keeps unknown values last',()=>{
 const printings=[{...cards[0],rarity:'mythic'},{...cards[1],rarity:'uncommon'},cards[2]];
 assert.deepEqual(sortCards(printings,'rarity','asc').map(card=>card.id),['a','b','c']);
 assert.deepEqual(sortCards(printings,'rarity','desc').map(card=>card.id),['b','a','c']);
});
test('collection sorting is sent before paging, obsolete requests are aborted',()=>{
 const source=fs.readFileSync(path.join(__dirname,'../components/collection-detail.tsx'),'utf8');
 assert.match(source,/sort_by:\s*sort,\s*sort_direction:\s*direction/);assert.match(source,/request.current\?\.abort\(\)/);assert.match(source,/if\s*\(controller.signal.aborted\)\s*return/);
});
