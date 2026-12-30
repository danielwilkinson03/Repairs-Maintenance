import { callTool, TOOLS } from "./tools";

// The small part of the Model Context Protocol a stateless tools-only server needs.
// Written by hand so there are no runtime dependencies; the tests check it with the official client.

// 2025-03-26 is left out on purpose: it requires batched messages, which this does not support.
export const VERSIONS = ["2025-11-25", "2025-06-18"];

const isObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

/** Answers one message. Returns null for notifications, which get no answer. */
export function handleRpc(message: unknown, now: number): object | null {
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
        serverInfo: { name: "Upkeep (test)", version: "0.1.0" },
      });
    }
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: TOOLS });
    case "tools/call": {
      const result = callTool(params.name, isObject(params.arguments) ? params.arguments : {}, now);
      return result ? ok(result) : fail(id, -32602, "Unknown tool");
    }
    default:
      return fail(id, -32601, "Method not found");
  }
}
