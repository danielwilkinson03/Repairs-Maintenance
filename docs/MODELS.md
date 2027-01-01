# Model and upkeep content rules

How to add something the app can show to everyone: a car, a house, an appliance, a person.
A model of someone's own item, built by Claude in a chat, is never added here. It is saved with that person's records (docs/CONNECTOR.md, "Models built by Claude").
Adding content never needs a change to app code or to another category's files.

## Where files go
One folder per model:

```
content/<category>/<model-id>/
  model.glb      the 3D model
  model.json     part names, covers, camera views, credits
  upkeep.json    what to track on each part, with sources
tools/models/<category>/    scripts that build the model, if any
```

`<category>` is exactly one of `vehicles`, `home`, `appliances`, `people`.
`<model-id>` is lower_snake_case and never changes after release, because saved records point to it. For the same reason, never remove a released model or task.
The build packs everything in `content/` into the app, and a test checks every folder against this page.
Do not add other files to `content/`. Keep source textures and `.blend` files out of the repo.

## model.glb
- One self-contained binary glTF 2.0 file. Metres, Y up, front facing +Z, origin at ground centre.
- **Tappable part:** a node named `part_<part_id>`, for example `part_tire_front_left`. It can hold its own mesh, or be a parent of several meshes; everything under it belongs to that part. Parts do not nest inside other parts.
- **Cover:** a node named `cover_<cover_id>` (hood, door, wall, roof) that hides parts. The app fades it to see-through glass, or opens it if there is an animation (below). A part may sit under a cover node, for example a shelf bin on a fridge door; it moves with the cover but does not fade.
- **Cover inside a part:** a part may contain a cover, for example `part_siding` holding `cover_back_wall`. That section is tinted and tappable as the part, and fades like any cover. In short, a mesh fades with the nearest cover above it, unless a part sits between them.
- **Everything else:** any name that starts with `body_`. Not tappable.
- `<part_id>` and `<cover_id>` are lower_snake_case and never change after release.
- **Opening covers:** put the cover node's origin on its hinge or slide and add a glTF animation named `open_<cover_id>`, closed at 0 seconds and fully open at its end (about 0.6 s). Without one, the cover fades instead.
- Status color is a tinted coat drawn over the part, so textures stay visible and parts may share materials.
- Tappable parts must be opaque. Alpha-masked or blended surfaces (hair cards, glass) can only be `body_` or `cover_`, because the coat ignores transparency.
- Materials: metallic-roughness PBR. Clearcoat is supported. For glass use alpha blend, not transmission.
- No skins or morph targets (apply the pose first), no lights or cameras in the file.
- No Draco, meshopt, KTX2 or WebP. Embed textures as JPEG or PNG.
- Limits: 200,000 triangles, 20 MB, 60 materials, textures up to 2048 px. Smaller is better: every file stays in the repo's history forever, so commit a model only when it is ready, not every draft.

## See and check a model
```
tools/preview/setup.sh                                                       (once)
python3 tools/preview/preview.py content/<category>/<model-id> --status      (writes preview.png)
./gradlew :core:test                                                         (checks every rule on this page)
```
The preview uses the app's own 3D engine, materials and lighting. `--help` lists the options, such as `--inside`, `--select <part>` and `--view <view>`.

## model.json
```json
{
  "id": "sample_bicycle",
  "name": "Bicycle",
  "tracksMileage": false,
  "parts": [
    { "id": "chain", "name": "Chain", "group": "Drivetrain", "hiddenBy": ["chain_guard"] }
  ],
  "covers": [ { "id": "chain_guard", "name": "Chain guard" } ],
  "views": [
    { "id": "drivetrain", "name": "Drivetrain", "target": [0.0, 0.3, -0.2], "distance": 1.2, "yaw": 90, "pitch": 10 }
  ],
  "credits": [
    { "title": "Bicycle model", "author": "Made for this project", "license": "Original work", "url": "", "retrieved": "2026-12-30" }
  ]
}
```
- `group`, `hiddenBy`, `covers` and `views` are optional. The app always has a whole-model view.
- `yaw` 0 looks at the front (+Z side); 90 looks at the +X side. `pitch` is degrees above level.
- A part's optional `"view": "<view id>"` is where the camera goes when that part is selected. Without it, a view with the same id as the part is used, and without that the app picks an angle. Give one to small parts, and to parts that can only be seen from a certain side.
- A part's optional `"onlyIf": "All-wheel drive only"` is for parts that only some versions have. The app lists them last under that heading, with no color, and leaves them out of its counts until something is logged on one of them.
- Views become buttons, except those with the same id as a part.
- An optional `"replacedBy": "<model id>"` stops a model being offered when adding something new, in favor of that one. It still opens for anyone who already added it. Both must have the same category, parts, tasks and credits.
- To rename a released model, list its old names in an optional `"formerNames": ["Old name"]`. Anything saved under an old name, because no name was typed when adding it, then takes the new one. So an old name can't be typed as a name either: pick ones nobody would want.
- `tracksMileage` turns on the mileage reading. Vehicles only.
- `credits` lists every outside model, texture or dataset used, including ones baked into another. Licenses must allow reuse in a public repo.

## upkeep.json
```json
{
  "tasks": [
    {
      "id": "replace_chain",
      "part": "chain",
      "name": "Replace chain",
      "action": "replace",
      "suggested": {
        "every": { "count": 12, "unit": "months" },
        "miles": 2000,
        "source": { "title": "Name of the page", "url": "https://…", "checked": "2026-12-30" }
      },
      "warnDays": 30,
      "professional": "Why a professional should do this",
      "batch": "chains"
    }
  ]
}
```
- `id` is unique in the file and never changes after release. A part can have several tasks. Every part has at least one.
- `action` is `replace`, `repair`, `service`, `inspect`, `clean` or `visit`.
- `suggested` is optional. Leave it out when no reliable source gives an interval; the app then asks Daniel to set one. **Never invent one.** It needs `every`, `miles` or both; with both, whichever comes first counts. `unit` is `days`, `weeks`, `months` or `years`.
- `professional` is required for gas, high voltage, structural, brake and airbag work.
- `warnDays` is optional: how early to warn. The app picks a sensible default from the interval.
- `batch` is optional: tasks that share it can be logged or booked together, such as four tires.
- People: routine dates only. No symptoms, diagnosis or treatment advice.

## samples/designs
Made-up examples of models built through the connector, for tests. `measures.json` holds what both the phone's and the connector's code must produce. `portable_generator.json` was modelled by eye from a picture of Poly Haven's [Portable Generator](https://polyhaven.com/a/portable_generator) (CC0) and contains none of its files.
