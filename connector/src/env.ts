import type { OAuthHelpers } from "@cloudflare/workers-oauth-provider";
import type { Painter } from "./draw";

export interface Env {
  DB: D1Database;
  PAINTER: DurableObjectNamespace<Painter>;
  OAUTH_KV: KVNamespace;
  OAUTH_PROVIDER: OAuthHelpers;
  OWNER_GITHUB_ID: string;
  GITHUB_CLIENT_ID?: string;
  GITHUB_CLIENT_SECRET?: string;
  /** Set only by the tests, which stand in for GitHub. */
  GITHUB_WEB?: string;
  GITHUB_API?: string;
}

/** Claude may read items and add to them. */
export const CLAUDE_SCOPE = "upkeep";
/** The phone app may sync everything and erase the online copy. */
export const PHONE_SCOPE = "phone";

export const isObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

/** Reads the body, giving up as soon as it passes the limit. Returns null when it is too large. */
export async function readBody(request: Request, limit: number): Promise<string | null> {
  if (Number(request.headers.get("Content-Length")) > limit) return null;
  const decoder = new TextDecoder();
  let size = 0;
  let text = "";
  for await (const chunk of request.body ?? []) {
    size += chunk.byteLength;
    if (size > limit) return null;
    text += decoder.decode(chunk, { stream: true });
  }
  return text + decoder.decode();
}
