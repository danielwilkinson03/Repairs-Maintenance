# Security principles

## Who uses it and where it runs
Daniel, and friends he shares the app with, each on their own Android phone. Records are kept on the phone. Daniel approved a private online copy on 2026-12-30 so Claude can read and update them. The online side is in `connector/`. Nothing is sent until someone turns syncing on in Settings and enters the address of a connector of their own. The app is public, so no connector's address is ever built into it, and nobody else's records can reach Daniel's.
The source code is public, so anyone can read everything in this repo, including its history.

## What matters most
1. Private information never reaches the public repo.
2. Records in the app (home, vehicle, appointments) stay private.
3. Saved records are not lost.
4. A missed or wrong due date never hides a safety problem.

## What could go wrong, and the rule for each
- **Private details published:** use made-up data in code, tests, screenshots, and commit messages. Check the full diff for personal details before every push.
- **Signing key published:** keep signing keys and their passwords out of the repo and out of build logs. The app's key is in the project's private files under `signing/`. Every build Daniel installs must use it: Android refuses an update signed with another key, and uninstalling first would erase his records.
- **Records leave the phone:** send them only to the approved online copy, and never write them to logs. Android's cloud backup is turned off for the app (`data_extraction_rules.xml`). Moving directly to a new phone by cable or Wi-Fi is allowed.
- **Too much access:** request only the Android permissions a shipped feature uses. Notifications are expected, and internet is used only for the online copy; contacts and location are not.
- **Records lost in an update:** test every saved-data change against data in the previous format.
- **Wrong intervals:** built-in intervals for brakes, tires, gas, and electrical items come from a manufacturer or official source.
- **A bad dependency:** pin versions, and add a library only when it saves substantial work.
- **Build automation misused:** give workflows read-only permission unless a step needs more, and never print secrets.

## Online copy
Daniel's condition is that the data stays private and secure. All of these must be true before a real record is uploaded:
- Every request needs a sign-in that only Daniel's account passes. The server checks it on each request, and tests prove that a missing, expired or wrong sign-in is refused.
- Data is encrypted in transit and at rest.
- Records, sign-in tokens and addresses never appear in logs or in this repo.
- Daniel can turn syncing off and delete the whole online copy from the app.
- A bad or malicious update from Claude can be undone: changes are kept as history, and tools cannot delete records.
- Text stored in records is treated as data, never as instructions.
- Photos are never uploaded. When Claude builds a model from one, only the resulting shapes, names and tasks are saved.

How the connector meets these is in `CONNECTOR.md`. The sign-in is tested in `connector/test/signin.test.mjs`, and the app's side, including turning off and erasing, in `SyncTest.kt`.
The phone keeps its sign-in in the app's private storage, and leaves it out of backups and phone transfers.

## Accepted risks
- Claude, and Anthropic as its provider, sees the records it looks up through the connector. The hosting company holds the encryption keys.
- After the online copy is erased, Cloudflare can still restore it for [7 days on the free plan](https://developers.cloudflare.com/d1/reference/time-travel/), for anyone with access to Daniel's Cloudflare account. The app must say so where it offers to erase.
- The export file isn't encrypted. The app says so where it is saved.
- Anyone who can unlock the phone can read the records in the app. <!-- verify -->
