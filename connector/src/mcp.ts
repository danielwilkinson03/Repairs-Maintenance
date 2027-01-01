import { isObject } from "./env";
import type { Store } from "./store";
import { type Artist, callTool, TOOLS } from "./tools";

// The small part of the Model Context Protocol a stateless tools-only server needs.
// Written by hand so there are no runtime dependencies; the tests check it with the official client.

// 2025-03-26 is left out on purpose: it requires batched messages, which this does not support.
export const VERSIONS = ["2025-11-25", "2025-06-18"];

/** Answers one message. Returns null for notifications, which get no answer. */
export async function handleRpc(message: unknown, now: number, store: Store, painter: Artist): Promise<object | null> {
  const fail = (id: unknown, code: number, text: string) => ({ jsonrpc: "2.0", id, error: { code, message: text } });
  if (!isObject(message) || message.jsonrpc !== "2.0" || typeof message.method !== "string") {
    return fail(null, -32600, "Not a valid request");
  }
  const { id, method } = message;
  if (id === undefined) return null;
  if (typeof id !== "string" && typeof id !== "number") return fail(null, -32600, "Not a valid request id");

  const params = isObject(message.params) ? message.params : {};
  const ok = (result: object) => ({ jsonrpc: "2.0", id, result });

  switch (method) {
    case "initialize": {
      const asked = params.protocolVersion;
      return ok({
        protocolVersion: typeof asked === "string" && VERSIONS.includes(asked) ? asked : VERSIONS[0],
        capabilities: { tools: {} },
        serverInfo: { name: "Upkeep", version: "1.0.0" },
      });
    }
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: TOOLS });
    case "tools/call": {
      const result = await callTool(params.name, isObject(params.arguments) ? params.arguments : {}, now, store, painter);
      return result ? ok(result) : fail(id, -32602, "Unknown tool");
    }
    default:
      return fail(id, -32601, "Method not found");
  }
}
