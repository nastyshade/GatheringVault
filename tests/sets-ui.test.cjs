const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..'),component=fs.readFileSync(path.join(root,'components/set-browser.tsx'),'utf8'),shell=fs.readFileSync(path.join(root,'app/page.tsx'),'utf8'),css=fs.readFileSync(path.join(root,'app/set-browser.css'),'utf8');
test('sets are navigable and expose ownership views and collection filters',()=>{
 assert.match(shell,/LibraryBig,"Sets"/);assert.match(shell,/initialSetCode=/);
 for(const value of ['Toutes','Possédées','Manquantes','Tous les types','Tous les manas'])assert.match(component,new RegExp(value));
 assert.match(component,/CardSort/);assert.match(component,/IntersectionObserver/);
});
test('set names are delivered by the API in the selected profile language',()=>{
 const api=fs.readFileSync(path.join(root,'server/app/sets.py'),'utf8');
 assert.match(api,/metadata_name_fr/);assert.match(api,/language == "fr"/);
});
test('missing set cards are visually distinct without hiding their identity',()=>{
 assert.match(component,/!card\.owned\s*\?\s*'missing'/);assert.match(css,/\.set-card\.missing img\s*\{[\s\S]*?filter:\s*grayscale\(1\)/);
 assert.match(component,/set\.owned_cards/);assert.match(component,/set\.total_cards/);
 assert.match(component,/className="set-symbol"/);assert.match(component,/item\.icon_uri/);
});
