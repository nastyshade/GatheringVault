const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'..','components','live-views.tsx'),'utf8');

test('collection cover uses dedicated upload and removal endpoints',()=>{
 assert.match(source,/\/api\/spaces\/' \+ selected\.id \+ '\/cover'/);
 assert.match(source,/method: 'POST'/);
 assert.match(source,/method: 'DELETE'/);
 assert.match(source,/space\.custom_cover_image/);
 assert.doesNotMatch(source,/cover_image: cover \|\| null/);
});
