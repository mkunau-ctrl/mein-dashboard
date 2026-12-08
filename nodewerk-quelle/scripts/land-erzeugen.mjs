// Erzeugt src/land.js: Land/Wasser-Raster der Erde (1,5°-Raster) als kleine Bit-Maske.
// Quelle: Natural Earth über das npm-Paket "world-atlas" (gemeinfrei). Nur zur Entwicklungszeit nötig.
// Aufruf: node scripts/land-erzeugen.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { feature } from 'topojson-client';

const topo = JSON.parse(readFileSync('node_modules/world-atlas/land-110m.json', 'utf8'));
const land = feature(topo, topo.objects.land);
const geoms = land.type === 'FeatureCollection' ? land.features.map((f) => f.geometry) : [land.geometry];

// Polygone mit Hüllrechteck für schnelles Aussortieren
const polys = [];
for (const g of geoms) {
  const list = g.type === 'MultiPolygon' ? g.coordinates : [g.coordinates];
  for (const rings of list) {
    let minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
    for (const [x, y] of rings[0]) { minX = Math.min(minX, x); maxX = Math.max(maxX, x); minY = Math.min(minY, y); maxY = Math.max(maxY, y); }
    polys.push({ rings, minX, maxX, minY, maxY });
  }
}

function inRing(x, y, ring) {
  let c = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
}
function istLand(lon, lat) {
  for (const p of polys) {
    if (lon < p.minX || lon > p.maxX || lat < p.minY || lat > p.maxY) continue;
    let n = 0;
    for (const r of p.rings) if (inRing(lon, lat, r)) n++;
    if (n % 2 === 1) return true; // gerade/ungerade: Löcher (Seen) zählen als Wasser
  }
  return false;
}

const W = 240, H = 120;
const bytes = new Uint8Array(Math.ceil((W * H) / 8));
let count = 0;
for (let r = 0; r < H; r++) {
  const lat = 90 - ((r + 0.5) * 180) / H;
  for (let c = 0; c < W; c++) {
    const lon = -180 + ((c + 0.5) * 360) / W;
    if (istLand(lon, lat)) { const i = r * W + c; bytes[i >> 3] |= 1 << (i & 7); count++; }
  }
}
const b64 = Buffer.from(bytes).toString('base64');
writeFileSync('src/land.js',
`// ERZEUGT mit scripts/land-erzeugen.mjs (Natural Earth, gemeinfrei). Nicht von Hand ändern.
// Land/Wasser-Raster ${W}x${H} (Zeile 0 = Nordpol, Spalte 0 = 180° West), 1 Bit je Zelle.
export const LAND_W = ${W};
export const LAND_H = ${H};
export const LAND_B64 = '${b64}';
`);
console.log('Land-Zellen:', count, 'von', W * H, '| Base64-Länge:', b64.length);
