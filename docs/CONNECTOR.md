# Claude connector

Lets Claude, and Claude Duet if it accepts custom connectors, read what is due and record appointments. Code is in `connector/`.

## Where it stands
**Test version.** Made-up data, no sign-in, and nothing is saved. Its only job is to find out whether Duet can use a custom connector: Anthropic's [custom connector guide](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors) does not mention Duet (checked 2026-12-30).

## Hosting: Cloudflare Workers
Checked 2026-12-30:
- The free plan allows 100,000 requests and 100,000 database rows written per day ([pricing](https://developers.cloudflare.com/workers/platform/pricing/)).
- Its database, D1, encrypts data at rest and in transit. Cloudflare holds the keys, so this is not end-to-end encryption ([data security](https://developers.cloudflare.com/d1/reference/data-security/)).
- Cloudflare Access can put a sign-in in front of the connector, using [Managed OAuth](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/managed-oauth/), which was labelled beta.

## Set up the test version
Needs `connector/` on `main`.
1. Create a free account at https://dash.cloudflare.com/sign-up and confirm the email.
2. Open **Workers & Pages**, then **Create application**, then **GitHub**.
3. When GitHub asks which repositories to share, choose **Only select repositories** and pick this one.
4. Set the project name to `upkeep-connector` and the root directory to `connector`. Leave the build command empty and the deploy command as `npx wrangler deploy`.
5. Select **Save and Deploy**. Opening the `workers.dev` address it gives should show "The upkeep test connector is running."
6. In Claude, open https://claude.ai/customize/connectors, choose **Add**, then **Add custom connector**. Enter that address with `/mcp` on the end, and choose no sign-in.
7. Ask Claude, then Duet: "Use the upkeep connector to list what is due soon." A working answer mentions the sample car's tires.

## Before any real record goes online
See "Online copy" in `SECURITY.md`.
