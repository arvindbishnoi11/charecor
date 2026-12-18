"""Unit tests for anim_core: FK rest match, authoring conversion, IK reach, baking."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_core import (Rig, SkeletonState, Pose, PoseQuat, bake_clip, BONE_SHORT,
                       q_from_euler_deg, q_rotate, q_mul, q_conj, q_norm, v_len,
                       v_sub, v_add, v_norm, pose_to_quat, lerp_pose, MASK_UPPER,
                       MASK_LOWER, MASK_FULL)

rig = Rig()
failures = []


def check(name, cond, detail=''):
    tag = 'PASS' if cond else 'FAIL'
    print(f'[{tag}] {name} {detail}')
    if not cond:
        failures.append(name)


# 1. rest FK matches rest world positions
st = SkeletonState(rig)
st.apply_delta_quats(PoseQuat())
st.fk()
max_err = 0.0
for b in BONE_SHORT:
    e = v_len(v_sub(st.world_p[b], rig.rest_world_p[b]))
    max_err = max(max_err, e)
check('FK rest matches rest world positions', max_err < 1e-4, f'max_err={max_err:.6f}')

# 2. authoring conversion: zero delta -> rest local
lq = rig.local_from_delta('Spine', (0, 0, 0))
err = max(abs(a - b) for a, b in zip(lq, rig.rest_local_q['Spine']))
check('zero delta == rest local', err < 1e-6, f'err={err:.2e}')

# 3. authoring: +90deg pitch on Spine should pitch the REST spine dir by +90 about X
lq = rig.local_from_delta('Spine', (90, 0, 0))
st = SkeletonState(rig)
st.local_q['Spine'] = lq
st.fk()
ydir = q_rotate(st.world_q['Spine'], (0, 1, 0))
rest_dir = rig.rest_world_q['Spine']
from anim_core import q_from_axis_angle
expected = q_rotate(q_from_axis_angle((1, 0, 0), math.radians(90)),
                    q_rotate(rest_dir, (0, 1, 0)))
check('+90 rx pitches Spine world +Y by +90 about X',
      v_len(v_sub(ydir, expected)) < 1e-3,
      f'ydir=({ydir[0]:.3f},{ydir[1]:.3f},{ydir[2]:.3f})')

# 4. authoring: +90 yaw on Head should rotate face (+Z) toward +X (character's left)
lq = rig.local_from_delta('Head', (0, 90, 0))
st = SkeletonState(rig)
st.local_q['Head'] = lq
st.fk()
zdir = q_rotate(st.world_q['Head'], (0, 0, 1))
check('+90 ry yaws Head face (+Z) toward +X (character left)',
      abs(zdir[0] - 1.0) < 1e-3, f'zdir=({zdir[0]:.3f},{zdir[1]:.3f},{zdir[2]:.3f})')

# 5. leg IK reach: place left ankle at a walk-like target
target = v_add(rig.rest_world_p['LeftUpLeg'], (0.02, -0.75, 0.18))
st = SkeletonState(rig)
st.apply_delta_quats(PoseQuat())
st.fk()
st.solve_ik('leg_l', target, pole=(0.0, 0.2, 1.0))
err = v_len(v_sub(st.world_p['LeftFoot'], target))
knee_fwd = st.world_p['LeftLeg'][2] - rig.rest_world_p['LeftUpLeg'][2]
check('leg IK reaches target', err < 0.005, f'err={err:.4f}')
check('knee points forward (+Z)', knee_fwd > 0.1, f'knee_z_offset={knee_fwd:.3f}')
# leg must not be over-extended beyond bone lengths
hip = st.world_p['LeftUpLeg']; knee = st.world_p['LeftLeg']; ankle = st.world_p['LeftFoot']
l1 = v_len(v_sub(knee, hip)); l2 = v_len(v_sub(ankle, knee))
check('bone lengths preserved under IK',
      abs(l1 - rig.bone_len['LeftUpLeg']) < 1e-3 and abs(l2 - rig.bone_len['LeftLeg']) < 1e-3,
      f'l1={l1:.4f} l2={l2:.4f}')

# 6. arm IK reach (chest frame)
st = SkeletonState(rig)
st.apply_delta_quats(PoseQuat())
st.fk()
st.solve_ik('arm_r', (-0.18, -0.05, 0.35), pole=(-0.4, -0.5, -0.3), frame='chest')
target_w = v_add(st.world_p['Spine2'], (-0.18, -0.05, 0.35))
err = v_len(v_sub(st.world_p['RightHand'], target_w))
check('arm IK reaches chest-relative target', err < 0.005, f'err={err:.4f}')

# 7. bake a trivial clip
frames = bake_clip(rig, lambda t, s: s.apply_delta_quats(PoseQuat()), 'test', 1.0, loop=True)
check('bake_clip produces 31 frames @30fps for 1s',
      len(frames) == 31, f'frames={len(frames)}')
check('frame times uniform & exact', frames[0][0] == 0.0 and abs(frames[-1][0] - 1.0) < 1e-9,
      f'first={frames[0][0]} last={frames[-1][0]}')

# 8. pose interpolation endpoints
p0 = Pose({'Spine': (0, 0, 0)})
p1 = Pose({'Spine': (30, 0, 0)})
mid = lerp_pose(p0, p1, 0.5)
end = lerp_pose(p0, p1, 1.0)
d_mid = abs(q_rotate(mid.joints['Spine'], (0, 1, 0))[2] - math.sin(math.radians(15)))
check('lerp midpoint ~15deg', d_mid < 0.01, f'err={d_mid:.4f}')

# 9. hierarchy order covers all bones
st = SkeletonState(rig)
order = st._hierarchy_order()
check('hierarchy order complete', sorted(order) == sorted(BONE_SHORT), f'{len(order)} bones')

# 10. masks valid
check('masks reference valid bones',
      all(b in BONE_SHORT for b in MASK_UPPER + MASK_LOWER + MASK_FULL))

print()
if failures:
    print('FAILURES:', failures)
    sys.exit(1)
print('ALL ANIM_CORE TESTS PASSED')
