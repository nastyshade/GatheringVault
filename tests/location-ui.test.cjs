const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..');
const read=file=>fs.readFileSync(path.join(root,file),'utf8');

test('location view is read-only and exposes the requested estimates',()=>{
 const view=read('components/location-view.tsx'),shell=read('app/page.tsx');
 assert.match(shell,/"locations",Locate,"Emplacement"/);
 assert.match(view,/Classeur/);assert.match(view,/Doublon/);assert.match(view,/deck_count/);assert.match(view,/Total/);
 assert.match(view,/quantit.s ne sont jamais ajout.es au stock/);
 assert.match(view,/Aller au module d.import/);
 assert.doesNotMatch(view,/\/api\/import\/manabox['"]/);
});

test('location results retain explicit zero-stock, unresolved and inconsistent states',()=>{
 const view=read('components/location-view.tsx');
 assert.match(view,/Reconnue, mais non poss.d.e/);
 assert.match(view,/Non reconnue/);
 assert.match(view,/Incoh.rence : davantage d.exemplaires affect.s que poss.d.s/);
 assert.match(view,/item\.deck_copies/);
});
