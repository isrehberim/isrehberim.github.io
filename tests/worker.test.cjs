const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname,'../sw.js'),'utf8');
const currentCache = source.match(/const CACHE_NAME = '([^']+)'/)[1];
function setup(fetchImpl) {
  const handlers = {}, deleted = [], store = new Map();
  const cache = {
    addAll: async () => {},
    put: async (key,value) => store.set(typeof key === 'string' ? key : key.url,value),
    match: async key => store.get(typeof key === 'string' ? key : key.url)
  };
  const caches = {open:async()=>cache, keys:async()=>['isrehberim-v1.0.23',currentCache,'other-app'],
    delete:async key=>deleted.push(key)};
  const self = {location:{origin:'https://example.org'},addEventListener:(name,fn)=>handlers[name]=fn,
    clients:{claim:async()=>{}},skipWaiting:async()=>{}};
  vm.runInNewContext(source,{self,caches,fetch:fetchImpl,URL,AbortController,Response,setTimeout,clearTimeout});
  return {handlers,deleted,store};
}
test('etkinleştirme başka uygulamaların önbelleğini korur', async () => {
  const w = setup(async()=>new Response('ok'));
  let task; w.handlers.activate({waitUntil:p=>task=p}); await task;
  assert.deepEqual(w.deleted,['isrehberim-v1.0.23']);
});
test('sunucu hatasında önbellekteki veri kullanılır', async () => {
  const w = setup(async()=>new Response('error',{status:503}));
  const url='https://example.org/data/osym_kadrolar.json';
  w.store.set(url,new Response('saved'));
  let result; w.handlers.fetch({request:{url,method:'GET',mode:'cors'},respondWith:p=>result=p});
  assert.equal(await (await result).text(),'saved');
});
test('çevrimdışı gezinme kabuk sayfasına döner', async () => {
  const w = setup(async()=>{throw Error('offline')});
  w.store.set('./index.html',new Response('shell'));
  let result; w.handlers.fetch({request:{url:'https://example.org/',method:'GET',mode:'navigate'},respondWith:p=>result=p});
  assert.equal(await (await result).text(),'shell');
});
