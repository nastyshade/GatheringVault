const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ts=require('typescript');
const React=require('react');
const {renderToStaticMarkup:render}=require('react-dom/server');
const root=path.join(__dirname,'..');
function load(file,overrides={}){
 const result=ts.transpileModule(fs.readFileSync(path.join(root,file),'utf8'),{reportDiagnostics:true,compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}});
 assert.deepEqual(result.diagnostics.filter(d=>d.category===ts.DiagnosticCategory.Error),[],file);
 const m={exports:{}};new Function('require','module','exports',result.outputText)(id=>overrides[id]||(id==='./use-view-preference'?load('components/use-view-preference.ts'):require(id)),m,m.exports);return m.exports;
}
const ui={'./ui/toast':{toast:{add:()=>{}}},'@/components/ui/dialog':new Proxy({},{get:()=>()=>null}),'@/components/ui/input':{Input:p=>React.createElement('input',p)},'@/components/ui/checkbox':{Checkbox:()=>null}};
const themes=load('components/theme-config.ts');
const shared={'./theme-config':themes,'./sharing-controls':{sharingApi:async()=>({}),LinkField:()=>null}};
const library=load('components/library-public.tsx',{...ui,...shared});
const sample={name:'Ma bibliothèque',theme:'blue-green',collections:[{id:'one',name:'Set',cover_image:null}],decks:[{id:'two',name:'Deck',cover_image:null}],cards:[],has_more:false,filters:{mana_values:[0,3],creature_types:['Elf']},show_counts:true,show_value:true,stats:{collections:{total_cards:123,unique_cards:45,total_value:'42.50'},decks:{total_cards:60,unique_cards:12,total_value:'18.00'}}};
test('public widgets obey owner visibility choices',()=>{
 let html=render(React.createElement(library.LibraryStats,{data:sample}));
 assert.match(html,/123/);assert.match(html,/42,50/);assert.match(html,/ne sont pas ajoutées/);
 html=render(React.createElement(library.LibraryStats,{data:{...sample,show_counts:false}}));
 assert.doesNotMatch(html,/123|impressions uniques/);assert.match(html,/42,50/);
 html=render(React.createElement(library.LibraryStats,{data:{...sample,show_value:false}}));
 assert.match(html,/123/);assert.doesNotMatch(html,/42,50|valeur estimée/);
 assert.equal(render(React.createElement(library.LibraryStats,{data:{...sample,show_counts:false,show_value:false}})),'');
});
test('sharing controls render explicit scope, widgets, title and theme',()=>{
 const data={title:'Bibliothèque partagée',theme:'black-red',enabled:false,all_collections:false,collection_ids:[],deck_ids:[],show_counts:true,show_value:false,token:null,collections:sample.collections,decks:sample.decks,legacy:[]};
 let state=0;
 const hooks={...React,useState:init=>{state++;return [state===1||state===2?data:typeof init==='function'?init():init,()=>{}]},useEffect:()=>{}};
 const mod=load('components/library-sharing.tsx',{...ui,...shared,react:hooks});
 const html=render(React.createElement(mod.LibrarySharing));
 assert.match(html,/Choisir les collections/);assert.match(html,/Decks à partager/);assert.match(html,/Prix|prix/);
 assert.match(html,/ne sont pas publiés/);assert.match(html,/Enregistrer le partage/);
 assert.doesNotMatch(html,/partage#/);
});
test('public page renders filters, resources and readonly card rows in shared theme',()=>{
 let state=0;
 const hooks={...React,useState:init=>{state++;return [state===1?'x'.repeat(43):state===2?{...sample,cards:[{id:'c',name:'Forest',resource_id:'one',quantity:2,foil_quantity:0,lang:'en',finish:'normal',set_code:'m21',collector_number:'273',type_line:'Basic Land',image_uri:null,total_value:'4.00'}]}:typeof init==='function'?init():init,()=>{}]},useEffect:()=>{}};
 const mod=load('components/library-public.tsx',{...ui,...shared,react:hooks});
 const html=render(React.createElement(mod.PublicLibrary));
 for(const text of ['Forest','Valeur de mana','Couleur','Réinitialiser','Lecture seule','Vue classeur','Vue liste'])assert.match(html,new RegExp(text));
 assert.match(html,/themes\/blue-green.png/);
 assert.doesNotMatch(html,/Supprimer|Scanner|Ajouter|Modifier/);
});
test('avatar navigation and the separate collection and deck-list import views',()=>{
 const home=fs.readFileSync(path.join(root,'app/page.tsx'),'utf8');
 const views=fs.readFileSync(path.join(root,'components/live-views.tsx'),'utf8');
 const detail=fs.readFileSync(path.join(root,'components/collection-detail.tsx'),'utf8');
 assert.match(home,/openAdmin=/);assert.match(home,/<LibrarySharing\/>/);
 assert.match(home,/[\x27"]sharing[\x27"],Share2,[\x27"]Partage[\x27"]/);assert.doesNotMatch(detail,/CollectionSharing/);
 const importer=fs.readFileSync(path.join(root,'components/manabox-import.tsx'),'utf8');
 assert.ok(views.indexOf('<ManaboxImport onImported=')<views.indexOf('className="export-card"'));
 assert.match(importer,/Collection existante/);assert.match(importer,/Nouvelle collection/);
 assert.match(importer,/form\.append\('collection_id', targetId\)/);
 assert.doesNotMatch(views,/DeckTextImport|Importer un deck ManaBox/);
 assert.match(views,/<ExternalDeckImport /);
 assert.match(views,/settings-page/);
});
