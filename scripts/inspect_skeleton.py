"""Inspect the rigged character GLB: hierarchy, transforms, mesh, materials, animations."""
import sys, json, math
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from glb import load_glb, read_accessor

path = sys.argv[1] if len(sys.argv) > 1 else 'assets/characters/army3.glb'
gltf, bin_chunk = load_glb(path)

print('=== ASSET ===')
print(json.dumps(gltf.get('asset', {}), indent=1))
print('extensions:', gltf.get('extensionsRequired'), gltf.get('extensionsUsed'))
print('\n=== SCENES/NODES ===')
nodes = gltf['nodes']
children = {}
parent = {}
for i, n in enumerate(nodes):
    for c in n.get('children', []):
        children.setdefault(i, []).append(c)
        parent[c] = i
roots = [i for i in range(len(nodes)) if i not in parent]
print('root nodes:', [(i, nodes[i].get('name')) for i in roots])
print('total nodes:', len(nodes))
skin = gltf.get('skins', [None])[0]
if skin:
    print('skin joints:', len(skin['joints']), 'name:', skin.get('name'))
    print('inverseBindMatrices accessor:', skin.get('inverseBindMatrices'))


def node_tr(n):
    t = n.get('translation', [0, 0, 0])
    r = n.get('rotation', [0, 0, 0, 1])
    s = n.get('scale', [1, 1, 1])
    return t, r, s


def world_of(i):
    # compose chain (manual 4x4 matrix math, no deps)
    def mat_mul(a, b):
        r = [[0] * 4 for _ in range(4)]
        for i2 in range(4):
            for j in range(4):
                r[i2][j] = sum(a[i2][k] * b[k][j] for k in range(4))
        return r

    def trs(t, r, s):
        x, y, z, w = r
        m = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        m[0][0] = 1 - 2 * (y * y + z * z); m[0][1] = 2 * (x * y - z * w); m[0][2] = 2 * (x * z + y * w)
        m[1][0] = 2 * (x * y + z * w); m[1][1] = 1 - 2 * (x * x + z * z); m[1][2] = 2 * (y * z - x * w)
        m[2][0] = 2 * (x * z - y * w); m[2][1] = 2 * (y * z + x * w); m[2][2] = 1 - 2 * (x * x + y * y)
        for i2 in range(3):
            for j in range(3):
                m[i2][j] *= s[j]
        m[0][3], m[1][3], m[2][3] = t
        return m

    chain = []
    j = i
    while j is not None:
        chain.append(j)
        j = parent.get(j)
    M = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    for idx in reversed(chain):
        t, r, s = node_tr(nodes[idx])
        M = mat_mul(M, trs(t, r, s))
    return M


def world_pos(i):
    M = world_of(i)
    return [M[0][3], M[1][3], M[2][3]]


if skin:
    print('\n=== BONES (world-space rest positions) ===')
    print(f"{'idx':>4} {'name':38} {'parent':30} {'worldPos':32} {'localT':24}")
    for j in skin['joints']:
        n = nodes[j]
        par = nodes[parent[j]].get('name', '-') if j in parent else '-ROOT-'
        wp = world_pos(j)
        lt = n.get('translation', [0, 0, 0])
        print(f"{j:>4} {str(n.get('name')):38} {str(par):30} "
              f"({wp[0]:6.3f},{wp[1]:6.3f},{wp[2]:6.3f})  ({lt[0]:6.3f},{lt[1]:6.3f},{lt[2]:6.3f})")

print('\n=== MESHES ===')
for m in gltf.get('meshes', []):
    print('mesh:', m.get('name'), 'primitives:', len(m['primitives']))
    for p in m['primitives']:
        attrs = {k: gltf['accessors'][v]['count'] for k, v in p['attributes'].items()}
        print('   attrs:', attrs, 'indices:', gltf['accessors'][p['indices']]['count'],
              'material:', p.get('material'), 'mode:', p.get('mode', 4))

print('\n=== MATERIALS ===')
for i, mat in enumerate(gltf.get('materials', [])):
    pbr = mat.get('pbrMetallicRoughness', {})
    base = pbr.get('baseColorTexture', {}).get('index')
    print(f"{i}: {mat.get('name')} baseTex={base} factor={pbr.get('baseColorFactor')} "
          f"doubleSided={mat.get('doubleSided')} alpha={mat.get('alphaMode')}")

print('\n=== IMAGES/TEXTURES ===')
for i, img in enumerate(gltf.get('images', [])):
    bv = gltf['bufferViews'][img['bufferView']]
    print(f"{i}: {img.get('name')} mime={img.get('mimeType')} bytes={bv['byteLength']}")

print('\n=== ANIMATIONS ===')
for a in gltf.get('animations', []):
    dur = 0.0
    for s in a['samplers']:
        tacc = gltf['accessors'][s['input']]
        dur = max(dur, tacc.get('max', [0])[0])
    print(f"anim: {a.get('name')} channels={len(a['channels'])} samplers={len(a['samplers'])} duration={dur:.3f}s")
    # show first few channel targets
    for c in a['channels'][:5]:
        tgt = c['target']
        print('   ->', tgt.get('path'), 'node', tgt.get('node'),
              nodes[tgt['node']].get('name'), 'interp', a['samplers'][c['sampler']].get('interpolation'))

# bounds
print('\n=== SKIN BOUNDS (approx from positions) ===')
for m in gltf.get('meshes', []):
    for p in m['primitives']:
        pos = read_accessor(gltf, bin_chunk, p['attributes']['POSITION'])
        xs = [v[0] for v in pos]; ys = [v[1] for v in pos]; zs = [v[2] for v in pos]
        print(f"mesh {m.get('name')}: X[{min(xs):.3f},{max(xs):.3f}] Y[{min(ys):.3f},{max(ys):.3f}] Z[{min(zs):.3f},{max(zs):.3f}]")
