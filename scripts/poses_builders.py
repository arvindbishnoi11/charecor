"""poses_builders.py — dispatch table: manifest animation name -> evaluator factory.

Each builder returns evaluator(t01, state). Modules register via `register`.
This file is the assembly point; builders live in focused modules.
"""
import math
from anim_core import (Pose, bake_clip, q_from_euler_deg, v_add, v_sub, v_norm,
                       ease, smoothstep, Rig)
from poses_base import (Seq, seq_evaluator, idle_pose, crouch_pose, prone_pose,
                        jump_pose, weapon_hold_ik, relaxed_arms_ik, finger_grip,
                        hand_open, look_pose, stand_pose, combine, POLE,
                        REST_HIP_Y, ANKLE_H, HIP_HALF_W, GRIP)
from poses_locomotion import locomotion_cycle, swim_cycle, crawl_cycle, ladder_cycle

from registry import register

# =====================================================================
# Batch 1: Basic Idle & Movement (001-025)
# =====================================================================

def _breathing_seq(kind, duration, weapon=None, look=(0, 0), amount=1.0, extra_keys=None):
    """Idle with breathing baked as smooth looping keys."""
    keys = []
    n = 8
    for i in range(n + 1):
        t = i / n
        ph = math.sin(t * math.pi * 2)
        base = idle_pose(kind, weapon, t=t)
        j = dict(base.joints)
        if kind in ('normal', 'alert', 'combat'):
            j['Spine1'] = (j.get('Spine1', (0, 0, 0))[0] + 1.2 * amount * ph, 0, 0)
            j['Spine2'] = (j.get('Spine2', (0, 0, 0))[0] + 1.8 * amount * ph, 0, 0)
            j['Neck'] = (j.get('Neck', (0, 0, 0))[0] - 0.8 * amount * ph, 0, 0)
        if look != (0, 0):
            j.update(look_pose(look[0], look[1]))
        base = Pose(j, base.hips, base.ik)
        keys.append((t, base, 'smooth'))
    if extra_keys:
        keys = extra_keys + keys
    return Seq(keys, loop=True)


@register('Idle_Normal')
def b001(e):
    return seq_evaluator(_breathing_seq('normal', e['duration'], amount=1.0))


@register('Idle_Breathing')
def b002(e):
    return seq_evaluator(_breathing_seq('normal', e['duration'], amount=2.2))


@register('Idle_Relaxed')
def b003(e):
    # slow weight shift side to side + breathing, seamless
    keys = []
    for i in range(9):
        t = i / 8
        s = math.sin(t * math.pi * 2)
        base = idle_pose('relaxed', t=t)
        j = dict(base.joints)
        j['Hips'] = (0, 3.5 * s, 2.0 * s)
        j['Neck'] = (j.get('Neck', (0, 0, 0))[0], 4 - 3 * s, -2 + 1.5 * s)
        j['Head'] = (0, 6 - 5 * s, -3)
        hips = (0.03 + 0.015 * s, -0.02, 0)
        keys.append((t, Pose(j, hips, base.ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Idle_Alert')
def b004(e):
    # weapon low-ready + small head scans, seamless
    keys = []
    for i in range(9):
        t = i / 8
        s = math.sin(t * math.pi * 2)
        base = idle_pose('alert', weapon='Rifle', t=t, ads=0.3)
        j = dict(base.joints)
        j.update(look_pose(14 * s, -3 + 2 * s))
        j['Spine2'] = (j.get('Spine2', (0, 0, 0))[0], -4 * s, 0)
        keys.append((t, Pose(j, base.hips, base.ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


@register('Idle_Combat')
def b005(e):
    keys = []
    for i in range(9):
        t = i / 8
        s = math.sin(t * math.pi * 2)
        base = idle_pose('combat', weapon='Rifle', t=t, ads=0.6)
        j = dict(base.joints)
        j.update(look_pose(8 * s, -2))
        keys.append((t, Pose(j, base.hips, base.ik), 'smooth'))
    return seq_evaluator(Seq(keys, loop=True))


def _look_clip(yaw, pitch, duration):
    """Look toward direction, hold, return. Non-looping."""
    start = idle_pose('normal', t=0)
    lookp = dict(look_pose(yaw, pitch))
    mid = combine(start, Pose(lookp, start.hips, start.ik))
    keys = [
        (0.0, start, 'smooth'),
        (0.30, mid, 'out'),
        (0.68, mid, 'linear'),
        (1.0, start, 'smooth'),
    ]
    return seq_evaluator(Seq(keys, loop=False))


@register('Idle_Look_Left')
def b006(e):
    return _look_clip(38, 0, e['duration'])


@register('Idle_Look_Right')
def b007(e):
    return _look_clip(-38, 0, e['duration'])


@register('Idle_Look_Up')
def b008(e):
    return _look_clip(10, -26, e['duration'])


@register('Idle_Look_Down')
def b009(e):
    return _look_clip(0, 24, e['duration'])


@register('Idle_Check_Weapon')
def b010(e):
    """Bring rifle up, tilt to inspect the receiver, rack check, lower."""
    start = idle_pose('alert', weapon='Rifle', ads=0.25)
    up = combine(idle_pose('normal', t=0),
                 Pose({'Spine1': (6, 0, 0), 'Spine2': (8, -8, 0),
                       'Neck': (-8, 6, 0), 'Head': (-10, 8, 0),
                       'LeftShoulder': (0, 0, 5), 'RightShoulder': (0, 0, -5)},
                      (0, -0.01, 0.02),
                      weapon_hold_ik('Rifle', ads=0.45)))
    inspect = combine(idle_pose('normal', t=0),
                      Pose({'Spine1': (9, 0, 0), 'Spine2': (11, -14, 0),
                            'Neck': (-10, 10, 0), 'Head': (-14, 14, 4),
                            'LeftShoulder': (0, 0, 7), 'RightShoulder': (0, 0, -7)},
                           (0, -0.02, 0.03),
                           weapon_hold_ik('Rifle', ads=0.35,
                                          grip=(-0.06, -0.14, 0.30))))
    # left hand releases support to work the action
    inspect.ik['arm_l'] = {'target': (-0.14, -0.10, 0.34),
                           'pole': (-0.5, -0.7, 0.4), 'frame': 'chest',
                           'hand_orient': q_from_euler_deg(-70, 20, -40)}
    inspect.joints.update(finger_grip(0.6))
    keys = [
        (0.0, start, 'smooth'),
        (0.22, up, 'out'),
        (0.45, inspect, 'smooth'),
        (0.60, inspect, 'linear'),
        (0.78, up, 'in_out'),
        (1.0, start, 'smooth'),
    ]
    return seq_evaluator(Seq(keys, loop=False))


# ------------------------------------------------------------- locomotion
def _dir_of(entry):
    loc = entry.get('locomotion', {})
    return tuple(loc.get('direction', (0, 1)))


@register(*[f'Walk_{d}' for d in
            ('Forward', 'Backward', 'Left', 'Right', 'Forward_Left', 'Forward_Right',
             'Backward_Left', 'Backward_Right')])
def b_walk(e):
    return locomotion_cycle(gait='walk', direction=_dir_of(e),
                            duration=e['duration'], weapon=None)


@register(*[f'Run_{d}' for d in
            ('Forward', 'Backward', 'Left', 'Right', 'Forward_Left', 'Forward_Right',
             'Backward_Left', 'Backward_Right')])
def b_run(e):
    return locomotion_cycle(gait='run', direction=_dir_of(e),
                            duration=e['duration'], weapon=None)


@register('Sprint_Forward', 'Sprint_Forward_Left', 'Sprint_Forward_Right')
def b_sprint(e):
    return locomotion_cycle(gait='sprint', direction=_dir_of(e),
                            duration=e['duration'], weapon=None)


@register('Crouch_Forward', 'Crouch_Backward', 'Crouch_Left', 'Crouch_Right',
          'Crouch_Forward_Left', 'Crouch_Forward_Right',
          'Crouch_Backward_Left', 'Crouch_Backward_Right')
def b_crouch_walk(e):
    return locomotion_cycle(gait='crouch', direction=_dir_of(e),
                            duration=e['duration'], weapon=None)


@register('Prone_Forward', 'Prone_Backward', 'Prone_Left', 'Prone_Right')
def b_prone_crawl(e):
    return crawl_cycle(direction=_dir_of(e), knocked_down=False)


# ------------------------------------------------------------- turns/stop
def _turn_clip(angle_deg, side, duration):
    """In-place pivot shuffle: hips yaw pulse while feet re-plant."""
    sign = 1 if side == 'left' else -1   # +yaw = turn left
    a = abs(angle_deg)
    # foot positions step around an arc
    start_l = (0.154, ANKLE_H, -0.033)
    start_r = (-0.154, ANKLE_H, -0.034)

    def foot_arc(base, deg, radius_side):
        rad = math.radians(deg)
        # rotate foot position about origin by deg (yaw about Y: (x,z)->(x cos + z sin, -x sin + z cos))
        x, z = base[0], base[2]
        return (x * math.cos(rad) + z * math.sin(rad), ANKLE_H,
                -x * math.sin(rad) + z * math.cos(rad))

    mid_deg = sign * a * 0.55
    end_deg = sign * a

    def pose_at(deg_l, deg_r, yaw, lift_l, lift_r):
        tl = foot_arc(start_l, deg_l, 'l')
        tr = foot_arc(start_r, deg_r, 'r')
        tl = (tl[0], ANKLE_H + lift_l, tl[2])
        tr = (tr[0], ANKLE_H + lift_r, tr[2])
        j = {'Hips': (0, yaw, 0), 'Spine1': (1, -yaw * 0.2, 0),
             'Spine2': (1.5, -yaw * 0.25, 0), 'Neck': (-1, yaw * 0.2, 0),
             'Head': (0, yaw * 0.25, 0),
             'LeftShoulder': (0, 0, 1.5), 'RightShoulder': (0, 0, -1.5)}
        ik = relaxed_arms_ik()
        ik['leg_l'] = {'target': tl, 'pole': POLE['leg_l']}
        ik['leg_r'] = {'target': tr, 'pole': POLE['leg_r']}
        hips = (0, 0, 0)
        return Pose(j, hips, ik)

    k0 = pose_at(0, 0, 0, 0, 0)
    k1 = pose_at(mid_deg * 0.6, mid_deg * 0.3, mid_deg, 0.05, 0.0)
    k2 = pose_at(mid_deg, mid_deg * 0.8, mid_deg * 1.05, 0.0, 0.05)
    k3 = pose_at(end_deg, end_deg, a * 0.85, 0.03, 0.02)
    k4 = pose_at(end_deg, end_deg, a, 0.0, 0.0)   # hips end at FULL angle
    keys = [
        (0.0, k0, 'smooth'),
        (0.30, k1, 'out'),
        (0.62, k2, 'in_out'),
        (0.85, k3, 'out'),
        (1.0, k4, 'smooth'),
    ]
    return seq_evaluator(Seq(keys, loop=False))


@register('Turn_Left_45')
def b019(e):
    return _turn_clip(45, 'left', e['duration'])


@register('Turn_Right_45')
def b020(e):
    return _turn_clip(45, 'right', e['duration'])


@register('Turn_Left_90')
def b021(e):
    return _turn_clip(90, 'left', e['duration'])


@register('Turn_Right_90')
def b022(e):
    return _turn_clip(90, 'right', e['duration'])


@register('Turn_Left_180')
def b023(e):
    return _turn_clip(180, 'left', e['duration'])


@register('Turn_Right_180')
def b024(e):
    return _turn_clip(180, 'right', e['duration'])


@register('Walk_Stop')
def b025(e):
    """Decelerate from a walk: strides shrink (travel scale), the rear foot
    steps up beside the planted front foot, hips absorb and settle to idle.

    Phase 1 (t01 < SW): real walk cycle with decaying stride — stance paths
    stay perfectly straight (only speed changes), so planting remains valid.
    Phase 2: cycle state is captured analytically at the handoff and the
    settle starts from those exact foot/hip positions (zero discontinuity).
    """
    from anim_core import SkeletonState
    dur = e['duration']
    SW = 0.5                      # handoff at half the clip

    def scale(t01):
        return 1.0 - 0.62 * smoothstep(min(1.0, t01 / SW))

    cycle = locomotion_cycle(gait='walk', direction=(0, 1), duration=dur,
                             travel_scale=scale)

    # capture exact cycle state at handoff (phase 0.5: right foot has just
    # struck ahead, left foot is at push-off behind)
    cap = SkeletonState(Rig())
    cycle(SW, cap)
    fl = cap.world_p['LeftFoot']       # rear, lifting
    fr = cap.world_p['RightFoot']      # front, planted (heel strike)
    hips_at = cap.hips_offset
    plant_l = (-fr[0], ANKLE_H, fr[2] + 0.015)   # rear foot steps up beside front
    # authored handoff values of the cycle's torso layers (phase 0.5, ph4=0)
    S1_0, S2_0, N_0, H_0 = 1.125, 1.375, -1.375, -0.875

    def settle_pose(u):
        """u in 0..1 across the settle phase."""
        sw = smoothstep(min(1.0, u / 0.60))          # rear foot step-up
        roll = smoothstep(min(1.0, u / 0.40))        # front heel lowers flat
        # rear (left) swings forward to plant beside the front foot
        ly = fl[1] + 0.11 * math.sin(math.pi * sw)
        lt = (fl[0] + (plant_l[0] - fl[0]) * sw, ly,
              fl[2] + (plant_l[2] - fl[2]) * sw)
        # front (right) stays planted: heel rolls flat, toe settles
        rt = (fr[0], fr[1] + (ANKLE_H - fr[1]) * roll, fr[2])
        absorb = -0.05 * math.sin(math.pi * min(1.0, u / 0.55))
        hy = hips_at[1] + absorb + (0 - hips_at[1]) * smoothstep(max(0.0, (u - 0.45) / 0.55))
        hips = (hips_at[0] * (1 - u), hy, hips_at[2] * (1 - u))
        j = {
            'Spine1': (S1_0 + (1.0 - S1_0) * u + 4.5 * math.sin(math.pi * min(1.0, u / 0.6)),
                       0, 0),
            'Spine2': (S2_0 + (1.4 - S2_0) * u + 5.5 * math.sin(math.pi * min(1.0, u / 0.6)),
                       0, 0),
            'Neck': (N_0 + (-0.6 - N_0) * u - 2.5 * math.sin(math.pi * min(1.0, u / 0.6)),
                     0, 0),
            'Head': (H_0 + (0 - H_0) * u, 0, 0),
            'LeftShoulder': (0, 0, 1.5), 'RightShoulder': (0, 0, -1.5),
            'LeftFoot': (12.6 * (1 - sw), 0, 0),          # push-off -> flat
            'RightFoot': (-12.0 * (1 - roll), 0, 0),      # heel strike -> flat
            'LeftToeBase': (max(0.0, 8.0 * (1 - sw)), 0, 0),
            'RightToeBase': (0.0, 0, 0),
        }
        # arms: from cycle swing positions to relaxed (handoff swing == 0)
        ik = {
            'leg_l': {'target': lt, 'pole': POLE['leg_l']},
            'leg_r': {'target': rt, 'pole': POLE['leg_r']},
            'arm_l': {'target': (0.19, -0.40 - 0.04 * u, 0.03 - 0.01 * u),
                      'pole': POLE['arm_l'], 'frame': 'chest',
                      'hand_orient': q_from_euler_deg(-20 + 12 * u, 0, -14 + 2 * u)},
            'arm_r': {'target': (-0.19, -0.40 - 0.04 * u, 0.03 - 0.01 * u),
                      'pole': POLE['arm_r'], 'frame': 'chest',
                      'hand_orient': q_from_euler_deg(-20 + 12 * u, 0, 14 - 2 * u)},
        }
        j.update(finger_grip(0.0))
        return Pose(j, hips, ik)

    settle_keys = [(0.0, settle_pose(0.0), 'linear'),
                   (0.45, settle_pose(0.45), 'out'),
                   (0.75, settle_pose(0.75), 'smooth'),
                   (1.0, settle_pose(1.0), 'smooth')]
    settle_seq = Seq(settle_keys, loop=False)

    def ev(t01, st):
        if t01 < SW:
            cycle(t01, st)
        else:
            u = (t01 - SW) / (1.0 - SW)
            settle_seq.apply(u, st)
    return ev

# --- sub-modules register their own builders on import ---
import poses_actions   # noqa: E402,F401  (batches 2-5: transitions/jumps/crouch/prone)
import poses_weapons   # noqa: E402,F401  (batches 6-8: handling/shooting/reload)
import poses_combat    # noqa: E402,F401  (batches 9-10: melee, grenade/gloo)
import poses_survival  # noqa: E402,F401  (batches 11-12: medikit, damage/death)
import poses_world     # noqa: E402,F401  (batches 13-14: knockdown, environmental)
import poses_flow      # noqa: E402,F401  (batch 15: swimming; batch 17: skydive/chute)
import poses_vehicle   # noqa: E402,F401  (batch 16: vehicles)
import poses_lobby     # noqa: E402,F401  (batch 18: lobby/victory)
import poses_emotes    # noqa: E402,F401  (batch 19: 35 premium emotes)
