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
  const module={exports:{}};
  new Function('require','module','exports',result.outputText)(id=>overrides[id]||(id==='./use-view-preference'?load('components/use-view-preference.ts'):require(id)),module,module.exports);
  return module.exports;
}
const ui={'./ui/toast':{toast:{add:()=>{}}},
  '@/components/ui/dialog':new Proxy({},{get:()=>()=>null}),
  '@/components/ui/input':{Input:props=>React.createElement('input',props)},
  '@/components/ui/checkbox':{Checkbox:()=>null},
  '@/components/ui/progress':{Progress:()=>null},
};
test('public library gets extra time and reports timeouts in French', async () => {
  const source = fs.readFileSync(path.join(root, 'components/sharing-controls.tsx'), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS } }).outputText;
  const mod = { exports: {} };
  const delays = [];
  new Function('require', 'module', 'exports', 'setTimeout', 'clearTimeout', 'fetch', code)(
    (id) => ui[id] || require(id), mod, mod.exports,
    (cancel, delay) => { delays.push(delay); cancel(); return 1; }, () => {},
    (_url, { signal }) => Promise.reject(signal.reason),
  );
  await assert.rejects(mod.exports.sharingApi('public/library', 'POST', {}), /Le serveur met trop de temps/);
  await assert.rejects(mod.exports.sharingApi('sharing'), /Le serveur met trop de temps/);
  assert.deepEqual(delays, [45000, 15000]);
});
test('only the exact public routes bypass the authenticated vault',()=>{
  let pathname='/partage';
  const {AppProviders}=load('components/app-providers.tsx',{
    'next/navigation':{usePathname:()=>pathname},
    './ui/toast':{Toaster:({children})=>children},
    './login-gate':{LoginGate:()=>React.createElement('span',null,'private gate')},
    './vault-data':{VaultDataProvider:()=>null},
  });
  for(const value of ['/partage','/invitation']){pathname=value;assert.equal(render(React.createElement(AppProviders,null,'public view')),'public view')}
  for(const value of ['/','/settings','/partage/other']){pathname=value;assert.match(render(React.createElement(AppProviders,null,'secret')),/private gate/)}
});
test('sharing and invitations render without browser globals or missing modules',()=>{
  const mod=load('components/sharing-controls.tsx',ui);
  assert.match(render(React.createElement(mod.CollectionSharing,{id:'test',name:'Collection'})),/Partager/);
  const html=render(React.createElement(mod.InvitationSettings));
  assert.match(html,/Créer une invitation/);
  assert.match(html,/7 jours/);
  assert.doesNotMatch(html,/invitation#/);
});
test('members have account controls but no server maintenance controls',()=>{
  const {MaintenanceSettings}=load('components/advanced-settings.tsx',{...ui,'./vault-data':{useVault:()=>({refresh:async()=>{},profile:{is_admin:false}})}});
  const html=render(React.createElement(MaintenanceSettings));
  assert.match(html,/Changer le mot de passe/);
  assert.match(html,/uniquement votre inventaire/);
  assert.doesNotMatch(html,/Sauvegarder maintenant|Diagnostic des services|Actualiser maintenant/);
});
test('public screens compile and render safely without a link yet',()=>{
  const library=load('components/library-public.tsx',{...ui,'./sharing-controls':{sharingApi:async()=>({})},'./theme-config':load('components/theme-config.ts')});
  const mod=load('components/public-vault.tsx',{...ui,'./library-public':library,'./sharing-controls':{sharingApi:async()=>({})}});
  assert.match(render(React.createElement(mod.InvitationPage)),/Créer votre compte/);
  assert.match(render(React.createElement(mod.PublicCollectionPage)),/Ouverture du coffre/);
});

test('avatar has its own settings and navigation has no duplicate settings item',()=>{
  const mod=load('components/account-import.tsx',{...ui,'./vault-data':{useVault:()=>({profile:{},username:'Test',refresh:async()=>{}})}});
  const avatar=render(React.createElement(mod.AvatarSettings));
  assert.match(avatar,/image\/png,image\/jpeg,image\/webp/);
  assert.match(avatar,/Avatar/);
  assert.equal(mod.DeckTextImport,undefined);
  const page=fs.readFileSync(path.join(root,'app/page.tsx'),'utf8');
  assert.doesNotMatch(page,/go\('settings'\)|Réglages/);
});
