"""anim_core.py — core animation math, rig model, FK, two-bone IK, clip baking.

Authoring model
---------------
Animations are authored as *world-rest delta rotations*: for each bone, an euler
triple (rx, ry, rz) in degrees describes a rotation applied in WORLD axes at the
character's rest pose (character stands upright facing +Z, so world axes are
anatomical: +X = character LEFT, +Y = up, +Z = forward).

    positive rx  -> pitch forward (top of bone tips toward +Z)
    positive ry  -> yaw left (turn toward character's left, +X side)
    positive rz  -> roll (top of bone tips toward +X = character's left)

The baker converts these into local quaternions relative to the parent's REST
world orientation, so poses are always expressed against the bind pose no matter
how deep the bone sits in the hierarchy.

IK: two-bone analytic solver with pole vectors, used for legs (foot planting)
and arms (weapon grips). IK targets are specified in world space (legs) or in a
chest-relative frame (arms).
"""
import json, math, sys, os

DEG = math.pi / 180.0

# ---------------------------------------------------------------- quaternions
def q_identity():
    return (0.0, 0.0, 0.0, 1.0)


def q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def q_conj(q):
    return (-q[0], -q[1], -q[2], q[3])


def q_norm(q):
    n = math.sqrt(sum(v * v for v in q))
    if n < 1e-12:
        return q_identity()
    return tuple(v / n for v in q)


def q_slerp(a, b, t):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b = tuple(-v for v in b)
        d = -d
    if d > 0.9995:
        return q_norm(tuple(x + (y - x) * t for x, y in zip(a, b)))
    th = math.acos(max(-1.0, min(1.0, d)))
    s = math.sin(th)
    wa = math.sin((1 - t) * th) / s
    wb = math.sin(t * th) / s
    return q_norm(tuple(wa * x + wb * y for x, y in zip(a, b)))


def q_from_euler_deg(rx, ry, rz):
    """XYZ order (applied X then Y then Z as intrinsic? -> extrinsic X,Y,Z)."""
    x = (rx * DEG) / 2
    y = (ry * DEG) / 2
    z = (rz * DEG) / 2
    cx, sx = math.cos(x), math.sin(x)
    cy, sy = math.cos(y), math.sin(y)
    cz, sz = math.cos(z), math.sin(z)
    # R = Rz * Ry * Rx (extrinsic X first)
    qw = cx * cy * cz + sx * sy * sz
    qx = sx * cy * cz - cx * sy * sz
    qy = cx * sy * cz + sx * cy * sz
    qz = cx * cy * sz - sx * sy * cz
    return q_norm((qx, qy, qz, qw))


def q_from_axis_angle(axis, angle):
    x, y, z = axis
    n = math.sqrt(x * x + y * y + z * z)
    if n < 1e-12:
        return q_identity()
    x, y, z = x / n, y / n, z / n
    s = math.sin(angle / 2)
    return (x * s, y * s, z * s, math.cos(angle / 2))


def q_rotate(q, v):
    """Rotate vector v by quaternion q."""
    x, y, z, w = q
    u = (x, y, z)
    s = w
    du = u[0] * v[0] + u[1] * v[1] + u[2] * v[2]
    cu = (u[1] * v[2] - u[2] * v[1],
          u[2] * v[0] - u[0] * v[2],
          u[0] * v[1] - u[1] * v[0])
    uu = u[0] * u[0] + u[1] * u[1] + u[2] * u[2]
    return (2 * du * u[0] + (s * s - uu) * v[0] + 2 * s * cu[0],
            2 * du * u[1] + (s * s - uu) * v[1] + 2 * s * cu[1],
            2 * du * u[2] + (s * s - uu) * v[2] + 2 * s * cu[2])


def q_from_to(a, b):
    """Minimal rotation taking unit vector a to unit vector b."""
    d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    if d > 0.999999:
        return q_identity()
    if d < -0.999999:
        # 180 deg: any perpendicular axis
        axis = _perp(a)
        return q_from_axis_angle(axis, math.pi)
    axis = (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])
    return q_norm(axis + (1 + d,))


def _perp(v):
    ax, ay, az = abs(v[0]), abs(v[1]), abs(v[2])
    if ax <= ay and ax <= az:
        p = (1.0, 0.0, 0.0)
    elif ay <= az:
        p = (0.0, 1.0, 0.0)
    else:
        p = (0.0, 0.0, 1.0)
    c = (v[1] * p[2] - v[2] * p[1], v[2] * p[0] - v[0] * p[2], v[0] * p[1] - v[1] * p[0])
    n = math.sqrt(sum(x * x for x in c))
    return (c[0] / n, c[1] / n, c[2] / n)


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_len(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def v_norm(a):
    n = v_len(a)
    if n < 1e-12:
        return (0.0, 0.0, 0.0)
    return (a[0] / n, a[1] / n, a[2] / n)


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def v_lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def ease(t, kind='smooth'):
    t = max(0.0, min(1.0, t))
    if kind == 'linear':
        return t
    if kind == 'smooth':
        return t * t * (3 - 2 * t)
    if kind == 'in':
        return t * t
    if kind == 'out':
        return 1 - (1 - t) * (1 - t)
    if kind == 'in_out':
        return t * t * (3 - 2 * t) if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
    if kind == 'bounce_out':
        # simple ease with overshoot for impacts
        return 1 - (1 - t) ** 2 * math.cos(t * math.pi * 1.5)
    if kind == 'back_out':
        c1, c3 = 1.70158, 2.70158
        return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
    return t


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------- bones
BONE_SHORT = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
              'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand',
              'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand',
              'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase',
              'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase']
for _f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'):
    for _s in ('Left', 'Right'):
        for _j in (1, 2, 3):
            BONE_SHORT.append(f'{_s}Hand{_f}{_j}')

BONE_SHORT = [b for b in BONE_SHORT]  # 52

MASK_UPPER = ['Spine1', 'Spine2', 'Neck', 'Head',
              'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand',
              'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand'] + \
             [b for b in BONE_SHORT if 'Hand' in b and b not in
              ('LeftHand', 'RightHand')]
MASK_LOWER = ['Hips', 'Spine'] + \
             ['LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase',
              'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase']
MASK_FULL = list(BONE_SHORT)
MASK_UPPER_FULL_SPINE = ['Spine', 'Spine1', 'Spine2', 'Neck', 'Head'] + \
    [b for b in MASK_UPPER if b not in ('Spine1', 'Spine2', 'Neck', 'Head')]


class Rig:
    """Skeleton rest model + authoring conversions."""

    def __init__(self, glb_path='assets/characters/army3.glb'):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from glb import load_glb
        self.gltf, self.bin_chunk = load_glb(glb_path)
        nodes = self.gltf['nodes']
        skin = self.gltf['skins'][0]
        self.nodes = nodes
        self.parent = {}
        for i, n in enumerate(nodes):
            for c in n.get('children', []):
                self.parent[c] = i
        self.joints = list(skin['joints'])
        self.short_to_full = {nodes[j]['name'].split(':')[-1]: nodes[j]['name']
                              for j in self.joints}
        self.full_to_idx = {nodes[j]['name']: j for j in self.joints}
        self.idx_by_short = {nodes[j]['name'].split(':')[-1]: j for j in self.joints}

        # rest local transforms
        self.rest_local_q = {}
        self.rest_local_t = {}
        for s in BONE_SHORT:
            j = self.idx_by_short[s]
            n = nodes[j]
            self.rest_local_q[s] = tuple(n.get('rotation', [0, 0, 0, 1]))
            self.rest_local_t[s] = tuple(n.get('translation', [0, 0, 0]))
            assert s in self.short_to_full, s

        # rest world quats/positions
        self.rest_world_q = {}
        self.rest_world_p = {}
        for s in BONE_SHORT:
            q, p = self._world_rest(s)
            self.rest_world_q[s] = q
            self.rest_world_p[s] = p

        # parent short name (within skeleton; Hips -> None)
        self.parent_short = {}
        for s in BONE_SHORT:
            j = self.idx_by_short[s]
            pj = self.parent.get(j)
            self.parent_short[s] = (nodes[pj]['name'].split(':')[-1]
                                    if pj is not None and nodes[pj]['name'] in self.full_to_idx
                                    else None)

        # primary child (bone length)
        children = {}
        for i, n in enumerate(nodes):
            for c in n.get('children', []):
                children.setdefault(i, []).append(c)
        self.bone_len = {}
        self.child_short = {}
        for s in BONE_SHORT:
            j = self.idx_by_short[s]
            ch = [c for c in children.get(j, [])
                  if nodes[c]['name'] in self.full_to_idx
                  and nodes[c]['name'].split(':')[-1] in BONE_SHORT]
            if ch:
                c = ch[0]
                cs = nodes[c]['name'].split(':')[-1]
                self.child_short[s] = cs
                self.bone_len[s] = math.dist(self.rest_world_p[s], self.rest_world_p[cs])

        # rest world parent quats (for authoring conversion)
        self.rest_parent_q = {}
        for s in BONE_SHORT:
            ps = self.parent_short[s]
            self.rest_parent_q[s] = self.rest_world_q[ps] if ps else q_identity()

    def _world_rest(self, short):
        j = self.idx_by_short[short]
        idx_chain = []
        while j is not None:
            idx_chain.append(j)
            j = self.parent.get(j)
        q = q_identity()
        p = (0.0, 0.0, 0.0)
        for idx in reversed(idx_chain):
            n = self.nodes[idx]
            lt = tuple(n.get('translation', [0, 0, 0]))
            lr = tuple(n.get('rotation', [0, 0, 0, 1]))
            rp = q_rotate(q, lt)
            p = v_add(p, rp)
            q = q_mul(q, lr)
        return q, p

    # -------- authoring conversion -------------------------------------
    def local_from_delta(self, short, euler_deg):
        """world-rest delta euler (deg) -> local quaternion for this bone."""
        D = q_from_euler_deg(*euler_deg)
        qp = self.rest_parent_q[short]
        ql = self.rest_local_q[short]
        return q_norm(q_mul(q_mul(q_conj(qp), D), q_mul(qp, ql)))

    def delta_from_local(self, short, local_q):
        """inverse of local_from_delta (for additive baking)."""
        qp = self.rest_parent_q[short]
        ql = self.rest_local_q[short]
        D = q_mul(q_mul(qp, local_q), q_conj(q_mul(qp, ql)))
        return D  # world-space delta quat


# ------------------------------------------------------------------- pose ops
class Pose:
    """A single authored pose: world-rest euler deltas + hips offset + IK targets."""

    def __init__(self, joints=None, hips=(0, 0, 0), ik=None):
        self.joints = joints or {}     # short -> (rx, ry, rz) deg
        self.hips = hips               # world offset meters
        self.ik = ik or {}             # name -> dict(target=..., pole=..., frame='world'|'chest')

    def merged(self, other):
        j = dict(self.joints)
        j.update(other.joints)
        h = other.hips if other.hips != (0, 0, 0) else self.hips
        ik = dict(self.ik)
        ik.update(other.ik)
        return Pose(j, h, ik)


def _as_quat(v):
    """euler (3) or quat (4) -> quat."""
    if v is None:
        return None
    if len(v) == 4:
        return tuple(v)
    return q_from_euler_deg(*v)


def pose_to_quat(pose: Pose) -> 'PoseQuat':
    joints = {b: q_from_euler_deg(*e) for b, e in pose.joints.items()}
    ik = {}
    for k, spec in pose.ik.items():
        s = dict(spec)
        if 'hand_orient' in s:
            s['hand_orient'] = _as_quat(s['hand_orient'])
        ik[k] = s
    return PoseQuat(joints, pose.hips, ik)


def lerp_pose(a, b, t, ease_kind='smooth'):
    """Interpolate two authored poses (euler deltas slerped in world-delta space)."""
    t = ease(t, ease_kind)
    joints = {}
    keys = set(a.joints) | set(b.joints)
    for k in keys:
        ea = a.joints.get(k, (0, 0, 0))
        eb = b.joints.get(k, (0, 0, 0))
        qa = q_from_euler_deg(*ea)
        qb = q_from_euler_deg(*eb)
        joints[k] = q_slerp(qa, qb, t)
    hips = v_lerp(a.hips, b.hips, t)
    ik = {}
    for k in set(a.ik) | set(b.ik):
        ia = a.ik.get(k)
        ib = b.ik.get(k)
        if ia and ib and ia.get('frame') == ib.get('frame'):
            spec = {'target': v_lerp(ia['target'], ib['target'], t),
                    'pole': v_lerp(ia.get('pole', (0, 0, 1)),
                                   ib.get('pole', (0, 0, 1)), t),
                    'frame': ia['frame']}
            if 'hand_orient' in ia or 'hand_orient' in ib:
                qa = _as_quat(ia.get('hand_orient'))
                qb = _as_quat(ib.get('hand_orient'))
                spec['hand_orient'] = q_slerp(qa, qb, t) if qa and qb else (qa or qb)
            ik[k] = spec
        elif ia:
            s = dict(ia)
            if 'hand_orient' in s:
                s['hand_orient'] = _as_quat(s['hand_orient'])
            ik[k] = s
        else:
            s = dict(ib)
            if 'hand_orient' in s:
                s['hand_orient'] = _as_quat(s['hand_orient'])
            ik[k] = s
    return PoseQuat(joints, hips, ik)


class PoseQuat:
    """Pose whose joints are already world-delta quaternions."""

    def __init__(self, joints=None, hips=(0, 0, 0), ik=None):
        self.joints = joints or {}
        self.hips = hips
        self.ik = ik or {}


# ------------------------------------------------------------------- FK / IK
class SkeletonState:
    """Per-frame evaluated skeleton: local quats + world transforms."""

    def __init__(self, rig: Rig):
        self.rig = rig
        self.local_q = {b: rig.rest_local_q[b] for b in BONE_SHORT}
        self.hips_offset = (0.0, 0.0, 0.0)
        self.world_q = {}
        self.world_p = {}

    def apply_pose(self, pose):
        """Apply an authored (euler) Pose: convert, set local quats, set hips."""
        pq = pose_to_quat(pose)
        self.apply_delta_quats(pq)
        return pq

    def apply_delta_quats(self, pose: PoseQuat):
        for b, qd in pose.joints.items():
            qp = self.rig.rest_parent_q[b]
            ql = self.rig.rest_local_q[b]
            self.local_q[b] = q_norm(q_mul(q_mul(q_conj(qp), qd), q_mul(qp, ql)))
        self.hips_offset = pose.hips

    def fk(self):
        """Compute world transforms for all bones."""
        rig = self.rig
        # process in hierarchy order
        order = self._hierarchy_order()
        self.world_q = {}
        self.world_p = {}
        for s in order:
            ps = rig.parent_short[s]
            if ps is None:
                pq, pp = q_identity(), (0.0, 0.0, 0.0)
            else:
                pq, pp = self.world_q[ps], self.world_p[ps]
            lt = rig.rest_local_t[s]
            if s == 'Hips':
                lt = v_add(lt, self.hips_offset)
            rp = q_rotate(pq, lt)
            self.world_p[s] = v_add(pp, rp)
            self.world_q[s] = q_mul(pq, self.local_q[s])
        return self.world_q, self.world_p

    def _hierarchy_order(self):
        rig = self.rig
        order = []
        seen = set()

        def visit(s):
            if s in seen:
                return
            ps = rig.parent_short[s]
            if ps and ps in BONE_SHORT:
                visit(ps)
            seen.add(s)
            order.append(s)

        for b in BONE_SHORT:
            visit(b)
        return order

    def solve_ik(self, ik_name, target, pole, frame='world', hand_orient=None):
        """Two-bone IK. Chains: leg_l/r (hip->knee->ankle), arm_l/r (shoulder->elbow->wrist)."""
        chains = {
            'leg_l': ('LeftUpLeg', 'LeftLeg', 'LeftFoot'),
            'leg_r': ('RightUpLeg', 'RightLeg', 'RightFoot'),
            'arm_l': ('LeftArm', 'LeftForeArm', 'LeftHand'),
            'arm_r': ('RightArm', 'RightForeArm', 'RightHand'),
        }
        b1, b2, b3 = chains[ik_name]
        rig = self.rig
        if frame == 'chest':
            # target relative to Spine2 world position, world axes at rest orientation
            chest_p = self.world_p['Spine2']
            target = v_add(chest_p, target)
        p1 = self.world_p[b1]
        l1 = rig.bone_len[b1]
        l2 = rig.bone_len[b2]
        d_vec = v_sub(target, p1)
        d = v_len(d_vec)
        max_reach = (l1 + l2) * 0.998
        min_reach = abs(l1 - l2) + 0.02
        if d < 1e-6:
            d_vec = (0, -1, 0)
            d = 1e-6
        if d > max_reach:
            d_vec = v_scale(d_vec, max_reach / d)
            d = max_reach
        if d < min_reach:
            d_vec = v_scale(d_vec, min_reach / d)
            d = min_reach
        dirn = v_norm(d_vec)
        pole_v = v_sub(pole, v_scale(dirn, v_dot(pole, dirn)))
        if v_len(pole_v) < 1e-6:
            pole_v = _perp(dirn)
        pole_v = v_norm(pole_v)
        cos_a = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
        cos_a = max(-1.0, min(1.0, cos_a))
        sin_a = math.sqrt(max(0.0, 1 - cos_a * cos_a))
        knee = v_add(p1, v_add(v_scale(dirn, l1 * cos_a), v_scale(pole_v, l1 * sin_a)))
        ankle = v_add(p1, d_vec)

        # bone1 world orientation: swing rest-in-current-parent dir to knee dir
        def aim_bone(bone, p_from, p_to):
            ps = rig.parent_short[bone]
            if ps:
                pq = self.world_q[ps]
            else:
                pq = q_identity()
            q_ref = q_mul(pq, rig.rest_local_q[bone])
            rest_dir = q_rotate(q_ref, (0, 1, 0))
            want = v_norm(v_sub(p_to, p_from))
            S = q_from_to(rest_dir, want)
            q_new = q_norm(q_mul(S, q_ref))
            self.local_q[bone] = q_norm(q_mul(q_conj(pq), q_new))
            self.world_q[bone] = q_new
            return q_new

        q1 = aim_bone(b1, p1, knee)
        p2 = v_add(p1, q_rotate(q1, (0, rig.bone_len[b1], 0)))
        self.world_p[b2] = p2
        q2 = aim_bone(b2, p2, ankle)
        p3 = v_add(p2, q_rotate(q2, (0, rig.bone_len[b2], 0)))
        self.world_p[b3] = p3
        if hand_orient is not None and b3 in ('LeftHand', 'RightHand'):
            # hand orientation authored as world-rest delta applied on top of aim
            pq = self.world_q[rig.parent_short[b3]]
            ql = rig.rest_local_q[b3]
            base = q_mul(pq, ql)
            q_new = q_norm(q_mul(hand_orient, base))
            self.local_q[b3] = q_norm(q_mul(q_conj(pq), q_new))
            self.world_q[b3] = q_new
            self.world_p[b3] = p3


# ------------------------------------------------------------------ clip bake
class ClipBuilder:
    """Accumulates evaluated frames and writes glTF animation samplers."""

    def __init__(self, rig: Rig, name, duration, fps=30, loop=True,
                 mask=MASK_FULL, additive=False):
        self.rig = rig
        self.name = name
        self.duration = duration
        self.fps = fps
        self.loop = loop
        self.mask = list(mask)
        self.additive = additive
        self.frames = []   # (t, dict bone->local_q, hips_offset)

    def add_frame(self, t, local_q, hips_offset):
        self.frames.append((t, dict(local_q), hips_offset))

    # --- glTF export ---------------------------------------------------
    def build_gltf(self, gltf, bin_data, node_index_by_short):
        """Append animation entry to gltf dict; bin_data is a bytearray."""
        import struct
        times = []
        rot_tracks = {}   # bone -> list of (t, quat)
        trans_tracks = {}  # hips only
        for t, lq, off in self.frames:
            times.append(t)
            for b in self.mask:
                if b in lq:
                    rot_tracks.setdefault(b, []).append((t, lq[b]))
            trans_tracks.setdefault('Hips', []).append((t, off))

        # keyframe reduction: chord-deviation greedy. A key is dropped only if
        # it lies within epsilon of the straight line (in time) between the last
        # kept key and its successor — this preserves slowly curving motion
        # (which a last-kept comparison would collapse into error-prone chords)
        # while collapsing static and perfectly linear segments completely.
        def reduce(keys, eps_ang_deg=0.45):
            if len(keys) <= 2:
                return keys
            eps = math.radians(eps_ang_deg)
            out = [keys[0]]
            i = 1
            while i < len(keys) - 1:
                t0, q0 = out[-1]
                t1, q1 = keys[i + 1]
                ti, qi = keys[i]
                u = 0.0 if t1 <= t0 else (ti - t0) / (t1 - t0)
                ql = q_slerp(q0, q1, u)
                dot = abs(sum(a * b for a, b in zip(qi, ql)))
                dev = 2 * math.acos(max(-1.0, min(1.0, dot)))
                if dev < eps:
                    i += 1          # drop: on the chord to the next key
                else:
                    out.append(keys[i])
                    i += 1
            if out[-1][0] != keys[-1][0]:
                out.append(keys[-1])
            else:
                out[-1] = keys[-1]
            return out

        def reduce_trans(keys, eps_pos=0.0006):
            if len(keys) <= 2:
                return keys
            out = [keys[0]]
            i = 1
            while i < len(keys) - 1:
                t0, p0 = out[-1]
                t1, p1 = keys[i + 1]
                ti, pi = keys[i]
                u = 0.0 if t1 <= t0 else (ti - t0) / (t1 - t0)
                pl = v_lerp(p0, p1, u)
                if v_len(v_sub(pi, pl)) < eps_pos:
                    i += 1
                else:
                    out.append(keys[i])
                    i += 1
            if out[-1][0] != keys[-1][0]:
                out.append(keys[-1])
            else:
                out[-1] = keys[-1]
            return out

        channels = []
        samplers = []

        def add_sampler(times_list, values, path, node_short, ctype, atype):
            t_acc = _write(gltf, bin_data, times_list, 5126, 'SCALAR')
            v_acc = _write(gltf, bin_data, values, ctype, atype)
            samplers.append({'input': t_acc, 'output': v_acc, 'interpolation': 'LINEAR'})
            channels.append({'sampler': len(samplers) - 1,
                             'target': {'node': node_index_by_short[node_short], 'path': path}})

        # rotation tracks
        for b, keys in rot_tracks.items():
            keys = reduce(keys)
            tl = [k[0] for k in keys]
            if self.additive:
                # store delta from rest local rotation (identity = no change)
                qr = self.rig.rest_local_q[b]
                vl = [list(q_norm(q_mul(q, q_conj(qr)))) for _, q in keys]
            else:
                vl = [list(q) for _, q in keys]
            add_sampler(tl, vl, 'rotation', b, 5126, 'VEC4')
        # hips translation (always include if in mask): glTF wants ABSOLUTE
        # local translation for normal clips; ADDITIVE clips store the offset
        # alone so the runtime can add it on top of the base layer (writing
        # rest+off here would jump the blended pelvis by the rest height).
        if 'Hips' in self.mask:
            keys = reduce_trans(trans_tracks['Hips'])
            tl = [k[0] for k in keys]
            if self.additive:
                vl = [[o[0], o[1], o[2]] for _, o in keys]
            else:
                rt = self.rig.rest_local_t['Hips']
                vl = [[rt[0] + o[0], rt[1] + o[1], rt[2] + o[2]]
                      for _, o in keys]
            add_sampler(tl, vl, 'translation', 'Hips', 5126, 'VEC3')

        anim = {'name': self.name, 'channels': channels, 'samplers': samplers}
        gltf.setdefault('animations', []).append(anim)
        return anim


def _write(gltf, bin_data, values, ctype, atype):
    import struct
    fmt = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'i', 5126: 'f'}[ctype]
    ncomp = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[atype]
    while len(bin_data) % 4:
        bin_data.append(0)
    off = len(bin_data)
    for row in values:
        if ncomp == 1:
            row = (row,)
        bin_data.extend(struct.pack('<' + fmt * ncomp, *row))
    bv = {'buffer': 0, 'byteOffset': off, 'byteLength': len(bin_data) - off}
    gltf_bv = gltf.setdefault('bufferViews', [])
    gltf_bv.append(bv)
    acc = {'bufferView': len(gltf_bv) - 1, 'componentType': ctype,
           'count': len(values), 'type': atype}
    if ctype == 5126 and atype == 'SCALAR':
        acc['min'] = [min(values)]
        acc['max'] = [max(values)]
    gltf.setdefault('accessors', []).append(acc)
    return len(gltf['accessors']) - 1


def bake_clip(rig, evaluator, name, duration, fps=30, loop=True, mask=MASK_FULL,
              additive=False, events=None):
    """Evaluate `evaluator(t01, state)` for each frame.

    Frame times are uniform over the exact duration so t_n == duration exactly
    (loop clips therefore wrap seamlessly: frame at duration == frame at 0).
    Returns list of (t, local_q dict, hips offset).
    """
    n = max(2, int(round(duration * fps)))
    frames = []
    for i in range(n + 1):
        t01 = i / n
        t = i * duration / n
        st = SkeletonState(rig)
        evaluator(t01, st)
        st.fk()
        frames.append((round(t, 5), dict(st.local_q), st.hips_offset))
    return frames
