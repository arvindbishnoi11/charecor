"""poses_combat.py — melee (143-154) and grenade/gloo (155-166) builders.

Body-mechanics notes:
- punches rotate the shoulders around the hips (Spine yaw), the fist travels
  in a straight line from guard to target, feet stay planted (x locked);
- kicks chamber (foot rises first) then extend (foot travels forward at
  height) with the support leg auto-dropping to stay in reach;
- swings lead with the hips: torso yaw changes sign across the arc;
- grenade work uses a closed fist on the right hand and two-hand pin pulls.
"""

from anim_core import Pose, q_from_euler_deg
from poses_base import (REST_HIP_Y, ANKLE_H, POLE, Seq, idle_pose,
                        seq_evaluator)
from registry import register

REST_HIP_Z = 0.0298


def fist_close(fingers=1.0):
    j = {}
    for f, base in (('Index', 75), ('Middle', 85), ('Ring', 90), ('Pinky', 95)):
        for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
            j[f'RightHand{f}{i}'] = (-base * mul * fingers, 0, 0)
            j[f'LeftHand{f}{i}'] = (-base * mul * fingers, 0, 0)
    j['RightHandThumb1'] = (-30 * fingers, -20 * fingers, 0)
    j['RightHandThumb2'] = (-55 * fingers, 0, 0)
    j['LeftHandThumb1'] = (-30 * fingers, 20 * fingers, 0)
    j['LeftHandThumb2'] = (-55 * fingers, 0, 0)
    return j


def _mpose(feet_l, feet_r, arms, lean=0.0, yaw=0.0, drop=0.0, fwd=0.0,
           fingers=1.0, pitch_l=0.0, pitch_r=0.0, head=(0.0, 0.0, 0.0)):
    """Melee/action pose: planted stance (auto hip-lower) + custom arm IK."""
    j = {'Spine1': (lean * 0.5, yaw * 0.4, 0),
         'Spine2': (lean * 0.6, yaw * 0.5, 0),
         'Neck': (-lean * 0.4 + head[0], head[1] - yaw * 0.3, 0),
         'Head': (-lean * 0.3 + head[0] * 0.6, head[1] * 0.6, 0),
         'LeftFoot': (pitch_l, 0, 0), 'RightFoot': (pitch_r, 0, 0)}
    j.update(fist_close(fingers))
    ik = {'leg_l': {'target': feet_l, 'pole': POLE['leg_l']},
          'leg_r': {'target': feet_r, 'pole': POLE['leg_r']}}
    ik.update(arms)
    hips = [0.0, -drop, fwd]
    hip_z = hips[2] + REST_HIP_Z
    # auto-lower until planted feet are inside leg reach (3D, stance width
    # included) — keeps IK from dragging ankles off their stance line
    for (fx, fy, fz) in (feet_l, feet_r):
        if fy <= ANKLE_H + 1e-3:
            dx, dz = fx, fz - hip_z
            r2 = 0.88 * 0.88 - dx * dx - dz * dz
            if r2 > 0.02:
                hips[1] = min(hips[1], 0.115 - REST_HIP_Y + (r2 ** 0.5))
    return Pose(j, tuple(hips), ik)


# stance shorthand: planted feet at rest width; accepts an explicit
# (left, right) pair for staggered stances
def stance(a=0.154, b=0.0, pitch_l=0.0, pitch_r=0.0, y=None, z=None):
    if isinstance(a, tuple):
        return (tuple(a), tuple(b))
    z = b if z is None else z
    y = ANKLE_H if y is None else y
    return ((a, y, z), (-a, y, z - 0.001))


GUARD = {
    'arm_l': {'target': (0.16, -0.16, 0.26), 'pole': (-0.5, -0.6, 0.45),
              'frame': 'chest', 'hand_orient': q_from_euler_deg(-75, 10, -25)},
    'arm_r': {'target': (-0.16, -0.16, 0.26), 'pole': (-0.55, -0.6, 0.45),
              'frame': 'chest', 'hand_orient': q_from_euler_deg(-75, -10, 25)},
}


# ---------------------------------------------------------------- 143 Fist_Idle
@register('Fist_Idle')
def m143(e):
    base = idle_pose('alert', weapon=None, t=0)
    st = stance(z=-0.02)
    arms = {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])}

    def at(t, bob):
        j = dict(fist_close(1.0))
        p = _mpose(st[0], st[1], arms, lean=2, drop=0.02 + 0.01 * bob,
                   head=(1, 0, 0))
        return p
    return seq_evaluator(Seq([(0.0, at(0, 0), 'smooth'),
                              (0.5, at(0.5, 1), 'smooth'),
                              (1.0, at(1.0, 0), 'smooth')]))


# ----------------------------------------------------------- 144/145 Punches
def _punch(arm='r', heavy=False):
    if arm == 'r':
        yaw = 22 if heavy else 17
        fist = (-0.05, -0.10, 0.52) if heavy else (-0.07, -0.12, 0.48)
        guard_l, guard_r = GUARD['arm_l'], {
            'target': (-0.24, -0.20, 0.16), 'pole': (-0.6, -0.6, 0.3),
            'frame': 'chest', 'hand_orient': q_from_euler_deg(-70, -15, 35)}
    else:
        yaw = -22 if heavy else -17
        fist = (0.05, -0.10, 0.52) if heavy else (0.07, -0.12, 0.48)
        guard_r, guard_l = GUARD['arm_r'], {
            'target': (0.24, -0.20, 0.16), 'pole': (-0.5, -0.6, 0.3),
            'frame': 'chest', 'hand_orient': q_from_euler_deg(-70, 15, -35)}
    punch = {'target': fist, 'pole': (-0.45 if arm == 'r' else 0.45, -0.55, 0.55),
             'frame': 'chest',
             'hand_orient': q_from_euler_deg(-88, -8 if arm == 'r' else 8,
                                             15 if arm == 'r' else -15)}
    arms_g = {'arm_l': guard_l, 'arm_r': guard_r}
    arms_p = {'arm_l': punch if arm == 'l' else guard_l,
              'arm_r': punch if arm == 'r' else guard_r}
    st = stance(z=-0.02)
    keys = [(0.0, _mpose(*st, arms_g, lean=3, drop=0.03), 'smooth'),
            (0.30, _mpose(*st, arms_g, lean=3, yaw=-yaw * 0.35, drop=0.05,
                          fwd=0.01), 'out'),
            (0.48, _mpose(*st, arms_p, lean=5, yaw=yaw, drop=0.04, fwd=0.03),
             'linear'),
            (0.62, _mpose(*st, arms_p, lean=5, yaw=yaw * 0.9, drop=0.04,
                          fwd=0.03), 'linear'),
            (0.85, _mpose(*st, arms_g, lean=3, yaw=0, drop=0.03), 'out'),
            (1.0, _mpose(*st, arms_g, lean=3, drop=0.03), 'smooth')]
    return seq_evaluator(Seq(keys, loop=False))


@register('Punch_Left')
def m144(e):
    return _punch('l')


@register('Punch_Right')
def m145(e):
    return _punch('r')


@register('Punch_Combo')
def m146(e):
    st = stance(z=-0.02)
    g = {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])}
    pl = {'target': (0.07, -0.12, 0.46), 'pole': (0.45, -0.55, 0.55),
          'frame': 'chest', 'hand_orient': q_from_euler_deg(-88, 8, -15)}
    pr = {'target': (-0.07, -0.12, 0.48), 'pole': (-0.45, -0.55, 0.55),
          'frame': 'chest', 'hand_orient': q_from_euler_deg(-88, -8, 15)}
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, g, lean=3, drop=0.03), 'smooth'),
        (0.16, _mpose(*st, {'arm_l': pl, 'arm_r': g['arm_r']}, lean=4,
                      yaw=-15, drop=0.04, fwd=0.02), 'out'),
        (0.26, _mpose(*st, g, lean=3, yaw=-4, drop=0.04), 'out'),
        (0.42, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': pr}, lean=5,
                      yaw=18, drop=0.04, fwd=0.03), 'out'),
        (0.54, _mpose(*st, g, lean=4, yaw=5, drop=0.04), 'out'),
        (0.72, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': pr}, lean=6,
                      yaw=24, drop=0.05, fwd=0.04), 'out'),
        (1.0, _mpose(*st, g, lean=3, drop=0.03), 'smooth')], loop=False))


@register('Punch_Heavy')
def m147(e):
    return _punch('r', heavy=True)


# --------------------------------------------------------------- 148 Kick_Front
@register('Kick_Front')
def m148(e):
    plant = (0.16, ANKLE_H, -0.05)
    chamber = (-0.13, 0.45, 0.28)
    extend = (-0.11, 0.88, 0.52)
    g = {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])}
    arms_bal = {'arm_l': {'target': (0.28, -0.30, -0.10), 'pole': (-0.5, -0.6, -0.4),
                          'frame': 'chest', 'hand_orient': q_from_euler_deg(-30, 0, -35)},
                'arm_r': {'target': (-0.20, -0.24, 0.18), 'pole': (-0.6, -0.6, 0.3),
                          'frame': 'chest', 'hand_orient': q_from_euler_deg(-60, -10, 30)}}
    return seq_evaluator(Seq([
        (0.0, _mpose(plant, (-0.15, ANKLE_H, -0.06), g, lean=2, drop=0.03), 'smooth'),
        (0.26, _mpose(plant, chamber, arms_bal, lean=-6, drop=0.06, fwd=-0.03,
                      pitch_r=-45), 'out'),
        (0.44, _mpose(plant, extend, arms_bal, lean=-12, drop=0.08, fwd=-0.05,
                      pitch_r=-85), 'out'),
        (0.58, _mpose(plant, extend, arms_bal, lean=-12, drop=0.08, fwd=-0.05,
                      pitch_r=-85), 'linear'),
        (0.78, _mpose(plant, chamber, arms_bal, lean=-4, drop=0.05, pitch_r=-40),
         'in'),
        (1.0, _mpose(plant, (-0.15, ANKLE_H, -0.06), g, lean=2, drop=0.03), 'smooth')],
        loop=False))


# ------------------------------------------------------- 149/150 Melee equip
def _melee_equip_anim(e):
    st = stance(z=-0.02)
    open_h = {'target': (0.19, -0.44, 0.02), 'pole': (-0.5, -0.6, -0.4),
              'frame': 'chest', 'hand_orient': q_from_euler_deg(-8, 0, -14)}
    hip_r = {'target': (-0.24, -0.44, -0.02), 'pole': (-0.6, -0.5, -0.4),
             'frame': 'chest', 'hand_orient': q_from_euler_deg(-20, -25, 45)}
    g = {'arm_l': dict(open_h), 'arm_r': dict(open_h)}
    return st, g, hip_r


@register('Melee_Equip')
def m149(e):
    st, g, hip_r = _melee_equip_anim(e)
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, g, lean=1, drop=0.02), 'smooth'),
        (0.5, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': hip_r}, lean=3,
                     yaw=6, drop=0.03, head=(6, -8, 0)), 'out'),
        (1.0, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': hip_r}, lean=3,
                     yaw=6, drop=0.03, head=(6, -8, 0), fingers=0.55), 'smooth')],
        loop=False))


@register('Melee_Unequip')
def m150(e):
    st, g, hip_r = _melee_equip_anim(e)
    held = {'target': (-0.24, -0.44, -0.02), 'pole': (-0.6, -0.5, -0.4),
            'frame': 'chest', 'hand_orient': q_from_euler_deg(-20, -25, 45)}
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': held}, lean=3, yaw=6,
                     drop=0.03, fingers=0.55), 'smooth'),
        (0.55, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': hip_r}, lean=3,
                      yaw=4, drop=0.03, fingers=0.8), 'out'),
        (1.0, _mpose(*st, g, lean=1, drop=0.02), 'smooth')], loop=False))


# --------------------------------------------------------- 151-153 swings
def _swing(kind):
    st = stance(z=-0.03)
    g = {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])}
    if kind == 'right':      # right-to-left horizontal
        wind = {'target': (-0.34, -0.26, -0.16), 'pole': (-0.6, -0.5, -0.5),
                'frame': 'chest', 'hand_orient': q_from_euler_deg(-40, -45, 60)}
        through = {'target': (0.34, -0.12, 0.34), 'pole': (0.4, -0.5, 0.5),
                   'frame': 'chest', 'hand_orient': q_from_euler_deg(-80, 30, -40)}
        yaws = (-26, 30)
    elif kind == 'left':     # left-to-right horizontal
        wind = {'target': (0.34, -0.26, -0.16), 'pole': (0.4, -0.5, -0.5),
                'frame': 'chest', 'hand_orient': q_from_euler_deg(-40, 45, -60)}
        through = {'target': (-0.34, -0.12, 0.34), 'pole': (-0.6, -0.5, 0.5),
                   'frame': 'chest', 'hand_orient': q_from_euler_deg(-80, -30, 40)}
        yaws = (26, -30)
    else:                    # overhead chop
        wind = {'target': (-0.20, 0.16, -0.14), 'pole': (-0.55, -0.4, -0.5),
                'frame': 'chest', 'hand_orient': q_from_euler_deg(-150, -20, 30)}
        through = {'target': (0.04, -0.44, 0.40), 'pole': (0.2, -0.5, 0.5),
                   'frame': 'chest', 'hand_orient': q_from_euler_deg(-40, 5, -10)}
        yaws = (-14, 10)
    arms_w = {'arm_l': dict(GUARD['arm_l']), 'arm_r': wind}
    arms_t = {'arm_l': {'target': (0.10, -0.30, 0.30), 'pole': (0.3, -0.6, 0.4),
                        'frame': 'chest', 'hand_orient': q_from_euler_deg(-70, 10, -25)},
              'arm_r': through}
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, g, lean=2, drop=0.03), 'smooth'),
        (0.30, _mpose(*st, arms_w, lean=-4, yaw=yaws[0], drop=0.05, fwd=-0.02),
         'out'),
        (0.44, _mpose(*st, arms_w, lean=-5, yaw=yaws[0] * 1.1, drop=0.06,
                      fwd=-0.03), 'linear'),
        (0.62, _mpose(*st, arms_t, lean=8, yaw=yaws[1], drop=0.05, fwd=0.04),
         'out'),
        (0.76, _mpose(*st, arms_t, lean=7, yaw=yaws[1] * 0.8, drop=0.05,
                      fwd=0.03), 'linear'),
        (1.0, _mpose(*st, g, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Melee_Swing_Left')
def m151(e):
    return _swing('left')


@register('Melee_Swing_Right')
def m152(e):
    return _swing('right')


@register('Melee_Overhead')
def m153(e):
    return _swing('over')


# ----------------------------------------------------------- 154 Melee_Inspect
@register('Melee_Inspect')
def m154(e):
    st = stance(z=-0.02)
    g = {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])}
    look = {'target': (-0.10, -0.14, 0.34), 'pole': (-0.5, -0.55, 0.4),
            'frame': 'chest', 'hand_orient': q_from_euler_deg(-60, -30, 40)}
    twist = {'target': (-0.06, -0.10, 0.36), 'pole': (-0.5, -0.5, 0.4),
             'frame': 'chest', 'hand_orient': q_from_euler_deg(-60, 40, -30)}
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, g, lean=1, drop=0.02), 'smooth'),
        (0.35, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': look}, lean=8,
                      yaw=8, drop=0.03, head=(14, 6, 0), fingers=0.6), 'out'),
        (0.6, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': twist}, lean=8,
                     yaw=8, drop=0.03, head=(14, 6, 0), fingers=0.6), 'out'),
        (1.0, _mpose(*st, g, lean=1, drop=0.02), 'smooth')], loop=False))


# ====================================================== grenades / gloo 155-166
def _grip_r(target, pole=None, orient=(-75, -10, 25)):
    return {'target': target, 'pole': pole or (-0.55, -0.6, 0.4),
            'frame': 'chest', 'hand_orient': q_from_euler_deg(*orient)}


def _grip_l(target, pole=None, orient=(-75, 10, -25)):
    return {'target': target, 'pole': pole or (-0.5, -0.6, 0.4),
            'frame': 'chest', 'hand_orient': q_from_euler_deg(*orient)}


@register('Grenade_Equip')
def g155(e):
    st = stance(z=-0.02)
    g = {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])}
    rig = _grip_r((-0.22, -0.36, 0.14), orient=(-45, -30, 50))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, g, lean=1, drop=0.02), 'smooth'),
        (0.55, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': rig}, lean=5,
                      yaw=8, drop=0.03, head=(8, -6, 0)), 'out'),
        (1.0, _mpose(*st, {'arm_l': g['arm_l'], 'arm_r': rig}, lean=5, yaw=8,
                     drop=0.03, head=(8, -6, 0), fingers=0.5), 'smooth')],
        loop=False))


@register('Grenade_Hold')
def g156(e):
    st = stance(z=-0.02)
    hold = _grip_r((-0.24, -0.12, 0.10), orient=(-95, -20, 40))
    guard_l = _grip_l((0.14, -0.18, 0.22))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': guard_l, 'arm_r': hold}, lean=3, yaw=6,
                     drop=0.03, fingers=0.5), 'smooth'),
        (0.5, _mpose(*st, {'arm_l': guard_l, 'arm_r': hold}, lean=4, yaw=7,
                     drop=0.05 + 0.01, head=(2, -4, 0), fingers=0.5), 'smooth'),
        (1.0, _mpose(*st, {'arm_l': guard_l, 'arm_r': hold}, lean=3, yaw=6,
                     drop=0.03, fingers=0.5), 'smooth')]))


@register('Grenade_Prepare')
def g157(e):
    st = stance(z=-0.02)
    hold = _grip_r((-0.20, -0.14, 0.14), orient=(-95, -15, 35))
    pin = _grip_l((-0.16, -0.10, 0.18), orient=(-80, 30, -40))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': _grip_l((0.14, -0.18, 0.22)), 'arm_r': hold},
                     lean=3, yaw=6, drop=0.03, fingers=0.5), 'smooth'),
        (0.45, _mpose(*st, {'arm_l': pin, 'arm_r': hold}, lean=6, yaw=8,
                      drop=0.04, head=(10, -4, 0), fingers=0.5), 'out'),
        (0.6, _mpose(*st, {'arm_l': pin, 'arm_r': hold}, lean=6, yaw=8,
                     drop=0.04, head=(10, -4, 0), fingers=0.5), 'linear'),
        (0.78, _mpose(*st, {'arm_l': _grip_l((-0.13, -0.16, 0.16),
                                              orient=(-70, 25, -35)), 'arm_r': hold},
                      lean=5, yaw=7, drop=0.04, fingers=0.5), 'out'),
        (1.0, _mpose(*st, {'arm_l': _grip_l((0.14, -0.18, 0.22)), 'arm_r': hold},
                     lean=3, yaw=6, drop=0.03, fingers=0.5), 'smooth')],
        loop=False))


@register('Grenade_Aim')
def g158(e):
    st = stance((0.17, ANKLE_H, 0.05), (-0.17, ANKLE_H, -0.14))
    back = _grip_r((-0.30, 0.10, -0.20), pole=(-0.6, -0.3, -0.6),
                   orient=(-150, -30, 45))
    balance = _grip_l((0.24, -0.26, -0.06), orient=(-25, 0, -40))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': _grip_l((0.14, -0.18, 0.22)),
                           'arm_r': _grip_r((-0.20, -0.14, 0.14))},
                     lean=3, yaw=6, drop=0.04, fingers=0.5), 'smooth'),
        (0.55, _mpose(*st, {'arm_l': balance, 'arm_r': back}, lean=-8,
                      yaw=24, drop=0.09, fwd=-0.05, head=(-4, 8, 0),
                      fingers=0.5), 'out'),
        (1.0, _mpose(*st, {'arm_l': balance, 'arm_r': back}, lean=-8, yaw=24,
                     drop=0.09, fwd=-0.05, head=(-4, 8, 0), fingers=0.5), 'smooth')],
        loop=False))


@register('Grenade_Throw')
def g159(e):
    st = stance((0.17, ANKLE_H, 0.06), (-0.17, ANKLE_H, -0.15))
    back = _grip_r((-0.30, 0.10, -0.20), pole=(-0.6, -0.3, -0.6),
                   orient=(-150, -30, 45))
    release = _grip_r((-0.04, -0.02, 0.46), pole=(-0.3, -0.5, 0.6),
                      orient=(-100, -5, 10))
    balance_b = _grip_l((0.24, -0.26, -0.06), orient=(-25, 0, -40))
    balance_f = _grip_l((0.26, -0.34, 0.10), orient=(-40, 0, -35))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': balance_b, 'arm_r': back}, lean=-8,
                     yaw=24, drop=0.09, fwd=-0.05, fingers=0.5), 'smooth'),
        (0.34, _mpose(*st, {'arm_l': balance_b, 'arm_r': back}, lean=-9,
                      yaw=27, drop=0.10, fwd=-0.06, fingers=0.5), 'linear'),
        (0.58, _mpose(*st, {'arm_l': balance_f, 'arm_r': release}, lean=14,
                      yaw=-16, drop=0.05, fwd=0.06, head=(4, -4, 0),
                      fingers=0.15), 'out'),
        (0.72, _mpose(*st, {'arm_l': balance_f, 'arm_r': release}, lean=13,
                      yaw=-14, drop=0.05, fwd=0.05, fingers=0.15), 'linear'),
        (1.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=3, drop=0.03), 'smooth')], loop=False))


@register('Grenade_Throw_Low')
def g160(e):
    st = stance((0.17, ANKLE_H, 0.04), (-0.17, ANKLE_H, -0.13))
    low_back = _grip_r((-0.26, -0.46, -0.22), pole=(-0.6, -0.7, -0.5),
                       orient=(15, -35, 55))
    release = _grip_r((-0.05, -0.40, 0.42), pole=(-0.3, -0.8, 0.5),
                      orient=(-25, -5, 10))
    balance = _grip_l((0.22, -0.40, -0.10), orient=(-15, 0, -35))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': balance, 'arm_r': low_back}, lean=16,
                     yaw=18, drop=0.16, fwd=-0.02, fingers=0.5), 'smooth'),
        (0.3, _mpose(*st, {'arm_l': balance, 'arm_r': low_back}, lean=18,
                     yaw=21, drop=0.18, fingers=0.5), 'linear'),
        (0.6, _mpose(*st, {'arm_l': balance, 'arm_r': release}, lean=6,
                     yaw=-12, drop=0.10, fwd=0.05, fingers=0.15), 'out'),
        (1.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=3, drop=0.03), 'smooth')], loop=False))


@register('Grenade_Cancel')
def g161(e):
    st = stance(z=-0.02)
    hold = _grip_r((-0.24, -0.12, 0.10), orient=(-95, -20, 40))
    rig = _grip_r((-0.22, -0.36, 0.14), orient=(-45, -30, 50))
    guard_l = _grip_l((0.14, -0.18, 0.22))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': guard_l, 'arm_r': hold}, lean=3, yaw=6,
                     drop=0.03, fingers=0.5), 'smooth'),
        (0.5, _mpose(*st, {'arm_l': guard_l, 'arm_r': rig}, lean=5, yaw=8,
                     drop=0.04, head=(8, -6, 0), fingers=0.6), 'out'),
        (1.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=1, drop=0.02), 'smooth')], loop=False))


@register('Smoke_Throw')
def g162(e):
    # side-arm toss: shallower wind-up, casual release at chest height
    st = stance((0.17, ANKLE_H, 0.04), (-0.17, ANKLE_H, -0.12))
    back = _grip_r((-0.28, -0.06, -0.16), pole=(-0.6, -0.45, -0.55),
                   orient=(-120, -25, 45))
    release = _grip_r((-0.06, -0.16, 0.42), pole=(-0.3, -0.55, 0.6),
                      orient=(-85, -5, 15))
    balance_b = _grip_l((0.22, -0.30, -0.04), orient=(-30, 0, -40))
    balance_f = _grip_l((0.24, -0.36, 0.08), orient=(-45, 0, -35))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': balance_b, 'arm_r': back}, lean=-4,
                     yaw=16, drop=0.07, fwd=-0.03, fingers=0.5), 'smooth'),
        (0.36, _mpose(*st, {'arm_l': balance_b, 'arm_r': back}, lean=-5,
                      yaw=18, drop=0.08, fingers=0.5), 'linear'),
        (0.62, _mpose(*st, {'arm_l': balance_f, 'arm_r': release}, lean=10,
                      yaw=-10, drop=0.04, fwd=0.04, fingers=0.15), 'out'),
        (1.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=3, drop=0.03), 'smooth')], loop=False))


@register('GlooWall_Equip')
def g163(e):
    # reach to the gloo-pad slot on the rig and bring the panel forward
    st = stance(z=-0.02)
    rig = _grip_r((-0.23, -0.40, 0.06), orient=(-40, -30, 55))
    carry = _grip_l((0.16, -0.34, 0.30), orient=(-75, 15, -30))
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=1, drop=0.02), 'smooth'),
        (0.55, _mpose(*st, {'arm_l': carry, 'arm_r': rig}, lean=5, yaw=8,
                      drop=0.04, head=(8, -6, 0), fingers=0.5), 'out'),
        (1.0, _mpose(*st, {'arm_l': carry, 'arm_r': rig}, lean=5, yaw=8,
                     drop=0.04, head=(8, -6, 0), fingers=0.55), 'smooth')],
        loop=False))


@register('GlooWall_Aim')
def g164a(e):
    # panel raised low in front, sightline down over it
    st = stance((0.16, ANKLE_H, 0.04), (-0.16, ANKLE_H, -0.12))
    low = {'arm_l': _grip_l((0.18, -0.38, 0.36), orient=(-65, 15, -30)),
           'arm_r': _grip_r((-0.18, -0.38, 0.36), orient=(-65, -15, 30))}
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=2, drop=0.03), 'smooth'),
        (0.6, _mpose(*st, low, lean=16, drop=0.20, fwd=0.03, head=(14, 0, 0),
                     fingers=0.45), 'out'),
        (1.0, _mpose(*st, low, lean=15, drop=0.19, fwd=0.03, head=(13, 0, 0),
                     fingers=0.45), 'smooth')], loop=False))


@register('GlooWall_Place')
def g163b(e):
    st = stance((0.16, ANKLE_H, 0.04), (-0.16, ANKLE_H, -0.12))
    crouch_drop = 0.34
    push = {'arm_l': _grip_l((0.16, -0.34, 0.44), orient=(-75, 15, -30)),
            'arm_r': _grip_r((-0.16, -0.34, 0.44), orient=(-75, -15, 30))}
    chest_in = {'arm_l': _grip_l((0.18, -0.40, 0.24), orient=(-60, 15, -30)),
                'arm_r': _grip_r((-0.18, -0.40, 0.24), orient=(-60, -15, 30))}
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=2, drop=0.03), 'smooth'),
        (0.3, _mpose(*st, chest_in, lean=20, yaw=-8, drop=crouch_drop * 0.8,
                     fwd=0.03), 'out'),
        (0.55, _mpose(*st, push, lean=26, yaw=0, drop=crouch_drop, fwd=0.06,
                      fingers=0.2), 'out'),
        (0.72, _mpose(*st, push, lean=25, drop=crouch_drop, fwd=0.06,
                      fingers=0.2), 'linear'),
        (1.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=2, drop=0.03), 'smooth')], loop=False))


@register('GlooWall_Cancel')
def g164c(e):
    st = stance((0.16, ANKLE_H, 0.02), (-0.16, ANKLE_H, -0.10))
    chest_in = {'arm_l': _grip_l((0.18, -0.40, 0.24), orient=(-60, 15, -30)),
                'arm_r': _grip_r((-0.18, -0.40, 0.24), orient=(-60, -15, 30))}
    return seq_evaluator(Seq([
        (0.0, _mpose(*st, chest_in, lean=22, drop=0.30, fwd=0.04), 'smooth'),
        (0.5, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=8, drop=0.12), 'out'),
        (1.0, _mpose(*st, {'arm_l': dict(GUARD['arm_l']), 'arm_r': dict(GUARD['arm_r'])},
                     lean=2, drop=0.03), 'smooth')], loop=False))



