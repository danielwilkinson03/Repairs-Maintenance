import { type Env, isObject, readBody } from "./env";
import { type Change, KINDS, keyOf, readRecords, readSnapshot, type Records, Store } from "./store";

// What the phone app calls. Format and version match RecordsJson in core/.../Merge.kt.
const FORMAT = "repairs-maintenance";
const VERSION = 1;
const MAX_BYTES = 1_500_000;

const problem = (status: number, error: string) => Response.json({ error }, { status });

export async function handlePhone(request: Request, env: Env): Promise<Response> {
  const store = new Store(env.DB);

  if (request.method === "DELETE") {
    await store.erase();
    return Response.json({ erased: true });
  }
  if (request.method !== "POST") return problem(405, "Use POST or DELETE");

  const text = await readBody(request, MAX_BYTES);
  if (text === null) return problem(413, "Too large");
  let sent: unknown;
  try {
    sent = JSON.parse(text);
  } catch {
    return problem(400, "Not valid JSON");
  }
  if (!isObject(sent) || sent.format !== FORMAT || sent.version !== VERSION) return problem(400, "Unknown format or version");
  const mine = readRecords(sent.records);
  const snapshot = readSnapshot(sent.snapshot);
  if (!mine || !snapshot) return problem(400, "Unreadable records");

  // A phone whose clock runs ahead must not block the due dates it sends once the clock is right.
  snapshot.asOf = Math.min(snapshot.asOf, Date.now());
  await store.saveFromPhone(KINDS.flatMap((kind) => mine[kind].map((row): Change => [kind, row])), snapshot);

  // Answer with every row the phone lacks or has an older version of.
  const { records } = await store.load();
  const news = Object.fromEntries(
    KINDS.map((kind) => {
      const have = new Map(mine[kind].map((row) => [keyOf(kind, row), JSON.stringify(row)]));
      return [kind, records[kind].filter((row) => have.get(keyOf(kind, row)) !== JSON.stringify(row))];
    }),
  ) as Records;
  return Response.json({ format: FORMAT, version: VERSION, exportedAt: new Date().toISOString(), records: news });
}
