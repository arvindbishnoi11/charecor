"""poses_lobby.py — lobby and victory/defeat clips (256-265).

Presentational full-body clips: walk-in with a turn, weapon display,
ready/point gestures, a jumping celebration and the defeat slump.
"""

from anim_core import Pose, q_from_euler_deg
from poses_base import (REST_HIP_Y, ANKLE_H, POLE, Seq, seq_evaluator,
                        idle_pose, weapon_hold_ik, GRIP, finger_grip,
                        WEAPON_HOLD)
from registry import register
import math

REST_HIP_Z = 0.0298


def arm(target, pole, orient, frame='chest'):
    return {'target': target, 'pole': pole, 'frame': frame,
            'hand_orient': q_from_euler_deg(*orient)}


def _pose(feet_l, feet_r, arms, lean=0.0, yaw=0.0, drop=0.0, fwd=0.0,
          roll=0.0, head=(0.0, 0.0, 0.0), hip_x=0.0, fingers=None,
          pitch_l=0.0, pitch_r=0.0):
    j = {'Spine1': (lean * 0.5, yaw * 0.4, roll * 0.5),
         'Spine2': (lean * 0.6, yaw * 0.5, roll * 0.6),
         'Neck': (-lean * 0.4 + head[0], head[1] - yaw * 0.3, head[2] * 0.7),
         'Head': (-lean * 0.3 + head[0] * 0.6, head[1] * 0.6, head[2] * 0.7),
         'LeftFoot': (pitch_l, 0, 0), 'RightFoot': (pitch_r, 0, 0)}
    if fingers is not None:
        j.update(finger_grip(fingers))
    ik = {'leg_l': {'target': feet_l, 'pole': POLE['leg_l']},
          'leg_r': {'target': feet_r, 'pole': POLE['leg_r']}}
    ik.update(arms)
    return Pose(j, (hip_x, -drop, fwd), ik)


def stance(z=-0.02, w=0.154, y=None):
    y = ANKLE_H if y is None else y
    return ((w, y, z), (-w, y, z - 0.001))


RELAXED = {
    'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
    'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14)),
}


@register('Lobby_Enter')
def l256(e):
    """Two-step walk-in, then a crisp turn to face the camera."""
    st = stance(z=-0.02)
    step1 = ((0.154, ANKLE_H, 0.24), (-0.154, ANKLE_H + 0.14, -0.16))
    step2 = ((0.154, ANKLE_H, 0.05), (-0.154, ANKLE_H, -0.06))
    arms_swing = {
        'arm_l': arm((0.20, -0.40, 0.16), (-0.5, -0.6, 0.2), (-35, 0, -20)),
        'arm_r': arm((-0.20, -0.40, -0.14), (-0.55, -0.6, -0.35), (-25, 0, 22)),
    }
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.3, _pose(step1[0], step1[1], arms_swing, lean=6, yaw=-8,
                    drop=0.05, head=(4, -6, 0), pitch_l=-10, pitch_r=28), 'out'),
        (0.58, _pose(step2[0], step2[1], RELAXED, lean=4, yaw=6, drop=0.04,
                     head=(3, 5, 0)), 'out'),
        (0.8, _pose(*st, RELAXED, lean=3, yaw=2, drop=0.03, head=(2, 0, 0)),
         'out'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Lobby_Idle')
def l257(e):
    st = stance(z=-0.02)

    def at(u):
        b = math.sin(u * math.pi * 2)
        shift = 0.02 * math.sin(u * math.pi * 2)
        arms = {'arm_l': arm((0.19 + shift, -0.44 + 0.01 * b, 0.02),
                             (-0.5, -0.6, -0.4), (-8, 0, -14)),
                'arm_r': arm((-0.19 - shift, -0.44 - 0.01 * b, 0.02),
                             (-0.55, -0.6, -0.4), (-8, 0, 14))}
        return _pose(*st, arms, lean=2, drop=0.03 + 0.01 * b,
                     hip_x=shift, head=(1, 3 * b, 0))
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Lobby_Weapon_Show')
def l258(e):
    st = stance(z=-0.02)
    # weapon held across the chest for display, then turned to profile
    show = {'arm_l': arm((0.16, -0.30, 0.34), (0.35, -0.7, 0.55),
                         (-85, 20, -30)),
            'arm_r': arm(GRIP, (-0.5, -0.6, 0.5), (-70, -15, 30))}
    profile = {'arm_l': arm((0.20, -0.32, 0.30), (0.4, -0.7, 0.5),
                            (-80, 25, -35)),
               'arm_r': arm((-0.14, -0.34, 0.32), (-0.5, -0.65, 0.5),
                            (-85, -30, 35))}
    j_show = dict(finger_grip(1.0))
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.4, _pose(*st, show, lean=3, yaw=10, drop=0.03, head=(4, 8, 0),
                    fingers=1.0), 'out'),
        (0.68, _pose(*st, profile, lean=3, yaw=24, drop=0.04,
                     head=(4, 16, 0), fingers=1.0), 'out'),
        (1.0, _pose(*st, profile, lean=3, yaw=22, drop=0.04,
                    head=(4, 15, 0), fingers=1.0), 'smooth')], loop=False))


@register('Lobby_Character_Select')
def l259(e):
    st = stance(z=-0.02)
    point = {'arm_l': RELAXED['arm_l'],
             'arm_r': arm((-0.10, -0.18, 0.50), (-0.45, -0.5, 0.75),
                          (-95, -15, 20))}
    fist_ = {'arm_l': RELAXED['arm_l'],
             'arm_r': arm((-0.16, -0.34, 0.30), (-0.5, -0.6, 0.5),
                          (-80, -20, 35))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.36, _pose(*st, point, lean=6, yaw=-8, drop=0.05, fwd=0.02,
                     head=(4, -6, 0), fingers=0.15), 'out'),
        (0.56, _pose(*st, point, lean=6, yaw=-8, drop=0.05, fwd=0.02,
                     head=(6, -6, 0), fingers=0.15), 'linear'),
        (0.78, _pose(*st, fist_, lean=4, yaw=-4, drop=0.04,
                     head=(5, -3, 0), fingers=0.9), 'out'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Lobby_Ready')
def l260(e):
    st = stance(z=-0.04, w=0.17)
    pump = {'arm_l': arm((0.20, -0.34, 0.22), (0.4, -0.6, 0.5), (-70, 15, -35)),
            'arm_r': arm((-0.20, -0.34, 0.22), (-0.45, -0.6, 0.5),
                         (-70, -15, 35))}
    down = {'arm_l': arm((0.22, -0.42, 0.14), (0.4, -0.7, 0.4), (-45, 15, -40)),
            'arm_r': arm((-0.22, -0.42, 0.14), (-0.45, -0.7, 0.4),
                         (-45, -15, 40))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.3, _pose(*st, pump, lean=-6, drop=0.10, head=(-6, 0, 0),
                    fingers=0.95), 'out'),
        (0.5, _pose(*st, down, lean=14, drop=0.22, fwd=0.03,
                    head=(10, 0, 0), fingers=1.0), 'out'),
        (0.7, _pose(*st, down, lean=13, drop=0.21, head=(9, 0, 0),
                    fingers=1.0), 'linear'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')], loop=False))


@register('Match_Introduction')
def l261(e):
    st = stance(z=-0.03, w=0.17)
    spread = {'arm_l': arm((0.34, -0.22, 0.16), (0.5, -0.5, 0.5),
                           (-65, 20, -65)),
              'arm_r': arm((-0.34, -0.22, 0.16), (-0.55, -0.5, 0.5),
                           (-65, -20, 65))}
    chest = {'arm_l': arm((0.22, -0.36, 0.24), (0.4, -0.65, 0.5),
                          (-75, 15, -40)),
             'arm_r': arm((-0.22, -0.36, 0.24), (-0.45, -0.65, 0.5),
                          (-75, -15, 40))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.3, _pose(*st, chest, lean=-8, drop=0.10, head=(-8, 0, 0),
                    fingers=0.6), 'out'),
        (0.6, _pose(*st, spread, lean=-10, drop=0.06, fwd=-0.02,
                    head=(-12, 0, 0), fingers=0.1), 'out'),
        (1.0, _pose(*st, spread, lean=-9, drop=0.06, head=(-11, 0, 0),
                    fingers=0.1), 'smooth')], loop=False))


@register('Victory_Pose')
def l262(e):
    st = stance(z=-0.04, w=0.19)
    raise_ = {'arm_l': arm((0.30, -0.30, 0.10), (0.5, -0.55, 0.4),
                           (-55, 20, -60)),
              'arm_r': arm((-0.24, 0.30, 0.10), (-0.5, -0.2, 0.4),
                           (-160, -20, 40))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.42, _pose(*st, raise_, lean=-10, yaw=8, drop=0.04, fwd=-0.02,
                     head=(-12, 6, 0), fingers=0.95), 'out'),
        (0.66, _pose(*st, raise_, lean=-11, yaw=9, drop=0.05, fwd=-0.02,
                     head=(-13, 7, 0), fingers=1.0), 'linear'),
        (1.0, _pose(*st, raise_, lean=-10, yaw=8, drop=0.04,
                    head=(-12, 6, 0), fingers=1.0), 'smooth')], loop=False))


@register('Victory_Celebration')
def l263(e):
    st = stance(z=-0.04, w=0.18)
    up = {'arm_l': arm((0.26, 0.24, 0.14), (0.45, -0.25, 0.5), (-155, 20, -35)),
          'arm_r': arm((-0.26, 0.24, 0.14), (-0.5, -0.25, 0.5),
                       (-155, -20, 35))}
    land = {'arm_l': arm((0.28, -0.30, 0.14), (0.45, -0.55, 0.5), (-60, 20, -55)),
            'arm_r': arm((-0.28, -0.30, 0.14), (-0.5, -0.55, 0.5),
                         (-60, -20, 55))}
    air = ((0.154, 0.34, 0.0), (-0.154, 0.30, -0.02))
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.2, _pose(*st, land, lean=16, drop=0.30, head=(10, 0, 0),
                    fingers=0.4), 'out'),
        (0.42, _pose(air[0], air[1], up, lean=-14, drop=-0.24, fwd=0.02,
                     head=(-14, 0, 0), pitch_l=30, pitch_r=24, fingers=0.2),
         'out'),
        (0.6, _pose(air[0], air[1], up, lean=-13, drop=-0.22, head=(-13, 0, 0),
                    pitch_l=28, pitch_r=22, fingers=0.2), 'linear'),
        (0.8, _pose(*st, land, lean=14, drop=0.26, head=(9, 0, 0),
                    fingers=0.4), 'in'),
        (1.0, _pose(*st, up, lean=-8, drop=0.04, head=(-10, 0, 0),
                    fingers=0.3), 'smooth')], loop=False))


@register('MVP_Showcase')
def l264(e):
    st = stance(z=-0.03, w=0.18)
    point = {'arm_l': RELAXED['arm_l'],
             'arm_r': arm((-0.08, -0.16, 0.52), (-0.45, -0.5, 0.8),
                          (-95, -12, 18))}
    cross = {'arm_l': arm((0.10, -0.32, 0.30), (0.3, -0.65, 0.55),
                          (-85, 20, -30)),
             'arm_r': arm((-0.10, -0.34, 0.28), (-0.35, -0.65, 0.55),
                          (-85, -20, 30))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.32, _pose(*st, point, lean=5, yaw=-6, drop=0.04, head=(3, -5, 0),
                     fingers=0.1), 'out'),
        (0.56, _pose(*st, point, lean=5, yaw=6, drop=0.04, head=(3, 5, 0),
                     fingers=0.1), 'out'),
        (0.8, _pose(*st, cross, lean=-5, drop=0.05, head=(-6, 0, 0),
                    fingers=0.5), 'out'),
        (1.0, _pose(*st, cross, lean=-5, drop=0.05, head=(-6, 0, 0),
                    fingers=0.5), 'smooth')], loop=False))


@register('Defeat_Reaction')
def l265(e):
    st = stance(z=-0.02)
    head_hold = {'arm_l': arm((0.20, -0.16, 0.24), (0.4, -0.5, 0.55),
                              (-130, 25, -35)),
                 'arm_r': arm((-0.20, -0.16, 0.24), (-0.45, -0.5, 0.55),
                              (-130, -25, 35))}
    slump = {'arm_l': arm((0.18, -0.46, 0.06), (-0.5, -0.6, -0.3), (-20, 0, -20)),
             'arm_r': arm((-0.18, -0.46, 0.06), (-0.55, -0.6, -0.3),
                          (-20, 0, 20))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.26, _pose(*st, head_hold, lean=14, drop=0.12, head=(18, 0, 0),
                     fingers=0.3), 'out'),
        (0.54, _pose(*st, head_hold, lean=16, drop=0.14, head=(20, 0, 0),
                     fingers=0.35), 'linear'),
        (0.82, _pose(*st, slump, lean=20, drop=0.16, head=(24, 0, 0),
                     fingers=0.15), 'in'),
        (1.0, _pose(*st, slump, lean=19, drop=0.15, head=(23, 0, 0),
                    fingers=0.15), 'smooth')], loop=False))
