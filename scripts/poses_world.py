"""poses_world.py — knockdown/revive (197-208) and environmental (209-223).

Knockdown clips run on the deck: fall, arm-drag crawls (in-place for
network movement), limp death, and the reviver's bend/kneel set.
Environmental clips are everyday interactions: pickups bend at the hips
with planted feet, vaults pop the hips over an obstacle with feet lifted
straight (constant X keeps stance paths valid), ladders cycle arms/legs
alternately in place.
"""

from anim_core import Pose, q_from_euler_deg, q_mul, smoothstep
from poses_base import REST_HIP_Y, ANKLE_H, POLE, Seq, seq_evaluator
from registry import register
import math

REST_HIP_Z = 0.0298


def arm(target, pole, orient, frame='chest'):
    return {'target': target, 'pole': pole, 'frame': frame,
            'hand_orient': q_from_euler_deg(*orient)}


def fist(fingers=0.85, side='both'):
    j = {}
    sides = ('Left', 'Right') if side == 'both' else (side,)
    for s in sides:
        for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
            for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
                j[f'{s}Hand{f}{i}'] = (-base * mul * fingers, 0, 0)
        j[f'{s}HandThumb1'] = (-25 * fingers, 18 * fingers, 0)
        j[f'{s}HandThumb2'] = (-50 * fingers, 0, 0)
    return j


def _pose(feet_l, feet_r, arms, lean=0.0, yaw=0.0, drop=0.0, fwd=0.0,
          head=(0.0, 0.0, 0.0), fingers=None, roll=0.0,
          pitch_l=0.0, pitch_r=0.0):
    j = {'Spine1': (lean * 0.5, yaw * 0.4, roll * 0.5),
         'Spine2': (lean * 0.6, yaw * 0.5, roll * 0.6),
         'Neck': (-lean * 0.45 + head[0], head[1] - yaw * 0.25, head[2]),
         'Head': (-lean * 0.3 + head[0] * 0.6, head[1] * 0.6, head[2] * 0.6),
         'LeftFoot': (pitch_l, 0, 0), 'RightFoot': (pitch_r, 0, 0)}
    if fingers is not None:
        j.update(fist(fingers))
    ik = {'leg_l': {'target': feet_l, 'pole': POLE['leg_l']},
          'leg_r': {'target': feet_r, 'pole': POLE['leg_r']}}
    ik.update(arms)
    hips = [0.0, -drop, fwd]
    hip_z = hips[2] + REST_HIP_Z
    for (fx, fy, fz) in (feet_l, feet_r):
        if fy <= ANKLE_H + 1e-3:
            r2 = 0.88 * 0.88 - fx * fx - (fz - hip_z) ** 2
            if r2 > 0.02:
                hips[1] = min(hips[1], 0.115 - REST_HIP_Y + math.sqrt(r2))
    return Pose(j, tuple(hips), ik)


def stance(z=-0.02, w=0.154, y=None):
    y = ANKLE_H if y is None else y
    return ((w, y, z), (-w, y, z - 0.001))


def lying(hip_y=0.155, hip_z=0.10, hip_x=0.0, lean=84, yaw=6,
          arm_l=None, arm_r=None, head=(38, 8, 0), feet=None):
    """Face-down deck pose (the knocked-down rest state)."""
    feet = feet or ((0.154, ANKLE_H, -0.03), (-0.154, ANKLE_H, -0.031))
    arm_l = arm_l or arm((0.24, -0.26, 0.30), (0.3, -0.7, 0.5), (-75, 0, -35))
    arm_r = arm_r or arm((-0.24, -0.26, 0.30), (-0.35, -0.7, 0.5), (-75, 0, 35))
    j = {'Spine1': (lean * 0.45, yaw * 0.4, 0),
         'Spine2': (lean * 0.55, yaw * 0.5, 0),
         'Neck': (-lean * 0.25 + head[0], head[1], 0),
         'Head': (-lean * 0.2 + head[0] * 0.6, head[1] * 0.6, 0),
         'LeftFoot': (14, 0, 0), 'RightFoot': (10, 0, 0)}
    ik = {'leg_l': {'target': feet[0], 'pole': POLE['leg_l']},
          'leg_r': {'target': feet[1], 'pole': POLE['leg_r']},
          'arm_l': arm_l, 'arm_r': arm_r}
    # Pose.hips is rest-relative: convert intended WORLD pelvis position
    return Pose(j, (hip_x - 0.0001, hip_y - REST_HIP_Y, hip_z - REST_HIP_Z),
                ik)


# ================================================== knockdown / revive 197-208
@register('Knockdown_Start')
def k197(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    catch = {'arm_l': arm((0.24, -0.30, 0.20), (0.3, -0.7, 0.5), (-70, 10, -35)),
             'arm_r': arm((-0.24, -0.30, 0.20), (-0.35, -0.7, 0.5), (-70, -10, 35))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.30, _pose(*st, catch, lean=26, drop=0.34, fwd=0.05,
                     head=(24, 0, 0)), 'out'),
        (0.62, lying(0.55, 0.06, 0, 46, 4, catch['arm_l'], catch['arm_r'],
                     (28, 4, 0)), 'in'),
        (1.0, lying(0.155, 0.10, 0, 84, 6, head=(38, 8, 0)), 'smooth')],
        loop=False))


@register('Knockdown_Idle')
def k198(e):
    def at(u):
        b = math.sin(u * math.pi * 2)
        return lying(0.155 + 0.006 * (0.5 + 0.5 * b), 0.10, 0, 84, 6,
                     head=(38 + 2 * b, 8, 0))
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


def _drag_crawl(forward=True, lateral=0):
    """Arm-drag crawl in place: arms reach and pull, torso undulates."""
    def at(u):
        p = 0.5 - 0.5 * math.cos(u * math.pi * 2)   # 0..1..0
        q = math.sin(u * math.pi * 2)               # +..-..
        dz = (0.14 * p) if forward else (-0.14 * p)
        # lateral sway uses the p phase so it is non-zero at key times 0.5
        dx = 0.12 * p * lateral
        # arms: one reaches while the other pulls (opposite phase)
        r_reach = 0.5 + 0.5 * (q if forward else -q)
        l_reach = 1.0 - r_reach
        rl = (0.20 - 0.10 * r_reach, -0.24 + 0.04 * r_reach,
              0.10 + 0.34 * r_reach)
        rr = (-0.20 + 0.10 * l_reach, -0.24 + 0.04 * l_reach,
              0.10 + 0.34 * l_reach)
        if lateral:
            rl = (rl[0] + 0.08 * lateral * p, rl[1], rl[2])
            rr = (rr[0] + 0.08 * lateral * p, rr[1], rr[2])
        hip_y = 0.155 + 0.012 * p
        hip_z = 0.10 + dz
        hip_x = dx
        feet = ((0.154, ANKLE_H, -0.03 + 0.02 * p),
                (-0.154, ANKLE_H, -0.031 + 0.02 * p))
        arm_l = arm(rl, (0.3, -0.7, 0.5), (-70 - 10 * r_reach, 10, -35))
        arm_r = arm(rr, (-0.35, -0.7, 0.5), (-70 - 10 * l_reach, -10, 35))
        return lying(hip_y, hip_z, hip_x, 84 + 3 * p, 6 + 7 * p * lateral,
                     arm_l, arm_r, (38 + 4 * p, 8 + 5 * p * lateral, 0), feet)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Knockdown_Crawl_Forward')
def k199(e):
    return _drag_crawl(forward=True)


@register('Knockdown_Crawl_Backward')
def k200(e):
    return _drag_crawl(forward=False)


@register('Knockdown_Crawl_Left')
def k201(e):
    return _drag_crawl(forward=True, lateral=1)


@register('Knockdown_Crawl_Right')
def k202(e):
    return _drag_crawl(forward=True, lateral=-1)


@register('Knockdown_Death')
def k203(e):
    start = lying(0.155, 0.10, 0, 84, 6, head=(38, 8, 0))

    def limp(u):
        s = smoothstep(u)
        head_y = 38 - 20 * s
        return lying(0.152 - 0.004 * s, 0.10, 0, 84 - 6 * s, 6 - 4 * s,
                     head=(head_y, 8 - 6 * s, 0))
    return seq_evaluator(Seq([(0.0, start, 'smooth'),
                              (0.55, limp(0.6), 'in'),
                              (1.0, limp(1.0), 'smooth')], loop=False))


@register('Revive_Start')
def k204(e):
    """Reviver bends toward the downed ally."""
    st = stance(z=-0.02, w=0.17)
    reach_d = {'arm_l': arm((0.20, -0.44, 0.04), (-0.5, -0.6, -0.3), (-8, 0, -14)),
               'arm_r': arm((-0.16, -0.42, 0.34), (-0.4, -0.75, 0.55),
                            (-75, -20, 35))}
    down = {'arm_l': arm((0.22, -0.40, 0.10), (-0.5, -0.6, -0.2), (-25, 0, -30)),
            'arm_r': arm((-0.14, -0.50, 0.44), (-0.4, -0.8, 0.6),
                         (-60, -25, 40))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, reach_d, lean=2, drop=0.03), 'smooth'),
        (0.55, _pose(*st, down, lean=34, drop=0.44, fwd=0.10,
                     head=(30, -6, 0), fingers=0.35), 'out'),
        (1.0, _pose(*st, down, lean=35, drop=0.46, fwd=0.11,
                    head=(31, -6, 0), fingers=0.35), 'smooth')], loop=False))


@register('Revive_Loop')
def k205(e):
    st = stance(z=-0.02, w=0.17)
    down = {'arm_l': arm((0.22, -0.40, 0.10), (-0.5, -0.6, -0.2), (-25, 0, -30)),
            'arm_r': arm((-0.14, -0.50, 0.44), (-0.4, -0.8, 0.6),
                         (-60, -25, 40))}

    def at(u):
        p = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        return _pose(*st, down, lean=35 + 1.5 * p, drop=0.46 + 0.015 * p,
                     fwd=0.11, head=(31, -6, 0), fingers=0.35 + 0.08 * p)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Revive_Finish')
def k206(e):
    st = stance(z=-0.02, w=0.17)
    down = {'arm_l': arm((0.22, -0.40, 0.10), (-0.5, -0.6, -0.2), (-25, 0, -30)),
            'arm_r': arm((-0.14, -0.50, 0.44), (-0.4, -0.8, 0.6),
                         (-60, -25, 40))}
    rise = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, down, lean=35, drop=0.46, fwd=0.11, head=(31, -6, 0),
                    fingers=0.4), 'smooth'),
        (0.5, _pose(*st, rise, lean=14, drop=0.18, head=(12, 0, 0)), 'out'),
        (1.0, _pose(*st, rise, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Being_Revived')
def k207(e):
    """Downed player while being worked on: head lifts, arm shifts."""
    def at(u):
        p = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        arm_l = arm((0.24 - 0.04 * p, -0.26 + 0.03 * p, 0.30 + 0.08 * p),
                    (0.3, -0.7, 0.5), (-75 + 8 * p, 0, -35))
        arm_r = arm((-0.24, -0.26, 0.30), (-0.35, -0.7, 0.5), (-75, 0, 35))
        return lying(0.155 + 0.008 * p, 0.10, 0, 84 + 4 * p, 6,
                     arm_l, arm_r, (40 + 6 * p, 8 - 4 * p, 0))
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Self_Revive')
def k208(e):
    """Struggle up from the deck to a kneel."""
    feet = ((0.154, ANKLE_H, -0.03), (-0.154, ANKLE_H, -0.031))
    push = {'arm_l': arm((0.22, -0.42, 0.24), (0.3, -0.8, 0.5), (-70, 10, -35)),
            'arm_r': arm((-0.22, -0.42, 0.24), (-0.35, -0.8, 0.5),
                         (-70, -10, 35))}
    kneel_l = arm((0.20, -0.44, 0.10), (0.3, -0.7, 0.4), (-45, 10, -35))
    kneel_r = arm((-0.20, -0.44, 0.10), (-0.35, -0.7, 0.4), (-45, -10, 35))
    kneel = ((0.154, 0.42, 0.10), (-0.154, 0.42, -0.24))
    return seq_evaluator(Seq([
        (0.0, lying(0.155, 0.10, 0, 84, 6, head=(38, 8, 0), feet=feet), 'smooth'),
        (0.34, lying(0.34, 0.08, 0, 60, 4, push['arm_l'], push['arm_r'],
                     (30, 4, 0), feet=feet), 'in'),
        (0.66, _pose(kneel[0], kneel[1], {'arm_l': kneel_l, 'arm_r': kneel_r},
                     lean=24, drop=0.62, fwd=0.04, head=(18, 0, 0),
                     pitch_r=-30), 'out'),
        (1.0, _pose(kneel[0], kneel[1], {'arm_l': kneel_l, 'arm_r': kneel_r},
                    lean=22, drop=0.60, fwd=0.04, head=(16, 0, 0),
                    pitch_r=-30), 'smooth')], loop=False))


# ================================================== environmental 209-223
@register('Pickup_Ground')
def w209(e):
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    floor = {'arm_l': idle['arm_l'],
             'arm_r': arm((-0.10, -0.72, 0.36), (-0.4, -0.85, 0.6),
                          (-35, -25, 45))}
    grab = {'arm_l': idle['arm_l'],
            'arm_r': arm((-0.10, -0.74, 0.38), (-0.4, -0.85, 0.6),
                         (-30, -25, 45))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.4, _pose(*st, floor, lean=44, drop=0.62, fwd=0.12,
                    head=(36, -6, 0), fingers=0.3), 'out'),
        (0.58, _pose(*st, grab, lean=45, drop=0.64, fwd=0.13,
                     head=(38, -6, 0), fingers=0.55), 'linear'),
        (0.78, _pose(*st, {'arm_l': idle['arm_l'],
                           'arm_r': arm((-0.16, -0.40, 0.16), (-0.5, -0.7, 0.4),
                                        (-60, -20, 40))},
                     lean=16, drop=0.20, head=(12, -4, 0), fingers=0.55), 'out'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Pickup_Standing')
def w210(e):
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    floor = {'arm_l': idle['arm_l'],
             'arm_r': arm((-0.11, -0.58, 0.34), (-0.4, -0.8, 0.6),
                          (-50, -25, 45))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.42, _pose(*st, floor, lean=30, drop=0.30, fwd=0.08,
                     head=(24, -5, 0), fingers=0.3), 'out'),
        (0.6, _pose(*st, floor, lean=31, drop=0.31, fwd=0.08,
                    head=(25, -5, 0), fingers=0.55), 'linear'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Pickup_Weapon')
def w211(e):
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    floor = {'arm_l': idle['arm_l'],
             'arm_r': arm((-0.10, -0.70, 0.38), (-0.4, -0.85, 0.6),
                          (-35, -25, 45))}
    inspect = {'arm_l': arm((0.16, -0.30, 0.28), (0.35, -0.7, 0.5),
                            (-80, 15, -30)),
               'arm_r': arm((-0.14, -0.32, 0.26), (-0.4, -0.7, 0.5),
                            (-80, -15, 30))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.34, _pose(*st, floor, lean=42, drop=0.58, fwd=0.12,
                     head=(34, -6, 0), fingers=0.3), 'out'),
        (0.5, _pose(*st, floor, lean=43, drop=0.60, fwd=0.12,
                    head=(36, -6, 0), fingers=0.6), 'linear'),
        (0.76, _pose(*st, inspect, lean=10, drop=0.10, head=(14, 0, 0),
                     fingers=0.55), 'out'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Pickup_Ammo')
def w212(e):
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    quick = {'arm_l': idle['arm_l'],
             'arm_r': arm((-0.11, -0.62, 0.32), (-0.4, -0.8, 0.6),
                          (-45, -25, 45))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.3, _pose(*st, quick, lean=34, drop=0.40, fwd=0.09,
                    head=(28, -5, 0), fingers=0.35), 'out'),
        (0.48, _pose(*st, quick, lean=35, drop=0.41, fwd=0.09,
                     head=(29, -5, 0), fingers=0.6), 'linear'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Loot_Box_Open')
def w213(e):
    st = stance(z=-0.02, w=0.17)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    crouch = {'arm_l': arm((0.16, -0.44, 0.28), (0.35, -0.8, 0.5),
                           (-70, 15, -30)),
              'arm_r': arm((-0.16, -0.44, 0.28), (-0.4, -0.8, 0.5),
                           (-70, -15, 30))}
    flip = {'arm_l': arm((0.16, -0.40, 0.36), (0.35, -0.75, 0.6),
                         (-85, 15, -30)),
            'arm_r': arm((-0.10, -0.48, 0.44), (-0.4, -0.8, 0.65),
                         (-60, -20, 35))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.36, _pose(*st, crouch, lean=30, drop=0.40, fwd=0.06,
                     head=(26, 0, 0), fingers=0.4), 'out'),
        (0.6, _pose(*st, flip, lean=32, drop=0.42, fwd=0.07,
                    head=(28, -4, 0), fingers=0.25), 'out'),
        (1.0, _pose(*st, flip, lean=31, drop=0.42, fwd=0.07,
                    head=(27, -4, 0), fingers=0.3), 'smooth')], loop=False))


@register('Loot_Box_Search')
def w214(e):
    st = stance(z=-0.02, w=0.17)
    rum_l = {'target': (0.14, -0.52, 0.34), 'pole': (0.35, -0.85, 0.55),
             'frame': 'chest', 'hand_orient': q_from_euler_deg(-55, 20, -30)}
    rum_r = {'target': (-0.14, -0.52, 0.34), 'pole': (-0.4, -0.85, 0.55),
             'frame': 'chest', 'hand_orient': q_from_euler_deg(-55, -20, 30)}

    def at(u):
        th = u * math.pi * 2
        L = dict(rum_l)
        R = dict(rum_r)
        L['target'] = (0.14 + 0.035 * math.cos(th), -0.52 + 0.02 * math.sin(th),
                       0.34 + 0.03 * math.sin(th))
        R['target'] = (-0.14 + 0.035 * math.cos(th + math.pi),
                       -0.52 + 0.02 * math.sin(th + math.pi),
                       0.34 + 0.03 * math.sin(th + math.pi))
        return _pose(*st, {'arm_l': L, 'arm_r': R}, lean=32,
                     drop=0.42 + 0.01 * math.sin(th), fwd=0.07,
                     head=(28, 6 * math.sin(th), 0), fingers=0.35)
    return seq_evaluator(Seq([(0.0, at(0), 'linear'),
                              (0.5, at(0.5), 'linear'),
                              (1.0, at(1.0), 'linear')]))


@register('Door_Open')
def w215(e):
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    handle = {'arm_l': idle['arm_l'],
              'arm_r': arm((-0.14, -0.22, 0.46), (-0.45, -0.6, 0.7),
                           (-70, -35, 40))}
    turn = {'arm_l': idle['arm_l'],
            'arm_r': arm((-0.18, -0.24, 0.44), (-0.5, -0.6, 0.7),
                         (-70, -55, 45))}
    push = {'arm_l': arm((0.14, -0.34, 0.30), (0.3, -0.7, 0.55),
                         (-75, 15, -30)),
            'arm_r': arm((-0.10, -0.24, 0.52), (-0.45, -0.55, 0.75),
                         (-75, -25, 35))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.34, _pose(*st, handle, lean=6, yaw=-6, drop=0.04,
                     head=(4, -8, 0), fingers=0.45), 'out'),
        (0.5, _pose(*st, turn, lean=6, yaw=-9, drop=0.05,
                    head=(4, -10, 0), fingers=0.55), 'linear'),
        (0.78, _pose(*st, push, lean=12, yaw=-4, drop=0.06, fwd=0.05,
                     head=(8, -4, 0), fingers=0.3), 'out'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Door_Close')
def w216(e):
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    pull = {'arm_l': idle['arm_l'],
            'arm_r': arm((-0.20, -0.26, 0.40), (-0.55, -0.55, 0.65),
                         (-65, -45, 50))}
    shut = {'arm_l': idle['arm_l'],
            'arm_r': arm((-0.10, -0.24, 0.50), (-0.45, -0.55, 0.75),
                         (-75, -25, 35))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, shut, lean=8, yaw=-4, drop=0.05, fwd=0.03,
                    head=(6, -4, 0), fingers=0.35), 'smooth'),
        (0.4, _pose(*st, pull, lean=4, yaw=6, drop=0.04, head=(4, 6, 0),
                    fingers=0.55), 'out'),
        (0.72, _pose(*st, {'arm_l': idle['arm_l'],
                           'arm_r': arm((-0.12, -0.24, 0.48), (-0.45, -0.55, 0.7),
                                        (-75, -20, 35))},
                     lean=6, yaw=2, drop=0.04, fingers=0.3), 'out'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


def _vault(kind):
    """Vault: hands plant, hips pop up, feet tuck and land (X constant)."""
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    if kind == 'window':     # hands to sill at waist height
        plant = {'arm_l': arm((0.20, -0.46, 0.44), (0.35, -0.8, 0.65),
                              (-85, 15, -30)),
                 'arm_r': arm((-0.20, -0.46, 0.44), (-0.4, -0.8, 0.65),
                              (-85, -15, 30))}
        hip_drop = -0.10      # hips rise above rest
        tuck_y = 0.62
    elif kind == 'wall':     # hands to chest-height wall
        plant = {'arm_l': arm((0.20, -0.24, 0.46), (0.35, -0.6, 0.7),
                              (-95, 15, -30)),
                 'arm_r': arm((-0.20, -0.24, 0.46), (-0.4, -0.6, 0.7),
                              (-95, -15, 30))}
        hip_drop = -0.16
        tuck_y = 0.70
    else:                   # fence: one hand higher, legs swing
        plant = {'arm_l': arm((0.22, -0.34, 0.44), (0.35, -0.7, 0.65),
                              (-90, 15, -30)),
                 'arm_r': arm((-0.18, -0.30, 0.46), (-0.4, -0.65, 0.7),
                              (-90, -15, 30))}
        hip_drop = -0.12
        tuck_y = 0.66
    tuck = ((0.154, tuck_y, 0.06), (-0.154, tuck_y, -0.10))
    land = stance(z=0.02)
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=4, drop=0.05), 'smooth'),
        (0.26, _pose(*st, plant, lean=26, drop=0.30 + hip_drop, fwd=0.10,
                     head=(20, 0, 0), fingers=0.15), 'out'),
        (0.5, _pose(tuck[0], tuck[1], plant, lean=44, drop=-0.02, fwd=0.14,
                    head=(30, 0, 0), pitch_l=30, pitch_r=24), 'out'),
        (0.74, _pose(land[0], land[1], {'arm_l': arm(
            (0.20, -0.40, 0.30), (0.35, -0.75, 0.55), (-80, 15, -30)),
            'arm_r': arm((-0.20, -0.40, 0.30), (-0.4, -0.75, 0.55),
                         (-80, -15, 30))}, lean=24, drop=0.34, fwd=0.06,
                     head=(18, 0, 0), pitch_l=8, pitch_r=6), 'in'),
        (1.0, _pose(*st, idle, lean=3, drop=0.04), 'smooth')], loop=False))


@register('Window_Vault')
def w217(e):
    return _vault('window')


@register('Wall_Vault')
def w218(e):
    return _vault('wall')


@register('Fence_Vault')
def w219(e):
    return _vault('fence')


@register('Ladder_Enter')
def w220(e):
    st = stance(z=-0.06)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    high_l = {'arm_l': arm((0.20, 0.34, 0.24), (0.4, -0.2, 0.4),
                           (-155, 15, -25)),
              'arm_r': arm((-0.20, 0.16, 0.28), (-0.45, -0.3, 0.45),
                           (-135, -15, 30))}
    step = ((0.154, 0.30, 0.02), (-0.154, ANKLE_H, -0.10))
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.4, _pose(*st, high_l, lean=-4, drop=0.06, head=(-8, 0, 0)),
         'out'),
        (0.72, _pose(step[0], step[1], high_l, lean=-3, drop=0.10,
                     head=(-6, 0, 0), pitch_l=-35), 'out'),
        (1.0, _pose(step[0], step[1], high_l, lean=-3, drop=0.10,
                    head=(-6, 0, 0), pitch_l=-35), 'smooth')], loop=False))


def _ladder_cycle(up=True):
    def at(u):
        p = 0.5 - 0.5 * math.cos(u * math.pi * 2)   # left lead phase
        q = 1.0 - p                                  # right lead phase
        sgn = 1 if up else -1
        # arms alternate: reach high then pull down to chest
        ly = 0.34 * p * sgn + 0.10
        ry = 0.34 * q * sgn + 0.10
        arm_l = arm((0.20, ly, 0.24 - 0.04 * p), (0.4, -0.2, 0.4),
                    (-150 + 30 * p * (1 if up else -1), 15, -25))
        arm_r = arm((-0.20, ry, 0.24 - 0.04 * q), (-0.45, -0.3, 0.45),
                    (-150 + 30 * q * (1 if up else -1), -15, 30))
        # legs alternate step (small, in place)
        step = 0.16 * (0.5 + 0.5 * (p if up else -p))
        feet = ((0.154, ANKLE_H + step, -0.06 + 0.02 * p),
                (-0.154, ANKLE_H + 0.16 - step, -0.06 + 0.02 * q))
        bob = 0.02 * math.sin(u * math.pi * 4)
        return _pose(feet[0], feet[1], {'arm_l': arm_l, 'arm_r': arm_r},
                     lean=-4, drop=0.12 - bob, head=(-8, 0, 0))
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Ladder_Climb_Up')
def w221(e):
    return _ladder_cycle(up=True)


@register('Ladder_Climb_Down')
def w222(e):
    return _ladder_cycle(up=False)


@register('Ladder_Exit')
def w223(e):
    high = {'arm_l': arm((0.20, 0.40, 0.20), (0.4, -0.15, 0.35),
                         (-160, 15, -25)),
            'arm_r': arm((-0.20, 0.36, 0.22), (-0.45, -0.2, 0.4),
                         (-158, -15, 30))}
    pull = {'arm_l': arm((0.22, 0.10, 0.40), (0.4, -0.4, 0.6),
                         (-120, 20, -35)),
            'arm_r': arm((-0.16, 0.04, 0.42), (-0.45, -0.4, 0.65),
                         (-115, -20, 40))}
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    on = ((0.154, 0.24, -0.04), (-0.154, 0.24, -0.10))
    return seq_evaluator(Seq([
        (0.0, _pose(on[0], on[1], high, lean=-5, drop=0.10, head=(-8, 0, 0)),
         'smooth'),
        (0.45, _pose(on[0], on[1], pull, lean=14, drop=0.22, fwd=0.05,
                     head=(10, 0, 0), fingers=0.3), 'out'),
        (0.78, _pose(stance(z=0.0)[0], stance(z=0.0)[1], idle, lean=8,
                     drop=0.14, head=(6, 0, 0)), 'out'),
        (1.0, _pose(*stance(z=0.0), idle, lean=2, drop=0.03), 'smooth')],
        loop=False))
