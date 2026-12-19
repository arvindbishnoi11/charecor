"""poses_emotes.py — 35 premium VFX emotes (266-300).

Each emote has its own mechanics (no shared choreography): dance isolations,
robot pops, martial forms, levitation, spins with toe pivots, kneeling
ceremonies, and so on. Loop-flagged emotes (268/271/273/281/283/291/292)
start and end on identical poses. VFX metadata rides in the manifest and is
spawned by the runtime, never by these tracks.
"""

from anim_core import Pose, q_from_euler_deg
from poses_base import (REST_HIP_Y, ANKLE_H, POLE, Seq, seq_evaluator,
                        finger_grip)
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


def _loop(ev_keys):
    return seq_evaluator(Seq(ev_keys, loop=True))


def _once(ev_keys):
    return seq_evaluator(Seq(ev_keys, loop=False))


RELAXED = {
    'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
    'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14)),
}


# ------------------------------------------------------ 266 Flame_Dancer
@register('Emote_Flame_Dancer')
def e266(e):
    st = stance(z=-0.03, w=0.17)
    wave_r = {'arm_l': arm((0.24, -0.30, 0.20), (0.45, -0.6, 0.5), (-70, 20, -55)),
              'arm_r': arm((-0.20, 0.26, 0.18), (-0.5, -0.2, 0.5),
                           (-155, -25, 40))}
    wave_l = {'arm_l': arm((0.20, 0.26, 0.18), (0.45, -0.2, 0.5),
                           (-155, 25, -40)),
              'arm_r': arm((-0.24, -0.30, 0.20), (-0.5, -0.6, 0.5),
                           (-70, -20, 55))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=3, drop=0.04), 'smooth'),
        (0.16, _pose(*st, wave_r, lean=-6, yaw=16, roll=-8, drop=0.06,
                     head=(-8, 10, -6), fingers=0.2), 'out'),
        (0.34, _pose(*st, wave_l, lean=-4, yaw=-16, roll=8, drop=0.10,
                     head=(-6, -10, 6), fingers=0.2), 'out'),
        (0.52, _pose(*st, wave_r, lean=-8, yaw=20, roll=-10, drop=0.05,
                     head=(-9, 12, -7), fingers=0.15), 'out'),
        (0.70, _pose(*st, wave_l, lean=-5, yaw=-20, roll=10, drop=0.11,
                     head=(-7, -12, 7), fingers=0.15), 'out'),
        (0.86, _pose(*st, RELAXED, lean=4, yaw=8, drop=0.06,
                     head=(-4, 5, 0)), 'out'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.04), 'smooth')])


# ------------------------------------------------------ 267 Frost_Snowfall
@register('Emote_Frost_Snowfall')
def e267(e):
    st = stance(z=-0.02)
    rise = {'arm_l': arm((0.26, 0.14, 0.24), (0.45, -0.3, 0.5), (-135, 25, -45)),
            'arm_r': arm((-0.26, 0.14, 0.24), (-0.5, -0.3, 0.5),
                         (-135, -25, 45))}
    flutter = {'arm_l': arm((0.28, -0.06, 0.34), (0.5, -0.4, 0.6),
                            (-105, 35, -55)),
               'arm_r': arm((-0.28, -0.06, 0.34), (-0.55, -0.4, 0.6),
                            (-105, -35, 55))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.3, _pose(*st, rise, lean=-6, drop=-0.05, head=(-8, 4, 0),
                    fingers=0.1), 'out'),
        (0.5, _pose(*st, flutter, lean=-4, roll=5, drop=-0.06,
                    head=(-6, 6, 4), fingers=0.05), 'out'),
        (0.7, _pose(*st, flutter, lean=-4, roll=-5, drop=-0.05,
                    head=(-6, -6, -4), fingers=0.05), 'out'),
        (0.88, _pose(*st, RELAXED, lean=3, drop=0.02, head=(-3, 0, 0)),
         'in'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')])


# ------------------------------------------------------ 268 Neon_Sweep (loop)
@register('Emote_Neon_Sweep')
def e268(e):
    st = stance(z=-0.02, w=0.16)
    sweep_r = {'arm_l': arm((0.24, -0.34, 0.10), (0.45, -0.6, 0.4), (-55, 15, -50)),
               'arm_r': arm((-0.34, -0.10, 0.44), (-0.55, -0.45, 0.7),
                            (-95, -30, 55))}
    sweep_l = {'arm_l': arm((0.34, -0.10, 0.44), (0.5, -0.45, 0.7),
                            (-95, 30, -55)),
               'arm_r': arm((-0.24, -0.34, 0.10), (-0.5, -0.6, 0.4),
                            (-55, -15, 50))}
    mid = {'arm_l': arm((0.22, -0.24, 0.34), (0.4, -0.6, 0.55), (-85, 15, -40)),
           'arm_r': arm((-0.22, -0.24, 0.34), (-0.45, -0.6, 0.55),
                        (-85, -15, 40))}
    return _loop([
        (0.0, _pose(*st, mid, lean=3, hip_x=0, drop=0.05), 'smooth'),
        (0.25, _pose(*st, sweep_r, lean=4, yaw=12, hip_x=0.05, drop=0.08,
                     head=(3, 8, 0), fingers=0.2), 'out'),
        (0.5, _pose(*st, mid, lean=3, hip_x=0, drop=0.05), 'out'),
        (0.75, _pose(*st, sweep_l, lean=4, yaw=-12, hip_x=-0.05, drop=0.08,
                     head=(3, -8, 0), fingers=0.2), 'out'),
        (1.0, _pose(*st, mid, lean=3, hip_x=0, drop=0.05), 'smooth')])


# ------------------------------------------------------ 269 Robo_Circuit
@register('Emote_Robo_Circuit')
def e269(e):
    st = stance(z=-0.02, w=0.16)
    box_a = {'arm_l': arm((0.30, -0.24, 0.18), (0.5, -0.55, 0.5),
                          (-90, 90, -90)),
             'arm_r': arm((-0.24, -0.34, 0.34), (-0.5, -0.6, 0.6),
                          (-90, -90, 90))}
    box_b = {'arm_l': arm((0.16, -0.40, 0.40), (0.35, -0.7, 0.65),
                          (-90, 45, -45)),
             'arm_r': arm((-0.30, -0.10, 0.24), (-0.55, -0.4, 0.55),
                          (-90, -45, 45))}
    snap = {'arm_l': arm((0.28, 0.04, 0.26), (0.5, -0.35, 0.55),
                         (-140, 60, -70)),
            'arm_r': arm((-0.16, -0.42, 0.14), (-0.5, -0.65, 0.4),
                         (-50, -30, 40))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'linear'),
        (0.14, _pose(*st, box_a, lean=0, yaw=0, drop=0.04, head=(0, 22, 0),
                     fingers=0.6), 'linear'),
        (0.30, _pose(*st, box_a, lean=0, yaw=0, drop=0.04, head=(0, -18, 0),
                     fingers=0.6), 'linear'),
        (0.46, _pose(*st, box_b, lean=4, yaw=-10, drop=0.07, head=(6, -8, 0),
                     fingers=0.4), 'linear'),
        (0.62, _pose(*st, box_b, lean=4, yaw=-10, drop=0.07, head=(6, 14, 0),
                     fingers=0.4), 'linear'),
        (0.80, _pose(*st, snap, lean=-4, yaw=14, roll=-6, drop=0.05,
                     head=(-4, 10, -4), fingers=0.3), 'linear'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'linear')])


# ------------------------------------------------------ 270 Karate_Burst
@register('Emote_Karate_Burst')
def e270(e):
    st = stance(z=-0.04, w=0.18)
    guard = {'arm_l': arm((0.16, -0.20, 0.30), (0.35, -0.55, 0.6),
                          (-95, 25, -30)),
             'arm_r': arm((-0.16, -0.22, 0.28), (-0.4, -0.55, 0.6),
                          (-95, -25, 30))}
    chop_r = {'arm_l': dict(guard['arm_l']),
              'arm_r': arm((-0.30, -0.06, 0.50), (-0.55, -0.4, 0.8),
                           (-100, -35, 55))}
    chop_l = {'arm_l': arm((0.30, -0.06, 0.50), (0.5, -0.4, 0.8),
                           (-100, 35, -55)),
              'arm_r': dict(guard['arm_r'])}
    kick_leg = ((0.17, ANKLE_H, -0.06), (-0.154, 0.78, 0.44))
    kiai = {'arm_l': arm((0.26, -0.34, 0.24), (0.45, -0.6, 0.55),
                         (-80, 20, -50)),
            'arm_r': arm((-0.26, -0.34, 0.24), (-0.5, -0.6, 0.55),
                         (-80, -20, 50))}
    return _once([
        (0.0, _pose(*st, guard, lean=6, yaw=8, drop=0.10, head=(4, 6, 0),
                    fingers=0.9), 'smooth'),
        (0.22, _pose(*st, chop_r, lean=8, yaw=20, drop=0.10, fwd=0.03,
                     head=(4, 12, 0), fingers=0.85), 'out'),
        (0.42, _pose(*st, chop_l, lean=8, yaw=-18, drop=0.11, fwd=0.03,
                     head=(4, -10, 0), fingers=0.85), 'out'),
        (0.64, _pose(kick_leg[0], kick_leg[1], guard, lean=-8, yaw=6,
                     drop=0.06, fwd=-0.03, head=(-4, 4, 0),
                     pitch_r=-75, fingers=0.9), 'out'),
        (0.84, _pose(*st, kiai, lean=4, yaw=0, drop=0.14, head=(4, 0, 0),
                     fingers=1.0), 'out'),
        (1.0, _pose(*st, guard, lean=6, yaw=8, drop=0.10, head=(4, 6, 0),
                    fingers=0.9), 'smooth')])


# ------------------------------------------------------ 271 Zombie_Shuffle (loop)
@register('Emote_Zombie_Shuffle')
def e271(e):
    arms_f = {'arm_l': arm((0.22, -0.36, 0.44), (0.4, -0.7, 0.7),
                           (-95, 15, -25)),
              'arm_r': arm((-0.20, -0.40, 0.42), (-0.45, -0.7, 0.7),
                           (-95, -15, 25))}
    step_l = ((0.16, 0.22, 0.16), (-0.154, ANKLE_H, -0.06))
    step_r = ((0.154, ANKLE_H, 0.02), (-0.16, 0.22, -0.20))
    base = ((0.154, ANKLE_H, 0.02), (-0.154, ANKLE_H, -0.06))
    return _loop([
        (0.0, _pose(*base, arms_f, lean=14, yaw=6, drop=0.14, fwd=0.04,
                    head=(16, -10, 8), fingers=0.25), 'smooth'),
        (0.25, _pose(step_l[0], step_l[1], arms_f, lean=15, yaw=-4,
                     drop=0.15, fwd=0.04, head=(17, 8, -6), fingers=0.25),
         'out'),
        (0.5, _pose(*base, arms_f, lean=14, yaw=6, drop=0.14, fwd=0.04,
                    head=(16, -10, 8), fingers=0.25), 'out'),
        (0.75, _pose(step_r[0], step_r[1], arms_f, lean=15, yaw=-4,
                     drop=0.15, fwd=0.04, head=(17, 8, -6), fingers=0.25),
         'out'),
        (1.0, _pose(*base, arms_f, lean=14, yaw=6, drop=0.14, fwd=0.04,
                    head=(16, -10, 8), fingers=0.25), 'smooth')])


# ------------------------------------------------------ 272 Golden_Rain
@register('Emote_Golden_Rain')
def e272(e):
    st = stance(z=-0.02)
    up = {'arm_l': arm((0.24, 0.30, 0.20), (0.45, -0.2, 0.5), (-155, 30, -40)),
          'arm_r': arm((-0.24, 0.30, 0.20), (-0.5, -0.2, 0.5),
                       (-155, -30, 40))}
    down = {'arm_l': arm((0.26, -0.14, 0.36), (0.5, -0.45, 0.65),
                         (-100, 40, -55)),
            'arm_r': arm((-0.26, -0.14, 0.36), (-0.55, -0.45, 0.65),
                         (-100, -40, 55))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.3, _pose(*st, up, lean=-8, drop=-0.06, head=(-10, 0, 0),
                    fingers=0.05), 'out'),
        (0.5, _pose(*st, down, lean=-2, roll=6, drop=-0.05, head=(-4, 5, 4),
                    fingers=0.05), 'out'),
        (0.7, _pose(*st, down, lean=-2, roll=-6, drop=-0.04,
                    head=(-4, -5, -4), fingers=0.05), 'out'),
        (0.88, _pose(*st, RELAXED, lean=3, drop=0.02), 'in'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')])


# ------------------------------------------------------ 273 DJ_Drop (loop)
@register('Emote_DJ_Drop')
def e273(e):
    st = stance(z=-0.03, w=0.17)

    def at(u):
        th = u * math.pi * 2
        bounce = 0.5 - 0.5 * math.cos(th * 2)
        L = arm((0.20 + 0.05 * math.cos(th), -0.44 - 0.04 * bounce,
                 0.34 + 0.05 * math.sin(th)), (0.4, -0.75, 0.6),
                (-60, 20, -35))
        R = arm((-0.20 + 0.05 * math.cos(th + math.pi),
                 -0.44 - 0.04 * bounce, 0.34 + 0.05 * math.sin(th + math.pi)),
                (-0.45, -0.75, 0.6), (-60, -20, 35))
        return _pose(*st, {'arm_l': L, 'arm_r': R}, lean=24 + 5 * bounce,
                     drop=0.34 + 0.10 * bounce, fwd=0.05,
                     head=(18, 8 * math.sin(th), 0), fingers=0.35)
    return _loop([(0.0, at(0), 'smooth'),
                  (0.5, at(0.5), 'smooth'),
                  (1.0, at(1.0), 'smooth')])


# ------------------------------------------------------ 274 Star_Strut
@register('Emote_Star_Strut')
def e274(e):
    hip_hand = {'arm_l': arm((0.24, -0.38, 0.06), (0.45, -0.65, 0.35),
                             (-45, 25, -50)),
                'arm_r': arm((-0.22, 0.24, 0.24), (-0.5, -0.25, 0.55),
                             (-140, -25, 45))}
    pose_pt = {'arm_l': arm((0.24, -0.38, 0.06), (0.45, -0.65, 0.35),
                            (-45, 25, -50)),
               'arm_r': arm((-0.18, 0.34, 0.30), (-0.5, -0.15, 0.6),
                            (-150, -25, 40))}
    knee_l = ((0.16, 0.34, 0.14), (-0.154, ANKLE_H, -0.06))
    knee_r = ((0.154, ANKLE_H, 0.04), (-0.16, 0.34, -0.18))
    base = ((0.154, ANKLE_H, 0.02), (-0.154, ANKLE_H, -0.06))
    return _once([
        (0.0, _pose(*base, hip_hand, lean=3, yaw=8, roll=6, drop=0.05,
                    head=(2, 6, 4), fingers=0.7), 'smooth'),
        (0.24, _pose(knee_l[0], knee_l[1], pose_pt, lean=4, yaw=-6,
                     roll=-6, drop=0.06, head=(2, -5, -4), fingers=0.6),
         'out'),
        (0.48, _pose(*base, hip_hand, lean=3, yaw=8, roll=6, drop=0.05,
                     head=(2, 6, 4), fingers=0.7), 'out'),
        (0.72, _pose(knee_r[0], knee_r[1], pose_pt, lean=4, yaw=-6,
                     roll=-6, drop=0.06, head=(2, -5, -4), fingers=0.6),
         'out'),
        (0.88, _pose(*base, pose_pt, lean=2, yaw=0, drop=0.04,
                     head=(2, 0, 0), fingers=0.5), 'out'),
        (1.0, _pose(*base, hip_hand, lean=3, yaw=8, roll=6, drop=0.05,
                    head=(2, 6, 4), fingers=0.7), 'smooth')])


# ------------------------------------------------------ 275 Space_Walk
@register('Emote_Space_Walk')
def e275(e):
    # moon-glide: feet hover slightly while sliding back (straight X-locked
    # paths), arms float with delay
    glide_l = ((0.154, 0.14, -0.22), (-0.154, 0.15, -0.10))
    glide_r = ((0.154, 0.15, -0.10), (-0.154, 0.14, -0.24))
    base = ((0.154, 0.145, -0.14), (-0.154, 0.145, -0.16))
    float_a = {'arm_l': arm((0.30, -0.14, 0.30), (0.5, -0.45, 0.6),
                            (-95, 30, -55)),
               'arm_r': arm((-0.26, -0.26, 0.22), (-0.5, -0.55, 0.5),
                            (-80, -30, 50))}
    float_b = {'arm_l': arm((0.26, -0.26, 0.22), (0.5, -0.55, 0.5),
                            (-80, 30, -50)),
               'arm_r': arm((-0.30, -0.14, 0.30), (-0.5, -0.45, 0.6),
                            (-95, -30, 55))}
    return _once([
        (0.0, _pose(*base, float_a, lean=-4, roll=5, drop=0.02,
                    head=(-4, 5, 4), fingers=0.1), 'smooth'),
        (0.26, _pose(glide_l[0], glide_l[1], float_b, lean=-5, roll=-5,
                     drop=0.03, head=(-5, -5, -4), fingers=0.1), 'linear'),
        (0.52, _pose(*base, float_a, lean=-4, roll=5, drop=0.02,
                     head=(-4, 5, 4), fingers=0.1), 'linear'),
        (0.76, _pose(glide_r[0], glide_r[1], float_b, lean=-5, roll=-5,
                     drop=0.03, head=(-5, -5, -4), fingers=0.1), 'linear'),
        (1.0, _pose(*base, float_a, lean=-4, roll=5, drop=0.02,
                    head=(-4, 5, 4), fingers=0.1), 'smooth')])


# ------------------------------------------------------ 276 Thunder_Clasp
@register('Emote_Thunder_Clasp')
def e276(e):
    st = stance(z=-0.03, w=0.17)
    clap = {'arm_l': arm((0.06, 0.44, 0.14), (0.35, -0.1, 0.4),
                         (-170, 45, -30)),
            'arm_r': arm((-0.06, 0.44, 0.14), (-0.4, -0.1, 0.4),
                         (-170, -45, 30))}
    swing = {'arm_l': arm((0.26, -0.36, -0.14), (0.45, -0.55, -0.55),
                          (-35, 0, -55)),
             'arm_r': arm((-0.26, -0.36, -0.14), (-0.5, -0.55, -0.55),
                          (-35, 0, 55))}
    stomp_l = ((0.16, 0.44, 0.10), (-0.154, ANKLE_H, -0.07))
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.04), 'smooth'),
        (0.2, _pose(*st, swing, lean=14, drop=0.24, head=(10, 0, 0),
                    fingers=0.4), 'out'),
        (0.42, _pose(*st, clap, lean=-12, drop=-0.10, head=(-14, 0, 0),
                     fingers=0.15), 'out'),
        (0.6, _pose(*st, clap, lean=-10, drop=-0.08, head=(-12, 0, 0),
                    fingers=0.15), 'linear'),
        (0.8, _pose(stomp_l[0], stomp_l[1], swing, lean=16, drop=0.30,
                    head=(12, 0, 0), pitch_l=-45, fingers=0.5), 'out'),
        (1.0, _pose(*st, RELAXED, lean=4, drop=0.06), 'smooth')])


# ------------------------------------------------------ 277 Bubble_Pop
@register('Emote_Bubble_Pop')
def e277(e):
    st = stance(z=-0.02, w=0.16)
    hold = {'arm_l': arm((0.14, -0.26, 0.34), (0.35, -0.6, 0.65),
                         (-85, 30, -35)),
            'arm_r': arm((-0.10, -0.28, 0.36), (-0.4, -0.6, 0.65),
                         (-85, -45, 35))}
    poke = {'arm_l': dict(hold['arm_l']),
            'arm_r': arm((-0.04, -0.22, 0.52), (-0.4, -0.5, 0.85),
                         (-95, -75, 30))}
    return _once([
        (0.0, _pose(*st, hold, lean=4, yaw=6, drop=0.06, head=(4, 5, 0),
                    fingers=0.5), 'smooth'),
        (0.3, _pose(*st, hold, lean=4, yaw=8, drop=0.08, head=(4, 7, 0),
                    fingers=0.5), 'out'),
        (0.5, _pose(*st, poke, lean=6, yaw=-6, hip_x=0.05, drop=0.06,
                    head=(5, -5, 0), fingers=0.05), 'out'),
        (0.7, _pose(*st, hold, lean=4, yaw=6, drop=0.07, head=(4, 5, 0),
                    fingers=0.5), 'out'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')])


# ------------------------------------------------------ 278 Rose_Salute
@register('Emote_Rose_Salute')
def e278(e):
    st = stance(z=-0.02)
    heart = {'arm_l': RELAXED['arm_l'],
             'arm_r': arm((-0.12, -0.32, 0.22), (-0.4, -0.6, 0.5),
                          (-100, -30, 35))}
    offer = {'arm_l': RELAXED['arm_l'],
             'arm_r': arm((-0.08, -0.24, 0.48), (-0.4, -0.5, 0.8),
                          (-85, -60, 30))}
    brow = {'arm_l': RELAXED['arm_l'],
            'arm_r': arm((-0.16, -0.06, 0.28), (-0.45, -0.4, 0.55),
                         (-135, -55, 45))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.26, _pose(*st, heart, lean=2, yaw=6, drop=0.03, head=(3, 5, 0),
                     fingers=0.4), 'out'),
        (0.5, _pose(*st, offer, lean=6, yaw=10, drop=0.05, head=(6, 8, 0),
                    fingers=0.15), 'out'),
        (0.76, _pose(*st, brow, lean=-2, yaw=4, drop=0.03, head=(-4, 3, 0),
                     fingers=0.5), 'out'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')])


# ------------------------------------------------------ 279 Dragon_Breath
@register('Emote_Dragon_Breath')
def e279(e):
    st = stance(z=-0.05, w=0.18)
    gather = {'arm_l': arm((0.16, -0.34, 0.24), (0.35, -0.65, 0.55),
                           (-85, 30, -35)),
              'arm_r': arm((-0.16, -0.34, 0.24), (-0.4, -0.65, 0.55),
                           (-85, -30, 35))}
    blast = {'arm_l': arm((0.24, -0.30, 0.46), (0.4, -0.6, 0.8),
                          (-95, 25, -45)),
             'arm_r': arm((-0.24, -0.30, 0.46), (-0.45, -0.6, 0.8),
                          (-95, -25, 45))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth'),
        (0.24, _pose(*st, gather, lean=22, drop=0.40, fwd=0.05,
                     head=(18, 0, 0), fingers=0.7), 'out'),
        (0.44, _pose(*st, gather, lean=24, drop=0.44, fwd=0.06,
                     head=(20, 0, 0), fingers=0.8), 'linear'),
        (0.62, _pose(*st, blast, lean=-14, drop=0.18, fwd=-0.04,
                     head=(-22, 0, 0), fingers=0.15), 'out'),
        (0.78, _pose(*st, blast, lean=-12, drop=0.16, head=(-19, 0, 0),
                     fingers=0.15), 'linear'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')])


# ------------------------------------------------------ 280 Orbit_Head
@register('Emote_Orbit_Head')
def e280(e):
    st = stance(z=-0.02)

    def at(u):
        th = u * math.pi * 2
        # both hands circle the head at radius ~0.3
        L = arm((0.10 + 0.16 * math.cos(th), 0.16 + 0.10 * math.sin(th),
                 0.16 + 0.14 * math.sin(th)), (0.4, -0.35, 0.5),
                (-130 + 30 * math.sin(th), 30, -35))
        R = arm((-0.10 + 0.16 * math.cos(th + math.pi),
                 0.16 + 0.10 * math.sin(th + math.pi),
                 0.16 + 0.14 * math.sin(th + math.pi)),
                (-0.45, -0.35, 0.5), (-130 + 30 * math.sin(th + math.pi), -30, 35))
        return _pose(*st, {'arm_l': L, 'arm_r': R}, lean=-4,
                     yaw=8 * math.sin(th), drop=0.04,
                     head=(-4, 10 * math.sin(th), 0), fingers=0.2)
    return _once([(0.0, at(0), 'linear'),
                  (0.5, at(0.5), 'linear'),
                  (1.0, at(1.0), 'linear')])


# ------------------------------------------------------ 281 Pixel_Dance (loop)
@register('Emote_Pixel_Dance')
def e281(e):
    block_a = {'arm_l': arm((0.30, -0.20, 0.24), (0.5, -0.5, 0.55),
                            (-90, 90, -45)),
               'arm_r': arm((-0.16, -0.44, 0.10), (-0.5, -0.65, 0.35),
                            (-45, -45, 90))}
    block_b = {'arm_l': arm((0.16, -0.44, 0.10), (0.4, -0.65, 0.35),
                            (-45, 45, -90)),
               'arm_r': arm((-0.30, -0.20, 0.24), (-0.55, -0.5, 0.55),
                            (-90, -90, 45))}
    step_l = ((0.24, ANKLE_H, 0.04), (-0.154, ANKLE_H, -0.06))
    step_r = ((0.154, ANKLE_H, 0.04), (-0.24, ANKLE_H, -0.06))
    base = ((0.154, ANKLE_H, 0.02), (-0.154, ANKLE_H, -0.06))
    return _loop([
        (0.0, _pose(*base, block_a, lean=2, yaw=8, drop=0.06, head=(2, 6, 0),
                    fingers=0.5), 'linear'),
        (0.25, _pose(step_l[0], step_l[1], block_b, lean=2, yaw=-8,
                     hip_x=0.03, drop=0.08, head=(2, -6, 0), fingers=0.5),
         'linear'),
        (0.5, _pose(*base, block_a, lean=2, yaw=8, drop=0.06, head=(2, 6, 0),
                    fingers=0.5), 'linear'),
        (0.75, _pose(step_r[0], step_r[1], block_b, lean=2, yaw=-8,
                     hip_x=-0.03, drop=0.08, head=(2, -6, 0), fingers=0.5),
         'linear'),
        (1.0, _pose(*base, block_a, lean=2, yaw=8, drop=0.06, head=(2, 6, 0),
                    fingers=0.5), 'linear')])


# ------------------------------------------------------ 282 Sakura_Drift
@register('Emote_Sakura_Drift')
def e282(e):
    st = stance(z=-0.02)
    petal_a = {'arm_l': arm((0.30, -0.06, 0.34), (0.5, -0.4, 0.65),
                            (-105, 40, -60)),
               'arm_r': arm((-0.24, -0.34, 0.18), (-0.5, -0.6, 0.45),
                            (-65, -25, 45))}
    petal_b = {'arm_l': arm((0.24, -0.34, 0.18), (0.45, -0.6, 0.45),
                            (-65, 25, -45)),
               'arm_r': arm((-0.30, -0.06, 0.34), (-0.55, -0.4, 0.65),
                            (-105, -40, 60))}
    curtsy = ((0.12, ANKLE_H, 0.06), (-0.20, 0.30, -0.16))
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.24, _pose(*st, petal_a, lean=4, yaw=14, roll=8, drop=0.06,
                     head=(4, 10, 6), fingers=0.1), 'out'),
        (0.48, _pose(*st, petal_b, lean=4, yaw=-14, roll=-8, drop=0.08,
                     head=(4, -10, -6), fingers=0.1), 'out'),
        (0.72, _pose(curtsy[0], curtsy[1], petal_a, lean=12, yaw=8,
                     roll=5, drop=0.30, head=(10, 6, 4), fingers=0.1),
         'out'),
        (0.88, _pose(*st, petal_b, lean=5, yaw=-6, drop=0.07,
                     head=(4, -4, 0), fingers=0.1), 'in'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')])


# ------------------------------------------------------ 283 Voltage_Groove (loop)
@register('Emote_Voltage_Groove')
def e283(e):
    st = stance(z=-0.03, w=0.17)
    zig_a = {'arm_l': arm((0.30, -0.10, 0.40), (0.5, -0.45, 0.7),
                          (-100, 60, -70)),
             'arm_r': arm((-0.20, -0.42, 0.14), (-0.5, -0.65, 0.4),
                          (-55, -30, 45))}
    zig_b = {'arm_l': arm((0.20, -0.42, 0.14), (0.4, -0.65, 0.4),
                          (-55, 30, -45)),
             'arm_r': arm((-0.30, -0.10, 0.40), (-0.55, -0.45, 0.7),
                          (-100, -60, 70))}

    def at(u):
        th = u * math.pi * 2
        pop = 0.5 - 0.5 * math.cos(th * 4)   # double-time pops
        arms = zig_a if math.sin(th * 2) >= 0 else zig_b
        return _pose(*st, arms, lean=6, yaw=14 * math.sin(th),
                     roll=8 * math.sin(th * 2), drop=0.10 + 0.06 * pop,
                     head=(4, 8 * math.sin(th), 5 * math.sin(th * 2)),
                     fingers=0.35)
    return _loop([(0.0, at(0), 'linear'),
                  (0.5, at(0.5), 'linear'),
                  (1.0, at(1.0), 'linear')])


# ------------------------------------------------------ 284 Mystic_Chant
@register('Emote_Mystic_Chant')
def e284(e):
    st = stance(z=-0.02, w=0.16)
    pray = {'arm_l': arm((0.05, -0.26, 0.30), (0.3, -0.6, 0.6),
                         (-95, 55, -30)),
            'arm_r': arm((-0.05, -0.26, 0.30), (-0.35, -0.6, 0.6),
                         (-95, -55, 30))}
    high = {'arm_l': arm((0.08, 0.36, 0.24), (0.3, -0.1, 0.45),
                         (-165, 40, -30)),
            'arm_r': arm((-0.08, 0.36, 0.24), (-0.35, -0.1, 0.45),
                         (-165, -40, 30))}
    open_ = {'arm_l': arm((0.34, 0.06, 0.24), (0.5, -0.35, 0.55),
                          (-120, 45, -75)),
             'arm_r': arm((-0.34, 0.06, 0.24), (-0.55, -0.35, 0.55),
                          (-120, -45, 75))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.04), 'smooth'),
        (0.24, _pose(*st, pray, lean=4, drop=0.06, head=(8, 0, 0),
                     fingers=0.3), 'out'),
        (0.5, _pose(*st, high, lean=-8, drop=-0.06, head=(-14, 0, 0),
                    fingers=0.1), 'out'),
        (0.7, _pose(*st, open_, lean=-6, roll=4, drop=-0.05,
                    head=(-11, 5, 3), fingers=0.05), 'out'),
        (0.88, _pose(*st, RELAXED, lean=3, drop=0.02), 'in'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.04), 'smooth')])


# ------------------------------------------------------ 285 Bull_Horn
@register('Emote_Bull_Horn')
def e285(e):
    st = stance(z=-0.05, w=0.18)
    horns = {'arm_l': arm((0.24, -0.02, 0.20), (0.45, -0.4, 0.5),
                          (-135, 70, -60)),
             'arm_r': arm((-0.24, -0.02, 0.20), (-0.5, -0.4, 0.5),
                          (-135, -70, 60))}
    charge = {'arm_l': arm((0.28, -0.34, 0.10), (0.5, -0.6, 0.4),
                           (-55, 25, -60)),
              'arm_r': arm((-0.28, -0.34, 0.10), (-0.55, -0.6, 0.4),
                           (-55, -25, 60))}
    stomp = ((0.17, 0.40, 0.14), (-0.17, ANKLE_H, -0.08))
    return _once([
        (0.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth'),
        (0.24, _pose(*st, horns, lean=-6, drop=0.10, head=(-8, 0, 0),
                     fingers=0.9), 'out'),
        (0.46, _pose(*st, horns, lean=10, drop=0.16, fwd=0.04,
                     head=(14, 0, 0), fingers=1.0), 'out'),
        (0.68, _pose(stomp[0], stomp[1], charge, lean=18, drop=0.34,
                     fwd=0.05, head=(18, 0, 0), pitch_l=-50, fingers=0.95),
         'out'),
        (0.86, _pose(*st, horns, lean=-4, drop=0.08, head=(-6, 0, 0),
                     fingers=0.95), 'in'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')])


# ------------------------------------------------------ 286 Firework_Burst
@register('Emote_Firework_Burst')
def e286(e):
    st = stance(z=-0.03, w=0.17)
    crouch = {'arm_l': arm((0.16, -0.44, 0.22), (0.35, -0.7, 0.5),
                           (-70, 25, -35)),
              'arm_r': arm((-0.16, -0.44, 0.22), (-0.4, -0.7, 0.5),
                           (-70, -25, 35))}
    burst = {'arm_l': arm((0.34, 0.24, 0.20), (0.5, -0.2, 0.5),
                          (-155, 35, -70)),
             'arm_r': arm((-0.34, 0.24, 0.20), (-0.55, -0.2, 0.5),
                          (-155, -35, 70))}
    air = ((0.17, 0.36, 0.04), (-0.17, 0.32, -0.06))
    return _once([
        (0.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth'),
        (0.22, _pose(*st, crouch, lean=26, drop=0.44, fwd=0.05,
                     head=(20, 0, 0), fingers=0.6), 'out'),
        (0.42, _pose(air[0], air[1], burst, lean=-16, drop=-0.26,
                     head=(-18, 0, 0), pitch_l=34, pitch_r=28,
                     fingers=0.05), 'out'),
        (0.6, _pose(air[0], air[1], burst, lean=-14, drop=-0.24,
                    head=(-16, 0, 0), pitch_l=32, pitch_r=26,
                    fingers=0.05), 'linear'),
        (0.8, _pose(*st, crouch, lean=22, drop=0.38, head=(16, 0, 0),
                    fingers=0.5), 'in'),
        (1.0, _pose(*st, burst, lean=-8, drop=0.04, head=(-10, 0, 0),
                    fingers=0.1), 'smooth')])


# ------------------------------------------------------ 287 Angel_Ascent
@register('Emote_Angel_Ascent')
def e287(e):
    st = stance(z=-0.02, w=0.15)
    wings = {'arm_l': arm((0.34, -0.02, 0.26), (0.5, -0.35, 0.6),
                          (-115, 40, -75)),
             'arm_r': arm((-0.34, -0.02, 0.26), (-0.55, -0.35, 0.6),
                          (-115, -40, 75))}
    halo = {'arm_l': arm((0.22, 0.34, 0.18), (0.4, -0.15, 0.45),
                         (-160, 45, -40)),
            'arm_r': arm((-0.22, 0.34, 0.18), (-0.45, -0.15, 0.45),
                         (-160, -45, 40))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.04), 'smooth'),
        (0.3, _pose(*st, wings, lean=-8, drop=-0.10, head=(-14, 0, 0),
                    fingers=0.05), 'out'),
        (0.55, _pose(*st, halo, lean=-12, drop=-0.16, head=(-18, 0, 0),
                     fingers=0.05), 'out'),
        (0.75, _pose(*st, halo, lean=-11, drop=-0.15, head=(-17, 0, 0),
                     fingers=0.05), 'linear'),
        (0.9, _pose(*st, wings, lean=-6, drop=-0.06, head=(-10, 0, 0),
                    fingers=0.05), 'in'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.04), 'smooth')])


# ------------------------------------------------------ 288 Demon_Fall
@register('Emote_Demon_Fall')
def e288(e):
    st = stance(z=-0.05, w=0.19)
    claw = {'arm_l': arm((0.26, -0.36, 0.36), (0.45, -0.7, 0.65),
                         (-95, 35, -50)),
            'arm_r': arm((-0.26, -0.36, 0.36), (-0.5, -0.7, 0.65),
                         (-95, -35, 50))}
    low = {'arm_l': arm((0.28, -0.52, 0.30), (0.5, -0.8, 0.55),
                        (-75, 40, -55)),
           'arm_r': arm((-0.28, -0.52, 0.30), (-0.55, -0.8, 0.55),
                        (-75, -40, 55))}
    lunge = ((0.19, ANKLE_H, 0.24), (-0.17, 0.36, -0.22))
    return _once([
        (0.0, _pose(*st, RELAXED, lean=4, drop=0.06), 'smooth'),
        (0.26, _pose(*st, low, lean=34, drop=0.56, fwd=0.07,
                     head=(26, -8, 0), fingers=0.95), 'out'),
        (0.5, _pose(lunge[0], lunge[1], claw, lean=18, yaw=8, drop=0.34,
                    fwd=0.10, head=(16, 6, 0), pitch_l=-25, pitch_r=35,
                    fingers=1.0), 'out'),
        (0.72, _pose(*st, claw, lean=26, yaw=-6, drop=0.44, fwd=0.05,
                     head=(22, -5, 0), fingers=1.0), 'out'),
        (0.88, _pose(*st, low, lean=32, drop=0.54, head=(25, -6, 0),
                     fingers=0.95), 'in'),
        (1.0, _pose(*st, RELAXED, lean=4, drop=0.06), 'smooth')])


# ------------------------------------------------------ 289 Kings_Crowning
@register('Emote_Kings_Crowning')
def e289(e):
    st = stance(z=-0.03, w=0.17)
    lift = {'arm_l': arm((0.20, 0.36, 0.24), (0.4, -0.15, 0.5),
                         (-160, 55, -40)),
            'arm_r': arm((-0.20, 0.36, 0.24), (-0.45, -0.15, 0.5),
                         (-160, -55, 40))}
    place = {'arm_l': arm((0.18, 0.20, 0.16), (0.4, -0.3, 0.45),
                          (-150, 65, -35)),
             'arm_r': arm((-0.18, 0.20, 0.16), (-0.45, -0.3, 0.45),
                          (-150, -65, 35))}
    kneel = ((0.154, ANKLE_H, 0.10), (-0.154, 0.42, -0.26))
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.04), 'smooth'),
        (0.3, _pose(*st, lift, lean=-6, drop=-0.04, head=(-10, 0, 0),
                    fingers=0.2), 'out'),
        (0.52, _pose(*st, place, lean=-2, drop=0.02, head=(-4, 0, 0),
                     fingers=0.35), 'out'),
        (0.76, _pose(kneel[0], kneel[1], place, lean=18, drop=0.58,
                     fwd=0.03, head=(16, 0, 0), pitch_r=-35, fingers=0.35),
         'in'),
        (0.9, _pose(kneel[0], kneel[1], place, lean=16, drop=0.56,
                    head=(14, 0, 0), pitch_r=-35, fingers=0.35), 'linear'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')])


# ------------------------------------------------------ 290 Holo_Salute
@register('Emote_Holo_Salute')
def e290(e):
    st = stance(z=-0.02, w=0.16)
    sal = {'arm_l': RELAXED['arm_l'],
           'arm_r': arm((-0.17, -0.02, 0.24), (-0.45, -0.4, 0.5),
                        (-145, -75, 50))}
    scan_a = dict(sal)
    return _once([
        (0.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth'),
        (0.26, _pose(*st, sal, lean=-3, drop=0.04, head=(-4, 0, 0),
                     fingers=0.6), 'out'),
        (0.46, _pose(*st, scan_a, lean=-3, yaw=16, drop=0.04,
                     head=(-4, 14, 0), fingers=0.6), 'out'),
        (0.66, _pose(*st, sal, lean=-3, yaw=-14, drop=0.04,
                     head=(-4, -12, 0), fingers=0.6), 'out'),
        (0.86, _pose(*st, sal, lean=-3, yaw=0, drop=0.04, head=(-4, 0, 0),
                     fingers=0.6), 'out'),
        (1.0, _pose(*st, RELAXED, lean=2, drop=0.03), 'smooth')])


# ------------------------------------------------------ 291 Typhoon_Spin (loop)
@register('Emote_Typhoon_Spin')
def e291(e):
    # pivot on the toes (ankles lifted out of the stance band) while the
    # body yaws a full 360 so the loop wraps exactly
    toe = ((0.13, 0.145, 0.0), (-0.13, 0.145, -0.02))
    wide = {'arm_l': arm((0.34, -0.14, 0.26), (0.5, -0.45, 0.6),
                         (-100, 35, -70)),
            'arm_r': arm((-0.34, -0.14, 0.26), (-0.55, -0.45, 0.6),
                         (-100, -35, 70))}
    return _loop([
        (0.0, _pose(*toe, wide, lean=-4, yaw=0, drop=0.03, head=(-4, 0, 0),
                    fingers=0.15, pitch_l=18, pitch_r=16), 'linear'),
        (0.25, _pose(*toe, wide, lean=-4, yaw=90, roll=6, drop=0.03,
                     head=(-4, 40, 4), fingers=0.15, pitch_l=18, pitch_r=16),
         'linear'),
        (0.5, _pose(*toe, wide, lean=-4, yaw=180, drop=0.03, head=(-4, 0, 0),
                    fingers=0.15, pitch_l=18, pitch_r=16), 'linear'),
        (0.75, _pose(*toe, wide, lean=-4, yaw=270, roll=-6, drop=0.03,
                     head=(-4, -40, -4), fingers=0.15, pitch_l=18, pitch_r=16),
         'linear'),
        (1.0, _pose(*toe, wide, lean=-4, yaw=360, drop=0.03, head=(-4, 0, 0),
                    fingers=0.15, pitch_l=18, pitch_r=16), 'linear')])


# ------------------------------------------------------ 292 Lava_Step (loop)
@register('Emote_Lava_Step')
def e292(e):
    st = stance(z=-0.03, w=0.18)
    pump = {'arm_l': arm((0.26, -0.34, 0.14), (0.45, -0.6, 0.45),
                         (-60, 25, -55)),
            'arm_r': arm((-0.26, -0.34, 0.14), (-0.5, -0.6, 0.45),
                         (-60, -25, 55))}
    lift_l = ((0.17, 0.46, 0.14), (-0.154, ANKLE_H, -0.07))
    lift_r = ((0.154, ANKLE_H, 0.06), (-0.17, 0.46, -0.20))
    base = ((0.154, ANKLE_H, 0.02), (-0.154, ANKLE_H, -0.07))
    return _loop([
        (0.0, _pose(*base, pump, lean=8, drop=0.14, head=(6, 0, 0),
                    fingers=0.85), 'linear'),
        (0.25, _pose(lift_l[0], lift_l[1], pump, lean=10, yaw=8, drop=0.22,
                     head=(8, 6, 0), pitch_l=-55, fingers=0.9), 'out'),
        (0.5, _pose(*base, pump, lean=8, drop=0.14, head=(6, 0, 0),
                    fingers=0.85), 'out'),
        (0.75, _pose(lift_r[0], lift_r[1], pump, lean=10, yaw=-8, drop=0.22,
                     head=(8, -6, 0), pitch_r=-55, fingers=0.9), 'out'),
        (1.0, _pose(*base, pump, lean=8, drop=0.14, head=(6, 0, 0),
                    fingers=0.85), 'linear')])


# ------------------------------------------------------ 293 Aqua_Wave
@register('Emote_Aqua_Wave')
def e293(e):
    st = stance(z=-0.02, w=0.16)
    wave_a = {'arm_l': arm((0.30, -0.16, 0.40), (0.5, -0.5, 0.7),
                           (-105, 45, -65)),
              'arm_r': arm((-0.26, -0.30, 0.24), (-0.5, -0.6, 0.5),
                           (-75, -30, 50))}
    wave_b = {'arm_l': arm((0.26, -0.30, 0.24), (0.45, -0.6, 0.5),
                           (-75, 30, -50)),
              'arm_r': arm((-0.30, -0.16, 0.40), (-0.55, -0.5, 0.7),
                           (-105, -45, 65))}

    def at(u):
        th = u * math.pi * 2
        # sequential undulation: hips lead, spine follows, head trails
        sway = math.sin(th)
        return _pose(*st, wave_a if sway >= 0 else wave_b,
                     lean=6 + 8 * math.sin(th - 0.8),
                     yaw=14 * sway, roll=7 * math.sin(th - 1.6),
                     drop=0.08 + 0.05 * math.sin(th - 2.2),
                     hip_x=0.05 * math.sin(th - 0.4),
                     head=(4 * math.sin(th - 3.0), 8 * sway,
                           5 * math.sin(th - 1.6)),
                     fingers=0.12)
    return _once([(0.0, at(0), 'linear'),
                  (0.5, at(0.5), 'linear'),
                  (1.0, at(1.0), 'linear')])


# ------------------------------------------------------ 294 Solar_Flare
@register('Emote_Solar_Flare')
def e294(e):
    st = stance(z=-0.03, w=0.17)
    cross = {'arm_l': arm((0.10, -0.34, 0.28), (0.3, -0.65, 0.6),
                          (-95, 60, -40)),
             'arm_r': arm((-0.10, -0.34, 0.28), (-0.35, -0.65, 0.6),
                          (-95, -60, 40))}
    flare = {'arm_l': arm((0.36, 0.10, 0.28), (0.5, -0.3, 0.6),
                          (-130, 45, -85)),
             'arm_r': arm((-0.36, 0.10, 0.28), (-0.55, -0.3, 0.6),
                          (-130, -45, 85))}
    return _once([
        (0.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth'),
        (0.26, _pose(*st, cross, lean=14, drop=0.20, fwd=0.03,
                     head=(12, 0, 0), fingers=0.8), 'out'),
        (0.46, _pose(*st, cross, lean=15, drop=0.22, head=(13, 0, 0),
                     fingers=0.85), 'linear'),
        (0.64, _pose(*st, flare, lean=-14, drop=-0.08, fwd=-0.02,
                     head=(-20, 0, 0), fingers=0.05), 'out'),
        (0.82, _pose(*st, flare, lean=-12, drop=-0.07, head=(-18, 0, 0),
                     fingers=0.05), 'linear'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')])


# ------------------------------------------------------ 295 Gravity_Flip
@register('Emote_Gravity_Flip')
def e295(e):
    st = stance(z=-0.04, w=0.17)
    tuck = {'arm_l': arm((0.24, -0.30, 0.24), (0.45, -0.6, 0.55),
                         (-110, 45, -50)),
            'arm_r': arm((-0.24, -0.30, 0.24), (-0.5, -0.6, 0.55),
                         (-110, -45, 50))}
    # full-body inversion: spine leans past horizontal while hips arc up;
    # neck/head keys follow the rotation instead of counter-rotating
    inv_j = {'Spine1': (-70, 0, 0), 'Spine2': (-84, 0, 0),
             'Neck': (-56, 0, 0), 'Head': (-40, 0, 0),
             'LeftFoot': (30, 0, 0), 'RightFoot': (26, 0, 0)}
    inv = Pose(inv_j, (0.0, -REST_HIP_Y + 1.62, -0.10), {
        'leg_l': {'target': (0.14, 1.30, 0.34), 'pole': POLE['leg_l']},
        'leg_r': {'target': (-0.14, 1.30, 0.30), 'pole': POLE['leg_r']},
        'arm_l': tuck['arm_l'], 'arm_r': tuck['arm_r']})
    air = ((0.16, 0.34, 0.10), (-0.16, 0.30, -0.04))
    return _once([
        (0.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth'),
        (0.2, _pose(*st, tuck, lean=24, drop=0.40, fwd=0.04,
                    head=(18, 0, 0), fingers=0.7), 'out'),
        (0.44, _pose(air[0], air[1], tuck, lean=-30, drop=-0.34, fwd=-0.08,
                     head=(-24, 0, 0), pitch_l=40, pitch_r=36,
                     fingers=0.7), 'out'),
        (0.58, inv, 'linear'),
        (0.74, _pose(air[0], air[1], tuck, lean=20, drop=-0.20, fwd=0.02,
                     head=(16, 0, 0), pitch_l=36, pitch_r=30,
                     fingers=0.7), 'in'),
        (0.9, _pose(*st, tuck, lean=16, drop=0.30, head=(12, 0, 0),
                    fingers=0.6), 'in'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')])


# ------------------------------------------------------ 296 Energy_Barrage
@register('Emote_Energy_Barrage')
def e296(e):
    st = stance(z=-0.04, w=0.18)
    guard = {'arm_l': arm((0.14, -0.24, 0.32), (0.3, -0.55, 0.65),
                          (-95, 30, -30)),
             'arm_r': arm((-0.14, -0.24, 0.32), (-0.35, -0.55, 0.65),
                          (-95, -30, 30))}
    jab_l = {'arm_l': arm((0.07, -0.16, 0.54), (0.3, -0.45, 0.85),
                          (-95, 25, -20)),
             'arm_r': dict(guard['arm_r'])}
    jab_r = {'arm_l': dict(guard['arm_l']),
             'arm_r': arm((-0.07, -0.16, 0.54), (-0.35, -0.45, 0.85),
                          (-95, -25, 20))}
    return _once([
        (0.0, _pose(*st, guard, lean=8, yaw=10, drop=0.16, head=(5, 8, 0),
                    fingers=0.9), 'smooth'),
        (0.16, _pose(*st, jab_l, lean=8, yaw=-14, drop=0.15, fwd=0.03,
                     head=(5, -10, 0), fingers=1.0), 'out'),
        (0.32, _pose(*st, jab_r, lean=8, yaw=16, drop=0.15, fwd=0.03,
                     head=(5, 12, 0), fingers=1.0), 'out'),
        (0.48, _pose(*st, jab_l, lean=9, yaw=-16, drop=0.16, fwd=0.04,
                     head=(6, -12, 0), fingers=1.0), 'out'),
        (0.64, _pose(*st, jab_r, lean=9, yaw=18, drop=0.16, fwd=0.04,
                     head=(6, 14, 0), fingers=1.0), 'out'),
        (0.82, _pose(*st, guard, lean=6, yaw=0, drop=0.14, head=(5, 0, 0),
                     fingers=0.95), 'out'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')])


# ------------------------------------------------------ 297 Mecha_Stomp
@register('Emote_Mecha_Stomp')
def e297(e):
    st = stance(z=-0.04, w=0.19)
    piston = {'arm_l': arm((0.28, -0.30, 0.20), (0.5, -0.55, 0.55),
                           (-90, 90, -30)),
              'arm_r': arm((-0.28, -0.30, 0.20), (-0.55, -0.55, 0.55),
                           (-90, -90, 30))}
    stomp_l = ((0.19, 0.50, 0.16), (-0.17, ANKLE_H, -0.08))
    stomp_r = ((0.17, ANKLE_H, 0.07), (-0.19, 0.50, -0.22))
    base = ((0.17, ANKLE_H, 0.02), (-0.17, ANKLE_H, -0.08))
    return _once([
        (0.0, _pose(*base, piston, lean=4, drop=0.10, head=(3, 0, 0),
                    fingers=0.8), 'linear'),
        (0.2, _pose(stomp_l[0], stomp_l[1], piston, lean=6, yaw=8,
                    drop=0.24, head=(5, 6, 0), pitch_l=-60, fingers=0.85),
         'linear'),
        (0.36, _pose(*base, piston, lean=4, drop=0.10, head=(3, 0, 0),
                     fingers=0.8), 'linear'),
        (0.56, _pose(stomp_r[0], stomp_r[1], piston, lean=6, yaw=-8,
                     drop=0.24, head=(5, -6, 0), pitch_r=-60, fingers=0.85),
         'linear'),
        (0.74, _pose(*base, piston, lean=4, drop=0.10, head=(3, 0, 0),
                     fingers=0.8), 'linear'),
        (0.88, _pose(*base, piston, lean=8, drop=0.18, head=(6, 0, 0),
                     fingers=0.9), 'out'),
        (1.0, _pose(*st, RELAXED, lean=3, drop=0.05), 'smooth')])


# ------------------------------------------------------ 298 Celestial_Zen
@register('Emote_Celestial_Zen')
def e298(e):
    st = stance(z=-0.02, w=0.17)

    def at(u):
        th = u * math.pi * 2
        # slow weight shift + large arm circle, deep knee on the settle
        L = arm((0.20 + 0.14 * math.sin(th), -0.30 + 0.24 * math.cos(th),
                 0.30 + 0.10 * math.sin(th)), (0.4, -0.5, 0.6),
                (-95 + 45 * math.cos(th), 30, -40))
        R = arm((-0.20 - 0.14 * math.sin(th + math.pi),
                 -0.30 + 0.24 * math.cos(th + math.pi),
                 0.30 + 0.10 * math.sin(th + math.pi)),
                (-0.45, -0.5, 0.6), (-95 + 45 * math.cos(th + math.pi), -30, 40))
        return _pose(*st, {'arm_l': L, 'arm_r': R}, lean=4,
                     yaw=6 * math.sin(th), hip_x=0.05 * math.sin(th),
                     drop=0.14 + 0.14 * (0.5 - 0.5 * math.cos(th)),
                     head=(3, 5 * math.sin(th), 0), fingers=0.2)
    return _once([(0.0, at(0), 'smooth'),
                  (0.5, at(0.5), 'smooth'),
                  (1.0, at(1.0), 'smooth')])


# ------------------------------------------------------ 299 Champion_Rise
@register('Emote_Champion_Rise')
def e299(e):
    kneel = ((0.154, ANKLE_H, 0.10), (-0.154, 0.42, -0.26))
    down_arms = {'arm_l': arm((0.20, -0.46, 0.10), (0.4, -0.7, 0.4),
                              (-45, 20, -40)),
                 'arm_r': arm((-0.20, -0.46, 0.10), (-0.45, -0.7, 0.4),
                              (-45, -20, 40))}
    rise_arms = {'arm_l': arm((0.28, -0.16, 0.30), (0.5, -0.5, 0.6),
                              (-105, 35, -60)),
                 'arm_r': arm((-0.28, -0.16, 0.30), (-0.55, -0.5, 0.6),
                              (-105, -35, 60))}
    victor = {'arm_l': arm((0.30, 0.24, 0.20), (0.5, -0.2, 0.5),
                           (-155, 35, -65)),
              'arm_r': arm((-0.30, 0.24, 0.20), (-0.55, -0.2, 0.5),
                           (-155, -35, 65))}
    st = stance(z=-0.03, w=0.18)
    return _once([
        (0.0, _pose(kneel[0], kneel[1], down_arms, lean=24, drop=0.62,
                    fwd=0.03, head=(20, 0, 0), pitch_r=-35, fingers=0.4),
         'smooth'),
        (0.3, _pose(kneel[0], kneel[1], rise_arms, lean=12, drop=0.42,
                    head=(10, 0, 0), pitch_r=-25, fingers=0.5), 'out'),
        (0.6, _pose(*st, rise_arms, lean=-4, drop=0.10, head=(-6, 0, 0),
                    fingers=0.3), 'out'),
        (0.82, _pose(*st, victor, lean=-12, drop=0.04, fwd=-0.02,
                     head=(-16, 0, 0), fingers=0.15), 'out'),
        (1.0, _pose(*st, victor, lean=-11, drop=0.04, head=(-15, 0, 0),
                    fingers=0.15), 'smooth')])


# ------------------------------------------------------ 300 Final_Clash
@register('Emote_Final_Clash')
def e300(e):
    st = stance(z=-0.05, w=0.19)
    guard = {'arm_l': arm((0.15, -0.22, 0.32), (0.3, -0.55, 0.65),
                          (-95, 30, -30)),
             'arm_r': arm((-0.15, -0.22, 0.32), (-0.35, -0.55, 0.65),
                          (-95, -30, 30))}
    jab_l = {'arm_l': arm((0.07, -0.14, 0.56), (0.3, -0.4, 0.9),
                          (-95, 25, -20)),
             'arm_r': dict(guard['arm_r'])}
    cross_r = {'arm_l': dict(guard['arm_l']),
               'arm_r': arm((-0.05, -0.12, 0.58), (-0.35, -0.4, 0.92),
                            (-95, -25, 20))}
    toe = ((0.13, 0.145, 0.0), (-0.13, 0.145, -0.02))
    spin = {'arm_l': arm((0.34, -0.16, 0.24), (0.5, -0.5, 0.55),
                         (-95, 40, -75)),
            'arm_r': arm((-0.34, -0.16, 0.24), (-0.55, -0.5, 0.55),
                         (-95, -40, 75))}
    finish = {'arm_l': arm((0.26, -0.36, 0.26), (0.45, -0.65, 0.55),
                           (-85, 30, -55)),
              'arm_r': arm((-0.26, -0.36, 0.26), (-0.5, -0.65, 0.55),
                           (-85, -30, 55))}
    return _once([
        (0.0, _pose(*st, guard, lean=7, yaw=9, drop=0.14, head=(5, 7, 0),
                    fingers=0.95), 'smooth'),
        (0.18, _pose(*st, jab_l, lean=7, yaw=-14, drop=0.13, fwd=0.03,
                     head=(5, -10, 0), fingers=1.0), 'out'),
        (0.34, _pose(*st, cross_r, lean=8, yaw=18, drop=0.13, fwd=0.04,
                     head=(5, 13, 0), fingers=1.0), 'out'),
        (0.56, _pose(*toe, spin, lean=-4, yaw=180, roll=6, drop=0.04,
                     head=(-4, 60, 4), fingers=0.3, pitch_l=18, pitch_r=16),
         'linear'),
        (0.74, _pose(*toe, spin, lean=-4, yaw=360, drop=0.04, head=(-4, 0, 0),
                     fingers=0.3, pitch_l=18, pitch_r=16), 'linear'),
        (0.9, _pose(*st, finish, lean=12, yaw=-8, drop=0.24, fwd=0.03,
                    head=(9, -6, 0), fingers=1.0), 'out'),
        (1.0, _pose(*st, finish, lean=11, yaw=-7, drop=0.23, head=(8, -5, 0),
                    fingers=1.0), 'smooth')])
