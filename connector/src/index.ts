import { handleRpc } from "./mcp";
import { NOTE } from "./tools";

// TEST CONNECTOR: made-up data, no sign-in, no storage.
// Do not add real records or storage until sign-in is in place (docs/SECURITY.md).

const MAX_BODY_BYTES = 64 * 1024;

const json = (data: unknown, status = 200) => Response.json(data, { status });

export default {
  async fetch(request: Request): Promise<Response> {
    const { pathname } = new URL(request.url);
    if (pathname === "/") return new Response(`The upkeep test connector is running. ${NOTE}\n`);
    if (pathname !== "/mcp") return new Response("Not found\n", { status: 404 });
    if (request.method !== "POST") {
      return new Response("Method not allowed\n", { status: 405, headers: { Allow: "POST" } });
    }

    const body = await request.arrayBuffer();
    if (body.byteLength > MAX_BODY_BYTES) return new Response("Request too large\n", { status: 413 });

    let message: unknown;
    try {
      message = JSON.parse(new TextDecoder().decode(body));
    } catch {
      return json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Not valid JSON" } }, 400);
    }

    const answer = handleRpc(message, Date.now());
    return answer ? json(answer) : new Response(null, { status: 202 });
  },
} satisfies ExportedHandler;
