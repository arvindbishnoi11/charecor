"""poses_actions.py — transitions, jumping/falling/landing, crouch, prone.

Registered into the shared registry; imported by poses_builders.
"""
import math
from anim_core import (Pose, q_from_euler_deg, v_lerp, smoothstep, ease, Rig,
                       SkeletonState)
from poses_base import (Seq, seq_evaluator, idle_pose, crouch_pose, prone_pose,
                        jump_pose, weapon_hold_ik, relaxed_arms_ik, finger_grip,
                        hand_open, look_pose, combine, POLE, REST_HIP_Y,
                        ANKLE_H, HIP_HALF_W, GRIP)
from poses_locomotion import locomotion_cycle, crawl_cycle
from registry import register

# ============================================================ run/sprint transitions
# planted foot exactly at ANKLE_H (validator ground contact); x locked to
# rest stance width so near-ground travel stays on one straight line
RUN_CONTACT_L = {'l': (0.154, ANKLE_H, 0.34), 'r': (-0.154, ANKLE_H + 0.14, -0.30)}
SPRINT_CONTACT_L = {'l': (0.154, ANKLE_H, 0.44), 'r': (-0.154, ANKLE_H + 0.18, -0.42)}


def _drive_pose(feet_l, feet_r, lean=10, arms='run', hips_drop=0.0, hips_fwd=0.0,
                spine_yaw=0.0, foot_pitch_l=10, foot_pitch_r=-8, weapon=None):
    j = {'Spine1': (lean * 0.5, -spine_yaw * 0.4, 0),
         'Spine2': (lean * 0.6, -spine_yaw * 0.5, 0),
         'Neck': (-lean * 0.55, 0, 0), 'Head': (-lean * 0.3, 0, 0),
         'LeftShoulder': (0, 0, 3), 'RightShoulder': (0, 0, -3),
         'LeftFoot': (foot_pitch_l, 0, 0), 'RightFoot': (foot_pitch_r, 0, 0)}
    if arms == 'run':
        ik = {'leg_l': {'target': feet_l, 'pole': POLE['leg_l']},
              'leg_r': {'target': feet_r, 'pole': POLE['leg_r']},
              'arm_l': {'target': (0.22, -0.30, 0.30), 'pole': (-0.4, -0.8, 0.5),
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-55, 0, -20)},
              'arm_r': {'target': (-0.22, -0.34, -0.14), 'pole': (-0.6, -0.7, -0.4),
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-30, 0, 25)}}
    elif arms == 'brake':
        ik = {'leg_l': {'target': feet_l, 'pole': POLE['leg_l']},
              'leg_r': {'target': feet_r, 'pole': POLE['leg_r']},
              'arm_l': {'target': (0.30, -0.36, -0.16), 'pole': (-0.3, -0.7, -0.5),
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-40, 0, -35)},
              'arm_r': {'target': (-0.30, -0.40, -0.12), 'pole': (-0.5, -0.7, -0.5),
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-40, 0, 35)}}
    else:  # hold weapon
        ik = {'leg_l': {'target': feet_l, 'pole': POLE['leg_l']},
              'leg_r': {'target': feet_r, 'pole': POLE['leg_r']}}
        ik.update(weapon_hold_ik(weapon or 'Rifle', ads=0.2))
        j.update(finger_grip(1.0))
    hips = [0.0, -hips_drop, hips_fwd]
    # auto-lower the pelvis until every PLANTED foot (at ANKLE_H) is inside
    # leg reach in full 3D (stance width dx included) — otherwise IK clamps
    # and drags the ankle off its straight stance line
    hip_z = hips[2] + 0.03
    for (fx, fy, fz) in (feet_l, feet_r):
        if fy <= ANKLE_H + 1e-3:
            dx, dz = fx, fz - hip_z
            r2 = 0.88 * 0.88 - dx * dx - dz * dz
            if r2 > 0.02:
                hips[1] = min(hips[1], 0.115 - 1.0478 + math.sqrt(r2))
    return Pose(j, tuple(hips), ik)


@register('Sprint_Start')
def b037(e):
    idle = idle_pose('alert', weapon=None, t=0)
    # idle_pose carries no leg IK (feet sit at rest x=0.095); give the
    # opening frame the same planted targets as the anticipation so the
    # whole stance phase stays on one straight line
    idle.ik['leg_l'] = {'target': (0.154, ANKLE_H, -0.033), 'pole': POLE['leg_l']}
    idle.ik['leg_r'] = {'target': (-0.154, ANKLE_H, -0.034), 'pole': POLE['leg_r']}
    anticip = _drive_pose((0.154, ANKLE_H, -0.033), (-0.154, ANKLE_H, -0.034),
                          lean=16, arms='run', hips_drop=0.14, hips_fwd=0.06)
    first = _drive_pose((0.154, ANKLE_H, 0.30), (-0.154, ANKLE_H + 0.16, -0.24),
                        lean=18, arms='run', hips_drop=0.05, hips_fwd=0.08,
                        foot_pitch_l=-8, foot_pitch_r=34)
    drive = _drive_pose(SPRINT_CONTACT_L['l'], SPRINT_CONTACT_L['r'],
                        lean=20, arms='run', hips_fwd=0.10)
    return seq_evaluator(Seq([
        (0.0, idle, 'smooth'), (0.30, anticip, 'out'),
        (0.62, first, 'in_out'), (1.0, drive, 'out')], loop=False))


@register('Sprint_Stop')
def b038(e):
    drive = _drive_pose(SPRINT_CONTACT_L['l'], SPRINT_CONTACT_L['r'],
                        lean=18, arms='run', hips_fwd=0.08)
    decel = _drive_pose((0.154, ANKLE_H, 0.26), (-0.154, ANKLE_H, -0.20),
                        lean=8, arms='brake', hips_drop=0.10)
    plant = _drive_pose((0.154, ANKLE_H, 0.08), (-0.154, ANKLE_H, -0.06),
                        lean=2, arms='brake', hips_drop=0.16, foot_pitch_l=-6,
                        foot_pitch_r=0)
    settle = idle_pose('normal', t=0)
    return seq_evaluator(Seq([
        (0.0, drive, 'linear'), (0.34, decel, 'in'),
        (0.66, plant, 'out'), (1.0, settle, 'smooth')], loop=False))


@register('Run_To_Sprint')
def b039(e):
    run_c = {'l': (0.154, ANKLE_H, 0.30), 'r': (-0.154, ANKLE_H + 0.12, -0.26)}
    mid = _drive_pose(run_c['l'], run_c['r'], lean=12, arms='run')
    sprint_c = _drive_pose(SPRINT_CONTACT_L['l'], SPRINT_CONTACT_L['r'],
                           lean=20, arms='run', hips_fwd=0.10)
    return seq_evaluator(Seq([
        (0.0, mid, 'linear'), (0.45, mid, 'linear'),
        (1.0, sprint_c, 'in')], loop=False))


@register('Sprint_To_Run')
def b040(e):
    sprint_c = _drive_pose(SPRINT_CONTACT_L['l'], SPRINT_CONTACT_L['r'],
                           lean=18, arms='run', hips_fwd=0.08)
    mid = _drive_pose((0.154, ANKLE_H, 0.30), (-0.154, ANKLE_H + 0.12, -0.26),
                      lean=11, arms='run')
    return seq_evaluator(Seq([
        (0.0, sprint_c, 'linear'), (0.5, sprint_c, 'linear'),
        (1.0, mid, 'out')], loop=False))


# ============================================================ jumping / falling
@register('Jump_Start')
def b041(e):
    start = idle_pose('normal', t=0)
    anti = jump_pose('anticipate')
    extend = jump_pose('extend')
    leave = combine(jump_pose('extend'),
                    Pose({'LeftFoot': (-30, 0, 0), 'RightFoot': (-34, 0, 0),
                          'LeftShoulder': (0, 0, -6), 'RightShoulder': (0, 0, 6)},
                         (0, 0.22, 0.05),
                         {'leg_l': {'target': (HIP_HALF_W, ANKLE_H + 0.22, 0.03),
                                    'pole': POLE['leg_l']},
                          'leg_r': {'target': (-HIP_HALF_W, ANKLE_H + 0.24, -0.02),
                                    'pole': POLE['leg_r']},
                          'arm_l': {'target': (0.23, 0.02, 0.16), 'pole': POLE['arm_l'],
                                    'frame': 'chest',
                                    'hand_orient': q_from_euler_deg(-15, 0, -10)},
                          'arm_r': {'target': (-0.23, 0.02, 0.16), 'pole': POLE['arm_r'],
                                    'frame': 'chest',
                                    'hand_orient': q_from_euler_deg(-15, 0, 10)}}))
    return seq_evaluator(Seq([
        (0.0, start, 'linear'), (0.34, anti, 'in'),
        (0.72, extend, 'out'), (1.0, leave, 'smooth')], loop=False))


@register('Jump_Up')
def b042(e):
    leave = combine(jump_pose('extend'),
                    Pose({}, (0, 0.14, 0.03),
                         {'leg_l': {'target': (HIP_HALF_W, ANKLE_H + 0.20, 0.02),
                                    'pole': POLE['leg_l']},
                          'leg_r': {'target': (-HIP_HALF_W, ANKLE_H + 0.22, 0.0),
                                    'pole': POLE['leg_r']}}))
    tuck = jump_pose('air')
    prep = combine(jump_pose('air'),
                   Pose({'LeftFoot': (-14, 0, 0), 'RightFoot': (-10, 0, 0)},
                        (0, 0.04, 0.01),
                        {'leg_l': {'target': (HIP_HALF_W + 0.02, ANKLE_H + 0.14, 0.08),
                                   'pole': POLE['leg_l']},
                         'leg_r': {'target': (-HIP_HALF_W - 0.02, ANKLE_H + 0.16, 0.05),
                                   'pole': POLE['leg_r']}}))
    return seq_evaluator(Seq([
        (0.0, leave, 'linear'), (0.40, tuck, 'in_out'),
        (0.75, tuck, 'linear'), (1.0, prep, 'smooth')], loop=False))


@register('Jump_Air')
def b043(e):
    # seamless airborne idle: gentle tuck oscillation, arms balancing
    keys = []
    for i in range(9):
        t = i / 8
        s = math.sin(t * math.pi * 2)
        j = {'Spine1': (5 + 1.5 * s, 2 * s, 0), 'Spine2': (6 + 1.5 * s, 3 * s, 0),
             'Neck': (-5, -2 * s, 0), 'Head': (-3, -3 * s, 0),
             'LeftShoulder': (0, 0, 4 + s), 'RightShoulder': (0, 0, -4 - s),
             'LeftFoot': (-18 - 4 * s, 0, 0), 'RightFoot': (-24 + 4 * s, 0, 0)}
        ik = {'leg_l': {'target': (HIP_HALF_W + 0.01, ANKLE_H + 0.24 + 0.02 * s, 0.09 - 0.02 * s),
                        'pole': POLE['leg_l']},
              'leg_r': {'target': (-HIP_HALF_W - 0.01, ANKLE_H + 0.28 + 0.02 * s, -0.03 + 0.02 * s),
                        'pole': POLE['leg_r']},
              'arm_l': {'target': (0.25 + 0.02 * s, -0.16, 0.20), 'pole': POLE['arm_l'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-35, 0, -28)},
              'arm_r': {'target': (-0.25 - 0.02 * s, -0.13, 0.22), 'pole': POLE['arm_r'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-35, 0, 28)}}
        keys.append((t, Pose(j, (0, 0.10, 0.02), ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


def _directional_air(dirv, lead='right'):
    """Airborne pose with legs split along direction dirv (x,z)."""
    dx, dz = dirv
    fwd = max(0.0, dz)
    back = max(0.0, -dz)
    side = dx
    j = {'Spine1': (6 + 6 * fwd - 4 * back, -6 * side, 4 * side),
         'Spine2': (7 + 7 * fwd - 5 * back, -8 * side, 5 * side),
         'Neck': (-6 - 2 * fwd, 4 * side, -3 * side),
         'Head': (-4, 5 * side, -3 * side),
         'LeftShoulder': (0, 0, 5), 'RightShoulder': (0, 0, -5),
         'LeftFoot': (-20, 0, 0), 'RightFoot': (-26, 0, 0)}
    # legs: lead leg forward along dir, trail leg back
    lz = 0.10 + 0.24 * fwd - 0.16 * back
    rz = -0.04 + 0.16 * fwd - 0.22 * back
    lx = HIP_HALF_W + 0.03 * side
    rx = -HIP_HALF_W + 0.03 * side
    ik = {'leg_l': {'target': (lx + 0.10 * side, ANKLE_H + 0.24, lz + 0.10 * side),
                    'pole': POLE['leg_l']},
          'leg_r': {'target': (rx + 0.10 * side, ANKLE_H + 0.30, rz + 0.10 * side),
                    'pole': POLE['leg_r']},
          'arm_l': {'target': (0.26 - 0.10 * side, -0.14 + 0.10 * abs(side), 0.22 + 0.1 * fwd),
                    'pole': POLE['arm_l'], 'frame': 'chest',
                    'hand_orient': q_from_euler_deg(-40, 0, -35)},
          'arm_r': {'target': (-0.26 - 0.10 * side, -0.12 + 0.10 * abs(side), 0.24 + 0.1 * fwd),
                    'pole': POLE['arm_r'], 'frame': 'chest',
                    'hand_orient': q_from_euler_deg(-40, 0, 35)}}
    return Pose(j, (0, 0.10, 0.03 + 0.03 * fwd), ik)


@register('Jump_Forward')
def b044(e):
    return seq_evaluator(Seq([
        (0.0, jump_pose('extend'), 'linear'),
        (0.45, _directional_air((0, 1)), 'in_out'),
        (0.8, _directional_air((0, 1)), 'linear'),
        (1.0, combine(_directional_air((0, 1)),
                      Pose({'LeftFoot': (-10, 0, 0), 'RightFoot': (-6, 0, 0)},
                           (0, 0.02, 0),
                           {'leg_l': {'target': (HIP_HALF_W, ANKLE_H + 0.14, 0.14),
                                      'pole': POLE['leg_l']},
                            'leg_r': {'target': (-HIP_HALF_W, ANKLE_H + 0.16, 0.10),
                                      'pole': POLE['leg_r']}})), 'smooth')],
        loop=False))


@register('Jump_Backward')
def b045(e):
    return seq_evaluator(Seq([
        (0.0, combine(jump_pose('extend'), Pose({'Spine1': (-8, 0, 0), 'Spine2': (-10, 0, 0)},
                                                 (0, 0.12, -0.04), {})), 'linear'),
        (0.45, _directional_air((0, -1)), 'in_out'),
        (0.8, _directional_air((0, -1)), 'linear'),
        (1.0, combine(_directional_air((0, -1)),
                      Pose({}, (0, 0.02, -0.02),
                           {'leg_l': {'target': (HIP_HALF_W, ANKLE_H + 0.16, 0.04),
                                      'pole': POLE['leg_l']},
                            'leg_r': {'target': (-HIP_HALF_W, ANKLE_H + 0.18, 0.0),
                                      'pole': POLE['leg_r']}})), 'smooth')],
        loop=False))


@register('Jump_Left')
def b046(e):
    return seq_evaluator(Seq([
        (0.0, combine(jump_pose('extend'),
                      Pose({'Spine1': (0, 0, 8), 'Spine2': (0, 0, 10)},
                           (0.06, 0.12, 0), {})), 'linear'),
        (0.5, _directional_air((1, 0)), 'in_out'),
        (1.0, _directional_air((1, 0)), 'smooth')], loop=False))


@register('Jump_Right')
def b047(e):
    return seq_evaluator(Seq([
        (0.0, combine(jump_pose('extend'),
                      Pose({'Spine1': (0, 0, -8), 'Spine2': (0, 0, -10)},
                           (-0.06, 0.12, 0), {})), 'linear'),
        (0.5, _directional_air((-1, 0)), 'in_out'),
        (1.0, _directional_air((-1, 0)), 'smooth')], loop=False))


@register('Jump_Run')
def b048(e):
    takeoff = _drive_pose((0.16, ANKLE_H + 0.14, 0.36), (-0.16, ANKLE_H + 0.18, -0.30),
                          lean=14, arms='run', foot_pitch_l=-6, foot_pitch_r=36)
    air = _directional_air((0, 1))
    air.joints.update({'Spine1': (14, 0, 0), 'Spine2': (16, 0, 0)})
    prep = combine(air, Pose({'LeftFoot': (-8, 0, 0), 'RightFoot': (-4, 0, 0)},
                             (0, 0.0, 0.02),
                             {'leg_l': {'target': (HIP_HALF_W + 0.02, ANKLE_H + 0.16, 0.16),
                                        'pole': POLE['leg_l']},
                              'leg_r': {'target': (-HIP_HALF_W - 0.02, ANKLE_H + 0.18, 0.08),
                                        'pole': POLE['leg_r']}}))
    return seq_evaluator(Seq([
        (0.0, takeoff, 'linear'), (0.35, air, 'out'),
        (0.75, air, 'linear'), (1.0, prep, 'smooth')], loop=False))


@register('Jump_Sprint')
def b049(e):
    takeoff = _drive_pose((0.15, ANKLE_H + 0.16, 0.46), (-0.15, ANKLE_H + 0.20, -0.40),
                          lean=20, arms='run', foot_pitch_l=-6, foot_pitch_r=38)
    air = _directional_air((0, 1))
    air.joints.update({'Spine1': (18, 0, 0), 'Spine2': (21, 0, 0)})
    air.ik['leg_l']['target'] = (HIP_HALF_W + 0.02, ANKLE_H + 0.28, 0.34)
    air.ik['leg_r']['target'] = (-HIP_HALF_W - 0.02, ANKLE_H + 0.34, -0.26)
    prep = combine(air, Pose({}, (0, 0, 0.03),
                             {'leg_l': {'target': (HIP_HALF_W + 0.02, ANKLE_H + 0.16, 0.18),
                                        'pole': POLE['leg_l']},
                              'leg_r': {'target': (-HIP_HALF_W - 0.02, ANKLE_H + 0.18, 0.10),
                                        'pole': POLE['leg_r']}}))
    return seq_evaluator(Seq([
        (0.0, takeoff, 'linear'), (0.35, air, 'out'),
        (0.75, air, 'linear'), (1.0, prep, 'smooth')], loop=False))


@register('Fall_Short')
def b050(e):
    keys = []
    for i in range(5):
        t = i / 4
        s = math.sin(t * math.pi)
        j = {'Spine1': (6 + 2 * s, 0, 0), 'Spine2': (7 + 2 * s, 0, 0),
             'Neck': (-5, 0, 0), 'Head': (-3, 0, 0),
             'LeftShoulder': (0, 0, 4), 'RightShoulder': (0, 0, -4),
             'LeftFoot': (-14, 0, 0), 'RightFoot': (-18, 0, 0)}
        ik = {'leg_l': {'target': (HIP_HALF_W, ANKLE_H + 0.14 + 0.02 * s, 0.06),
                        'pole': POLE['leg_l']},
              'leg_r': {'target': (-HIP_HALF_W, ANKLE_H + 0.16 - 0.02 * s, -0.02),
                        'pole': POLE['leg_r']},
              'arm_l': {'target': (0.24, -0.28, 0.10), 'pole': POLE['arm_l'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-30, 0, -25)},
              'arm_r': {'target': (-0.24, -0.26, 0.12), 'pole': POLE['arm_r'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-30, 0, 25)}}
        keys.append((t, Pose(j, (0, 0.06, 0.01), ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Fall_Long')
def b051(e):
    keys = []
    for i in range(9):
        t = i / 8
        s = math.sin(t * math.pi * 2)
        j = {'Spine1': (4 + 2 * s, 3 * s, 2 * s), 'Spine2': (5 + 2 * s, 4 * s, 3 * s),
             'Neck': (-4, -2 * s, -2 * s), 'Head': (-2, -3 * s, -2 * s),
             'LeftShoulder': (0, 0, 6 + 2 * s), 'RightShoulder': (0, 0, -6 + 2 * s),
             'LeftFoot': (-16, 0, 0), 'RightFoot': (-22, 0, 0)}
        ik = {'leg_l': {'target': (HIP_HALF_W + 0.02, ANKLE_H + 0.20, 0.16 + 0.03 * s),
                        'pole': POLE['leg_l']},
              'leg_r': {'target': (-HIP_HALF_W - 0.02, ANKLE_H + 0.26, -0.10 + 0.03 * s),
                        'pole': POLE['leg_r']},
              'arm_l': {'target': (0.30 + 0.02 * s, -0.10, 0.16), 'pole': POLE['arm_l'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-30, 0, -55)},
              'arm_r': {'target': (-0.30 - 0.02 * s, -0.08, 0.18), 'pole': POLE['arm_r'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-30, 0, 55)}}
        keys.append((t, Pose(j, (0, 0.12 + 0.02 * s, 0.02), ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Fall_Free')
def b052(e):
    keys = []
    for i in range(9):
        t = i / 8
        s = math.sin(t * math.pi * 2)
        c = math.cos(t * math.pi * 2)
        j = {'Spine1': (-6 + 2 * s, 4 * c, 3 * s), 'Spine2': (-8 + 2 * s, 6 * c, 4 * s),
             'Neck': (6, -3 * c, -2 * s), 'Head': (8, -4 * c, -3 * s),
             'LeftShoulder': (0, 0, 9 + 2 * s), 'RightShoulder': (0, 0, -9 + 2 * s),
             'LeftFoot': (-30 - 5 * s, 0, 0), 'RightFoot': (-30 + 5 * s, 0, 0)}
        ik = {'leg_l': {'target': (HIP_HALF_W + 0.06, ANKLE_H + 0.30, -0.14 + 0.04 * s),
                        'pole': POLE['leg_l']},
              'leg_r': {'target': (-HIP_HALF_W - 0.06, ANKLE_H + 0.34, -0.18 - 0.04 * s),
                        'pole': POLE['leg_r']},
              'arm_l': {'target': (0.36, -0.02 + 0.03 * s, 0.10), 'pole': POLE['arm_l'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-20, 0, -75)},
              'arm_r': {'target': (-0.36, 0.00 - 0.03 * s, 0.12), 'pole': POLE['arm_r'],
                        'frame': 'chest',
                        'hand_orient': q_from_euler_deg(-20, 0, 75)}}
        keys.append((t, Pose(j, (0, 0.14, -0.03), ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Land_Soft')
def b053(e):
    reach = combine(jump_pose('air'),
                    Pose({'LeftFoot': (-8, 0, 0), 'RightFoot': (-6, 0, 0)},
                         (0, 0.06, 0.02),
                         {'leg_l': {'target': (HIP_HALF_W, ANKLE_H + 0.12, 0.10),
                                    'pole': POLE['leg_l']},
                          'leg_r': {'target': (-HIP_HALF_W, ANKLE_H + 0.12, 0.06),
                                    'pole': POLE['leg_r']}}))
    absorb = jump_pose('land_soft')
    settle = idle_pose('normal', t=0)
    return seq_evaluator(Seq([
        (0.0, reach, 'linear'), (0.42, absorb, 'in'),
        (1.0, settle, 'out')], loop=False))


@register('Land_Hard')
def b054(e):
    reach = combine(jump_pose('air'),
                    Pose({'LeftFoot': (-4, 0, 0), 'RightFoot': (-4, 0, 0)},
                         (0, 0.10, 0.03),
                         {'leg_l': {'target': (HIP_HALF_W + 0.03, ANKLE_H + 0.16, 0.14),
                                    'pole': POLE['leg_l']},
                          'leg_r': {'target': (-HIP_HALF_W - 0.03, ANKLE_H + 0.16, 0.12),
                                    'pole': POLE['leg_r']},
                          'arm_l': {'target': (0.28, -0.20, 0.24), 'pole': POLE['arm_l'],
                                    'frame': 'chest',
                                    'hand_orient': q_from_euler_deg(-45, 0, -30)},
                          'arm_r': {'target': (-0.28, -0.20, 0.24), 'pole': POLE['arm_r'],
                                    'frame': 'chest',
                                    'hand_orient': q_from_euler_deg(-45, 0, 30)}}))
    slam = jump_pose('land_hard')
    recover = combine(idle_pose('normal', t=0),
                      Pose({'Spine1': (5, 0, 0), 'Spine2': (6, 0, 0)},
                           (0, -0.07, 0.01), {}))
    settle = idle_pose('normal', t=0)
    return seq_evaluator(Seq([
        (0.0, reach, 'linear'), (0.34, slam, 'in'),
        (0.62, recover, 'out'), (1.0, settle, 'smooth')], loop=False))


@register('Land_Roll')
def b055(e):
    """Forward roll in place: contact -> tuck -> spin about hips -> recover."""
    def roll_pose(u):
        """u: 0 contact (feet planted), 0.5 inverted tucked ball, 1 recovered."""
        tuck = math.sin(math.pi * min(1.0, u / 0.95))
        spin = 360.0 * _roll_spin(u)
        y = (REST_HIP_Y - 0.10) - 0.57 * tuck + 0.10 * smoothstep(max(0.0, (u - 0.75) / 0.25))
        j = {'Hips': (spin, 0, 0),
             'Spine1': (4 + 26 * tuck, 0, 0),
             'Spine2': (5 + 30 * tuck, 0, 0),
             'Neck': (-4 - 16 * tuck, 0, 0),
             'Head': (-2 - 10 * tuck, 0, 0),
             'LeftShoulder': (0, 0, 8 * tuck), 'RightShoulder': (0, 0, -8 * tuck),
             'LeftFoot': (-6 - 40 * tuck, 0, 0),
             'RightFoot': (-6 - 45 * tuck, 0, 0)}
        fz = -0.033 + 0.34 * tuck
        fz2 = -0.034 + 0.36 * tuck
        fy = ANKLE_H + 0.30 * tuck
        lx = 0.154 - 0.05 * tuck
        rx = -0.154 + 0.05 * tuck
        ik = {
            'leg_l': {'target': (lx, fy, fz), 'pole': (0.1, 0.6 + 0.3 * tuck, 0.8)},
            'leg_r': {'target': (rx, fy, fz2), 'pole': (-0.1, 0.6 + 0.3 * tuck, 0.8)},
            'arm_l': {'target': (0.19 - 0.06 * tuck, -0.44 + 0.22 * tuck,
                                 0.02 + 0.16 * tuck),
                      'pole': (-0.4, -0.6, 0.6), 'frame': 'chest',
                      'hand_orient': q_from_euler_deg(-10 - 60 * tuck, 0, -14 - 16 * tuck)},
            'arm_r': {'target': (-0.19 + 0.06 * tuck, -0.44 + 0.22 * tuck,
                                 0.02 + 0.18 * tuck),
                      'pole': (-0.5, -0.6, 0.5), 'frame': 'chest',
                      'hand_orient': q_from_euler_deg(-10 - 60 * tuck, 0, 14 + 16 * tuck)},
        }
        hips = (0, y - REST_HIP_Y, 0.02 * math.sin(math.pi * u))
        return Pose(j, hips, ik)

    def _roll_spin(u):
        # eased 0..1 spin profile: quick through the inversion
        if u < 0.3:
            return 0.18 * smoothstep(u / 0.3)
        if u < 0.75:
            return 0.18 + 0.64 * smoothstep((u - 0.3) / 0.45)
        return 0.82 + 0.18 * smoothstep((u - 0.75) / 0.25)

    keys = [(0.0, roll_pose(0.0), 'in'), (0.3, roll_pose(0.3), 'linear'),
            (0.55, roll_pose(0.55), 'linear'), (0.8, roll_pose(0.8), 'out'),
            (1.0, roll_pose(1.0), 'smooth')]
    return seq_evaluator(Seq(keys, loop=False))


# ============================================================ crouch
@register('Stand_To_Crouch')
def b056(e):
    start = idle_pose('normal', t=0)
    mid = combine(start, Pose({'Spine1': (4, 0, 0), 'Spine2': (5, 0, 0),
                               'Neck': (-3, 0, 0)},
                              (0, -0.22, -0.01),
                              {'leg_l': {'target': (HIP_HALF_W + 0.01, ANKLE_H, 0.08),
                                         'pole': POLE['leg_l']},
                               'leg_r': {'target': (-HIP_HALF_W - 0.01, ANKLE_H, 0.07),
                                         'pole': POLE['leg_r']},
                               **relaxed_arms_ik()}))
    crouch = crouch_pose(weapon=None)
    return seq_evaluator(Seq([
        (0.0, start, 'linear'), (0.45, mid, 'in'), (1.0, crouch, 'out')], loop=False))


@register('Crouch_To_Stand')
def b057(e):
    start = crouch_pose(weapon=None)
    mid = combine(idle_pose('normal', t=0), Pose({'Spine1': (4, 0, 0), 'Spine2': (5, 0, 0)},
                                                 (0, -0.22, -0.01),
                                                 {'leg_l': {'target': (HIP_HALF_W + 0.01, ANKLE_H, 0.08),
                                                            'pole': POLE['leg_l']},
                                                  'leg_r': {'target': (-HIP_HALF_W - 0.01, ANKLE_H, 0.07),
                                                            'pole': POLE['leg_r']},
                                                  **relaxed_arms_ik()}))
    end = idle_pose('normal', t=0)
    return seq_evaluator(Seq([
        (0.0, start, 'linear'), (0.55, mid, 'in_out'), (1.0, end, 'out')], loop=False))


@register('Crouch_Idle')
def b058(e):
    keys = []
    for i in range(9):
        t = i / 8
        ph = math.sin(t * math.pi * 2)
        base = crouch_pose(weapon=None, t=t)
        j = dict(base.joints)
        j['Spine1'] = (6 + 1.2 * ph, 0, 0)
        j['Spine2'] = (7 + 1.6 * ph, 0, 0)
        j['Neck'] = (-5 - 0.7 * ph, 0, 0)
        keys.append((t, Pose(j, base.hips, base.ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


def _crouch_turn(side, duration):
    sign = 1 if side == 'left' else -1
    a = 45.0
    drop = -0.40

    def foot_arc(base, deg):
        rad = math.radians(deg)
        x, z = base[0], base[2]
        return (x * math.cos(rad) + z * math.sin(rad), ANKLE_H,
                -x * math.sin(rad) + z * math.cos(rad))

    def pose_at(deg, yaw, lift_l, lift_r):
        tl = foot_arc((0.154, ANKLE_H, -0.033), deg)
        tr = foot_arc((-0.154, ANKLE_H, -0.034), deg)
        tl = (tl[0], ANKLE_H + lift_l, tl[2])
        tr = (tr[0], ANKLE_H + lift_r, tr[2])
        j = {'Hips': (0, yaw, 0), 'Spine1': (7, -yaw * 0.3, 0),
             'Spine2': (8, -yaw * 0.4, 0), 'Neck': (-5, yaw * 0.3, 0),
             'Head': (-3, yaw * 0.3, 0),
             'LeftShoulder': (0, 0, 2), 'RightShoulder': (0, 0, -2)}
        ik = relaxed_arms_ik()
        ik['leg_l'] = {'target': tl, 'pole': POLE['leg_l']}
        ik['leg_r'] = {'target': tr, 'pole': POLE['leg_r']}
        return Pose(j, (0, drop, -0.02), ik)

    mid = sign * a * 0.5
    keys = [(0.0, pose_at(0, 0, 0, 0), 'smooth'),
            (0.35, pose_at(mid * 0.6, mid, 0.05, 0.0), 'out'),
            (0.7, pose_at(mid, mid, 0.0, 0.05), 'in_out'),
            (1.0, pose_at(a, a, 0.0, 0.0), 'out')]
    return seq_evaluator(Seq(keys, loop=False))


@register('Crouch_Turn_Left')
def b067(e):
    return _crouch_turn('left', e['duration'])


@register('Crouch_Turn_Right')
def b068(e):
    return _crouch_turn('right', e['duration'])


@register('Crouch_Aim')
def b069(e):
    # upper-body only: crouched spine + full ADS weapon hold
    keys = []
    for i in range(7):
        t = i / 6
        ph = math.sin(t * math.pi * 2) * 0.5
        j = {'Spine1': (9 + ph, -3, 0), 'Spine2': (11 + ph, -6, 0),
             'Neck': (-7, 3, 0), 'Head': (-5, 4, 0),
             'LeftShoulder': (0, 0, 4), 'RightShoulder': (0, 0, -4)}
        j.update(finger_grip(1.0))
        ik = weapon_hold_ik('Rifle', ads=1.0)
        keys.append((t, Pose(j, (0, 0, 0), ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Crouch_Fire')
def b070(e):
    from poses_weapons import recoil_seq
    return recoil_seq('Rifle', ads=1.0, strength=1.0, upper=True)


# ============================================================ prone
def _prone_transition(u, from_crouch=False):
    """u0..1: stand/crouch -> prone. Feet drag back, body lowers and pitches."""
    # keyframed foot targets: standing -> knees down -> legs extended behind
    if from_crouch:
        start_hip = -0.40
    else:
        start_hip = 0.0
    # hips: drop and pitch
    drop = start_hip * (1 - smoothstep(min(1.0, u / 0.45))) + \
        (-0.80) * smoothstep(max(0.0, (u - 0.25) / 0.45))
    pitch = 76 * smoothstep(max(0.0, (u - 0.25) / 0.55))
    # feet stay planted until the hips are low, then lift and extend behind
    # (dragging at standing hip height exceeds leg reach and wobbles)
    feets = smoothstep(max(0.0, (u - 0.58) / 0.42))
    lz = -0.033 + (-0.62 + 0.033) * feets
    rz = -0.034 + (-0.62 + 0.034) * feets
    rx = -0.154 + (0.13 + 0.154) * feets
    lx = 0.154 + (0.13 - 0.154) * feets
    y = ANKLE_H + 0.045 * math.sin(math.pi * min(1.0, feets)) + \
        (0.10 - ANKLE_H) * (feets ** 3)
    j = {'Hips': (pitch, 0, 0),
         'Spine1': (6 * (1 - u) - 4 * u, 0, 0),
         'Spine2': (7 * (1 - u) - 6 * u, 0, 0),
         'Neck': (-5 * (1 - u) - 30 * u, 0, 0),
         'Head': (-3 * (1 - u) - 18 * u, 0, 0),
         'LeftShoulder': (0, 0, 3), 'RightShoulder': (0, 0, -3),
         'LeftFoot': (-6 - 20 * u, 0, 0), 'RightFoot': (-6 - 20 * u, 0, 0)}
    hips = (0, drop, 0.03 * u)
    # arms: reach to ground as body lowers
    reach_u = smoothstep(max(0.0, (u - 0.30) / 0.5))
    ik = {
        'leg_l': {'target': (lx, y, lz), 'pole': POLE['leg_l']},
        'leg_r': {'target': (rx, y, rz), 'pole': POLE['leg_r']},
        # end state: hands rest on the deck in front of the chest
        'arm_l': {'target': v_lerp((0.19, -0.44, 0.02), (0.21, -0.21, 0.40), reach_u),
                  'pole': (-0.4, -0.75, 0.45), 'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-8 - 62 * reach_u, 0, -14 - 16 * reach_u)},
        'arm_r': {'target': v_lerp((-0.19, -0.44, 0.02), (-0.21, -0.21, 0.40), reach_u),
                  'pole': (-0.5, -0.75, 0.35), 'frame': 'chest',
                  'hand_orient': q_from_euler_deg(-8 - 62 * reach_u, 0, 14 + 16 * reach_u)},
    }
    return Pose(j, hips, ik)


@register('Stand_To_Prone')
def b071(e):
    start = idle_pose('normal', t=0)
    keys = [(0.0, start, 'linear'),
            (0.3, _prone_transition(0.3), 'in'),
            (0.65, _prone_transition(0.65), 'linear'),
            (1.0, _prone_transition(1.0), 'out')]
    return seq_evaluator(Seq(keys, loop=False))


@register('Prone_To_Stand')
def b072(e):
    end = idle_pose('normal', t=0)
    keys = [(0.0, _prone_transition(1.0), 'linear'),
            (0.35, _prone_transition(0.65), 'in_out'),
            (0.7, _prone_transition(0.3), 'linear'),
            (1.0, end, 'out')]
    return seq_evaluator(Seq(keys, loop=False))


@register('Crouch_To_Prone')
def b073(e):
    start = crouch_pose(weapon=None)
    keys = [(0.0, start, 'linear'),
            (0.35, _prone_transition(0.35, from_crouch=True), 'in'),
            (0.7, _prone_transition(0.7, from_crouch=True), 'linear'),
            (1.0, _prone_transition(1.0, from_crouch=True), 'out')]
    return seq_evaluator(Seq(keys, loop=False))


@register('Prone_To_Crouch')
def b074(e):
    end = crouch_pose(weapon=None)
    keys = [(0.0, _prone_transition(1.0, from_crouch=True), 'linear'),
            (0.4, _prone_transition(0.6, from_crouch=True), 'in_out'),
            (0.75, _prone_transition(0.25, from_crouch=True), 'linear'),
            (1.0, end, 'out')]
    return seq_evaluator(Seq(keys, loop=False))


@register('Prone_Idle')
def b075(e):
    keys = []
    for i in range(9):
        t = i / 8
        ph = math.sin(t * math.pi * 2)
        base = prone_pose(weapon=None, t=t)
        j = dict(base.joints)
        # subtle breathing + small head scan
        j['Spine2'] = (-6 + 1.2 * ph, 2 * math.sin(t * math.pi * 2), 0)
        j['Neck'] = (-26 - 0.8 * ph, 6 * math.sin(t * math.pi * 2), 0)
        j['Head'] = (-14, 5 * math.sin(t * math.pi * 2), 0)
        keys.append((t, Pose(j, base.hips, base.ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Prone_Aim')
def b080(e):
    keys = []
    for i in range(7):
        t = i / 6
        ph = math.sin(t * math.pi * 2) * 0.6
        base = prone_pose(weapon='Rifle', aim=1.0, t=t)
        j = dict(base.joints)
        j['Neck'] = (-24 + ph, 4, 0)
        j['Head'] = (-12 + ph, 5, 0)
        keys.append((t, Pose(j, base.hips, base.ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Prone_Fire')
def b081(e):
    from poses_weapons import prone_recoil_seq
    return prone_recoil_seq('Rifle', strength=1.0)


@register('Prone_Reload')
def b082(e):
    from poses_weapons import reload_seq
    return reload_seq('Rifle', kind='tactical', upper=True, prone=True)
