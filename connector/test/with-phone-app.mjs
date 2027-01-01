// Runs the phone app's own syncing code against the real Worker, both on this computer. Needs the Android SDK.
// From connector/: node test/with-phone-app.mjs
import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFileSync } from "node:fs";
import { CLAUDE, PHONE, signIn, start } from "./harness.mjs";

const server = await start();
try {
  // Claude builds a model, which the phones in the test should then receive.
  const post = async (path, to, body) => {
    const { token } = await signIn(server, to);
    const res = await fetch(`${server.base}${path}`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(body) });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  };
  await post("/mcp/phone", PHONE, { format: "repairs-maintenance", version: 1, records: {}, snapshot: { asOf: 0, zone: "UTC", items: [] } });
  const design = JSON.parse(readFileSync(new URL("../../samples/designs/portable_generator.json", import.meta.url), "utf8"));
  const { result } = await post("/mcp", CLAUDE, { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "build_model", arguments: design } });
  if (result.isError) throw new Error(result.content[0].text);

  // Not spawnSync: the stand-in for GitHub runs in this process and must keep answering.
  const run = spawn("./gradlew", [":app:testDebugUnitTest", "--tests", "*SyncWithWorkerTest*", "--rerun"], {
    cwd: new URL("../..", import.meta.url), stdio: "inherit", env: { ...process.env, SYNC_TEST_ADDRESS: server.base },
  });
  const [code] = await once(run, "exit");
  process.exitCode = code ?? 1;
} finally {
  await server.stop();
}
