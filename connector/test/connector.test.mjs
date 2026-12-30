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
  const { data } = await call("add_appointment", { item_id: "sample-tires", date: "2027-01-12", time: "09:30" });
  assert.equal(data.accepted, true);
  assert.equal(data.saved, false);
  assert.deepEqual(data.appointment, { date: "2027-01-12", time: "09:30", status: "booked" });
  assert.equal(await lastDone(), earlier);
});

test("rejects an unknown item, an impossible date and a bad time", async () => {
  for (const args of [
    { item_id: "nope", date: "2027-01-12" },
    { item_id: "sample-tires", date: "2027-02-30" },
    { item_id: "sample-tires", date: "2027-01-12", time: "25:00" },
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
