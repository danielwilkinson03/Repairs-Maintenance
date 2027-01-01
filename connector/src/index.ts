import { insufficientScope, OAuthProvider, type OAuthResourceContext } from "@cloudflare/workers-oauth-provider";
import { CLAUDE_SCOPE, type Env, PHONE_SCOPE, readBody } from "./env";
import { handleRpc, VERSIONS } from "./mcp";
export { Painter } from "./draw";
import { handlePhone } from "./phone";
import { allowedRedirects, handlePublic } from "./signin";
import { Store } from "./store";

const MAX_RPC_BYTES = 64 * 1024;
const DAY_SECONDS = 86_400;
// Anyone can start a sign-in, and each start uses storage that the free plan limits to 1,000 writes a day.
const MAX_ATTEMPTS_A_DAY = 200;

/** Browsers send Origin. Only this site and Claude's own pages may call from one. */
function originAllowed(request: Request): boolean {
  const origin = request.headers.get("Origin");
  return origin === null || origin === new URL(request.url).origin || origin === "https://claude.ai" || origin === "https://claude.com";
}

async function handleMcp(request: Request, env: Env): Promise<Response> {
  if (request.method !== "POST") return new Response("Method not allowed\n", { status: 405, headers: { Allow: "POST" } });
  const version = request.headers.get("MCP-Protocol-Version");
  if (version !== null && !VERSIONS.includes(version)) return new Response("Unsupported MCP-Protocol-Version\n", { status: 400 });

  const body = await readBody(request, MAX_RPC_BYTES);
  if (body === null) return new Response("Request too large\n", { status: 413 });
  let message: unknown;
  try {
    message = JSON.parse(body);
  } catch {
    return Response.json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Not valid JSON" } }, { status: 400 });
  }
  const answer = await handleRpc(message, Date.now(), new Store(env.DB), env.PAINTER.get(env.PAINTER.idFromName("painter")));
  return answer ? Response.json(answer) : new Response(null, { status: 202 });
}

/** Reached only with a valid sign-in. Each kind of sign-in opens one door. */
const signedIn = {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const { auth } = ctx as OAuthResourceContext<unknown>;
    if (!originAllowed(request)) return new Response("Origin not allowed\n", { status: 403 });
    const { pathname } = new URL(request.url);
    if (pathname === "/mcp") return auth.scope.includes(CLAUDE_SCOPE) ? handleMcp(request, env) : insufficientScope(auth, [CLAUDE_SCOPE]);
    if (pathname === "/mcp/phone") return auth.scope.includes(PHONE_SCOPE) ? handlePhone(request, env) : insufficientScope(auth, [PHONE_SCOPE]);
    return new Response("Not found\n", { status: 404 });
  },
};

function build(origin: string) {
  return new OAuthProvider<Env>({
    apiRoute: "/mcp",
    apiHandler: signedIn,
    defaultHandler: { fetch: (request, env) => handlePublic(request, env) },
    authorizeEndpoint: "/authorize",
    tokenEndpoint: "/token",
    clientRegistrationEndpoint: "/register",
    clientIdMetadataDocumentEnabled: true,
    scopesSupported: [CLAUDE_SCOPE, PHONE_SCOPE, "offline_access"],
    requiredScopes: [CLAUDE_SCOPE],
    resourceMetadata: { resource: `${origin}/mcp`, authorization_servers: [origin] },
    accessTokenTTL: 3600,
    refreshTokenTTL: 90 * DAY_SECONDS,
    refreshTokenIdleTTL: 90 * DAY_SECONDS,
    // Strangers can reach the registration address, so it stores nothing for apps that could never be approved.
    clientRegistrationCallback({ clientMetadata }) {
      const uris = clientMetadata.redirect_uris;
      const allowed = allowedRedirects(origin);
      if (!Array.isArray(uris) || uris.length === 0 || !uris.every((uri) => allowed.includes(uri))) {
        return { code: "invalid_redirect_uri", description: "Only Claude and the Repairs & Maintenance app can connect." };
      }
    },
    onError() {}, // The default writes to the log.
  });
}

// The address is only known when a request arrives, and it never changes after that.
const providers = new Map<string, OAuthProvider<Env>>();

export default {
  async fetch(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const { origin, pathname } = new URL(request.url);
    const starts = (pathname === "/register" && request.method === "POST") || (pathname === "/authorize" && request.method === "GET");
    if (starts && !(await new Store(env.DB).countAttempt(Date.now(), MAX_ATTEMPTS_A_DAY))) {
      return new Response("Too many sign-in attempts today. Try again tomorrow.\n", { status: 429 });
    }
    let provider = providers.get(origin);
    if (!provider) providers.set(origin, (provider = build(origin)));
    return provider.fetch(request, env, ctx);
  },
};
