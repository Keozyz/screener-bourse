/* ScreenX : reçoit les notifications. Publié en clair, sans aucune donnée. Ne garde aucune page en mémoire et n'intercepte aucune requête. */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (x) { d = {}; }
  const s = (v, n) => (typeof v === 'string' ? v.slice(0, n) : '');
  e.waitUntil(self.registration.showNotification(s(d.t, 80) || 'ScreenX', {
    body: s(d.b, 300), tag: s(d.k, 120) || undefined, icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', data: { id: s(d.id, 40) } }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const id = (e.notification.data && e.notification.data.id) || '';
  const hash = /^[A-Za-z0-9.^=_-]{1,40}$/.test(id) ? '#f=' + encodeURIComponent(id) : '#t=al';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(L => {
    const c = L.find(x => x.url.startsWith(self.registration.scope));
    if (c) { c.postMessage({ screenx: 'open', hash }); return c.focus(); }
    return self.clients.openWindow(self.registration.scope + hash);
  }));
});
