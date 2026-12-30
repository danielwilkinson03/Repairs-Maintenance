import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { CLAUDE, signIn, start } from "./harness.mjs";

let server;
before(async () => { server = await start({ secrets: false }); });
after(() => server?.stop());

test("before the GitHub secrets are set, nobody can sign in", async () => {
  assert.equal((await signIn(server, CLAUDE)).page.status, 503);
  assert.equal((await fetch(`${server.base}/callback?code=good&state=x`)).status, 503);
  assert.equal((await fetch(`${server.base}/mcp`, { method: "POST" })).status, 401);
});
