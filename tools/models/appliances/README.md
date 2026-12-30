# Appliance models

Scripts that build the refrigerator, dishwasher, oven, washer and dryer in `content/appliances/`.
All shapes and textures are original work made by these scripts. The designs are generic, with no real brand.

- Build one: `pip install bpy==5.3.1 pillow`, then `python3 tools/models/appliances/build.py washer`.
  Add `--draft` for a quicker, rougher build. A full build takes a few minutes.
- `kitchen.py`, `laundry.py`: the appliances. `kit.py`: shapes, materials, shadow baking. `glb.py`: opening animations and checks.
- The build stops if a model breaks a rule in `docs/MODELS.md` (names, see-through parts, size).
- `upkeep.json` is written by hand and is not touched by the build. It has no suggested intervals yet, because none has been sourced.
- Part ids are permanent once released: saved records point to them.
