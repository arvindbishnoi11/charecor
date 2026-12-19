"""poses_flow.py — swimming (224-233) and aerial: skydive/parachute (246-255).

Swimming floats the pelvis at buoyancy height with a pitched body and
cyclic crawl strokes (legs flutter behind, never near the deck). Aerial
clips arch, bank, deploy and land; feet stay off the ground except for
the landing/exit frames.
"""

from anim_core import Pose, q_from_euler_deg, smoothstep
from poses_base import REST_HIP_Y, ANKLE_H, POLE, Seq, seq_evaluator, finger_grip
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
    hips = [hip_x, -drop, fwd]
    return Pose(j, tuple(hips), ik)


def stance(z=-0.02, w=0.154, y=None):
    y = ANKLE_H if y is None else y
    return ((w, y, z), (-w, y, z - 0.001))


# ============================================================ swimming 224-233
def _float_pose(pitch, hip_world_y, hip_z=0.0):
    """Horizontal-ish float: body pitched, pelvis buoyant, legs trailing."""
    return (hip_world_y, hip_z, pitch)


def _swim_base(pitch=52, hip_y=0.62, hip_z=0.05, yaw=0.0, roll=0.0):
    feet = ((0.13, hip_y - 0.16, hip_z - 0.55),
            (-0.13, hip_y - 0.18, hip_z - 0.57))
    return feet, pitch, hip_y, hip_z, yaw, roll


@register('Water_Enter')
def f224(e):
    st = stance(z=0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    step = {'arm_l': arm((0.20, -0.34, 0.24), (0.35, -0.7, 0.5), (-60, 15, -30)),
            'arm_r': arm((-0.16, -0.40, 0.16), (-0.5, -0.7, 0.4), (-45, -15, 35))}
    wade = {'arm_l': arm((0.24, -0.30, 0.34), (0.4, -0.7, 0.55), (-70, 20, -35)),
            'arm_r': arm((-0.20, -0.36, 0.30), (-0.5, -0.7, 0.55), (-70, -20, 40))}
    step_f = ((0.154, 0.30, 0.16), (-0.154, ANKLE_H, -0.06))
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.34, _pose(step_f[0], step_f[1], step, lean=10, drop=0.16,
                    fwd=0.04, head=(8, 0, 0), pitch_l=-30), 'out'),
        (0.62, _pose(*st, wade, lean=16, drop=0.44, fwd=0.05,
                     head=(10, -4, 0), fingers=None), 'out'),
        (1.0, _pose(*st, wade, lean=18, drop=0.50, fwd=0.05,
                    head=(11, -4, 0)), 'smooth')], loop=False))


@register('Water_Exit')
def f225(e):
    st = stance(z=0.02)
    wade = {'arm_l': arm((0.24, -0.30, 0.34), (0.4, -0.7, 0.55), (-70, 20, -35)),
            'arm_r': arm((-0.20, -0.36, 0.30), (-0.5, -0.7, 0.55), (-70, -20, 40))}
    climb = {'arm_l': arm((0.22, -0.36, 0.20), (0.35, -0.7, 0.45), (-50, 15, -30)),
             'arm_r': arm((-0.16, -0.42, 0.14), (-0.5, -0.7, 0.4), (-40, -15, 35))}
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, wade, lean=18, drop=0.50, fwd=0.05, head=(11, -4, 0)),
         'smooth'),
        (0.4, _pose(*st, climb, lean=10, drop=0.24, head=(8, 0, 0)), 'out'),
        (0.72, _pose(stance(z=-0.06)[0], stance(z=-0.06)[1], climb, lean=5,
                     drop=0.10, head=(5, 0, 0), pitch_l=-20), 'out'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


def _crawl_swim(phase=0.0, roll_amp=16.0, pitch=54.0, hip_y=0.62,
                hip_z=0.05, scissor=0.0, backstroke=False):
    """One instant of a crawl stroke: arms orbit, body rolls, legs flutter."""
    def at(u):
        u = (u + phase) % 1.0
        # arm orbits: reach (front-high) -> pull (back-low) -> recover
        def stroke(p, side):
            # p 0..0.5 = pull (hand travels front->back under water)
            # p 0.5..1 = recover (hand swings back->front over water)
            s = 1 if side == 'l' else -1
            if p < 0.5:
                q = p / 0.5
                y = -0.10 - 0.34 * q + 0.18 * q * q
                z = 0.48 - 0.78 * q
                pitch_h = -100 + 70 * q
            else:
                q = (p - 0.5) / 0.5
                y = -0.26 + 0.42 * q - 0.10 * q * q
                z = -0.30 + 0.80 * q
                pitch_h = -30 - 75 * q
            if backstroke:
                # arm swings over the front instead: swap high/low emphasis
                y = -0.34 + 0.46 * (0.5 - 0.5 * math.cos(p * 2 * math.pi))
                z = 0.30 * math.cos(p * 2 * math.pi) + 0.10
                pitch_h = -60 + 40 * math.sin(p * 2 * math.pi)
            return (s * (0.26 - 0.04 * q if p < 0.5 else 0.24), y, z), pitch_h
        lp, lp_h = stroke(u, 'l')
        rp, rp_h = stroke((u + 0.5) % 1.0, 'r')
        arm_l = arm(lp, (0.45, -0.6, 0.5), (lp_h, 15, -30))
        arm_r = arm(rp, (-0.5, -0.6, 0.5), (rp_h, -15, 30))
        # flutter kick: legs alternate small vertical beats behind
        k = math.sin(u * math.pi * 4)
        feet = ((0.13, hip_y - 0.16 + 0.07 * k, hip_z - 0.55),
                (-0.13, hip_y - 0.18 - 0.07 * k, hip_z - 0.57))
        if scissor:
            feet = ((0.13 + 0.10 * scissor * k, hip_y - 0.16, hip_z - 0.55),
                    (-0.13 - 0.10 * scissor * k, hip_y - 0.18, hip_z - 0.57))
        roll = roll_amp * math.sin(u * math.pi * 2 + phase * 2 * math.pi)
        yaw = 6 * math.sin(u * math.pi * 2 + phase * 2 * math.pi)
        return _pose(feet[0], feet[1], {'arm_l': arm_l, 'arm_r': arm_r},
                     lean=pitch, drop=REST_HIP_Y - hip_y, fwd=hip_z,
                     roll=roll, yaw=yaw, head=(-pitch * 0.35, yaw * 0.5, roll * 0.4))
    return at


@register('Swim_Idle')
def f226(e):
    at = _crawl_swim(phase=0.0, roll_amp=10, pitch=48, hip_y=0.60)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Swim_Forward')
def f227(e):
    at = _crawl_swim(phase=0.0, roll_amp=18, pitch=56, hip_y=0.62, hip_z=0.08)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Swim_Backward')
def f228(e):
    at = _crawl_swim(phase=0.25, roll_amp=8, pitch=34, hip_y=0.66,
                     hip_z=-0.04, backstroke=True)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Swim_Left')
def f229(e):
    at = _crawl_swim(phase=0.0, roll_amp=34, pitch=50, hip_y=0.60, scissor=1)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Swim_Right')
def f230(e):
    at = _crawl_swim(phase=0.5, roll_amp=-34, pitch=50, hip_y=0.60, scissor=1)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Swim_Fast')
def f231(e):
    at = _crawl_swim(phase=0.0, roll_amp=24, pitch=62, hip_y=0.64, hip_z=0.12)
    # double-time: sample four phases so the loop reads faster
    return seq_evaluator(Seq([(0.0, at(0), 'linear'),
                              (0.25, at(0.25), 'linear'),
                              (0.5, at(0.5), 'linear'),
                              (0.75, at(0.75), 'linear'),
                              (1.0, at(1.0), 'linear')]))


@register('Swim_Dive')
def f232(e):
    st = stance(z=0.06)
    tuck = {'arm_l': arm((0.14, -0.30, 0.40), (0.3, -0.7, 0.6), (-95, 15, -30)),
            'arm_r': arm((-0.14, -0.30, 0.40), (-0.35, -0.7, 0.6),
                         (-95, -15, 30))}
    stream = {'arm_l': arm((0.10, 0.10, 0.52), (0.3, -0.3, 0.7),
                           (-165, 10, -15)),
              'arm_r': arm((-0.10, 0.10, 0.52), (-0.35, -0.3, 0.7),
                           (-165, -10, 15))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, tuck, lean=30, drop=0.34, fwd=0.06, head=(24, 0, 0)),
         'smooth'),
        (0.4, _pose((0.13, 0.80, -0.10), (-0.13, 0.78, -0.14), stream,
                    lean=64, drop=0.30, fwd=0.30, head=(40, 0, 0),
                    pitch_l=20, pitch_r=16), 'out'),
        (1.0, _pose((0.13, 0.88, -0.22), (-0.13, 0.86, -0.26), stream,
                    lean=78, drop=0.16, fwd=0.44, head=(50, 0, 0),
                    pitch_l=26, pitch_r=22), 'smooth')],
        loop=False))


@register('Swim_Surface')
def f233(e):
    """Rise from the dive to a surface tread."""
    stream = {'arm_l': arm((0.10, 0.10, 0.52), (0.3, -0.3, 0.7),
                           (-165, 10, -15)),
              'arm_r': arm((-0.10, 0.10, 0.52), (-0.35, -0.3, 0.7),
                           (-165, -10, 15))}
    tread_l = {'arm_l': arm((0.28, -0.18, 0.30), (0.45, -0.5, 0.6),
                            (-85, 25, -40)),
               'arm_r': arm((-0.24, -0.26, 0.34), (-0.5, -0.55, 0.6),
                            (-85, -25, 40))}
    at = _crawl_swim(phase=0.0, roll_amp=8, pitch=22, hip_y=0.72, hip_z=0.0)
    return seq_evaluator(Seq([
        (0.0, _pose((0.13, 0.88, -0.22), (-0.13, 0.86, -0.26), stream,
                    lean=78, drop=0.16, fwd=0.44, head=(50, 0, 0)), 'smooth'),
        (0.55, _pose((0.14, 0.50, 0.04), (-0.14, 0.48, 0.01), tread_l,
                     lean=30, drop=0.30, fwd=0.10, head=(22, 0, 0)), 'out'),
        (1.0, at(0.0), 'smooth')], loop=False))


# ================================================= skydive / parachute 246-255
@register('Plane_Jump')
def a246(e):
    st = stance(z=0.04)
    brace = {'arm_l': arm((0.22, -0.34, -0.14), (0.35, -0.55, -0.6), (-45, 0, -55)),
             'arm_r': arm((-0.22, -0.34, -0.14), (-0.4, -0.55, -0.6),
                          (-45, 0, 55))}
    leap = {'arm_l': arm((0.26, 0.02, 0.30), (0.4, -0.35, 0.6), (-140, 15, -40)),
            'arm_r': arm((-0.26, 0.02, 0.30), (-0.45, -0.35, 0.6),
                         (-140, -15, 40))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, brace, lean=8, drop=0.14, fwd=-0.03, head=(6, 0, 0)),
         'smooth'),
        (0.34, _pose(*st, brace, lean=16, drop=0.24, fwd=0.03,
                     head=(12, 0, 0)), 'out'),
        (0.6, _pose((0.154, 0.52, -0.16), (-0.154, 0.48, -0.20), leap,
                    lean=-16, drop=-0.10, fwd=0.16, head=(-10, 0, 0),
                    pitch_l=36, pitch_r=30), 'out'),
        (1.0, _pose((0.154, 0.66, -0.28), (-0.154, 0.62, -0.32), leap,
                    lean=-24, drop=-0.24, fwd=0.24, head=(-16, 0, 0),
                    pitch_l=44, pitch_r=40), 'smooth')],
        loop=False))


def _arch(pitch=76, hip_y=1.02, bank=0.0, hip_z=0.0, arms='out'):
    """Belly-fall arch: horizontal body, arms swept, legs trailing up."""
    if arms == 'out':
        arm_l = arm((0.34, -0.10, 0.24), (0.5, -0.3, 0.6), (-95, 20, -55))
        arm_r = arm((-0.34, -0.10, 0.24), (-0.55, -0.3, 0.6), (-95, -20, 55))
    elif arms == 'swept':
        arm_l = arm((0.30, -0.24, -0.16), (0.5, -0.4, -0.6), (-30, 0, -60))
        arm_r = arm((-0.30, -0.24, -0.16), (-0.55, -0.4, -0.6), (-30, 0, 60))
    else:  # toggles: hands at shoulders
        arm_l = arm((0.20, -0.04, 0.26), (0.4, -0.4, 0.55), (-120, 15, -35))
        arm_r = arm((-0.20, -0.04, 0.26), (-0.45, -0.4, 0.55), (-120, -15, 35))
    feet = ((0.14, hip_y + 0.16 + bank * 0.1, hip_z - 0.55),
            (-0.14, hip_y + 0.14 - bank * 0.1, hip_z - 0.58))
    return _pose(feet[0], feet[1], {'arm_l': arm_l, 'arm_r': arm_r},
                 lean=pitch, drop=REST_HIP_Y - hip_y, fwd=hip_z,
                 roll=bank * 34, yaw=bank * 16,
                 head=(-pitch * 0.4, bank * 10, bank * 20),
                 pitch_l=30, pitch_r=26)


@register('Skydive_Start')
def a247(e):
    st = stance(z=0.04)
    brace = {'arm_l': arm((0.24, -0.24, 0.10), (0.4, -0.5, 0.55), (-75, 10, -50)),
             'arm_r': arm((-0.24, -0.24, 0.10), (-0.45, -0.5, 0.55),
                          (-75, -10, 50))}
    return seq_evaluator(Seq([
        (0.0, _pose(*st, brace, lean=-24, drop=-0.24, fwd=0.24,
                    head=(-16, 0, 0)), 'smooth'),
        (0.5, _arch(56, 0.96, 0.0, 0.10, 'out'), 'out'),
        (1.0, _arch(74, 1.00, 0.0, 0.14, 'out'), 'smooth')], loop=False))


@register('Skydive_Idle')
def a248(e):
    def at(u):
        b = math.sin(u * math.pi * 2)
        return _arch(76 + 3 * b, 1.02 + 0.02 * b, 0.04 * b, 0.14, 'out')
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Skydive_Forward')
def a249(e):
    def at(u):
        b = math.sin(u * math.pi * 2)
        return _arch(84 + 3 * b, 1.04, 0.03 * b, 0.24, 'swept')
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Skydive_Left')
def a250(e):
    def at(u):
        b = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        return _arch(76, 1.02 + 0.03 * b, -0.55 - 0.45 * b, 0.14, 'out')
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Skydive_Right')
def a251(e):
    def at(u):
        b = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        return _arch(76, 1.02 + 0.03 * b, 0.55 + 0.45 * b, 0.14, 'out')
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Parachute_Open')
def a252(e):
    # canopy jolt: body snaps upright, arms yank up, legs dangle
    arch = _arch(70, 1.02, 0.0, 0.14, 'out')
    dangle = ((0.14, 0.44, -0.06), (-0.14, 0.42, -0.10))
    jolt = _pose(dangle[0], dangle[1], {
        'arm_l': arm((0.22, 0.30, 0.10), (0.4, -0.15, 0.4), (-160, 20, -30)),
        'arm_r': arm((-0.22, 0.30, 0.10), (-0.45, -0.15, 0.4),
                     (-160, -20, 30))},
        lean=-14, drop=0.06, fwd=-0.04, head=(-14, 0, 0),
        pitch_l=14, pitch_r=10)
    hang = _pose(dangle[0], dangle[1], {
        'arm_l': arm((0.21, 0.20, 0.14), (0.4, -0.2, 0.45), (-150, 18, -30)),
        'arm_r': arm((-0.21, 0.20, 0.14), (-0.45, -0.2, 0.45),
                     (-150, -18, 30))},
        lean=-6, drop=0.10, fwd=-0.02, head=(-6, 0, 0),
        pitch_l=10, pitch_r=8)
    return seq_evaluator(Seq([
        (0.0, arch, 'linear'),
        (0.22, jolt, 'out'),
        (0.46, hang, 'in'),
        (1.0, hang, 'smooth')], loop=False))


@register('Parachute_Glide')
def a253(e):
    def at(u):
        b = math.sin(u * math.pi * 2)
        hang = _pose((0.14, 0.44 + 0.02 * b, -0.06),
                     (-0.14, 0.42 - 0.02 * b, -0.10), {
            'arm_l': arm((0.21 + 0.02 * b, 0.20, 0.14), (0.4, -0.2, 0.45),
                         (-150, 18, -30)),
            'arm_r': arm((-0.21 - 0.02 * b, 0.20, 0.14), (-0.45, -0.2, 0.45),
                         (-150, -18, 30))},
            lean=-6 + 2 * b, drop=0.10, fwd=-0.02, head=(-6, 4 * b, 3 * b),
            pitch_l=10, pitch_r=8)
        return hang
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Parachute_Steer')
def a254(e):
    def at(u):
        p = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        # pull right toggle: right hand drops, body swings left
        arm_l = arm((0.21, 0.20 + 0.10 * p, 0.14), (0.4, -0.2, 0.45),
                    (-150, 18, -30))
        arm_r = arm((-0.21, 0.20 - 0.30 * p, 0.14), (-0.45, -0.3, 0.45),
                    (-150 + 40 * p, -18, 30))
        return _pose((0.14, 0.44, -0.06), (-0.14, 0.42, -0.10),
                     {'arm_l': arm_l, 'arm_r': arm_r},
                     lean=-6, roll=-14 * p, yaw=-10 * p, drop=0.10,
                     fwd=-0.02, head=(-6, -8 * p, -10 * p),
                     pitch_l=10, pitch_r=8)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Parachute_Land')
def a255(e):
    hang = _pose((0.14, 0.44, -0.06), (-0.14, 0.42, -0.10), {
        'arm_l': arm((0.21, 0.20, 0.14), (0.4, -0.2, 0.45), (-150, 18, -30)),
        'arm_r': arm((-0.21, 0.20, 0.14), (-0.45, -0.2, 0.45),
                     (-150, -18, 30))},
        lean=-6, drop=0.10, fwd=-0.02, head=(-6, 0, 0), pitch_l=10, pitch_r=8)
    reach = _pose(*stance(z=0.0), {
        'arm_l': arm((0.26, -0.36, 0.30), (0.4, -0.7, 0.55), (-85, 20, -40)),
        'arm_r': arm((-0.26, -0.36, 0.30), (-0.45, -0.7, 0.55),
                     (-85, -20, 40))},
        lean=18, drop=0.24, fwd=0.06, head=(14, 0, 0))
    absorb = _pose(*stance(z=0.0), {
        'arm_l': arm((0.30, -0.34, 0.10), (0.45, -0.6, 0.4), (-55, 20, -50)),
        'arm_r': arm((-0.30, -0.34, 0.10), (-0.5, -0.6, 0.4),
                     (-55, -20, 50))},
        lean=26, drop=0.46, fwd=0.05, head=(20, 0, 0), pitch_l=-6, pitch_r=-6)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    return seq_evaluator(Seq([
        (0.0, hang, 'linear'),
        (0.3, reach, 'out'),
        (0.56, absorb, 'out'),
        (0.78, _pose(*stance(), idle, lean=8, drop=0.12, head=(6, 0, 0)), 'in'),
        (1.0, _pose(*stance(), idle, lean=2, drop=0.03), 'smooth')],
        loop=False))
