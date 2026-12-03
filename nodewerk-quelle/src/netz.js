// Agenten-Netz-Tunnel: Knoten, Verbindungen und wandernde Datenpunkte.
// Eine Szene, drei Geometrien, ein Zeichenaufruf je Teil. Keine Videos, keine großen Texturen.
import * as THREE from 'three';

const ACCENT = new THREE.Color('#9BA9C4');
const BRIGHT = new THREE.Color('#EAF0FF');
const TUNNEL = 112;          // Länge des Tunnels in Einheiten
const CORE_Z = -TUNNEL - 12; // Position des Kerns am Ende

// Zufall mit festem Startwert: Tunnel sieht bei jedem Besuch gleich aus
function rng(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

// Kamerapfad: (Scroll-Fortschritt, z). Dazwischen linear, danach gedämpft.
const PFAD = [
  [0.00, 5], [0.18, -12], [0.42, -22], [0.52, -50],
  [0.69, -58], [0.78, -86], [0.97, -100], [1.00, -104],
];
function pfadZ(p) {
  for (let i = 1; i < PFAD.length; i++) {
    if (p <= PFAD[i][0]) {
      const [p0, z0] = PFAD[i - 1], [p1, z1] = PFAD[i];
      const u = (p - p0) / (p1 - p0);
      return z0 + (z1 - z0) * u;
    }
  }
  return PFAD[PFAD.length - 1][1];
}

export function erzeugeNetz(canvas, { touch }) {
  const renderer = new THREE.WebGLRenderer({
    canvas, antialias: !touch, alpha: false, powerPreference: 'high-performance',
  });
  const dpr = touch ? 1 : Math.min(window.devicePixelRatio || 1, 1.5);
  renderer.setPixelRatio(dpr);
  renderer.setClearColor(0x000000, 1);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 220);
  camera.position.set(0, 0, 5);

  const rand = rng(20261203);
  const N = touch ? 260 : 540;

  // ---- Knoten ----
  const pos = new Float32Array(N * 3);
  const size = new Float32Array(N);
  const phase = new Float32Array(N);
  const pts = [];
  for (let i = 0; i < N; i++) {
    const z = -rand() * TUNNEL + 4;
    const r = 1.9 + Math.pow(rand(), 0.8) * 8.5;
    const a = rand() * Math.PI * 2 + z * 0.045; // leichte Spirale
    const x = Math.cos(a) * r, y = Math.sin(a) * r * 0.78;
    pos.set([x, y, z], i * 3);
    size[i] = 0.5 + rand() * 1.4 + (rand() > 0.93 ? 1.6 : 0); // einzelne große Knoten
    phase[i] = rand() * 6.283;
    pts.push(new THREE.Vector3(x, y, z));
  }

  const uni = { uTime: { value: 0 }, uScale: { value: 400 }, uGlow: { value: 0 } };

  const nodeGeo = new THREE.BufferGeometry();
  nodeGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  nodeGeo.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  nodeGeo.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1));
  const nodeMat = new THREE.ShaderMaterial({
    uniforms: { ...uni, uA: { value: ACCENT }, uB: { value: BRIGHT } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `
      attribute float aSize; attribute float aPhase;
      uniform float uTime; uniform float uScale;
      varying float vP; varying float vFade;
      void main(){
        vec4 mv = modelViewMatrix * vec4(position,1.);
        float d = -mv.z;
        float pulse = 1. + .35 * sin(uTime*1.4 + aPhase);
        gl_PointSize = clamp(aSize * pulse * uScale / max(d,.5), 1., 64.);
        vP = .5 + .5 * sin(aPhase*3.1 + uTime*.6);
        vFade = smoothstep(2., 6., d) * exp(-d*.022);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      uniform vec3 uA; uniform vec3 uB; varying float vP; varying float vFade;
      void main(){
        float r = length(gl_PointCoord - .5) * 2.;
        float a = smoothstep(1., 0., r); a = a*a;
        float core = smoothstep(.35, 0., r);
        vec3 c = mix(uA, uB, vP*.6 + core*.4);
        gl_FragColor = vec4(c, (a*.75 + core*.5) * vFade);
      }`,
  });
  scene.add(new THREE.Points(nodeGeo, nodeMat));

  // ---- Verbindungen: jeder Knoten mit seinen nächsten Nachbarn ----
  const kanten = [];
  const seen = new Set();
  for (let i = 0; i < N; i++) {
    const nah = [];
    for (let j = 0; j < N; j++) {
      if (i === j) continue;
      const d = pts[i].distanceTo(pts[j]);
      if (d < 8.5) nah.push([d, j]);
    }
    nah.sort((a, b) => a[0] - b[0]);
    for (const [, j] of nah.slice(0, 2 + (rand() > 0.5 ? 1 : 0) + (rand() > 0.8 ? 1 : 0))) {
      const k = i < j ? i + '_' + j : j + '_' + i;
      if (!seen.has(k)) { seen.add(k); kanten.push([i, j]); }
    }
  }
  const linePos = new Float32Array(kanten.length * 6);
  kanten.forEach(([i, j], e) => {
    linePos.set([pts[i].x, pts[i].y, pts[i].z, pts[j].x, pts[j].y, pts[j].z], e * 6);
  });
  const lineGeo = new THREE.BufferGeometry();
  lineGeo.setAttribute('position', new THREE.BufferAttribute(linePos, 3));
  const lineMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uA: { value: ACCENT } },
    vertexShader: `
      varying float vFade;
      void main(){
        vec4 mv = modelViewMatrix * vec4(position,1.);
        float d = -mv.z;
        vFade = smoothstep(1.5, 7., d) * exp(-d*.026);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      uniform vec3 uA; varying float vFade;
      void main(){ gl_FragColor = vec4(uA, .55 * vFade); }`,
  });
  scene.add(new THREE.LineSegments(lineGeo, lineMat));

  // ---- Datenpunkte, die entlang der Verbindungen wandern ----
  const P = Math.min(kanten.length, touch ? 110 : 240);
  const pA = new Float32Array(P * 3), pB = new Float32Array(P * 3);
  const pT = new Float32Array(P * 2); // Versatz, Tempo
  for (let n = 0; n < P; n++) {
    const [i, j] = kanten[Math.floor(rand() * kanten.length)];
    const flip = rand() > 0.5;
    const a = pts[flip ? j : i], b = pts[flip ? i : j];
    pA.set([a.x, a.y, a.z], n * 3);
    pB.set([b.x, b.y, b.z], n * 3);
    pT[n * 2] = rand();
    pT[n * 2 + 1] = 0.12 + rand() * 0.28;
  }
  const pulseGeo = new THREE.BufferGeometry();
  pulseGeo.setAttribute('position', new THREE.BufferAttribute(pA, 3)); // Platzhalter, Position kommt aus dem Shader
  pulseGeo.setAttribute('aB', new THREE.BufferAttribute(pB, 3));
  pulseGeo.setAttribute('aT', new THREE.BufferAttribute(pT, 2));
  const pulseMat = new THREE.ShaderMaterial({
    uniforms: { ...uni, uB: { value: BRIGHT } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `
      attribute vec3 aB; attribute vec2 aT;
      uniform float uTime; uniform float uScale;
      varying float vFade; varying float vE;
      void main(){
        float t = fract(aT.x + uTime * aT.y);
        vec3 p = mix(position, aB, t);
        vE = sin(t * 3.14159);
        vec4 mv = modelViewMatrix * vec4(p,1.);
        float d = -mv.z;
        gl_PointSize = clamp(2.4 * uScale / max(d,.5) * (.5 + vE), 1., 40.);
        vFade = smoothstep(1.5, 6., d) * exp(-d*.02);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `
      uniform vec3 uB; varying float vFade; varying float vE;
      void main(){
        float r = length(gl_PointCoord - .5) * 2.;
        float a = smoothstep(1., 0., r); a = a*a*a;
        gl_FragColor = vec4(uB, a * vE * vFade * .95);
      }`,
  });
  scene.add(new THREE.Points(pulseGeo, pulseMat));

  // ---- Kern am Ende: das fertige „Gehirn“ des Agenten ----
  const core = new THREE.Group();
  core.position.set(0, 0, CORE_Z);
  const ico = new THREE.Mesh(
    new THREE.IcosahedronGeometry(6.5, 2),
    new THREE.MeshBasicMaterial({ color: ACCENT, wireframe: true, transparent: true, opacity: 0.28, depthWrite: false, blending: THREE.AdditiveBlending }),
  );
  const ico2 = new THREE.Mesh(
    new THREE.IcosahedronGeometry(3.6, 1),
    new THREE.MeshBasicMaterial({ color: BRIGHT, wireframe: true, transparent: true, opacity: 0.5, depthWrite: false, blending: THREE.AdditiveBlending }),
  );
  const glow = new THREE.Mesh(
    new THREE.SphereGeometry(1.6, 24, 16),
    new THREE.MeshBasicMaterial({ color: BRIGHT, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false }),
  );
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(9, 0.04, 6, 120),
    new THREE.MeshBasicMaterial({ color: ACCENT, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false }),
  );
  ring.rotation.x = Math.PI / 2.3;
  core.add(ico, ico2, glow, ring);
  scene.add(core);

  // ---- Größe: nur bei Breitenänderung oder deutlicher Höhenänderung neu rechnen ----
  let bw = 0, bh = 0;
  function resize(force) {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    if (!force && w === bw && Math.abs(h - bh) < 120) return;
    bw = w; bh = h;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    // Punktgröße in Pixel, abhängig von Höhe und Sichtfeld
    uni.uScale.value = (h * dpr) / (2 * Math.tan((camera.fov * Math.PI) / 360)) * 0.08;
  }
  resize(true);
  renderer.compile(scene, camera); // Shader vorab übersetzen

  // ---- Zeichnen ----
  let zSoll = 5, zIst = 5, pm = { x: 0, y: 0 }, last = 0;
  const mouse = { x: 0, y: 0 };
  if (!touch) {
    addEventListener('pointermove', (e) => {
      mouse.x = (e.clientX / innerWidth - 0.5) * 2;
      mouse.y = (e.clientY / innerHeight - 0.5) * 2;
    }, { passive: true });
  }

  function render(ms, progress) {
    const dt = Math.min((ms - last) / 1000 || 0.016, 0.1);
    last = ms;
    const t = ms / 1000;
    uni.uTime.value = t;
    nodeMat.uniforms.uTime.value = t; pulseMat.uniforms.uTime.value = t;
    nodeMat.uniforms.uScale.value = uni.uScale.value; pulseMat.uniforms.uScale.value = uni.uScale.value;

    zSoll = pfadZ(progress);
    zIst += (zSoll - zIst) * (1 - Math.exp(-dt * 5)); // zeitabhängig glätten
    pm.x += (mouse.x - pm.x) * (1 - Math.exp(-dt * 3));
    pm.y += (mouse.y - pm.y) * (1 - Math.exp(-dt * 3));

    const sx = Math.sin(zIst * 0.07) * 1.3, sy = Math.cos(zIst * 0.05) * 0.9;
    camera.position.set(sx + pm.x * 0.7, sy - pm.y * 0.45, zIst);
    camera.lookAt(sx * 0.4, sy * 0.4, zIst - 12);
    camera.rotation.z += Math.sin(progress * 7) * 0.035;

    // Kern erwacht zum Schluss
    const k = THREE.MathUtils.smoothstep(progress, 0.62, 1);
    core.rotation.y = t * 0.12; core.rotation.x = t * 0.05;
    ico.material.opacity = 0.03 + 0.4 * k;
    ico2.material.opacity = 0.04 + 0.55 * k;
    glow.material.opacity = 0.06 + 0.85 * k;
    ring.material.opacity = 0.1 + 0.45 * k;
    glow.scale.setScalar(0.8 + k * 0.9 + Math.sin(t * 2) * 0.05);
    ring.rotation.z = t * 0.2;

    renderer.render(scene, camera);
  }

  return {
    render, resize,
    onLost(fn) { canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); fn(); }); },
    dispose() { renderer.dispose(); },
  };
}
