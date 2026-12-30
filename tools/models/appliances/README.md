# Appliance models

Scripts that build the refrigerator, dishwasher, oven, washer, dryer and water filter pitcher in `content/appliances/`.
All shapes and textures are original work made by these scripts. The designs are generic, with no real brand.

- Build one: `pip install bpy==5.3.1 pillow`, then `python3 tools/models/appliances/build.py washer`.
  Add `--draft` for a quicker, rougher build. A full build takes a few minutes.
- `kitchen.py`, `laundry.py`, `pitcher.py`: the appliances. `kit.py`: shapes, materials, shadow baking. `glb.py`: opening animations and checks.
- The build stops if a model breaks a rule in `docs/MODELS.md` (names, see-through parts, size).
- `upkeep.json` is written by hand and is not touched by the build. A task has a suggested interval only where a manufacturer gives a fixed one; the rest are blank on purpose.
- Part ids are permanent once released: saved records point to them.
- Sources disagree on the dishwasher filter: LG says weekly, KitchenAid monthly, Whirlpool every three to six months. Monthly was chosen as the middle.
