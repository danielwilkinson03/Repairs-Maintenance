// Runs the real Worker locally with an empty database and a stand-in for GitHub.
import { execFileSync, spawn } from "node:child_process";
import { createHash, randomBytes } from "node:crypto";
import { once } from "node:events";
import { mkdtempSync, rmSync } from "node:fs";
import { createServer } from "node:http";
import { createServer as createPort } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";

export const CLAUDE = "https://claude.ai/api/mcp/auth_callback";
/** Stands for the phone app's address, which is on the Worker's own site. */
export const PHONE = "/app/signin";
export const OWNER = 1001;
const READY = "\n--- ready ---\n";
const s256 = (text) => createHash("sha256").update(text).digest("base64url");
const environment = { ...process.env, WRANGLER_SEND_METRICS: "false", WRANGLER_HIDE_BANNER: "true", CI: "1" };

async function freePort() {
  const server = createPort().listen(0, "127.0.0.1");
  await once(server, "listening");
  const { port } = server.address();
  server.close();
  await once(server, "close");
  return port;
}

/** Hands out whichever account number `state.user` holds, and checks the code challenge as GitHub does. */
async function fakeGithub() {
  const state = { user: OWNER, challenge: null, tokenRequests: 0 };
  const server = createServer(async (req, res) => {
    let body = "";
    for await (const chunk of req) body += chunk;
    const send = (data, status = 200) => res.writeHead(status, { "Content-Type": "application/json" }).end(JSON.stringify(data));
    if (req.url.startsWith("/login/oauth/authorize?")) {
      const asked = new URL(req.url, "http://localhost").searchParams;
      state.challenge = asked.get("code_challenge");
      return res.writeHead(302, { Location: `${asked.get("redirect_uri")}?${new URLSearchParams({ code: "good", state: asked.get("state") })}` }).end();
    }
    if (req.url === "/login/oauth/access_token") {
      state.tokenRequests++;
      const form = new URLSearchParams(body);
      const good = form.get("client_secret") === "test-secret" && form.get("code") === "good" && s256(form.get("code_verifier")) === state.challenge;
      return send(good ? { access_token: "gh" } : { error: "bad_verification_code" });
    }
    if (req.url === "/user" && req.headers.authorization === "Bearer gh") return send({ id: state.user, login: "someone" });
    send({}, 404);
  }).listen(0, "127.0.0.1");
  await once(server, "listening");
  return { state, url: `http://127.0.0.1:${server.address().port}`, stop: () => server.close() };
}

export async function start({ secrets = true } = {}) {
  const dir = mkdtempSync(join(tmpdir(), "upkeep-"));
  const github = await fakeGithub();
  const port = await freePort();
  const base = `http://localhost:${port}`;
  execFileSync("npx", ["wrangler", "d1", "migrations", "apply", "DB", "--local", "--persist-to", dir], { env: environment, stdio: "pipe" });
  const vars = { OWNER_GITHUB_ID: OWNER, GITHUB_WEB: github.url, GITHUB_API: github.url };
  if (secrets) Object.assign(vars, { GITHUB_CLIENT_ID: "test-id", GITHUB_CLIENT_SECRET: "test-secret" });
  const args = ["wrangler", "dev", "--port", port, "--inspector-port", await freePort(), "--persist-to", dir, "--log-level", "log"];
  const child = spawn("npx", [...args, ...Object.entries(vars).flatMap(([k, v]) => ["--var", `${k}:${v}`])].map(String), {
    env: environment, stdio: ["ignore", "pipe", "pipe"], detached: true,
  });
  let log = "";
  child.stdout.on("data", (d) => (log += d));
  child.stderr.on("data", (d) => (log += d));
  for (let i = 0; ; i++) {
    if (await fetch(base).then((r) => r.ok, () => false)) break;
    if (i > 150) throw new Error(`The Worker did not start:\n${log}`);
    await new Promise((r) => setTimeout(r, 200));
  }
  log += READY;
  return {
    base, github: github.state,
    /** What the Worker itself logged, without wrangler's own lines about requests and startup. */
    log: () => log.split(READY).at(-1).split("\n").filter((l) => l.trim() && !/^\[wrangler:/.test(l.replace(/\x1b\[[0-9;]*m/g, ""))).join("\n"),
    sql: (command) => JSON.parse(execFileSync("npx", ["wrangler", "d1", "execute", "DB", "--local", "--persist-to", dir, "--json", "--command", command], { env: environment, stdio: ["ignore", "pipe", "pipe"] }))[0].results,
    /** Makes one sign-in token an hour out of date. */
    expire(token) {
      const kv = (...args) => execFileSync("npx", ["wrangler", "kv", "key", ...args, "--binding", "OAUTH_KV", "--local", "--persist-to", dir], { env: environment, stdio: ["ignore", "pipe", "pipe"] }).toString();
      const [user, grant] = token.split(":");
      for (const { name } of JSON.parse(kv("list", "--prefix", `token:${user}:${grant}:`))) {
        kv("put", name, JSON.stringify({ ...JSON.parse(kv("get", name)), expiresAt: Math.floor(Date.now() / 1000) - 3600 }));
      }
    },
    async stop() {
      process.kill(-child.pid, "SIGTERM");
      await once(child, "exit");
      github.stop();
      rmSync(dir, { recursive: true, force: true });
    },
  };
}

export const form = (data) => ({ method: "POST", redirect: "manual", body: new URLSearchParams(data) });
const cookies = (res) => res.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ");

export async function register(base, redirect) {
  const res = await fetch(`${base}/register`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ client_name: "Test", redirect_uris: [redirect], token_endpoint_auth_method: "none", grant_types: ["authorization_code", "refresh_token"], response_types: ["code"] }),
  });
  return { status: res.status, body: await res.json() };
}

/** Goes through the whole sign-in as a browser would. Options let a test go wrong at one step. */
export async function signIn(server, to, { decision = "approve", dropCookie = false, code = "good", scope } = {}) {
  const { base, github } = server;
  const redirect = new URL(to, base).href;
  const { body: client } = await register(base, redirect);
  const verifier = randomBytes(32).toString("base64url");
  const query = new URLSearchParams({
    response_type: "code", client_id: client.client_id, redirect_uri: redirect, state: "abc",
    code_challenge: s256(verifier), code_challenge_method: "S256", resource: `${base}/mcp`, ...(scope && { scope }),
  });
  const page = await fetch(`${base}/authorize?${query}`);
  const html = await page.text();
  if (page.status !== 200) return { page, html };
  const handle = html.match(/name="handle" value="([^"]+)"/)[1];
  const consent = form({ handle, decision });
  if (!dropCookie) consent.headers = { Cookie: cookies(page) };
  const approved = await fetch(`${base}/authorize`, consent);
  if (approved.status !== 302 || decision !== "approve") return { page, html, approved };
  const toGithub = new URL(approved.headers.get("Location"));
  github.challenge = toGithub.searchParams.get("code_challenge");
  const callback = `${base}/callback?${new URLSearchParams({ code, state: toGithub.searchParams.get("state") })}`;
  const back = await fetch(callback, { redirect: "manual", headers: { Cookie: cookies(approved) } });
  const landed = new URL(back.headers.get("Location"));
  const ticket = landed.searchParams.get("code");
  if (!ticket) return { page, html, toGithub, landed };
  const tokens = await (await fetch(`${base}/token`, form({ grant_type: "authorization_code", code: ticket, redirect_uri: redirect, client_id: client.client_id, code_verifier: verifier }))).json();
  return { page, html, toGithub, landed, tokens, client, callback, token: tokens.access_token };
}
