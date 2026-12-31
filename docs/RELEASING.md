# Releasing a new version

People install the app from GitHub Releases and update by installing the next file over it. Three things make that work, and must never change:
- The app id, `app.repairs`.
- The signing key (docs/SECURITY.md). Its certificate's SHA-256 is `775079242a39b2ba895f27b5a494f362ed30588aedc34e69499356b15d17c2bb`.
- The file name, `repairs-maintenance.apk`. The link `releases/latest/download/repairs-maintenance.apk` in README.md depends on it.

## Steps
1. On `main`, raise `versionCode` by one or more and set `versionName` in `app/build.gradle.kts`. Never reuse a code that anyone has installed, from any branch.
2. Build from the merged commit with the signing key (CLAUDE.md, "Build").
3. Check the file:
   - `apksigner verify --print-certs` shows the SHA-256 above, and `aapt2 dump badging` shows the new version code.
   - Nothing private is inside: search it for the sync address, email addresses and names.
4. Test the update on a phone or simulated phone: install the previous release, save records of every kind, then `adb install -r` the new file. Export a backup before and after, and compare them.
5. Publish a release tagged `v<versionName>` on that commit, marked as latest, with the file attached as `repairs-maintenance.apk`. The notes say what changed, which phones it runs on, what wasn't tested, and to install over the old version without uninstalling.
6. Download the file from the public link and compare its SHA-256 with the one built.
