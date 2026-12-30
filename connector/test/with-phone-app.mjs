// Runs the phone app's own syncing code against the real Worker, both on this computer. Needs the Android SDK.
// From connector/: node test/with-phone-app.mjs
import { spawn } from "node:child_process";
import { once } from "node:events";
import { start } from "./harness.mjs";

const server = await start();
try {
  // Not spawnSync: the stand-in for GitHub runs in this process and must keep answering.
  const run = spawn("./gradlew", [":app:testDebugUnitTest", "--tests", "*SyncWithWorkerTest*", "--rerun"], {
    cwd: new URL("../..", import.meta.url), stdio: "inherit", env: { ...process.env, SYNC_TEST_ADDRESS: server.base },
  });
  const [code] = await once(run, "exit");
  process.exitCode = code ?? 1;
} finally {
  await server.stop();
}
