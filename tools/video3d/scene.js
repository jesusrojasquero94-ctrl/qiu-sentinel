// Qiu Sentinel · video 3D de referencia
// Farmacia de gran formato (formato tipo Farmatodo: blanca, luminosa, 24 h) con foco en la zona de autopago.
// Render determinista: window.renderFrame(n) dibuja el fotograma n a 30 fps.
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { SMAAPass } from "three/addons/postprocessing/SMAAPass.js";

const W = 1920, H = 1080, FPS = 30, DURATION = 15;
const BLUE = 0x4087BA, AMBER = 0xF2A31E, NAVY = 0x163049;
const CSS = { blue: "#4087BA", blueSoft: "#8cbbe0", amber: "#F2A31E", green: "#3fb37f", red: "#e8584f", navy: "#0b1a2b" };

// ---------- utilidades ----------
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const clamp01 = t => Math.min(1, Math.max(0, t));
const seg = (t, a, b) => clamp01((t - a) / (b - a));
const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const easeOut = t => 1 - Math.pow(1 - t, 3);
const lerp = (a, b, t) => a + (b - a) * t;
const V = (x, y, z) => new THREE.Vector3(x, y, z);

await document.fonts.load("800 40px Montserrat");
await document.fonts.load("700 40px Montserrat");
await document.fonts.load("400 40px Questrial");

// ---------- renderer ----------
const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById("gl"), antialias: false, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.82;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xdfe6ee);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;
scene.fog = new THREE.Fog(0xdfe6ee, 30, 70);

const camera = new THREE.PerspectiveCamera(38, W / H, 0.05, 120);
const cctv = new THREE.PerspectiveCamera(78, W / H, 0.05, 120);

const mat = (color, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: .55, metalness: 0, ...o });

// ---------- texturas de texto ----------
function textTex(w, h, draw) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const g = c.getContext("2d"); draw(g, w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

// ---------- local ----------
const ROOM = { x0: -15, x1: 15, z0: -14, z1: 12, h: 4.4 };

// Piso pulido
const floorTex = textTex(1024, 1024, (g, w, h) => {
  g.fillStyle = "#e9edf1"; g.fillRect(0, 0, w, h);
  g.strokeStyle = "rgba(120,135,150,.22)"; g.lineWidth = 3;
  for (let i = 0; i <= 8; i++) { g.beginPath(); g.moveTo(i * w / 8, 0); g.lineTo(i * w / 8, h); g.stroke(); g.beginPath(); g.moveTo(0, i * h / 8); g.lineTo(w, i * h / 8); g.stroke(); }
});
floorTex.wrapS = floorTex.wrapT = THREE.RepeatWrapping; floorTex.repeat.set(5, 4.4);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 26), mat(0xd3d9df, { map: floorTex, roughness: .42, clearcoat: .25, clearcoatRoughness: .45 }));
floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, -1); floor.receiveShadow = true; scene.add(floor);

// Techo y luminarias lineales
const ceil = new THREE.Mesh(new THREE.PlaneGeometry(30, 26), mat(0xf4f6f8, { roughness: .9 }));
ceil.rotation.x = Math.PI / 2; ceil.position.set(0, ROOM.h, -1); scene.add(ceil);
const stripMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
stripMat.color.multiplyScalar(2.2);
for (let x = -11.7; x <= 11.8; x += 2.6) {
  for (let z = -12; z <= 9; z += 3.2) {
    const s = new THREE.Mesh(new THREE.BoxGeometry(.14, .04, 2.4), stripMat);
    s.position.set(x, ROOM.h - .03, z); scene.add(s);
  }
}

// Paredes
const wallMat = mat(0xf2f4f6, { roughness: .85 });
const back = new THREE.Mesh(new THREE.PlaneGeometry(30, ROOM.h), wallMat); back.position.set(0, ROOM.h / 2, ROOM.z0); scene.add(back);
const left = new THREE.Mesh(new THREE.PlaneGeometry(26, ROOM.h), wallMat); left.rotation.y = Math.PI / 2; left.position.set(ROOM.x0, ROOM.h / 2, -1); scene.add(left);
const right = left.clone(); right.rotation.y = -Math.PI / 2; right.position.x = ROOM.x1; scene.add(right);
// Franja azul corporativa genérica en paredes
const band = new THREE.Mesh(new THREE.BoxGeometry(30, .5, .05), mat(BLUE, { roughness: .4 }));
band.position.set(0, 3.55, ROOM.z0 + .03); scene.add(band);
for (const sx of [-1, 1]) { const b = new THREE.Mesh(new THREE.BoxGeometry(.05, .5, 26), mat(BLUE, { roughness: .4 })); b.position.set(sx * (ROOM.x1 - .03), 3.55, -1); scene.add(b); }

// Fachada de vidrio al frente con noche afuera
const nightTex = textTex(512, 256, (g, w, h) => {
  const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, "#0b1a2b"); gr.addColorStop(1, "#1f4266");
  g.fillStyle = gr; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 18; i++) { g.fillStyle = `rgba(242,163,30,${.25 + rnd() * .4})`; g.beginPath(); g.arc(rnd() * w, h * .78 + rnd() * h * .08, 1 + rnd() * 1.6, 0, 7); g.fill(); }
});
const night = new THREE.Mesh(new THREE.PlaneGeometry(30, ROOM.h), new THREE.MeshBasicMaterial({ map: nightTex }));
night.position.set(0, ROOM.h / 2, ROOM.z1 + .6); night.rotation.y = Math.PI; scene.add(night);
const glass = new THREE.Mesh(new THREE.PlaneGeometry(30, ROOM.h), new THREE.MeshPhysicalMaterial({ color: 0xbfd6ea, transparent: true, opacity: .18, roughness: .05, metalness: .1 }));
glass.position.set(0, ROOM.h / 2, ROOM.z1); glass.rotation.y = Math.PI; scene.add(glass);
for (let x = -15; x <= 15; x += 3) { const m = new THREE.Mesh(new THREE.BoxGeometry(.08, ROOM.h, .1), mat(0x9aa7b4, { metalness: .7, roughness: .3 })); m.position.set(x, ROOM.h / 2, ROOM.z1); scene.add(m); }

// ---------- góndolas con productos ----------
const palette = [0xffffff, 0xffffff, 0xf6f7f9, 0x4087BA, 0x2c6a99, 0xe8584f, 0xF2A31E, 0x3fb37f, 0x8cbbe0, 0xf3c6d3, 0x6fcfd0, 0xd9822b, 0x9b8fd6];
const prodGeo = new THREE.BoxGeometry(1, 1, 1);
const prodMat = mat(0xffffff, { roughness: .35, clearcoat: .6, clearcoatRoughness: .2 });
const products = [];
const gondolaMat = mat(0xfafbfc, { roughness: .5 });
const shelfMat = mat(0xe7ebef, { roughness: .4, metalness: .2 });
function gondola(cx, cz, len, rotY = 0, sides = 2, height = 1.85) {
  const g = new THREE.Group(); g.position.set(cx, 0, cz); g.rotation.y = rotY;
  const depth = sides === 2 ? .9 : .5;
  const core = new THREE.Mesh(new THREE.BoxGeometry(.06, height, len), gondolaMat); core.position.y = height / 2; core.castShadow = core.receiveShadow = true; g.add(core);
  const base = new THREE.Mesh(new THREE.BoxGeometry(depth, .12, len), mat(0xd8dde2)); base.position.y = .06; base.receiveShadow = true; g.add(base);
  const header = new THREE.Mesh(new THREE.BoxGeometry(depth * .9, .16, len), mat(BLUE, { roughness: .35 })); header.position.y = height + .08; g.add(header);
  for (const side of sides === 2 ? [-1, 1] : [1]) {
    for (let lv = 0; lv < 5; lv++) {
      const y = .2 + lv * .34;
      const sh = new THREE.Mesh(new THREE.BoxGeometry(.42, .025, len), shelfMat); sh.position.set(side * .23, y, 0); sh.receiveShadow = true; g.add(sh);
      let z = -len / 2 + .04;
      while (z < len / 2 - .1) {
        const w = .07 + rnd() * .13, h = .1 + rnd() * .19, d = .12 + rnd() * .14;
        products.push({ g, p: V(side * (.12 + d / 2), y + .013 + h / 2, z + w / 2), s: V(d, h, w), c: palette[Math.floor(rnd() * palette.length)] });
        z += w + .012;
      }
    }
  }
  scene.add(g); return g;
}
// Pasillos izquierdos y derechos (corren a lo largo de z), pasillo central en x≈0
for (const x of [-12.6, -9.6, -6.6, -3.6]) gondola(x, -5.2, 12);
for (const x of [3.6, 6.6, 9.6, 12.6]) gondola(x, -6.6, 9.2);
// Paredes con estantería
gondola(0, ROOM.z0 + .3, 28, Math.PI / 2, 1, 2.3);
gondola(ROOM.x0 + .3, -2, 20, 0, 1, 2.3);
gondola(ROOM.x1 - .3, -4, 15, Math.PI, 1, 2.3);
scene.updateMatrixWorld(true);
{
  const inst = new THREE.InstancedMesh(prodGeo, prodMat, products.length);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), c = new THREE.Color(), p = new THREE.Vector3();
  products.forEach((it, i) => {
    p.copy(it.p).applyMatrix4(it.g.matrixWorld);
    q.setFromRotationMatrix(it.g.matrixWorld);
    m.compose(p, q, it.s); inst.setMatrixAt(i, m); inst.setColorAt(i, c.set(it.c));
  });
  inst.castShadow = true; inst.receiveShadow = true; scene.add(inst);
}

// Letreros colgantes de pasillo (texto genérico, sin marcas)
function sign(text, x, z, rotY = 0, w = 2.4) {
  const t = textTex(1024, 256, (g, cw, ch) => {
    g.fillStyle = "#4087BA"; g.fillRect(0, 0, cw, ch);
    g.fillStyle = "#ffffff"; g.font = "700 96px Montserrat"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, cw / 2, ch / 2 + 4);
  });
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, w / 4, .04), [mat(BLUE), mat(BLUE), mat(BLUE), mat(BLUE), new THREE.MeshBasicMaterial({ map: t }), new THREE.MeshBasicMaterial({ map: t })]);
  m.position.set(x, 3.25, z); m.rotation.y = rotY; scene.add(m);
  for (const dx of [-w * .4, w * .4]) { const r = new THREE.Mesh(new THREE.CylinderGeometry(.008, .008, ROOM.h - 3.55), mat(0x9aa7b4)); r.position.set(x + Math.cos(rotY) * dx, (ROOM.h + 3.55) / 2, z - Math.sin(rotY) * dx); scene.add(r); }
}
sign("Cuidado personal", -8.1, 1.6, 0, 2.6);
sign("Bebés", -2.1, 1.6, 0, 1.8);
sign("Dermocosmética", 8.1, -1.0, 0, 2.6);
sign("Vitaminas", 5.1, -1.0, 0, 2.0);
sign("Autopago", 5.0, 8.3, 0, 2.4);

// ---------- zona de autopago ----------
const KX = [2, 4, 6, 8], KZ = 7.2;
const kioskScreens = [];
const steel = mat(0xd5dbe1, { metalness: .65, roughness: .3 });
const white = mat(0xfbfcfd, { roughness: .35, clearcoat: .5 });
function screenTex(n, state = "ok") {
  return textTex(640, 480, (g, w, h) => {
    g.fillStyle = "#f7f9fb"; g.fillRect(0, 0, w, h);
    g.fillStyle = "#163049"; g.fillRect(0, 0, w, 70);
    g.fillStyle = "#fff"; g.font = "700 30px Montserrat"; g.textBaseline = "middle"; g.fillText("Autopago " + n, 26, 36);
    g.fillStyle = "#F2A31E"; g.beginPath(); g.arc(w - 40, 35, 10, 0, 7); g.fill();
    for (let i = 0; i < 5; i++) { g.fillStyle = "#dfe6ee"; g.fillRect(26, 100 + i * 52, w - 220, 22); g.fillStyle = "#c3cfdb"; g.fillRect(w - 170, 100 + i * 52, 110, 22); }
    g.fillStyle = state === "alert" ? "#e8584f" : "#F2A31E"; g.beginPath(); g.roundRect(26, h - 100, w - 52, 70, 14); g.fill();
    g.fillStyle = "#14110a"; g.font = "700 30px Montserrat"; g.textAlign = "center"; g.fillText(state === "alert" ? "Llamando a un asistente" : "Pagar", w / 2, h - 64);
  });
}
const scanners = [];
KX.forEach((x, i) => {
  const k = new THREE.Group(); k.position.set(x, 0, KZ);
  const ped = new THREE.Mesh(new THREE.BoxGeometry(.62, .92, .56), white); ped.position.y = .46; ped.castShadow = ped.receiveShadow = true; k.add(ped);
  const top = new THREE.Mesh(new THREE.BoxGeometry(.66, .05, .6), steel); top.position.y = .945; top.castShadow = true; k.add(top);
  const scan = new THREE.Mesh(new THREE.BoxGeometry(.3, .012, .26), new THREE.MeshStandardMaterial({ color: 0x0b1a2b, emissive: 0xe8584f, emissiveIntensity: .35, roughness: .1 }));
  scan.position.set(0, .975, -.06); k.add(scan); scanners.push(scan);
  const neck = new THREE.Mesh(new THREE.BoxGeometry(.08, .42, .06), steel); neck.position.set(0, 1.18, .2); k.add(neck);
  const tex = screenTex(i + 1);
  const scr = new THREE.Mesh(new THREE.BoxGeometry(.5, .38, .04), [steel, steel, steel, steel, steel, new THREE.MeshBasicMaterial({ map: tex })]);
  scr.position.set(0, 1.45, .16); scr.rotation.x = .28; k.add(scr);
  kioskScreens.push(scr);
  // zona de embolsado
  const bagDeck = new THREE.Mesh(new THREE.BoxGeometry(.5, .04, .5), steel); bagDeck.position.set(.62, .82, 0); bagDeck.castShadow = true; k.add(bagDeck);
  const bagLeg = new THREE.Mesh(new THREE.BoxGeometry(.04, .8, .04), steel); bagLeg.position.set(.84, .4, .2); k.add(bagLeg);
  const bag = new THREE.Mesh(new THREE.BoxGeometry(.3, .32, .2), mat(0xffffff, { roughness: .8, transparent: true, opacity: .92 })); bag.position.set(.62, 1.0, 0); bag.castShadow = true; k.add(bag);
  // repisa para la cesta
  const ledge = new THREE.Mesh(new THREE.BoxGeometry(.42, .04, .42), steel); ledge.position.set(-.56, .8, 0); k.add(ledge);
  // poste con número
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(.025, .025, 1.15), steel); pole.position.set(-.26, 1.5, .26); k.add(pole);
  const numTex = textTex(256, 256, (g, w, h) => { g.fillStyle = "#4087BA"; g.fillRect(0, 0, w, h); g.fillStyle = "#fff"; g.font = "800 170px Montserrat"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(String(i + 1), w / 2, h / 2 + 10); });
  const numMat = new THREE.MeshBasicMaterial({ map: numTex });
  const num = new THREE.Mesh(new THREE.BoxGeometry(.2, .2, .2), numMat); num.position.set(-.26, 2.15, .26); k.add(num);
  scene.add(k);
});
// Mampara trasera de la zona de autopago
const backPanel = new THREE.Mesh(new THREE.BoxGeometry(8.6, 1.3, .06), mat(0xe9eef3, { roughness: .4 })); backPanel.position.set(5, .65, KZ + .55); backPanel.castShadow = true; scene.add(backPanel);

// Cámara domo en el techo sobre el autopago
const CCTV_POS = V(5, ROOM.h - .12, 3.6);
{
  const housing = new THREE.Mesh(new THREE.CylinderGeometry(.16, .16, .06, 32), white); housing.position.copy(CCTV_POS); scene.add(housing);
  const dome = new THREE.Mesh(new THREE.SphereGeometry(.13, 32, 16, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), new THREE.MeshPhysicalMaterial({ color: 0x11161c, roughness: .05, clearcoat: 1, transparent: true, opacity: .92 }));
  dome.position.copy(CCTV_POS).add(V(0, -.03, 0)); scene.add(dome);
}

// ---------- personas (maniquíes estilizados) ----------
const skin = mat(0xc7d2dd, { roughness: .45, clearcoat: .3 });
const people = [];
function person(colorTop = 0xc7d2dd) {
  const g = new THREE.Group();
  const top = colorTop === 0xc7d2dd ? skin : mat(colorTop, { roughness: .6, sheen: .4 });
  const legMat = mat(0x24364a, { roughness: .65 });
  const torso = new THREE.Mesh(new THREE.CylinderGeometry(.19, .15, .52, 28), top); torso.position.y = 1.2; torso.scale.z = .62;
  const chest = new THREE.Mesh(new THREE.SphereGeometry(.19, 28, 16, 0, Math.PI * 2, 0, Math.PI / 2), top); chest.position.y = 1.46; chest.scale.set(1, .42, .62);
  const pelvis = new THREE.Mesh(new THREE.SphereGeometry(.16, 24, 16), legMat); pelvis.position.y = .93; pelvis.scale.set(1, .62, .72);
  const neck = new THREE.Mesh(new THREE.CylinderGeometry(.045, .05, .1, 16), skin); neck.position.y = 1.56;
  const head = new THREE.Mesh(new THREE.SphereGeometry(.098, 28, 20), skin); head.position.y = 1.67; head.scale.set(.92, 1.12, 1);
  const legGeo = new THREE.CapsuleGeometry(.068, .7, 8, 16);
  const hipL = new THREE.Group(), hipR = new THREE.Group(); hipL.position.set(-.085, .9, 0); hipR.position.set(.085, .9, 0);
  const legL = new THREE.Mesh(legGeo, legMat), legR = new THREE.Mesh(legGeo, legMat); legL.position.y = legR.position.y = -.44; hipL.add(legL); hipR.add(legR);
  const shoeGeo = new THREE.BoxGeometry(.09, .06, .22);
  const shoeMat = mat(0xeef1f4, { roughness: .5 });
  const shoeL = new THREE.Mesh(shoeGeo, shoeMat), shoeR = new THREE.Mesh(shoeGeo, shoeMat); shoeL.position.set(0, -.86, .04); shoeR.position.set(0, -.86, .04); hipL.add(shoeL); hipR.add(shoeR);
  const armGeo = new THREE.CapsuleGeometry(.042, .52, 8, 14);
  const shL = new THREE.Group(), shR = new THREE.Group(); shL.position.set(-.215, 1.43, 0); shR.position.set(.215, 1.43, 0);
  const armL = new THREE.Mesh(armGeo, top), armR = new THREE.Mesh(armGeo, top); armL.position.y = armR.position.y = -.29; shL.add(armL); shR.add(armR);
  const handGeo = new THREE.SphereGeometry(.045, 14, 10);
  const hL = new THREE.Mesh(handGeo, skin), hR = new THREE.Mesh(handGeo, skin); hL.position.y = hR.position.y = -.6; shL.add(hL); shR.add(hR);
  [torso, chest, pelvis, head, legL, legR, armL, armR, shoeL, shoeR].forEach(m => { m.castShadow = true; m.receiveShadow = true; });
  g.add(torso, chest, pelvis, neck, head, hipL, hipR, shL, shR);
  g.userData = { hipL, hipR, shL, shR };
  scene.add(g); people.push(g); return g;
}
function walkPose(p, phase, amt = 1) {
  const s = Math.sin(phase) * .45 * amt;
  p.userData.hipL.rotation.x = s; p.userData.hipR.rotation.x = -s;
  p.userData.shL.rotation.x = -s * .8; p.userData.shR.rotation.x = s * .8;
}
// Clienta del autopago 3 (la escena principal)
const hero = person(0x1f3b5a); hero.position.set(6, 0, KZ - .62); hero.rotation.y = 0;
// Otros clientes en autopago 1 y 4
const c1 = person(0x8c9aa8); c1.position.set(2, 0, KZ - .62);
const c4 = person(0xb46a5a); c4.position.set(8, 0, KZ - .62);
// Caminantes en pasillos
const walkers = [
  { p: person(), path: [V(.9, 0, -6), V(.9, 0, 4)], speed: .07, off: .1 },
  { p: person(0x5f7c99), path: [V(-1.2, 0, 4), V(-1.2, 0, -10)], speed: .07, off: .35 },
  { p: person(0xd2b48c), path: [V(-5.1, 0, -9), V(-5.1, 0, 0)], speed: .06, off: .6 },
  { p: person(), path: [V(5.1, 0, -10), V(5.1, 0, -2)], speed: .05, off: .2 },
  { p: person(0x7a8f6a), path: [V(10.8, 0, 1.5), V(1.2, 0, 1.5)], speed: .06, off: .5 },
];

// Cestas y artículos en el autopago 3
const basketMat = mat(0x2c6a99, { roughness: .4 });
function basket(x) {
  const b = new THREE.Group();
  const w = .36, d = .26, h = .2, t = .012;
  const parts = [[w, t, d, 0, 0, 0], [w, h, t, 0, h / 2, d / 2], [w, h, t, 0, h / 2, -d / 2], [t, h, d, w / 2, h / 2, 0], [t, h, d, -w / 2, h / 2, 0]];
  parts.forEach(([a, bb, c, px, py, pz]) => { const m = new THREE.Mesh(new THREE.BoxGeometry(a, bb, c), basketMat); m.position.set(px, py, pz); m.castShadow = true; b.add(m); });
  b.position.set(x - .56, .82, KZ); scene.add(b); return b;
}
KX.forEach(x => basket(x));
const itemA = new THREE.Mesh(new THREE.BoxGeometry(.12, .17, .07), mat(0xe8584f, { clearcoat: 1, roughness: .25 }));
const itemB = new THREE.Mesh(new THREE.BoxGeometry(.1, .2, .1), mat(0x4087BA, { clearcoat: 1, roughness: .25 }));
[itemA, itemB].forEach(m => { m.castShadow = true; scene.add(m); });

// Anillo de alerta en el piso
const ring = new THREE.Mesh(new THREE.RingGeometry(.55, .62, 64), new THREE.MeshBasicMaterial({ color: AMBER, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }));
ring.rotation.x = -Math.PI / 2; ring.position.set(6, .015, KZ - .5); scene.add(ring);

// Zonas dibujadas en el piso (visibles en la toma de CCTV)
const zones = KX.map((x, i) => {
  const pts = [V(-.75, 0, -1.25), V(1.0, 0, -1.25), V(1.0, 0, .35), V(-.75, 0, .35)].map(p => p.add(V(x, .02, KZ)));
  const geo = new THREE.BufferGeometry().setFromPoints([...pts, pts[0]]);
  const ln = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: BLUE, transparent: true, opacity: 0 }));
  scene.add(ln); return ln;
});

// ---------- luces ----------
scene.add(new THREE.HemisphereLight(0xffffff, 0xb9c6d4, 0.45));
const sun = new THREE.DirectionalLight(0xfff6ec, .95);
sun.position.set(6, 14, 2); sun.target.position.set(4, 0, 4);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12, near: 1, far: 30 });
sun.shadow.bias = -.0004; sun.shadow.radius = 4;
scene.add(sun, sun.target);
const warm = new THREE.PointLight(0xffd8a0, 4, 6, 2); warm.position.set(5, 2.6, 5.6); scene.add(warm);

scene.traverse(o => { const ms = Array.isArray(o.material) ? o.material : [o.material]; ms.forEach(m => { if (m && 'envMapIntensity' in m) m.envMapIntensity = .55; }); });
prodMat.envMapIntensity = .55;
// ---------- posproceso ----------
const composer = new EffectComposer(renderer);
const renderPass = new RenderPass(scene, camera);
composer.addPass(renderPass);
const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), .28, .5, 1.0);
composer.addPass(bloom);
const gradePass = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, cctv: { value: 0 }, time: { value: 0 }, fade: { value: 0 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `
    uniform sampler2D tDiffuse; uniform float cctv, time, fade; varying vec2 vUv;
    float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233))) * 43758.5453); }
    void main(){
      vec2 uv = vUv;
      vec2 c = uv - .5; float r2 = dot(c,c);
      uv = mix(uv, .5 + c * (1. - .12 * r2), cctv);                // barril leve en CCTV
      vec3 col = texture2D(tDiffuse, uv).rgb;
      // gradación: sombras azul marino, luces neutras
      col = mix(col, col * vec3(.92,.97,1.04), .6);
      float l = dot(col, vec3(.299,.587,.114));
      vec3 cam = vec3(l) * vec3(.86,.96,1.0);
      col = mix(col, cam, cctv * .85);
      col += (h(uv * 900. + time) - .5) * (.018 + cctv * .05);       // grano
      col *= 1. - cctv * .06 * step(.5, fract(uv.y * 270.));          // líneas de barrido
      col *= 1. - r2 * (.55 + cctv * .6);                             // viñeta
      col = mix(col, vec3(.043,.102,.169), fade);
      gl_FragColor = vec4(col, 1.);
    }`,
});
composer.addPass(gradePass);
composer.addPass(new OutputPass());
composer.addPass(new SMAAPass(W, H));

// ---------- HUD 2D ----------
const hud = document.getElementById("hud").getContext("2d");
const tmpBox = new THREE.Box3();
function screenRect(points, cam) {
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, behind = false;
  for (const p of points) {
    const v = p.clone().project(cam);
    if (v.z > 1) behind = true;
    const sx = (v.x * .5 + .5) * W, sy = (-v.y * .5 + .5) * H;
    x0 = Math.min(x0, sx); y0 = Math.min(y0, sy); x1 = Math.max(x1, sx); y1 = Math.max(y1, sy);
  }
  return behind ? null : { x0, y0, x1, y1 };
}
function personRect(p, cam) {
  const c = p.position;
  const pts = [];
  for (const dx of [-.3, .3]) for (const dz of [-.25, .25]) for (const y of [0, 1.8]) pts.push(V(c.x + dx, y, c.z + dz));
  return screenRect(pts, cam);
}
function brackets(r, color, alpha, label, sub, scale = 1) {
  if (!r || alpha <= 0) return;
  const { x0, y0, x1, y1 } = r;
  const w = x1 - x0, h = y1 - y0;
  if (x1 < 0 || x0 > W || y1 < 0 || y0 > H) return;
  const arm = Math.max(10, Math.min(w, h) * .22);
  hud.save(); hud.globalAlpha = alpha; hud.strokeStyle = color; hud.lineWidth = 3 * scale; hud.lineCap = "round";
  hud.beginPath();
  hud.moveTo(x0, y0 + arm); hud.lineTo(x0, y0); hud.lineTo(x0 + arm, y0);
  hud.moveTo(x1 - arm, y0); hud.lineTo(x1, y0); hud.lineTo(x1, y0 + arm);
  hud.moveTo(x1, y1 - arm); hud.lineTo(x1, y1); hud.lineTo(x1 - arm, y1);
  hud.moveTo(x0 + arm, y1); hud.lineTo(x0, y1); hud.lineTo(x0, y1 - arm);
  hud.stroke();
  if (label) {
    hud.font = `700 ${Math.round(17 * scale)}px Montserrat`;
    const tw = hud.measureText(label).width;
    let sw = 0; if (sub) { hud.font = `400 ${Math.round(16 * scale)}px Questrial`; sw = hud.measureText(sub).width; }
    const pad = 10 * scale, bh = 30 * scale;
    const bw = tw + pad * 2 + (sub ? sw + 12 * scale : 0);
    const bx = Math.max(12, Math.min(W - bw - 12, x0)), by = Math.max(12, y0 - bh - 8 * scale);
    hud.fillStyle = color; hud.beginPath(); hud.roundRect(bx, by, bw, bh, 6 * scale); hud.fill();
    hud.fillStyle = color === CSS.amber ? "#14110a" : "#ffffff"; hud.textBaseline = "middle";
    hud.font = `700 ${Math.round(17 * scale)}px Montserrat`; hud.fillText(label, bx + pad, by + bh / 2 + 1);
    if (sub) { hud.font = `400 ${Math.round(16 * scale)}px Questrial`; hud.globalAlpha = alpha * .85; hud.fillText(sub, bx + pad + tw + 12 * scale, by + bh / 2 + 1); }
  }
  hud.restore();
}
function card(x, y, alpha, slide) {
  if (alpha <= 0) return;
  hud.save(); hud.globalAlpha = alpha; hud.translate(slide, 0);
  const w = 470, h = 172;
  hud.fillStyle = "rgba(12,28,46,.9)"; hud.beginPath(); hud.roundRect(x, y, w, h, 16); hud.fill();
  hud.strokeStyle = "rgba(255,255,255,.12)"; hud.lineWidth = 1.5; hud.stroke();
  hud.fillStyle = CSS.amber; hud.beginPath(); hud.roundRect(x, y, 6, h, [16, 0, 0, 16]); hud.fill();
  hud.textBaseline = "alphabetic";
  hud.fillStyle = "#a7b8ca"; hud.font = "400 19px Questrial"; hud.fillText("Autopago 3 · Cámara 07", x + 30, y + 40);
  hud.textAlign = "right"; hud.fillText("22:41:07", x + w - 26, y + 40); hud.textAlign = "left";
  hud.fillStyle = "#ffffff"; hud.font = "700 27px Montserrat"; hud.fillText("Artículo sin escanear", x + 30, y + 80);
  hud.fillStyle = CSS.amber; hud.font = "800 27px Montserrat"; hud.textAlign = "right"; hud.fillText("82 %", x + w - 26, y + 80); hud.textAlign = "left";
  hud.fillStyle = "#cfdbe7"; hud.font = "400 19px Questrial";
  hud.fillText("Pasó de la cesta a la bolsa sin cruzar el escáner.", x + 30, y + 116);
  hud.fillText("Clip de 12 s enviado a la central de monitoreo.", x + 30, y + 144);
  hud.restore();
}
function cctvHud(t, a) {
  if (a <= 0) return;
  hud.save(); hud.globalAlpha = a;
  const g = hud.createLinearGradient(0, H - 120, 0, H); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,.55)");
  hud.fillStyle = g; hud.fillRect(0, H - 120, W, 120);
  hud.textBaseline = "middle";
  hud.fillStyle = "#ffffff"; hud.font = "700 22px Montserrat"; hud.fillText("CAM 07 · AUTOPAGO", 48, H - 46);
  hud.fillStyle = "rgba(255,255,255,.72)"; hud.font = "400 19px Questrial"; hud.fillText("Análisis local · el video no sale de la tienda", 300, H - 46);
  const blink = Math.floor(t * 2) % 2 === 0;
  hud.fillStyle = CSS.red; if (blink) { hud.beginPath(); hud.arc(W - 372, H - 46, 8, 0, 7); hud.fill(); }
  hud.fillStyle = "#ffffff"; hud.font = "700 22px Montserrat"; hud.fillText("REC", W - 354, H - 46);
  const s = 7 + Math.floor(t - 10);
  hud.font = "400 22px Questrial"; hud.fillText(`04/12/2026  22:41:${String(s).padStart(2, "0")}`, W - 292, H - 46);
  hud.restore();
}

// ---------- coreografía ----------
const camPath = new THREE.CatmullRomCurve3([
  V(-.3, 3.85, -12.5), V(-.1, 3.55, -6.5), V(.8, 3.0, -1.2), V(2.4, 2.4, 2.2), V(3.2, 2.1, 5.0), V(4.0, 1.88, 6.45), V(4.3, 1.82, 6.85)
], false, "centripetal");
const tgtPath = new THREE.CatmullRomCurve3([
  V(1.9, 1.4, 1.0), V(4.0, 1.2, 5.0), V(5.9, 1.1, 6.8), V(6.9, 1.1, 7.0), V(7.3, 1.06, 6.98), V(7.45, 1.04, 6.95), V(7.45, 1.04, 6.95)
], false, "centripetal");

function itemPos(t) {
  // A: cesta → escáner (verde) → bolsa; B: cesta → bolsa por fuera del escáner
  const bx = 6 - .56, sx = 6, gx = 6 + .62, y0 = .9, z = KZ - .06;
  const a1 = ease(seg(t, 5.6, 6.4)), a2 = ease(seg(t, 6.7, 7.3));
  const A = V(lerp(lerp(bx, sx, a1), gx, a2), y0 + .05 + Math.sin(a1 * Math.PI) * .18 + a1 * .1 - a2 * .02 + Math.sin(a2 * Math.PI) * .12, lerp(z, z + .02, a2));
  const b1 = ease(seg(t, 7.6, 8.7));
  const B = V(lerp(bx, gx, b1), y0 + .06 + Math.sin(b1 * Math.PI) * .32, z + .2 * Math.sin(b1 * Math.PI));
  return { A, B, aIn: a2 >= 1, bIn: b1 >= 1 };
}

function render(frame) {
  const t = frame / FPS;
  seed = 99;
  const isCctv = t >= 10;

  // Cámara
  const cam = isCctv ? cctv : camera;
  if (!isCctv) {
    const u = ease(clamp01(t / 9.2)) * .775 + clamp01(t / 10) * .03;
    camera.position.copy(camPath.getPointAt(u));
    camera.lookAt(tgtPath.getPointAt(u));
    camera.fov = lerp(40, 38, ease(seg(t, 4, 10)));
    camera.setViewOffset(W, H, -lerp(300, 230, ease(seg(t, 0, 10))), 0, W, H); camera.updateProjectionMatrix();
  } else {
    const k = (t - 10) / 5;
    cctv.position.copy(CCTV_POS).add(V(0, -.2, 0));
    cctv.lookAt(V(5 + Math.sin(k * 1.2) * .15, .2, KZ - .2));
    cctv.fov = 74 - k * 3; cctv.updateProjectionMatrix();
  }
  if (window.DEBUG_CAM) { camera.position.set(...window.DEBUG_CAM[0]); camera.lookAt(...window.DEBUG_CAM[1]); camera.fov = 40; camera.updateProjectionMatrix(); }
  renderPass.camera = window.DEBUG_CAM ? camera : cam;

  // Caminantes
  walkers.forEach((w, i) => {
    const tt = ((t * w.speed + w.off) % 1);
    const pos = w.path[0].clone().lerp(w.path[1], tt);
    w.p.position.copy(pos);
    const dir = w.path[1].clone().sub(w.path[0]);
    w.p.rotation.y = Math.atan2(dir.x, dir.z);
    walkPose(w.p, t * 6.5 + i * 1.7);
  });
  // Clientes en kioscos: leve balanceo
  [c1, c4].forEach((p, i) => { p.userData.shR.rotation.x = -.6 - Math.sin(t * 2 + i) * .25; p.userData.shL.rotation.x = -.2; walkPose(p, 0, 0); p.userData.shR.rotation.x = -.7 - Math.sin(t * 2.2 + i * 2) * .3; });

  // Artículos de la clienta principal
  const ip = itemPos(t);
  itemA.position.copy(ip.A); itemB.position.copy(ip.B);
  itemA.rotation.y = t * .6; itemB.rotation.z = Math.sin(t * 3) * .2;
  // Brazos siguen al artículo activo
  const active = t < 7.45 ? ip.A : ip.B;
  hero.userData.shR.rotation.x = -.85 - (active.y - .95) * 1.1;
  hero.userData.shL.rotation.x = -.55 - (active.y - .95) * .6;
  hero.userData.shR.rotation.z = lerp(.25, -.35, clamp01((active.x - 5.44) / 1.24));
  hero.userData.shL.rotation.z = hero.userData.shR.rotation.z * .7;

  // Escáner: verde cuando A pasa encima
  scanners.forEach((s, i) => { s.material.emissive.set(0xe8584f); s.material.emissiveIntensity = .35 + Math.sin(t * 3 + i) * .05; });
  const overA = Math.abs(ip.A.x - 6) < .14 && t > 5.6 && t < 6.9;
  if (overA) { scanners[2].material.emissive.set(0x3fb37f); scanners[2].material.emissiveIntensity = 3.2; }
  const alert = t > 8.6;
  if (alert) { scanners[2].material.emissive.set(0xF2A31E); scanners[2].material.emissiveIntensity = 1.4 + Math.sin(t * 9) * .6; }

  // Anillo de alerta
  const pulse = (t * .9) % 1;
  ring.material.opacity = alert ? (1 - pulse) * .9 : 0;
  ring.scale.setScalar(1 + pulse * 1.6);

  // Zonas en el piso: solo en CCTV
  zones.forEach((z, i) => { z.material.opacity = isCctv ? .9 : 0; z.material.color.set(i === 2 && alert ? AMBER : BLUE); });

  // Posproceso
  gradePass.uniforms.cctv.value = isCctv ? 1 : 0;
  gradePass.uniforms.time.value = frame * .37;
  gradePass.uniforms.fade.value = 1 - easeOut(seg(t, 0, .8)) + easeOut(seg(t, 14.2, 15)) * 1;
  if (t >= 9.85 && t < 10.15) gradePass.uniforms.fade.value = Math.max(gradePass.uniforms.fade.value, 1 - Math.abs(t - 10) / .15) * 1; // destello de corte
  composer.render();

  // HUD
  hud.clearRect(0, 0, W, H);
  const fadeHud = 1 - seg(t, 14.0, 14.8);
  if (!isCctv) {
    const ha = easeOut(seg(t, 1.6, 2.4)) * fadeHud;
    walkers.forEach((w, i) => { const r = personRect(w.p, cam); if (r && r.x1 - r.x0 > 26) brackets(r, CSS.blueSoft, ha * .85, i === 0 ? "Persona" : null, i === 0 ? "0,97" : null, .9); });
    brackets(personRect(c1, cam), CSS.blueSoft, ha * .8, null, null, .9);
    brackets(personRect(c4, cam), CSS.blueSoft, ha * .8, null, null, .9);
    const heroColor = alert ? CSS.amber : CSS.blueSoft;
    const heroLabel = alert ? "Artículo sin escanear" : (t > 6.0 && t < 7.6 ? "Escaneado ✓" : "Autopago 3");
    const heroSub = alert ? "82 %" : (t > 6.0 && t < 7.6 ? "Cobrado" : "En uso");
    brackets(personRect(hero, cam), heroColor, easeOut(seg(t, 3.0, 3.8)) * fadeHud, heroLabel, heroSub, 1.1);
    // caja sobre el artículo B mientras se mueve
    if (t > 7.6 && t < 9.4) {
      const b = ip.B; const r = screenRect([V(b.x - .09, b.y - .12, b.z - .09), V(b.x + .09, b.y + .12, b.z + .09), V(b.x - .09, b.y + .12, b.z + .09), V(b.x + .09, b.y - .12, b.z - .09)], cam);
      if (r) { const pad = 12; brackets({ x0: r.x0 - pad, y0: r.y0 - pad, x1: r.x1 + pad, y1: r.y1 + pad }, CSS.amber, seg(t, 7.6, 7.9) * (1 - seg(t, 9.1, 9.4)), null, null, .9); }
    }
  } else {
    const a = easeOut(seg(t, 10.05, 10.5)) * fadeHud;
    cctvHud(t, a);
    [c1, hero, c4].forEach((p, i) => {
      const r = personRect(p, cam);
      const isHero = p === hero;
      brackets(r, isHero ? CSS.amber : CSS.blueSoft, a, isHero ? "Autopago 3 · alerta" : (i === 0 ? "Autopago 1 · OK" : "Autopago 4 · OK"), null, isHero ? 1.05 : .9);
    });
    walkers.forEach(w => { const r = personRect(w.p, cam); if (r && r.x1 - r.x0 > 30) brackets(r, CSS.blueSoft, a * .7, null, null, .8); });
    const ca = easeOut(seg(t, 10.9, 11.5)) * fadeHud;
    card(W - 530, H - 300, ca, (1 - ca) * 40);
  }
}

window.renderFrame = (n) => { render(n); return true; };
window.FRAMES = FPS * DURATION;
window.READY = true;
