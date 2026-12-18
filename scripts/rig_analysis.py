"""Rig analysis: rest orientations, bone lengths, canonical bone map, coordinate system."""
import sys, json, math
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from glb import load_glb

gltf, bin_chunk = load_glb('assets/characters/army3.glb')
nodes = gltf['nodes']
skin = gltf['skins'][0]

parent = {}
for i, n in enumerate(nodes):
    for c in n.get('children', []):
        parent[c] = i


def q_mul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw*bx + ax*bw + ay*bz - az*by,
            aw*by - ax*bz + ay*bw + az*bx,
            aw*bz + ax*by - ay*bx + az*bw,
            aw*bw - ax*bx - ay*by - az*bz)


def q_conj(q):
    return (-q[0], -q[1], -q[2], q[3])


def rotate(q, v):
    """Rotate vector v by quaternion q."""
    x, y, z, w = q
    u = (x, y, z)
    s = w
    # v' = 2*dot(u,v)*u + (s*s - dot(u,u))*v + 2*s*cross(u,v)
    du = u[0]*v[0] + u[1]*v[1] + u[2]*v[2]
    cu = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
    uu = u[0]*u[0]+u[1]*u[1]+u[2]*u[2]
    return (2*du*u[0] + (s*s-uu)*v[0] + 2*s*cu[0],
            2*du*u[1] + (s*s-uu)*v[1] + 2*s*cu[1],
            2*du*u[2] + (s*s-uu)*v[2] + 2*s*cu[2])


def trs(t, r, s):
    x, y, z, w = r
    m = [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
         [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
         [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]
    for i in range(3):
        for j in range(3):
            m[i][j] *= s[j]
    return m, t


def mat_mul(A, B):
    R = [[sum(A[i][k]*B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    t = [sum(A[i][k]*B[k][3] if False else 0 for k in range(3)) for i in range(3)]
    t = [A[i][0]*B[0][3] + A[i][1]*B[1][3] + A[i][2]*B[2][3] + A[i][3] for i in range(3)]
    return R, t


def node_local(n):
    t = n.get('translation', [0, 0, 0])
    r = n.get('rotation', [0, 0, 0, 1])
    s = n.get('scale', [1, 1, 1])
    R, tt = trs(t, r, s)
    return R, [tt[0], tt[1], tt[2], 1.0]


def world_quat_pos(i):
    q = (0, 0, 0, 1); p = (0.0, 0.0, 0.0)
    chain = []
    j = i
    while j is not None:
        chain.append(j)
        j = parent.get(j)
    for idx in reversed(chain):
        n = nodes[idx]
        lt = n.get('translation', [0, 0, 0])
        lr = n.get('rotation', [0, 0, 0, 1])
        # p_new = q * lt + p ; q_new = q * lr
        rp = rotate(q, (lt[0], lt[1], lt[2]))
        p = (p[0]+rp[0], p[1]+rp[1], p[2]+rp[2])
        q = q_mul(q, lr)
    return q, p


print('=== ROOT NODE ===')
print('node0:', json.dumps({k: v for k, v in nodes[0].items() if k != 'children'}), 'children:', nodes[0].get('children'))
print('Hips node2:', json.dumps({k: v for k, v in nodes[2].items() if k != 'children'}))

print('\n=== JOINT REST WORLD ORIENTATION (quat) + bone axis ===')
joints = skin['joints']
name_to_idx = {}
for j in joints:
    name_to_idx[nodes[j]['name']] = j

analysis = {}
for j in joints:
    q, p = world_quat_pos(j)
    n = nodes[j]
    # local +Y axis in world = bone direction (children direction approx)
    y_axis = rotate(q, (0, 1, 0))
    x_axis = rotate(q, (1, 0, 0))
    z_axis = rotate(q, (0, 0, 1))
    analysis[n['name']] = {
        'idx': j,
        'parent': nodes[parent[j]]['name'] if j in parent else None,
        'local_translation': n.get('translation', [0, 0, 0]),
        'local_rotation': n.get('rotation', [0, 0, 0, 1]),
        'world_rotation': [round(v, 5) for v in q],
        'world_position': [round(v, 5) for v in p],
        'world_y_axis': [round(v, 4) for v in y_axis],
        'world_x_axis': [round(v, 4) for v in x_axis],
        'world_z_axis': [round(v, 4) for v in z_axis],
    }

for k in ['mott_var01:Hips', 'mott_var01:Spine', 'mott_var01:Spine2', 'mott_var01:Neck',
          'mott_var01:Head', 'mott_var01:LeftArm', 'mott_var01:LeftForeArm',
          'mott_var01:RightArm', 'mott_var01:LeftUpLeg', 'mott_var01:LeftLeg',
          'mott_var01:LeftFoot', 'mott_var01:RightFoot']:
    a = analysis[k]
    print(f"{k:32} q={a['world_rotation']} y={a['world_y_axis']} x={a['world_x_axis']} z={a['world_z_axis']}")

# bone lengths (distance to primary child)
print('\n=== BONE LENGTHS ===')
children = {}
for i, n in enumerate(nodes):
    for c in n.get('children', []):
        children.setdefault(i, []).append(c)
primary_child = {}
for j in joints:
    ch = [c for c in children.get(j, []) if c in joints]
    if ch:
        primary_child[j] = ch[0]

lengths = {}
for j in joints:
    if j in primary_child:
        _, pj = world_quat_pos(j)
        _, pc = world_quat_pos(primary_child[j])
        d = math.dist(pj, pc)
        lengths[nodes[j]['name']] = round(d, 4)
        print(f"{nodes[j]['name']:34} -> {nodes[primary_child[j]]['name']:34} {d:.4f}")

# canonical mapping
CANON = {
    'Hips': 'hips', 'Spine': 'spine_01', 'Spine1': 'spine_02', 'Spine2': 'spine_03',
    'Neck': 'neck', 'Head': 'head',
    'LeftShoulder': 'clavicle_l', 'LeftArm': 'upperarm_l', 'LeftForeArm': 'lowerarm_l', 'LeftHand': 'hand_l',
    'RightShoulder': 'clavicle_r', 'RightArm': 'upperarm_r', 'RightForeArm': 'lowerarm_r', 'RightHand': 'hand_r',
    'LeftUpLeg': 'thigh_l', 'LeftLeg': 'calf_l', 'LeftFoot': 'foot_l', 'LeftToeBase': 'toe_l',
    'RightUpLeg': 'thigh_r', 'RightLeg': 'calf_r', 'RightFoot': 'foot_r', 'RightToeBase': 'toe_r',
}
for f in ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky']:
    for side, sc in (('Left', 'l'), ('Right', 'r')):
        for jn in (1, 2, 3):
            CANON[f'{side}Hand{f}{jn}'] = f'{f.lower()}_{jn}_{sc}'

bone_map = {}
for name in analysis:
    short = name.split(':')[-1]
    bone_map[name] = CANON.get(short, None)

height = max(analysis[n]['world_position'][1] + 0.0 for n in analysis if 'Head' in n)
mesh_max_y = 1.859
report = {
    'source_file': 'army3.fbx',
    'character_id': 'mott_var01',
    'primary_playable_character': True,
    'coordinate_system': {'up': '+Y', 'forward': '+Z', 'right': '-X (world -X = character right? verify)', 'handedness': 'right'},
    'unit_scale': 'meters (1 unit = 1 m)',
    'character_height_m': round(mesh_max_y, 3),
    'joint_count': len(joints),
    'rest_pose': 'A-pose (arms angled ~50 deg below horizontal)',
    'bind_pose': 'identical to rest pose (skin bound at rest)',
    'finger_bones': 30,
    'spine_bones': ['Hips', 'Spine', 'Spine1', 'Spine2'],
    'neck_head_bones': ['Neck', 'Head'],
    'root_bone': 'mott_var01:Hips (under RootNode)',
    'bone_lengths': lengths,
    'canonical_bone_map': bone_map,
    'joint_rest': analysis,
}
with open('animation/skeleton_report.json', 'w') as f:
    json.dump(report, f, indent=1)
print('\nwrote animation/skeleton_report.json')
print('character right side check: RightArm world x =', analysis['mott_var01:RightArm']['world_position'][0])
