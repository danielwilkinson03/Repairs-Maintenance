# Claude connector

Lets Claude and Claude Duet read what is due, record appointments and log finished work. Code is in `connector/`.

## Where it stands
- **Private version (`upkeep`):** online since 2026-12-30, and it goes online again by itself after each merge to `main`. The phone app syncs from version 0.4.
- **Test version (`upkeep-connector`):** online with made-up data and no sign-in. Daniel confirmed on 2026-12-30 that Duet can use it. Its code is in this repo's history. Delete it once the private version works.

## How it works
- The phone keeps its own records and stays in charge. It sends changes to `/mcp/phone` and gets back what Claude added. The newest version of each row wins, as in `core/.../Merge.kt`.
- With each sync the phone also sends the names, schedules and due dates it worked out, so the rules for what is due live only in `core/`. A change by Claude is marked pending until the phone has taken it into account, and the old due date isn't shown meanwhile. So after merging a reply that changed something, the app must sync once more.
- The app syncs a few seconds after a change, when it is opened, and about every hour (`app/.../sync/`). To run the app's code against the real Worker on a computer: `node test/with-phone-app.mjs` in `connector/`.
- Claude uses `/mcp`. Its tools can read, add and cancel. None can delete.
- Every replaced version of a row stays in the `history` table.

## Sign-in
- Only one GitHub account gets in: the number in `OWNER_GITHUB_ID` (`wrangler.jsonc`). GitHub is asked who is signing in and gives no access to repositories.
- Only Claude and the phone app can ask to connect, because approvals are only ever sent to their addresses (`src/signin.ts`). The phone's address is an Android App Link on the Worker's own site, which Android opens only in the app signed with our key.
- Claude's sign-in can't sync or erase. The phone's can't use Claude's tools.
- Each sign-in lasts 90 days after its last use.
- At most 200 sign-in attempts a day are accepted, so a flood of them can't use up the storage that existing connections need. It could stop a new sign-in until the next day.
- Tokens are handled by [Cloudflare's OAuth library](https://github.com/cloudflare/workers-oauth-provider), which stores them only as hashes.

## Hosting: Cloudflare Workers
Checked 2026-12-30:
- The free plan allows 100,000 requests and 100,000 database rows written per day ([pricing](https://developers.cloudflare.com/workers/platform/pricing/)). Every Worker in the account shares those limits.
- Its database, D1, encrypts data at rest and in transit. Cloudflare holds the keys, so this is not end-to-end encryption ([data security](https://developers.cloudflare.com/d1/reference/data-security/)).
- Cloudflare's own sign-in (Access) was not used because [setting it up asks for payment details](https://developers.cloudflare.com/cloudflare-one/setup/), even on its free plan.

## Set up once
Leave every other Worker in the account alone. The Worker's address is not recorded here because this repo is public.
1. In Cloudflare, open **Workers & Pages**, **Create application**, **GitHub**, and share only this repository. Name it `upkeep`, set the root directory to `connector`, leave the build command empty, and keep `npx wrangler deploy`. After this, every change merged to `main` goes online by itself.
2. On GitHub, create an OAuth app at https://github.com/settings/applications/new. The homepage is the Worker's address, and the callback is the same address with `/callback` on the end.
3. In the Worker's **Settings**, under **Variables and Secrets**, add `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` as type **Secret**. Until both are there, nobody can sign in.
4. In Claude, add a custom connector with the Worker's address and `/mcp` on the end.

The app is told the Worker's address when it is built, by `RM_SYNC_ADDRESS` (`https://` and the host, no path). A build without it has no syncing.

A new file in `migrations/` must be applied to the online database before the code that needs it is merged.
