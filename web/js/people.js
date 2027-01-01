// What other players look like: a field scientist, in an open lab coat over a shirt in the player's own colour, a hat
// with goggles on it, and boots. Everything is drawn in little squares, like the blocks. moveLimbs has them walk, swim,
// ride and look about; net.js says where they are.
import './state.js'; // load order: the module before this one runs first
import * as THREE from 'three';
import { B, SOLID, blockAtPos } from './engine.js';
import { ripple } from './effects.js';

const PX = 0.04; // how big one of the squares is, in blocks
const SIZE = 128; // the picture all of one person's sides are on
const SKIN = '#f1d6b8';
const COAT = '#eceff2';
const HAIR = ['#3a2a20', '#6b4426', '#a8703a', '#2a2a30', '#8a3f22', '#c9a45a'];
// the sides of a box, in the order three.js has them; they face -z
const SIDES = ['right', 'left', 'top', 'bottom', 'back', 'front'];

const shade = (c, k) => `#${new THREE.Color(c).multiplyScalar(k).getHexString()}`;

/** One person's boxes, and the picture they share. */
class Kit {
  constructor() {
    this.canvas = document.createElement('canvas');
    this.canvas.width = this.canvas.height = SIZE;
    this.g = this.canvas.getContext('2d');
    this.x = this.y = this.row = 0;
    this.tex = new THREE.CanvasTexture(this.canvas);
    this.tex.magFilter = this.tex.minFilter = THREE.NearestFilter;
    this.tex.generateMipmaps = false;
    this.tex.colorSpace = THREE.SRGBColorSpace;
    this.mat = new THREE.MeshLambertMaterial({ map: this.tex });
  }

  /** A box of w by h by d squares in one colour, and what paint(side, dot) adds: dot(x, y, colour, wide, high). */
  box(w, h, d, colour, paint) {
    const geo = new THREE.BoxGeometry(w * PX, h * PX, d * PX);
    const uv = geo.attributes.uv;
    [w, h, d] = [w, h, d].map(Math.round); // (a part can be a hair thinner than its picture, to fit inside another)
    SIDES.forEach((side, i) => {
      const fw = side === 'right' || side === 'left' ? d : w;
      const fh = side === 'top' || side === 'bottom' ? d : h;
      if (this.x + fw > SIZE) {
        this.x = 0;
        this.y += this.row;
        this.row = 0;
      }
      const { g, x, y } = this;
      g.fillStyle = colour;
      g.fillRect(x, y, fw, fh);
      // a little uneven, as cloth is
      for (let a = 0; a < fw; a++)
        for (let b = 0; b < fh; b++)
          if ((a * 7 + b * 13 + i * 5) % 11 < 2) {
            g.fillStyle = shade(colour, 0.94);
            g.fillRect(x + a, y + b, 1, 1);
          }
      paint?.(
        side,
        (a, b, c, wide = 1, high = 1) => {
          g.fillStyle = c;
          g.fillRect(x + a, y + b, Math.min(wide, fw - a), Math.min(high, fh - b));
        },
        fw,
        fh,
      );
      const e = 0.02; // (just inside its edges, so that nothing of the next side shows)
      const [u0, u1] = [(x + e) / SIZE, (x + fw - e) / SIZE];
      const [v0, v1] = [1 - (y + fh - e) / SIZE, 1 - (y + e) / SIZE];
      [
        [u0, v1],
        [u1, v1],
        [u0, v0],
        [u1, v0],
      ].forEach(([u, v], k) => uv.setXY(i * 4 + k, u, v));
      this.x += fw;
      this.row = Math.max(this.row, fh);
    });
    return new THREE.Mesh(geo, this.mat);
  }

  dispose(group) {
    group.traverse(m => m.geometry?.dispose());
    this.tex.dispose();
    this.mat.dispose();
  }
}

const joint = (x, y, z = 0) => {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  return g;
};

const put = (to, mesh, x, y, z = 0) => {
  mesh.position.set(x, y, z);
  to.add(mesh);
  return mesh;
};

/** Somebody in that colour. Their name decides their hair. */
export function person(colour, name) {
  const kit = new Kit();
  const shirt = `#${new THREE.Color(colour).getHexString()}`;
  let n = 0;
  for (const c of name) n = (n * 31 + c.charCodeAt(0)) >>> 0;
  const hair = HAIR[n % HAIR.length];
  const long = (n >> 4) % 2 === 1;
  const rig = new THREE.Group();

  // the coat hangs open: the shirt, a belt and the top of the trousers show between its edges
  const trim = '#c3cbd3';
  put(
    rig,
    kit.box(13, 20, 8, COAT, (side, dot, w, h) => {
      if (side === 'front') {
        dot(4, 0, shirt, 5, 15);
        dot(4, 0, shade(shirt, 0.8), 5, 1);
        dot(5, 0, SKIN, 3, 1);
        for (let y = 3; y < 14; y += 3) dot(6, y, shade(shirt, 0.72));
        dot(4, 15, '#4a3526', 5, 2);
        dot(6, 15, '#d9b04a', 1, 2);
        dot(4, 17, '#6b6249', 5, 3);
        // lapels, and the edges of the coat
        for (const x of [3, 9]) dot(x, 0, trim, 1, 20);
        for (const x of [4, 8]) dot(x, 0, COAT, 1, 4);
        for (const x of [4, 8]) dot(x, 4, trim);
        // pockets, a pen in one, and a badge
        for (const x of [0, 10]) dot(x, 13, trim, 3, 1);
        dot(10, 5, trim, 3, 1);
        dot(11, 3, '#3f6fb0', 1, 2);
        dot(1, 5, '#f4c542', 2, 3);
        dot(1, 6, '#5b4a20', 2, 1);
      } else if (side === 'back') {
        dot(0, 0, trim, w, 1);
        dot(3, 11, trim, 7, 1);
        dot(6, 12, trim, 1, 8);
      } else if (side === 'top') dot(4, 2, SKIN, 5, 4);
      if (side !== 'top' && side !== 'bottom' && side !== 'front') dot(0, h - 1, trim, w, 1);
    }),
    0,
    1.05,
  );
  // a satchel at the hip
  put(
    rig,
    kit.box(6, 6, 3, '#8a5c34', (side, dot, w) => {
      if (side !== 'back') return;
      dot(0, 0, '#74492a', w, 3);
      dot(2, 3, '#d9b04a', 2, 1);
    }),
    0.12,
    0.84,
    0.21,
  );

  // legs: a thigh, and a shin with a boot on it
  const legs = [-1, 1].map(s => {
    const hip = joint(s * 0.128, 0.68);
    const cloth = s < 0 ? '#7d7356' : '#776d51';
    const pocket = (side, dot) => {
      if (side === (s < 0 ? 'left' : 'right')) {
        dot(1, 3, shade(cloth, 0.8), 5, 4);
        dot(1, 3, shade(cloth, 0.66), 5, 1);
      }
    };
    put(hip, kit.box(6, 9, 7, cloth, pocket), 0, -4.5 * PX);
    const knee = joint(0, -8.5 * PX);
    put(knee, kit.box(5.9, 6, 6.9, cloth), 0, -2.6 * PX);
    put(
      knee,
      kit.box(6.4, 4, 9, '#5a3d28', (side, dot, w, h) => {
        if (side === 'top') return;
        dot(0, h - 1, '#2e2018', w, 1);
        if (side === 'front') dot(2, 0, '#c9b48a', 2, 1);
      }),
      0,
      -6.5 * PX,
      -0.035,
    );
    hip.add(knee);
    hip.knee = knee;
    rig.add(hip);
    return hip;
  });

  // arms: down to the elbow, and on to the hand
  const arms = [-1, 1].map(s => {
    const shoulder = joint(s * 0.345, 1.4);
    put(shoulder, kit.box(4, 10, 5, shade(COAT, 0.97)), 0, -4 * PX);
    const elbow = joint(0, -8.5 * PX);
    put(
      elbow,
      kit.box(3.9, 8, 4.9, shade(COAT, 0.97), (side, dot, w, h) => {
        if (side !== 'top' && side !== 'bottom') dot(0, h - 2, trim, w, 2);
      }),
      0,
      -3.5 * PX,
    );
    put(elbow, kit.box(3, 3, 4, SKIN), 0, -8.8 * PX);
    shoulder.add(elbow);
    shoulder.elbow = elbow;
    rig.add(shoulder);
    return shoulder;
  });
  const hand = new THREE.Group();
  arms[1].elbow.add(hand);

  // the head turns at the neck
  const head = joint(0, 1.45);
  put(
    head,
    kit.box(10, 10, 9, SKIN, (side, dot, w, h) => {
      const dark = shade(SKIN, 0.82);
      if (side === 'front') {
        dot(0, 0, hair, w, 3);
        dot(0, 3, hair, 1, 2);
        dot(9, 3, hair, 1, 2);
        for (const [white, pupil] of [
          [2, 3],
          [7, 6],
        ]) {
          dot(white, 4, '#ffffff', 1, 2);
          dot(pupil, 4, '#2b2f3a', 1, 2);
        }
        dot(4, 6, dark, 2, 1);
        // a smile
        for (const x of [3, 6]) dot(x, 7, '#b06a5a');
        dot(4, 8, '#b06a5a', 2, 1);
      } else if (side === 'back') dot(0, 0, hair, w, long ? h : 8);
      else if (side === 'top') dot(0, 0, hair, w, h);
      else if (side !== 'bottom') {
        // the back of the head is at the left of the right side, and at the right of the left one
        const back = side === 'right' ? 4 : 0;
        dot(0, 0, hair, w, 3);
        dot(back, 3, hair, 5, long ? 7 : 4);
        dot(side === 'right' ? 3 : 5, 5, dark, 1, 2);
      }
    }),
    0,
    5 * PX,
  );
  if (long) put(head, kit.box(8, 6, 2, hair), 0, -1 * PX, 4.6 * PX);
  const felt = '#b89b62';
  put(
    head,
    kit.box(11, 4, 10, felt, (side, dot, w) => {
      if (side !== 'top' && side !== 'bottom') dot(0, 2, shirt, w, 2);
      if (side === 'top') dot(3, 4, shade(felt, 0.82), 5, 2);
    }),
    0,
    11 * PX,
  );
  put(
    head,
    kit.box(16, 1, 15, '#a98c56', (side, dot, w, h) => {
      if (side !== 'top') return;
      dot(0, 0, shade(felt, 0.8), w, 1);
      dot(0, h - 1, shade(felt, 0.8), w, 1);
      dot(0, 0, shade(felt, 0.8), 1, h);
      dot(w - 1, 0, shade(felt, 0.8), 1, h);
    }),
    0,
    8.6 * PX,
  );
  put(
    head,
    kit.box(8, 3, 1, '#3a3f4a', (side, dot) => {
      if (side !== 'front') return;
      for (const x of [1, 5]) {
        dot(x, 0, '#6fc8dc', 2, 2);
        dot(x, 0, '#d6f4fa');
      }
    }),
    0,
    11 * PX,
    -5.4 * PX,
  );
  rig.add(head);
  return { rig, legs, left: arms[0], right: arms[1], hand, head, dispose: () => kit.dispose(rig) };
}

const ease = (a, b, k) => a + (b - a) * Math.min(1, k);

/** They walk, swim, ride or stand there. gone: how far they've come since the last frame. */
export function moveLimbs(o, dt, gone) {
  const p = o.group.position;
  const id = up => blockAtPos(p.x, p.y + up, p.z);
  const sits = o.sit !== undefined && !o.down;
  const swim = !o.down && !o.saddle && !sits && id(0.4) === B.water && id(0.9) === B.water && !SOLID[id(-0.1)];
  const on = !swim && !o.down && !o.saddle && !sits && !!SOLID[id(-0.1)];
  const fast = gone > 1.5 || !dt ? 0 : gone / dt;
  const m = (o.limbs ||= { swim: 0, go: 0, walk: 0, ride: 0, sit: 0, hold: 0, t: 0, step: 0, look: 0 });
  m.swim = ease(m.swim, swim ? 1 : 0, dt * 6);
  m.go = ease(m.go, swim ? Math.min(1, fast / 1.4) : 0, dt * 4);
  m.walk = ease(m.walk, on ? Math.min(1, fast / 4) : 0, dt * 10);
  m.ride = ease(m.ride, o.saddle ? 1 : 0, dt * 10);
  m.sit = ease(m.sit, sits ? 1 : 0, dt * 10);
  m.hold = ease(m.hold, o.hand.item ? 1 : 0, dt * 10);
  m.look = ease(m.look, o.down ? 0 : o.pitch || 0, dt * 10);
  const was = m.t;
  m.t += dt * (0.5 + 0.5 * m.go);
  m.step += Math.min(gone, 1) * 2.1;
  const turn = Math.PI * 2 * m.t;
  const stroke = m.swim * m.go;
  const lie = m.swim * (0.15 + 1.2 * m.go); // how far forward they lean: flat in the water as they swim
  const bounce = Math.abs(Math.cos(m.step)) * 0.035 * m.walk;
  o.rig.rotation.x = -lie;
  // (about the chest, so that the head stays where it is)
  o.rig.position.set(
    0,
    1.25 * (1 - Math.cos(lie)) + Math.sin(turn) * 0.03 * m.swim + bounce - (o.sit || 0) * m.sit,
    1.25 * Math.sin(lie),
  );
  // they roll a little from one arm to the other
  o.rig.rotation.z = Math.sin(turn) * 0.16 * stroke;
  o.head.rotation.x = lie * 0.75 + m.look * 0.8 * (1 - stroke);

  // legs
  const kick = Math.sin(turn * 3) * (0.3 + 0.08 * m.go) * m.swim;
  o.legs.forEach((leg, i) => {
    const s = i ? -1 : 1;
    const swing = Math.sin(m.step) * s;
    leg.rotation.x = (swing * 0.65 * m.walk + kick * s) * (1 - m.ride) * (1 - m.sit) + 1.05 * m.ride + 1.45 * m.sit;
    leg.rotation.z = (i ? 1 : -1) * 0.42 * m.ride;
    // the knee bends as that leg comes forward
    const lift = Math.max(0, Math.cos(m.step) * s) * 0.9 * m.walk + (0.25 - 0.2 * Math.sin(turn * 3) * s) * m.swim;
    leg.knee.rotation.x = -lift * (1 - m.ride) * (1 - m.sit) - 0.95 * m.ride - 1.35 * m.sit;
  });

  // arms: over the top and down through the water, one after the other. Treading water they go out and in
  const over = a => (0.5 - (a - Math.floor(a))) * Math.PI * 2; // from straight ahead, down, back, and over
  const idle = Math.sin(turn * 0.45) * 0.03;
  const arm = (g, a, s, side) => {
    const r = a - Math.floor(a);
    const back = r > 0.5 ? Math.sin((r - 0.5) * Math.PI * 2) : 0; // (the elbow bends on the way back over)
    g.rotation.x =
      (Math.sin(m.step) * -0.6 * s * m.walk + idle + 0.35 * m.ride + 0.5 * m.sit) * (1 - stroke) + over(a) * stroke;
    g.rotation.z = side * (0.04 + (0.75 + 0.3 * Math.sin(turn)) * m.swim * (1 - m.go));
    g.elbow.rotation.x =
      (0.12 + 0.35 * m.walk + 0.6 * (m.ride + m.sit) + 0.3 * m.swim) * (1 - stroke) + 0.8 * back * stroke;
  };
  arm(o.left, m.t, 1, -1);
  arm(o.right, m.t + 0.5, -1, 1);
  // what they hold stays up, ahead of them
  const { right, hand } = o;
  const up = 0.55 + lie + 0.2 * m.swim - Math.sin(m.step) * 0.08 * m.walk;
  right.rotation.x = right.rotation.x + (up - right.rotation.x) * m.hold;
  right.rotation.z *= 1 - m.hold;
  right.elbow.rotation.x = right.elbow.rotation.x + (1.05 - right.elbow.rotation.x) * m.hold;
  const a = right.rotation.x + right.elbow.rotation.x - lie;
  hand.position.set(0, -9 * PX + 0.08 * Math.cos(a), -0.08 * Math.sin(a));
  hand.rotation.x = -a;

  // (each hand breaks the water as it goes in, ahead of them)
  if (swim && m.go > 0.5)
    for (const [at, side] of o.hand.item
      ? [[0, -1]]
      : [
          [0, -1],
          [0.5, 1],
        ])
      // prettier-ignore
      if (Math.floor(m.t + at) > Math.floor(was + at)) {
        const [s, c] = [Math.sin(o.group.rotation.y), Math.cos(o.group.rotation.y)];
        ripple(p.x - s * 0.8 + c * 0.35 * side, Math.floor(p.y + 0.9) + 1, p.z - c * 0.8 - s * 0.35 * side);
      }
}
