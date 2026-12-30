# Claude connector

Lets Claude, and Claude Duet if it accepts custom connectors, read what is due and record appointments. Code is in `connector/`.

## Where it stands
**Test version.** Made-up data, no sign-in, and nothing is saved. Its only job is to find out whether Duet can use a custom connector: Anthropic's [custom connector guide](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors) does not mention Duet (checked 2026-12-30).

## Hosting: Cloudflare Workers
Checked 2026-12-30:
- The free plan allows 100,000 requests and 100,000 database rows written per day ([pricing](https://developers.cloudflare.com/workers/platform/pricing/)).
- Its database, D1, encrypts data at rest and in transit. Cloudflare holds the keys, so this is not end-to-end encryption ([data security](https://developers.cloudflare.com/d1/reference/data-security/)).
- Cloudflare Access can put a sign-in in front of the connector, using [Managed OAuth](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/managed-oauth/), which was labelled beta.

## Put a new version online
The Worker is called `upkeep-connector`. Its address is in the Cloudflare dashboard under **Workers & Pages**, and is not recorded here because this repo is public.
- Build one file with `npx wrangler deploy --dry-run --outdir <folder>`, then upload it with the Cloudflare connector in Claude, or run `npx wrangler deploy` on a signed-in computer.
- The built file does not carry the settings in `wrangler.jsonc`. When uploading, send the same `compatibility_date`, logging off (`observability`) and preview addresses off, then read them back to check.
- Leave every other Worker in the account alone. The free daily limits are shared by the whole account.
- Check that the home page says "The upkeep test connector is running."

## Add it to Claude
1. Open https://claude.ai/customize/connectors, choose **Add**, then **Add custom connector**.
2. Enter the connector's address with `/mcp` on the end, and choose no sign-in.
3. Ask Claude, then Duet: "Use the upkeep connector to list what is due soon." A working answer mentions the sample car's tires.

## Before any real record goes online
See "Online copy" in `SECURITY.md`.
