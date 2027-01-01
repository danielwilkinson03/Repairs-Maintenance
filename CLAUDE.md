# Repairs & Maintenance
An app with interactive models of cars, homes, appliances, and people. Selecting a part shows when it was last repaired, replaced, or serviced, and a green-to-red color shows how soon it is due.
Native Android app. Target device: Pixel 9 Pro.

## Commands
- Install: JDK 21 and the Android SDK (`ANDROID_HOME`, or `sdk.dir` in `local.properties`). Gradle fetches the rest.
- Build: `./gradlew :app:assembleRelease`, giving `app/build/outputs/apk/release/app-release.apk`. For a build anyone installs, set `RM_KEYSTORE_FILE` and `RM_KEYSTORE_PASSWORD` first (docs/SECURITY.md) and raise `versionCode`.
- Test: `./gradlew :core:test :app:testDebugUnitTest` (run before every commit)
- Run: `adb install -r <apk>` on the phone.
- See it working: `./gradlew :app:testDebugUnitTest --tests '*ScreenshotTest*'` draws the screens at Pixel 9 Pro size to `app/build/screenshots/`. Run `tools/preview/setup.sh` once before it, or the 3D area stays blank.
- See one model: `python3 tools/preview/preview.py content/<category>/<model-id> --status`
- Connector (run inside `connector/`): install `npm ci`, test `npm test`, run locally `npm run dev`.

## Layout
- `docs/PRODUCT.md`: what this is for and how to settle a product question. Read before adding or changing a feature.
- `connector/`: the Claude connector (Cloudflare Worker). `docs/CONNECTOR.md`: its status, hosting and setup.
- `docs/SECURITY.md`: what must stay safe. Read before touching saved data, permissions, sign-in, network code or build automation.
- `docs/RELEASING.md`: how to publish a new version that installs over the last one. Read before any release. `README.md` is for the people who install the app.
- `docs/MODELS.md`: rules for 3D models and upkeep content. Read before adding or changing anything in `content/`.
- `content/`: the models and their upkeep tasks, one folder each. Adding one needs no code change.
- `samples/`: a sample model for tests, offered in the app only until `content/` has a real one, and `designs/`, examples of models Claude builds through the connector.
- `core/`: plain Kotlin with no Android: due dates, colors, reminder rules, backup format, content checks, and the 3D shapes of models Claude builds (`DesignMesh.kt`, which `connector/src/mesh.ts` mirrors; change both together).
- `app/`: the Android app. `data/` saves records, `viewer/` draws models, `remind/` notifies, `sync/` keeps the online copy up to date, `ui/` is the screens.
- `tools/preview/`: draws a model on a computer with the app's 3D engine. `preview.cpp` mirrors `viewer/ModelScene.kt`; change both together. After editing `app/src/main/materials/`, run `tools/preview/setup.sh --update-app`.
- `tools/models/vehicles/`: scripts that build the car in `content/vehicles/`. Rebuild: `python3 suv.py --out <folder>`; it reuses parts from `sedan.py`, a second car that is not in the app (needs `bpy`, Blender's Python package). Check: `python3 check_tappable.py <folder>`.
- `tools/models/appliances/`: scripts that build the 3D models in `content/appliances/`. Read its README before changing a model.
- `tools/models/people/`: the script that builds the plain mannequins in `content/people/`. They have no skin tone, hair or clothing on purpose (Daniel's choice).

## Rules
- Every built-in service interval has a source and the date it was last checked.
- Status colors run from green (new or just done) to red (needs replacing or overdue). Always show the status in words too, never by color alone.
- The "people" models only track dates of routine upkeep. No diagnosis, symptoms, or treatment advice.
- Never invent a service interval, cost, part number, or health recommendation. If no source is found, leave the item out.
- All reads and changes of saved records go through `RecordsRepository`. Rows are never removed, only marked deleted, so they can sync.
- An app update must keep records the user already saved. Any change to the saved-data format ships with a migration and a test for it.
- After adding a library, add its license to `app/src/main/assets/licenses.txt`, which the app shows.
- Use only 3D models, images, and data whose license allows reuse. Record the source and license of each in the repo.
- Never commit secrets, API keys, or passwords. Use environment variables.
- This repo is public. Never commit personal or private information: real names other than Daniel's first name, email or home addresses, VINs, license plates, appointment or health details, or screenshots showing them. Use made-up sample data.
- Never commit signing keys (`*.jks`, `*.keystore`) or `local.properties`. List them in `.gitignore`.

## Keeping this file current
- When a change alters commands, layout, or rules, update this file in the same commit.
- Delete lines that reference files or commands that no longer exist.

## Owner
- Owner (Daniel) is not a developer. After any build or test, summarize in plain English: what ran, whether it passed, and anything he must check himself on the real device.
