const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ts=require('typescript');
const React=require('react');
const {renderToStaticMarkup}=require('react-dom/server');
const root=path.join(__dirname,'..');
const source=fs.readFileSync(path.join(root,'components/advanced-settings.tsx'),'utf8');
const compiled=ts.transpileModule(source,{reportDiagnostics:true,compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS}});
const mod={exports:{}};
const overrides={'./ui/toast':{toast:{add:()=>{}}},
  './vault-data':{useVault:()=>({refresh:async()=>{},profile:{is_admin:true}})},
  '@/components/ui/dialog':new Proxy({},{get:()=>()=>null}),
  '@/components/ui/input':{Input:props=>React.createElement('input',props)},
  '@/components/ui/progress':{Progress:()=>null},
};
new Function('require','module','exports',compiled.outputText)(name=>overrides[name]||require(name),mod,mod.exports);
test('modified components have no syntax errors',()=>{
  for(const file of ['advanced-settings.tsx','live-views.tsx','vault-data.tsx','collection-detail.tsx','deck-cards.tsx']){
    const result=ts.transpileModule(fs.readFileSync(path.join(root,'components',file),'utf8'),{reportDiagnostics:true,compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS}});
    assert.deepEqual(result.diagnostics.filter(d=>d.category===ts.DiagnosticCategory.Error),[],file);
  }
});
test('display preferences render selected options and density',()=>{
  const html=renderToStaticMarkup(React.createElement(mod.exports.DisplaySettings,{value:{text_size:'large',default_view:'binder',binder_columns:7,valuation_method:'scryfall'},onChange:()=>{}}));
  assert.match(html,/aria-pressed="true"[^>]*>Grande/);
  assert.match(html,/aria-pressed="true"[^>]*>Classeur/);
  assert.match(html,/value="7"/);
  assert.match(html,/Scryfall uniquement/);
});
test('maintenance initially has no fabricated success and offers password and price controls',()=>{
  const personal=renderToStaticMarkup(React.createElement(mod.exports.MaintenanceSettings));
  const html=renderToStaticMarkup(React.createElement(mod.exports.MaintenanceSettings,{adminOnly:true}));
  assert.doesNotMatch(personal,/Sauvegarder maintenant|Actualiser maintenant/);
  assert.doesNotMatch(html,/Changer le mot de passe|Effacer tous les prix manuels/);
  assert.match(html,/Aucune exécution enregistrée/);
  assert.match(html,/Sauvegarder maintenant/);
  assert.match(personal,/Changer le mot de passe/);
  assert.match(personal,/Effacer tous les prix manuels/);
  assert.doesNotMatch(html,/API : accessible/);
});
