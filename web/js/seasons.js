// The time of year, as it looks. The server keeps it (blocklab/seasons.py): 0 is the first day of spring, 0.25 of
// summer, 0.5 of fall and 0.75 of winter. Nothing is built again when it changes: every corner of the land says what
// it's made of (LOOK, put there by meshing.js), and the graphics card works out the leaves, grass, flowers and snow
// from that and a few numbers that move with the year.
import { settings, TICK } from './engine.js';
import { G } from './state.js';

export const SEASONS = ['Spring', 'Summer', 'Fall', 'Winter'];
/** What a corner belongs to: leaves that fall, anything with grass on it, flowers that only come up in spring, leaves that stay, and wild plants. */
export const LOOK = { leaves: 1, grass: 2, flower: 3, needles: 4, plant: 5, water: 6 };

/** Between points of the year, [when, how much]: from one to the next in a straight line, and round from the last to the first. */
const curve =
  (...points) =>
  year => {
    const last = points.length - 1;
    let i = points.findIndex(p => p[0] > year) - 1;
    if (i === -2) i = last;
    const [a, from] = points[i < 0 ? last : i];
    const [b, to] = points[(i < 0 ? last : i) === last ? 0 : i + 1];
    const long = (b - a + 1) % 1 || 1;
    return from + (to - from) * (((year - a + 1) % 1) / long);
  };

const CURVES = {
  // how much of the leaves is out
  leaves: curve([0.0, 0], [0.12, 1], [0.58, 1], [0.73, 0]),
  // how far they've turned
  turned: curve([0.1, 0], [0.48, 0], [0.6, 1], [0.99, 1]),
  // how much of them lies on the ground
  litter: curve([0.08, 0], [0.54, 0], [0.7, 1], [0.8, 1]),
  snow: curve([0.05, 0], [0.735, 0], [0.8, 1], [0.95, 1]),
  // how brown the grass is
  dry: curve([0.09, 0], [0.45, 0], [0.7, 1], [0.97, 1]),
  flowers: curve([0.02, 0], [0.11, 1], [0.3, 1], [0.44, 0.3], [0.56, 0]),
  // blossom on some of the trees
  blossom: curve([0.03, 0], [0.09, 1], [0.15, 1], [0.21, 0]),
  // the light green of new leaves and grass
  fresh: curve([0.0, 1], [0.13, 1], [0.27, 0], [0.99, 0]),
};

/** What it's like now: each of the numbers above. */
export const season = { on: false };

export const seasonU = {
  on: { value: 0 },
  leaves: { value: [1, 0, 0, 0] }, // out, turned, on the ground, blossom
  ground: { value: [0, 0, 0, 0] }, // snow, brown, flowers, light green
  hole: { value: [0, 0, 0] }, // where you're in the water, and have broken the ice: x, z, how wide
};

/** How much a place changes with the season, from its climate (0 the coldest, 1 the hottest). As in seasons.py. */
export const change = t => Math.max(0.12, Math.min(1, 1 - (t - 0.58) / 0.16));

/** How much warmer than usual it is, from -1 in the middle of winter to 1 in the middle of summer. */
export const warmth = () => (season.on ? Math.cos(2 * Math.PI * (G.year - 0.4)) : 0);

/** Whether snow falls here instead of rain. */
export const snowsHere = t => season.on && G.year > 0.72 && t < 0.62;

export const seasonName = () => (season.on ? SEASONS[Math.floor(G.year * 4) % 4] : '');

// who sleeps through the winter, who's away, and how many there are of the rest: as in seasons.py, for the animals of a
// world you play alone
const GONE = new Set(['bear', 'hedgehog', 'frog', 'snake', 'turtle', 'raccoon', 'lizard', 'flamingo']);
const MANY = [1.15, 1.2, 0.9, 0.35];

/** How likely an animal is to be about, against the usual (1), where the climate is like this. */
export function about(kind, t) {
  if (!season.on || t < 0.2) return 1;
  const now = Math.floor(G.year * 4) % 4;
  const k = change(t);
  return now === 3 && k > 0.5 && GONE.has(kind) ? 0 : 1 + (MANY[now] - 1) * k;
}

/** The world says what time of year it is: null in one that has none. */
export function setYear(year) {
  season.on = typeof year === 'number';
  G.year = season.on ? year : 0.36;
  updateSeason();
}

/** Each tick: on it goes, as on the server. */
export function tickYear() {
  if (season.on && (settings.season ?? 'cycle') === 'cycle')
    G.year = (G.year + TICK / (4 * Math.max(0.05, settings.seasonDays || 6) * 600)) % 1;
}

export function updateSeason() {
  for (const [k, f] of Object.entries(CURVES)) season[k] = season.on ? f(G.year) : k === 'leaves' ? 1 : 0;
  seasonU.on.value = season.on ? 1 : 0;
  seasonU.leaves.value = [season.leaves, season.turned, season.litter, season.blossom];
  seasonU.ground.value = [season.snow, season.dry, season.flowers, season.fresh];
}

// ----- for the graphics card (render.js puts these in its programs) -----
// look: what it is and how much this place changes; how much snow lies on it (1 on top, 0.5 down its side); how many
// leaves fall on it; how bright this corner is
const NOISE = `float hash3(vec3 p) { p = fract(mod(p, 509.0) * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float hills(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash3(vec3(i, 1.0)), hash3(vec3(i + vec2(1.0, 0.0), 1.0)), f.x), mix(hash3(vec3(i + vec2(0.0, 1.0), 1.0)), hash3(vec3(i + 1.0, 1.0)), f.x), f.y); }`;

export const SEASON_VERTEX = `
attribute vec4 look; varying vec4 vLook2; varying vec3 vRest;
uniform float uSeasonOn; uniform vec4 uGround;
varying vec3 vHills; // which colour this tree turns, how early, and how brown the grass goes: they change slowly from place to place
${NOISE}
float lookKind() { return floor(look.x * 255.0 / 16.0 + 0.01); }
`;

// a flower comes up out of the ground, and wild plants sink into the snow
export const SEASON_MOVE = `
vRest = (modelMatrix * vec4(position, 1.0)).xyz;
{ float kind = lookKind(), much = look.x * 255.0 / 15.0 - kind * 16.0 / 15.0;
  vLook2 = vec4(kind, much, look.y, look.z);
  vHills = uSeasonOn > 0.0 && kind > 0.5 ? vec3(hills(vRest.xz * 0.16 + 3.7), hills(vRest.zx * 0.13 + 11.3), hills(vRest.xz * 0.3)) : vec3(0.0);
  if (kind == 3.0) transformed.y -= 1.0 - uGround.z * much * uSeasonOn;
  if (kind == 5.0 && uSeasonOn > 0.0) transformed.y -= 0.7 * uGround.x * smoothstep(0.12, 1.0, much); }
`;

export const SEASON_COLOURS = `
varying vec4 vLook2; varying vec3 vRest; varying float vBright; varying vec3 vHills;
uniform float uSeasonOn; uniform vec4 uLeaves; uniform vec4 uGround; uniform vec2 uTiles; uniform vec2 uCell;
${NOISE}
vec3 fallColour(float k) { return k < 0.34 ? vec3(0.62, 0.33, 0.045) : k < 0.62 ? vec3(0.58, 0.17, 0.028) : k < 0.8 ? vec3(0.42, 0.055, 0.03) : vec3(0.3, 0.13, 0.05); }
`;

export const SEASON_PAINT = `
if (uSeasonOn > 0.0 && (vLook2.x > 0.5 || vLook2.z > 0.0)) {
  float kind = floor(vLook2.x + 0.5), much = vLook2.y;
  vec3 dot3 = floor(vRest * 16.0 + 0.02);        // which of the blocks' pixels this is
  float h = hash3(dot3);
  float cold = smoothstep(0.12, 0.9, much), snow = uGround.x * cold;
  if (kind == 1.0) {
    float tree = vHills.x, when = vHills.y;     // trees don't all do it at once
    float out_ = mix(1.0, clamp(uLeaves.x * 1.3 - when * 0.3, 0.0, 1.0), smoothstep(0.12, 0.5, much));
    if (h < out_) {
      float light = texture2D(map, vMapUv).g * vBright * 2.1;
      vec3 turned = fallColour(clamp(tree * 1.25 - 0.18 + (h - 0.5) * 0.24, 0.0, 0.99)) * light;
      diffuseColor.rgb = mix(diffuseColor.rgb, turned, clamp(uLeaves.y * 1.7 - when * 0.7, 0.0, 1.0) * much);
      diffuseColor.rgb *= mix(vec3(1.0), vec3(1.3, 1.22, 0.85), uGround.w * much);
      if (tree > 0.62 && hash3(dot3 + 7.0) < uLeaves.w * 0.75 * much) diffuseColor.rgb = mix(vec3(0.8, 0.42, 0.5), vec3(0.88, 0.7, 0.72), h) * vBright;
    } else {
      // bare: a few twigs
      vec2 q = floor(fract(vMapUv * uTiles) * uCell.x - uCell.y);
      bool twig = abs(q.x - q.y) < 0.5 || (abs(q.x + q.y - 15.0) < 0.5 && q.y > 5.0) || (q.x == 4.0 && q.y > 4.0 && q.y < 12.0) || (q.y == 11.0 && q.x > 10.0);
      if (!twig || hash3(floor(vRest + 0.01) + 31.0) < 0.5) discard;      // (and on half of it nothing at all)
      diffuseColor = vec4(mix(vec3(0.075, 0.05, 0.035), vec3(0.13, 0.09, 0.06), h) * vBright, 1.0);
      if (vLook2.z > 0.75 && h < snow * 0.7) diffuseColor.rgb = vec3(0.72, 0.78, 0.86) * vBright;
    }
  } else if (kind == 2.0 || kind == 5.0) {
    vec3 c = diffuseColor.rgb;
    if (c.g > c.r * 1.02 && c.g > c.b * 1.15) {      // what's green of it
      float patch_ = vHills.z;
      diffuseColor.rgb = mix(c, vec3(0.95, 0.74, 0.36) * c.g * 0.95, clamp(uGround.y * 1.4 - patch_ * 0.4, 0.0, 1.0) * 0.78 * much);
      diffuseColor.rgb *= mix(vec3(1.0), vec3(1.05, 1.13, 0.8), uGround.w * much);
    }
  }
  if (vLook2.w > 0.0 && uLeaves.z > 0.0) {        // fallen leaves
    float k = hash3(floor(dot3 / vec3(2.0, 1.0, 2.0)) + 5.0);
    if (k < uLeaves.z * vLook2.w * 0.62 * much) diffuseColor.rgb = fallColour(hash3(floor(dot3 / vec3(2.0, 1.0, 2.0)) + 19.0)) * vBright * (0.75 + 0.35 * h);
  }
  if (snow > 0.0 && vLook2.z > 0.0 && kind != 1.0) {
    float deep = hills(vRest.xz * 0.45) * 0.55 + hills(vRest.xz * 1.7) * 0.25 + h * 0.2;
    bool white = vLook2.z > 0.75 ? deep < snow * 1.1 : fract(vRest.y - 0.002) * 16.0 > 16.0 - (snow * 1.25 - 0.25) * (2.0 + 2.6 * hash3(vec3(dot3.xz, 3.0)));
    if (white) diffuseColor = vec4(vec3(0.78, 0.84, 0.92) * vBright * (0.95 + 0.09 * h), 1.0);
  }
}
`;

// ----- lakes and rivers -----
// the second number of look is how close the shore is here (1: right there, 0: three blocks or more)
export const ICE_MOVE = `
vRest = (modelMatrix * vec4(position, 1.0)).xyz;
vLook2 = vec4(lookKind(), look.x * 255.0 / 15.0 - lookKind() * 16.0 / 15.0, look.y, look.w);
float still = abs(vLook2.x - 6.0) < 0.5 ? 1.0 - uSeasonOn * clamp(uGround.x * smoothstep(0.12, 0.9, vLook2.y) * look.y * 1.8, 0.0, 1.0) : 1.0;
`;

// thin ice along the edges: it grows out from the shore as it gets colder, with snow lying on the oldest of it
export const ICE_PAINT = `
if (uSeasonOn > 0.0 && abs(vLook2.x - 6.0) < 0.5 && uGround.x > 0.0) {
  vec3 dot3 = floor(vRest * 16.0 + 0.02);
  vec2 at = (dot3.xz + 0.5) / 16.0;
  float h = hash3(vec3(dot3.x, 1.0, dot3.z)), cold = uGround.x * smoothstep(0.12, 0.9, vLook2.y);
  float edge = vLook2.z + (hills(at * 0.7) - 0.5) * 0.55 + (hills(at * 2.3) - 0.5) * 0.22;
  float want = 1.12 - 0.72 * cold;
  bool broken = distance(at, uHole.xy) < uHole.z * (0.8 + 0.4 * hash3(vec3(floor(dot3.xz / 3.0), 7.0)));
  if (vLook2.z > 0.02 && edge > want && !broken) {
    float rim = edge - want;
    vec3 ice = mix(vec3(0.36, 0.55, 0.74), vec3(0.5, 0.68, 0.84), smoothstep(0.0, 0.3, rim)) * (0.96 + 0.08 * h);
    if (abs(hills(at * 1.1 + 40.0) - 0.5) < 0.018) ice *= 1.14;            // cracks
    if (rim > 0.34 + 0.3 * hills(at * 1.7 + 9.0)) ice = vec3(0.78, 0.84, 0.92) * (0.95 + 0.09 * h);
    diffuseColor = vec4(ice * vLook2.w, rim < 0.07 ? 0.8 : 0.95);
  }
}
`;
