// Service worker för PWA:n. Nätet först för allt på den egna sidan, så att
// index.html och data.json alltid är färska när det finns täckning. Utan nät
// visas senast sparade versionen, märkt med X-Fran-Cache. Open-Meteo och GitHubs API går förbi (andra adresser).
// /beta/ (testversionen) går helt förbi: den styrs inte och sparas inte här.
// Byt CACHE om listan nedan ändras, så att gamla cachar rensas.
// v6 (6 dec 2026): förut sparades varje sida man navigerade till som './', även /beta/.
const CACHE='hemsedal-v11';
const ROOT=new URL('./',location).pathname;   // '/hemsedal-snow/'
const BETA=ROOT+'beta/';
const PRE=['./','index.html','data.json','terrain.json','terrain-tanndalen.json','terrain-are.json','terrain-klappen.json','terrain-trysil.json','terrain-contamines.json','terrain-niseko.json','terrain-furano.json','terrain-kiroro.json','terrain-tomamu.json','manifest.webmanifest',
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
  if(r.method!=='GET'||u.origin!==location.origin||u.pathname.startsWith(BETA))return;
  // Startsidan (med eller utan index.html och ?ort=…) sparas som './', allt annat under sin egen sökväg
  const key=u.pathname===ROOT||u.pathname===ROOT+'index.html'?'./':u.pathname;
  e.respondWith(fetch(r).then(res=>{
    if(res.ok){const c=res.clone();caches.open(CACHE).then(k=>k.put(key,c))}
    return res;
  }).catch(()=>caches.match(key,{ignoreSearch:true})
    .then(m=>m||caches.match(r,{ignoreSearch:true})).then(fromCache)));
});
// Svar ur cachen märks med X-Fran-Cache: 1 (13 dec 2026), så att sidan kan säga att den visar sparad data
function fromCache(m){
  if(!m)return m;
  const h=new Headers(m.headers);h.set('X-Fran-Cache','1');
  return new Response(m.body,{status:m.status,statusText:m.statusText,headers:h});
}
