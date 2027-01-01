import assert from "node:assert/strict";
import { after, before, beforeEach, test } from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { CLAUDE, PHONE, signIn, start } from "./harness.mjs";

let server, phoneToken, client;
before(async () => {
  server = await start();
  phoneToken = (await signIn(server, PHONE)).token;
  const { token } = await signIn(server, CLAUDE);
  client = new Client({ name: "test", version: "1" });
  await client.connect(new StreamableHTTPClientTransport(new URL(`${server.base}/mcp`), { requestInit: { headers: { Authorization: `Bearer ${token}` } } }));
});
after(async () => { await client?.close(); await server?.stop(); });

const day = (n) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10);
const phone = (body, method = "POST") =>
  fetch(`${server.base}/mcp/phone`, { method, headers: { Authorization: `Bearer ${phoneToken}` }, body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body) });

const item = (over = {}) => ({ thingId: "car", taskId: "tires", part: "Tires", task: "Replace tires", action: "replace", schedule: "Every 6 years", status: "Good", dueDate: day(10), dueMiles: null, estimatedDate: null, warnDays: 30, ...over });
const car = (over = {}) => ({ id: "car", templateId: "sedan", name: "Sample car", updatedAt: 1000, deleted: false, ...over });
const old = { id: "e1", thingId: "car", taskId: "tires", action: "replace", date: "2021-01-05", miles: 41000, note: "Sample shop", updatedAt: 1000, deleted: false };
const upload = (records = {}, items = [item()]) => ({
  format: "repairs-maintenance", version: 1,
  records: { things: [car()], entries: [old], settings: [], appointments: [], mileage: [], ...records },
  snapshot: { asOf: Date.now(), zone: "UTC", items },
});
const sync = async (body) => { const res = await phone(body); assert.equal(res.status, 200, await res.clone().text()); return (await res.json()).records; };
const call = async (name, args = {}) => {
  const result = await client.callTool({ name, arguments: args });
  return { failed: result.isError === true, ...JSON.parse(result.content[0].text) };
};

beforeEach(async () => { assert.equal((await phone(undefined, "DELETE")).status, 200); });

test("before the first sync, tools say so instead of showing nothing due", async () => {
  const answer = await call("list_upkeep_items");
  assert.equal(answer.failed, true);
  assert.match(answer.error, /synced/);
});

test("reading tools are marked read-only and no tool can delete", async () => {
  const { tools } = await client.listTools();
  assert.deepEqual(tools.filter((t) => t.annotations.readOnlyHint).map((t) => t.name), ["list_upkeep_items", "get_item_history", "view_model"]);
  assert.equal(tools.some((t) => /delete|erase|remove/.test(t.name)), false);
});

test("Claude sees what the phone synced, with today's status", async () => {
  await sync(upload({}, [
    item(), item({ taskId: "late", dueDate: day(-1) }), item({ taskId: "today", dueDate: day(0) }),
    item({ taskId: "far", dueDate: day(300) }), item({ taskId: "miles", dueDate: null, status: "Due now", dueMiles: 5 }),
    item({ taskId: "none", dueDate: null, status: "No record" }),
  ]));
  const { items } = await call("list_upkeep_items");
  assert.deepEqual(items.map((i) => i.status), ["Due soon", "Overdue", "Due today", "Good", "Due now", "No record"]);
  assert.deepEqual([items[0].belongs_to, items[0].last_done, items[0].due], ["Sample car", "2021-01-05", day(10)]);
  assert.equal((await call("list_upkeep_items", { due_soon_only: true })).items.length, 4);
  const { history } = await call("get_item_history", { item_id: "car/tires" });
  assert.deepEqual(history, [{ date: "2021-01-05", action: "replace", miles: 41000, note: "Sample shop" }]);
});

test("an appointment reaches the phone once, leaves last-done alone, and a new one replaces it", async () => {
  await sync(upload());
  await call("add_appointment", { item_id: "car/tires", date: day(5), time: "09:30", calendar_event_id: "ev1" });
  assert.match((await call("add_appointment", { item_id: "car/tires", date: day(5), time: "09:30" })).note, /already/);
  const { items } = await call("list_upkeep_items");
  assert.deepEqual([items[0].last_done, items[0].status, items[0].appointment], ["2021-01-05", "Due soon", { date: day(5), time: "09:30", passed: false }]);

  const first = await sync(upload());
  assert.equal(first.appointments.length, 1);
  assert.deepEqual({ ...first.appointments[0], id: 0, updatedAt: 0 }, { id: 0, thingId: "car", taskId: "tires", date: day(5), time: "09:30", status: "booked", outsideRef: "ev1", updatedAt: 0, deleted: false });
  assert.deepEqual([first.things, first.entries], [[], []]);
  assert.deepEqual((await sync(upload({ appointments: first.appointments }))).appointments, []);

  await call("add_appointment", { item_id: "car/tires", date: day(8) });
  const next = await sync(upload({ appointments: first.appointments }));
  assert.deepEqual(next.appointments.map((a) => a.status).sort(), ["booked", "cancelled"]);
  await call("cancel_appointment", { item_id: "car/tires" });
  assert.equal((await call("list_upkeep_items")).items[0].appointment, null);
});

test("finished work is logged once, closes the visit, and waits for the phone to work out the next date", async () => {
  await sync(upload());
  await call("add_appointment", { item_id: "car/tires", date: day(3) });
  await call("log_completed_work", { item_id: "car/tires", date: day(0), miles: 62000 });
  assert.match((await call("log_completed_work", { item_id: "car/tires", date: day(0) })).note, /already/);
  const [now] = (await call("list_upkeep_items")).items;
  assert.deepEqual([now.last_done, now.due, now.appointment, now.needs_attention], [day(0), null, null, false]);
  // The phone's next upload was worked out before it hears about the new tires, so its due date is still the old one.
  const news = await sync(upload({}, [item({ dueDate: day(-9) })]));
  assert.deepEqual([news.entries.length, news.entries[0].miles, news.appointments[0].status], [1, 62000, "done"]);
  assert.match((await call("list_upkeep_items")).items[0].status, /^Updated/);
  await sync(upload({ entries: [old, ...news.entries], appointments: news.appointments }, [item({ dueDate: day(2190) })]));
  assert.equal((await call("list_upkeep_items")).items[0].status, "Good");
});

test("a repair is logged without counting as a replacement", async () => {
  await sync(upload({}, [item({ dueDate: day(-1) })]));
  await call("log_completed_work", { item_id: "car/tires", date: day(0), action: "repair" });
  await call("log_completed_work", { item_id: "car/tires", date: "2019-05-01" }); // older than the last replacement
  const [tires] = (await call("list_upkeep_items", { due_soon_only: true })).items;
  assert.deepEqual([tires.last_done, tires.status], ["2021-01-05", "Overdue"]);
});

test("details given later are added to what was already recorded", async () => {
  await sync(upload());
  await call("log_completed_work", { item_id: "car/tires", date: day(0), note: "Sample shop" });
  await call("log_completed_work", { item_id: "car/tires", date: day(0), miles: 62000 });
  await call("add_appointment", { item_id: "car/tires", date: day(20) });
  await call("add_appointment", { item_id: "car/tires", date: day(20), calendar_event_id: "ev9" });
  const news = await sync(upload());
  assert.deepEqual(news.entries.map((e) => [e.miles, e.note]), [[62000, "Sample shop"]]);
  assert.deepEqual(news.appointments.map((a) => a.outsideRef), ["ev9"]);
});

test("the same call sent twice at once saves one thing", async () => {
  await sync(upload());
  const twice = (name, args) => Promise.all([call(name, args), call(name, args)]);
  await twice("add_appointment", { item_id: "car/tires", date: day(30) });
  await twice("log_completed_work", { item_id: "car/tires", date: day(0) });
  const news = await sync(upload());
  assert.deepEqual([news.entries.length, news.appointments.length], [1, 1]);
});

test("a new mileage makes other work on the same car due", async () => {
  await sync(upload({}, [item(), item({ taskId: "oil", dueDate: null, dueMiles: 60000 })]));
  assert.equal((await call("list_upkeep_items")).items[1].status, "Good");
  await call("log_completed_work", { item_id: "car/tires", date: day(0), miles: 62000 });
  assert.equal((await call("list_upkeep_items")).items[1].status, "Due now");
});

test("a slow upload doesn't bring back old due dates", async () => {
  const early = upload({}, [item({ dueDate: day(-5) })]);
  early.snapshot.asOf -= 60_000;
  await sync(upload());
  await sync(early);
  assert.equal((await call("list_upkeep_items")).items[0].due, day(10));
});

test("the reply is a complete file in the app's own format", async () => {
  const reply = await (await phone(upload())).json();
  assert.deepEqual([reply.format, reply.version, typeof reply.exportedAt], ["repairs-maintenance", 1, "string"]);
});

test("wrong input is refused and saves nothing", async () => {
  await sync(upload());
  const bad = [
    ["add_appointment", { item_id: "nope", date: day(5) }], ["add_appointment", { item_id: "car/tires", date: "2099-02-30" }],
    ["add_appointment", { item_id: "car/tires", date: "2016-01-12" }], ["add_appointment", { item_id: "car/tires", date: day(5), time: "25:00" }],
    ["log_completed_work", { item_id: "car/tires", date: day(2) }], ["log_completed_work", { item_id: "car/tires", date: day(0), action: "explode" }],
    ["log_completed_work", { item_id: "car/tires", date: day(0), miles: -1 }], ["log_completed_work", { item_id: "car/tires", date: day(0), note: "x".repeat(501) }],
    ["cancel_appointment", { item_id: "car/tires" }], ["get_item_history", {}], ["list_upkeep_items", { due_soon_only: "yes" }],
  ];
  for (const [name, args] of bad) assert.equal((await call(name, args)).failed, true, JSON.stringify([name, args]));
  await assert.rejects(client.callTool({ name: "constructor", arguments: {} }), /Unknown tool/);
  const news = await sync(upload());
  assert.deepEqual([news.entries, news.appointments], [[], []]);
});

test("the newest version wins in both directions, a deletion wins a tie, and old versions are kept", async () => {
  await sync(upload({ things: [car({ name: "Second", updatedAt: 2000 })] }));
  assert.equal((await sync(upload({ things: [car({ name: "First", updatedAt: 1000 })] }))).things[0].name, "Second");
  await sync(upload({ things: [car({ name: "Third", updatedAt: 3000 })] }));
  await sync(upload({ things: [car({ name: "Third", updatedAt: 3000, deleted: true })] }));
  assert.equal((await sync(upload({ things: [car({ name: "Third", updatedAt: 3000 })] }))).things[0].deleted, true);
  assert.deepEqual((await call("list_upkeep_items")).items, []); // items of a deleted thing are gone
  assert.deepEqual(server.sql("SELECT json_extract(body,'$.name') AS n FROM history WHERE kind='things' ORDER BY id").map((r) => r.n), ["Second", "Third"]);
});

test("a phone clock that was ahead doesn't freeze the due dates", async () => {
  const ahead = upload();
  ahead.snapshot.asOf += 365 * 86_400_000;
  await sync(ahead);
  await sync(upload({}, [item({ dueDate: day(200) })]));
  assert.equal((await call("list_upkeep_items")).items[0].due, day(200));
});

test("a new phone gets everything back", async () => {
  await sync(upload());
  const all = await sync({ ...upload(), records: {} });
  assert.deepEqual([all.things[0], all.entries[0]], [car(), old]);
});

test("a damaged upload changes nothing", async () => {
  await sync(upload());
  const good = upload();
  const bad = [
    "{oops", [], { ...good, version: 2 }, { ...good, format: "other" }, { ...good, snapshot: null }, { ...good, records: null },
    { ...good, snapshot: { ...good.snapshot, zone: "Nowhere/Land" } }, { ...good, snapshot: { ...good.snapshot, items: [{ ...item(), dueDate: "soon" }] } },
    upload({ things: [{ name: "no id", updatedAt: 5000 }] }), upload({ things: [car({ updatedAt: "later" })] }), upload({ entries: "none" }),
    upload({ entries: [{ ...old, date: undefined }] }), upload({ entries: [{ ...old, note: "x".repeat(6000) }] }),
    { ...good, snapshot: { ...good.snapshot, asOf: 9e15 } },
    upload({ things: [car({ name: "New", updatedAt: 9000 }), null] }),
  ];
  for (const body of bad) assert.equal((await phone(body)).status, 400, JSON.stringify(body).slice(0, 90));
  assert.equal((await phone("x".repeat(1_600_000))).status, 413);
  assert.equal((await call("list_upkeep_items")).items[0].belongs_to, "Sample car");
});

test("ten years of heavy use still fits", async () => {
  const entries = Array.from({ length: 6000 }, (_, i) => ({ ...old, id: crypto.randomUUID(), date: day(-i), note: "Sample note" }));
  await sync(upload({ entries }));
  assert.equal((await call("get_item_history", { item_id: "car/tires" })).history.length, 6000);
});

test("erasing leaves nothing behind", async () => {
  await sync(upload());
  await sync(upload({ things: [car({ name: "New", updatedAt: 9000 })] }));
  assert.equal((await phone(undefined, "DELETE")).status, 200);
  const [left] = server.sql("SELECT (SELECT count(*) FROM records) + (SELECT count(*) FROM history) + (SELECT count(*) FROM snapshot) AS n");
  assert.equal(left.n, 0);
});

test("no records are written to the log", () => assert.equal(server.log(), ""));
