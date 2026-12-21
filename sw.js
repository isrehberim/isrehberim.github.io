const CACHE_NAME = 'isrehberim-v1.0.24-final';
const NETWORK_TIMEOUT_MS = 4500;
const APP_SHELL = [
  './',
  './index.html',
  './manifest.json',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-512.png',
  './icons/apple-touch-icon.png',
  './icons/favicon.png'
];

const OFFLINE_HTML = '<!DOCTYPE html><html lang="tr"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>İşRehberim — Çevrimdışı</title><style>body{font-family:system-ui,sans-serif;background:#033a35;color:#fff;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px;text-align:center;margin:0}div{max-width:340px}h1{font-size:22px;margin:0 0 8px}p{font-size:14px;color:#d1fae5;line-height:1.5;margin:0 0 18px}button{background:#10b981;color:#022c22;border:0;border-radius:12px;padding:10px 18px;font-weight:700;font-size:14px;cursor:pointer}</style></head><body><div><h1>Bağlantı Yok</h1><p>İnternet bağlantınız kesilmiş görünüyor. Lütfen bağlantınızı kontrol edip tekrar deneyin.</p><button onclick="location.reload()">Tekrar Dene</button></div></body></html>';

function fetchWithTimeout(request, ms) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  return fetch(request, { signal: controller.signal }).finally(() => clearTimeout(timer));
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin) return;

  const isHtmlNav = event.request.mode === 'navigate' || url.pathname.endsWith('/') || url.pathname.endsWith('/index.html');

  // Network-first with timeout for HTML navigation & live JSON data so slow mobile networks fall back smoothly
  if (isHtmlNav || url.pathname.includes('/data/')) {
    event.respondWith(
      fetchWithTimeout(event.request, NETWORK_TIMEOUT_MS)
        .then((res) => {
          if (res && res.status === 200) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, clone));
          }
          return res;
        })
        .catch(async () => {
          const direct = await caches.match(event.request);
          if (direct) return direct;
          if (isHtmlNav) {
            const shellFallback = (await caches.match('./index.html')) || (await caches.match('./'));
            if (shellFallback) return shellFallback;
            return new Response(OFFLINE_HTML, {
              status: 503,
              headers: { 'Content-Type': 'text/html; charset=utf-8' }
            });
          }
          return new Response('', { status: 503, statusText: 'Offline' });
        })
    );
    return;
  }

  // Stale-while-revalidate for static assets (icons, manifest)
  event.respondWith(
    caches.match(event.request).then((cached) => {
      const networkFetch = fetch(event.request)
        .then((res) => {
          if (res && res.status === 200) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, clone));
          }
          return res;
        })
        .catch(() => cached || new Response('', { status: 503, statusText: 'Offline' }));
      return cached || networkFetch;
    })
  );
});
