// オフラインで動かすためのキャッシュ。ファイルを変えたら VERSION を上げる。
const VERSION = 'tenken-v3';
const FILES = ['./', 'index.html', 'css/style.css', 'js/jsQR.js', 'js/core.js', 'js/store.js', 'js/app.js',
  'teigi/sharyo.json', 'teigi/ashiba.json', 'teigi/dodome.json', 'teigi/jiyama.json', 'teigi/wire.json', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-mask-512.png'];

self.addEventListener('install', e => e.waitUntil(
  caches.open(VERSION).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting())));

self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('tenken-') && k !== VERSION).map(k => caches.delete(k))))
    .then(() => self.clients.claim())));

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.includes('/shisaku/')) return;
  e.respondWith(caches.open(VERSION).then(c => c.match(e.request, { ignoreSearch: true })).then(hit => hit || fetch(e.request)));
});
