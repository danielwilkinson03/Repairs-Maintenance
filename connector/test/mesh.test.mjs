import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { build } from "esbuild";

// The phone's own code is held to the same numbers by DesignTest.kt in core/.
const load = async (code) => {
  const { outputFiles } = await build({ stdin: { contents: code, resolveDir: new URL("../src", import.meta.url).pathname, loader: "ts" }, bundle: true, write: false, format: "esm" });
  return import(`data:text/javascript;base64,${Buffer.from(outputFiles[0].text).toString("base64")}`);
};
const { pieces, bounds, filled } = await load('export { pieces, bounds } from "./mesh"; export { filled } from "./design";');
const samples = new URL("../../samples/designs/", import.meta.url);
const read = (name) => JSON.parse(readFileSync(new URL(name, samples), "utf8"));
const round = (v) => v.map((n) => Math.round(n * 1000) / 1000 + 0);

for (const [name, expected] of Object.entries(read("measures.json"))) {
  test(`${name} is built with the same measurements as on the phone`, () => {
    const all = pieces(filled(read(`${name}.json`)));
    const { low, high } = bounds(all);
    const triangles = all.flatMap((p) => p.solids).reduce((n, s) => n + s.tris.length, 0);
    assert.deepEqual({ triangles, low: round(low), high: round(high) }, expected);
  });
}

test("every solid is closed, so its outside is never see-through", () => {
  const key = (p) => p.map((v) => Math.round(v * 1e4)).join();
  for (const name of ["every_kind", "portable_generator"]) {
    for (const piece of pieces(filled(read(`${name}.json`)))) for (const { tris, shape } of piece.solids) {
      if (shape.open) continue;
      const edges = new Map();
      for (const t of tris) for (let i = 0; i < 3; i++) {
        const [a, b] = [key(t[i]), key(t[(i + 1) % 3])];
        if (a !== b) edges.set(`${a}|${b}`, (edges.get(`${a}|${b}`) ?? 0) + 1);
      }
      const loose = [...edges].filter(([e, n]) => edges.get(e.split("|").reverse().join("|")) !== n);
      assert.deepEqual(loose, [], `${name} ${piece.id} ${shape.kind}`);
    }
  }
});
