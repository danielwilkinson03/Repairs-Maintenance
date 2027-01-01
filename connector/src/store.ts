import { isObject } from "./env";

// Mirrors core/.../Records.kt. Each list in the app's JSON holds one kind of row.
export const KINDS = ["things", "entries", "settings", "appointments", "mileage", "models"] as const;
export type Kind = (typeof KINDS)[number];

export interface Row {
  updatedAt: number;
  deleted: boolean;
  [field: string]: unknown;
}
export interface Thing extends Row { id: string; templateId?: string; name: string }
export interface Entry extends Row { id: string; thingId: string; taskId: string; action: string; date: string; miles: number | null; note: string }
export interface Appointment extends Row { id: string; thingId: string; taskId: string; date: string; time: string | null; status: "booked" | "done" | "cancelled"; outsideRef: string | null }
/** A model Claude built. design is a Design, as text. */
export interface Model extends Row { id: string; design: string }
export type Records = { [K in Kind]: Row[] };
export type Change = [Kind, Row];

export interface Item {
  thingId: string;
  taskId: string;
  part: string;
  task: string;
  action: string;
  schedule: string;
  status: string;
  dueDate: string | null;
  dueMiles: number | null;
  estimatedDate: string | null;
  warnDays: number;
}
export interface Snapshot { asOf: number; zone: string; items: Item[] }

export const keyOf = (kind: Kind, row: Row) => (kind === "settings" ? `${row.thingId}/${row.taskId}` : String(row.id));

const emptyRecords = (): Records => ({ things: [], entries: [], settings: [], appointments: [], mileage: [], models: [] });

const MAX_ROW_CHARS = 20_000;
const MAX_MODEL_CHARS = 100_000; // design.ts allows less, but quotes inside text take two characters.

const isId = (v: unknown) => typeof v === "string" && v.length > 0 && v.length <= 200;
const isText = (v: unknown) => typeof v === "string" && v.length <= 5000;
const isCount = (v: unknown) => Number.isSafeInteger(v) && (v as number) >= 0;
/** A date JavaScript can show. */
const isMoment = (v: unknown) => isCount(v) && (v as number) <= 8.64e15;
const optional = (check: (v: unknown) => boolean) => (v: unknown) => v === undefined || v === null || check(v);

type Shape = Record<string, (v: unknown) => boolean>;
const fits = (row: Record<string, unknown>, shape: Shape) => Object.entries(shape).every(([field, check]) => check(row[field]));

// The fields the tools rely on. Others are kept as they came, so a newer app version loses nothing.
const SHAPES: Record<Kind, Shape> = {
  things: { id: isId, name: isText },
  entries: { id: isId, thingId: isId, taskId: isId, action: isId, date: isRealDate, miles: optional(isCount), note: optional(isText) },
  settings: { thingId: isId, taskId: isId },
  appointments: {
    id: isId, thingId: isId, taskId: isId, date: isRealDate, time: optional(isText), outsideRef: optional(isText),
    status: (v) => v === "booked" || v === "done" || v === "cancelled",
  },
  mileage: { id: isId, thingId: isId, date: isRealDate, miles: isCount },
  models: { id: isId, design: (v) => typeof v === "string" },
};

const ITEM: Shape = {
  thingId: isId, taskId: isId, part: isText, task: isText, action: isId, schedule: isText, status: isText,
  dueDate: optional(isRealDate), dueMiles: optional(isCount), estimatedDate: optional(isRealDate), warnDays: isCount,
};

/** Checks what the phone sent. Returns null when any row is not one this app could have written. */
export function readRecords(value: unknown): Records | null {
  if (!isObject(value)) return null;
  const records = emptyRecords();
  for (const kind of KINDS) {
    const rows = value[kind] ?? [];
    if (!Array.isArray(rows)) return null;
    for (const row of rows) {
      if (!isObject(row) || !isMoment(row.updatedAt) || !fits(row, SHAPES[kind]) || JSON.stringify(row).length > (kind === "models" ? MAX_MODEL_CHARS : MAX_ROW_CHARS)) return null;
      if (row.deleted !== undefined && typeof row.deleted !== "boolean") return null;
      records[kind].push({ ...row, deleted: row.deleted ?? false } as Row);
    }
  }
  return records;
}

export function readSnapshot(value: unknown): Snapshot | null {
  if (!isObject(value) || !isMoment(value.asOf) || typeof value.zone !== "string" || !Array.isArray(value.items)) return null;
  try {
    new Intl.DateTimeFormat("en-CA", { timeZone: value.zone });
  } catch {
    return null;
  }
  return value.items.every((i) => isObject(i) && fits(i, ITEM)) ? (value as unknown as Snapshot) : null;
}

/** True only for a date that exists, so 2027-02-30 is refused. */
export function isRealDate(value: unknown): value is string {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const time = Date.parse(`${value}T00:00:00Z`);
  return !Number.isNaN(time) && new Date(time).toISOString().startsWith(value);
}

// The newest version of each row wins, as in core/.../Merge.kt. On an exact tie a deletion wins, then the
// version arriving from the phone, so the two sides always end up the same.
const UPSERT = `
INSERT INTO records (kind, key, body, updated_at, deleted, pending)
SELECT value ->> 0, value ->> 1, value ->> 2, value ->> 3, value ->> 4, ?2 FROM json_each(?1)
WHERE ?3 IS NULL OR EXISTS (SELECT 1 FROM records WHERE kind = 'models' AND key = ?3 AND updated_at = ?4)
ON CONFLICT (kind, key) DO UPDATE SET body = excluded.body, updated_at = excluded.updated_at, deleted = excluded.deleted, pending = excluded.pending
WHERE excluded.updated_at > updated_at
   OR (excluded.updated_at = updated_at AND excluded.deleted >= deleted AND (excluded.body <> body OR excluded.pending < pending))`;

// A slow upload must not replace the due dates from a later one.
const SAVE_SNAPSHOT = `
INSERT INTO snapshot (id, body) VALUES (1, ?1) ON CONFLICT (id) DO UPDATE SET body = excluded.body
WHERE excluded.body ->> 'asOf' >= body ->> 'asOf'`;

// One value may hold 2 MB, and packing rows into JSON a second time makes them longer.
const MAX_CHUNK_CHARS = 400_000;

function* chunks(changes: Change[]): Generator<string> {
  let rows: string[] = [];
  let size = 0;
  for (const [kind, row] of changes) {
    const packed = JSON.stringify([kind, keyOf(kind, row), JSON.stringify(row), row.updatedAt, row.deleted ? 1 : 0]);
    if (size + packed.length > MAX_CHUNK_CHARS && rows.length > 0) {
      yield `[${rows}]`;
      [rows, size] = [[], 0];
    }
    rows.push(packed);
    size += packed.length + 1;
  }
  if (rows.length > 0) yield `[${rows}]`;
}

export class Store {
  constructor(private readonly db: D1Database) {}

  /** `pending` holds the ids of changes the phone hasn't taken into account yet. */
  async load(): Promise<{ records: Records; pending: Set<string>; snapshot: Snapshot | null }> {
    const [rows, snap] = await this.db.batch<{ kind: Kind; key: string; body: string; pending: number }>([
      this.db.prepare("SELECT kind, key, body, pending FROM records"),
      this.db.prepare("SELECT 'snapshot' AS kind, '' AS key, body, 0 AS pending FROM snapshot"),
    ]);
    const records = emptyRecords();
    const pending = new Set<string>();
    for (const row of rows.results) {
      records[row.kind].push(JSON.parse(row.body));
      if (row.pending) pending.add(row.key);
    }
    const body = snap.results[0]?.body;
    return { records, pending, snapshot: body ? JSON.parse(body) : null };
  }

  /** Saves everything or nothing. */
  async saveFromPhone(changes: Change[], snapshot: Snapshot): Promise<void> {
    await this.db.batch([...this.upserts(changes, 0), this.db.prepare(SAVE_SNAPSHOT).bind(JSON.stringify(snapshot))]);
  }

  /** With [based], saves only if that model is still as it was when the change was worked out. False if it isn't. */
  async saveFromClaude(changes: Change[], based?: Model): Promise<boolean> {
    const done = await this.db.batch(this.upserts(changes, 1, based));
    return !based || done[0].meta.changes > 0;
  }

  async erase(): Promise<void> {
    await this.db.batch(["records", "history", "snapshot"].map((t) => this.db.prepare(`DELETE FROM ${t}`)));
  }

  /** False once today's sign-in attempts are used up. */
  async countAttempt(now: number, limit: number): Promise<boolean> {
    const day = new Date(now).toISOString().slice(0, 10);
    const used = await this.db.prepare("SELECT count FROM attempts WHERE day = ?1").bind(day).first<number>("count");
    if (used !== null && used >= limit) return false;
    await this.db.batch([
      this.db.prepare("DELETE FROM attempts WHERE day <> ?1").bind(day),
      this.db.prepare("INSERT INTO attempts (day, count) VALUES (?1, 1) ON CONFLICT (day) DO UPDATE SET count = count + 1").bind(day),
    ]);
    return true;
  }

  private upserts(changes: Change[], pending: 0 | 1, based?: Model) {
    return [...chunks(changes)].map((rows) => this.db.prepare(UPSERT).bind(rows, pending, based?.id ?? null, based?.updatedAt ?? null));
  }
}
