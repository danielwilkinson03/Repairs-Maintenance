import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { WebStandardStreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/webStandardStreamableHttp.js";
import { CfWorkerJsonSchemaValidator } from "@modelcontextprotocol/sdk/validation/cfworker";
import { z } from "zod";
import { sampleItems } from "./sample";

// TEST CONNECTOR: made-up data, no sign-in, no storage.
// Do not add real records or storage until sign-in is in place (docs/SECURITY.md).

const NOTE = "Test connector: all data is made up and nothing is saved.";
const MAX_BODY_BYTES = 64 * 1024;

const reply = (data: object) => ({
  content: [{ type: "text" as const, text: JSON.stringify({ note: NOTE, ...data }) }],
});

const unknownItem = () => ({
  ...reply({ error: "No item has that id. Call list_upkeep_items for the ids." }),
  isError: true,
});

function createServer(): McpServer {
  const server = new McpServer(
    { name: "Upkeep (test)", version: "0.1.0" },
    { jsonSchemaValidator: new CfWorkerJsonSchemaValidator() },
  );

  server.registerTool(
    "list_upkeep_items",
    {
      title: "List upkeep items",
      description:
        "Lists tracked car, home and personal upkeep items with the date each was last done, the date it is next due, and its status. Use it to see what is coming due. Returns made-up test data.",
      inputSchema: { due_soon_only: z.boolean().optional().describe("True returns only items that are due soon.") },
      annotations: { readOnlyHint: true, openWorldHint: false },
    },
    async ({ due_soon_only }) => {
      const items = sampleItems(Date.now());
      return reply({ items: due_soon_only ? items.filter((i) => i.status === "due soon") : items });
    },
  );

  server.registerTool(
    "add_appointment",
    {
      title: "Add an appointment",
      description:
        "Records a booked appointment against an upkeep item, for example after finding it on the user's calendar. It does not change the date the item was last done. In this test version it checks the request and saves nothing.",
      inputSchema: {
        item_id: z.string().max(64).describe("The item's id from list_upkeep_items."),
        date: z.iso.date().describe("Appointment date, YYYY-MM-DD."),
        time: z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/).optional().describe("Local start time, 24-hour HH:MM."),
      },
      annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false },
    },
    async ({ item_id, date, time }) => {
      const item = sampleItems(Date.now()).find((i) => i.id === item_id);
      if (!item) return unknownItem();
      return reply({ accepted: true, saved: false, item: `${item.thing}: ${item.part}`, appointment: { date, time: time ?? null, status: "booked" } });
    },
  );

  return server;
}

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

    // Stateless: a fresh server for every request, so nothing is shared between callers.
    const transport = new WebStandardStreamableHTTPServerTransport({
      sessionIdGenerator: undefined,
      enableJsonResponse: true,
    });
    await createServer().connect(transport);
    return transport.handleRequest(new Request(request.url, { method: "POST", headers: request.headers, body }));
  },
} satisfies ExportedHandler;
