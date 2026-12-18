"""Original motion curves in stage meters, Blender axes (+X anatomical left, -Y forward)."""
from math import sin, cos, pi, radians, sqrt, atan2
from mathutils import Vector, Quaternion, Euler

TAU = 2*pi
V = Vector
F = V((0,-1,0))
U = V((0,0,1))
DIRS = ('Forward','Backward','Left','Right','Forward_Left','Forward_Right','Backward_Left','Backward_Right')

def smooth(x):
    x = min(1,max(0,x))
    return x*x*(3-2*x)

def bell(u, start, peak, stop):
    return smooth((u-start)/(peak-start))*(1-smooth((u-peak)/(stop-peak)))

def mix(a,b,t): return a+(b-a)*t

def direction(name):
    return V((('Left' in name)-('Right' in name), ('Backward' in name)-('Forward' in name), 0)).normalized()

class Rig:
    def __init__(self, arm):
        self.arm = arm
        self.b = {p.name.split(':')[-1]:p for p in arm.pose.bones}
        self.world = arm.matrix_world.copy()
        self.inv = self.world.inverted()
        self.axes = self.world.to_quaternion()
        self.rest = {n:self.world @ p.bone.head_local for n,p in self.b.items()}
        self.rest_q = {n:self.axes @ p.bone.matrix_local.to_quaternion() for n,p in self.b.items()}
        self.local = {n:p.parent.bone.matrix_local.inverted() @ p.bone.matrix_local if p.parent else p.bone.matrix_local.copy() for n,p in self.b.items()}
        self.floor = 0

    def build(self, shift, root, chest, neck, hands, feet, curls, arm_poles=None, foot_rot=None):
        """Analytical two-bone IK. Compose world poses in parent order, then solve local bases."""
        mats = {}
        for p in self.b.values():
            p.rotation_mode = 'QUATERNION'
            p.rotation_quaternion = Quaternion()
            p.location = (0,0,0)
        def evaluate(n):
            p = self.b[n]
            parent = p.parent.name.split(':')[-1] if p.parent else None
            return (mats.get(parent) if parent in mats else evaluate(parent) if parent else self.world) @ self.local[n]
        def base(n): return evaluate(n)
        def apply(n, world_q=None, pos=None):
            m = base(n)
            q = m.to_quaternion()
            p = self.b[n]
            if world_q is not None: p.rotation_quaternion = q.inverted() @ world_q
            if pos is not None: p.location = m.inverted() @ pos
            mats[n] = m @ p.matrix_basis
            return mats[n]
        def rot(n, angles):
            m = base(n)
            apply(n, Euler(angles,'XYZ').to_quaternion() @ m.to_quaternion())
        def align(n, child, goal):
            m = base(n)
            local_offset = self.local[child].translation
            axis = (m.to_3x3() @ local_offset).normalized()
            aim = (goal-m.translation).normalized()
            return apply(n, axis.rotation_difference(aim) @ m.to_quaternion())
        def chain(upper, lower, end, goal, pole):
            origin = base(upper).translation
            a = (self.rest[lower]-self.rest[upper]).length
            b = (self.rest[end]-self.rest[lower]).length
            ray = goal-origin
            d = max(abs(a-b)+.001,min(a+b-.004,ray.length))
            axis = ray.normalized()
            tangent = (pole-axis*pole.dot(axis)).normalized()
            proj = (a*a-b*b+d*d)/(2*d)
            joint = origin + axis*proj + tangent*sqrt(max(0,a*a-proj*proj))
            align(upper,lower,joint)
            align(lower,end,origin+axis*d)
        apply('Hips', Euler(root,'XYZ').to_quaternion() @ self.rest_q['Hips'], self.rest['Hips']+shift)
        for n, w in [('Spine',.23),('Spine1',.32),('Spine2',.45)]: rot(n, tuple(k*w for k in chest))
        rot('Neck',tuple(k*.32 for k in neck)); rot('Head',tuple(k*.68 for k in neck))
        for i, side in enumerate(('Left','Right')):
            s = 1-2*i
            target = V(hands[i]); ankle = V(feet[i]); curl = curls[i]
            rot(side+'Shoulder',((1.16-target.z)*.05, s*(target.z-1.14)*.22, s*(-target.y-.1)*.09))
            chain(side+'Arm',side+'ForeArm',side+'Hand',target,V(arm_poles[i]) if arm_poles else V((s*.72,.38,-.55)))
            hand = side+'Hand'; parent = mats[side+'ForeArm']
            wrist = base(hand).translation
            hand_dir = (wrist-parent.translation).normalized()
            rest_dir = (self.rest[side+'HandMiddle1']-self.rest[hand]).normalized()
            apply(hand, rest_dir.rotation_difference(hand_dir) @ self.rest_q[hand])
            for finger, scale in [('Index',.82),('Middle',1),('Ring',1.12),('Pinky',1.19),('Thumb',.45)]:
                for k in range(1,4):
                    n = f'{hand}{finger}{k}'; p = self.b.get(n)
                    if not p: continue
                    m = base(n)
                    # Flex toward the palm, in a transverse axis defined by the rest hand.
                    local_axis = self.rest_q[n].inverted() @ V((0,1,0)) * -s
                    apply(n, m.to_quaternion() @ Quaternion(local_axis, curl*scale*(.82 if k==3 else 1)))
            chain(side+'UpLeg',side+'Leg',side+'Foot',ankle,V((s*.16,-1,.04)))
            pitch, yaw = foot_rot[i] if foot_rot else (0,0)
            apply(side+'Foot', Euler((pitch,0,yaw),'XYZ').to_quaternion() @ self.rest_q[side+'Foot'])
            rot(side+'ToeBase',(-min(.13,max(0,pitch)*.32),0,0))
        return mats


def spec(i,n):
    if 1 <= i <= 5: return (3.0 + (i%3)*.4, True,0)
    if 6 <= i <= 10: return (1.8 if i<10 else 2.4,False,0)
    if 11 <= i <= 18: return (1.16,True,1.09 if 'Forward' not in n else 1.24 if ('Left' in n or 'Right' in n) else 1.35)
    if 19 <= i <= 24: return ({45:.67,90:.9,180:1.3}[int(n.split('_')[-1])],False,0)
    if i==25: return (.63,False,0)
    if 26 <= i <= 33: return (.8,True,3.18 if i==26 else 2.72 if i in (30,31) else 2.34)
    if 34 <= i <= 36: return (.68,True,4.45 if i==34 else 4.16)
    if 37 <= i <= 40: return (.8,False,0)
    if 41 <= i <= 54: return ([.43,.73,.85,.83,.8,.8,.8,.76,.75,.65,1.32,1.48,.57,.85][i-41],i in (43,52),0)
    if i in (56,57): return (.67,False,0)
    if i==58: return (3,True,0)
    if 59 <= i <= 66: return (1.1,True,.93 if 'Backward' not in n else .75)
    if i in (67,68,69,70): return ({67:.85,68:.85,69:1.9,70:.68}[i],i==69,0)
    if i in (83,95,120,121,122,123,124,125,126): return ((1.6 if i in (83,95,121) else .52 if i<123 else 1.48),i in (83,95,121),0)
    if i in (108,109,117): return (.48,False,0)
    if 167<=i<=171: return ([.9,.63,1.3,.84,.61][i-167],i==169,0)
    if 179<=i<=182: return (.73,False,0)
    if i in (257,260,262,263,265): return ({257:4,260:2,262:3.4,263:4.2,265:3.1}[i],i==257,0)


def motion(rig,i,n,u,duration,speed):
    p = TAU*u
    b = sin(p)
    shift = V((.012*b,0,-.024+.008*cos(p)))
    root = (0, .016*b, .014*b)
    chest = (.018*cos(p),-.013*b,-.017*b)
    neck = (-.014*cos(p),0,.035*sin(p))
    hands = [V((s*(.255+.009*cos(p)), -.038+.013*b, .935+.015*cos(p))) for s in (1,-1)]
    feet = [rig.rest[s+'Foot'].copy() for s in ('Left','Right')]
    pitch = [(0,0),(0,0)]; curls = [.19,.22]
    crouch = 0
    if i==2:
        shift.z += .013*b; chest = (-.043*b,0,0); neck=(.031*b,0,0)
        for h in hands: h.x *= 1+.036*b; h.z+=.012*b
    elif i in (3,257):
        w = .64 + .26*cos(p)
        shift.x += .076*w; shift.z -= .021*w; chest = (-.016,.082*w,-.12*w)
        neck = (.03,-.06*w,.23*w); hands[0].z += .038*w; hands[1].y += .08*w
        if i==257: hands[0].y -= .18*w; hands[0].z += .16*w; neck=(.06*b,-.04,.18*cos(p))
    elif i in (4,5,10):
        w = 1 if i!=10 else bell(u,.06,.42,.96)
        shift.y -= .033*w; shift.z -= .037*w; root=(.06*w,.02,-.14*w)
        chest=(.04*w,-.05*w,.18*w); neck=(-.02,.02,-.16*b*w)
        hands[0] = hands[0].lerp(V((.14,-.25,1.21 if i!=10 else 1.32)),w)
        hands[1] = hands[1].lerp(V((-.14,-.20,1.18 if i!=10 else 1.36)),w)
        curls=[.45*w,.53*w]
        if i==5: hands[0].y -= .12; hands[1].z += .08
        if i==10: neck=(.49*w,0,-.21*w); curls=[.34*w,.66*w]
    elif 6<=i<=9:
        w=bell(u,.07,.52,.95)
        yaw={6:.8,7:-.8}.get(i,0)*w; nod={8:-.58,9:.58}.get(i,0)*w
        neck=(nod,.04*w,yaw); chest=(nod*.17,-.045*w,yaw*.24); shift.x+=.035*yaw
    if 56<=i<=70:
        crouch = smooth(u) if i==56 else 1-smooth(u) if i==57 else 1
        shift.z -= .30*crouch; shift.y += .145*crouch
        chest=(.33*crouch,-.025*b,-.04*b); neck=(-.20*crouch,.01,.04*b)
        hands=[h+V((0,-.13*crouch,-.21*crouch)) for h in hands]
    is_gait = 11<=i<=18 or 26<=i<=36 or 59<=i<=66
    if is_gait or i in (25,37,38,39,40):
        d = direction(n) if is_gait else F
        gait = 0 if i<=25 or crouch else 1 if i<=33 else 2
        gain = 1
        if i in (25,37,38,39,40):
            gain = 1-smooth(u) if i in (25,38) else smooth(u) if i==37 else 1
            gait = 2 if i in (37,38) else mix(1,2,smooth(u) if i==39 else 1-smooth(u)) if i!=25 else 0
            speed = (1.35 if i==25 else 4.25) * gain
        duty = mix(.63,.41,gait/2)+.05*crouch
        span = speed*duration*duty
        shift.x += (-.035 if gait else -.022)*b*gain
        shift.z += (-.035 - (.022+.009*gait)*cos(2*p))*gain
        shift += d*(.023+.022*gait)*gain
        root = (.065*gait, .054*b*gain, .10*b*gain)
        chest = ((.10+.135*gait)*-d.y+.29*crouch, -.07*b-.09*d.x, -.18*b*gain)
        neck=(-chest[0]*.59,.034*b,.07*b)
        for j,s in enumerate((1,-1)):
            k=(u+j*.5)%1
            riding = k>=duty
            if riding:
                a=(k-duty)/(1-duty)
                # Cubic Hermite endpoints preserve stance velocity at toe-off / touchdown.
                along = span*(smooth(a)-.5) - speed*duration*(1-duty)*(2*a**3-3*a*a+a)
                lift = (.095+.038*gait-.05*crouch)*sin(pi*a)**1.45*gain
                toe = (.38+.1*gait)*sin(TAU*a)*gain
            else:
                along = span*(.5-k/duty); lift=toe=0
            toward = abs(d.x)*smooth(abs(along)*3)
            feet[j] += d*along + V((s*(.045*abs(d.x)+.045*toward)*gain,0,lift))
            # At near-contact the pitch must not drive the toe or heel through the floor.
            toe = max(-lift*5.2,min(lift*4,toe))
            pitch[j]=(toe,-.19*d.x+s*.08)
            if not riding:
                hip=rig.rest[('Left' if j==0 else 'Right')+'UpLeg']+shift
                dx,dy=feet[j].x-hip.x,feet[j].y-hip.y
                max_z=sqrt(max(.22,.865**2-dx*dx-dy*dy))
                shift.z-=max(0,hip.z-feet[j].z-max_z)
            hands[j].y += (-.205-.08*gait)*sin(p+j*pi-.35)*gain*max(.48,abs(d.y))-.10*gait
            hands[j].z += (.02+.16*gait+.04*crouch)*(.58+.42*cos(p+j*pi))*gain
            hands[j].x += s*(.042+.023*gait)*gain
            curls[j] = .25+.11*gait
    if 19<=i<=24 or i in (67,68):
        a = radians(int(n.split('_')[-1]) if i<=24 else 45)*(1 if 'Left' in n else -1)
        count = 4 if abs(a)>2 else 2
        turn = a*smooth(u); root=(0,.038*sin(p*count),turn); chest=(.1*crouch,.03*sin(p),.16*sin(p)*(1 if a>0 else -1)); neck=(0,0,.24*sin(pi*u)*(1 if a>0 else -1))
        for j,s in enumerate((1,-1)):
            angle=0; lift=0
            for step in range(count):
                if (step+(a<0))%2 != j: continue
                t=min(1,max(0,u*count-step))
                angle=mix(angle,a*min(1,(step+1.7)/count),smooth(t)); lift+=.105*sin(pi*t)**2
            feet[j]=Quaternion(U,angle)@feet[j]+U*lift
            pitch[j]=(0,angle)
            hands[j]=Quaternion(U,turn)@hands[j]
        shift.z-=.038*sin(pi*u)
    if 41<=i<=54:
        if i in (41,53,54):
            w=bell(u,0,.37 if i==41 else .24,1)
            depth={41:.22,53:.14,54:.34}[i]
            shift.z-=depth*w; shift.y+=depth*.61*w; chest=(depth*2*w,0,.13*w); neck=(-.33*w,0,0)
            for j,s in enumerate((1,-1)):
                hands[j]+=V((s*.08*w,(-.23 if i!=41 else .16)*w,-depth*.76*w))
        else:
            w = sin(pi*u)**1.5 if i in (42,44,45,46,47,48,49) else .6+.35*cos(p) if i in (43,52) else .33+.66*smooth(u)
            d=direction(n) if 44<=i<=47 else F if i in (48,49) else V((0,0,0))
            shift.z += (.17 if i in (43,50,51,52) else .32)*w
            shift += d*.09*w; root = (.12*w,-.17*d.x*w,.1*b*w)
            chest=(.15*w-.17*d.y*w,.13*b*w,.15*b*w); neck=(-.14*w,.04*b,0)
            for j,s in enumerate((1,-1)):
                scissors=.12*s*(.5+.5*cos(p))*w
                feet[j]+=d*(.18*w+scissors)+V((s*(.095 if i>=50 else .02)*w, .14*w-scissors, (.28+.12*j+.06*b*s)*w))
                hands[j]+=V((s*(.31 if i>=50 else .115)*w,(-.25+scissors)*w, (.38 if i in (48,49) else .53)*w))
                pitch[j]=(.39*w+.13*b*s*w, s*.17*w)
    if i in (69,70,83,95,108,109,117,120,121,122,123,124,125,126):
        aim = smooth(u) if i==120 else 1-smooth(u) if i==122 else .64 if i==83 else .77 if i==95 else .72 if i==108 else .94
        kick=bell(u,.12,.24,.78) if i in (70,108,109,117) else 0
        nod={123:-.48,124:.45}.get(i,0)*bell(u,.05,.51,.95)
        yaw={125:.55,126:-.55}.get(i,0)*bell(u,.05,.51,.95)
        neck=(nod,-.03,yaw*.78); chest=(.12*crouch+nod*.5-.12*kick,0,-.13*aim+yaw*.64)
        for j,s in enumerate((1,-1)):
            pistol=i in (95,117)
            target=V(((.1 if pistol else -.058) if j==0 else -.12,(-.39 if j==0 or pistol else -.24)*aim+.074*kick,(1.17 if i==108 else 1.40 if i==109 else 1.31)-.26*crouch+(-nod)*.38+.08*kick+(0 if j==0 else .025)))
            target=Quaternion(U,yaw)@target; hands[j]=hands[j].lerp(target,aim); curls[j]=.28+.27*aim
    if 167<=i<=171:
        reach=bell(u,0,.46,.96)
        left=V((.11,-.26,1.15)); right=V((-.075,-.27,1.18))
        if i==167:
            right=V((-.12,-.22,1.16)).lerp(V((-.30,.105,.96)),reach); left=hands[0].lerp(left,smooth(u))
        if i==168: left.z+=.065*smooth(u); right.y-=.095*reach; right.z+=.068*reach
        if i==169: right.x+=.084*cos(p); right.z+=.035*b; left.y+=.027*cos(p)
        if i in (170,171):
            left=left.lerp(hands[0],smooth(u)); right=right.lerp(V((-.29,.06,.94)) if i==171 else hands[1],smooth(u))
        hands=[left,right]; neck=(.26 if i<=169 else .26*(1-smooth(u)),.04,.10*b); chest=(.11,.015,-.07+.041*b); curls=[.46,.52]
    if 179<=i<=182:
        w=bell(u,.02,.18,.87); d={179:V((0,1,0)),180:F,181:V((-1,0,0)),182:V((1,0,0))}[i]
        shift+=d*.125*w; shift.z-=.12*w; root=(d.y*-.24*w,d.x*.18*w,-d.x*.1*w)
        chest=(d.y*-.26*w,d.x*.29*w,.24*w); neck=(d.y*-.14*w,d.x*.29*w,-.26*w)
        for j,s in enumerate((1,-1)): hands[j]+=V((s*.12*w,-d.y*.24*w,.24*w)); curls[j]+=.33*w
    if i in (260,262,263,265):
        w=bell(u,.08,.34,.94); shift.x+=.055*w; shift.z-=.052*w; neck=(.1*w,0,.17*w)
        if i==260: hands[1]=hands[1].lerp(V((-.20,-.28,1.52)),w); curls[1]=.71*w; chest=(.07*w,0,-.19*w)
        if i==262:
            hands[1]=hands[1].lerp(V((-.43,-.17,1.90)),w); curls[1]=.58*w; chest=(-.14*w,.10*w,.27*w); neck=(-.15*w,-.04,-.18*w)
        if i==263:
            rise=bell(u,.13,.39,.72); punch=rise*(.69+.31*cos(TAU*(u-.4)*3))
            shift.z+=.16*rise; shift.y-=.055*rise; chest=(-.18*punch,.09*b*w,.26*b*w); neck=(-.26*punch,0,.14*b*w)
            for j,s in enumerate((1,-1)):
                hands[j]=hands[j].lerp(V((s*(.34+.12*b),-.08,1.97-.24*j)),punch); feet[j]+=V((s*.07*w,0,.15*rise)); curls[j]=.67*w
        if i==265:
            neck=(.54*w,-.16*w,.2*w); chest=(.33*w,0,-.13*w); shift.z-=.11*w
            hands[0]=hands[0].lerp(V((.12,-.21,1.03)),w); hands[1]=hands[1].lerp(V((-.21,-.25,1.04)),w)
    return rig.build(shift,root,chest,neck,hands,feet,curls,foot_rot=pitch)
