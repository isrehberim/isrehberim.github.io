const CACHE_NAME = 'isrehberim-v1.0.24-profile-mobile-1';
const SHELL = ['./','./index.html','./manifest.json','./quality.js','./storage.js','./accessibility.js',
  './assets/tailwind.css','./assets/chart.umd.min.js','./icons/icon-192.png',
  './icons/icon-512.png','./icons/icon-maskable-512.png','./icons/apple-touch-icon.png','./icons/favicon.png'];
const DATA = ['./data/osym_kadrolar.json','./data/nitelik_kodlari.json','./data/ozel_ilanlar.json',
  './data/kamu_duyurulari.json','./data/canli_kamu_ilanlari.json','./data/kaynak_durumu.json'];
const offlinePage = '<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Bağlantı yok</title><body style="font-family:system-ui;padding:2rem;background:#033a35;color:white"><h1>Bağlantı yok</h1><p>İnternet bağlantınızı kontrol edip tekrar deneyin.</p><a style="color:white" href="./">Tekrar dene</a></body></html>';
async function fetchTimed(req) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4500);
  try { return await fetch(req, {signal:controller.signal, cache:'no-cache'}); }
  finally { clearTimeout(timer); }
}
self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(SHELL.map(url => new Request(url, {cache:'reload'})));
    await Promise.allSettled(DATA.map(async url => {
      const r = await fetchTimed(url);
      if (r.ok) await cache.put(url, r);
    }));
    await self.skipWaiting();
  })());
});
self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k.startsWith('isrehberim-') && k !== CACHE_NAME).map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  const navigation = req.mode === 'navigate';
  if (navigation || url.pathname.includes('/data/')) {
    e.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const r = await fetchTimed(req);
        if (!r.ok) throw Error('HTTP ' + r.status);
        await cache.put(req, r.clone());
        return r;
      } catch (_) {
        const cached = await cache.match(req) || (navigation && await cache.match('./index.html'));
        if (cached) return cached;
        return new Response(navigation ? offlinePage : '', {status:503, headers:{'Content-Type':'text/html; charset=utf-8'}});
      }
    })());
  } else {
    e.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(req);
      if (cached) return cached;
      try {
        const r = await fetchTimed(req);
        if (r.ok) await cache.put(req, r.clone());
        return r;
      } catch (_) { return new Response('', {status:503}); }
    })());
  }
});
