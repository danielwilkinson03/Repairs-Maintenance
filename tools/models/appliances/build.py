"""Build one appliance: python3 tools/models/appliances/build.py <id> [--draft] [--previews DIR]

Writes content/appliances/<id>/model.glb and model.json. Needs `pip install bpy==5.3.1`.
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import glb  # noqa: E402
import kit  # noqa: E402
import kitchen  # noqa: E402
import laundry  # noqa: E402
import pitcher  # noqa: E402

BUILD = {'refrigerator': kitchen.refrigerator, 'dishwasher': kitchen.dishwasher, 'oven': kitchen.oven,
         'washer': laundry.washer, 'dryer': laundry.dryer,
         'water_filter_pitcher': pitcher.water_filter_pitcher}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('model', choices=BUILD)
    ap.add_argument('--draft', action='store_true', help='small, quick shadow map')
    ap.add_argument('--out', default=os.path.join(HERE, '../../../content/appliances'))
    ap.add_argument('--work', default='/tmp/appliance-models')
    a = ap.parse_args()
    work = os.path.join(a.work, a.model)
    kit.reset(work)
    slug, title, views = BUILD[a.model]()
    objs = kit.finish()
    ao = os.path.join(work, 'ao.png')
    kit.bake_ao(objs, ao, 1024 if a.draft else 1536, 8 if a.draft else 16)
    from PIL import Image, ImageFilter
    Image.open(ao).convert('L').filter(ImageFilter.GaussianBlur(.9)).convert('RGB').save(
        ao[:-3] + 'jpg', quality=85)
    raw = os.path.join(work, 'raw.glb')
    bpy.ops.export_scene.gltf(filepath=raw, export_format='GLB', export_yup=True, export_apply=False,
                              export_animations=False, export_cameras=False, export_lights=False,
                              export_image_format='AUTO', export_unused_textures=False,
                              export_tangents=False, export_extras=False)
    doc, blob = glb.read(raw)
    glb.add_ao(doc, blob, ao[:-3] + 'jpg')
    glb.add_openings(doc, blob, kit.openings())
    out = os.path.join(a.out, slug)
    os.makedirs(out, exist_ok=True)
    info = kit.model_json(slug, title, views)
    done = os.path.join(work, 'model.glb')
    glb.write(done, doc, blob)
    glb.check(doc, os.path.getsize(done), info)     # a bad build must not replace a good model
    path = os.path.join(out, 'model.glb')
    shutil.copyfile(done, path)
    with open(os.path.join(out, 'model.json'), 'w') as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print(f'{slug}: {glb.triangles(doc):,} triangles, {os.path.getsize(path) / 1e6:.1f} MB, '
          f'{len(doc["materials"])} materials')


if __name__ == '__main__':
    main()
