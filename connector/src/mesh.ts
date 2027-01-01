import type { Design, Shape } from "./design";

// Turns a design into triangles, for the picture Claude checks its work with. The phone does the same sums in
// core/.../DesignMesh.kt. Change both together; samples/designs/ holds a design that both are tested against.

const QUARTER = 12; // steps in a quarter turn
const BEVEL = 4;
const CURVE = 8; // steps between two points of a smoothed line

export type V = [number, number, number];
export type Tri = [V, V, V];
export interface Solid { tris: Tri[]; shape: Shape }
export interface Piece { kind: "body" | "part" | "cover"; id: string; solids: Solid[] }

export const plus = (a: V, b: V): V => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const minus = (a: V, b: V): V => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const times = (a: V, k: number): V => [a[0] * k, a[1] * k, a[2] * k];
export const dot = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a: V, b: V): V => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const length = (a: V) => Math.sqrt(dot(a, a));
export const unit = (a: V): V => { const l = length(a); return l < 1e-12 ? [0, 1, 0] : times(a, 1 / l); };
const range = (n: number) => Array.from({ length: n }, (_, i) => i);
const clamp = (v: number, low: number, high: number) => Math.min(high, Math.max(low, v));

/** Turned about X, then Y, then Z, in degrees. */
function turned([x, y, z]: V, d: readonly number[]): V {
  const [a, b, c] = d.map((v) => (v * Math.PI) / 180);
  const [py, pz] = [y * Math.cos(a) - z * Math.sin(a), y * Math.sin(a) + z * Math.cos(a)];
  const [qx, qz] = [x * Math.cos(b) + pz * Math.sin(b), -x * Math.sin(b) + pz * Math.cos(b)];
  return [qx * Math.cos(c) - py * Math.sin(c), qx * Math.sin(c) + py * Math.cos(c), qz];
}

/** Bottom-to-top loops of equally many points, joined into a skin and closed at the ends. */
function skin(rings: V[][], { loop = false, caps = true, flat = false } = {}): Tri[] {
  const out: Tri[] = [];
  const n = rings[0].length;
  const join = (a: V[], b: V[]) => {
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      out.push([a[i], a[j], b[j]], [a[i], b[j], b[i]]);
    }
  };
  for (let k = 0; k < rings.length - 1; k++) join(rings[k], rings[k + 1]);
  const last = rings[rings.length - 1];
  if (loop) join(last, rings[0]);
  else if (caps) {
    const cap = (ring: V[], up: boolean) => {
      const mid = times(ring.reduce(plus), 1 / n);
      const corners: Tri[] = flat ? ears(ring) : ring.map((p, i) => [mid, p, ring[(i + 1) % n]]);
      for (const [a, b, c] of corners) out.push(up ? [a, b, c] : [a, c, b]);
    };
    cap(rings[0], false);
    cap(last, true);
  }
  return out;
}

const area = (p: V[]) => p.reduce((sum, a, i) => { const b = p[(i + 1) % p.length]; return sum + a[0] * b[1] - b[0] * a[1]; }, 0) / 2;

/** Cuts a flat outline, which may bend inward, into triangles that run the same way round as the outline. */
function ears(p: V[]): Tri[] {
  const out: Tri[] = [];
  const way = area(p) >= 0 ? 1 : -1;
  const side = (a: V, b: V, c: V) => way * ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
  const left = [...p];
  while (left.length > 3) {
    const n = left.length;
    const around = (k: number): Tri => [left[(k + n - 1) % n], left[k], left[(k + 1) % n]];
    const ear = Math.max(0, left.findIndex((_, k) => {
      const [a, b, c] = around(k);
      return side(a, b, c) > 1e-12 && !left.some((q) => q !== a && q !== b && q !== c && side(a, b, q) >= 0 && side(b, c, q) >= 0 && side(c, a, q) >= 0);
    }));
    out.push(around(ear));
    left.splice(ear, 1);
  }
  out.push([left[0], left[1], left[2]]);
  return out;
}

/** A rounded rectangle lying flat, rx and rz being the corner's reach along each side. */
function loopAt(y: number, w: number, d: number, rx: number, rz: number, x: number, z: number, steps: number): V[] {
  const out: V[] = [];
  for (let q = 0; q < 4; q++) for (let i = 0; i <= steps; i++) {
    const a = ((q + i / steps) * Math.PI) / 2;
    const sx = q === 0 || q === 3 ? 1 : -1;
    const sz = q < 2 ? 1 : -1;
    out.push([x + sx * (w / 2 - rx) + rx * Math.cos(a), y, z + sz * (d / 2 - rz) + rz * Math.sin(a)]);
  }
  return out;
}

const circle = (r: number, y: number): V[] =>
  range(QUARTER * 4).map((it) => { const a = (it * Math.PI) / 2 / QUARTER; return [r * Math.cos(a), y, r * Math.sin(a)]; });

/** A curve through every point. */
function curve(p: V[], closed: boolean): V[] {
  const n = p.length;
  const at = (i: number) => (closed ? p[(i + n) % n] : p[clamp(i, 0, n - 1)]);
  const out: V[] = [];
  for (let i = 0; i < (closed ? n : n - 1); i++) for (let s = 0; s < CURVE; s++) {
    const t = s / CURVE;
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    out.push([0, 1, 2].map((k) =>
      0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t * t * t)) as V);
  }
  if (!closed) out.push(p[n - 1]);
  return out;
}

function tube(s: Shape): Tri[] {
  const given = s.points as V[];
  const path = s.smooth ? curve(given, s.closed) : given;
  const n = path.length;
  const step = (v: V): V => (length(v) < 1e-9 ? v : unit(v));
  const way = (i: number): V => {
    const a = s.closed ? path[(i + n - 1) % n] : path[Math.max(0, i - 1)];
    const b = s.closed ? path[(i + 1) % n] : path[Math.min(n - 1, i + 1)];
    return unit(plus(step(minus(path[i], a)), step(minus(b, path[i]))));
  };
  const first = way(0);
  let side = unit(cross(first, Math.abs(first[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0]));
  const carry = (t: V) => { side = unit(minus(side, times(t, dot(side, t)))); };
  // Carried once round a loop, the direction can come back turned. That is spread over the whole way round.
  let twist = 0;
  if (s.closed) {
    carry(first);
    const begin = side;
    for (let i = 1; i <= n; i++) carry(way(i % n));
    twist = Math.atan2(dot(side, cross(first, begin)), dot(side, begin)) / n;
    side = begin;
  }
  const rings = path.map((p, i) => {
    const t = way(i);
    carry(t);
    const up = cross(t, side);
    const r = s.r2 === undefined ? s.r : s.r + ((s.r2 - s.r) * i) / (n - 1);
    return range(QUARTER * 2).map((k) => {
      const a = (k * Math.PI) / QUARTER - twist * i;
      return plus(plus(p, times(side, r * Math.cos(a))), times(up, r * Math.sin(a)));
    });
  });
  return skin(rings, { loop: s.closed, caps: !s.open });
}

function plate(s: Shape): Tri[] {
  const flat = s.points.map(([x, y]): V => [x, y, 0]);
  const line = s.smooth ? curve(flat, true) : flat;
  const n = line.length;
  const way = area(line) >= 0 ? 1 : -1;
  /** The outline pulled in by d. */
  const inset = (d: number, z: number) => line.map((p, i): V => {
    const a = unit(minus(p, line[(i + n - 1) % n]));
    const b = unit(minus(line[(i + 1) % n], p));
    const k = (way * d) / Math.max(0.5, 1 + dot(a, b));
    return [p[0] + (-a[1] - b[1]) * k, p[1] + (a[0] + b[0]) * k, z];
  });
  const half = s.depth / 2;
  // A narrow outline has no room for a wide bevel: its edges would cross and run backward.
  const fits = (d: number) => inset(d, 0).every((p, i, all) => { const j = (i + 1) % n; return dot(minus(line[j], line[i]), minus(all[j], p)) >= 0; });
  let r = Math.min(s.round, half);
  for (let k = 1; k <= 8; k++) if (r > 0 && !fits(r)) r = k < 8 ? r / 2 : 0;
  const bevel = range(BEVEL + 1).map((i) => (i * Math.PI) / 2 / BEVEL);
  const rings = r <= 0 ? [inset(0, -half), inset(0, half)] : [
    ...bevel.map((a) => inset(r * (1 - Math.sin(a)), -half + r * (1 - Math.cos(a)))),
    ...bevel.map((a) => inset(r * (1 - Math.cos(a)), half - r * (1 - Math.sin(a)))),
  ];
  return skin(rings, { flat: true });
}

function solid(s: Shape): Tri[] {
  const round = s.round;
  switch (s.kind) {
    case "box": {
      const [w, h, d] = s.size;
      const r = Math.min(round, Math.min(w, h, d) / 2);
      const levels = r <= 0 ? [-90, 90] : [...range(BEVEL + 1).map((i) => -90 + (i * 90) / BEVEL), ...range(BEVEL + 1).map((i) => (i * 90) / BEVEL)];
      return skin(levels.map((deg, i) => {
        const a = (deg * Math.PI) / 180;
        const reach = r * Math.cos(a);
        const y = (i < levels.length / 2 ? -1 : 1) * (h / 2 - r) + r * Math.sin(a);
        return loopAt(y, w - 2 * (r - reach), d - 2 * (r - reach), reach, reach, 0, 0, r <= 0 ? 1 : BEVEL);
      }));
    }
    case "cylinder": {
      const top = s.r2 ?? s.r;
      const r = Math.min(round, s.h / 2, Math.max(s.r, top));
      const edge = (radius: number, end: number) => {
        const b = Math.min(r, radius);
        if (b <= 0) return [circle(radius, (end * s.h) / 2)];
        return range(BEVEL + 1).map((i) => {
          const a = ((end < 0 ? i : BEVEL - i) * Math.PI) / 2 / BEVEL;
          return circle(radius - b * (1 - Math.sin(a)), end * (s.h / 2 - b * (1 - Math.cos(a))));
        });
      };
      return skin([...edge(s.r, -1), ...edge(top, 1)], { caps: !s.open });
    }
    case "ball": {
      const [w, h, d] = s.size;
      return skin(range(QUARTER * 2 + 1).map((i) => {
        const a = ((i / QUARTER - 1) * Math.PI) / 2;
        return circle(1, 0).map(([x, , z]): V => [(x * Math.cos(a) * w) / 2, (Math.sin(a) * h) / 2, (z * Math.cos(a) * d) / 2]);
      }));
    }
    case "ring":
      return skin(range(QUARTER * 2).map((i) => { const a = (i * Math.PI) / QUARTER; return circle(s.r + s.thick * Math.cos(a), s.thick * Math.sin(a)); }), { loop: true });
    case "lathe": {
      const flat = s.points.map(([x, y]): V => [x, y, 0]);
      const line = s.smooth ? curve(flat, s.closed) : flat;
      return skin(line.map(([x, y]) => circle(Math.max(0, x), y)), { loop: s.closed, caps: !s.open });
    }
    case "loft": {
      const rings = s.sections.map((c) => loopAt(c.y, c.size[0], c.size[1], (c.round * c.size[0]) / 2, (c.round * c.size[1]) / 2, c.x, c.z, QUARTER));
      if (!s.smooth) return skin(rings, { caps: !s.open });
      const lines = rings[0].map((_, i) => curve(rings.map((ring) => ring[i]), false));
      return skin(lines[0].map((_, k) => lines.map((line) => line[k])), { caps: !s.open });
    }
    case "plate": return plate(s);
    case "tube": return tube(s);
  }
}

/** Counts triangles before they are copied, so that a huge model is stopped before it fills the memory. */
export class TooBig extends Error {}
type Room = { left: number };

function place(shape: Shape, room: Room): Solid[] {
  const one = solid(shape);
  const { at, copies, mirror } = shape;
  room.left -= one.length * (copies?.count ?? 1) * (mirror ? 2 : 1);
  if (room.left < 0) throw new TooBig();
  const around = (copies?.around ?? [0, 0, 0]) as V;
  const moves = range(copies?.count ?? 1).map((k) => (p: V): V => {
    const put = plus(turned(p, shape.turn), at as V);
    if (!copies) return put;
    return plus(plus(turned(minus(put, around), copies.turn.map((d) => d * k)), around), times(copies.move as V, k));
  });
  const flip = ([x, y, z]: V): V => [mirror === "x" ? -x : x, mirror === "y" ? -y : y, mirror === "z" ? -z : z];
  const all = mirror ? [...moves, ...moves.map((m) => (p: V) => flip(m(p)))] : moves;
  return all.map((move) => {
    const tris = one.map((t) => t.map(move) as Tri).filter(([a, b, c]) => length(cross(minus(b, a), minus(c, a))) > 1e-9);
    // Whichever way the corners ran, the outside ends up outside.
    const volume = tris.reduce((sum, [a, b, c]) => sum + dot(minus(a, tris[0][0]), cross(minus(b, tris[0][0]), minus(c, tris[0][0]))), 0);
    return { shape, tris: volume < 0 ? tris.map(([a, b, c]): Tri => [a, c, b]) : tris };
  }).filter((s) => s.tris.length > 0);
}

export function pieces(design: Design, limit = Infinity): Piece[] {
  const room = { left: limit };
  const all = (shapes: Shape[]) => shapes.flatMap((s) => place(s, room));
  return [
    { kind: "body" as const, id: "main", solids: all(design.body) },
    ...design.parts.map((p) => ({ kind: "part" as const, id: p.id, solids: all(p.shapes) })),
    ...design.covers.map((c) => ({ kind: "cover" as const, id: c.id, solids: all(c.shapes) })),
  ];
}

export function bounds(all: Piece[]): { low: V; high: V } {
  const low: V = [Infinity, Infinity, Infinity];
  const high: V = [-Infinity, -Infinity, -Infinity];
  for (const piece of all) for (const s of piece.solids) for (const t of s.tris) for (const p of t) for (let k = 0; k < 3; k++) {
    if (p[k] < low[k]) low[k] = p[k];
    if (p[k] > high[k]) high[k] = p[k];
  }
  return { low, high };
}
