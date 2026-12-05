// Service worker för PWA:n. Nätet först för allt på den egna sidan, så att
// index.html och data.json alltid är färska när det finns täckning. Utan nät
// visas senast sparade versionen. Open-Meteo och GitHubs API går förbi (andra adresser).
// Byt CACHE om listan nedan ändras, så att gamla cachar rensas.
const CACHE='hemsedal-v5';
const PRE=['./','index.html','data.json','terrain.json','terrain-tanndalen.json','terrain-klappen.json','terrain-trysil.json','terrain-contamines.json','manifest.webmanifest',
  'icons/icon-192.png','icons/icon-512.png','icons/apple-touch-icon.png','icons/favicon-32.png'];

self.addEventListener('install',e=>{
  e.waitUntil(caches.open(CACHE).then(c=>c.addAll(PRE)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',e=>{
  e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k))))
    .then(()=>self.clients.claim()));
});
self.addEventListener('fetch',e=>{
  const r=e.request,u=new URL(r.url);
  if(r.method!=='GET'||u.origin!==location.origin)return;
  e.respondWith(fetch(r).then(res=>{
    if(res.ok){const c=res.clone();caches.open(CACHE).then(k=>k.put(r.mode==='navigate'?'./':u.pathname,c))}
    return res;
  }).catch(()=>caches.match(r.mode==='navigate'?'./':u.pathname,{ignoreSearch:true})
    .then(m=>m||caches.match(r,{ignoreSearch:true}))));
});
