# Building the duplex model

Makes `content/home/duplex/model.glb`. The building is a generic side-by-side duplex: the right-hand home and its systems are modelled in `house.py`, and the left-hand home is a reflection of its outside. Furniture, shrubs and most surface textures come from Poly Haven (CC0). `content/home/duplex/model.json` credits every one.

Needs Python 3.13. Work in a folder outside the repo:

```
python3 -m venv v && v/bin/pip install bpy==5.3.1 pillow==13.0.0 numpy==2.6.0
v/bin/python <repo>/tools/models/home/fetch_sources.py dl
v/bin/python <repo>/tools/models/home/make_textures.py dl/tex tx
v/bin/python <repo>/tools/models/home/build_house.py tx dl/models <repo>/content/home/duplex/model.glb
```

The last step takes about 4 minutes, mostly for contact shadows. Add `--no-ao` to skip them while trying things out.
`render_views.py` draws check pictures with Blender. The app's own preview tool is closer to what the phone shows.

After adding or renaming a part in `house.py`, change `model.json` to match.

`check_visible.py <model folder>` confirms that every part can really be seen when the app moves in on it. Run it after moving walls, parts or views.
