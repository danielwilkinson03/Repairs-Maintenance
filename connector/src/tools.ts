import { sampleItems } from "./sample";

export const NOTE = "Test connector: all data is made up and nothing is saved.";

export const TOOLS = [
  {
    name: "list_upkeep_items",
    title: "List upkeep items",
    description:
      "Lists tracked car, home and personal upkeep items with the date each was last done, the date it is next due, and its status. Use it to see what is coming due. Returns made-up test data.",
    inputSchema: {
      type: "object",
      properties: { due_soon_only: { type: "boolean", description: "True returns only items that are due soon." } },
      additionalProperties: false,
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "add_appointment",
    title: "Add an appointment",
    description:
      "Records a booked appointment against an upkeep item, for example after finding it on the user's calendar. It does not change the date the item was last done. In this test version it checks the request and saves nothing.",
    inputSchema: {
      type: "object",
      properties: {
        item_id: { type: "string", description: "The item's id from list_upkeep_items." },
        date: { type: "string", format: "date", description: "Appointment date, YYYY-MM-DD." },
        time: { type: "string", description: "Local start time, 24-hour HH:MM." },
      },
      required: ["item_id", "date"],
      additionalProperties: false,
    },
    annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false },
  },
];

const reply = (data: object) => ({ content: [{ type: "text", text: JSON.stringify({ note: NOTE, ...data }) }] });
const refuse = (error: string) => ({ ...reply({ error }), isError: true });

/** True only for a date that exists, so 2027-02-30 is refused. */
function isRealDate(value: unknown): value is string {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const time = Date.parse(`${value}T00:00:00Z`);
  return !Number.isNaN(time) && new Date(time).toISOString().startsWith(value);
}

const DAY = 86_400_000;

/** Runs a tool, or returns null when there is no tool with that name. */
export function callTool(name: unknown, args: Record<string, unknown>, now: number): object | null {
  const items = sampleItems(now);

  if (name === "list_upkeep_items") {
    const only = args.due_soon_only;
    if (only !== undefined && typeof only !== "boolean") return refuse("due_soon_only must be true or false.");
    return reply({ items: only ? items.filter((i) => i.status === "due soon") : items });
  }

  if (name === "add_appointment") {
    const { item_id, date, time } = args;
    const item = items.find((i) => i.id === item_id);
    if (!item) return refuse("No item has that id. Call list_upkeep_items for the ids.");
    if (!isRealDate(date)) return refuse("date must be a real date written YYYY-MM-DD.");
    // One day of slack, because the user's "today" can be behind UTC.
    if (Date.parse(date) < now - 2 * DAY) return refuse("date is in the past. Check the year.");
    if (time !== undefined && (typeof time !== "string" || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time))) {
      return refuse("time must be 24-hour HH:MM.");
    }
    return reply({
      accepted: true,
      saved: false,
      item: `${item.thing}: ${item.part}`,
      appointment: { date, time: time ?? null, status: "booked" },
    });
  }

  return null;
}
