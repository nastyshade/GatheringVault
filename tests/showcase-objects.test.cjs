const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const ts=require('typescript');
const React=require('react');
const {renderToStaticMarkup}=require('react-dom/server');
const source=fs.readFileSync(path.join(__dirname,'../components/showcase-objects.tsx'),'utf8');
const code=ts.transpileModule(source,{compilerOptions:{jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const loaded={exports:{}};
new Function('require','module','exports',code)(require,loaded,loaded.exports);
const {BinderInterior,DeckboxObject}=loaded.exports;
test('deck lid has one hinge and cards remain inside a stationary body',()=>{
 const html=renderToStaticMarkup(React.createElement(DeckboxObject,{cover:'/cover.png',mascot:'/mascot.png',total:60}));
 assert.equal((html.match(/class="box-card"/g)||[]).length,8);
 assert.match(html,/class="box-hinge"><span class="box-lid-top"><\/span><span class="box-lid-flap">/);
 assert.match(html,/class="box-cover-art" src="\/cover.png"/);
 assert.doesNotMatch(html,/deckbox-closed.png|deckbox-product-lid|deckbox-opening-v3/);
});
test('empty deck does not pretend to contain cards',()=>{
 const html=renderToStaticMarkup(React.createElement(DeckboxObject,{cover:null,mascot:'/mascot.png',total:0}));
 assert.doesNotMatch(html,/class="box-card"/);
 assert.match(html,/box-cover-mascot/);
 assert.doesNotMatch(html,/data-custom-colors/);
});
test('closed deckboxes keep the card stack out of the paint until the hinge opens',()=>{
 const css=fs.readFileSync(path.join(__dirname,'../app/showcase-objects.css'),'utf8');
 assert.match(css,/\.box-card\{[^}]*visibility:hidden/);
 assert.match(css,/\.deckbox-tile:hover \.articulated-box \.box-card\{visibility:visible/);
 assert.match(css,/\.deckbox-tile:focus-visible \.articulated-box \.box-card\{visibility:visible/);
});
test('a deck palette changes the surface and keeps the original hinge',()=>{
 const html=renderToStaticMarkup(React.createElement(DeckboxObject,{cover:null,mascot:'/mascot.png',total:1,colors:['#ca412f','#358253','#ffffff']}));
 assert.match(html,/data-custom-colors/);
 assert.match(html,/linear-gradient\(to right, #ca412f 12%, #358253 50%, #ffffff 88%\)/);
 assert.match(html,/--box-color-end:#ffffff/);
 assert.match(html,/class="box-hinge"><span class="box-lid-top"><\/span><span class="box-lid-flap">/);
});
test('binder starts with six empty sleeves, not fake inventory',()=>{
 const html=renderToStaticMarkup(React.createElement(BinderInterior,{spaceId:'all',total:0}));
 assert.equal((html.match(/class="binder-sleeve"/g)||[]).length,6);
 assert.doesNotMatch(html,/<img/);
 assert.match(source,/limit:"6"/);
 assert.match(source,/spaceId!=="all"/);
});
