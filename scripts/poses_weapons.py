"""poses_weapons.py — weapon handling, aiming/shooting, reloading.

All poses are upper-body content (mask=upper) so they layer over any
lower-body base (stand/crouch/prone locomotion). Spine angles baked into each
clip match the stance it is designed to play over.
"""
import math
from anim_core import (Pose, q_from_euler_deg, q_slerp, v_lerp, smoothstep, ease)
from poses_base import (Seq, seq_evaluator, idle_pose, weapon_hold_ik,
                        relaxed_arms_ik, finger_grip, hand_open, combine,
                        POLE, ANKLE_H, GRIP, WEAPON_HOLD, crouch_pose,
                        prone_pose)
from registry import register

STAND_SPINE = {'Spine1': (4, -2, 0), 'Spine2': (5, -4, 0), 'Neck': (-4, 2, 0),
               'Head': (-2, 3, 0),
               'LeftShoulder': (0, 0, 4), 'RightShoulder': (0, 0, -4)}
ADS_SPINE = {'Spine1': (5, -3, 0), 'Spine2': (7, -7, 0), 'Neck': (-6, 4, 0),
             'Head': (-4, 5, 0),
             'LeftShoulder': (0, 0, 5), 'RightShoulder': (0, 0, -5)}


def hold_pose(weapon, ads=0.0, spine=None, breathe=0.0, extra_joints=None):
    j = dict(spine or STAND_SPINE)
    if breathe:
        j['Spine1'] = (j['Spine1'][0] + breathe, j['Spine1'][1], j['Spine1'][2])
        j['Spine2'] = (j['Spine2'][0] + breathe * 1.3, j['Spine2'][1], j['Spine2'][2])
    j.update(finger_grip(1.0))
    if extra_joints:
        j.update(extra_joints)
    return Pose(j, (0, 0, 0), weapon_hold_ik(weapon, ads=ads))


def _breathe_keys(weapon, ads, n=9, spine=None, amount=1.0, extra=None):
    keys = []
    for i in range(n):
        t = i / (n - 1)
        ph = math.sin(t * math.pi * 2) * amount
        keys.append((t, hold_pose(weapon, ads, spine=spine, breathe=1.2 * ph,
                                  extra_joints=extra), 'smooth'))
    return keys


# ==================================================== weapon idles (083..101)
def _idle_upper(weapon, ads, extra=None):
    return seq_evaluator(Seq(_breathe_keys(weapon, ads, extra=extra), loop=True))


@register('Rifle_Idle')
def w083(e):
    return _idle_upper('Rifle', 0.15)


@register('SMG_Idle')
def w086(e):
    return _idle_upper('SMG', 0.15)


@register('Shotgun_Idle')
def w089(e):
    return _idle_upper('Shotgun', 0.12)


@register('Sniper_Idle')
def w092(e):
    return _idle_upper('Sniper', 0.10)


@register('Pistol_Idle')
def w095(e):
    return _idle_upper('Pistol', 0.20)


@register('Dual_Pistol_Idle')
def w098(e):
    # both hands hold pistols low, elbows in
    def pose(t):
        ph = math.sin(t * math.pi * 2)
        j = dict(STAND_SPINE)
        j['Spine1'] = (4 + 1.0 * ph, -3, 0)
        j['Spine2'] = (5 + 1.2 * ph, -5, 0)
        j.update(finger_grip(1.0))
        ik = {
            'arm_r': {'target': (-0.24, -0.30, 0.16), 'pole': (-0.7, -0.6, 0.0),
                      'frame': 'chest',
                      'hand_orient': q_from_euler_deg(-55, 0, 20)},
            'arm_l': {'target': (0.24, -0.30, 0.16), 'pole': (-0.3, -0.6, 0.1),
                      'frame': 'chest',
                      'hand_orient': q_from_euler_deg(-55, 0, -20)},
        }
        return Pose(j, (0, 0, 0), ik)
    return seq_evaluator(Seq([(i / 8, pose(i / 8), 'smooth') for i in range(9)],
                             loop=True))


@register('LMG_Idle')
def w100(e):
    return _idle_upper('LMG', 0.12)


# ==================================================== equip / unequip (084..)
def _equip_seq(weapon, start_ads=0.0, end_ads=0.15, down_target=None):
    """Unarmed -> weapon in hand -> two-hand hold."""
    unarmed = Pose(dict(STAND_SPINE), (0, 0, 0), relaxed_arms_ik())
    reach = Pose({'Spine1': (3, -4, 0), 'Spine2': (4, -7, 0), 'Neck': (-2, 4, 0),
                  'Head': (-1, 5, 0),
                  'LeftShoulder': (0, 0, 3), 'RightShoulder': (0, 0, -4)},
                 (0, 0, 0),
                 {'arm_r': {'target': down_target or (-0.22, -0.52, -0.02),
                            'pole': (-0.7, -0.6, -0.3), 'frame': 'chest',
                            'hand_orient': q_from_euler_deg(-30, 0, 40)},
                  'arm_l': {'target': (0.19, -0.44, 0.02), 'pole': POLE['arm_l'],
                            'frame': 'chest',
                            'hand_orient': q_from_euler_deg(-8, 0, -12)}})
    grab = combine(reach, Pose({'RightShoulder': (0, 0, -6)}, (0, 0, 0),
                               {'arm_r': {'target': down_target or (-0.22, -0.54, 0.02),
                                          'pole': (-0.7, -0.6, -0.2), 'frame': 'chest',
                                          'hand_orient': q_from_euler_deg(-45, 10, 55)}}))
    grab.joints.update(finger_grip(1.0))
    lift = hold_pose(weapon, ads=max(0.0, end_ads - 0.1))
    lift.ik['arm_l'] = {'target': (0.10, -0.36, 0.20), 'pole': POLE['arm_l'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-50, 10, -30)}
    end = hold_pose(weapon, ads=end_ads)
    return Seq([(0.0, unarmed, 'linear'), (0.28, reach, 'out'),
                (0.5, grab, 'in_out'), (0.78, lift, 'out'),
                (1.0, end, 'smooth')], loop=False)


def _unequip_seq(weapon, end_ads=0.0, down_target=None):
    start = hold_pose(weapon, ads=0.15)
    down = Pose({'Spine1': (3, -4, 0), 'Spine2': (4, -7, 0), 'Neck': (-2, 4, 0),
                 'Head': (-1, 5, 0),
                 'LeftShoulder': (0, 0, 3), 'RightShoulder': (0, 0, -4)},
                (0, 0, 0),
                {'arm_r': {'target': down_target or (-0.22, -0.52, -0.02),
                           'pole': (-0.7, -0.6, -0.3), 'frame': 'chest',
                           'hand_orient': q_from_euler_deg(-30, 0, 40)},
                 'arm_l': {'target': (0.19, -0.44, 0.02), 'pole': POLE['arm_l'],
                           'frame': 'chest',
                           'hand_orient': q_from_euler_deg(-8, 0, -12)}})
    down.joints.update(finger_grip(0.5))
    rest = Pose(dict(STAND_SPINE), (0, 0, 0), relaxed_arms_ik())
    return Seq([(0.0, start, 'linear'), (0.4, down, 'in'),
                (0.7, down, 'linear'), (1.0, rest, 'out')], loop=False)


@register('Rifle_Equip')
def w084(e):
    return seq_evaluator(_equip_seq('Rifle'))


@register('Rifle_Unequip')
def w085(e):
    return seq_evaluator(_unequip_seq('Rifle'))


@register('SMG_Equip')
def w087(e):
    return seq_evaluator(_equip_seq('SMG'))


@register('SMG_Unequip')
def w088(e):
    return seq_evaluator(_unequip_seq('SMG'))


@register('Shotgun_Equip')
def w090(e):
    return seq_evaluator(_equip_seq('Shotgun'))


@register('Shotgun_Unequip')
def w091(e):
    return seq_evaluator(_unequip_seq('Shotgun'))


@register('Sniper_Equip')
def w093(e):
    return seq_evaluator(_equip_seq('Sniper'))


@register('Sniper_Unequip')
def w094(e):
    return seq_evaluator(_unequip_seq('Sniper'))


@register('Pistol_Equip')
def w096(e):
    return seq_evaluator(_equip_seq('Pistol', end_ads=0.2))


@register('Pistol_Unequip')
def w097(e):
    return seq_evaluator(_unequip_seq('Pistol'))


@register('Dual_Pistol_Equip')
def w099(e):
    # both hands draw from hips
    def dual_pose(t, phase):
        j = dict(STAND_SPINE)
        j.update(finger_grip(1.0))
        if phase == 'start':
            ik = relaxed_arms_ik()
        elif phase == 'reach':
            ik = {'arm_r': {'target': (-0.24, -0.52, 0.0), 'pole': (-0.7, -0.6, -0.2),
                            'frame': 'chest',
                            'hand_orient': q_from_euler_deg(-30, 0, 45)},
                  'arm_l': {'target': (0.24, -0.52, 0.0), 'pole': (-0.3, -0.6, -0.1),
                            'frame': 'chest',
                            'hand_orient': q_from_euler_deg(-30, 0, -45)}}
        else:  # up
            ik = {'arm_r': {'target': (-0.24, -0.30, 0.16), 'pole': (-0.7, -0.6, 0.0),
                            'frame': 'chest',
                            'hand_orient': q_from_euler_deg(-55, 0, 20)},
                  'arm_l': {'target': (0.24, -0.30, 0.16), 'pole': (-0.3, -0.6, 0.1),
                            'frame': 'chest',
                            'hand_orient': q_from_euler_deg(-55, 0, -20)}}
        return Pose(j, (0, 0, 0), ik)
    return seq_evaluator(Seq([
        (0.0, dual_pose(0, 'start'), 'linear'),
        (0.3, dual_pose(0.3, 'reach'), 'out'),
        (0.55, dual_pose(0.55, 'reach'), 'linear'),
        (1.0, dual_pose(1, 'up'), 'out')], loop=False))


@register('LMG_Equip')
def w101(e):
    return seq_evaluator(_equip_seq('LMG'))


@register('Weapon_Switch_Primary')
def w102(e):
    return _switch_seq(to_ads=0.15)


@register('Weapon_Switch_Secondary')
def w103(e):
    return _switch_seq(to_ads=0.25)


def _switch_seq(to_ads=0.15):
    start = hold_pose('Rifle', ads=0.15)
    low = Pose({'Spine1': (2, -3, 0), 'Spine2': (3, -5, 0), 'Neck': (-2, 3, 0),
                'Head': (-1, 3, 0),
                'LeftShoulder': (0, 0, 2), 'RightShoulder': (0, 0, -3)},
               (0, 0, 0),
               {'arm_r': {'target': (-0.21, -0.50, -0.04), 'pole': (-0.7, -0.6, -0.3),
                          'frame': 'chest',
                          'hand_orient': q_from_euler_deg(-35, 0, 35)},
                'arm_l': {'target': (0.19, -0.44, 0.02), 'pole': POLE['arm_l'],
                          'frame': 'chest',
                          'hand_orient': q_from_euler_deg(-8, 0, -12)}})
    low.joints.update(finger_grip(0.7))
    mid = hold_pose('Rifle', ads=max(0.0, to_ads - 0.12))
    end = hold_pose('Rifle', ads=to_ads)
    return seq_evaluator(Seq([
        (0.0, start, 'linear'), (0.32, low, 'in'),
        (0.5, low, 'linear'), (0.78, mid, 'out'),
        (1.0, end, 'smooth')], loop=False))


@register('Weapon_Holster')
def w104(e):
    start = hold_pose('Rifle', ads=0.15)
    to_back = Pose({'Spine1': (2, -6, 0), 'Spine2': (3, -10, 0), 'Neck': (-2, 6, 0),
                    'Head': (-1, 7, 0),
                    'LeftShoulder': (0, 0, 3), 'RightShoulder': (0, 0, -7)},
                   (0, 0, 0),
                   {'arm_r': {'target': (-0.26, -0.14, -0.16), 'pole': (-0.8, -0.3, -0.5),
                              'frame': 'chest',
                              'hand_orient': q_from_euler_deg(-60, -20, 60)},
                    'arm_l': {'target': (0.19, -0.44, 0.02), 'pole': POLE['arm_l'],
                              'frame': 'chest',
                              'hand_orient': q_from_euler_deg(-8, 0, -12)}})
    to_back.joints.update(finger_grip(1.0))
    away = Pose(dict(STAND_SPINE), (0, 0, 0), relaxed_arms_ik())
    return seq_evaluator(Seq([
        (0.0, start, 'linear'), (0.42, to_back, 'in'),
        (0.55, to_back, 'linear'), (0.8, away, 'out'),
        (1.0, away, 'smooth')], loop=False))


@register('Weapon_Draw')
def w105(e):
    away = Pose(dict(STAND_SPINE), (0, 0, 0), relaxed_arms_ik())
    from_back = Pose({'Spine1': (2, -6, 0), 'Spine2': (3, -10, 0), 'Neck': (-2, 6, 0),
                      'Head': (-1, 7, 0),
                      'LeftShoulder': (0, 0, 3), 'RightShoulder': (0, 0, -7)},
                     (0, 0, 0),
                     {'arm_r': {'target': (-0.26, -0.14, -0.16), 'pole': (-0.8, -0.3, -0.5),
                                'frame': 'chest',
                                'hand_orient': q_from_euler_deg(-60, -20, 60)},
                      'arm_l': {'target': (0.19, -0.44, 0.02), 'pole': POLE['arm_l'],
                                'frame': 'chest',
                                'hand_orient': q_from_euler_deg(-8, 0, -12)}})
    from_back.joints.update(finger_grip(1.0))
    up = hold_pose('Rifle', ads=0.05)
    end = hold_pose('Rifle', ads=0.15)
    return seq_evaluator(Seq([
        (0.0, away, 'linear'), (0.3, from_back, 'out'),
        (0.48, from_back, 'linear'), (0.78, up, 'out'),
        (1.0, end, 'smooth')], loop=False))


@register('Weapon_Inspect')
def w106(e):
    start = hold_pose('Rifle', ads=0.15)
    bring = hold_pose('Rifle', ads=0.35,
                      spine={'Spine1': (7, -4, 0), 'Spine2': (9, -9, 0),
                             'Neck': (-8, 6, 0), 'Head': (-10, 8, 2),
                             'LeftShoulder': (0, 0, 6), 'RightShoulder': (0, 0, -6)})
    # roll weapon to inspect ejection port: left hand releases support
    left_free = combine(bring, Pose({}, (0, 0, 0), {
        'arm_l': {'target': (-0.06, -0.14, 0.34), 'pole': (-0.5, -0.7, 0.4),
                  'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-75, 25, -50)}}))
    left_free.joints.update(finger_grip(0.35))
    # right hand rolls the weapon outward (yaw + roll on grip)
    roll_out = combine(left_free, Pose({}, (0, 0, 0), {
        'arm_r': {'target': (-0.08, -0.16, 0.33), 'pole': (-0.7, -0.6, -0.1),
                  'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-60, -35, 75)},
        'arm_l': {'target': (-0.02, -0.24, 0.36), 'pole': (-0.4, -0.7, 0.4),
                  'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-80, 15, -35)}}))
    roll_out.joints.update({'Spine2': (9, -12, 0), 'Head': (-12, 12, 4)})
    # tilt the other way (inspect underside)
    roll_back = combine(left_free, Pose({}, (0, 0, 0), {
        'arm_r': {'target': (-0.10, -0.14, 0.33), 'pole': (-0.7, -0.6, -0.1),
                  'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-55, 40, -40)},
        'arm_l': {'target': (-0.04, -0.26, 0.35), 'pole': (-0.4, -0.7, 0.4),
                  'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-70, 10, -45)}}))
    roll_back.joints.update({'Spine2': (9, -6, 0), 'Head': (-12, 6, -2)})
    end = hold_pose('Rifle', ads=0.15)
    return seq_evaluator(Seq([
        (0.0, start, 'linear'), (0.2, bring, 'out'),
        (0.4, roll_out, 'in_out'), (0.58, roll_out, 'linear'),
        (0.75, roll_back, 'in_out'), (0.9, bring, 'smooth'),
        (1.0, end, 'smooth')], loop=False))


@register('Weapon_Lower')
def w107(e):
    start = hold_pose('Rifle', ads=0.15)
    low = hold_pose('Rifle', ads=-0.35,
                    spine={'Spine1': (3, -1, 0), 'Spine2': (4, -2, 0),
                           'Neck': (-3, 1, 0), 'Head': (-1, 2, 0),
                           'LeftShoulder': (0, 0, 2), 'RightShoulder': (0, 0, -2)})
    return seq_evaluator(Seq([
        (0.0, start, 'linear'), (0.55, low, 'in'), (1.0, low, 'smooth')],
        loop=False))


# ==================================================== shooting (108..119)
def recoil_seq(weapon, ads=1.0, strength=1.0, upper=True, shots=1):
    """Weapon fires: muzzle climb impulse then recovery back to aim."""
    def pose(t, kick):
        spine = dict(ADS_SPINE if ads >= 0.5 else STAND_SPINE)
        if kick:
            s = kick * strength
            spine['Spine1'] = (spine['Spine1'][0] - 4.5 * s, spine['Spine1'][1], 0)
            spine['Spine2'] = (spine['Spine2'][0] - 6.0 * s, spine['Spine2'][1] - 1.5 * s, 0)
            spine['Neck'] = (spine['Neck'][0] + 3.5 * s, spine['Neck'][1], 0)
            spine['Head'] = (spine['Head'][0] + 2.5 * s, spine['Head'][1], 0)
            spine['RightShoulder'] = (0, 0, spine['RightShoulder'][2] - 3 * s)
            spine['LeftShoulder'] = (0, 0, spine['LeftShoulder'][2] + 2 * s)
        j = dict(spine)
        j.update(finger_grip(1.0))
        ik = weapon_hold_ik(weapon, ads=ads)
        # muzzle climb: support + grip hands rise and pull back
        if kick:
            s = kick * strength
            for k, dz in (('arm_r', -0.035), ('arm_l', -0.03)):
                tgt = ik[k]['target']
                ik[k]['target'] = (tgt[0] + 0.004 * s, tgt[1] + 0.045 * s * (1 if k == 'arm_r' else 0.8),
                                   tgt[2] + dz * s)
                ho = ik[k].get('hand_orient')
                if ho:
                    ik[k]['hand_orient'] = q_from_euler_deg(
                        -70 - 14 * s if k == 'arm_r' else -60 - 12 * s,
                        (-10 if k == 'arm_r' else 15) + 4 * s,
                        (25 if k == 'arm_r' else -30))
        return Pose(j, (0, 0, 0), ik)

    keys = [(0.0, pose(0, 0.0), 'linear')]
    if shots <= 1:
        keys += [(0.14, pose(0.14, 1.0), 'out'),
                 (0.34, pose(0.34, 0.35), 'in_out'),
                 (0.6, pose(0.6, 0.12), 'smooth'),
                 (1.0, pose(1.0, 0.0), 'smooth')]
    else:
        # automatic fire: repeated impulses with slight accumulation
        n = shots
        for i in range(n):
            t0 = 0.10 + i * (0.72 / max(1, n))
            keys.append((t0, pose(t0, 1.0 - 0.06 * i), 'out'))
            keys.append((min(0.97, t0 + 0.06), pose(t0 + 0.06, 0.25), 'in'))
        keys.append((1.0, pose(1.0, 0.0), 'smooth'))
    return seq_evaluator(Seq(keys, loop=False))


def prone_recoil_seq(weapon, strength=1.0):
    base = prone_pose(weapon=weapon, aim=1.0, t=0)

    def pose(kick):
        j = dict(base.joints)
        if kick:
            s = kick * strength
            j['Spine2'] = (j['Spine2'][0] - 3 * s, j['Spine2'][1] - 2 * s, 0)
            j['Neck'] = (j['Neck'][0] + 2 * s, j['Neck'][1], 0)
            j['Head'] = (j['Head'][0] + 2 * s, j['Head'][1], 0)
        j.update(finger_grip(1.0))
        ik = dict(base.ik)
        if kick:
            s = kick * strength
            t = ik['arm_r']['target']
            ik['arm_r']['target'] = (t[0], t[1] + 0.03 * s, t[2] - 0.03 * s)
            t = ik['arm_l']['target']
            ik['arm_l']['target'] = (t[0], t[1] + 0.02 * s, t[2] - 0.025 * s)
        return Pose(j, base.hips, ik)
    return seq_evaluator(Seq([
        (0.0, pose(0.0), 'linear'), (0.14, pose(1.0), 'out'),
        (0.36, pose(0.3), 'in_out'), (1.0, pose(0.0), 'smooth')],
        loop=False))


@register('Rifle_Hip_Fire')
def s108(e):
    return recoil_seq('Rifle', ads=0.15, strength=0.75)


@register('Rifle_ADS_Fire')
def s109(e):
    return recoil_seq('Rifle', ads=1.0, strength=1.0)


@register('Rifle_Auto_Fire')
def s110(e):
    return recoil_seq('Rifle', ads=1.0, strength=0.8, shots=6)


@register('SMG_Hip_Fire')
def s111(e):
    return recoil_seq('SMG', ads=0.15, strength=0.6)


@register('SMG_ADS_Fire')
def s112(e):
    return recoil_seq('SMG', ads=1.0, strength=0.75, shots=5)


@register('Shotgun_Fire')
def s113(e):
    return recoil_seq('Shotgun', ads=0.9, strength=1.7)


@register('Sniper_Fire')
def s115(e):
    return recoil_seq('Sniper', ads=1.0, strength=2.0)


@register('Pistol_Fire')
def s117(e):
    return recoil_seq('Pistol', ads=1.0, strength=0.9)


@register('Dual_Pistol_Fire')
def s118(e):
    # alternating hands
    def pose(t, kick_l, kick_r):
        j = dict(ADS_SPINE)
        j.update(finger_grip(1.0))
        ik = {}
        for side, kick, x in (('r', kick_r, -0.24), ('l', kick_l, 0.24)):
            tgt = (x, -0.30, 0.16)
            ho = q_from_euler_deg(-55 - 15 * kick, 0, (20 if side == 'r' else -20))
            if kick:
                tgt = (x + 0.01 * kick, -0.30 + 0.05 * kick, 0.16 - 0.04 * kick)
            ik[f'arm_{side}'] = {'target': tgt,
                                 'pole': (-0.7, -0.6, 0.0) if side == 'r' else (-0.3, -0.6, 0.1),
                                 'frame': 'chest', 'hand_orient': ho}
        if kick_l or kick_r:
            s = max(kick_l, kick_r)
            j['Spine2'] = (j['Spine2'][0] - 5 * s, j['Spine2'][1] - 2 * s, 0)
            j['Neck'] = (j['Neck'][0] + 3 * s, j['Neck'][1], 0)
        return Pose(j, (0, 0, 0), ik)
    return seq_evaluator(Seq([
        (0.0, pose(0, 0, 0), 'linear'),
        (0.18, pose(0.18, 0.0, 1.0), 'out'),
        (0.30, pose(0.30, 0.0, 0.2), 'in'),
        (0.48, pose(0.48, 1.0, 0.0), 'out'),
        (0.60, pose(0.60, 0.2, 0.0), 'in'),
        (0.78, pose(0.78, 0.9, 0.0), 'out'),
        (1.0, pose(1.0, 0.0, 0.0), 'smooth')], loop=False))


@register('LMG_Fire')
def s119(e):
    return recoil_seq('LMG', ads=0.8, strength=1.1, shots=7)


# ==================================================== aiming (120..127)
@register('Aim_Start')
def s120(e):
    low = hold_pose('Rifle', ads=0.15)
    mid = hold_pose('Rifle', ads=0.6, spine={'Spine1': (5, -2, 0), 'Spine2': (6, -5, 0),
                                             'Neck': (-5, 3, 0), 'Head': (-3, 4, 0),
                                             'LeftShoulder': (0, 0, 5), 'RightShoulder': (0, 0, -5)})
    ads = hold_pose('Rifle', ads=1.0, spine=ADS_SPINE)
    return seq_evaluator(Seq([
        (0.0, low, 'linear'), (0.5, mid, 'out'), (1.0, ads, 'out')], loop=False))


@register('Aim_Idle')
def s121(e):
    return seq_evaluator(Seq(_breathe_keys('Rifle', 1.0, spine=ADS_SPINE,
                                           amount=0.6), loop=True))


@register('Aim_End')
def s122(e):
    ads = hold_pose('Rifle', ads=1.0, spine=ADS_SPINE)
    mid = hold_pose('Rifle', ads=0.6, spine={'Spine1': (5, -2, 0), 'Spine2': (6, -5, 0),
                                             'Neck': (-5, 3, 0), 'Head': (-3, 4, 0),
                                             'LeftShoulder': (0, 0, 5), 'RightShoulder': (0, 0, -5)})
    low = hold_pose('Rifle', ads=0.15)
    return seq_evaluator(Seq([
        (0.0, ads, 'linear'), (0.5, mid, 'in'), (1.0, low, 'smooth')], loop=False))


def _aim_offset_seq(dy=0.0, dx=0.0, duration=0.5):
    """Aim offset: spine/head/hands shift toward (dx, dy) and hold."""
    base = hold_pose('Rifle', ads=1.0, spine=ADS_SPINE)
    off = hold_pose('Rifle', ads=1.0,
                    spine={'Spine1': (ADS_SPINE['Spine1'][0] + dy * 6,
                                      ADS_SPINE['Spine1'][1] + dx * 8, 0),
                           'Spine2': (ADS_SPINE['Spine2'][0] + dy * 8,
                                      ADS_SPINE['Spine2'][1] + dx * 12, 0),
                           'Neck': (ADS_SPINE['Neck'][0] - dy * 5,
                                    ADS_SPINE['Neck'][1] - dx * 6, 0),
                           'Head': (ADS_SPINE['Head'][0] - dy * 6,
                                    ADS_SPINE['Head'][1] - dx * 8, 0),
                           'LeftShoulder': ADS_SPINE['LeftShoulder'],
                           'RightShoulder': ADS_SPINE['RightShoulder']})
    # hands follow the aim direction slightly
    for k in ('arm_r', 'arm_l'):
        t = off.ik[k]['target']
        off.ik[k]['target'] = (t[0] + dx * 0.05, t[1] + dy * 0.05, t[2])
    return seq_evaluator(Seq([
        (0.0, base, 'linear'), (0.45, off, 'out'),
        (0.7, off, 'linear'), (1.0, base, 'smooth')], loop=False))


@register('Aim_Up')
def s123(e):
    return _aim_offset_seq(dy=1.0, dx=0.0)


@register('Aim_Down')
def s124(e):
    return _aim_offset_seq(dy=-1.0, dx=0.0)


@register('Aim_Left')
def s125(e):
    return _aim_offset_seq(dy=0.0, dx=1.0)


@register('Aim_Right')
def s126(e):
    return _aim_offset_seq(dy=0.0, dx=-1.0)


@register('Recoil_Recovery')
def s127(e):
    kicked = recoil_seq('Rifle', ads=1.0, strength=1.0)
    # play the kick, then deliberately settle back to aim
    base = hold_pose('Rifle', ads=1.0, spine=ADS_SPINE)
    kick_pose = None
    # rebuild a single kick -> recovery curve
    def pose(t, k):
        j = dict(ADS_SPINE)
        j['Spine1'] = (j['Spine1'][0] - 4.5 * k, j['Spine1'][1], 0)
        j['Spine2'] = (j['Spine2'][0] - 6.0 * k, j['Spine2'][1] - 1.5 * k, 0)
        j['Neck'] = (j['Neck'][0] + 3.5 * k, j['Neck'][1], 0)
        j['Head'] = (j['Head'][0] + 2.5 * k, j['Head'][1], 0)
        j.update(finger_grip(1.0))
        ik = weapon_hold_ik('Rifle', ads=1.0)
        for key in ('arm_r', 'arm_l'):
            tg = ik[key]['target']
            ik[key]['target'] = (tg[0], tg[1] + 0.045 * k, tg[2] - 0.035 * k)
        return Pose(j, (0, 0, 0), ik)
    return seq_evaluator(Seq([
        (0.0, pose(0, 1.0), 'linear'),
        (0.3, pose(0.3, 0.45), 'in_out'),
        (0.65, pose(0.65, 0.12), 'smooth'),
        (1.0, pose(1.0, 0.0), 'smooth')], loop=False))


# ==================================================== reloading (128..142)
def reload_seq(weapon, kind='tactical', upper=True, prone=False, crouch=False):
    """Parametric reload choreography.

    Left hand: support -> pouch -> mag -> magwell -> insert -> support/charge.
    Right hand: keeps grip, tilts the weapon to meet the magazine.
    kind: tactical | empty | shells | break | bolt | pistol | dual | lmg | cancel
    """
    ads = 0.9 if not prone else 1.0
    spine = ADS_SPINE if not prone else None
    if crouch:
        spine = {'Spine1': (9, -3, 0), 'Spine2': (11, -6, 0), 'Neck': (-7, 4, 0),
                 'Head': (-5, 5, 0),
                 'LeftShoulder': (0, 0, 4), 'RightShoulder': (0, 0, -5)}

    def base_hold():
        if prone:
            p = prone_pose(weapon=weapon, aim=1.0, t=0)
            p.joints.update(finger_grip(1.0))
            return p
        return hold_pose(weapon, ads=ads, spine=spine)

    hold = base_hold()

    def tilted(extra_rx=-14, extra_ry=10, look=6):
        p = base_hold()
        j = dict(p.joints)
        j['Spine2'] = (j.get('Spine2', (0, 0, 0))[0] + 2, -6 - look * 0.4, 0)
        j['Neck'] = (j.get('Neck', (0, 0, 0))[0] + 4, 3, 0)
        j['Head'] = (j.get('Head', (0, 0, 0))[0] + 5 + look, 4, 0)
        r = p.ik['arm_r']
        p.ik = dict(p.ik)
        p.ik['arm_r'] = dict(r)
        p.ik['arm_r']['hand_orient'] = q_from_euler_deg(
            -70 + extra_rx, -10 + extra_ry, 25)
        # weapon rolls so the magwell faces the support hand
        t = p.ik['arm_r']['target']
        p.ik['arm_r']['target'] = (t[0] + 0.02, t[1] - 0.02, t[2] - 0.02)
        return Pose(j, p.hips, p.ik)

    def left_at(target, hand_orient=(-70, 10, -30), fingers=0.7):
        p = tilted()
        p.ik['arm_l'] = {'target': target, 'pole': (-0.45, -0.75, 0.35),
                         'frame': 'chest',
                         'hand_orient': q_from_euler_deg(*hand_orient)}
        j = dict(p.joints)
        # left fingers curl around the magazine
        for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
            for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
                j[f'LeftHand{f}{i}'] = (-base * mul * fingers, 0, 0)
        j['LeftHandThumb1'] = (-25 * fingers, 15 * fingers, 0)
        j['LeftHandThumb2'] = (-45 * fingers, 0, 0)
        j['LeftHandThumb3'] = (-35 * fingers, 0, 0)
        return Pose(j, p.hips, p.ik)

    # chest-frame waypoints
    if prone:
        pouch = (-0.10, -0.46, 0.02)
        magwell = (-0.05, -0.34, 0.30)
        support = (-0.04, -0.44, 0.44)
        charge = (-0.12, -0.30, 0.30)
    else:
        pouch = (-0.05, -0.44, 0.10)          # chest rig, front-left
        magwell = (GRIP[0] + 0.03, GRIP[1] - 0.09, GRIP[2] + 0.02)
        support = WEAPON_HOLD.get(weapon, WEAPON_HOLD['Rifle'])['support'] or \
            (0.06, -0.03, 0.34)
        charge = (GRIP[0] - 0.02, GRIP[1] + 0.10, GRIP[2] - 0.04)

    keys = [(0.0, hold, 'linear')]

    if kind == 'shells':
        # shotgun: repeated shell inserts from the belt
        keys.append((0.14, tilted(-8, 6), 'out'))
        for i in range(3):
            t0 = 0.22 + i * 0.24
            keys.append((t0, left_at((0.10 + 0.03 * i, -0.46, 0.14),
                                     (-60, 20, -45), 0.9), 'out'))
            keys.append((t0 + 0.10, left_at((0.03, -0.34, 0.30 + 0.02 * i),
                                            (-75, 15, -35), 1.0), 'in'))
        keys.append((0.94, hold, 'out'))
        keys.append((1.0, hold, 'smooth'))
    elif kind == 'break':
        # double-barrel: open, two shells, snap shut
        open_p = tilted(-30, -25, 10)
        open_p.ik['arm_l'] = {'target': (0.02, -0.30, 0.38), 'pole': (-0.4, -0.7, 0.4),
                              'frame': 'chest',
                              'hand_orient': q_from_euler_deg(-85, 20, -40)}
        keys += [(0.16, open_p, 'out'), (0.34, open_p, 'linear'),
                 (0.48, left_at((0.10, -0.44, 0.12), (-60, 20, -45), 0.9), 'out'),
                 (0.58, left_at((0.03, -0.32, 0.40), (-85, 15, -30), 1.0), 'in'),
                 (0.72, open_p, 'in_out'), (0.86, open_p, 'linear'),
                 (1.0, hold, 'out')]
    elif kind == 'pistol':
        # one-hand: gun stays aimed, left brings mag to grip bottom
        keys += [(0.16, tilted(-6, 4), 'out'),
                 (0.34, left_at((-0.10, -0.46, 0.14), (-70, 15, -40), 0.9), 'out'),
                 (0.52, left_at((GRIP[0] - 0.02, GRIP[1] - 0.16, GRIP[2] + 0.02),
                                (-85, 10, -25), 1.0), 'in'),
                 (0.62, left_at((GRIP[0] - 0.02, GRIP[1] - 0.19, GRIP[2] + 0.02),
                                (-85, 10, -25), 1.0), 'in'),
                 (0.78, left_at((0.02, -0.40, 0.20), (-70, 15, -35), 0.6), 'out'),
                 (1.0, hold, 'smooth')]
    elif kind == 'dual':
        keys += [(0.16, tilted(-8, 6), 'out'),
                 (0.34, left_at((-0.14, -0.46, 0.12), (-70, 15, -40), 0.9), 'out'),
                 (0.5, left_at((0.24, -0.44, 0.14), (-75, -15, -40), 1.0), 'in'),
                 (0.62, left_at((0.24, -0.47, 0.16), (-75, -15, -40), 1.0), 'in'),
                 (0.78, left_at((-0.14, -0.46, 0.12), (-70, 15, -40), 0.9), 'out'),
                 (0.9, left_at((0.24, -0.44, 0.14), (-75, -15, -40), 1.0), 'in'),
                 (1.0, hold, 'smooth')]
    elif kind == 'lmg':
        keys += [(0.14, tilted(-10, 8), 'out'),
                 (0.3, left_at((-0.14, -0.48, 0.10), (-65, 20, -50), 0.8), 'out'),
                 (0.48, left_at((GRIP[0] + 0.06, GRIP[1] - 0.14, GRIP[2] + 0.10),
                                (-80, 15, -35), 1.0), 'in'),
                 (0.6, left_at((GRIP[0] + 0.06, GRIP[1] - 0.17, GRIP[2] + 0.12),
                               (-80, 15, -35), 1.0), 'in'),
                 (0.74, left_at(support, (-60, 15, -30), 0.5), 'out'),
                 (0.86, left_at(charge, (-75, 10, -25), 0.8), 'out'),
                 (0.93, left_at((charge[0], charge[1], charge[2] - 0.06),
                                (-75, 10, -25), 0.8), 'in'),
                 (1.0, hold, 'smooth')]
    elif kind == 'bolt':
        # sniper: bolt cycle with support hand
        keys += [(0.14, tilted(-8, 8), 'out'),
                 (0.3, left_at((0.02, -0.42, 0.16), (-65, 20, -50), 0.9), 'out'),
                 (0.44, left_at((GRIP[0] - 0.01, GRIP[1] + 0.08, GRIP[2] - 0.06),
                                (-80, 15, -25), 1.0), 'in'),
                 (0.54, left_at((GRIP[0] - 0.01, GRIP[1] + 0.08, GRIP[2] - 0.14),
                                (-80, 15, -25), 1.0), 'in'),
                 (0.66, left_at((GRIP[0] - 0.01, GRIP[1] + 0.08, GRIP[2] - 0.06),
                                (-80, 15, -25), 1.0), 'in'),
                 (0.78, left_at(support, (-60, 15, -30), 0.5), 'out'),
                 (1.0, hold, 'smooth')]
    elif kind == 'empty':
        # magazine out, new mag in, bolt release / charge
        keys += [(0.12, tilted(-12, 8), 'out'),
                 (0.26, left_at(pouch, (-65, 20, -50), 0.8), 'out'),
                 (0.40, left_at(magwell, (-85, 12, -25), 1.0), 'in'),
                 (0.52, left_at((magwell[0], magwell[1] - 0.03, magwell[2]),
                                (-85, 12, -25), 1.0), 'in'),
                 (0.66, left_at((charge[0], charge[1] + 0.02, charge[2]),
                                (-80, 10, -25), 0.9), 'out'),
                 (0.76, left_at((charge[0], charge[1] + 0.02, charge[2] - 0.08),
                                (-80, 10, -25), 0.9), 'in'),
                 (0.86, left_at(support, (-60, 15, -30), 0.5), 'out'),
                 (1.0, hold, 'smooth')]
    elif kind == 'pistol_empty':
        # mag out, mag in, then rack the slide (distinct from tactical)
        slide = (GRIP[0] - 0.01, GRIP[1] + 0.06, GRIP[2] - 0.02)
        keys += [(0.14, tilted(-6, 4), 'out'),
                 (0.30, left_at((-0.10, -0.46, 0.14), (-70, 15, -40), 0.9), 'out'),
                 (0.46, left_at((GRIP[0] - 0.02, GRIP[1] - 0.16, GRIP[2] + 0.02),
                                (-85, 10, -25), 1.0), 'in'),
                 (0.56, left_at((GRIP[0] - 0.02, GRIP[1] - 0.19, GRIP[2] + 0.02),
                                (-85, 10, -25), 1.0), 'in'),
                 (0.70, left_at(slide, (-75, 20, -45), 0.9), 'out'),
                 (0.80, left_at((slide[0], slide[1], slide[2] - 0.07),
                                (-75, 20, -45), 0.9), 'in'),
                 (0.90, left_at(slide, (-75, 20, -45), 0.8), 'out'),
                 (1.0, hold, 'smooth')]
    elif kind == 'cancel':
        keys += [(0.3, tilted(-8, 6), 'out'), (0.5, tilted(-8, 6), 'linear'),
                 (1.0, hold, 'in')]
    else:  # tactical (rifle / smg)
        keys += [(0.12, tilted(-12, 8), 'out'),
                 (0.26, left_at(pouch, (-65, 20, -50), 0.8), 'out'),
                 (0.40, left_at(magwell, (-85, 12, -25), 1.0), 'in'),
                 (0.50, left_at((magwell[0], magwell[1] - 0.03, magwell[2]),
                                (-85, 12, -25), 1.0), 'in'),
                 (0.62, left_at(support, (-60, 15, -30), 0.5), 'out'),
                 (0.78, left_at(charge, (-75, 10, -25), 0.9), 'out'),
                 (0.86, left_at((charge[0], charge[1], charge[2] - 0.07),
                                (-75, 10, -25), 0.9), 'in'),
                 (0.94, left_at(support, (-60, 15, -30), 0.5), 'out'),
                 (1.0, hold, 'smooth')]
    return seq_evaluator(Seq(keys, loop=False))


@register('Rifle_Reload')
def r128(e):
    return reload_seq('Rifle', 'tactical')


@register('Rifle_Empty_Reload')
def r129(e):
    return reload_seq('Rifle', 'empty')


@register('SMG_Reload')
def r130(e):
    return reload_seq('SMG', 'tactical')


@register('SMG_Empty_Reload')
def r131(e):
    return reload_seq('SMG', 'empty')


@register('Shotgun_Reload_Start')
def r132(e):
    return reload_seq('Shotgun', 'shells')


@register('Shotgun_Insert_Shell')
def r133(e):
    # single shell insert (loopable by the runtime)
    def single():
        hold = hold_pose('Shotgun', ads=0.9, spine=ADS_SPINE)
        def left_at(target, ho, fingers):
            p = hold_pose('Shotgun', ads=0.9, spine=ADS_SPINE)
            p.ik['arm_l'] = {'target': target, 'pole': (-0.45, -0.75, 0.35),
                             'frame': 'chest', 'hand_orient': q_from_euler_deg(*ho)}
            j = dict(p.joints)
            for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
                for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
                    j[f'LeftHand{f}{i}'] = (-base * mul * fingers, 0, 0)
            j['LeftHandThumb1'] = (-25 * fingers, 15 * fingers, 0)
            j['LeftHandThumb2'] = (-45 * fingers, 0, 0)
            return Pose(j, p.hips, p.ik)
        return Seq([(0.0, hold, 'linear'),
                    (0.3, left_at((0.12, -0.46, 0.14), (-60, 20, -45), 0.9), 'out'),
                    (0.6, left_at((0.03, -0.33, 0.32), (-75, 15, -35), 1.0), 'in'),
                    (0.85, left_at((0.04, -0.36, 0.30), (-75, 15, -35), 1.0), 'linear'),
                    (1.0, hold, 'smooth')], loop=False)
    return seq_evaluator(single())


@register('Shotgun_Reload_End')
def r134(e):
    return reload_seq('Shotgun', 'cancel')


@register('Double_Barrel_Reload')
def r135(e):
    return reload_seq('Shotgun', 'break')


@register('Sniper_Reload')
def r136(e):
    return reload_seq('Sniper', 'bolt')


@register('Sniper_Empty_Reload')
def r137(e):
    return reload_seq('Sniper', 'empty')


@register('Pistol_Reload')
def r138(e):
    return reload_seq('Pistol', 'pistol')


@register('Pistol_Empty_Reload')
def r139(e):
    return reload_seq('Pistol', 'pistol_empty')


@register('Dual_Pistol_Reload')
def r140(e):
    return reload_seq('Dual_Pistol', 'dual')


@register('LMG_Reload')
def r141(e):
    return reload_seq('LMG', 'lmg')


@register('Reload_Cancel')
def r142(e):
    return reload_seq('Rifle', 'cancel')


@register('Shotgun_Pump')
def s114(e):
    """Pump-action cycle: left hand slides the forend back and forward."""
    hold = hold_pose('Shotgun', ads=0.9, spine=ADS_SPINE)

    def left_at(target, ho, fingers=0.85):
        p = hold_pose('Shotgun', ads=0.9, spine=ADS_SPINE)
        p.ik['arm_l'] = {'target': target, 'pole': (-0.45, -0.75, 0.35),
                         'frame': 'chest', 'hand_orient': q_from_euler_deg(*ho)}
        j = dict(p.joints)
        for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
            for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
                j[f'LeftHand{f}{i}'] = (-base * mul * fingers, 0, 0)
        j['LeftHandThumb1'] = (-25 * fingers, 15 * fingers, 0)
        j['LeftHandThumb2'] = (-45 * fingers, 0, 0)
        # weapon tilts slightly during the rack
        p.ik['arm_r'] = dict(p.ik['arm_r'])
        t = p.ik['arm_r']['target']
        p.ik['arm_r']['target'] = (t[0] + 0.01, t[1] - 0.01, t[2] - 0.02)
        return Pose(j, p.hips, p.ik)

    sup = (0.06, -0.03, 0.34)
    back = (0.06, -0.05, 0.20)
    fwd = (0.06, -0.03, 0.40)
    return seq_evaluator(Seq([
        (0.0, hold, 'linear'),
        (0.22, left_at(sup, (-65, 15, -30)), 'out'),
        (0.45, left_at(back, (-75, 10, -25)), 'in'),
        (0.55, left_at(back, (-75, 10, -25)), 'linear'),
        (0.78, left_at(fwd, (-60, 15, -35)), 'out'),
        (1.0, hold, 'smooth')], loop=False))


@register('Sniper_Bolt')
def s116(e):
    """Bolt cycle: lift, pull back, push forward, lock down."""
    hold = hold_pose('Sniper', ads=1.0, spine=ADS_SPINE)

    def left_at(target, ho, fingers=0.85):
        p = hold_pose('Sniper', ads=1.0, spine=ADS_SPINE)
        p.ik['arm_l'] = {'target': target, 'pole': (-0.45, -0.75, 0.35),
                         'frame': 'chest', 'hand_orient': q_from_euler_deg(*ho)}
        j = dict(p.joints)
        for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
            for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
                j[f'LeftHand{f}{i}'] = (-base * mul * fingers, 0, 0)
        j['LeftHandThumb1'] = (-25 * fingers, 15 * fingers, 0)
        j['LeftHandThumb2'] = (-45 * fingers, 0, 0)
        p.ik['arm_r'] = dict(p.ik['arm_r'])
        t = p.ik['arm_r']['target']
        p.ik['arm_r']['target'] = (t[0] + 0.01, t[1] - 0.01, t[2] - 0.02)
        j2 = dict(p.joints)
        j2['Head'] = (j2.get('Head', (0, 0, 0))[0] + 3, 6, 0)
        return Pose(j2, p.hips, p.ik)

    sup = (0.07, -0.03, 0.44)
    bolt_up = (GRIP[0] - 0.01, GRIP[1] + 0.09, GRIP[2] - 0.06)
    bolt_back = (GRIP[0] - 0.01, GRIP[1] + 0.09, GRIP[2] - 0.16)
    return seq_evaluator(Seq([
        (0.0, hold, 'linear'),
        (0.18, left_at(bolt_up, (-80, 15, -25)), 'out'),
        (0.36, left_at(bolt_back, (-80, 15, -25)), 'in'),
        (0.5, left_at(bolt_back, (-80, 15, -25)), 'linear'),
        (0.68, left_at(bolt_up, (-80, 15, -25)), 'out'),
        (0.84, left_at(sup, (-60, 15, -30)), 'out'),
        (1.0, hold, 'smooth')], loop=False))
