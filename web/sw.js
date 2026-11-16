// Cache only the application shell. Private content and API responses are never cached.
const VERSION = 'campus-shell-v3';
const SHELL = ['/', '/index.html', '/app.js', '/style.css', '/icon.svg'];
self.addEventListener('install', event => { event.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener('activate', event => { event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))); self.clients.claim(); });
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== location.origin || !SHELL.includes(url.pathname)) return;
  event.respondWith(fetch(event.request).catch(() => caches.match(event.request)));
});
self.addEventListener('notificationclick', event => { event.notification.close(); event.waitUntil(clients.openWindow('/#tasks')); });
