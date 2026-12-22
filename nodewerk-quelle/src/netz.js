// Wachsendes Agenten-Netz mit Rückwärtsflug: Knoten und Linien werden beim Scrollen gezeichnet,
// die Kamera zieht dauernd zurück, am Ende steht die Erde mit all den Linien.
// Alles liegt in einer Gruppe `welt`; Shader rechnen Wachstum und Wandern, JS rechnet nur die Kamera.
import * as THREE from 'three';
import { LAND_W, LAND_H, LAND_B64 } from './land.js';

const R = 10;                       // Erdradius in Einheiten
const SCHALE_IN = 15, SCHALE_AUS = 74; // Netz liegt in einer Kugelschale um die Erde
const ORANGE = new THREE.Color('#1e2b45'); // Markenfarbe Dunkelblau statt Orange
const BLAU = new THREE.Color('#8a96ad');
const STAHL = new THREE.Color('#3b4a6b');
const HELL = new THREE.Color('#1e2b45');
const sm = THREE.MathUtils.smoothstep;

// Zufall mit festem Startwert: Netz sieht bei jedem Besuch gleich aus
function rng(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}
function zufallsRichtung(rand) {
  const z = rand() * 2 - 1, a = rand() * Math.PI * 2, r = Math.sqrt(1 - z * z);
  return new THREE.Vector3(r * Math.cos(a), z, r * Math.sin(a));
}
function ballPunkt(lat, lon, radius) { // lon 0 zeigt zur Kamera (+z), Ost = rechts
  const la = (lat * Math.PI) / 180, lo = (lon * Math.PI) / 180;
  return new THREE.Vector3(radius * Math.cos(la) * Math.sin(lo), radius * Math.sin(la), radius * Math.cos(la) * Math.cos(lo));
}
function farbeNachRadius(r) { // innen warm (Erde), außen kühl
  const t = THREE.MathUtils.clamp((r - SCHALE_IN) / (SCHALE_AUS - SCHALE_IN), 0, 1);
  return new THREE.Color().copy(ORANGE).lerp(BLAU, Math.min(1, t * 1.9)).lerp(STAHL, 0.3);
}

// Städte für die Bögen auf der Erde (öffentliche Koordinaten, gerundet)
const STAEDTE = [
  [51.0, 10.0, 1], [40.7, -74.0], [37.8, -122.4], [19.4, -99.1], [-23.5, -46.6], [51.5, -0.1],
  [6.5, 3.4], [-33.9, 18.4], [25.2, 55.3], [19.0, 72.8], [1.35, 103.8], [35.7, 139.7], [-33.9, 151.2], [55.7, 37.6],
  [48.9, 2.3], [40.4, -3.7], [59.3, 18.1], [43.7, -79.4], [-34.6, -58.4], [-1.3, 36.8], [37.6, 127.0], [39.9, 116.4], [28.6, 77.2], [-6.2, 106.8],
];
const BOEGEN = [[0, 1], [0, 8], [0, 11], [0, 6], [1, 2], [1, 4], [2, 11], [3, 4], [5, 9], [8, 10], [10, 12], [6, 7], [0, 13], [13, 11], [9, 10], [1, 5],
  [14, 0], [15, 14], [16, 0], [17, 1], [18, 4], [19, 6], [19, 8], [20, 11], [21, 20], [21, 13], [22, 9], [23, 10], [23, 12], [17, 2], [18, 3], [0, 19], [22, 8], [15, 6], [16, 13], [20, 12]];

export function erzeugeNetz(canvas, { touch, tags: tagEls }) {
  const renderer = new THREE.WebGLRenderer({
    canvas, antialias: !touch, alpha: true, powerPreference: 'high-performance',
  });
  const roh = window.devicePixelRatio || 1;
  const dpr = touch ? Math.min(roh, 1.25) :  // Touch: weniger Pixel = flüssiger (Referenz P-002 nutzt 1,0)
    Math.min(roh, innerWidth * innerHeight * roh * roh > 6e6 ? 1.5 : 2);
  renderer.setPixelRatio(dpr);
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(50, 1, 0.5, 320);
  const welt = new THREE.Group();
  welt.rotation.order = 'YXZ';
  scene.add(welt);

  const rand = rng(20261203);
  const U = { uProg: { value: 0 }, uTime: { value: 0 }, uScale: { value: 600 } }; // geteilt von allen Shadern
  const additiv = { transparent: true, depthWrite: false, blending: THREE.NormalBlending };

  /* ---------- Knoten der Schale ---------- */
  const N = touch ? 700 : 2000;
  const knoten = [];
  for (let i = 0; i < N; i++) {
    const r = SCHALE_IN + (SCHALE_AUS - SCHALE_IN) * Math.pow(rand(), 1.3);
    const p = zufallsRichtung(rand).multiplyScalar(r);
    const t = 0.02 + ((r - SCHALE_IN) / (SCHALE_AUS - SCHALE_IN)) * 0.62 + rand() * 0.04;
    knoten.push({ p, r, t, c: farbeNachRadius(r), s: 0.28 + rand() * 0.5 + (rand() > 0.94 ? 0.9 : 0), ph: rand() * 6.283 });
  }

  const IP = (attr, arr, n) => new THREE.BufferAttribute(arr, n);
  {
    const pos = new Float32Array(N * 3), col = new Float32Array(N * 3), s = new Float32Array(N), t = new Float32Array(N), ph = new Float32Array(N);
    knoten.forEach((k, i) => { pos.set([k.p.x, k.p.y, k.p.z], i * 3); col.set([k.c.r, k.c.g, k.c.b], i * 3); s[i] = k.s; t[i] = k.t; ph[i] = k.ph; });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', IP('p', pos, 3)); g.setAttribute('aCol', IP('c', col, 3));
    g.setAttribute('aSize', IP('s', s, 1)); g.setAttribute('aT', IP('t', t, 1)); g.setAttribute('aPh', IP('ph', ph, 1));
    const m = new THREE.ShaderMaterial({
      ...additiv, uniforms: U,
      vertexShader: `
        attribute vec3 aCol; attribute float aSize; attribute float aT; attribute float aPh;
        uniform float uProg, uTime, uScale; varying vec3 vC; varying float vA;
        void main(){
          vec4 mv = modelViewMatrix * vec4(position,1.);
          float d = -mv.z;
          float g = smoothstep(aT, aT + .05, uProg);
          float pul = 1. + .3 * sin(uTime*1.3 + aPh);
          gl_PointSize = clamp(aSize * g * pul * uScale / max(d,.5), 0., 46.);
          vC = aCol; vA = g * smoothstep(1.5, 6., d) * exp(-d*.0105);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        varying vec3 vC; varying float vA;
        void main(){
          float r = length(gl_PointCoord - .5) * 2.;
          float a = smoothstep(1., 0., r); a *= a;
          float core = smoothstep(.4, 0., r);
          gl_FragColor = vec4(mix(vC, vC*.75, core*.5), min(1., (a*.8 + core*.45) * vA * 0.7));
        }`,
    });
    welt.add(new THREE.Points(g, m));
  }

  /* ---------- Linien zwischen Knoten (wachsen vom früheren zum späteren Knoten) ---------- */
  const kanten = []; // {a:Vector3, b:Vector3, t, c}
  const gesehen = new Set();
  for (let i = 0; i < N; i++) {
    const nah = [];
    const maxD = 14 + knoten[i].r * 0.14;
    for (let j = 0; j < N; j++) {
      if (i === j) continue;
      const d = knoten[i].p.distanceTo(knoten[j].p);
      if (d < maxD) nah.push([d, j]);
    }
    nah.sort((x, y) => x[0] - y[0]);
    const k = 3 + (rand() > 0.4 ? 1 : 0) + (rand() > 0.8 ? 1 : 0);
    for (const [, j] of nah.slice(0, k)) {
      const key = i < j ? i + '_' + j : j + '_' + i;
      if (gesehen.has(key)) continue;
      gesehen.add(key);
      const A = knoten[i], B = knoten[j];
      const [von, nach] = A.t <= B.t ? [A, B] : [B, A];
      kanten.push({ a: von.p, b: nach.p, t: nach.t + 0.005 + rand() * 0.03, c: von.c });
    }
  }

  /* ---------- Erde: Land-Punkte (aus der Land-Maske) ---------- */
  const bits = Uint8Array.from(atob(LAND_B64), (ch) => ch.charCodeAt(0));
  const landPunkte = [];
  for (let row = 0; row < LAND_H; row++) {
    const lat = 90 - ((row + 0.5) * 180) / LAND_H;
    const keep = Math.cos((lat * Math.PI) / 180); // an den Polen weniger Punkte, sonst Klumpen
    for (let c = 0; c < LAND_W; c++) {
      const i = row * LAND_W + c;
      if (!(bits[i >> 3] & (1 << (i & 7)))) continue;
      if (touch && (row + c) % 2) continue;
      const h = Math.abs(Math.sin(i * 12.9898) * 43758.5453) % 1; // fester Pseudozufall je Zelle
      if (h > keep + 0.08) continue;
      const lon = -180 + ((c + 0.5) * 360) / LAND_W;
      landPunkte.push({ p: ballPunkt(lat, lon, R * 1.004), h });
    }
  }

  /* ---------- Linien von außen auf die Erde (alle Linien laufen zusammen) ---------- */
  {
    const inner = knoten.filter((k, i) => k.r < (touch ? 28 : 36) && i % 2 === 0);
    const kandidaten = landPunkte.filter((_, i) => i % 7 === 0);
    for (const k of inner) {
      let best = null, bd = 1e9;
      for (const l of kandidaten) { const d = k.p.distanceTo(l.p); if (d < bd) { bd = d; best = l; } }
      if (best) kanten.push({ a: k.p, b: best.p, t: 0.5 + rand() * 0.22, c: new THREE.Color().copy(ORANGE).multiplyScalar(0.7) });
    }
  }

  {
    const M = kanten.length;
    const pos = new Float32Array(M * 6), oth = new Float32Array(M * 6), end = new Float32Array(M * 2), t0 = new Float32Array(M * 2), col = new Float32Array(M * 6);
    kanten.forEach((e, i) => {
      pos.set([e.a.x, e.a.y, e.a.z, e.b.x, e.b.y, e.b.z], i * 6);
      oth.set([e.b.x, e.b.y, e.b.z, e.a.x, e.a.y, e.a.z], i * 6); // zweiter Eckpunkt kennt den ersten
      end.set([0, 1], i * 2); t0.set([e.t, e.t], i * 2);
      col.set([e.c.r, e.c.g, e.c.b, e.c.r, e.c.g, e.c.b], i * 6);
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', IP('p', pos, 3)); g.setAttribute('aOther', IP('o', oth, 3));
    g.setAttribute('aEnd', IP('e', end, 1)); g.setAttribute('aT0', IP('t', t0, 1)); g.setAttribute('aCol', IP('c', col, 3));
    const m = new THREE.ShaderMaterial({
      ...additiv, uniforms: U,
      vertexShader: `
        attribute vec3 aOther; attribute float aEnd; attribute float aT0; attribute vec3 aCol;
        uniform float uProg; varying vec3 vC; varying float vA;
        void main(){
          float g = clamp((uProg - aT0) / .075, 0., 1.);
          // End-Eckpunkt läuft vom Startpunkt (aOther) zum Ziel (position): Linie wird gezeichnet
          vec3 p = aEnd > .5 ? mix(aOther, position, g) : position;
          vec4 mv = modelViewMatrix * vec4(p,1.);
          float d = -mv.z;
          float kopf = aEnd > .5 ? (1. - g) * 1.6 : 0.;   // wachsende Spitze leuchtet
          vA = step(.0001, g) * (1. + kopf) * smoothstep(1.5, 7., d) * exp(-d*.0105);
          vC = aCol;
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        varying vec3 vC; varying float vA;
        void main(){ gl_FragColor = vec4(vC, min(1., .2 * vA)); }`,
    });
    welt.add(new THREE.LineSegments(g, m));

    /* Datenpunkte, die entlang fertiger Linien wandern */
    const P = Math.min(M, touch ? 300 : 800);
    const A = new Float32Array(P * 3), B = new Float32Array(P * 3), T = new Float32Array(P * 3), C = new Float32Array(P * 3);
    for (let n = 0; n < P; n++) {
      const e = kanten[Math.floor(rand() * M)];
      const flip = rand() > 0.5;
      const a = flip ? e.b : e.a, b = flip ? e.a : e.b;
      A.set([a.x, a.y, a.z], n * 3); B.set([b.x, b.y, b.z], n * 3);
      T.set([rand(), 0.1 + rand() * 0.25, e.t + 0.08], n * 3); // Versatz, Tempo, ab wann sichtbar
      C.set([e.c.r, e.c.g, e.c.b], n * 3);
    }
    const pg = new THREE.BufferGeometry();
    pg.setAttribute('position', IP('p', A, 3)); pg.setAttribute('aB', IP('b', B, 3));
    pg.setAttribute('aT', IP('t', T, 3)); pg.setAttribute('aCol', IP('c', C, 3));
    const pm = new THREE.ShaderMaterial({
      ...additiv, uniforms: U,
      vertexShader: `
        attribute vec3 aB; attribute vec3 aT; attribute vec3 aCol;
        uniform float uProg, uTime, uScale; varying vec3 vC; varying float vA;
        void main(){
          float t = fract(aT.x + uTime * aT.y);
          vec3 p = mix(position, aB, t);
          float e = sin(t * 3.14159);
          vec4 mv = modelViewMatrix * vec4(p,1.);
          float d = -mv.z;
          float on = smoothstep(aT.z, aT.z + .03, uProg);
          gl_PointSize = clamp(.55 * on * (.5 + e) * uScale / max(d,.5), 0., 30.);
          vC = aCol; vA = on * e * smoothstep(1.5, 6., d) * exp(-d*.0105);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        varying vec3 vC; varying float vA;
        void main(){
          float r = length(gl_PointCoord - .5) * 2.;
          float a = smoothstep(1., 0., r); a = a*a*a;
          gl_FragColor = vec4(mix(vC, vec3(.12,.17,.27), .6), min(1., a * vA * 1.4));
        }`,
    });
    welt.add(new THREE.Points(pg, pm));
  }

  /* ---------- Erde ---------- */
  const reveal = { value: 1 }; // Erde ist von Anfang an da
  const atmoR = { value: 0.2 };
  const U2 = { uPx: { value: 3 }, uClar: { value: 0.4 } }; // Land-Punkte: feste Pixelgröße, wird mit dem Scrollen klarer
  const rimFarben = `
    vec3 rimFarbe(float x){ return mix(vec3(.12,.17,.27), vec3(.45,.52,.64), smoothstep(-.7,.7,x)); }`;
  const kugel = new THREE.Mesh(
    new THREE.SphereGeometry(R, 64, 48),
    new THREE.ShaderMaterial({
      transparent: true, depthWrite: true, uniforms: { uReveal: reveal },
      vertexShader: `varying vec3 vN; varying vec3 vV;
        void main(){ vN = normalize(normalMatrix * normal); vec4 mv = modelViewMatrix * vec4(position,1.); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: `uniform float uReveal; varying vec3 vN; varying vec3 vV;` + rimFarben + `
        void main(){
          if (uReveal < .01) discard;
          float f = pow(1. - max(dot(normalize(vN), normalize(vV)), 0.), 5.);
          float l = max(dot(normalize(vN), normalize(vec3(-.5,.55,.65))), 0.);
          vec3 base = mix(vec3(.83,.86,.93), vec3(.97,.975,.99), l);
          vec3 c = mix(base, rimFarbe(vN.x), clamp(f * .55, 0., .6));
          gl_FragColor = vec4(c, uReveal);
        }`,
    }),
  );
  kugel.renderOrder = -1;
  welt.add(kugel);

  const atmo = new THREE.Mesh(
    new THREE.SphereGeometry(R * 1.13, 64, 48),
    new THREE.ShaderMaterial({
      ...additiv, side: THREE.BackSide, uniforms: { uReveal: atmoR },
      vertexShader: `varying vec3 vN; varying vec3 vV;
        void main(){ vN = normalize(normalMatrix * normal); vec4 mv = modelViewMatrix * vec4(position,1.); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: `uniform float uReveal; varying vec3 vN; varying vec3 vV;` + rimFarben + `
        void main(){
          float c = -dot(normalize(vN), normalize(vV));         // 0 = Silhouette, 1 = Mitte
          float i = pow(clamp(1. - abs(c - .47) / .47, 0., 1.), 2.2);
          gl_FragColor = vec4(rimFarbe(-vN.x), i * .42 * uReveal);
        }`,
    }),
  );
  atmo.renderOrder = 1;
  welt.add(atmo);

  function punkteMaterial(fest) {
    return new THREE.ShaderMaterial({
      ...additiv, uniforms: { ...U, ...U2 },
      vertexShader: `
        attribute vec3 aCol; attribute float aSize; attribute float aT; attribute float aPulse;
        uniform float uProg, uTime, uScale, uPx, uClar; varying vec3 vC; varying float vA;
        void main(){
          vec4 mv = modelViewMatrix * vec4(position,1.);
          float d = -mv.z;
          float g = smoothstep(aT, aT + .05, uProg);
          float pul = 1. + aPulse * .5 * sin(uTime*2.4 + position.x*2.);
          float px = ${fest ? 'aSize * 11. * uPx * (.6 + .4 * uClar)' : 'aSize * uScale / max(d,.5)'};
          gl_PointSize = clamp(px * g * pul, 0., 40.);
          vC = aCol; vA = g * ${fest ? '(.35 + .65 * uClar)' : '1.'};
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        varying vec3 vC; varying float vA;
        void main(){
          float r = length(gl_PointCoord - .5) * 2.;
          float a = smoothstep(1., .1, r);
          gl_FragColor = vec4(vC, min(1., a * vA * 1.25));
        }`,
    });
  }
  function punkte(liste, material) {
    const n = liste.length;
    const pos = new Float32Array(n * 3), col = new Float32Array(n * 3), s = new Float32Array(n), t = new Float32Array(n), pu = new Float32Array(n);
    liste.forEach((l, i) => { pos.set([l.p.x, l.p.y, l.p.z], i * 3); col.set([l.c.r, l.c.g, l.c.b], i * 3); s[i] = l.s; t[i] = l.t; pu[i] = l.pu || 0; });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', IP('p', pos, 3)); g.setAttribute('aCol', IP('c', col, 3));
    g.setAttribute('aSize', IP('s', s, 1)); g.setAttribute('aT', IP('t', t, 1)); g.setAttribute('aPulse', IP('u', pu, 1));
    return new THREE.Points(g, material);
  }
  const dotMat = punkteMaterial(true);
  const landColor = new THREE.Color('#1e2b45');
  welt.add(punkte(landPunkte.map((l) => ({
    p: l.p, c: new THREE.Color().copy(STAHL).lerp(landColor, l.h),
    s: 0.2 + l.h * 0.08, t: -0.1 + l.h * 0.4,
  })), dotMat));
  welt.add(punkte(STAEDTE.map((c, i) => ({
    p: ballPunkt(c[0], c[1], R * 1.006), c: c[2] ? new THREE.Color('#101828') : ORANGE, s: c[2] ? 0.9 : 0.5, t: 0.1 + i * 0.012, pu: 1,
  })), punkteMaterial(true)));

  /* ---------- Bögen zwischen Städten ---------- */
  const bogenProben = [];
  {
    const SEG = 48, segs = [];
    BOEGEN.forEach(([i, j], bi) => {
      const a = ballPunkt(STAEDTE[i][0], STAEDTE[i][1], 1), b = ballPunkt(STAEDTE[j][0], STAEDTE[j][1], 1);
      const winkel = a.angleTo(b), t0 = 0.2 + bi * 0.012;
      const pts = [];
      for (let s = 0; s <= SEG; s++) {
        const u = s / SEG;
        const v = new THREE.Vector3().copy(a).lerp(b, u).normalize().multiplyScalar(R * (1.006 + 0.32 * (winkel / Math.PI) * Math.sin(Math.PI * u)));
        pts.push(v);
      }
      bogenProben.push({ pts, t0, hell: i === 0 || j === 0 });
      for (let s = 0; s < SEG; s++) segs.push({ a: pts[s], b: pts[s + 1], sa: s / SEG, sb: (s + 1) / SEG, t0 });
    });
    const n = segs.length;
    const pos = new Float32Array(n * 6), sv = new Float32Array(n * 2), tv = new Float32Array(n * 2);
    segs.forEach((e, i) => { pos.set([e.a.x, e.a.y, e.a.z, e.b.x, e.b.y, e.b.z], i * 6); sv.set([e.sa, e.sb], i * 2); tv.set([e.t0, e.t0], i * 2); });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', IP('p', pos, 3)); g.setAttribute('aS', IP('s', sv, 1)); g.setAttribute('aT0', IP('t', tv, 1));
    const m = new THREE.ShaderMaterial({
      ...additiv, uniforms: U,
      vertexShader: `attribute float aS; attribute float aT0; uniform float uProg; varying float vS; varying float vG;
        void main(){ vS = aS; vG = clamp((uProg - aT0) / .09, 0., 1.); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }`,
      fragmentShader: `varying float vS; varying float vG;
        void main(){ if (vS > vG) discard; gl_FragColor = vec4(.12, .17, .27, .75); }`,
    });
    welt.add(new THREE.LineSegments(g, m));
  }
  // wandernde Lichtpunkte auf den Bögen (wenige, in JS bewegt)
  const lichtGeo = new THREE.BufferGeometry();
  lichtGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bogenProben.length * 3), 3));
  const weich = document.createElement('canvas'); weich.width = weich.height = 64; // runder, weicher Punkt statt Quadrat
  {
    const cx = weich.getContext('2d'), gr = cx.createRadialGradient(32, 32, 0, 32, 32, 32);
    gr.addColorStop(0, 'rgba(16,24,40,1)'); gr.addColorStop(0.35, 'rgba(30,43,69,.55)'); gr.addColorStop(1, 'rgba(30,43,69,0)');
    cx.fillStyle = gr; cx.fillRect(0, 0, 64, 64);
  }
  const licht = new THREE.Points(lichtGeo, new THREE.PointsMaterial({ map: new THREE.CanvasTexture(weich), color: 0xffffff, size: 1.5, sizeAttenuation: true, transparent: true, opacity: 0.95, depthWrite: false, blending: THREE.NormalBlending }));
  licht.frustumCulled = false;
  welt.add(licht);

  /* ---------- Größe ---------- */
  let bw = 0, bh = 0;
  function resize(force) {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    if (!force && w === bw && Math.abs(h - bh) < 120) return;
    bw = w; bh = h;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    // Hochformat: Erde soll auch auf dem Handy ins Bild passen
    camera.fov = w / h < 0.8 ? 64 : 50;
    camera.updateProjectionMatrix();
    U.uScale.value = (h * dpr) / (2 * Math.tan((camera.fov * Math.PI) / 360));
  }
  resize(true);
  renderer.compile(scene, camera);

  /* ---------- Zeichnen ---------- */
  let pS = 0, last = 0;
  const mouse = { x: 0, y: 0 }, pm = { x: 0, y: 0 };
  if (!touch) {
    addEventListener('pointermove', (e) => {
      mouse.x = (e.clientX / innerWidth - 0.5) * 2;
      mouse.y = (e.clientY / innerHeight - 0.5) * 2;
    }, { passive: true });
  }
  const tmp = new THREE.Vector3();
  const skySvg = document.querySelector('.sky svg'), hinweis = document.getElementById('hinweisWelt');
  const tags = (tagEls || []).map((el, i) => {
    if (el.dataset.sky) return { el, sky: true, t0: 0.5 + i * 0.012, v: -1, phi: 0, th: 0 };
    const c = STAEDTE[+el.dataset.city];
    const u = ballPunkt(c[0], c[1], 1);
    return { el, p: ballPunkt(c[0], c[1], R * 1.012), t0: 0.3 + (i / tagEls.length) * 0.4, v: -1, phi: Math.atan2(u.y, u.z), th: -Math.asin(u.x) };
  });

  /* Chip anfassen: Erde dreht die Stadt nach vorn, Kamera zoomt heran, Karte erklärt */
  const karte = document.getElementById('fokus');
  let fokus = -1, fa = 0, letzte = 0, fokusTimer = 0, karteAn = false, gezeigt = -1;
  const setzeFokus = (i, ms) => {
    if (tags[i] && parseFloat(tags[i].el.style.opacity) < 0.5) return;
    clearTimeout(fokusTimer); fokus = i;
    if (ms) fokusTimer = setTimeout(() => { fokus = -1; }, ms);
  };
  tags.forEach((tg, i) => {
    tg.el.addEventListener('mouseenter', () => setzeFokus(i));
    tg.el.addEventListener('mouseleave', () => { clearTimeout(fokusTimer); fokusTimer = setTimeout(() => { fokus = -1; }, 1400); });
    tg.el.addEventListener('click', () => setzeFokus(i, 6000));
  });
  const drag = { x: 0, y: 0, vx: 0, vy: 0, an: false };
  const buehne = document.getElementById('top');
  if (!touch && buehne) {
    buehne.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || pS < 0.55 || e.target.closest('.tag,a,button')) return;
      drag.an = true; buehne.style.cursor = 'grabbing';
    });
    addEventListener('pointermove', (e) => { if (drag.an) { drag.vy = e.movementX * 0.006; drag.vx = e.movementY * 0.004; drag.y += drag.vy; drag.x = Math.max(-0.7, Math.min(0.7, drag.x + drag.vx)); } }, { passive: true });
    addEventListener('pointerup', () => { drag.an = false; if (buehne) buehne.style.cursor = ''; });
  }
  if (buehne) {
    let start = null;
    buehne.addEventListener('pointerdown', (e) => { start = { x: e.clientX, y: e.clientY }; });
    buehne.addEventListener('click', (e) => {
      if (pS < 0.55 || e.target.closest('.tag,a,button,.station,.fokus')) return;
      if (start && Math.hypot(e.clientX - start.x, e.clientY - start.y) > 8) return; // war ein Ziehen
      const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      let best = -1, bd = Math.min(r.width, r.height) * 0.45;
      tags.forEach((tg, i) => { if (tg.v < 25) return; const d = Math.hypot(tg.sx - x, tg.sy - y); if (d < bd) { bd = d; best = i; } });
      if (best >= 0) setzeFokus(best, 7000);
    });
  }
  const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

  let letztSky = '', letztHin = '';
  function render(ms, progress) {
    const dt = Math.min((ms - last) / 1000 || 0.016, 0.1);
    last = ms;
    const t = ms / 1000;
    pS += (progress - pS) * (1 - Math.exp(-dt * 5)); // zeitabhängig glätten
    pm.x += (mouse.x - pm.x) * (1 - Math.exp(-dt * 3));
    pm.y += (mouse.y - pm.y) * (1 - Math.exp(-dt * 3));

    U.uTime.value = t;
    U.uProg.value = 0.03 + pS * 0.97;
    const klar = sm(pS, 0, 0.7);
    reveal.value = 1;   // Erde blendet ein, während die Hero-Grafik wegscrollt
    atmoR.value = 0.75 + 0.25 * sm(pS, 0.05, 0.45);
    U2.uClar.value = klar;
    U2.uPx.value = dpr * (1 + 0.55 * klar);

    // Anfang: nur der obere Erdrand ragt unten ins Bild (wie ein Horizont).
    // Dann zoomt die Kamera heraus, die Erde rutscht in die Mitte und steht am Ende ganz im Bild.
    const portrait = camera.aspect < 0.8;
    const d0 = 12, d1 = portrait ? 46 : 50, y0 = 10.8; // Runde 10: Erde bleibt groß im Bild
    const z = 1 - Math.pow(1 - pS, 1.7);                 // anfangs schneller, am Ende ruhig
    const dist = d0 + (d1 - d0) * z;
    // Fokus auf einen Chip: sanft zu- und abblenden
    const ziel = fokus >= 0 && pS > 0.6 ? 1 : 0;
    fa += (ziel - fa) * (1 - Math.exp(-dt * 3.2));
    if (fokus >= 0) letzte = fokus;
    const dist2 = dist * (1 - fa) + 36 * fa;
    if (!drag.an) { drag.y += drag.vy; drag.vy *= Math.exp(-dt * 2.5); drag.x += drag.vx; drag.vx *= Math.exp(-dt * 2.5); const back = 1 - Math.exp(-dt * 0.35); drag.y -= drag.y * back; drag.x -= drag.x * back; }
    camera.position.set(pm.x * 1.6, 0.6 * (1 - pS) - pm.y * 1.0, dist2);
    camera.lookAt(0, 0, 0);
    camera.rotation.z += (1 - pS) * 0.03;
    welt.position.y = -y0 * (1 - sm(pS, 0.02, 0.62)) + (portrait ? 4.2 * sm(pS, 0.3, 0.75) : 0); // Handy: Erde über der Karte

    // Welt dreht sich beim Rückzug, landet mit Europa in der Mitte und pendelt am Ende leicht (alle Kontinente kommen vor)
    const pendel = sm(pS, 0.8, 1) * Math.sin(t * 0.22) * 0.75;
    const mx = sm(pS, 0.5, 0.9); // Maus bewegt die Erde mit, sobald sie ganz zu sehen ist
    const ry0 = -0.1745 + (pS - 1) * 1.7 + pendel + Math.sin(t * 0.15) * 0.015 + pm.x * 0.45 * mx + drag.y;
    const rx0 = 0.5 * (1 - pS) + 0.32 * pS + pm.y * 0.22 * mx + drag.x;
    const f = tags[letzte] && !tags[letzte].sky ? tags[letzte] : null;
    welt.rotation.set(f ? rx0 + wrap(f.phi - rx0) * fa : rx0, f ? ry0 + wrap(f.th - ry0) * fa : ry0, -0.06);

    // Erklärkarte
    if (karte) {
      const an = fa > 0.55 && fokus >= 0;
      if (an !== karteAn) { karteAn = an; karte.classList.toggle('an', an); if (buehne) buehne.classList.toggle('fokus-an', an); }
      if (an && gezeigt !== fokus) {
        gezeigt = fokus;
        karte.querySelector('h3').textContent = tags[fokus].el.dataset.t || '';
        karte.querySelector('p').textContent = tags[fokus].el.dataset.p || '';
      }
    }

    // Lichtpunkte auf fertigen Bögen (nur rechnen und hochladen, wenn sie überhaupt zu sehen sind)
    licht.visible = pS > 0.5;
    if (licht.visible) {
    const arr = lichtGeo.attributes.position.array;
    bogenProben.forEach((b, i) => {
      const fertig = pS + 0.03 > b.t0 + 0.09;
      const f = (t * 0.12 + i * 0.173) % 1;
      const k = Math.min(47, Math.floor(f * 48));
      const q = b.pts[k];
      tmp.copy(q);
      if (!fertig) tmp.set(0, 1e5, 0); // unsichtbar: weit außerhalb des Bildes
      arr[i * 3] = tmp.x; arr[i * 3 + 1] = tmp.y; arr[i * 3 + 2] = tmp.z;
    });
    lichtGeo.attributes.position.needsUpdate = true;
    }

    renderer.render(scene, camera);

    // Beschriftungen (HTML) an Städten: nur sichtbar, wenn die Stadt der Kamera zugewandt ist
    // nur schreiben, wenn sich der Wert ändert (jeder Schreibzugriff lässt das Element neu berechnen)
    const so = sm(pS, 0.5, 0.78).toFixed(2), ho = (sm(pS, 0.6, 0.8) * (1 - sm(pS, 0.97, 1)) * (fokus >= 0 ? 0 : 1)).toFixed(2);
    if (skySvg && so !== letztSky) { letztSky = so; skySvg.style.opacity = so; }
    if (hinweis && ho !== letztHin) { letztHin = ho; hinweis.style.opacity = ho; }
    const belegt = []; // Chips dürfen sich nicht überdecken: wer später kommt, wartet
    for (const tg of tags) {
      if (tg.sky) {
        const o2 = sm(pS, tg.t0, tg.t0 + 0.1), v2 = Math.round(o2 * 50);
        if (v2 !== tg.v) { tg.v = v2; tg.el.style.opacity = (v2 / 50).toFixed(2); tg.el.style.pointerEvents = v2 >= 25 ? 'auto' : 'none'; }
        continue;
      }
      tmp.copy(tg.p);
      welt.localToWorld(tmp);
      const nx = tmp.x - welt.position.x, ny = tmp.y - welt.position.y, nz = tmp.z - welt.position.z;
      const nl = Math.hypot(nx, ny, nz) || 1;
      const cx = camera.position.x - tmp.x, cy = camera.position.y - tmp.y, cz = camera.position.z - tmp.z;
      const cl = Math.hypot(cx, cy, cz) || 1;
      const facing = (nx * cx + ny * cy + nz * cz) / (nl * cl);
      tmp.project(camera);
      let o = sm(pS, tg.t0, tg.t0 + 0.08) * sm(facing, 0.18, 0.42);
      const sx = (tmp.x * 0.5 + 0.5) * bw, sy = (-tmp.y * 0.5 + 0.5) * bh;
      if (o > 0.05) { const bw2 = tg.w || (tg.w = tg.el.offsetWidth || 140); if (belegt.some(([x, y, w2]) => Math.abs(x - sx) < (w2 + bw2) / 2 + 10 && Math.abs(y - sy) < 46)) o = 0; else belegt.push([sx, sy, bw2]); }
      const v = Math.round(o * 50);
      if (v !== tg.v) { if ((v > 0) !== (tg.v > 0)) tg.el.classList.toggle('sicht', v > 0); tg.v = v; tg.el.style.opacity = (v / 50).toFixed(2); tg.el.style.pointerEvents = v >= 25 ? 'auto' : 'none'; }
      tg.sx = (tmp.x * 0.5 + 0.5) * bw; tg.sy = (-tmp.y * 0.5 + 0.5) * bh;
      if (v > 0) { const tr = `translate3d(${tg.sx.toFixed(1)}px,${tg.sy.toFixed(1)}px,0) translate(-50%,-135%)`; if (tr !== tg.tr) { tg.tr = tr; tg.el.style.transform = tr; } }
    }
  }

  return {
    render, resize,
    onLost(fn) { canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); fn(); }); },
    dispose() { renderer.dispose(); },
  };
}
