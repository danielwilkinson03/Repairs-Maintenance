// Runs the real Worker locally and talks to it with the official MCP client.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { unstable_dev } from "wrangler";

let worker, base, client;

before(async () => {
  worker = await unstable_dev("src/index.ts", {
    config: "wrangler.jsonc",
    logLevel: "error",
    experimental: { disableExperimentalWarning: true },
  });
  base = `http://${worker.address}:${worker.port}`;
  client = new Client({ name: "test", version: "1" });
  await client.connect(new StreamableHTTPClientTransport(new URL(`${base}/mcp`)));
});

after(async () => {
  await client?.close();
  await worker?.stop();
});

const daysAhead = (n) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10);
const soon = daysAhead(14);

const call = async (name, args = {}) => {
  const result = await client.callTool({ name, arguments: args });
  return { result, data: JSON.parse(result.content[0].text) };
};

test("offers one read tool and one write tool, labelled as such", async () => {
  const { tools } = await client.listTools();
  assert.deepEqual(
    tools.map((t) => [t.name, t.annotations.readOnlyHint]).sort(),
    [["add_appointment", false], ["list_upkeep_items", true]],
  );
});

test("lists sample items and says they are made up", async () => {
  const { data } = await call("list_upkeep_items");
  assert.equal(data.items.length, 3);
  assert.match(data.note, /made up/);
  assert.ok(data.items.every((i) => i.thing.startsWith("Sample")));
});

test("due_soon_only returns just the tires, due in the future", async () => {
  const { data } = await call("list_upkeep_items", { due_soon_only: true });
  assert.deepEqual(data.items.map((i) => i.id), ["sample-tires"]);
  assert.ok(Date.parse(data.items[0].due) > Date.now());
});

test("accepts an appointment without saving it or changing last done", async () => {
  const lastDone = async () => (await call("list_upkeep_items")).data.items[0].lastDone;
  const earlier = await lastDone();
  const { data } = await call("add_appointment", { item_id: "sample-tires", date: soon, time: "09:30" });
  assert.equal(data.accepted, true);
  assert.equal(data.saved, false);
  assert.deepEqual(data.appointment, { date: soon, time: "09:30", status: "booked" });
  assert.equal(await lastDone(), earlier);
});

test("rejects an unknown item, an impossible or past date and a bad time", async () => {
  for (const args of [
    { item_id: "nope", date: soon },
    { item_id: "sample-tires", date: "2099-02-30" },
    { item_id: "sample-tires", date: "2016-01-12" },
    { item_id: "sample-tires", date: soon, time: "25:00" },
  ]) {
    const { result } = await call("add_appointment", args);
    assert.equal(result.isError, true, JSON.stringify(args));
  }
});

test("web edges: home page, unknown path, wrong method, oversized body", async () => {
  assert.equal((await fetch(base)).status, 200);
  assert.equal((await fetch(`${base}/other`)).status, 404);
  assert.equal((await fetch(`${base}/mcp`)).status, 405);
  assert.equal((await fetch(`${base}/mcp`, { method: "POST", body: "x".repeat(70_000) })).status, 413);
});

test("bad messages get a clear error and notifications get none", async () => {
  const post = (body) => fetch(`${base}/mcp`, { method: "POST", body });
  const rpc = async (m) => (await (await post(JSON.stringify(m))).json()).error?.code;
  assert.equal((await post("{oops")).status, 400);
  assert.equal(await rpc([]), -32600);
  assert.equal(await rpc({ jsonrpc: "2.0", id: 1, method: "nope" }), -32601);
  assert.equal(await rpc({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "nope" } }), -32602);
  assert.equal((await post(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }))).status, 202);
});

test("accepts today even when the user's day is behind UTC", async () => {
  for (const date of [daysAhead(0), daysAhead(-1)]) {
    const { data } = await call("add_appointment", { item_id: "sample-tires", date });
    assert.equal(data.accepted, true, date);
  }
});

test("refuses other websites, unknown protocol versions and oversized streams", async () => {
  const ping = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "ping" });
  const status = async (headers, body = ping) =>
    (await fetch(`${base}/mcp`, { method: "POST", headers, body, duplex: "half" })).status;
  assert.equal(await status({}), 200);
  assert.equal(await status({ Origin: "https://claude.ai" }), 200);
  assert.equal(await status({ Origin: "https://evil.example" }), 403);
  assert.equal(await status({ "MCP-Protocol-Version": "2025-06-18" }), 200);
  assert.equal(await status({ "MCP-Protocol-Version": "1999-01-01" }), 400);
  const stream = new Blob(["x".repeat(70_000)]).stream(); // sent without a Content-Length
  assert.equal(await status({}, stream), 413);
});
