import { DurableObject } from "cloudflare:workers";
import { type Design, filled } from "./design";
import type { Env } from "./env";
import { bounds, cross, dot, length, minus, type Piece, pieces, plus, times, TooBig, type Tri, unit, type V } from "./mesh";

// Draws a design so Claude can see what it made. This is a plain picture, simpler than the phone's.

const PANEL = 360;
const FINE = 2; // Drawn this many times larger, then shrunk, for smooth edges.
const FOV = (28 * Math.PI) / 180; // As in Orbit in core/.
const MAX_TRIANGLES = 120_000;
const PAPER: V = [0.82, 0.84, 0.86];
const SUN = unit([0.5, 1, 0.45]);

export interface Drawing { png: string; panels: string[]; size: number[]; unseen: string[] }
/** Why a design can't be drawn, in words for Claude. */
export interface Problem { problem: string }

interface Face { tri: Tri; normal: V; color: V; metal: number; rough: number; alpha: number; part: number }

const linear = (hex: string): V => [1, 3, 5].map((i) => { const v = parseInt(hex.slice(i, i + 2), 16) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }) as V;
const shown = (v: number) => { const c = Math.min(1, Math.max(0, v)); return Math.round(255 * (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055)); };

function faces(all: Piece[], covers: boolean): Face[] {
  return all.flatMap((piece) => (piece.kind === "cover" && !covers ? [] : piece.solids.flatMap(({ tris, shape }) => {
    const paint = { color: linear(shape.color), metal: shape.metal, rough: shape.rough, alpha: shape.alpha };
    const part = piece.kind === "part" ? all.indexOf(piece) : -1;
    return tris.map((tri): Face => ({ tri, normal: unit(cross(minus(tri[1], tri[0]), minus(tri[2], tri[0]))), ...paint, part }));
  })));
}

function shade(f: Face, normal: V, toEye: V): V {
  const n = dot(normal, toEye) < 0 ? times(normal, -1) : normal;
  const sky = 0.45 + 0.25 * n[1];
  const sun = Math.max(0, dot(n, SUN));
  const shine = Math.max(0, dot(n, unit(plus(SUN, toEye)))) ** (4 + 90 * (1 - f.rough) ** 2) * (1 - f.rough) * 0.7;
  const edge = (1 - Math.max(0, dot(n, toEye))) ** 4 * (1 - f.rough) * 0.35;
  // Bare metal mostly mirrors its surroundings: light above, darker below.
  const mirror = f.metal * (0.35 + 0.35 * n[1]);
  return f.color.map((c) => c * (sky * (1 - 0.5 * f.metal) + 0.6 * sun * (1 - 0.6 * f.metal) + mirror) + (shine + edge) * (f.metal ? c : 1)) as V;
}

/** One view, as linear colors, and which parts are in sight. */
function render(list: Face[], low: V, high: V, yaw: number, pitch: number, size: number): { image: Float32Array; seen: Set<number> } {
  const [y, p] = [(yaw * Math.PI) / 180, (pitch * Math.PI) / 180];
  const out: V = [Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p)];
  const right: V = [Math.cos(y), 0, -Math.sin(y)];
  const up = cross(out, right);
  const mid = times(plus(low, high), 0.5);
  const slope = Math.tan(FOV / 2);
  let far = 0;
  for (let i = 0; i < 8; i++) {
    const v: V = [0, 1, 2].map((k) => ((i >> k) & 1 ? high : low)[k] - mid[k]) as V;
    far = Math.max(far, dot(v, out) + Math.max(Math.abs(dot(v, right)), Math.abs(dot(v, up))) / slope);
  }
  far *= 1.06;
  const eye = plus(mid, times(out, far));
  const image = new Float32Array(size * size * 3);
  for (let i = 0; i < image.length; i++) image[i] = PAPER[i % 3];
  const depth = new Float32Array(size * size).fill(Infinity);
  const owner = new Int32Array(size * size).fill(-1);

  const draw = (f: Face) => {
    const at = f.tri.map((v) => {
      const d = minus(v, eye);
      const z = -dot(d, out);
      return [(dot(d, right) / z / slope + 1) * size * 0.5, (1 - dot(d, up) / z / slope) * size * 0.5, z];
    });
    const near = far * 0.02;
    if (at.some((q) => q[2] < near)) return;
    const [a, b, c] = at;
    const area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    if (Math.abs(area) < 1e-9) return;
    const x0 = Math.max(0, Math.floor(Math.min(a[0], b[0], c[0])));
    const x1 = Math.min(size - 1, Math.ceil(Math.max(a[0], b[0], c[0])));
    const y0 = Math.max(0, Math.floor(Math.min(a[1], b[1], c[1])));
    const y1 = Math.min(size - 1, Math.ceil(Math.max(a[1], b[1], c[1])));
    const color = shade(f, f.normal, unit(minus(eye, times(plus(plus(f.tri[0], f.tri[1]), f.tri[2]), 1 / 3))));
    for (let py = y0; py <= y1; py++) for (let px = x0; px <= x1; px++) {
      const [x, yy] = [px + 0.5, py + 0.5];
      const u = ((b[0] - x) * (c[1] - yy) - (b[1] - yy) * (c[0] - x)) / area;
      const v = ((c[0] - x) * (a[1] - yy) - (c[1] - yy) * (a[0] - x)) / area;
      const w = 1 - u - v;
      if (u < 0 || v < 0 || w < 0) continue;
      const z = 1 / (u / a[2] + v / b[2] + w / c[2]);
      const i = py * size + px;
      if (z >= depth[i]) continue;
      if (f.alpha === 1) { depth[i] = z; owner[i] = f.part; }
      for (let k = 0; k < 3; k++) image[i * 3 + k] = color[k] * f.alpha + image[i * 3 + k] * (1 - f.alpha);
    }
  };
  for (const f of list) if (f.alpha === 1) draw(f);
  const away = (f: Face) => length(minus(f.tri[0], eye));
  for (const f of list.filter((f) => f.alpha < 1).sort((a, b) => away(b) - away(a))) draw(f);
  return { image, seen: new Set(owner) };
}

async function png(width: number, height: number, rgb: Uint8Array): Promise<string> {
  const rows = new Uint8Array(height * (width * 3 + 1));
  for (let y = 0; y < height; y++) rows.set(rgb.subarray(y * width * 3, (y + 1) * width * 3), y * (width * 3 + 1) + 1);
  const packed = new Uint8Array(await new Response(new Blob([rows]).stream().pipeThrough(new CompressionStream("deflate"))).arrayBuffer());
  const table = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
  const chunk = (name: string, data: Uint8Array) => {
    const out = new Uint8Array(data.length + 12);
    const view = new DataView(out.buffer);
    view.setUint32(0, data.length);
    out.set(new TextEncoder().encode(name), 4);
    out.set(data, 8);
    let crc = 0xffffffff;
    for (const byte of out.subarray(4, data.length + 8)) crc = table[(crc ^ byte) & 255] ^ (crc >>> 8);
    view.setUint32(data.length + 8, (crc ^ 0xffffffff) >>> 0);
    return out;
  };
  const head = new Uint8Array(13);
  new DataView(head.buffer).setUint32(0, width);
  new DataView(head.buffer).setUint32(4, height);
  head.set([8, 2, 0, 0, 0], 8);
  const file = [new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", head), chunk("IDAT", packed), chunk("IEND", new Uint8Array())];
  let text = "";
  for (const bytes of file) for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192));
  return btoa(text);
}

export async function drawDesign(design: Design, close?: string): Promise<Drawing | Problem> {
  let all: Piece[];
  try {
    all = pieces(filled(design), MAX_TRIANGLES);
  } catch (error) {
    if (!(error instanceof TooBig)) throw error;
    return { problem: `The model has more than ${MAX_TRIANGLES} triangles. Use fewer copies, and fewer smooth or rounded shapes.` };
  }
  const empty = all.find((p) => p.kind !== "body" && p.solids.length === 0);
  if (empty) return { problem: `${empty.kind} ${empty.id} has no volume. Check its sizes and points.` };
  const { low, high } = bounds(all);
  const focus = close ? all.filter((p) => p.kind === "part" && p.id === close) : [];
  let frame = { low, high };
  if (focus.length) {
    const near = bounds(focus);
    const room = Math.max(...minus(near.high, near.low)) * 0.5;
    frame = { low: minus(near.low, [room, room, room]), high: plus(near.high, [room, room, room]) };
  }
  const hidden = close ? design.parts.some((p) => p.id === close && p.hiddenBy?.length) : false;
  const closed = faces(all, !hidden);
  const opened = design.covers.length > 0 ? faces(all, false) : closed;
  const views: [string, number, number, Face[]][] = [
    [`front right${hidden ? ", covers off" : ""}`, 35, 18, closed], [`front${hidden ? ", covers off" : ""}`, 0, 5, closed],
    [`back left${hidden ? ", covers off" : ""}`, 215, 18, closed],
    design.covers.length > 0 ? ["front right from above, covers off", 35, 40, opened] : ["front right from above", 35, 60, closed],
  ];
  const fine = PANEL * FINE;
  const sheet = new Uint8Array(PANEL * PANEL * 4 * 3);
  const inSight = new Set<number>();
  views.forEach(([, yaw, pitch, list], n) => {
    const { image, seen } = render(list, frame.low, frame.high, yaw, pitch, fine);
    for (const s of seen) inSight.add(s);
    for (let y = 0; y < PANEL; y++) for (let x = 0; x < PANEL; x++) for (let k = 0; k < 3; k++) {
      let sum = 0;
      for (let j = 0; j < FINE; j++) for (let i = 0; i < FINE; i++) sum += Math.min(1, image[((y * FINE + j) * fine + x * FINE + i) * 3 + k]);
      sheet[((y + (n >> 1) * PANEL) * PANEL * 2 + x + (n & 1) * PANEL) * 3 + k] = shown(sum / FINE / FINE);
    }
  });
  let unseen: string[] = [];
  if (!close) {
    // A part nobody can see can't be tapped, so look from more sides before saying so. The app can't look from lower than this (Orbit.MIN_PITCH).
    const missing = () => all.flatMap((p, i) => (p.kind === "part" && !inSight.has(i) ? [[p, i] as const] : []));
    for (const [yaw, pitch] of [[125, 18], [305, 18], [90, 0], [270, 0], [0, 85], [180, 5], [0, -10], [180, -10]]) {
      if (missing().length === 0) break;
      for (const list of design.covers.length > 0 ? [closed, opened] : [closed]) for (const s of render(list, low, high, yaw, pitch, PANEL).seen) inSight.add(s);
    }
    unseen = missing().map(([p]) => p.id);
  }
  return { png: await png(PANEL * 2, PANEL * 2, sheet), panels: views.map(([name]) => name), size: minus(high, low).map((v) => Math.round(v * 10) / 10), unseen };
}

/** Drawing takes longer than the 10 ms a free Worker gets. This kind of object gets 30 seconds. It stores nothing. */
export class Painter extends DurableObject<Env> {
  draw(design: Design, close?: string): Promise<Drawing | Problem> {
    return drawDesign(design, close);
  }
}
