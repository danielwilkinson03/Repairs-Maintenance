import { handleRpc, VERSIONS } from "./mcp";
import { NOTE } from "./tools";

// TEST CONNECTOR: made-up data, no sign-in, no storage.
// Do not add real records or storage until sign-in is in place (docs/SECURITY.md).

const MAX_BODY_BYTES = 64 * 1024;

/** Browsers send Origin. Only this site and Claude's own pages may call the tools from one. */
function originAllowed(request: Request): boolean {
  const origin = request.headers.get("Origin");
  return origin === null || origin === new URL(request.url).origin || origin === "https://claude.ai" || origin === "https://claude.com";
}

/** Reads the body, giving up as soon as it passes the limit. Returns null when it is too large. */
async function readBody(request: Request): Promise<string | null> {
  if (Number(request.headers.get("Content-Length")) > MAX_BODY_BYTES) return null;
  const decoder = new TextDecoder();
  let size = 0;
  let text = "";
  for await (const chunk of request.body ?? []) {
    size += chunk.byteLength;
    if (size > MAX_BODY_BYTES) return null;
    text += decoder.decode(chunk, { stream: true });
  }
  return text + decoder.decode();
}

const json = (data: unknown, status = 200) => Response.json(data, { status });

export default {
  async fetch(request: Request): Promise<Response> {
    const { pathname } = new URL(request.url);
    if (pathname === "/") return new Response(`The upkeep test connector is running. ${NOTE}\n`);
    if (pathname !== "/mcp") return new Response("Not found\n", { status: 404 });
    if (request.method !== "POST") {
      return new Response("Method not allowed\n", { status: 405, headers: { Allow: "POST" } });
    }

    if (!originAllowed(request)) return new Response("Origin not allowed\n", { status: 403 });
    const version = request.headers.get("MCP-Protocol-Version");
    if (version !== null && !VERSIONS.includes(version)) {
      return new Response("Unsupported MCP-Protocol-Version\n", { status: 400 });
    }

    const body = await readBody(request);
    if (body === null) return new Response("Request too large\n", { status: 413 });

    let message: unknown;
    try {
      message = JSON.parse(body);
    } catch {
      return json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Not valid JSON" } }, 400);
    }

    const answer = handleRpc(message, Date.now());
    return answer ? json(answer) : new Response(null, { status: 202 });
  },
} satisfies ExportedHandler;
