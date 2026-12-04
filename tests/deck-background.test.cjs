const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ts=require('typescript');
const src=fs.readFileSync(path.join(__dirname,'../components/live-views.tsx'),'utf8');
const sf=ts.createSourceFile('views.tsx',src,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
let fn;function walk(n){if(ts.isFunctionDeclaration(n)&&n.name?.text==='openDeck')fn=n;ts.forEachChild(n,walk)}walk(sf);
const code=ts.transpileModule(fn.getText(sf),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
function setup(ok){
 const loading=[],cards=[],notices=[],selected=[],toasts=[],commanders=[];
 const handler=new Function('deckRequest','setNotice','setSelected','setDeckLoading','selected','setCards','setCommanderId','fetch','profile','toast','currentDeck',code+';return openDeck;')(
 {current:0},v=>notices.push(v),v=>selected.push(v),v=>loading.push(v),{id:'deck'},v=>cards.push(v),
 v=>commanders.push(v),async()=>({ok,json:async()=>({cards:[{id:'card',quantity:9}],commander_id:'card'})}),{card_language:'original'},{add:v=>toasts.push(v)},{current:'deck'});
 return {handler,loading,cards,notices,selected,toasts,commanders};
}
test('background refresh retains list and does not restart page loading',async()=>{
 const s=setup(true);assert.equal(await s.handler({id:'deck'},true),true);
 assert.ok(!s.loading.includes(true));assert.deepEqual(s.selected,[]);assert.deepEqual(s.notices,[]);
 assert.equal(s.cards.length,1);assert.equal(s.cards[0][0].quantity,9);
 assert.deepEqual(s.commanders,['card']);
});
test('failed background refresh keeps existing cards and warns that mutation was saved',async()=>{
 const s=setup(false);assert.equal(await s.handler({id:'deck'},true),false);
 assert.deepEqual(s.cards,[]);assert.deepEqual(s.notices,[]);assert.equal(s.toasts[0].type,'warning');
 assert.match(s.toasts[0].title,/enregistrée/);
});
test('background update for a previous deck is ignored',async()=>{
 const s=setup(true);assert.equal(await s.handler({id:'old-deck'},true),false);
 assert.deepEqual(s.cards,[]);assert.deepEqual(s.loading,[]);
});
test('pagination reset depends on filters, not updated card data',()=>{
 const content=fs.readFileSync(path.join(__dirname,'../components/deck-cards.tsx'),'utf8');
 assert.match(content,/setVisible\(40\)[\s\S]{0,120}\[query, type, subtype, mana, sort, direction\]/);
});
