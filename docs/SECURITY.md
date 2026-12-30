# Security principles

## Who uses it and where it runs
Daniel, on his own Android phone. No accounts and no server; records stay on the phone.
The source code is public, so anyone can read everything in this repo, including its history.

## What matters most
1. Private information never reaches the public repo.
2. Records in the app (home, vehicle, appointments) stay private.
3. Saved records are not lost.
4. A missed or wrong due date never hides a safety problem.

## What could go wrong, and the rule for each
- **Private details published:** use made-up data in code, tests, screenshots, and commit messages. Check the full diff for personal details before every push.
- **Signing key published:** keep signing keys and their passwords out of the repo and out of build logs. The app's key is in the project's private files under `signing/`. Every build Daniel installs must use it: Android refuses an update signed with another key, and uninstalling first would erase his records.
- **Records leave the phone:** do not send them over the network or write them to logs. Android's cloud backup is turned off for the app (`data_extraction_rules.xml`). Moving directly to a new phone by cable or Wi-Fi is allowed.
- **Too much access:** request only the Android permissions a shipped feature uses. Notifications are expected; contacts and location are not.
- **Records lost in an update:** test every saved-data change against data in the previous format.
- **Wrong intervals:** built-in intervals for brakes, tires, gas, and electrical items come from a manufacturer or official source.
- **A bad dependency:** pin versions, and add a library only when it saves substantial work.
- **Build automation misused:** give workflows read-only permission unless a step needs more, and never print secrets.

## Accepted risks
- The export file isn't encrypted. The app says so where it is saved.
- Anyone who can unlock the phone can read the records in the app. <!-- verify -->
