# Claude connector

Lets Claude and Claude Duet read what is due, record appointments, log finished work, and build 3D models of things you describe or photograph. Code is in `connector/`.

## Where it stands
- **Private version (`upkeep`):** online since 2026-12-30, and it goes online again by itself after each merge to `main`. In the phone app, each person enters their own connector's address. Version 0.4 had Daniel's address built in, so it must never be published.
- **Test version (`upkeep-connector`):** online with made-up data and no sign-in. Daniel confirmed on 2026-12-30 that Duet can use it. Its code is in this repo's history. Delete it once the private version works.

## How it works
- The phone keeps its own records and stays in charge. It sends changes to `/mcp/phone` and gets back what Claude added. The newest version of each row wins, as in `core/.../Merge.kt`.
- With each sync the phone also sends the names, schedules and due dates it worked out, so the rules for what is due live only in `core/`. A change by Claude is marked pending until the phone has taken it into account, and the old due date isn't shown meanwhile. So after merging a reply that changed something, the app must sync once more.
- The app syncs a few seconds after a change, when it is opened, and about every hour (`app/.../sync/`). To run the app's code against the real Worker on a computer: `node test/with-phone-app.mjs` in `connector/`.
- Claude uses `/mcp`. Its tools can read, add, cancel and change models it built. None can delete saved records.
- Every replaced version of a row stays in the `history` table.

## Models built by Claude
- In a chat, someone describes an item or attaches a photo. Claude sends a list of simple solids (`src/design.ts`), not a 3D file. **The photo never reaches the connector**, which has no way to take one.
- `src/draw.ts` draws the solids so Claude can compare them with the photo and fix them. Drawing takes longer than the 10 ms a free Worker gets, so it runs in a Durable Object, which gets 30 seconds on the free plan ([limits](https://developers.cloudflare.com/durable-objects/platform/limits/), checked 2027-01-01). It stores nothing.
- The list is saved as a `models` row next to a new thing, and syncs and erases like any other row. The phone turns it into a 3D model (`core/.../DesignMesh.kt`). `src/mesh.ts` does the same sums for the picture: change both together.
- A change can't drop a task that has logged work or a visit. An interval needs a source page or the user's own word. People are left out.
- To try one on a computer, run `node test/try-model.mjs <build_model arguments.json> <picture.png>` in `connector/`.

## Sign-in
- Only one GitHub account gets in: the number in `OWNER_GITHUB_ID` (`wrangler.jsonc`). GitHub is asked who is signing in and gives no access to repositories.
- Only Claude and the phone app can ask to connect, because approvals are only ever sent to their addresses (`src/signin.ts`). The phone's address is a page on the Worker's own site, whose button opens the phone app by its name. The app ignores an answer it didn't ask for, and the code in it is no use without a secret that never leaves the app.
- Claude's sign-in can't sync or erase. The phone's can't use Claude's tools.
- Each sign-in lasts 90 days after its last use.
- At most 200 sign-in attempts a day are accepted, so a flood of them can't use up the storage that existing connections need. It could stop a new sign-in until the next day.
- Tokens are handled by [Cloudflare's OAuth library](https://github.com/cloudflare/workers-oauth-provider), which stores them only as hashes.

## Hosting: Cloudflare Workers
Checked 2026-12-30:
- The free plan allows 100,000 requests and 100,000 database rows written per day ([pricing](https://developers.cloudflare.com/workers/platform/pricing/)). Every Worker in the account shares those limits.
- Its database, D1, encrypts data at rest and in transit. Cloudflare holds the keys, so this is not end-to-end encryption ([data security](https://developers.cloudflare.com/d1/reference/data-security/)).
- Cloudflare's own sign-in (Access) was not used because [setting it up asks for payment details](https://developers.cloudflare.com/cloudflare-one/setup/), even on its free plan.

## Set up a connector of your own
The app works fully without one. Each connector serves one person, and nobody else can sign in to it. This needs a free [Cloudflare](https://dash.cloudflare.com/sign-up) account, a GitHub account, and some comfort with a command line. Leave every other Worker in the account alone.
1. Fork this repository and clone it. In `connector/`, run `npm ci`, then `npx wrangler login`.
2. Run `npx wrangler kv namespace create upkeep-sign-in` and `npx wrangler d1 create upkeep`. In `wrangler.jsonc`, replace the two ids with the ones they print, and `OWNER_GITHUB_ID` with the `id` shown at `https://api.github.com/users/<your GitHub name>`.
3. Run `npx wrangler d1 migrations apply upkeep --remote`, then commit and push.
4. In Cloudflare, open **Workers & Pages**, **Create application**, **GitHub**, and share only your fork. Name it `upkeep`, set the path to `connector`, leave the build command empty, keep `npx wrangler deploy`, and turn preview builds off. After this, every change merged to `main` goes online by itself. Cloudflare then shows the Worker's address, `https://upkeep.<something>.workers.dev`.
5. On GitHub, create an OAuth app at https://github.com/settings/applications/new. The homepage is the Worker's address, and the callback is the same address with `/callback` on the end.
6. In the Worker's **Settings**, under **Variables and Secrets**, add `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` as type **Secret**. Until both are there, nobody can sign in.
7. In the phone app, open **Settings**, tap **Sync with Claude**, enter the Worker's address and sign in.
8. In Claude, add a custom connector with the Worker's address and `/mcp` on the end.

The address of Daniel's own connector is not recorded here, because this repo is public. A new file in `migrations/` must be applied to the online database before the code that needs it is merged.
