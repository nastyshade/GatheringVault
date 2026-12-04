const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ts=require('typescript');
const React=require('react');
const {renderToStaticMarkup}=require('react-dom/server');
function compile(src){return ts.transpileModule(src,{compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText}
function load(file){const m={exports:{}};new Function('require','module','exports',compile(fs.readFileSync(path.join(__dirname,'..',file),'utf8')))(require,m,m.exports);return m.exports}
const {deckQuantityMessage}=load('lib/deck-feedback.ts');
test('quantity feedback describes the actual delta',()=>{
 assert.match(deckQuantityMessage('Forest',1,2),/1 exemplaire ajouté \(total : 2\)/);
 assert.match(deckQuantityMessage('Forest',2,1),/1 exemplaire retiré/);
 assert.match(deckQuantityMessage('Forest',1,4),/3 exemplaires ajoutés/);
});
test('real plus handler clears stale deletion message and announces addition',async()=>{
 const src=fs.readFileSync(path.join(__dirname,'../components/live-views.tsx'),'utf8');
 const sf=ts.createSourceFile('views.tsx',src,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
 let fn;function walk(n){if(ts.isFunctionDeclaration(n)&&n.name?.text==='changeDeckCard')fn=n;ts.forEachChild(n,walk)}walk(sf);assert.ok(fn);
 let notice={text:'Forest retirée du deck.'};
 const handler=new Function('fetch','selected','setNotice','openDeck','removeDeckCard','deckQuantityMessage','toast',compile(fn.getText(sf))+';return changeDeckCard;')(
 async(url,opt)=>{assert.equal(opt.method,'PATCH');assert.equal(JSON.parse(opt.body).quantity,2);return {ok:true}},
 {id:'deck'},v=>notice=v,async(d,background)=>{assert.equal(background,true);return true},()=>{throw Error('unexpected deletion')},deckQuantityMessage,{add:v=>notice={text:v.title}});
 await handler({id:'card',name:'Forest',quantity:1},2);
 assert.match(notice.text,/ajouté/);assert.doesNotMatch(notice.text,/retir/);
});
test('values render total, finish prices and missing-price warning',()=>{
 const {DeckValue,DeckCardValue}=load('components/deck-values.tsx');
 const card={quantity:3,foil_quantity:1,price_eur:'2',price_eur_foil:null,estimated_value:'4.00',unpriced_quantity:1};
 const html=renderToStaticMarkup(React.createElement(DeckValue,{cards:[card],loading:false}));
 assert.match(html,/4,00/);assert.match(html,/estimation partielle/);assert.match(html,/hors filtres/);
 const row=renderToStaticMarkup(React.createElement(DeckCardValue,{card}));
 assert.match(row,/Normal/);assert.match(row,/Foil/);assert.match(row,/sans prix/);
});
