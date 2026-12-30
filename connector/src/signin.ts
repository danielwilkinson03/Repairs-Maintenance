import { AuthorizationError, type AuthRequest, authorizationErrorRedirect, CimdFetchError } from "@cloudflare/workers-oauth-provider";
import { CLAUDE_SCOPE, type Env, isObject, PHONE_SCOPE } from "./env";

// Sign-in: an approval page here, then GitHub says who is asking, and only the owner gets through.

/** Where an approval may be sent. Anything else is refused, so nobody can trick the owner into approving their own app. */
export const CLAUDE_REDIRECTS = ["https://claude.ai/api/mcp/auth_callback", "https://claude.com/api/mcp/auth_callback"];
/** On this site, and opened by Android only in the app signed with our key (see /.well-known/assetlinks.json). */
const PHONE_PATH = "/app/signin";
const APP_ID = "app.repairs";
export const allowedRedirects = (origin: string) => [...CLAUDE_REDIRECTS, origin + PHONE_PATH];

const escape = (text: string) => text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

function page(title: string, body: string, status = 200, headers = new Headers()): Response {
  headers.set("Content-Type", "text/html; charset=utf-8");
  headers.set("Cache-Control", "no-store");
  headers.set("Referrer-Policy", "no-referrer");
  headers.set("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'");
  return new Response(
    `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>${escape(title)}</title><style>
body{font:17px/1.5 system-ui,sans-serif;max-width:26rem;margin:12vh auto;padding:0 1.25rem;color:#1b1f24;background:#f7f8f9}
h1{font-size:1.4rem;line-height:1.3}button{font:inherit;padding:.7rem 1.3rem;margin:.5rem .5rem 0 0;border-radius:.6rem;border:1px solid #1f6f43;background:#fff;color:#1f6f43}
a{color:#1f6f43}button.yes{background:#1f6f43;color:#fff}@media(prefers-color-scheme:dark){body{color:#e8eaed;background:#16191d}a{color:#7fd3a3}button{background:#16191d;color:#7fd3a3;border-color:#7fd3a3}}
</style><h1>${escape(title)}</h1>${body}</html>`,
    { status, headers },
  );
}

const redirect = (to: string, headers = new Headers()) => {
  headers.set("Location", to);
  return new Response(null, { status: 302, headers });
};

/** The one scope a request gets, decided by where the approval goes and never by what the client asks for. */
function scopeFor(asked: AuthRequest, origin: string): string {
  if (asked.redirectUri === origin + PHONE_PATH) return PHONE_SCOPE;
  if (CLAUDE_REDIRECTS.includes(asked.redirectUri)) return CLAUDE_SCOPE;
  throw new AuthorizationError("invalid_request", { description: "Only Claude and the Repairs & Maintenance app can connect." });
}

const base64url = (bytes: ArrayBuffer) =>
  btoa(String.fromCharCode(...new Uint8Array(bytes))).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");

async function showApproval(request: Request, env: Env): Promise<Response> {
  const asked = await env.OAUTH_PROVIDER.parseAuthRequest(request);
  const phone = scopeFor(asked, new URL(request.url).origin) === PHONE_SCOPE;
  const { handle, headers } = await env.OAUTH_PROVIDER.beginConsent(asked);
  return page(
    phone ? "Turn on syncing for this phone?" : "Let Claude use your upkeep records?",
    `<p>${
      phone
        ? "The Repairs & Maintenance app will keep a private online copy of your records."
        : "Claude will be able to read your upkeep records, add appointments and log finished work. It can't delete records."
    }</p><p>Only continue if you just started this yourself. Next, GitHub will confirm it's you.</p>
<form method="post"><input type="hidden" name="handle" value="${escape(handle)}">
<button class="yes" name="decision" value="approve">Allow</button><button name="decision" value="deny">Don't allow</button></form>`,
    200,
    headers,
  );
}

async function answerApproval(request: Request, env: Env): Promise<Response> {
  const form = await request.formData();
  const handle = String(form.get("handle"));
  const oauth = env.OAUTH_PROVIDER;
  if (form.get("decision") !== "approve") {
    const denied = await oauth.denyConsent(request, handle);
    return redirect(denied.redirectTo, denied.headers);
  }
  const approved = await oauth.approveConsent(request, handle);
  const verifier = base64url(crypto.getRandomValues(new Uint8Array(32)).buffer);
  const challenge = base64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier)));
  const { state, headers } = await oauth.beginUpstream(approved.request, { data: { verifier }, headers: approved.headers });
  const to = new URL("/login/oauth/authorize", env.GITHUB_WEB ?? "https://github.com");
  to.search = new URLSearchParams({
    client_id: env.GITHUB_CLIENT_ID!,
    redirect_uri: new URL("/callback", request.url).href,
    state,
    code_challenge: challenge,
    code_challenge_method: "S256",
    allow_signup: "false",
  }).toString();
  return redirect(to.href, headers);
}

/** The number of the GitHub account that just signed in, or null if GitHub doesn't vouch for one. */
async function githubAccount(code: string, verifier: string, request: Request, env: Env): Promise<string | null> {
  const answer = await fetch(new URL("/login/oauth/access_token", env.GITHUB_WEB ?? "https://github.com"), {
    method: "POST",
    headers: { Accept: "application/json" },
    body: new URLSearchParams({
      client_id: env.GITHUB_CLIENT_ID!,
      client_secret: env.GITHUB_CLIENT_SECRET!,
      code,
      code_verifier: verifier,
      redirect_uri: new URL("/callback", request.url).href,
    }),
  });
  const token: unknown = answer.ok ? await answer.json() : null;
  if (!isObject(token) || typeof token.access_token !== "string") return null;
  const who = await fetch(new URL("/user", env.GITHUB_API ?? "https://api.github.com"), {
    headers: { Authorization: `Bearer ${token.access_token}`, Accept: "application/vnd.github+json", "User-Agent": "upkeep-connector" },
  });
  const user: unknown = who.ok ? await who.json() : null;
  return isObject(user) && Number.isSafeInteger(user.id) ? String(user.id) : null;
}

async function finish(request: Request, env: Env): Promise<Response> {
  const oauth = env.OAUTH_PROVIDER;
  const { request: asked, data, headers } = await oauth.finishUpstream<{ verifier: string }>(request);
  const code = new URL(request.url).searchParams.get("code");
  const account = code ? await githubAccount(code, data.verifier, request, env) : null;
  if (account === null || account !== env.OWNER_GITHUB_ID) return redirect(authorizationErrorRedirect(asked, "access_denied"), headers);
  const { redirectTo } = await oauth.completeAuthorization({
    request: asked,
    userId: "owner",
    metadata: {},
    scope: [scopeFor(asked, new URL(request.url).origin)],
    props: {},
  });
  return redirect(redirectTo, headers);
}

/** Everything that isn't behind the sign-in. */
export async function handlePublic(request: Request, env: Env): Promise<Response> {
  const { origin, pathname } = new URL(request.url);
  if (pathname === "/") return page("Repairs & Maintenance connector", "<p>This is private. It works through Claude and the phone app.</p>");
  if (pathname === "/.well-known/assetlinks.json") {
    return Response.json([{
      relation: ["delegate_permission/common.handle_all_urls"],
      target: { namespace: "android_app", package_name: APP_ID, sha256_cert_fingerprints: [env.APP_CERT_SHA256] },
    }]);
  }
  if (pathname === PHONE_PATH) {
    // Only seen when the browser didn't hand over by itself. The link names the app, so no other app can answer it.
    const { host, search } = new URL(request.url);
    const link = `intent://${host}${PHONE_PATH}${search}#Intent;scheme=https;package=${APP_ID};end`;
    return page("Open the app to finish", `<p><a href="${escape(link)}">Open Repairs &amp; Maintenance</a></p><p>If that does nothing, go back to the app and try again.</p>`);
  }
  if (pathname !== "/authorize" && pathname !== "/callback") return page("Not found", "", 404);
  if (!env.GITHUB_CLIENT_ID || !env.GITHUB_CLIENT_SECRET || !env.OWNER_GITHUB_ID) {
    return page("Sign-in isn't set up yet", "<p>Nobody can sign in until setup is finished.</p>", 503);
  }
  try {
    if (pathname === "/callback" && request.method === "GET") return await finish(request, env);
    if (pathname === "/authorize" && request.method === "GET") return await showApproval(request, env);
    if (pathname === "/authorize" && request.method === "POST") return await answerApproval(request, env);
    return page("Not found", "", 405);
  } catch (error) {
    if (error instanceof AuthorizationError && error.redirectTo) {
      const known = allowedRedirects(origin).some((uri) => error.redirectTo!.startsWith(`${uri}?`));
      if (known) return redirect(error.redirectTo);
    }
    if (error instanceof AuthorizationError || error instanceof CimdFetchError) {
      return page("That didn't work", "<p>The sign-in page expired or wasn't valid. Go back to Claude or the app and start again.</p>", 400);
    }
    throw error;
  }
}
