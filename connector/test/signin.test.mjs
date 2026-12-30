import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { CLAUDE, form, OWNER, PHONE, register, signIn, start } from "./harness.mjs";

let server;
before(async () => { server = await start(); });
after(() => server?.stop());

const ping = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "ping" });
const post = (path, token, headers = {}) =>
  fetch(`${server.base}${path}`, { method: "POST", body: ping, headers: { ...(token && { Authorization: `Bearer ${token}` }), ...headers } });

test("without a valid sign-in, nothing behind it answers", async () => {
  for (const path of ["/mcp", "/mcp/phone", "/mcp/other"]) {
    for (const token of [null, "wrong", "a:b:c"]) assert.equal((await post(path, token)).status, 401, `${path} ${token}`);
  }
  assert.equal((await fetch(`${server.base}/mcp/phone`, { method: "DELETE" })).status, 401);
  const challenge = (await post("/mcp")).headers.get("WWW-Authenticate");
  assert.match(challenge, /resource_metadata=/);
});

test("the owner can connect Claude, and the sign-in renews", async () => {
  const { token, tokens, client, landed, toGithub, html } = await signIn(server, CLAUDE);
  assert.equal(landed.origin, "https://claude.ai");
  assert.equal(landed.searchParams.get("state"), "abc");
  assert.equal(toGithub.searchParams.get("scope"), null); // asks GitHub for no access to anything
  assert.match(html, /Let Claude use your upkeep records/);
  assert.equal((await post("/mcp", token)).status, 200);
  const renewed = await (await fetch(`${server.base}/token`, form({ grant_type: "refresh_token", refresh_token: tokens.refresh_token, client_id: client.client_id }))).json();
  assert.equal((await post("/mcp", renewed.access_token)).status, 200);
});

test("any other GitHub account is turned away", async () => {
  server.github.user = 2002;
  const { landed, token } = await signIn(server, CLAUDE);
  server.github.user = OWNER;
  assert.equal(landed.searchParams.get("error"), "access_denied");
  assert.equal(token, undefined);
});

test("a code GitHub doesn't recognise is turned away", async () => {
  assert.equal((await signIn(server, CLAUDE, { code: "bad" })).landed.searchParams.get("error"), "access_denied");
});

test("Claude's sign-in can't sync or erase, whatever it asks for, and the phone's can't use Claude's tools", async () => {
  const claude = await signIn(server, CLAUDE, { scope: "upkeep phone" });
  assert.equal(claude.tokens.scope, "upkeep");
  assert.equal((await post("/mcp/phone", claude.token)).status, 403);
  assert.equal((await fetch(`${server.base}/mcp/phone`, { method: "DELETE", headers: { Authorization: `Bearer ${claude.token}` } })).status, 403);
  const phone = await signIn(server, PHONE);
  assert.equal(phone.tokens.scope, "phone");
  assert.match(phone.html, /Turn on syncing for this phone/);
  assert.equal((await post("/mcp", phone.token)).status, 403);
});

test("an app that isn't Claude or the phone can't register or ask", async () => {
  for (const uri of ["https://evil.example/cb", "http://localhost:9999/cb", "https://claude.ai.evil.example/api/mcp/auth_callback", "https://claude.ai/other"]) {
    assert.equal((await register(server.base, uri)).status, 400, uri);
  }
});

test("the approval can't be forged, framed, declined through or reused", async () => {
  const before = server.github.tokenRequests;
  const forged = await signIn(server, CLAUDE, { dropCookie: true });
  assert.equal(forged.approved.status, 400);
  assert.match(forged.page.headers.get("Content-Security-Policy"), /default-src 'none'.*frame-ancestors 'none'/);
  const declined = await signIn(server, CLAUDE, { decision: "deny" });
  assert.match(declined.approved.headers.get("Location"), /error=access_denied/);
  assert.equal(server.github.tokenRequests, before);
  const { callback } = await signIn(server, CLAUDE);
  assert.equal((await fetch(callback, { redirect: "manual" })).status, 400);
});

test("other websites and unknown protocol versions are refused even with a sign-in", async () => {
  const { token } = await signIn(server, CLAUDE);
  assert.equal((await post("/mcp", token, { Origin: "https://evil.example" })).status, 403);
  assert.equal((await post("/mcp", token, { Origin: "https://claude.ai" })).status, 200);
  assert.equal((await post("/mcp", token, { "MCP-Protocol-Version": "1999-01-01" })).status, 400);
});

test("the phone's sign-in goes only to an app signed with our key", async () => {
  const [link] = await (await fetch(`${server.base}/.well-known/assetlinks.json`)).json();
  assert.equal(link.target.package_name, "app.repairs");
  assert.match(link.target.sha256_cert_fingerprints[0], /^([0-9A-F]{2}:){31}[0-9A-F]{2}$/);
  assert.equal((await register(server.base, "app.repairs:/signin")).status, 400);
  const fallback = await (await fetch(`${server.base}/app/signin?code=x&state=%22%3E%3Cb%3E`)).text();
  assert.match(fallback, /href="intent:\/\/localhost:\d+\/app\/signin\?code=x&#38;state=%22%3E%3Cb%3E#Intent;scheme=https;package=app\.repairs;end"/);
  assert.doesNotMatch(fallback, /<b>/);
});

test("odd requests get a clear refusal", async () => {
  const { token } = await signIn(server, CLAUDE);
  const headers = { Authorization: `Bearer ${token}` };
  const send = (body) => fetch(`${server.base}/mcp`, { method: "POST", headers, body });
  const code = async (m) => (await (await send(JSON.stringify(m))).json()).error?.code;
  assert.equal((await fetch(`${server.base}/mcp`, { headers })).status, 405);
  assert.equal((await send("x".repeat(70_000))).status, 413);
  assert.equal((await send("{oops")).status, 400);
  assert.equal(await code([]), -32600);
  assert.equal(await code({ jsonrpc: "2.0", id: 1, method: "nope" }), -32601);
  assert.equal((await send(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }))).status, 202);
  assert.equal((await fetch(`${server.base}/nope`)).status, 404);
});

test("an expired sign-in is refused", async () => {
  const { token } = await signIn(server, CLAUDE);
  assert.equal((await post("/mcp", token)).status, 200);
  server.expire(token);
  // A new connection, because the old one went quiet for too long to reuse.
  assert.equal((await post("/mcp", token, { Connection: "close" })).status, 401);
});

test("a flood of sign-in attempts is cut off without breaking connections that exist", async () => {
  const { tokens, client } = await signIn(server, CLAUDE);
  server.sql("UPDATE attempts SET count = 200");
  assert.equal((await register(server.base, CLAUDE).catch(() => ({ status: 429 }))).status, 429);
  const renewed = await (await fetch(`${server.base}/token`, form({ grant_type: "refresh_token", refresh_token: tokens.refresh_token, client_id: client.client_id }))).json();
  assert.equal((await post("/mcp", renewed.access_token)).status, 200);
  server.sql("DELETE FROM attempts");
});

test("nothing is written to the log", () => assert.equal(server.log(), ""));
