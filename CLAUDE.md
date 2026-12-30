# Repairs & Maintenance
An app with interactive models of cars, homes, appliances, and people. Selecting a part shows when it was last repaired, replaced, or serviced, and a green-to-red color shows how soon it is due.
Native Android app. Target device: Pixel 9 Pro.

## Commands
Connector (run inside `connector/`): install `npm ci`, test `npm test`, run locally `npm run dev`.
No Android app code exists yet. The first app build must replace each "none yet" with the real command.
- Install: none yet
- Build: none yet
- Test: none yet (once it exists, run before every commit)
- Run: none yet
- See it working: none yet. The first build must include a command that renders the app's screens to image files at Pixel 9 Pro size (1280 x 2856 px, 495 ppi) without Daniel's phone.

## Layout
- `docs/PRODUCT.md`: what this is for and how to settle a product question. Read before adding or changing a feature.
- `connector/`: the Claude connector (Cloudflare Worker). `docs/CONNECTOR.md`: its status, hosting and setup.
- `docs/SECURITY.md`: what must stay safe. Read before touching saved data, permissions, sign-in, network code or build automation.

## Rules
- Every built-in service interval has a source and the date it was last checked.
- Status colors run from green (new or just done) to red (needs replacing or overdue). Always show the status in words too, never by color alone.
- The "people" models only track dates of routine upkeep. No diagnosis, symptoms, or treatment advice.
- Never invent a service interval, cost, part number, or health recommendation. If no source is found, leave the item out.
- An app update must keep records the user already saved. Any change to the saved-data format ships with a migration and a test for it.
- Use only 3D models, images, and data whose license allows reuse. Record the source and license of each in the repo.
- Never commit secrets, API keys, or passwords. Use environment variables.
- This repo is public. Never commit personal or private information: real names other than Daniel's first name, email or home addresses, VINs, license plates, appointment or health details, or screenshots showing them. Use made-up sample data.
- Never commit signing keys (`*.jks`, `*.keystore`) or `local.properties`. List them in `.gitignore`.

## Keeping this file current
- When a change alters commands, layout, or rules, update this file in the same commit.
- Delete lines that reference files or commands that no longer exist.

## Owner
- Owner (Daniel) is not a developer. After any build or test, summarize in plain English: what ran, whether it passed, and anything he must check himself on the real device.
