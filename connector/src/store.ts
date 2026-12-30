import { isObject } from "./env";

// Mirrors core/.../Records.kt. Each list in the app's JSON holds one kind of row.
export const KINDS = ["things", "entries", "settings", "appointments", "mileage"] as const;
export type Kind = (typeof KINDS)[number];

export interface Row {
  updatedAt: number;
  deleted: boolean;
  [field: string]: unknown;
}
export interface Thing extends Row { id: string; name: string }
export interface Entry extends Row { id: string; thingId: string; taskId: string; action: string; date: string; miles: number | null; note: string }
export interface Appointment extends Row { id: string; thingId: string; taskId: string; date: string; time: string | null; status: "booked" | "done" | "cancelled"; outsideRef: string | null }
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

const emptyRecords = (): Records => ({ things: [], entries: [], settings: [], appointments: [], mileage: [] });

/** Checks what the phone sent. Returns null when any row is not one this app could have written. */
export function readRecords(value: unknown): Records | null {
  if (!isObject(value)) return null;
  const records = emptyRecords();
  for (const kind of KINDS) {
    const rows = value[kind] ?? [];
    if (!Array.isArray(rows)) return null;
    for (const row of rows) {
      if (!isObject(row) || !Number.isSafeInteger(row.updatedAt) || (row.updatedAt as number) < 0) return null;
      const ids = kind === "settings" ? [row.thingId, row.taskId] : kind === "things" ? [row.id] : [row.id, row.thingId];
      if (!ids.every((id) => typeof id === "string" && id.length > 0 && id.length <= 200)) return null;
      if (row.deleted !== undefined && typeof row.deleted !== "boolean") return null;
      records[kind].push({ ...row, deleted: row.deleted ?? false } as Row);
    }
  }
  return records;
}

export function readSnapshot(value: unknown): Snapshot | null {
  if (!isObject(value) || !Number.isSafeInteger(value.asOf) || typeof value.zone !== "string" || !Array.isArray(value.items)) return null;
  try {
    new Intl.DateTimeFormat("en-CA", { timeZone: value.zone });
  } catch {
    return null;
  }
  const text = (v: unknown) => typeof v === "string" && v.length <= 500;
  const maybeDate = (v: unknown) => v === null || isRealDate(v);
  const good = value.items.every(
    (i) =>
      isObject(i) && [i.thingId, i.taskId, i.part, i.task, i.action, i.schedule, i.status].every(text) &&
      maybeDate(i.dueDate) && maybeDate(i.estimatedDate) && (i.dueMiles === null || Number.isSafeInteger(i.dueMiles)) &&
      Number.isSafeInteger(i.warnDays),
  );
  return good ? (value as unknown as Snapshot) : null;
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
INSERT INTO records (kind, key, body, updated_at, deleted)
SELECT value ->> 0, value ->> 1, value ->> 2, value ->> 3, value ->> 4 FROM json_each(?1) WHERE true
ON CONFLICT (kind, key) DO UPDATE SET body = excluded.body, updated_at = excluded.updated_at, deleted = excluded.deleted
WHERE excluded.updated_at > updated_at
   OR (excluded.updated_at = updated_at AND excluded.deleted >= deleted AND excluded.body <> body)`;

const SAVE_SNAPSHOT = `INSERT INTO snapshot (id, body) VALUES (1, ?1) ON CONFLICT (id) DO UPDATE SET body = excluded.body`;

export class Store {
  constructor(private readonly db: D1Database) {}

  async load(): Promise<{ records: Records; snapshot: Snapshot | null }> {
    const [rows, snap] = await this.db.batch<{ kind: Kind; body: string }>([
      this.db.prepare("SELECT kind, body FROM records"),
      this.db.prepare("SELECT 'snapshot' AS kind, body FROM snapshot"),
    ]);
    const records = emptyRecords();
    for (const row of rows.results) records[row.kind].push(JSON.parse(row.body));
    const body = snap.results[0]?.body;
    return { records, snapshot: body ? JSON.parse(body) : null };
  }

  /** Saves everything or nothing. */
  async save(changes: Change[], snapshot?: Snapshot): Promise<void> {
    const rows = changes.map(([kind, row]) => [kind, keyOf(kind, row), JSON.stringify(row), row.updatedAt, row.deleted ? 1 : 0]);
    const work = [this.db.prepare(UPSERT).bind(JSON.stringify(rows))];
    if (snapshot) work.push(this.db.prepare(SAVE_SNAPSHOT).bind(JSON.stringify(snapshot)));
    await this.db.batch(work);
  }

  async erase(): Promise<void> {
    await this.db.batch(["records", "history", "snapshot"].map((t) => this.db.prepare(`DELETE FROM ${t}`)));
  }
}
