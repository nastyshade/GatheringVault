const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ts=require('typescript');
const React=require('react');
const {renderToStaticMarkup}=require('react-dom/server');
function load(file,overrides={}){
  const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,'..',file),'utf8'),{compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS}}).outputText;
  const module={exports:{}};
  new Function('require','module','exports',code)(name=>overrides[name]||(name==='./use-view-preference'?load('components/use-view-preference.ts'):require(name)),module,module.exports);
  return module.exports;
}
const filters=load('lib/deck-filter.ts');
const base={set_code:'TST',collector_number:'1',lang:'fr',image_uri:null,quantity:2};
const cards=[{...base,id:'a',name:'Forêt',english_name:'Forest',cmc:0,type_line:'Basic Land — Forest'},
{...base,id:'b',name:'Test',cmc:3,type_line:'Artifact Creature — Elf',creature_types:['Elf']},
{...base,id:'c',name:'Incomplete',cmc:null,type_line:null},
{...base,id:'d',name:'Double',cmc:4,type_line:'Creature — Human // Instant — Adventure',creature_types:['Human']}];
test('accent-insensitive and English search',()=>{assert.equal(filters.filterDeck(cards,'foret','','','')[0].id,'a');assert.equal(filters.filterDeck(cards,'forest','','','')[0].id,'a')});
test('combined filters and zero mana exclude unknown mana',()=>{assert.equal(filters.filterDeck(cards,'','Creature','Elf','3')[0].id,'b');assert.deepEqual(filters.filterDeck(cards,'','','','0').map(c=>c.id),['a']);assert.equal(filters.filterDeck(cards,'','Instant','','')[0].id,'d')});
test('deck renders cards and filters without a browser',()=>{
  const {DeckCards}=load('components/deck-cards.tsx',{'./card-context-actions':{CardContextActions:({children})=>children},'./card-sort':{CardSort:()=>null},'@/lib/card-sort':load('lib/card-sort.ts'),'./ui/toast':{toast:{add:()=>{}}},'./deck-values':load('components/deck-values.tsx'),'@/lib/deck-filter':filters,'@/lib/deck-statistics':load('lib/deck-statistics.ts'),'./vault-data':{useVault:()=>({profile:{card_language:'fr'}})},'./deck-analysis':{DeckAnalysis:()=>null},'./deck-statistics':{DeckStatistics:()=>null},'./price-history':load('components/price-history.tsx'),'./printing-replacement':load('components/printing-replacement.tsx',{'./ui/toast':{toast:{add:()=>{}}}}),'./mana-text':{ManaText:()=>null},'@/components/ui/dialog':new Proxy({},{get:()=>()=>null})});
  const html=renderToStaticMarkup(React.createElement(DeckCards,{cards,loading:false,onChange:async()=>{},onRemove:async()=>{}}));
  assert.match(html,/deck-binder/);assert.match(html,/Forêt/);assert.match(html,/Rechercher dans ce deck/);
});
