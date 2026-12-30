"""Finish an exported GLB: shared shadow map, opening animations, and checks."""
import json
import math
import struct


def read(path):
    raw = open(path, 'rb').read()
    n = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + n])
    return doc, bytearray(raw[20 + n + 8:])


def write(path, doc, blob):
    blob += b'\0' * (-len(blob) % 4)
    doc['buffers'] = [{'byteLength': len(blob)}]
    j = json.dumps(doc, separators=(',', ':')).encode()
    j += b' ' * (-len(j) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(blob)))
        f.write(struct.pack('<I4s', len(j), b'JSON') + j)
        f.write(struct.pack('<I4s', len(blob), b'BIN\0') + bytes(blob))


def _view(doc, blob, data):
    blob += b'\0' * (-len(blob) % 4)
    doc['bufferViews'].append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(data)})
    blob += data
    return len(doc['bufferViews']) - 1


def _floats(doc, blob, rows, kind):
    flat = [v for r in rows for v in (r if isinstance(r, (list, tuple)) else [r])]
    a = {'bufferView': _view(doc, blob, struct.pack(f'<{len(flat)}f', *flat)),
         'componentType': 5126, 'count': len(rows), 'type': kind}
    if kind == 'SCALAR':
        a['min'], a['max'] = [min(flat)], [max(flat)]
    doc['accessors'].append(a)
    return len(doc['accessors']) - 1


def add_ao(doc, blob, jpg):
    doc.setdefault('images', []).append(
        {'name': 'ao', 'mimeType': 'image/jpeg', 'bufferView': _view(doc, blob, open(jpg, 'rb').read())})
    doc.setdefault('samplers', []).append({'magFilter': 9729, 'minFilter': 9987})
    doc.setdefault('textures', []).append(
        {'source': len(doc['images']) - 1, 'sampler': len(doc['samplers']) - 1})
    for m in doc['materials']:
        if m.get('alphaMode') != 'BLEND':
            m['occlusionTexture'] = {'index': len(doc['textures']) - 1, 'texCoord': 1, 'strength': .9}


def add_openings(doc, blob, openings, seconds=.6, steps=12):
    index = {n.get('name'): i for i, n in enumerate(doc['nodes'])}
    doc['animations'] = []
    for name, (kind, axis, amount) in openings.items():
        node = doc['nodes'][index[name]]
        assert node.get('rotation', [0, 0, 0, 1]) == [0, 0, 0, 1], name
        times, values = [], []
        for i in range(steps + 1):
            t = i / steps
            e = t * t * (3 - 2 * t)
            times.append(t * seconds)
            if kind == 'rotate':
                h = math.radians(amount) * e / 2
                values.append([v * math.sin(h) for v in axis] + [math.cos(h)])
            else:
                base = node.get('translation', [0, 0, 0])
                values.append([b + v * amount * e for b, v in zip(base, axis)])
        doc['animations'].append({
            'name': 'open_' + name.removeprefix('cover_'),
            'samplers': [{'input': _floats(doc, blob, times, 'SCALAR'), 'interpolation': 'LINEAR',
                          'output': _floats(doc, blob, values, 'VEC4' if kind == 'rotate' else 'VEC3')}],
            'channels': [{'sampler': 0, 'target': {
                'node': index[name], 'path': 'rotation' if kind == 'rotate' else 'translation'}}]})


def triangles(doc):
    uses = {}
    for n in doc['nodes']:
        if 'mesh' in n:
            uses[n['mesh']] = uses.get(n['mesh'], 0) + 1
    return sum(doc['accessors'][p['indices']]['count'] // 3 * uses.get(i, 0)
               for i, m in enumerate(doc['meshes']) for p in m['primitives'])


def check(doc, size, info):
    """Fail the build if the model breaks a rule in docs/MODELS.md."""
    names = [n.get('name', '') for n in doc['nodes']]
    assert len(set(names)) == len(names), 'duplicate node names'
    bad = [n for n in names if not n.startswith(('part_', 'cover_', 'body_'))]
    assert not bad, f'badly named nodes: {bad}'
    assert {'part_' + p['id'] for p in info['parts']} == {n for n in names if n.startswith('part_')}
    covers = {'cover_' + c['id'] for c in info['covers']}
    assert covers == {n for n in names if n.startswith('cover_')}
    assert {'open_' + c['id'] for c in info['covers']} == {a['name'] for a in doc['animations']}
    for p in info['parts']:
        assert all('cover_' + c in covers for c in p.get('hiddenBy', [])), p
    for n in doc['nodes']:
        if n['name'].startswith('part_'):
            assert not any(doc['nodes'][c]['name'].startswith('part_') for c in n.get('children', []))
            for q in doc['meshes'][n['mesh']]['primitives']:
                mode = doc['materials'][q['material']].get('alphaMode', 'OPAQUE')
                assert mode == 'OPAQUE', f"{n['name']} is see-through"
    assert triangles(doc) <= 200_000 and size <= 20e6 and len(doc['materials']) <= 60
