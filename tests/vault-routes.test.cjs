const test=require("node:test"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),ts=require("typescript");
const root=path.join(__dirname,"..");
function load(file){const mod={exports:{}};const code=ts.transpileModule(fs.readFileSync(path.join(root,file),"utf8"),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;new Function("require","module","exports",code)(require,mod,mod.exports);return mod.exports}
const {readVaultLocation,vaultPath}=load("lib/vault-routes.ts");
test("every private section has a stable round-trip URL",()=>{
 const views=["dashboard","statistics","collection","tags","wishlist","scanner","decks","sets","locations","transfer","profile","sharing","admin"];
 for(const view of views){const url=vaultPath(view);assert.equal(readVaultLocation(url).view,view)}
});
test("collection and deck details survive direct links",()=>{
 const id="12345678-1234-1234-1234-123456789abc";
 assert.deepEqual(readVaultLocation(vaultPath("collection",id)),{view:"collection",collectionId:id});
 assert.deepEqual(readVaultLocation(vaultPath("decks",id)),{view:"decks",deckId:id});
 assert.deepEqual(readVaultLocation("/","?deck="+id),{view:"decks",deckId:id});
 assert.deepEqual(readVaultLocation("/collections/all"),{view:"collection",collectionId:"all"});
 assert.deepEqual(readVaultLocation("/sets/lea"),{view:"sets",setCode:"lea"});
 assert.equal(vaultPath("sets","LEA"),"/sets/lea");
});
test("the shell and entity views participate in browser history",()=>{
 const shell=fs.readFileSync(path.join(root,"app/page.tsx"),"utf8"),views=fs.readFileSync(path.join(root,"components/live-views.tsx"),"utf8");
 assert.match(shell,/addEventListener\("popstate"/);assert.match(shell,/pushState/);
 assert.match(shell,/initialCollectionId=/);assert.match(shell,/initialDeckId=/);
 assert.match(views,/onNavigate\?\.\(space\.id\)/);assert.match(views,/onNavigate\?\.\(d\.id\)/);
});
