"""poses_locomotion.py — parametric locomotion cycles with foot-planted IK.

Cycles are generated as continuous functions of phase t01 in [0,1). One full
cycle = two steps (left + right). Feet are driven by analytic IK targets so
stance phases are perfectly planted (no foot sliding) and ground contact is
exact. Upper body layers (spine lean, counter-rotation, head stabilisation,
arm swing or weapon hold) are composed on top.
"""
import math
from anim_core import (Pose, SkeletonState, q_from_euler_deg, q_rotate, v_add,
                       v_sub, v_scale, v_norm, v_len, v_lerp, ease, smoothstep,
                       BONE_SHORT)
from poses_base import (REST_HIP_Y, ANKLE_H, HIP_HALF_W, GRIP, WEAPON_HOLD,
                        weapon_hold_ik, relaxed_arms_ik, finger_grip, POLE,
                        Seq, seq_evaluator, idle_pose, combine, hand_open)

REST_ANKLE_L = (0.154, ANKLE_H, -0.033)
REST_ANKLE_R = (-0.154, ANKLE_H, -0.034)

GAIT = {
    'walk':    dict(period=1.10, duty=0.62, lift=0.095, bob=0.035, sway=0.028,
                    yaw=5.0, lean=2.5, arm_swing=0.26, arm_lift=0.06, foot_pitch=1.0,
                    speed=1.15, drop=-0.02),
    'run':     dict(period=0.72, duty=0.44, lift=0.150, bob=0.045, sway=0.020,
                    yaw=7.5, lean=9.0, arm_swing=0.40, arm_lift=0.10, foot_pitch=1.3,
                    speed=3.4, drop=-0.03),
    'sprint':  dict(period=0.56, duty=0.36, lift=0.210, bob=0.055, sway=0.014,
                    yaw=9.0, lean=15.0, arm_swing=0.48, arm_lift=0.14, foot_pitch=1.5,
                    speed=4.5, drop=-0.05),
    'crouch':  dict(period=1.30, duty=0.64, lift=0.070, bob=0.014, sway=0.020,
                    yaw=4.0, lean=4.0, arm_swing=0.14, arm_lift=0.04, foot_pitch=0.7,
                    speed=1.0, drop=-0.40),
    'prone':   dict(period=1.60, duty=0.55, lift=0.050, bob=0.010, sway=0.010,
                    yaw=2.0, lean=0.0, arm_swing=0.0, arm_lift=0.0, foot_pitch=0.4,
                    speed=0.6, drop=0.0),
    'swim':    dict(period=1.40, duty=0.5, lift=0.10, bob=0.02, sway=0.0,
                    yaw=0, lean=0, arm_swing=0, arm_lift=0, foot_pitch=0,
                    speed=1.6, drop=0.0),
    'crawl':   dict(period=1.60, duty=0.5, lift=0.06, bob=0.01, sway=0.03,
                    yaw=3, lean=0, arm_swing=0, arm_lift=0, foot_pitch=0.3,
                    speed=0.6, drop=0.0),
    'ladder':  dict(period=1.50, duty=0.5, lift=0.12, bob=0.0, sway=0.02,
                    yaw=0, lean=0, arm_swing=0, arm_lift=0, foot_pitch=0.2,
                    speed=0.8, drop=0.0),
}

LEG_LEN = 0.882          # hip joint -> ankle (thigh + calf)
HIP_Joint_Y = 0.992      # rest hip joint height


def _travel_frame(direction):
    """Return (T, L): unit travel axis and its left-perpendicular in XZ."""
    d = (direction[0], direction[1])
    n = math.hypot(d[0], d[1]) or 1.0
    T = (d[0] / n, d[1] / n)
    # left perpendicular: rotate +90 about Y -> (z, -x)?? left of T = T rotated +90 (CCW seen from +Y):
    # (x,z) -> (z, -x)? For T=(0,1) forward, left should be (+1,0): (x,z)->(z,-x) gives (1,0) ✓
    L = (T[1], -T[0])
    return T, L


def _foot_targets(phase, gait, direction, stance_w=0.02, stance_x=0.0):
    """Compute left/right ankle world targets + foot pitch for cycle phase."""
    T, L = _travel_frame(direction)
    duty = gait['duty']
    out = {}
    for side, rest in (('l', REST_ANKLE_L), ('r', REST_ANKLE_R)):
        # side phase: left starts at 0, right offset by 0.5
        sp = (phase + (0.0 if side == 'l' else 0.5)) % 1.0
        lat = stance_w * (1 if side == 'l' else -1)
        base = (rest[0] * 0.85 + stance_x * (1 if side == 'l' else -1), 0, rest[2])
        if sp < duty:
            # stance: foot travels backward along T at constant ground height
            u = sp / duty                      # 0 at strike, 1 at toe-off
            travel = gait['stance_travel'] * (0.5 - u)   # +A/2 front -> -A/2 back
            # heel strike (ankle raised, heel on ground) -> flat -> toe-off
            # (ankle raised, ball of foot on ground): the ankle rises at both
            # extremes which also keeps the target within leg reach.
            if u < 0.18:
                k = u / 0.18
                pitch = -12 * (1 - k) * gait['foot_pitch']
                y = ANKLE_H + 0.045 * (1 - k) * gait['foot_pitch']
            elif u < 0.68:
                pitch = 0.0
                y = ANKLE_H
            else:
                k = (u - 0.68) / 0.32
                pitch = 32 * k * gait['foot_pitch']
                y = ANKLE_H + 0.065 * (k ** 1.4) * gait['foot_pitch']
            grounded = True
        else:
            # swing: return from back to front with lift arc
            u = (sp - duty) / (1 - duty)       # 0 at toe-off, 1 at strike
            travel = gait['stance_travel'] * (-0.5 + u)
            lift = gait['lift'] * math.sin(math.pi * u) ** 0.9
            y = ANKLE_H + 0.065 * gait['foot_pitch'] * (1 - min(1.0, u * 4)) + lift
            # toe-off plantarflexion eases into heel-strike dorsiflexion
            pitch = (32 * gait['foot_pitch'] * (1 - u) - 12 * u) * 0.55
            grounded = False
        # compose in travel frame
        px = base[0] + L[0] * lat + T[0] * travel
        pz = base[2] + L[1] * lat + T[1] * travel
        out[side] = {'target': (px, y, pz), 'pitch': pitch, 'grounded': grounded,
                     'phase': sp}
    return out


def _arm_targets(phase, gait, direction, weapon, mode='swing'):
    """Arm IK targets (chest frame) for locomotion."""
    if weapon and mode == 'hold':
        base = weapon_hold_ik(weapon, ads=0.05)
        # add cycle bounce to the hold
        bounce = 0.012 * math.sin(phase * math.pi * 4)
        for k in base:
            base[k]['target'] = (base[k]['target'][0],
                                 base[k]['target'][1] + bounce,
                                 base[k]['target'][2])
        return base
    if weapon and mode == 'pump':
        # weapon in right hand with slight pump; left arm swings
        base = weapon_hold_ik(weapon, ads=0.15, two_handed=False)
        T, L = _travel_frame(direction)
        swing = gait['arm_swing'] * math.sin(phase * math.pi * 2)
        g = base['arm_r']['target']
        base['arm_r']['target'] = (g[0] + T[0] * swing * 0.4,
                                   g[1] + abs(swing) * 0.03,
                                   g[2] + T[1] * swing * 0.4)
        base['arm_r']['pole'] = (-0.7, -0.5, -0.2 + swing * 0.3)
        # left arm free swing
        swing_l = -swing
        base['arm_l'] = {'target': (0.20 + T[0] * swing_l * 0.55, -0.40 + abs(swing_l) * gait['arm_lift'],
                                    0.04 + T[1] * swing_l * 0.55),
                         'pole': (-0.35, -0.8, 0.4 + swing_l * 0.4),
                         'frame': 'chest',
                         'hand_orient': q_from_euler_deg(-25 + swing_l * 30, 0, -15)}
        return base
    # unarmed swing (contralateral)
    T, L = _travel_frame(direction)
    swing = gait['arm_swing'] * math.sin(phase * math.pi * 2)
    ik = {}
    for side, sgn in (('l', 1), ('r', -1)):
        sw = swing * sgn
        ik[f'arm_{side}'] = {
            'target': ((0.19 if side == 'l' else -0.19) + T[0] * sw,
                       -0.40 + abs(sw) * gait['arm_lift'] * 2.2,
                       0.03 + T[1] * sw),
            'pole': (-0.4 + (0.1 if side == 'l' else -0.1), -0.85, 0.35 + sw * 0.5),
            'frame': 'chest',
            'hand_orient': q_from_euler_deg(-20 + sw * 25, 0,
                                            -14 if side == 'l' else 14),
        }
    return ik


def locomotion_cycle(gait='walk', direction=(0, 1), weapon=None, stance='stand',
                     duration=None, cycles=None, arm_mode=None, t_offset=0.0,
                     travel_scale=None):
    """Return an evaluator(t01, state) for a seamless locomotion cycle.

    `duration` = clip length; whole number of gait cycles are fitted into it so
    the clip loops seamlessly and playback timeScale syncs movement speed.
    """
    g = dict(GAIT[gait])
    speed_ref = g['speed']
    period = g['period']
    if duration:
        # pick the whole number of cycles whose effective period is closest to
        # the gait's natural cadence (higher cycles = faster cadence)
        best, best_err = 1, 1e9
        for c in range(1, max(2, int(duration / period * 2.5)) + 1):
            err = abs(duration / c - period)
            if err < best_err - 1e-9:
                best, best_err = c, err
        cycles = best
        period = duration / cycles     # effective period inside the clip
    else:
        cycles = int(cycles or 1)
    # geometric fit: the planted foot must stay within leg reach. Reach at the
    # extremes (heel strike / toe-off) is limited by hip drop + ankle rise, so
    # scale the reference speed down if the stance travel would overshoot.
    hip_y = HIP_Joint_Y - g['bob'] + min(0.0, g.get('drop', 0.0))
    ankle_ext = ANKLE_H + 0.045 * g['foot_pitch']
    dy = max(0.1, hip_y - ankle_ext)
    max_half = math.sqrt(max(0.01, LEG_LEN ** 2 - dy ** 2)) * 0.97
    fit_speed = 2 * max_half / (g['duty'] * period)
    speed_ref = min(speed_ref, fit_speed)
    # lateral travel costs reach in X (feet sweep across the body), so scale
    # stride down for strafes the same way the runtime scales playback speed
    tdx = direction[0] / (math.hypot(direction[0], direction[1]) or 1.0)
    speed_ref *= (1.0 - 0.26 * abs(tdx))
    # stance travel distance: A = speed * duty * period (foot spans [-A/2, A/2])
    g['stance_travel'] = speed_ref * g['duty'] * period
    if gait in ('swim', 'crawl', 'ladder', 'prone'):
        g['stance_travel'] = speed_ref * period * 0.5
    # backward walking: longer double support, lower lift
    if direction[1] < -0.5:
        g['duty'] = min(0.7, g['duty'] + 0.05)
        g['lift'] *= 0.8
        g['stance_travel'] *= 0.85

    arm_mode = arm_mode or ('hold' if weapon else 'swing')
    if gait == 'sprint' and weapon:
        arm_mode = 'pump'

    def ev(t01, st: SkeletonState):
        phase = ((t01 * cycles) + t_offset) % 1.0
        gg = g
        if travel_scale is not None:
            gg = dict(g)
            gg['stance_travel'] = g['stance_travel'] * travel_scale(t01)
        feet = _foot_targets(phase, gg, direction)
        ik = {}
        for side in ('l', 'r'):
            ik[f'leg_{side}'] = {'target': feet[side]['target'],
                                 'pole': POLE[f'leg_{side}']}
        ik.update(_arm_targets(phase, g, direction, weapon, arm_mode))
        # finger grip on weapon
        j = finger_grip(1.0) if weapon else hand_open(0.35)
        # --- torso layers ---
        ph4 = math.sin(phase * math.pi * 4)     # 2 bobs per cycle
        bob = -g['bob'] * (0.5 + 0.5 * math.cos(phase * math.pi * 4))
        sway = -g['sway'] * math.cos(phase * math.pi * 4)
        T, L = _travel_frame(direction)
        # pelvis yaw strongest when moving fore/aft, muted when strafing
        yaw = -g['yaw'] * math.sin(phase * math.pi * 2) * (0.35 + 0.65 * abs(T[1]))
        # hips: world offset (sway along L, bob vertical, stance drop) + yaw
        drop = g.get('drop', 0.0)
        hips = (L[0] * sway, drop + bob, L[1] * sway - (0.02 if gait == 'crouch' else 0))
        j['Hips'] = (0, yaw, 0)
        # spine: lean along travel dir + counter yaw + lateral lean into strafe
        lean_f = g['lean'] * T[1]
        lean_l = g['lean'] * 0.35 * T[0]
        j['Spine1'] = (lean_f * 0.45 + 0.8 * ph4, -yaw * 0.35, lean_l * 0.5)
        j['Spine2'] = (lean_f * 0.55 + 1.0 * ph4, -yaw * 0.45, lean_l * 0.6)
        j['Neck'] = (-lean_f * 0.55 - 0.6 * ph4, yaw * 0.3, -lean_l * 0.4)
        j['Head'] = (-lean_f * 0.35, yaw * 0.2, -lean_l * 0.3)
        # shoulder counter-rotation
        j['LeftShoulder'] = (0, 0, 1.5 + 1.0 * ph4)
        j['RightShoulder'] = (0, 0, -1.5 - 1.0 * ph4)
        # foot pitches
        for side, key in (('l', 'LeftFoot'), ('r', 'RightFoot')):
            j[key] = (feet[side]['pitch'], 0, 0)
            j[key.replace('Foot', 'ToeBase')] = (max(0, feet[side]['pitch']) * 0.5, 0, 0)
        if stance == 'crouch':
            j['Spine1'] = (j['Spine1'][0] + 5, j['Spine1'][1], j['Spine1'][2])
            j['Spine2'] = (j['Spine2'][0] + 6, j['Spine2'][1], j['Spine2'][2])
        pose = Pose(j, hips, ik)
        pq = st.apply_pose(pose)
        st.fk()
        from poses_base import solve_ik_all
        solve_ik_all(st, pq)
    # effective ground speed of this baked cycle (root meters/sec at timeScale 1)
    eff_speed = (g['stance_travel'] / (g['duty'] * period) if gait not in
                 ('swim', 'crawl', 'ladder', 'prone') else
                 speed_ref)
    ev.clip_speed = round(eff_speed, 4)
    ev.clip_gait = gait
    ev.clip_cycles = cycles
    ev.clip_period = round(period, 4)
    ev.clip_duty = g['duty']
    ev.clip_stance_travel = round(g['stance_travel'], 4)
    return ev


def swim_cycle(direction=(0, 1), fast=False, weapon=None):
    """Front crawl: body pitched horizontal via Hips rotation, arm strokes."""
    period = 1.1 if fast else 1.5
    T, L = _travel_frame(direction)
    kick_amp = 0.10 if fast else 0.07

    def ev(t01, st):
        ph = t01 % 1.0
        j = {}
        # body horizontal: pitch hips forward, face slightly to the side breathing
        body_pitch = 74
        yaw_to = math.degrees(math.atan2(T[0], T[1])) * 0.5
        j['Hips'] = (body_pitch, yaw_to * 0.4, 0)
        hips = (0, -0.60, 0.18)
        j.update({'Spine1': (-3, 0, 0), 'Spine2': (-5, 0, 0),
                  'Neck': (-8 + 10 * math.sin(ph * math.pi * 2), 18 * math.sin(ph * math.pi * 2), 0),
                  'Head': (-6, 12 * math.sin(ph * math.pi * 2), 0),
                  'LeftShoulder': (0, 0, 8), 'RightShoulder': (0, 0, -8)})
        ik = {}
        # arm stroke: recovery over water, pull underwater
        for side, off in (('l', 0.0), ('r', 0.5)):
            sp = (ph + off) % 1.0
            # hand path in chest frame: circle in sagittal plane
            ang = sp * math.pi * 2
            hx = 0.24 if side == 'l' else -0.24
            # front reach (sp=0) -> catch -> pull back to hip -> recover up
            fwd = math.cos(ang)                 # +1 front, -1 back
            up = math.sin(ang)                  # +1 up(recover), -1 down(pull)
            target = (hx + T[0] * fwd * 0.30, -0.28 + up * 0.22, 0.30 + T[1] * fwd * 0.30)
            ik[f'arm_{side}'] = {
                'target': target,
                'pole': (-0.5 if side == 'l' else -0.7, -0.6 + up * 0.5, 0.5 * fwd),
                'frame': 'chest',
                'hand_orient': q_from_euler_deg(-80 + up * 30, 0,
                                                -30 if side == 'l' else 30),
            }
        # flutter kick: ankles alternate up/down (in body frame -> world after hips pitch)
        for side, off in (('l', 0.0), ('r', 0.5)):
            sp = (ph + off) % 1.0
            k = math.sin(sp * math.pi * 2) * kick_amp
            # legs extend back and slightly up (body frame) — approximate in world:
            ik[f'leg_{side}'] = {
                'target': ((0.10 if side == 'l' else -0.10),
                           0.55 + k, -0.55 - abs(k) * 0.2),
                'pole': (0.1 if side == 'l' else -0.1, 1.0, 0.4),
            }
            j[f'{ "Left" if side=="l" else "Right"}Foot'] = (-30 - k * 40, 0, 0)
        j.update(hand_open(0.8))
        pose = Pose(j, hips, ik)
        pq = st.apply_pose(pose)
        st.fk()
        from poses_base import solve_ik_all
        solve_ik_all(st, pq)
    return ev


def crawl_cycle(direction=(0, 1), knocked_down=True, weapon=None):
    """Knockdown crawl (belly) or prone crawl: alternating arm pull + leg drag."""
    T, L = _travel_frame(direction)
    yaw_to = math.degrees(math.atan2(T[0], T[1])) * 0.5

    def ev(t01, st):
        ph = t01 % 1.0
        j = {}
        j['Hips'] = (70, yaw_to * 0.5, 0)
        hips = (0, -0.82, 0.20)
        j.update({'Spine1': (-6, 4 * math.sin(ph * math.pi * 2), 0),
                  'Spine2': (-8, 6 * math.sin(ph * math.pi * 2), 0),
                  'Neck': (-24, 8 * math.sin(ph * math.pi * 2), 0),
                  'Head': (-10, 0, 0),
                  'LeftShoulder': (0, 0, 6), 'RightShoulder': (0, 0, -6),
                  'LeftFoot': (-30, 0, 0), 'RightFoot': (-30, 0, 0)})
        ik = {}
        # arms: alternate reach-forward + pull
        for side, off in (('l', 0.0), ('r', 0.5)):
            sp = (ph + off) % 1.0
            # chest-frame offsets in prone put the hands ON the ground
            # (prone Spine2 sits ~0.31 m up, world-axes frame)
            if sp < 0.5:      # reach forward
                u = smoothstep(sp / 0.5)
                target = v_lerp((0.20 if side == 'l' else -0.20, -0.21, 0.10),
                                (0.22 if side == 'l' else -0.22, -0.19, 0.46), u)
            else:             # pull back
                u = smoothstep((sp - 0.5) / 0.5)
                target = v_lerp((0.22 if side == 'l' else -0.22, -0.19, 0.46),
                                (0.18 if side == 'l' else -0.18, -0.23, 0.06), u)
            ik[f'arm_{side}'] = {'target': target,
                                 'pole': (-0.4, -0.75, 0.35),
                                 'frame': 'chest',
                                 'hand_orient': q_from_euler_deg(-75, 0,
                                                                 -25 if side == 'l' else 25)}
        # legs: alternate drag/bend
        for side, off in (('l', 0.25), ('r', 0.75)):
            sp = (ph + off) % 1.0
            bend = max(0.0, math.sin(sp * math.pi * 2))
            target = ((0.13 if side == 'l' else -0.13),
                      0.12 + bend * 0.09, -0.62 + bend * 0.22)
            ik[f'leg_{side}'] = {'target': target,
                                 'pole': (0.1 if side == 'l' else -0.1, 0.9, 0.5)}
            j[f'{"Left" if side=="l" else "Right"}Leg'] = (bend * 18, 0, 0)
        j.update(hand_open(0.5))
        pose = Pose(j, hips, ik)
        pq = st.apply_pose(pose)
        st.fk()
        from poses_base import solve_ik_all
        solve_ik_all(st, pq)
    return ev


def ladder_cycle(direction='up', weapon=None):
    """Ladder climb: hand-over-hand + foot rungs."""
    up = direction == 'up'
    sign = 1 if up else -1

    def ev(t01, st):
        ph = t01 % 1.0
        j = {'Hips': (6, 0, 0)}
        hips = (0, -0.10, 0.10)
        j.update({'Spine1': (4, 0, 0), 'Spine2': (5, 0, 0), 'Neck': (-6, 0, 0),
                  'Head': (-4, 0, 0),
                  'LeftShoulder': (0, 0, 6), 'RightShoulder': (0, 0, -6)})
        ik = {}
        for side, off in (('l', 0.0), ('r', 0.5)):
            sp = (ph + off) % 1.0
            # hand reaches up then pulls down to chest height
            if sp < 0.5:
                u = smoothstep(sp / 0.5)
                y = v_lerp(-0.15, 0.30, u) * sign + (-0.15 if not up else 0)
                y = (v_lerp(-0.15, 0.32, u) if up else v_lerp(0.32, -0.15, u))
            else:
                u = smoothstep((sp - 0.5) / 0.5)
                y = (v_lerp(0.32, -0.15, u) if up else v_lerp(-0.15, 0.32, u))
            hx = 0.22 if side == 'l' else -0.22
            ik[f'arm_{side}'] = {'target': (hx, y, 0.34),
                                 'pole': (-0.5 + (0.15 if side == 'l' else -0.15),
                                          -0.6, -0.3),
                                 'frame': 'chest',
                                 'hand_orient': q_from_euler_deg(-90, 0,
                                                                 -20 if side == 'l' else 20)}
            # feet on rungs alternate
            fy = (0.02 if ((sp < 0.5) == (side == 'l')) else 0.24) * sign
            ik[f'leg_{side}'] = {'target': ((0.13 if side == 'l' else -0.13),
                                            ANKLE_H + fy + 0.15, 0.30),
                                 'pole': (0.1 if side == 'l' else -0.1, 0.3, 1.0)}
            j[f'{"Left" if side=="l" else "Right"}Foot'] = (-15, 0, 0)
        j.update(finger_grip(0.9) if not weapon else finger_grip(1.0))
        pose = Pose(j, hips, ik)
        pq = st.apply_pose(pose)
        st.fk()
        from poses_base import solve_ik_all
        solve_ik_all(st, pq)
    return ev
