// Sends build_model arguments to the real Worker on this computer and keeps what Claude would see.
// From connector/: node test/try-model.mjs <arguments.json> <picture.png> [design.json] [part to draw up close]
import { readFileSync, writeFileSync } from "node:fs";
import { CLAUDE, PHONE, signIn, start } from "./harness.mjs";

const [input, picture, design, part] = process.argv.slice(2);
const server = await start();
try {
  const headers = async (to) => ({ Authorization: `Bearer ${(await signIn(server, to)).token}`, "Content-Type": "application/json", Accept: "application/json, text/event-stream" });
  const phone = await headers(PHONE);
  const claude = await headers(CLAUDE);
  await fetch(`${server.base}/mcp/phone`, { method: "POST", headers: phone, body: JSON.stringify({ format: "repairs-maintenance", version: 1, records: {}, snapshot: { asOf: Date.now(), zone: "UTC", items: [] } }) });
  const call = async (name, args) => {
    const began = Date.now();
    const res = await fetch(`${server.base}/mcp`, { method: "POST", headers: claude, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: args } }) });
    const { result } = await res.json();
    const answer = JSON.parse(result.content[0].text);
    console.log(name, `${Date.now() - began} ms`, JSON.stringify({ ...answer, design: undefined }, null, 1));
    return { answer, png: result.content[1]?.data };
  };
  let { answer, png } = await call("build_model", JSON.parse(readFileSync(input, "utf8")));
  if (answer.model_id) {
    const seen = await call("view_model", { model_id: answer.model_id, part_id: part });
    if (part) png = seen.png;
    if (design) writeFileSync(design, `${JSON.stringify(seen.answer.design)}\n`);
    writeFileSync(picture, Buffer.from(png, "base64"));
  }
} finally {
  await server.stop();
}
