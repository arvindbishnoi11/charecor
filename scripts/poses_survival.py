"""poses_survival.py — medikit/heal (167-178) and damage/death (179-196).

Medkit work is two-hand box handling in front of the chest with head-down
focus; bandage wraps orbit the left forearm. Death clips crumple from a
standing plant to a lying end-pose: feet keep constant X (straight stance
paths) while the pelvis drops to deck height.
"""

from anim_core import Pose, q_from_euler_deg
from poses_base import (REST_HIP_Y, ANKLE_H, POLE, Seq, seq_evaluator)
from registry import register
import math

REST_HIP_Z = 0.0298


def fist(fingers=1.0, side='r'):
    """Curl fingers around an object (0 = open palm, 1 = tight grip)."""
    j = {}
    pre = 'Right' if side == 'r' else 'Left'
    for f, base in (('Index', 70), ('Middle', 80), ('Ring', 85), ('Pinky', 90)):
        for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
            j[f'{pre}Hand{f}{i}'] = (-base * mul * fingers, 0, 0)
    j[f'{pre}HandThumb1'] = (-25 * fingers, -18 * fingers if side == 'r'
                             else 18 * fingers, 0)
    j[f'{pre}HandThumb2'] = (-50 * fingers, 0, 0)
    return j


def box_grip(fingers=0.45):
    """Both hands holding a medkit box in front of the chest."""
    j = {}
    for side in ('Left', 'Right'):
        for f, base in (('Index', 60), ('Middle', 70), ('Ring', 75), ('Pinky', 80)):
            for i, mul in ((1, 1.0), (2, 1.1), (3, 0.9)):
                j[f'{side}Hand{f}{i}'] = (-base * mul * fingers, 0, 0)
        j[f'{side}HandThumb1'] = (-20 * fingers, 15 * fingers, 0)
        j[f'{side}HandThumb2'] = (-40 * fingers, 0, 0)
    return j


def _hpose(feet_l, feet_r, arms, lean=0.0, yaw=0.0, drop=0.0, fwd=0.0,
           head=(0.0, 0.0, 0.0), fingers=None, pitch_l=0.0, pitch_r=0.0):
    j = {'Spine1': (lean * 0.5, yaw * 0.4, 0),
         'Spine2': (lean * 0.6, yaw * 0.5, 0),
         'Neck': (-lean * 0.45 + head[0], head[1] - yaw * 0.25, head[2] * 0.5),
         'Head': (-lean * 0.3 + head[0] * 0.6, head[1] * 0.6, head[2] * 0.6),
         'LeftFoot': (pitch_l, 0, 0), 'RightFoot': (pitch_r, 0, 0)}
    if fingers is not None:
        j.update(box_grip(fingers))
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


def stance(z=-0.02, w=0.154):
    return ((w, ANKLE_H, z), (-w, ANKLE_H, z - 0.001))


def arm(target, pole, orient, frame='chest'):
    return {'target': target, 'pole': pole, 'frame': frame,
            'hand_orient': q_from_euler_deg(*orient)}


# ================================================== medikit / heal 167-178
def _kit_arms(mode):
    """Named two-hand medkit positions (chest-frame world-axis offsets)."""
    L = arm((0.15, -0.28, 0.30), (0.35, -0.7, 0.45), (-75, 15, -30))
    R = arm((-0.15, -0.28, 0.30), (-0.4, -0.7, 0.45), (-75, -15, 30))
    if mode == 'rig':       # reaching to the rig (right hip/back)
        R = arm((-0.23, -0.42, 0.02), (-0.6, -0.6, -0.3), (-30, -30, 55))
        L = arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14))
    elif mode == 'open':    # prying the lid, kit tilted
        L = arm((0.16, -0.24, 0.32), (0.4, -0.7, 0.5), (-70, 25, -35))
        R = arm((-0.13, -0.30, 0.28), (-0.45, -0.7, 0.45), (-80, -30, 40))
    elif mode == 'apply_l':  # pressing onto the left forearm
        L = arm((0.11, -0.36, 0.22), (0.3, -0.8, 0.4), (-55, 20, -25))
        R = arm((0.10, -0.30, 0.26), (0.1, -0.7, 0.55), (-85, -20, 25))
    elif mode == 'apply_c':  # pressing onto the chest
        L = arm((0.14, -0.30, 0.26), (0.35, -0.7, 0.45), (-75, 15, -30))
        R = arm((-0.06, -0.26, 0.30), (-0.3, -0.65, 0.55), (-95, -15, 15))
    elif mode == 'wrap':     # right hand orbits the left forearm
        L = arm((0.12, -0.34, 0.24), (0.3, -0.8, 0.4), (-55, 20, -25))
        R = arm((0.16, -0.30, 0.28), (0.15, -0.7, 0.55), (-85, -25, 30))
    elif mode == 'down':     # lowered, holding kit at the waist
        L = arm((0.15, -0.42, 0.16), (0.35, -0.7, 0.3), (-35, 15, -30))
        R = arm((-0.15, -0.42, 0.16), (-0.4, -0.7, 0.3), (-35, -15, 30))
    elif mode == 'urgent':   # kit jammed against the torso, hunched
        L = arm((0.13, -0.34, 0.24), (0.3, -0.75, 0.4), (-60, 15, -30))
        R = arm((-0.05, -0.30, 0.27), (-0.3, -0.65, 0.5), (-95, -15, 15))
    return {'arm_l': L, 'arm_r': R}


@register('Medikit_Take_Out')
def h167(e):
    st = stance()
    down = _kit_arms('down')
    rig = _kit_arms('rig')
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, down, lean=1, drop=0.02), 'smooth'),
        (0.5, _hpose(*st, rig, lean=4, yaw=6, drop=0.03, head=(8, -6, 0),
                     fingers=0.4), 'out'),
        (1.0, _hpose(*st, rig, lean=4, yaw=6, drop=0.03, head=(8, -6, 0),
                     fingers=0.5), 'smooth')], loop=False))


@register('Medikit_Start')
def h168(e):
    st = stance()
    hold = _kit_arms('down')
    op = _kit_arms('open')
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, hold, lean=2, drop=0.02, fingers=0.5), 'smooth'),
        (0.45, _hpose(*st, op, lean=7, drop=0.03, head=(14, -4, 0),
                      fingers=0.35), 'out'),
        (1.0, _hpose(*st, op, lean=6, drop=0.03, head=(12, -3, 0),
                     fingers=0.4), 'smooth')], loop=False))


@register('Medikit_Use_Loop')
def h169(e):
    st = stance()
    app = _kit_arms('apply_l')

    def pulse(u):
        pr = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        return _hpose(*st, app, lean=15 + 1.5 * pr, yaw=4,
                      drop=0.06 + 0.012 * pr, head=(22, -5, 0),
                      fingers=0.5 + 0.08 * pr)
    return seq_evaluator(Seq([(0.0, pulse(0), 'smooth'),
                              (0.5, pulse(0.5), 'smooth'),
                              (1.0, pulse(1.0), 'smooth')]))


@register('Medikit_Finish')
def h170(e):
    st = stance()
    op = _kit_arms('open')
    app = _kit_arms('apply_l')
    down = _kit_arms('down')
    open_ = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
             'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, op, lean=6, drop=0.03, head=(12, -3, 0), fingers=0.4),
         'smooth'),
        (0.38, _hpose(*st, app, lean=15, yaw=5, drop=0.06, head=(22, -6, 0),
                      fingers=0.55), 'out'),
        (0.66, _hpose(*st, app, lean=14, yaw=4, drop=0.06, head=(21, -5, 0),
                      fingers=0.5), 'linear'),
        (1.0, _hpose(*st, open_, lean=1, drop=0.02), 'out')], loop=False))


@register('Medikit_Cancel')
def h171(e):
    st = stance()
    app = _kit_arms('apply_l')
    down = _kit_arms('down')
    open_ = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
             'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, app, lean=15, drop=0.06, head=(22, -5, 0), fingers=0.5),
         'smooth'),
        (0.45, _hpose(*st, down, lean=5, drop=0.03, head=(8, 0, 0), fingers=0.5),
         'out'),
        (1.0, _hpose(*st, open_, lean=1, drop=0.02), 'smooth')], loop=False))


@register('Bandage_Use')
def h172(e):
    st = stance()
    wrap = _kit_arms('wrap')

    def at(u):
        th = u * math.pi * 2
        cx, cy, cz = 0.12, -0.33, 0.25
        r = 0.075
        R = arm((cx + r * math.cos(th), cy + 0.5 * r * math.sin(th),
                 cz + 0.45 * r * math.sin(th)), (0.15, -0.7, 0.55),
                (-85, -25 + 30 * math.sin(th), 30))
        return _hpose(*st, {'arm_l': wrap['arm_l'], 'arm_r': R}, lean=14,
                      yaw=3, drop=0.05, head=(20, -5, 0), fingers=0.5)
    return seq_evaluator(Seq([(0.0, at(0), 'linear'),
                              (0.5, at(0.5), 'linear'),
                              (1.0, at(1.0), 'linear')]))


@register('Healing_Injection')
def h173(e):
    st = stance()
    hold = _kit_arms('down')
    # injector in the right hand, jab into the left forearm
    pre = {'arm_l': arm((0.12, -0.34, 0.24), (0.3, -0.8, 0.4), (-55, 20, -25)),
           'arm_r': arm((-0.06, -0.24, 0.34), (-0.3, -0.6, 0.6), (-95, -25, 20))}
    jab = {'arm_l': arm((0.12, -0.34, 0.24), (0.3, -0.8, 0.4), (-55, 20, -25)),
           'arm_r': arm((0.09, -0.31, 0.27), (0.1, -0.65, 0.6), (-88, -20, 18))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, hold, lean=2, drop=0.02, fingers=0.5), 'smooth'),
        (0.34, _hpose(*st, pre, lean=9, yaw=4, drop=0.04, head=(16, -5, 0),
                      fingers=0.55), 'out'),
        (0.5, _hpose(*st, jab, lean=11, yaw=4, drop=0.05, head=(18, -5, 0),
                     fingers=0.6), 'out'),
        (0.7, _hpose(*st, jab, lean=10, yaw=3, drop=0.05, head=(17, -4, 0),
                     fingers=0.55), 'linear'),
        (1.0, _hpose(*st, hold, lean=3, drop=0.03, fingers=0.5), 'smooth')],
        loop=False))


@register('Energy_Drink')
def h174(e):
    st = stance()
    down = _kit_arms('down')
    # can raised to the mouth, head tips back, one swallow bob
    raise_ = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
              'arm_r': arm((-0.14, -0.16, 0.30), (-0.5, -0.55, 0.5),
                           (-115, -25, 35))}
    mouth = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
             'arm_r': arm((-0.07, -0.05, 0.24), (-0.45, -0.5, 0.55),
                          (-130, -20, 30))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, down, lean=2, drop=0.02, fingers=0.5), 'smooth'),
        (0.3, _hpose(*st, raise_, lean=-4, drop=0.03, head=(-8, -4, 0),
                     fingers=0.55), 'out'),
        (0.5, _hpose(*st, mouth, lean=-9, drop=0.04, head=(-17, -3, 0),
                     fingers=0.6), 'out'),
        (0.7, _hpose(*st, mouth, lean=-7, drop=0.05 + 0.01, head=(-13, -3, 0),
                     fingers=0.6), 'in'),
        (1.0, _hpose(*st, raise_, lean=-3, drop=0.03, head=(-6, -3, 0),
                     fingers=0.55), 'out')], loop=False))


@register('Mushroom_Eat')
def h175(e):
    st = stance()
    down = _kit_arms('down')
    bite = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.08, -0.08, 0.26), (-0.45, -0.5, 0.55),
                         (-125, -15, 30))}
    chew = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.10, -0.12, 0.24), (-0.45, -0.5, 0.5),
                         (-120, -18, 32))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, down, lean=2, drop=0.02, fingers=0.5), 'smooth'),
        (0.25, _hpose(*st, bite, lean=4, drop=0.03, head=(4, -6, 0),
                      fingers=0.45), 'out'),
        (0.45, _hpose(*st, chew, lean=4, drop=0.04, head=(6, -4, 0),
                      fingers=0.4), 'out'),
        (0.62, _hpose(*st, bite, lean=4, drop=0.03, head=(4, -5, 0),
                      fingers=0.45), 'out'),
        (0.80, _hpose(*st, chew, lean=4, drop=0.04, head=(6, -4, 0),
                      fingers=0.4), 'out'),
        (1.0, _hpose(*st, down, lean=2, drop=0.02, fingers=0.5), 'smooth')],
        loop=False))


@register('Armor_Repair')
def h176(e):
    st = stance()
    # both hands press and smooth the front plate carrier, alternating
    press_r = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
               'arm_r': arm((-0.06, -0.26, 0.28), (-0.35, -0.6, 0.55),
                            (-95, -20, 20))}
    press_l = {'arm_l': arm((0.06, -0.26, 0.28), (0.3, -0.6, 0.55),
                            (-95, 20, -20)),
               'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    both = {'arm_l': arm((0.08, -0.30, 0.26), (0.3, -0.6, 0.5), (-90, 18, -22)),
            'arm_r': arm((-0.08, -0.30, 0.26), (-0.35, -0.6, 0.5),
                         (-90, -18, 22))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, press_r, lean=6, drop=0.03, head=(12, 0, 0),
                     fingers=0.3), 'smooth'),
        (0.3, _hpose(*st, press_l, lean=6, yaw=3, drop=0.03, head=(12, 3, 0),
                     fingers=0.3), 'out'),
        (0.6, _hpose(*st, press_r, lean=6, yaw=-3, drop=0.03, head=(12, -3, 0),
                     fingers=0.3), 'out'),
        (0.82, _hpose(*st, both, lean=7, drop=0.04, head=(14, 0, 0),
                      fingers=0.35), 'out'),
        (1.0, _hpose(*st, both, lean=6, drop=0.03, head=(13, 0, 0),
                     fingers=0.35), 'smooth')], loop=False))


@register('Helmet_Repair')
def h177(e):
    st = stance()
    down = _kit_arms('down')
    # both hands up to the helmet sides, elbows out, small adjustments
    sides = {'arm_l': arm((0.16, 0.14, 0.06), (0.5, -0.3, 0.35),
                          (-140, 25, -45)),
             'arm_r': arm((-0.16, 0.14, 0.06), (-0.55, -0.3, 0.35),
                          (-140, -25, 45))}
    tilt_a = {'arm_l': arm((0.16, 0.15, 0.05), (0.5, -0.3, 0.35),
                           (-142, 25, -45)),
              'arm_r': arm((-0.15, 0.13, 0.07), (-0.55, -0.3, 0.35),
                           (-138, -25, 45))}
    tilt_b = {'arm_l': arm((0.15, 0.13, 0.07), (0.5, -0.3, 0.35),
                           (-138, 25, -45)),
              'arm_r': arm((-0.16, 0.15, 0.05), (-0.55, -0.3, 0.35),
                           (-142, -25, 45))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, down, lean=1, drop=0.02), 'smooth'),
        (0.3, _hpose(*st, sides, lean=-2, drop=0.02, head=(2, 0, 0)),
         'out'),
        (0.5, _hpose(*st, tilt_a, lean=-2, drop=0.02, head=(2, 4, 3)),
         'out'),
        (0.72, _hpose(*st, tilt_b, lean=-2, drop=0.02, head=(2, -4, -3)),
         'out'),
        (1.0, _hpose(*st, down, lean=1, drop=0.02), 'smooth')], loop=False))


@register('Healing_Item_Store')
def h178(e):
    st = stance()
    op = _kit_arms('open')
    down = _kit_arms('down')
    rig = _kit_arms('rig')
    open_ = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
             'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, op, lean=6, drop=0.03, head=(12, -3, 0), fingers=0.4),
         'smooth'),
        (0.4, _hpose(*st, down, lean=3, drop=0.02, fingers=0.5), 'out'),
        (0.75, _hpose(*st, rig, lean=4, yaw=6, drop=0.03, head=(8, -6, 0),
                      fingers=0.5), 'out'),
        (1.0, _hpose(*st, open_, lean=1, drop=0.02), 'smooth')], loop=False))


# ================================================== damage / death 179-196
def _flinch(direction, power=1.0):
    """Sharp recoil away from an impact; feet planted (x locked)."""
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    fl = {'arm_l': arm((0.24, -0.26, -0.06), (-0.5, -0.5, -0.5), (-35, 0, -45)),
          'arm_r': arm((-0.24, -0.26, -0.06), (-0.55, -0.5, -0.5), (-35, 0, 45))}
    if direction == 'front':
        keys = [(0.0, loose, 0, 0, 2, 0.03, (0, 0, 0)),
                (0.14, fl, -14 * power, 0, 4, -0.06 * power, (-16, 0, 0)),
                (0.30, fl, -11 * power, 0, 4, -0.04 * power, (-12, 0, 0)),
                (0.62, loose, -3 * power, 0, 3, 0.0, (-4, 0, 0)),
                (1.0, loose, 0, 0, 2, 0.03, (0, 0, 0))]
    elif direction == 'back':
        keys = [(0.0, loose, 0, 0, 2, 0.03, (0, 0, 0)),
                (0.14, fl, 15 * power, 0, 4, 0.08 * power, (18, 0, 0)),
                (0.30, fl, 12 * power, 0, 4, 0.06 * power, (14, 0, 0)),
                (0.62, loose, 3 * power, 0, 3, 0.01, (4, 0, 0)),
                (1.0, loose, 0, 0, 2, 0.03, (0, 0, 0))]
    elif direction == 'left':
        keys = [(0.0, loose, 0, 0, 2, 0.03, (0, 0, 0)),
                (0.14, fl, 4, -16 * power, 4, -0.03, (2, -14 * power, 0)),
                (0.30, fl, 3, -13 * power, 4, -0.02, (2, -11 * power, 0)),
                (0.62, loose, 1, -4 * power, 3, 0, (1, -3, 0)),
                (1.0, loose, 0, 0, 2, 0.03, (0, 0, 0))]
    else:
        keys = [(0.0, loose, 0, 0, 2, 0.03, (0, 0, 0)),
                (0.14, fl, 4, 16 * power, 4, -0.03, (2, 14 * power, 0)),
                (0.30, fl, 3, 13 * power, 4, -0.02, (2, 11 * power, 0)),
                (0.62, loose, 1, 4 * power, 3, 0, (1, 3, 0)),
                (1.0, loose, 0, 0, 2, 0.03, (0, 0, 0))]
    seq = []
    for (t, arms, lean, yaw, drop, fwd, head) in keys:
        seq.append((t, _hpose(*st, arms, lean=lean, yaw=yaw, drop=drop,
                              fwd=fwd, head=head), 'out' if t > 0 else 'smooth'))
    return seq_evaluator(Seq(seq, loop=False))


@register('Hit_Front')
def d179(e):
    return _flinch('front')


@register('Hit_Back')
def d180(e):
    return _flinch('back')


@register('Hit_Left')
def d181(e):
    return _flinch('left')


@register('Hit_Right')
def d182(e):
    return _flinch('right')


@register('Hit_Head')
def d183(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    fl = {'arm_l': arm((0.23, -0.30, -0.02), (-0.5, -0.5, -0.45), (-40, 0, -50)),
          'arm_r': arm((-0.23, -0.30, -0.02), (-0.55, -0.5, -0.45), (-40, 0, 50))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.10, _hpose(*st, fl, lean=-6, yaw=-10, drop=0.02, fwd=-0.03,
                      head=(12, -34, 14)), 'out'),
        (0.24, _hpose(*st, fl, lean=-4, yaw=-8, drop=0.03, head=(8, -26, 10)),
         'linear'),
        (0.55, _hpose(*st, loose, lean=4, yaw=-2, drop=0.03, head=(6, -8, 3)),
         'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Hit_Chest')
def d184(e):
    st = stance(z=-0.02)
    guard = {'arm_l': arm((0.13, -0.30, 0.22), (0.3, -0.7, 0.45), (-85, 15, -30)),
             'arm_r': arm((-0.13, -0.30, 0.22), (-0.35, -0.7, 0.45),
                          (-85, -15, 30))}
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.12, _hpose(*st, guard, lean=-15, drop=0.04, fwd=-0.07,
                      head=(-12, 0, 0)), 'out'),
        (0.28, _hpose(*st, guard, lean=-12, drop=0.05, fwd=-0.05,
                      head=(-9, 0, 0)), 'linear'),
        (0.60, _hpose(*st, loose, lean=-3, drop=0.03, head=(-3, 0, 0)), 'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Hit_Arm_Left')
def d185(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    jerk = {'arm_l': arm((0.27, -0.16, -0.10), (-0.5, -0.4, -0.6), (-55, 0, -70)),
            'arm_r': arm((-0.19, -0.40, 0.06), (-0.55, -0.6, -0.2), (-25, 0, 25))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.13, _hpose(*st, jerk, lean=3, yaw=-9, drop=0.04, head=(4, 6, 0)),
         'out'),
        (0.30, _hpose(*st, jerk, lean=3, yaw=-7, drop=0.04, head=(3, 5, 0)),
         'linear'),
        (0.62, _hpose(*st, loose, lean=2, yaw=-2, drop=0.03), 'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Hit_Arm_Right')
def d186(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    jerk = {'arm_l': arm((0.19, -0.40, 0.06), (-0.5, -0.6, -0.2), (-25, 0, -25)),
            'arm_r': arm((-0.27, -0.16, -0.10), (-0.55, -0.4, -0.6), (-55, 0, 70))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.13, _hpose(*st, jerk, lean=3, yaw=9, drop=0.04, head=(4, -6, 0)),
         'out'),
        (0.30, _hpose(*st, jerk, lean=3, yaw=7, drop=0.04, head=(3, -5, 0)),
         'linear'),
        (0.62, _hpose(*st, loose, lean=2, yaw=2, drop=0.03), 'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Hit_Leg_Left')
def d187(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    # left knee buckles: pelvis dips and tilts right, left foot lifts in place
    st_buck = ((0.154, ANKLE_H + 0.06, -0.02), (-0.154, ANKLE_H, -0.021))
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.16, _hpose(*st_buck, loose, lean=9, drop=0.22, fwd=0.03,
                      head=(8, 4, 0)), 'out'),
        (0.34, _hpose(*st_buck, loose, lean=8, drop=0.20, head=(7, 3, 0)),
         'linear'),
        (0.66, _hpose(*st, loose, lean=4, drop=0.06), 'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Hit_Leg_Right')
def d188(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    st_buck = ((0.154, ANKLE_H, -0.02), (-0.154, ANKLE_H + 0.06, -0.021))
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.16, _hpose(*st_buck, loose, lean=9, drop=0.22, fwd=0.03,
                      head=(8, -4, 0)), 'out'),
        (0.34, _hpose(*st_buck, loose, lean=8, drop=0.20, head=(7, -3, 0)),
         'linear'),
        (0.66, _hpose(*st, loose, lean=4, drop=0.06), 'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Low_HP_Idle')
def d189(e):
    """Labored breathing (additive): hunch + shoulder/heave bob."""
    st = stance(z=-0.02)
    limp = {'arm_l': arm((0.17, -0.42, 0.10), (-0.5, -0.6, -0.2), (-25, 0, -22)),
            'arm_r': arm((-0.17, -0.42, 0.10), (-0.55, -0.6, -0.2), (-25, 0, 22))}

    def at(u):
        heave = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        return _hpose(*st, limp, lean=7 + 3 * heave, drop=0.05 + 0.02 * heave,
                      head=(7 + 4 * heave, 0, 0),
                      fingers=0.25)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Low_HP_Run')
def d190(e):
    """Hunched, breathing-heavy run (run gait + spine/head pitch deltas)."""
    from poses_locomotion import locomotion_cycle
    from anim_core import q_mul
    base = locomotion_cycle(gait='run', direction=(0, 1),
                            duration=float(e.get('duration') or 1.1))
    hunch = (('Spine1', 5), ('Spine2', 7), ('Neck', 6), ('Head', 5))

    def ev(t01, st):
        base(t01, st)
        for bone, ang in hunch:
            st.local_q[bone] = q_mul(st.local_q[bone],
                                     q_from_euler_deg(ang, 0, 0))
    for attr in ('clip_speed', 'clip_gait', 'clip_cycles', 'clip_period',
                 'clip_duty', 'clip_stance_travel'):
        if hasattr(base, attr):
            setattr(ev, attr, getattr(base, attr))
    return ev


@register('Stagger_Backward')
def d191(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    back = {'arm_l': arm((0.26, -0.20, -0.14), (-0.5, -0.45, -0.6), (-55, 0, -60)),
            'arm_r': arm((-0.26, -0.20, -0.14), (-0.55, -0.45, -0.6), (-55, 0, 60))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.14, _hpose(*st, back, lean=-20, drop=0.06, fwd=-0.13,
                      head=(-13, 0, 0)), 'out'),
        (0.32, _hpose(*st, back, lean=-16, drop=0.07, fwd=-0.10,
                      head=(-9, 0, 0)), 'linear'),
        (0.62, _hpose(*st, loose, lean=-5, drop=0.05, fwd=-0.02,
                      head=(-3, 0, 0)), 'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Stagger_Forward')
def d192(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    wind_l = {'arm_l': arm((0.30, -0.24, -0.10), (-0.5, -0.45, -0.55), (-50, 0, -65)),
              'arm_r': arm((-0.22, -0.34, 0.14), (-0.55, -0.6, 0.3), (-60, -15, 35))}
    wind_r = {'arm_l': arm((0.22, -0.34, 0.14), (-0.5, -0.6, 0.3), (-60, 15, -35)),
              'arm_r': arm((-0.30, -0.24, -0.10), (-0.55, -0.45, -0.55), (-50, 0, 65))}
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.16, _hpose(*st, wind_l, lean=17, yaw=-14, drop=0.10, fwd=0.06,
                      head=(10, 10, 0)), 'out'),
        (0.38, _hpose(*st, wind_r, lean=13, yaw=16, drop=0.14, fwd=0.04,
                      head=(8, -10, 0)), 'out'),
        (0.60, _hpose(*st, wind_l, lean=9, yaw=-8, drop=0.08, fwd=0.02,
                      head=(5, 5, 0)), 'out'),
        (1.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth')], loop=False))


# ------------------------------------------------------------- deaths
def _deck_pose(lean, yaw, roll, hip_y, hip_z, hip_x, arm_l, arm_r,
               feet_l, feet_r, head):
    """Lying/crumpling pose: pelvis at deck height, torso by lean/roll."""
    j = {'Spine1': (lean * 0.45, yaw * 0.4, roll * 0.45),
         'Spine2': (lean * 0.55, yaw * 0.5, roll * 0.55),
         'Neck': (-lean * 0.25 + head[0], head[1], head[2] + roll * 0.3),
         'Head': (-lean * 0.2 + head[0] * 0.6, head[1] * 0.6, head[2] * 0.6),
         'LeftFoot': (14, 0, 0), 'RightFoot': (10, 0, 0)}
    ik = {'leg_l': {'target': feet_l, 'pole': POLE['leg_l']},
          'leg_r': {'target': feet_r, 'pole': POLE['leg_r']},
          'arm_l': arm_l, 'arm_r': arm_r}
    # Pose.hips is rest-relative; inputs above are WORLD pelvis positions
    return Pose(j, (hip_x - 0.0001, hip_y - REST_HIP_Y, hip_z - REST_HIP_Z),
                ik)


@register('Death_Front')
def d193(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    limp_l = arm((0.24, -0.24, 0.34), (0.3, -0.7, 0.5), (-75, 0, -35))
    limp_r = arm((-0.24, -0.24, 0.34), (-0.35, -0.7, 0.5), (-75, 0, 35))
    feet = ((0.154, ANKLE_H, -0.02), (-0.154, ANKLE_H, -0.021))
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.18, _hpose(*st, loose, lean=16, drop=0.22, fwd=0.06,
                      head=(16, 0, 0)), 'out'),
        (0.42, _deck_pose(48, 0, 0, 0.62, 0.10, 0.0, limp_l, limp_r,
                          feet[0], feet[1], (26, 0, 0)), 'in'),
        (0.72, _deck_pose(76, 4, 0, 0.24, 0.16, 0.0, limp_l, limp_r,
                          feet[0], feet[1], (34, 6, 0)), 'in'),
        (1.0, _deck_pose(84, 6, 0, 0.155, 0.18, 0.0, limp_l, limp_r,
                         feet[0], feet[1], (38, 8, 0)), 'smooth')], loop=False))


@register('Death_Back')
def d194(e):
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    limp_l = arm((0.26, -0.36, -0.30), (0.3, -0.6, -0.6), (35, 0, -70))
    limp_r = arm((-0.26, -0.36, -0.30), (-0.35, -0.6, -0.6), (35, 0, 70))
    feet = ((0.154, ANKLE_H, -0.02), (-0.154, ANKLE_H, -0.021))
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.16, _hpose(*st, loose, lean=-18, drop=0.16, fwd=-0.10,
                      head=(-14, 0, 0)), 'out'),
        (0.40, _deck_pose(-46, 0, 0, 0.60, -0.16, 0.0, limp_l, limp_r,
                          feet[0], feet[1], (-24, 0, 0)), 'in'),
        (0.70, _deck_pose(-76, 4, 0, 0.22, -0.26, 0.0, limp_l, limp_r,
                          feet[0], feet[1], (-32, 6, 0)), 'in'),
        (1.0, _deck_pose(-84, 6, 0, 0.15, -0.30, 0.0, limp_l, limp_r,
                         feet[0], feet[1], (-36, 8, 0)), 'smooth')], loop=False))


def _side_death(sign):
    """sign=+1 falls to the character's LEFT (+X)."""
    st = stance(z=-0.02)
    loose = {'arm_l': arm((0.19, -0.44, 0.04), (-0.5, -0.6, -0.3), (-14, 0, -18)),
             'arm_r': arm((-0.19, -0.44, 0.04), (-0.55, -0.6, -0.3), (-14, 0, 18))}
    feet_mid = ((0.154 + 0.10 * sign, ANKLE_H + 0.02, -0.03),
                (-0.154 + 0.10 * sign, ANKLE_H + 0.03, -0.05))
    feet_end = ((0.154 + 0.24 * sign, 0.115, -0.06),
                (-0.154 + 0.30 * sign, 0.115, -0.14))
    limp_l = arm((0.24, -0.28, -0.10), (0.3, -0.6, -0.5), (-45, 0, -55))
    limp_r = arm((-0.24, -0.28, -0.10), (-0.35, -0.6, -0.5), (-45, 0, 55))
    roll = 62 * sign
    hip_x = 0.26 * sign
    return seq_evaluator(Seq([
        (0.0, _hpose(*st, loose, lean=2, drop=0.03), 'smooth'),
        (0.18, _hpose(*st, loose, lean=6, yaw=-10 * sign, drop=0.14,
                      fwd=-0.03, head=(6, -8 * sign, 0)), 'out'),
        (0.44, _deck_pose(20, -14 * sign, roll * 0.5, 0.66, -0.04,
                          hip_x * 0.5, limp_l, limp_r,
                          feet_mid[0], feet_mid[1], (12, -10 * sign, 6 * sign)),
         'in'),
        (0.74, _deck_pose(26, -18 * sign, roll * 0.9, 0.26, -0.06,
                          hip_x * 0.9, limp_l, limp_r,
                          feet_end[0], feet_end[1], (18, -14 * sign, 10 * sign)),
         'in'),
        (1.0, _deck_pose(28, -20 * sign, roll, 0.155, -0.07, hip_x,
                         limp_l, limp_r, feet_end[0], feet_end[1],
                         (22, -16 * sign, 12 * sign)), 'smooth')], loop=False))


@register('Death_Left')
def d195(e):
    return _side_death(1)


@register('Death_Right')
def d196(e):
    return _side_death(-1)
