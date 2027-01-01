// Your own hand, at the bottom right of the screen, with what you're holding in it: a block, a tool, a torch that
// burns. It swings as you work and sways as you walk. Other players hold what they hold too (inTheirHand, used by
// net.js).
import { G } from './state.js';
import './effects.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { ITEMS, SOLID, getBlock, topAt } from './engine.js';
import { plainArt } from './icons.js';
import { SKY_MIN, camera, dayU, lightAt, renderer, scene, shaderTime, solidMat } from './render.js';
import { EYE, player, swims } from './player.js';
import { pull } from './bow.js';
import { dropLook, mouse } from './interaction.js';
import { ripple } from './effects.js';

// Seen through a lens of its own, a longer one than the world's: that one is so wide that a cube close by and off to
// the side looks stretched
const eye = new THREE.PerspectiveCamera(46, 1, 0.05, 20);
const BACK = 0.6;
const own = new THREE.Scene();
const root = new THREE.Group();
const arm = new THREE.Group();
const grip = new THREE.Group();
own.fog = scene.fog;
own.add(root);
root.matrixAutoUpdate = false;
root.add(arm, grip);

const box = (w, h, d, color, x = 0, y = 0, z = 0) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color }));
  m.position.set(x, y, z);
  m.base = new THREE.Color(color);
  return m;
};

// a box whose sides are a little darker than its top, like the rest of the game
function shaded(...a) {
  const m = box(...a);
  const n = m.geometry.attributes.position.count;
  const c = new Float32Array(n * 3);
  const f = [0.86, 0.8, 1, 0.55, 0.78, 0.84];
  for (let i = 0; i < n; i++) c.fill(f[i >> 2], i * 3, i * 3 + 3);
  m.geometry.setAttribute('color', new THREE.BufferAttribute(c, 3));
  m.material.vertexColors = true;
  return m;
}

arm.add(
  shaded(0.2, 0.2, 0.62, 0xe9edf0, 0, 0, 0.36),
  shaded(0.215, 0.215, 0.05, 0xc9d0d7, 0, 0, 0.06),
  shaded(0.17, 0.17, 0.16, 0xf1d6b8, 0, 0, -0.04),
);

// the other arm shows only while you swim
const other = new THREE.Group();
for (const m of arm.children) {
  const c = m.clone();
  c.material = m.material.clone();
  c.base = m.base;
  other.add(c);
}
other.visible = false;
root.add(other);

/** A torch: a stick with pitch on its end, and a flame that's there while it burns. */
function torchModel() {
  const g = new THREE.Group();
  const stick = shaded(0.055, 0.52, 0.055, 0x8a6238);
  const head = shaded(0.074, 0.09, 0.074, 0x3a2a1c, 0, 0.27, 0);
  const flame = new THREE.Group();
  const parts = [
    [0.085, 0.09, 0xff8a24],
    [0.062, 0.12, 0xffb032],
    [0.036, 0.1, 0xffe28a],
    [0.018, 0.07, 0xfff6cc],
  ].map(([w, h, c], i) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), new THREE.MeshBasicMaterial({ color: c, fog: false }));
    m.position.y = 0.35 + i * 0.055;
    m.home = m.position.y;
    flame.add(m);
    return m;
  });
  const glow = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: halo(),
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      fog: false,
    }),
  );
  glow.position.y = 0.4;
  flame.add(glow);
  g.add(stick, head, flame);
  g.lit = f => {
    flame.visible = f > 0;
    if (!f) return;
    const t = shaderTime.value;
    parts.forEach((m, i) => {
      const k = 1 + 0.16 * Math.sin(t * (11 + i * 4) + i) * Math.sin(t * (7 + i));
      m.scale.set(f * (2 - k), f * k, f * (2 - k));
      m.position.y = m.home * (0.8 + 0.2 * f);
      m.rotation.y = t * (1 + i * 0.7);
    });
    glow.scale.setScalar((0.75 + 0.07 * Math.sin(t * 9)) * f);
  };
  return g;
}

let haloTex = null;

function halo() {
  if (haloTex) return haloTex;
  const c = document.createElement('canvas');
  c.width = c.height = 16;
  const g = c.getContext('2d');
  for (let y = 0; y < 16; y++)
    for (let x = 0; x < 16; x++) {
      const d = Math.hypot(x - 7.5, y - 7.5) / 8;
      const a = Math.max(0, 1 - d);
      g.fillStyle = `rgba(255,170,70,${((Math.round(a * a * 6) / 6) * 0.5).toFixed(3)})`;
      g.fillRect(x, y, 1, 1);
    }
  haloTex = new THREE.CanvasTexture(c);
  haloTex.magFilter = haloTex.minFilter = THREE.NearestFilter;
  haloTex.colorSpace = THREE.SRGBColorSpace;
  return haloTex;
}

/** A picture as a thing you can hold: a little box for each of its pixels, as thick as a pixel. */
const thick = {};

function solidArt(item, art) {
  if (thick[item]) return thick[item];
  const N = art.width;
  const d = art.getContext('2d').getImageData(0, 0, N, N).data;
  const on = (x, y) => x >= 0 && y >= 0 && x < N && y < N && d[(y * N + x) * 4 + 3] > 127;
  const T = (ITEMS[item].read ? 1.5 : 0.5) / N;
  const pos = [];
  const col = [];
  const idx = [];
  const c = new THREE.Color();
  let x0 = N;
  let x1 = 0;
  let y0 = N;
  let y1 = 0;
  for (let y = 0; y < N; y++)
    for (let x = 0; x < N; x++)
      if (on(x, y)) {
        x0 = Math.min(x0, x);
        x1 = Math.max(x1, x + 1);
        y0 = Math.min(y0, y);
        y1 = Math.max(y1, y + 1);
      }
  const ox = (x0 + x1) / 2;
  const quad = (k, ...p) => {
    const b = pos.length / 3;
    for (const q of p) {
      pos.push(...q);
      col.push(c.r * k, c.g * k, c.b * k);
    }
    idx.push(b, b + 1, b + 2, b, b + 2, b + 3);
  };
  for (let y = 0; y < N; y++)
    for (let x = 0; x < N; x++) {
      if (!on(x, y)) continue;
      const i = (y * N + x) * 4;
      const a = (x - ox) / N;
      const b = a + 1 / N;
      const h = (y1 - y) / N;
      const l = h - 1 / N;
      c.setRGB(d[i] / 255, d[i + 1] / 255, d[i + 2] / 255, THREE.SRGBColorSpace);
      quad(1, [a, l, T], [b, l, T], [b, h, T], [a, h, T]);
      quad(0.8, [b, l, -T], [a, l, -T], [a, h, -T], [b, h, -T]);
      if (!on(x - 1, y)) quad(0.62, [a, l, -T], [a, l, T], [a, h, T], [a, h, -T]);
      if (!on(x + 1, y)) quad(0.62, [b, l, T], [b, l, -T], [b, h, -T], [b, h, T]);
      if (!on(x, y - 1)) quad(1.12, [a, h, T], [b, h, T], [b, h, -T], [a, h, -T]);
      if (!on(x, y + 1)) quad(0.45, [a, l, -T], [b, l, -T], [b, l, T], [a, l, T]);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  g.computeBoundingSphere();
  return (thick[item] = g);
}

/** What an item looks like in a hand, about the point it's held at. */
function model(item) {
  if (item === 'torch') return torchModel();
  if (!ITEMS[item]) return new THREE.Group();
  const look = dropLook(item);
  const g = new THREE.Group();
  const art = look.flat && plainArt(item);
  const tool = !!ITEMS[item].tool;
  if (art) {
    const m = new THREE.Mesh(solidArt(item, art), new THREE.MeshBasicMaterial({ vertexColors: true }));
    const k = tool ? 0.62 : 0.4;
    m.scale.setScalar(k);
    m.position.y = tool ? -0.1 : -0.04;
    m.frustumCulled = false;
    g.add(m);
    g.flat = true;
    return g;
  }
  const m = new THREE.Mesh(look.geo, look.flat ? look.mat.clone() : solidMat);
  g.add(m);
  g.flat = look.flat;
  if (look.flat) {
    if (!look.mat.map?.image)
      (look.ready ||= []).push(() => {
        m.material.map = look.mat.map;
        m.material.needsUpdate = true;
      });
    const k = ITEMS[item].tool ? 0.62 : 0.4;
    m.scale.setScalar(k);
    m.position.set(0, ITEMS[item].tool ? 0.2 : 0.14, 0);
  } else {
    look.geo.computeBoundingBox();
    const b = look.geo.boundingBox;
    m.scale.setScalar(0.29);
    m.position.set(0.02, 0.05 - (b.max.y - 0.5) * 0.29 * 0.9, 0);
  } // something low is held higher, so that it shows
  m.frustumCulled = false;
  return g;
}

const shown = {
  item: undefined,
  model: null,
  up: 0,
  swing: 1,
  bob: 0,
  sky: 1,
  light: 1,
  wait: 0,
  swim: 0,
  go: 0,
  stroke: 0,
};

/** How much of the sky gets to where you are, roughly: the columns round you that are open above your head. */
function skyHere() {
  const x = Math.floor(player.pos.x);
  const z = Math.floor(player.pos.z);
  const y = Math.floor(player.pos.y + EYE);
  let open = 0;
  for (let a = -2; a <= 2; a++)
    for (let c = -2; c <= 2; c++)
      if (topAt(x + a * 2, z + c * 2) <= y && !SOLID[getBlock(x + a * 2, y, z + c * 2)]) open += a || c ? 1 : 6;
  return Math.min(1, open / 14);
}

/** Every frame, before the world is drawn: how far into a stroke they are, and the view rocking with it. */
export function swimView(dt) {
  const s = shown;
  const p = player;
  const ease = (a, b, k) => a + (b - a) * Math.min(1, dt * k);
  const on = swims(p) && !p.flying && !G.riding && G.state !== 'title';
  const speed = Math.hypot(p.vel.x, p.vel.z);
  s.swim = ease(s.swim, on ? 1 : 0, 6);
  s.go = ease(s.go, on ? Math.min(1, speed / 1.6) : 0, 5);
  if (!on && s.swim < 0.01) s.swim = s.stroke = 0;
  const was = s.stroke;
  if (on && G.state === 'playing') s.stroke += dt * (0.45 + 0.45 * s.go);
  const k = s.swim * s.go;
  camera.position.y += Math.sin(s.stroke * Math.PI * 2) * 0.045 * s.swim;
  camera.rotation.z = Math.sin(s.stroke * Math.PI) * 0.014 * k;
  // the water breaks where the hands go in
  if (on && !p.headInWater && s.go > 0.5 && Math.floor(s.stroke + 0.6) > Math.floor(was + 0.6)) {
    const [a, b] = [-Math.sin(p.yaw), -Math.cos(p.yaw)];
    const y = Math.floor(p.pos.y + 0.4) + 1;
    for (const q of [-0.35, 0.35]) ripple(p.pos.x + a * 0.9 - b * q, y, p.pos.z + b * 0.9 + a * q);
  }
}

// A stroke: both hands reach out ahead together, sweep round to the sides, and come back in under the chest
const REACH = [
  // when, how far to the side, how high, how far ahead, and how the arm turns (x, y)
  [0, 0.16, -0.5, -0.5, 0.35, 0.3],
  [0.3, 0.13, -0.3, -1.0, 0.08, 0.14],
  [0.42, 0.18, -0.29, -1.02, 0.06, 0.05],
  [0.72, 0.68, -0.36, -0.72, 0.2, -0.75],
  [0.88, 0.5, -0.6, -0.48, 0.5, -0.1],
  [1, 0.16, -0.5, -0.5, 0.35, 0.3],
];

function strokeAt(t, out) {
  t -= Math.floor(t);
  let i = 0;
  while (REACH[i + 1][0] < t) i++;
  const [a, b] = [REACH[i], REACH[i + 1]];
  let k = (t - a[0]) / (b[0] - a[0]);
  k = k * k * (3 - 2 * k);
  for (let j = 1; j < 6; j++) out[j - 1] = a[j] + (b[j] - a[j]) * k;
  return out;
}

const still = t => {
  // keeping afloat: the hands go out and in a little
  const c = Math.sin(t * Math.PI * 2);
  return [0.42 + 0.13 * c, -0.43 + 0.03 * Math.cos(t * Math.PI * 4), -0.74, 0.2, -0.12 - 0.35 * c];
};

const at = [];

/** Put an arm where the stroke has it. side: 1 is the right; k: how much of it, from where it is otherwise. */
function strokeArm(g, side, k) {
  const s = shown;
  const a = still(s.stroke);
  strokeAt(s.stroke, at);
  const [x, y, z, rx, ry] = a.map((v, i) => v + (at[i] - v) * s.go);
  const to = (v, w) => v + (w - v) * k;
  g.position.set(to(g.position.x, x * side), to(g.position.y, y), to(g.position.z, z));
  g.rotation.set(to(g.rotation.x, rx), to(g.rotation.y, ry * side), to(g.rotation.z, 0.12 * side));
}

/** Every frame, after the world is drawn (loop.js). */
export function drawHand(dt) {
  if (G.state === 'title' || G.control || G.noHand) return;
  const s = shown;
  const item = G.inv[G.selected]?.item ?? null;
  const busy = G.state === 'playing' && (mouse.left || (mouse.right && item && item !== 'bow'));
  if (item !== s.item) {
    s.up += dt * 7;
    if (s.up >= 1 || s.item === undefined) {
      if (s.model) {
        grip.remove(s.model);
      }
      s.model = item ? model(item) : null;
      if (s.model) grip.add(s.model);
      s.item = item;
      s.up = 1;
      s.sent = -1;
    }
  } else s.up = Math.max(0, s.up - dt * 6);
  if (busy && s.swing >= 1) s.swing = 0;
  s.swing = Math.min(1, s.swing + dt * 3.6);
  const speed = Math.hypot(player.vel.x, player.vel.z);
  if (player.onGround && G.state === 'playing') s.bob += dt * speed * 1.7;
  const walk = Math.min(1, speed / 4.3);
  const w = Math.sin(s.swing * Math.PI);
  const sway = Math.sin(s.bob) * 0.018 * walk;
  const lift = Math.abs(Math.cos(s.bob)) * 0.016 * walk;
  if ((s.wait -= dt) < 0) {
    s.wait = 0.2;
    s.skyTo = skyHere();
  }
  s.sky += (s.skyTo - s.sky) * Math.min(1, dt * 5);
  // as bright as what's round it: the sky, and the nearest light
  const p = player.pos;
  const l = lightAt(p.x, p.y + 1, p.z);
  const near = G.torch || (l ? Math.max(0, 1 - Math.hypot(l[0] - p.x, l[1] - p.y - 1, l[2] - p.z) / l[3]) : 0);
  const k = s.sky * s.sky * (3 - 2 * s.sky);
  const day = dayU.value * (SKY_MIN + (1 - SKY_MIN) * k);
  const bright = Math.min(1.1, day + near * 0.8 * (1.05 - day));
  s.light = bright;
  const tint = m => {
    if (m.material?.isMeshBasicMaterial && m.base) m.material.color.copy(m.base).multiplyScalar(bright);
  };
  arm.children.forEach(tint);
  other.children.forEach(tint);
  if (s.model) {
    if (s.model.lit) {
      s.model.lit(G.torch ? +G.torch : 0);
      s.model.children.forEach(tint);
    } else if (s.model.flat) s.model.children[0].material.color.setScalar(bright);
    else if (!s.model.children.length) {
      /* nothing to show */
    } else {
      const at = Math.round(s.sky * 10) / 10;
      if (s.sent !== at) {
        s.sent = at;
        const g = s.model.children[0].geometry.attributes.sky;
        if (g) {
          g.array.fill(at);
          g.needsUpdate = true;
        }
      }
    }
  }
  const x = 0.46 + sway - w * 0.16;
  const y = -0.46 - lift - s.up * 0.45 + w * 0.05;
  const z = -0.74 - w * 0.16;
  arm.position.set(x + 0.03, y - 0.05, z + 0.08);
  arm.rotation.set(0.5 - w * 0.55, 0.28 + w * 0.3, 0.12);
  grip.position.set(x, y, z);
  // a bow comes up in front of you as it's drawn
  const drawn = s.item === 'bow' ? pull() : 0;
  if (drawn) grip.position.set(x - drawn * 0.3, y + drawn * 0.3, z + drawn * 0.12);
  if (s.item === 'torch') grip.rotation.set(-0.18 - w * 0.7, 0.2, -0.12 + w * 0.2);
  else if (s.model?.flat) grip.rotation.set(-0.12 - w * 1.05, -1.15 + w * 0.25, 0.22 + w * 0.1);
  else grip.rotation.set(-w * 0.8, 0.75 + w * 0.3, 0);
  // swimming: both arms, or the left alone when there's something in the right hand (that stays up, out of the water)
  other.visible = s.swim > 0.01;
  if (other.visible) {
    other.position.set(-0.5, -0.95, -0.6);
    other.rotation.set(0.5, -0.28, -0.12);
    strokeArm(other, -1, s.swim);
    if (!item && !busy) strokeArm(arm, 1, s.swim);
    else {
      const up = Math.sin(s.stroke * Math.PI * 2) * 0.025 * s.swim;
      arm.position.y += up;
      grip.position.y += up;
    }
  }
  for (const o of [arm, grip, other]) o.position.z -= BACK;
  camera.updateMatrixWorld();
  eye.position.copy(camera.position);
  eye.quaternion.copy(camera.quaternion);
  if (eye.aspect !== camera.aspect) {
    eye.aspect = camera.aspect;
    eye.updateProjectionMatrix();
  }
  root.matrix.copy(camera.matrixWorld);
  root.matrixWorldNeedsUpdate = true;
  const auto = renderer.autoClear;
  renderer.autoClear = false;
  renderer.clearDepth();
  renderer.render(own, eye);
  renderer.autoClear = auto;
}

/** What another player holds: put into their hand, a group in front of them. lit: it's a torch that burns. */
export function inTheirHand(hand, item, lit) {
  if (hand.item !== item) {
    hand.item = item;
    hand.clear();
    hand.model = null;
    if (item) {
      try {
        hand.model = model(item);
      } catch (e) {
        return;
      }
      const flat = hand.model.flat;
      hand.model.scale.setScalar(item === 'torch' ? 1 : 0.95);
      if (flat) {
        hand.model.rotation.set(-0.5, -Math.PI / 2, 0);
        hand.model.position.y = -0.09;
      }
      hand.add(hand.model);
    }
  }
  hand.lit = lit;
}
