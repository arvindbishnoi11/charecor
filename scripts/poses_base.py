"""poses_base.py — foundational pose vocabulary and evaluator helpers.

All poses are authored against the rest pose of army3.glb:
  - character faces +Z, stands upright, A-pose arms
  - world +X = character LEFT, +Y up, +Z forward
  - joint values are world-rest delta euler degrees (see anim_core docstring)
  - IK targets: legs in world space, arms in chest space (relative to Spine2,
    world axes at rest) unless frame='world'
"""
import math
from anim_core import (Pose, PoseQuat, SkeletonState, lerp_pose, pose_to_quat,
                       v_add, v_sub, v_scale, v_norm, v_len, v_lerp, q_from_euler_deg,
                       q_slerp, q_mul, q_conj, q_norm, q_rotate, q_from_to, ease,
                       smoothstep, BONE_SHORT, MASK_FULL, MASK_UPPER, MASK_LOWER)

# ---------------------------------------------------------------- constants
REST_HIP_Y = 1.04787
ANKLE_H = 0.115          # rest ankle height (flat foot on ground)
HIP_HALF_W = 0.095       # lateral hip offset
CHEST_Y = 1.397          # Spine2 world y (rest)
GRIP = (-0.10, -0.20, 0.28)   # canonical right-hand grip, chest frame
                                 # (character right = -X, slightly down, forward)

# per-weapon support-hand offset from grip (chest frame) and ADS raise
WEAPON_HOLD = {
    #            support offset from grip (x,y,z)      ads offset (added at ADS)
    'Rifle':      {'support': (0.06, -0.03, 0.34), 'ads': (0.03, 0.17, -0.06), 'two': True},
    'SMG':        {'support': (0.05, -0.03, 0.24), 'ads': (0.03, 0.16, -0.05), 'two': True},
    'Shotgun':    {'support': (0.06, -0.03, 0.36), 'ads': (0.03, 0.17, -0.06), 'two': True},
    'Sniper':     {'support': (0.07, -0.03, 0.44), 'ads': (0.02, 0.20, -0.07), 'two': True},
    'Pistol':     {'support': None, 'ads': (0.04, 0.17, -0.03), 'two': False},
    'Dual_Pistol':{'support': None, 'ads': (0.04, 0.14, -0.03), 'two': False},
    'LMG':        {'support': (0.07, -0.05, 0.38), 'ads': (0.03, 0.16, -0.06), 'two': True},
    'Melee':      {'support': None, 'ads': (0.0, 0.0, 0.0), 'two': False},
    'Unarmed':    {'support': None, 'ads': (0.0, 0.0, 0.0), 'two': False},
}

# hand world-rest delta orientation while gripping a weapon (fingers wrap grip)
GRIP_HAND_ORIENT = {
    'right': (-70, -10, 25),   # roll/pitch so palm faces left-forward, fingers wrap
    'left':  (-60, 15, -30),
}

# elbow poles (world directions) for IK
POLE = {
    'leg_l': (0.05, 0.35, 1.0),
    'leg_r': (-0.05, 0.35, 1.0),
    'arm_l': (-0.55, -0.75, 0.35),
    'arm_r': (-0.75, -0.55, -0.25),
}


# ------------------------------------------------------------- sequence eval
class Seq:
    """Keyed pose sequence: keys = [(t01, Pose, ease_kind)] sorted by t.

    Between keys the poses are interpolated (euler deltas slerped in world-delta
    space). After the last key the final pose holds.
    """

    def __init__(self, keys, loop=False, hold=True):
        assert keys, 'empty sequence'
        self.keys = sorted(keys, key=lambda k: k[0])
        self.loop = loop
        self.hold = hold
        # pre-convert to quats
        self.qkeys = [(t, pose_to_quat(p), e) for t, p, e in self.keys]

    def eval(self, t01):
        t01 = t01 % 1.0 if self.loop else max(0.0, min(1.0, t01))
        qk = self.qkeys
        if t01 <= qk[0][0]:
            return qk[0][1]
        for i in range(len(qk) - 1):
            t0, p0, e0 = qk[i]
            t1, p1, e1 = qk[i + 1]
            if t01 <= t1:
                span = max(1e-9, t1 - t0)
                local = (t01 - t0) / span
                # use the ease kind of the *destination* key
                return _lerp_quat_pose(p0, p1, ease(local, e1))
        return qk[-1][1]

    def apply(self, t01, st: SkeletonState):
        pq = self.eval(t01)
        st.apply_delta_quats(pq)
        st.fk()
        solve_ik_all(st, pq)


def _lerp_quat_pose(a: PoseQuat, b: PoseQuat, t):
    joints = {}
    for k in set(a.joints) | set(b.joints):
        qa = a.joints.get(k, (0, 0, 0, 1))
        qb = b.joints.get(k, (0, 0, 0, 1))
        joints[k] = q_slerp(qa, qb, t)
    hips = v_lerp(a.hips, b.hips, t)
    ik = {}
    for k in set(a.ik) | set(b.ik):
        ia = a.ik.get(k)
        ib = b.ik.get(k)
        if ia and ib:
            spec = {'target': v_lerp(ia['target'], ib['target'], t),
                    'pole': v_lerp(ia.get('pole', (0, 0, 1)), ib.get('pole', (0, 0, 1)), t),
                    'frame': ia.get('frame', 'world')}
            if 'hand_orient' in ia and 'hand_orient' in ib:
                spec['hand_orient'] = q_slerp(ia['hand_orient'], ib['hand_orient'], t)
            else:
                ho = ia.get('hand_orient') or ib.get('hand_orient')
                if ho:
                    spec['hand_orient'] = ho
            ik[k] = spec
        else:
            ik[k] = ia or ib
    return PoseQuat(joints, hips, ik)


def solve_ik_all(st: SkeletonState, pq: PoseQuat):
    for name, spec in pq.ik.items():
        st.solve_ik(name, spec['target'], spec.get('pole', (0, 0, 1)),
                    spec.get('frame', 'world'), spec.get('hand_orient'))


def seq_evaluator(seq: Seq):
    def ev(t01, st):
        seq.apply(t01, st)
    return ev


# ---------------------------------------------------------------- base poses
def base_joints(**over):
    j = {b: (0, 0, 0) for b in BONE_SHORT}
    j.update(over)
    return j


def stand_pose(weapon=None, ads=0.0, **over):
    """Neutral standing pose; ads in 0..1 raises the weapon to aim."""
    return Pose(base_joints(**over), (0, 0, 0), {})


def breathe_overlay(t, amount=1.0):
    """Subtle additive-ish breathing deltas applied on top of a pose."""
    ph = math.sin(t * math.pi * 2)
    return {
        'Spine1': (1.2 * amount * ph, 0, 0),
        'Spine2': (1.8 * amount * ph, 0, 0),
        'Neck': (-0.8 * amount * ph, 0, 0),
        'LeftShoulder': (0, 0, 1.5 * amount * ph),
        'RightShoulder': (0, 0, -1.5 * amount * ph),
    }


def weapon_hold_ik(weapon, ads=0.0, frame='chest', grip=None, two_handed=None):
    """Build IK spec dict for a weapon hold. ads 0..1."""
    cfg = WEAPON_HOLD.get(weapon, WEAPON_HOLD['Rifle'])
    g = grip or GRIP
    ads_off = tuple(v * ads for v in cfg['ads'])
    grip_t = v_add(g, ads_off)
    ik = {
        'arm_r': {'target': grip_t,
                  'pole': v_add(POLE['arm_r'], (0, 0.1 * ads, 0)),
                  'frame': frame,
                  'hand_orient': q_from_euler_deg(*GRIP_HAND_ORIENT['right'])},
    }
    two = cfg['two'] if two_handed is None else two_handed
    if two and cfg['support']:
        sup = v_add(cfg['support'], ads_off)
        # support hand slightly forward of grip, mirrored a touch for ADS
        ik['arm_l'] = {'target': sup,
                       'pole': v_add(POLE['arm_l'], (0, 0.1 * ads, 0)),
                       'frame': frame,
                       'hand_orient': q_from_euler_deg(*GRIP_HAND_ORIENT['left'])}
    else:
        # support hand: on chest / relaxed
        ik['arm_l'] = {'target': (-0.16, -0.26, 0.12) if not two else
                       v_add(g, ads_off),
                       'pole': POLE['arm_l'], 'frame': frame,
                       'hand_orient': q_from_euler_deg(*GRIP_HAND_ORIENT['left'])}
    return ik


def relaxed_arms_ik():
    """Arms hanging naturally at sides (A-pose rest already close; small tuck)."""
    return {
        'arm_l': {'target': (0.19, -0.44, 0.02), 'pole': POLE['arm_l'],
                  'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-8, 0, -12)},
        'arm_r': {'target': (-0.19, -0.44, 0.02), 'pole': POLE['arm_r'],
                  'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-8, 0, 12)},
    }


def finger_grip(amount=1.0, weapon=True):
    """Finger curl for gripping a weapon (amount 0..1)."""
    j = {}
    curl_r = {}
    for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
        for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
            curl_r[f'{f}{i}'] = base * mul * amount
    for side in ('Left', 'Right'):
        for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
            for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
                # finger bones: bend about their local axis -> world delta rx
                j[f'{side}Hand{f}{i}'] = (-base * mul * amount, 0, 0)
        # thumb wraps
        j[f'{side}HandThumb1'] = (-25 * amount, 15 * amount, 0)
        j[f'{side}HandThumb2'] = (-45 * amount, 0, 0)
        j[f'{side}HandThumb3'] = (-35 * amount, 0, 0)
    return j


def hand_open(amount=1.0):
    j = {}
    for side in ('Left', 'Right'):
        for f in ('Index', 'Middle', 'Ring', 'Pinky'):
            for i in (1, 2, 3):
                j[f'{side}Hand{f}{i}'] = (12 * amount, 0, 0)
        j[f'{side}HandThumb1'] = (5 * amount, -8 * amount, 0)
        j[f'{side}HandThumb2'] = (-10 * amount, 0, 0)
        j[f'{side}HandThumb3'] = (-10 * amount, 0, 0)
    return j


def look_pose(yaw=0.0, pitch=0.0, amount=1.0):
    """Head/neck look direction. yaw+ = left, pitch+ = down."""
    yaw *= amount
    pitch *= amount
    return {
        'Neck': (pitch * 0.35, yaw * 0.35, 0),
        'Head': (pitch * 0.65, yaw * 0.65, 0),
        'Spine2': (pitch * 0.1, yaw * 0.15, 0),
    }


def idle_pose(kind='normal', weapon=None, t=0.0, ads=0.0):
    """Base idle variants."""
    j = {}
    ik = {}
    hips = (0, 0, 0)
    ph = math.sin(t * math.pi * 2)  # 1 Hz breathing cycle baked into pose space

    if kind == 'normal':
        j.update({'Spine1': (1.0 * ph, 0, 0), 'Spine2': (1.4 * ph, 0, 0),
                  'Neck': (-0.6 * ph, 0, 0),
                  'LeftShoulder': (0, 0, 1.2 * ph), 'RightShoulder': (0, 0, -1.2 * ph)})
        hips = (0.005 * math.sin(t * math.pi), 0, 0)
        ik = relaxed_arms_ik() if not weapon else weapon_hold_ik(weapon, ads)
        if weapon:
            j.update(finger_grip(1.0))
    elif kind == 'relaxed':
        # weight on left leg, right leg loose, slight hip drop
        hips = (0.03, -0.02, 0)
        j.update({'Spine1': (2 * ph, 0, 2), 'Spine2': (2 * ph, 0, 3),
                  'Neck': (-1 * ph, 4, -2), 'Head': (0, 6, -3),
                  'LeftShoulder': (0, 0, 2), 'RightShoulder': (0, 0, -3)})
        ik = {
            'arm_l': {'target': (0.20, -0.43, 0.03), 'pole': POLE['arm_l'],
                      'frame': 'chest', 'hand_orient': q_from_euler_deg(-8, 0, -14)},
            'arm_r': {'target': (-0.17, -0.42, 0.08), 'pole': POLE['arm_r'],
                      'frame': 'chest', 'hand_orient': q_from_euler_deg(-14, 8, 18)},
            'leg_l': {'target': (HIP_HALF_W, ANKLE_H, 0.01), 'pole': POLE['leg_l']},
            'leg_r': {'target': (-HIP_HALF_W + 0.06, ANKLE_H, 0.10), 'pole': POLE['leg_r']},
        }
        j.update({'LeftUpLeg': (0, 0, -3), 'RightUpLeg': (-6, 0, 5),
                  'RightLeg': (12, 0, 0), 'RightFoot': (-6, 0, 0)})
    elif kind == 'alert':
        # weapon up in low-ready, weight forward on balls of feet
        hips = (0, 0, 0.02)
        j.update({'Spine1': (3, 0, 0), 'Spine2': (4, 0, 0), 'Neck': (-3, 0, 0),
                  'Head': (-2, 0, 0),
                  'LeftShoulder': (0, 0, 3), 'RightShoulder': (0, 0, -3)})
        ik = weapon_hold_ik(weapon or 'Rifle', ads=max(ads, 0.25))
        j.update(finger_grip(1.0))
        ik['leg_l'] = {'target': (HIP_HALF_W, ANKLE_H, 0.05), 'pole': POLE['leg_l']}
        ik['leg_r'] = {'target': (-HIP_HALF_W, ANKLE_H, -0.04), 'pole': POLE['leg_r']}
    elif kind == 'combat':
        hips = (0, 0, 0.03)
        j.update({'Spine1': (4, 0, 0), 'Spine2': (5, -4, 0), 'Neck': (-4, 2, 0),
                  'Head': (-2, 3, 0),
                  'LeftShoulder': (0, 0, 4), 'RightShoulder': (0, 0, -4)})
        ik = weapon_hold_ik(weapon or 'Rifle', ads=max(ads, 0.55))
        j.update(finger_grip(1.0))
        ik['leg_l'] = {'target': (HIP_HALF_W + 0.02, ANKLE_H, 0.08), 'pole': POLE['leg_l']}
        ik['leg_r'] = {'target': (-HIP_HALF_W - 0.02, ANKLE_H, -0.07), 'pole': POLE['leg_r']}
    return Pose(j, hips, ik)


def crouch_pose(aim=0.0, weapon=None, t=0.0):
    """Crouched stance: hips at ~0.62, knees bent, feet planted."""
    hip_y = 0.62
    j = {'Spine1': (6, 0, 0), 'Spine2': (7, 0, 0), 'Neck': (-5, 0, 0),
         'LeftShoulder': (0, 0, 2), 'RightShoulder': (0, 0, -2)}
    j.update(finger_grip(1.0) if weapon else {})
    ik = {
        'leg_l': {'target': (HIP_HALF_W + 0.03, ANKLE_H, 0.16), 'pole': POLE['leg_l']},
        'leg_r': {'target': (-HIP_HALF_W - 0.03, ANKLE_H, 0.14), 'pole': POLE['leg_r']},
    }
    hips = (0, hip_y - REST_HIP_Y, -0.02)
    if weapon and aim > 0:
        ik.update(weapon_hold_ik(weapon, ads=aim))
    elif weapon:
        ik.update(weapon_hold_ik(weapon, ads=0.1))
        ik['arm_l'] = weapon_hold_ik(weapon, ads=0.1)['arm_l']
    else:
        ik.update(relaxed_arms_ik())
    # subtle breathing while crouched
    j['Spine2'] = (7 + 1.0 * math.sin(t * math.pi * 2), 0, 0)
    return Pose(j, hips, ik)


def prone_pose(aim=0.0, weapon=None, t=0.0, support='elbows'):
    """Prone stance: body flat on ground, propped on elbows, legs extended."""
    j = {}
    # whole body pitched forward ~78 deg via Hips rotation, lowered
    j['Hips'] = (76, 0, 0)
    hips = (0, -0.80, 0.22)
    j.update({'Spine1': (-4, 0, 0), 'Spine2': (-6, 0, 0), 'Neck': (-26, 0, 0),
              'Head': (-14, 0, 0),
              'LeftShoulder': (0, 0, 6), 'RightShoulder': (0, 0, -6)})
    j.update({'LeftUpLeg': (-4, 0, -4), 'RightUpLeg': (-4, 0, 4),
              'LeftLeg': (6, 0, 0), 'RightLeg': (6, 0, 0),
              'LeftFoot': (-24, 0, 0), 'RightFoot': (-24, 0, 0)})
    ik = {}
    # NOTE: in prone the chest-frame sits ~0.31 m above ground (world-axes
    # offsets), so hand targets use y ~= -0.12..-0.24 to rest on the deck
    if weapon:
        # weapon held forward, elbows on ground
        ik.update(weapon_hold_ik(weapon, ads=aim, grip=(-0.10, -0.13, 0.30)))
        ik['arm_l']['target'] = (-0.04, -0.15, 0.44)
        ik['arm_r']['pole'] = (-0.5, -0.85, 0.25)
        ik['arm_l']['pole'] = (-0.3, -0.85, 0.35)
    else:
        ik = {'arm_l': {'target': (0.20, -0.22, 0.34), 'pole': POLE['arm_l'],
                        'frame': 'chest', 'hand_orient': q_from_euler_deg(-70, 0, -30)},
              'arm_r': {'target': (-0.20, -0.22, 0.34), 'pole': POLE['arm_r'],
                        'frame': 'chest', 'hand_orient': q_from_euler_deg(-70, 0, 30)}}
    j.update(finger_grip(1.0) if weapon else hand_open(0.6))
    j['Spine2'] = (-6 + 0.8 * math.sin(t * math.pi * 2), 0, 0)
    return Pose(j, hips, ik)


def jump_pose(phase='air', t=0.0):
    """Jump poses by phase: anticipate / extend / air / tuck / land."""
    if phase == 'anticipate':
        return Pose({'Spine1': (14, 0, 0), 'Spine2': (16, 0, 0), 'Neck': (-8, 0, 0),
                     'LeftShoulder': (0, 0, 6), 'RightShoulder': (0, 0, -6)},
                    (0, -0.22, -0.03),
                    {'leg_l': {'target': (HIP_HALF_W + 0.02, ANKLE_H, 0.10), 'pole': POLE['leg_l']},
                     'leg_r': {'target': (-HIP_HALF_W - 0.02, ANKLE_H, 0.10), 'pole': POLE['leg_r']},
                     'arm_l': {'target': (0.20, -0.44, -0.16), 'pole': POLE['arm_l'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-30, 0, -20)},
                     'arm_r': {'target': (-0.20, -0.44, -0.16), 'pole': POLE['arm_r'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-30, 0, 20)}})
    if phase == 'extend':
        return Pose({'Spine1': (-4, 0, 0), 'Spine2': (-6, 0, 0), 'Neck': (4, 0, 0),
                     'LeftShoulder': (0, 0, -8), 'RightShoulder': (0, 0, 8),
                     'LeftFoot': (-38, 0, 0), 'RightFoot': (-38, 0, 0),
                     'LeftLeg': (-4, 0, 0), 'RightLeg': (-4, 0, 0)},
                    (0, 0.16, 0.04),
                    {'leg_l': {'target': (HIP_HALF_W, ANKLE_H + 0.34, 0.02), 'pole': POLE['leg_l']},
                     'leg_r': {'target': (-HIP_HALF_W, ANKLE_H + 0.34, 0.02), 'pole': POLE['leg_r']},
                     'arm_l': {'target': (0.22, -0.10, 0.14), 'pole': POLE['arm_l'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-20, 0, -10)},
                     'arm_r': {'target': (-0.22, -0.10, 0.14), 'pole': POLE['arm_r'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-20, 0, 10)}})
    if phase == 'air':
        return Pose({'Spine1': (4, 0, 0), 'Spine2': (5, 0, 0), 'Neck': (-4, 0, 0),
                     'LeftShoulder': (0, 0, 4), 'RightShoulder': (0, 0, -4),
                     'LeftFoot': (-20, 0, 0), 'RightFoot': (-26, 0, 0)},
                    (0, 0.10, 0.02),
                    {'leg_l': {'target': (HIP_HALF_W + 0.01, ANKLE_H + 0.26, 0.10), 'pole': POLE['leg_l']},
                     'leg_r': {'target': (-HIP_HALF_W - 0.01, ANKLE_H + 0.30, -0.04), 'pole': POLE['leg_r']},
                     'arm_l': {'target': (0.24, -0.20, 0.18), 'pole': POLE['arm_l'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-35, 0, -25)},
                     'arm_r': {'target': (-0.24, -0.16, 0.20), 'pole': POLE['arm_r'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-35, 0, 25)}})
    if phase == 'land_soft':
        return Pose({'Spine1': (9, 0, 0), 'Spine2': (10, 0, 0), 'Neck': (-6, 0, 0),
                     'LeftShoulder': (0, 0, 4), 'RightShoulder': (0, 0, -4)},
                    (0, -0.14, 0.01),
                    {'leg_l': {'target': (HIP_HALF_W + 0.02, ANKLE_H, 0.06), 'pole': POLE['leg_l']},
                     'leg_r': {'target': (-HIP_HALF_W - 0.02, ANKLE_H, 0.06), 'pole': POLE['leg_r']},
                     'arm_l': {'target': (0.23, -0.30, 0.16), 'pole': POLE['arm_l'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-30, 0, -20)},
                     'arm_r': {'target': (-0.23, -0.30, 0.16), 'pole': POLE['arm_r'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-30, 0, 20)}})
    if phase == 'land_hard':
        return Pose({'Spine1': (26, 0, 0), 'Spine2': (28, 0, 0), 'Neck': (-14, 0, 0),
                     'Head': (-8, 0, 0),
                     'LeftShoulder': (0, 0, 10), 'RightShoulder': (0, 0, -10)},
                    (0, -0.34, 0.04),
                    {'leg_l': {'target': (HIP_HALF_W + 0.05, ANKLE_H, 0.16), 'pole': POLE['leg_l']},
                     'leg_r': {'target': (-HIP_HALF_W - 0.05, ANKLE_H, 0.16), 'pole': POLE['leg_r']},
                     'arm_l': {'target': (0.30, -0.52, 0.24), 'pole': POLE['arm_l'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-45, 0, -40)},
                     'arm_r': {'target': (-0.30, -0.52, 0.24), 'pole': POLE['arm_r'], 'frame': 'chest',
                               'hand_orient': q_from_euler_deg(-45, 0, 40)}})
    return idle_pose()


def combine(*poses):
    """Overlay poses: later poses override joints/hips/ik keys."""
    j, hips, ik = {}, (0, 0, 0), {}
    for p in poses:
        j.update(p.joints)
        if p.hips != (0, 0, 0):
            hips = p.hips
        ik.update(p.ik)
    return Pose(j, hips, ik)


def overlay_joints(base: Pose, **over):
    j = dict(base.joints)
    j.update(over)
    return Pose(j, base.hips, base.ik)
