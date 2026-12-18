"""poses_vehicle.py — vehicle enter/exit, car and bike clips (234-245).

Seated poses drop the pelvis to seat height with knees bent forward; the
bike leans with hip/roll shifts while the feet pedal small circles.
"""

from anim_core import Pose, q_from_euler_deg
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
    return Pose(j, (hip_x, -drop, fwd), ik)


def stance(z=-0.02, w=0.154, y=None):
    y = ANKLE_H if y is None else y
    return ((w, y, z), (-w, y, z - 0.001))


def seated(hip_world=0.56, feet_z=0.42, feet_y=0.10, w=0.16, hip_z=0.06):
    """Car-seat pose: pelvis low, feet forward on the floor."""
    return ((w, feet_y, feet_z), (-w, feet_y, feet_z - 0.03)), hip_world, hip_z


def bike_seated(hip_world=0.64, foot_l=(0.20, 0.30, 0.18),
                foot_r=(-0.20, 0.30, -0.10)):
    return (foot_l, foot_r), hip_world, 0.10


WHEEL = {
    'l10': (0.24, -0.14, 0.40), 'r10': (-0.24, -0.14, 0.40),
    'l9': (0.30, -0.06, 0.38), 'r9': (-0.30, -0.06, 0.38),
    'l8': (0.24, 0.02, 0.36), 'r8': (-0.24, 0.02, 0.36),
}


@register('Car_Enter')
def v234(e):
    st = stance(z=0.0)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    handle = {'arm_l': idle['arm_l'],
              'arm_r': arm((-0.30, -0.20, 0.34), (-0.6, -0.5, 0.6),
                           (-70, -55, 55))}
    duck = {'arm_l': arm((0.20, -0.30, 0.26), (0.35, -0.6, 0.55),
                         (-80, 15, -40)),
            'arm_r': arm((-0.26, -0.24, 0.30), (-0.55, -0.5, 0.6),
                         (-75, -45, 50))}
    (f_l, f_r), hipw, hipz = seated()
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth'),
        (0.3, _pose(*st, handle, lean=8, yaw=-14, drop=0.06,
                    head=(6, -12, 0), fingers=0.5), 'out'),
        (0.62, _pose(f_l, f_r, duck, lean=22, yaw=-10, drop=REST_HIP_Y - hipw,
                     fwd=hipz, head=(16, -8, 0), pitch_l=-14, pitch_r=-8), 'in'),
        (1.0, _pose(f_l, f_r, {'arm_l': arm(
            (0.22, -0.34, 0.30), (0.4, -0.6, 0.55), (-80, 15, -35)),
            'arm_r': arm((-0.22, -0.34, 0.30), (-0.45, -0.6, 0.55),
                         (-80, -15, 35))},
            lean=8, drop=REST_HIP_Y - hipw, fwd=hipz, head=(6, 0, 0)),
         'smooth')], loop=False))


@register('Car_Exit')
def v235(e):
    (f_l, f_r), hipw, hipz = seated()
    inside = _pose(f_l, f_r, {
        'arm_l': arm((0.22, -0.34, 0.30), (0.4, -0.6, 0.55), (-80, 15, -35)),
        'arm_r': arm((-0.22, -0.34, 0.30), (-0.45, -0.6, 0.55),
                     (-80, -15, 35))},
        lean=8, drop=REST_HIP_Y - hipw, fwd=hipz, head=(6, 0, 0))
    swing = _pose((0.154, 0.46, 0.30), (-0.154, ANKLE_H, -0.16), {
        'arm_l': arm((0.24, -0.30, 0.10), (0.4, -0.6, 0.4), (-50, 15, -45)),
        'arm_r': arm((-0.28, -0.24, 0.24), (-0.55, -0.5, 0.55),
                     (-70, -45, 50))},
        lean=26, drop=0.42, fwd=0.10, head=(20, -8, 0), pitch_l=-20)
    st = stance(z=-0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    return seq_evaluator(Seq([
        (0.0, inside, 'smooth'),
        (0.4, swing, 'out'),
        (0.74, _pose(*st, idle, lean=10, drop=0.16, head=(8, 0, 0)), 'in'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Car_Driver_Idle')
def v236(e):
    (f_l, f_r), hipw, hipz = seated()

    def at(u):
        b = math.sin(u * math.pi * 2)
        arms = {'arm_l': arm((WHEEL['l10'][0], WHEEL['l10'][1] - 0.01 * b,
                              WHEEL['l10'][2]), (0.4, -0.5, 0.6),
                             (-85, 20, -35)),
                'arm_r': arm((WHEEL['r10'][0], WHEEL['r10'][1] + 0.01 * b,
                              WHEEL['r10'][2]), (-0.45, -0.5, 0.6),
                             (-85, -20, 35))}
        return _pose(f_l, f_r, arms, lean=6 + 1.5 * b,
                     drop=REST_HIP_Y - hipw, fwd=hipz,
                     head=(4, 0, 0), pitch_l=-8, pitch_r=-6)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


def _steer(sign):
    (f_l, f_r), hipw, hipz = seated()

    def at(u):
        p = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        # hands rotate on the wheel: left up/right down for left turn
        ll = (WHEEL['l10'][0] - 0.03 * p * sign, WHEEL['l10'][1] + 0.10 * p * sign,
              WHEEL['l10'][2] - 0.02 * p)
        rr = (WHEEL['r10'][0] + 0.03 * p * sign, WHEEL['r10'][1] + 0.10 * p * sign,
              WHEEL['r10'][2] - 0.02 * p)
        arms = {'arm_l': arm(ll, (0.4, -0.5, 0.6), (-85 + 30 * p * sign, 20, -35)),
                'arm_r': arm(rr, (-0.45, -0.5, 0.6),
                             (-85 - 30 * p * sign, -20, 35))}
        return _pose(f_l, f_r, arms, lean=6, yaw=-6 * sign * p,
                     roll=4 * sign * p, drop=REST_HIP_Y - hipw, fwd=hipz,
                     head=(4, -5 * sign * p, 0), pitch_l=-8, pitch_r=-6)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Car_Steer_Left')
def v237(e):
    return _steer(1)


@register('Car_Steer_Right')
def v238(e):
    return _steer(-1)


@register('Car_Passenger_Idle')
def v239(e):
    (f_l, f_r), hipw, hipz = seated()

    def at(u):
        b = math.sin(u * math.pi * 2)
        arms = {'arm_l': arm((0.18, -0.40, 0.22), (0.4, -0.6, 0.5),
                             (-60, 15, -30)),
                'arm_r': arm((-0.18, -0.40, 0.22), (-0.45, -0.6, 0.5),
                             (-60, -15, 30))}
        return _pose(f_l, f_r, arms, lean=5 + 1.5 * b, yaw=2 * b,
                     drop=REST_HIP_Y - hipw, fwd=hipz, head=(4, 3 * b, 0),
                     pitch_l=-8, pitch_r=-6)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Bike_Mount')
def v240(e):
    st = stance(z=0.02)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    bars = {'arm_l': arm((0.22, -0.30, 0.38), (0.4, -0.6, 0.65), (-85, 15, -35)),
            'arm_r': arm((-0.22, -0.30, 0.38), (-0.45, -0.6, 0.65),
                         (-85, -15, 35))}
    (foot_l, foot_r), hipw, _ = bike_seated()
    swing = ((0.24, 0.55, -0.05), (-0.20, 0.30, -0.10))
    return seq_evaluator(Seq([
        (0.0, _pose(*st, idle, lean=4, drop=0.05), 'smooth'),
        (0.34, _pose(*st, bars, lean=16, yaw=-8, drop=0.20, fwd=0.06,
                     head=(12, -6, 0), pitch_l=-30), 'out'),
        (0.62, _pose(swing[0], swing[1], bars, lean=24, yaw=-4,
                     drop=REST_HIP_Y - hipw + 0.10, fwd=0.10, head=(16, -4, 0),
                     pitch_l=-55, pitch_r=-30), 'out'),
        (1.0, _pose(foot_l, foot_r, bars, lean=16,
                    drop=REST_HIP_Y - hipw, fwd=0.10, head=(12, 0, 0),
                    pitch_l=-16, pitch_r=-8), 'smooth')], loop=False))


@register('Bike_Dismount')
def v241(e):
    (foot_l, foot_r), hipw, _ = bike_seated()
    bars = {'arm_l': arm((0.22, -0.30, 0.38), (0.4, -0.6, 0.65), (-85, 15, -35)),
            'arm_r': arm((-0.22, -0.30, 0.38), (-0.45, -0.6, 0.65),
                         (-85, -15, 35))}
    st = stance(z=-0.04)
    idle = {'arm_l': arm((0.19, -0.44, 0.02), (-0.5, -0.6, -0.4), (-8, 0, -14)),
            'arm_r': arm((-0.19, -0.44, 0.02), (-0.55, -0.6, -0.4), (-8, 0, 14))}
    swing = ((0.26, 0.50, -0.02), (-0.20, ANKLE_H, -0.14))
    return seq_evaluator(Seq([
        (0.0, _pose(foot_l, foot_r, bars, lean=16,
                    drop=REST_HIP_Y - hipw, fwd=0.10, head=(12, 0, 0)),
         'smooth'),
        (0.4, _pose(swing[0], swing[1], bars, lean=22, yaw=6, drop=0.24,
                    fwd=0.06, head=(16, 4, 0), pitch_l=-50), 'out'),
        (0.74, _pose(*st, idle, lean=8, drop=0.12, head=(6, 0, 0)), 'in'),
        (1.0, _pose(*st, idle, lean=2, drop=0.03), 'smooth')], loop=False))


@register('Bike_Ride')
def v242(e):
    (foot_l, foot_r), hipw, hipz = bike_seated()

    def at(u):
        # pedal circles: feet orbit small loops at the crank
        th = u * math.pi * 2
        fl = (0.20, 0.30 + 0.09 * math.sin(th), 0.10 + 0.14 * math.cos(th))
        fr = (-0.20, 0.30 - 0.09 * math.sin(th), 0.02 - 0.14 * math.cos(th))
        arms = {'arm_l': arm((0.22, -0.30, 0.38), (0.4, -0.6, 0.65),
                             (-85, 15, -35)),
                'arm_r': arm((-0.22, -0.30, 0.38), (-0.45, -0.6, 0.65),
                             (-85, -15, 35))}
        return _pose(fl, fr, arms, lean=24, drop=REST_HIP_Y - hipw, fwd=hipz,
                     head=(14, 0, 0), pitch_l=-14, pitch_r=-10)
    return seq_evaluator(Seq([(0.0, at(0), 'linear'),
                              (0.5, at(0.5), 'linear'),
                              (1.0, at(1.0), 'linear')]))


def _bike_lean(sign):
    (foot_l, foot_r), hipw, hipz = bike_seated()

    def at(u):
        p = 0.5 - 0.5 * math.cos(u * math.pi * 2)
        th = u * math.pi * 2
        fl = (0.20, 0.30 + 0.09 * math.sin(th), 0.10 + 0.14 * math.cos(th))
        fr = (-0.20, 0.30 - 0.09 * math.sin(th), 0.02 - 0.14 * math.cos(th))
        arms = {'arm_l': arm((0.22, -0.30, 0.38), (0.4, -0.6, 0.65),
                             (-85, 15, -35)),
                'arm_r': arm((-0.22, -0.30, 0.38), (-0.45, -0.6, 0.65),
                             (-85, -15, 35))}
        return _pose(fl, fr, arms, lean=24, roll=16 * sign * p,
                     yaw=6 * sign * p, hip_x=0.06 * sign * p,
                     drop=REST_HIP_Y - hipw, fwd=hipz,
                     head=(14, 5 * sign * p, 8 * sign * p),
                     pitch_l=-14, pitch_r=-10)
    return seq_evaluator(Seq([(0.0, at(0), 'smooth'),
                              (0.5, at(0.5), 'smooth'),
                              (1.0, at(1.0), 'smooth')]))


@register('Bike_Lean_Left')
def v243(e):
    return _bike_lean(1)


@register('Bike_Lean_Right')
def v244(e):
    return _bike_lean(-1)


@register('Vehicle_Passenger_Aim')
def v245(e):
    (f_l, f_r), hipw, hipz = seated()
    aim = {'arm_l': arm((0.14, -0.20, 0.44), (0.3, -0.5, 0.7),
                        (-95, 20, -25)),
           'arm_r': arm((-0.10, -0.24, 0.40), (-0.35, -0.5, 0.65),
                        (-95, -25, 25))}
    low = {'arm_l': arm((0.20, -0.36, 0.26), (0.4, -0.6, 0.5), (-70, 15, -35)),
           'arm_r': arm((-0.20, -0.36, 0.26), (-0.45, -0.6, 0.5),
                        (-70, -15, 35))}
    return seq_evaluator(Seq([
        (0.0, _pose(f_l, f_r, low, lean=6, yaw=-16, drop=REST_HIP_Y - hipw,
                    fwd=hipz, head=(4, -14, 0), pitch_l=-8, pitch_r=-6), 'smooth'),
        (0.5, _pose(f_l, f_r, aim, lean=10, yaw=-24, drop=REST_HIP_Y - hipw,
                    fwd=hipz, head=(8, -20, 0), pitch_l=-8, pitch_r=-6), 'out'),
        (1.0, _pose(f_l, f_r, aim, lean=10, yaw=-24, drop=REST_HIP_Y - hipw,
                    fwd=hipz, head=(8, -20, 0), pitch_l=-8, pitch_r=-6),
         'smooth')], loop=False))
