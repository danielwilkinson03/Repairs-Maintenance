import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, beforeEach, test } from "node:test";
import { inflateSync } from "node:zlib";
import { CLAUDE, PHONE, signIn, start } from "./harness.mjs";

let server, phoneToken, token;
before(async () => {
  server = await start();
  phoneToken = (await signIn(server, PHONE)).token;
  token = (await signIn(server, CLAUDE)).token;
});
after(async () => { await server?.stop(); });

const records = { things: [], entries: [], settings: [], appointments: [], mileage: [] };
const sync = async (mine = {}, items = []) => {
  const body = JSON.stringify({ format: "repairs-maintenance", version: 1, records: { ...records, ...mine }, snapshot: { asOf: Date.now(), zone: "UTC", items } });
  const res = await fetch(`${server.base}/mcp/phone`, { method: "POST", headers: { Authorization: `Bearer ${phoneToken}` }, body });
  assert.equal(res.status, 200, await res.clone().text());
  return (await res.json()).records;
};
const call = async (name, args) => {
  const res = await fetch(`${server.base}/mcp`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: args } }) });
  const { result } = await res.json();
  return { failed: result.isError === true, image: result.content[1], ...JSON.parse(result.content[0].text) };
};
beforeEach(async () => {
  await fetch(`${server.base}/mcp/phone`, { method: "DELETE", headers: { Authorization: `Bearer ${phoneToken}` } });
  await sync();
});

const box = (over = {}) => ({ kind: "box", size: [10, 10, 10], color: "#3366CC", ...over });
const handle = (over = {}) => ({ id: "handle", name: "Handle", shapes: [box({ at: [0, 10, 0], size: [4, 6, 4] })], tasks: [{ id: "check_handle", name: "Check handle", action: "inspect" }], ...over });
const toy = (over = {}) => ({ name: "Sample toaster", category: "appliances", body: [box()], parts: [handle()], ...over });

/** The picture's pixels, which prove that something was drawn. */
function colors(image) {
  assert.equal(image.mimeType, "image/png");
  const file = Buffer.from(image.data, "base64");
  assert.equal(file.toString("latin1", 1, 4), "PNG");
  const at = file.indexOf("IDAT");
  const raw = inflateSync(file.subarray(at + 4, at + 4 + file.readUInt32BE(at - 4)));
  const width = file.readUInt32BE(16) * 3 + 1;
  const seen = new Set();
  for (let i = 0; i < raw.length; i += width) for (let j = i + 1; j < i + width; j += 3) seen.add(raw.readUIntBE(j, 3));
  return seen;
}

test("a model reaches the phone with its thing and the user's own interval", async () => {
  const made = await call("build_model", toy({ parts: [handle({ tasks: [
    { id: "a", name: "A", action: "replace", every: { count: 2, unit: "months" }, interval_from: "user" },
    { id: "b", name: "B", action: "clean", every: { count: 1, unit: "years" }, interval_from: { title: "Made-up manual", url: "https://example.com/manual" }, warn_days: 9 },
  ] })] }));
  assert.equal(made.saved, true);
  assert.ok(colors(made.image).size > 20);
  assert.deepEqual(made.size_cm, { width: 10, height: 18, depth: 10 });
  const news = await sync();
  const [model] = news.models;
  const [thing] = news.things;
  assert.deepEqual([model.id, thing.templateId, thing.name], [made.model_id, made.model_id, "Sample toaster"]);
  const [part] = JSON.parse(model.design).parts;
  assert.equal(part.tasks[0].suggested, undefined);
  assert.deepEqual(part.tasks[1].suggested, { every: { count: 1, unit: "years" }, source: { title: "Made-up manual", url: "https://example.com/manual", checked: new Date().toISOString().slice(0, 10) } });
  assert.equal(news.settings.length, 1);
  assert.deepEqual({ ...news.settings[0], updatedAt: 0 }, { thingId: thing.id, taskId: "a", custom: true, every: { count: 2, unit: "months" }, miles: null, warnDays: null, remind: true, updatedAt: 0, deleted: false });
});

test("the same request twice makes one model, and a deleted one can come back", async () => {
  const first = await call("build_model", toy());
  assert.match((await call("build_model", toy())).note, /already/);
  const { things, models } = await sync();
  assert.deepEqual([things.length, models.length], [1, 1]);
  await sync({ things: [{ ...things[0], deleted: true, updatedAt: things[0].updatedAt + 1 }], models: [{ ...models[0], deleted: true, updatedAt: models[0].updatedAt + 1 }] });
  assert.deepEqual((await call("view_model", {})).models, []);
  assert.equal((await call("view_model", { model_id: first.model_id })).failed, true);
  await call("build_model", toy());
  assert.equal((await call("view_model", {})).models.length, 1);
});

test("a change keeps what it doesn't mention, and what has a record can't be lost", async () => {
  const { model_id } = await call("build_model", toy());
  const { things, models } = await sync();
  const work = { id: "e1", thingId: things[0].id, taskId: "check_handle", action: "inspect", date: "2026-05-05", miles: null, note: "", updatedAt: 1000, deleted: false };
  await sync({ things, models, entries: [work] });

  await call("change_model", { model_id, parts: [{ id: "handle", shapes: [box({ at: [0, 10, 0], size: [4, 6, 4], color: "#ff0000" })] }, handle({ id: "knob", name: "Knob", shapes: [box({ at: [0, 0, 8], size: [2, 2, 6] })], tasks: [{ id: "check_knob", name: "Check knob", action: "inspect" }] })] });
  const { design } = await call("view_model", { model_id, part_id: "knob" });
  assert.deepEqual(design.parts.map((p) => [p.id, p.name, p.shapes[0].color, p.tasks[0].id]), [["handle", "Handle", "#ff0000", "check_handle"], ["knob", "Knob", "#3366cc", "check_knob"]]);
  assert.equal((await sync({ things, models, entries: [work] })).models.length, 1);

  assert.match((await call("change_model", { model_id, remove: ["handle"] })).error, /check_handle/);
  assert.equal((await call("change_model", { model_id, remove: ["knob"] })).saved, true);
  assert.equal((await call("view_model", { model_id })).design.parts.length, 1);
});

test("intervals: a resent model, a later choice and a later source each take effect", async () => {
  const months = (count, interval_from = "user") => [{ id: "a", name: "A", action: "replace", every: { count, unit: "months" }, interval_from }];
  const { model_id } = await call("build_model", toy({ parts: [handle({ tasks: months(12) })] }));
  const { things, models, settings } = await sync();
  const phone = { things, models, settings, entries: [{ id: "e1", thingId: things[0].id, taskId: "a", action: "replace", date: "2026-05-05", miles: null, note: "", updatedAt: 1000, deleted: false }] };
  const item = { thingId: things[0].id, taskId: "a", part: "Handle", task: "A", action: "replace", schedule: "Every 12 months", status: "Good", dueDate: "2099-01-01", dueMiles: null, estimatedDate: null, warnDays: 9 };
  await sync(phone, [item]);
  assert.match((await call("build_model", toy({ parts: [handle({ tasks: months(3) })] }))).note, /already/);
  const [now] = (await call("list_upkeep_items", {})).items;
  assert.deepEqual([now.due, now.status.startsWith("Updated")], [null, true]);
  assert.deepEqual((await sync(phone, [item])).settings.map((s) => [s.custom, s.every.count]), [[true, 3]]);

  const manual = { title: "Made-up manual", url: "https://example.com/manual" };
  await call("change_model", { model_id, parts: [{ id: "handle", tasks: months(1, manual) }] });
  const after = await sync(phone, [item]);
  assert.deepEqual(after.settings.map((s) => [s.custom, s.every]), [[false, null]]);
  // The user then sets their own in the app, and an unrelated change must leave it alone.
  const own = { ...after.settings[0], custom: true, every: { count: 5, unit: "months" }, updatedAt: after.settings[0].updatedAt + 1 };
  await sync({ ...phone, models: after.models, settings: [own] }, [item]);
  await call("change_model", { model_id, parts: [{ id: "handle", name: "Grip", tasks: months(1, manual) }] });
  assert.deepEqual((await sync({ ...phone, settings: [own] }, [item])).settings, []);
});

test("changes sent at the same moment are all kept", async () => {
  const { model_id } = await call("build_model", toy());
  const knob = (id) => handle({ id, name: id, shapes: [box({ at: [0, 0, 8], size: [2, 2, 6] })], tasks: [{ id: `check_${id}`, name: id, action: "inspect" }] });
  await Promise.all([call("change_model", { model_id, body: [box({ color: "#ff0000" })] }), call("change_model", { model_id, parts: [knob("one")] }), call("change_model", { model_id, parts: [knob("two")] })]);
  const { design } = await call("view_model", { model_id });
  assert.deepEqual([design.body[0].color, design.parts.map((p) => p.id).sort()], ["#ff0000", ["handle", "one", "two"]]);
});

test("resending the first version shows the model as it is now, and a dropped task can't be logged", async () => {
  const two = toy({ parts: [handle(), handle({ id: "knob", name: "Knob", shapes: [box({ at: [0, 0, 8] })], tasks: [{ id: "check_knob", name: "K", action: "inspect" }] })] });
  const { model_id, size_cm } = await call("build_model", two);
  const { things, models } = await sync();
  const item = (taskId) => ({ thingId: things[0].id, taskId, part: "", task: taskId, action: "inspect", schedule: "", status: "No record", dueDate: null, dueMiles: null, estimatedDate: null, warnDays: 9 });
  await sync({ things, models }, [item("check_handle"), item("check_knob")]);
  await call("change_model", { model_id, remove: ["knob"] });
  const again = await call("build_model", two);
  assert.match(again.note, /changed since/);
  assert.notDeepEqual(again.size_cm, size_cm);
  assert.deepEqual((await call("list_upkeep_items", {})).items.map((i) => i.task), ["check_handle"]);
});

test("a part that is covered up is reported, unless a cover opens", async () => {
  const inside = handle({ shapes: [box({ size: [2, 2, 2] })] });
  assert.match((await call("build_model", toy({ parts: [inside] }))).warning, /handle/);
  const lid = { id: "lid", name: "Lid", shapes: [box()] };
  const fine = await call("build_model", toy({ body: [], parts: [{ ...inside, hidden_by: ["lid"] }], covers: [lid] }));
  assert.equal(fine.warning, undefined);
});

test("the example designs pass the same checks Claude's do", async () => {
  for (const name of ["every_kind", "portable_generator"]) {
    const { body, parts, covers, ...rest } = JSON.parse(readFileSync(new URL(`../../samples/designs/${name}.json`, import.meta.url), "utf8"));
    const asked = parts.map(({ hiddenBy, tasks, ...p }) => ({
      ...p, ...(hiddenBy && { hidden_by: hiddenBy }),
      tasks: tasks.map(({ suggested, warnDays, ...t }) => ({ ...t, ...(warnDays && { warn_days: warnDays }), ...(suggested && { every: suggested.every, miles: suggested.miles, interval_from: { title: suggested.source.title, url: suggested.source.url } }) })),
    }));
    const made = await call("build_model", { ...rest, body, parts: asked, covers });
    assert.deepEqual([made.saved, made.warning], [true, undefined], made.error);
  }
});

test("what can't be built is refused with the reason, and nothing is saved", async () => {
  const task = (over) => toy({ parts: [handle({ tasks: [{ id: "a", name: "A", action: "replace", ...over }] })] });
  const shape = (over) => toy({ body: [box(over)] });
  const bad = [
    [toy({ category: "people" }), /category/], [toy({ parts: [] }), /parts/], [toy({ parts: [handle(), handle()] }), /twice/], [toy({ covers: [{ id: "handle", name: "Lid", shapes: [box()] }] }), /twice/],
    [shape({ kind: "cube" }), /body\[0\]\.kind/], [shape({ radius: 3 }), /no field "radius"/], [shape({ size: [1, 2] }), /size/], [shape({ size: [1, 2, 1e9] }), /3000/],
    [shape({ color: "red" }), /color/], [shape({ copies: { count: 1e6 } }), /count/],
    [toy({ body: [{ kind: "lathe", points: [[-1, 0], [2, 2]], color: "#000000" }] }), /negative/],
    [toy({ parts: [handle({ shapes: [box({ alpha: 0.5 })] })] }), /solid/], [toy({ parts: [handle({ hidden_by: ["lid"] })] }), /isn't a cover/],
    [task({ every: { count: 6, unit: "months" } }), /interval_from/], [task({ interval_from: "user" }), /no every/],
    [task({ every: { count: 6, unit: "months" }, interval_from: { title: "x", url: "http://example.com/a" } }), /https/],
    [task({ miles: 5000, interval_from: "user" }), /vehicles/],
    [toy({ body: Array(151).fill(box()) }), /150/], [toy({ body: Array(60).fill({ kind: "ball", size: [5, 5, 5], color: "#000000", copies: { count: 60, move: [1, 0, 0] } }) }), /triangles/],
  ];
  for (const [args, why] of bad) {
    const answer = await call("build_model", args);
    assert.equal(answer.failed, true, JSON.stringify(args).slice(0, 200));
    assert.match(answer.error, why);
  }
  assert.equal((await call("change_model", { model_id: "nope", remove: ["a"] })).failed, true);
  assert.equal((await sync()).models.length, 0);
});

test("the phone can't send a model row it could not have written", async () => {
  const body = JSON.stringify({ format: "repairs-maintenance", version: 1, records: { ...records, models: [{ id: "own_1", updatedAt: 1, design: "x".repeat(100_001) }] }, snapshot: { asOf: 1, zone: "UTC", items: [] } });
  const res = await fetch(`${server.base}/mcp/phone`, { method: "POST", headers: { Authorization: `Bearer ${phoneToken}` }, body });
  assert.equal(res.status, 400);
});
