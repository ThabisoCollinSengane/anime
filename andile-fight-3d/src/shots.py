"""The fight: 12 shots, 24 fps. Each shot keys both rigs, the camera and its FX on its own block of
scene frames (shot index * 200) so motion blur never bleeds across a cut."""
import math, random, numpy as np, bpy
from mathutils import Vector
import anim as A
from anim import Clip, axis, blend, ss, curve
FPS, BLOCK = 24, 200
SHOTS = [('S01', 77), ('S02', 53), ('S03', 53), ('S04', 41), ('S05', 43), ('S06', 48), ('S07', 36), ('S08', 46), ('S09', 40), ('S10', 62), ('S11', 48), ('S12', 104)]
START = {}; _t = 0
for n_, d_ in SHOTS: START[n_] = _t; _t += d_
TOTAL = _t
V = lambda *a: np.array(a, float); deg = math.radians
# impacts drive flash / shake / sound: (shot, local frame, strength, kind)
HITS = [('S05', 19, .5, 'whoosh'), ('S06', 9, .7, 'hit'), ('S06', 21, .8, 'hit'), ('S06', 34, .9, 'hit'), ('S07', 9, 1.3, 'crit'), ('S08', 9, 1.2, 'crit'), ('S09', 7, .5, 'wave'), ('S10', 33, 1.5, 'crit'), ('S11', 21, 1.6, 'slam')]
def locate(fr):
    for n, d in SHOTS:
        if fr < START[n]+d: return n, fr-START[n]
def base(n): return [s for s, _ in SHOTS].index(n)*BLOCK+10

class Film:
    def __init__(self):
        self.a, self.b = A.Rig(bpy.data.objects['Andile']), A.Rig(bpy.data.objects['Bouncer'])
        self.cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); s = bpy.context.scene; s.collection.objects.link(self.cam); s.camera = self.cam
        self.cam.rotation_mode = 'QUATERNION'; self.cam.data.clip_end = 20000; self.cam.data.clip_start = .03; self.q = None; self.fx = []; self.track = {}
    def camera(self, fr, loc, look, lens, roll=0., focus=None, fstop=4.):
        q = (Vector(look)-Vector(loc)).to_track_quat('-Z', 'Y'); q = q @ Vector((0, 0, 1)).rotation_difference(Vector((0, 0, 1))); import mathutils; q = q @ mathutils.Quaternion((0, 0, 1), deg(roll))
        if self.q and self.q.dot(q) < 0: q = -q
        self.q = q.copy(); c = self.cam; c.location = loc; c.rotation_quaternion = q; c.data.lens = lens
        for p in ('location', 'rotation_quaternion'): c.keyframe_insert(p, frame=fr)
        c.data.keyframe_insert('lens', frame=fr); d = c.data.dof; d.use_dof = True; d.focus_distance = float(np.linalg.norm(V(*loc)-V(*(focus if focus is not None else look)))); d.aperture_fstop = fstop
        d.keyframe_insert('focus_distance', frame=fr); d.keyframe_insert('aperture_fstop', frame=fr)
    def shake(self, shot, i):
        o = np.zeros(3); r = 0
        for (s, h, amp, k) in HITS:
            if s == shot and i >= h: e = amp*math.exp(-(i-h)/4.5); o += V(math.sin(i*5.1+1), math.sin(i*6.7), math.sin(i*7.9+2))*.055*e; r += math.sin(i*4.3)*1.4*e
        return o+V(math.sin(i*.21), math.sin(i*.17+1), math.sin(i*.26+2))*.010, r
    def key(self, shot, i, pa, pb, fa=None, fb=None):
        fr = base(shot)+i; A.key(self.a, pa, fr, fa or {}); A.key(self.b, pb, fr, fb or {})
        P, Q = pa.fk(), pb.fk(); self.track[(shot, i)] = {'aRH': P['RightHand'], 'aLH': P['LeftHand'], 'aLF': P['LeftFoot'], 'aRF': P['RightFoot'], 'aH': P['Head'], 'aHip': P['Hips'], 'bH': Q['Head'], 'bHip': Q['Hips'], 'bRH': Q['RightHand'], 'bHD': pb.D['Head'], 'bChest': Q['Spine2'], 'aChest': P['Spine2']}
    def run(self):
        for n, d in SHOTS:
            self.q = None; f = getattr(self, n)(); self.a.lastq = {}; self.b.lastq = {}
            for i in range(-1, d+1): f(i)
        self.shades()
        for r in (self.a, self.b):   # linear skinning on tops: dual-quaternion puffs the shoulders up when the arms hang
            for o in r.o.children:
                if o.type == 'MESH' and any(k in o.name for k in ('jacket', 'hoodie', 'lapel', 'buttons', 'tee', 'vest', 'sec', 'tie', 'string', 'hood', 'body')):
                    for m in o.modifiers:
                        if m.type == 'ARMATURE': m.use_deform_preserve_volume = False

    # ---- helpers ----
    def fists(self, p, a=1.): return p.fist('Left', a).fist('Right', a)
    def flinch(self, p, w, d, twist=0.):
        """additive recoil: spine and head bend along world direction d"""
        ax = np.cross([0, 0, 1.], d); 
        for b, k in (('Spine', .30), ('Spine1', .30), ('Neck', .35), ('Head', .55)): p.rot(b, axis(ax, w*k))
        if twist: p.rot('Spine1', axis([0, 0, 1.], twist*w)); p.rot('Head', axis([0, 0, 1.], twist*w*1.2))
        return p
    def imp(self, i, h, up=1.5, down=7.): return 0. if i < h else (i-h+1)/up if i-h+1 < up else math.exp(-(i-h+1-up)/down)
    def relax(self, p, a=12):
        """drop the collarbones without moving the hang of the arms"""
        ax = p.D['Spine2']@V(0, 1, 0)
        for s, sg in (('Left', 1), ('Right', -1)): p.rot(s+'Shoulder', axis(ax, deg(a*sg))); p.rot(s+'Arm', axis(ax, -deg(a*sg)))
        return p
    def stand(self, rig, face, at, i, amp=1.):
        c = Clip(rig, '82_08', 40, face, at); p = c.pose(40+i*.8); return p
    def burst(self, shot, h, org, n, v, spread=1., g=9.8, life=40, size=.012, seed=1, vec=(0, 0, 1), mist=0, col='water', ring=False, speed=1.):
        self.fx.append(dict(shot=shot, h=h, org=V(*org), n=n, v=v, spread=spread, g=g, life=life, size=size, seed=seed, vec=V(*vec), mist=mist, col=col, ring=ring, speed=speed))

    # ---- S01: over the waves to the pier ----
    def S01(self):
        ga = Clip(self.a, '82_08', 40, 0, (-1.9, 0)); gb = Clip(self.b, '82_08', 40, math.pi, (2.2, 0))
        def f(i):
            t = i/76; e = ss(-.15, 1.05, t); self.key('S01', i, ga.pose(40+i).floor(), gb.pose(60+i).floor())
            L = V(64, -118, -1.6)*(1-e)+V(6, -15, 2.6)*e+V(0, 0, 7.5*math.sin(math.pi*min(1, e*1.0))); T = V(-14, 60, 7)*(1-e)+V(-1.5, 6, 1.6)*e
            self.camera(base('S01')+i, L, T, 27+6*e, 5*(1-e)-1.5, fstop=22)
        return f
    # ---- S02: the Bouncer walks in, low angle ----
    def S02(self):
        w = Clip(self.b, '08_01', 40, math.pi, (4.6, .1)); st = Clip(self.a, '82_08', 40, 0, (-3.2, 0))
        def f(i):
            p = w.pose(40+i*3.1); self.fists(p, .85); p.rot('Head', axis([0, 1, 0], deg(-7))); p.floor(); self.key('S02', i, st.pose(40), p, {}, dict(angry=.9, yell=.42*ss(20, 23, i)*(1-ss(40, 44, i))*(.55+.45*math.sin(i*1.5))))
            h = p.fk()['Hips']; o, r = self.shake('S02', i); e = i/52
            self.camera(base('S02')+i, V(h[0]-2.45+.5*e, -1.05, .34+.62*e)+o, V(h[0], .02, 1.22+.36*e), 27+9*e, -5+2*e, h+V(-.1, 0, .6), 3.2)
        return f
    # ---- S03: Andile lifts his eyes ----
    def S03(self):
        st = Clip(self.a, '82_08', 40, 0, (-1.9, 0)); sb = Clip(self.b, '82_08', 40, math.pi, (2.2, 0))
        def f(i):
            p = self.relax(st.pose(40+i*.6), 10); k = 1-ss(6, 19, i); p.rot('Neck', axis([0, 1, 0], deg(13)*k+deg(2))); p.rot('Head', axis([0, 1, 0], deg(19)*k)); p.rot('Head', axis([0, 0, 1], deg(-9))); p.floor()
            self.key('S03', i, p, sb.pose(40), dict(blink=1-ss(12, 17, i), angry=.35+.65*ss(18, 26, i), squint=.5*ss(20, 28, i), smirk=.75*ss(36, 43, i), yell=.30*ss(25, 27, i)*(1-ss(38, 41, i))*(.5+.5*math.sin(i*1.7))), {})
            h = p.fk()['Head']; e = i/52; o, r = self.shake('S03', i)
            self.camera(base('S03')+i, h+V(.98-.22*e, -.50+.10*e, -.05+.03*e)+o*.4, h+V(0, .02, .075), 52+6*e, 3-3*e, h+V(.08, -.04, .08), 1.8)
        return f
    # ---- S04: wide profile; guards up, the Bouncer charges ----
    def S04(self):
        ga = Clip(self.a, '17_10', 385, 0, (-1.7, 0)); gb = Clip(self.b, '17_10', 560, math.pi, (2.5, 0)); sa = Clip(self.a, '82_08', 40, 0, (-1.7, 0)); sb = Clip(self.b, '82_08', 40, math.pi, (2.5, 0)); rn = Clip(self.b, '141_14', 100, math.pi, (2.5, 0))
        def f(i):
            u = ss(4, 14, i); pa = blend(sa.pose(40+i), ga.pose(381+i*.9), u); pb = blend(sb.pose(40+i), gb.pose(560+i*3.2), ss(1, 10, i)); self.fists(pa); self.fists(pb)
            c = ss(18, 42, i); pb.shift([-1.75*c, 0, 0]); pb.rot('Spine', axis([0, 1, 0], -deg(15)*ss(16, 24, i)))
            self.key('S04', i, pa.floor(), pb.floor(), dict(angry=1, squint=.3), dict(angry=1, yell=ss(17, 22, i))); e = i/40; o, r = self.shake('S04', i)
            self.camera(base('S04')+i, V(.35-.25*e, -4.15+.55*e, .62)+o, V(.32-.25*e, 0, 1.28), 21+3*e, 2.5-3*e, V(.2, 0, 1), 8)
        return f
    # ---- S05: haymaker, duck ----
    def S05(self):
        D = curve([(-1, 214), (8, 222), (18, 250), (22, 259), (44, 280)])
        ca = Clip(self.a, '77_09', 216, 0, (-.72, 0)); cb = Clip(self.b, '02_05', 93, math.pi, (.62, .05))
        def f(i):
            w = ss(0, 7, i)*(1-ss(29, 41, i)); tw = float(np.interp(i, [0, 9, 13, 18, 23, 29, 42], [0, -38, -40, 6, 48, 50, 0]))   # wind up, whip through, get pulled round by the miss
            pb = cb.pose(90+i*.25); pb.rot('Hips', axis([0, 0, 1], deg(tw*.25))); pb.rot('Spine', axis([0, 0, 1], deg(tw*.45))); pb.rot('Spine1', axis([0, 0, 1], deg(tw*.45))); pb.rot('Spine', axis([0, 1, 0], -deg(20)*ss(13, 19, i)*(1-ss(30, 42, i)))); pb.shift([-.22*ss(12, 18, i), 0, 0]); pb.floor()
            K = [0, 8, 13, 15.5, 18, 20.5, 24, 30, 42]; g = V(*[np.interp(i, K, c) for c in ([.45, 1.08, 1.12, .62, -.30, -.30, .06, .18, .30], [.25, .48, .50, .62, .16, -.42, -.62, -.50, .1], [1.45, 1.72, 1.76, 1.68, 1.52, 1.46, 1.28, 1.25, 1.4])])
            pb.ik('RightArm', 'RightForeArm', 'RightHand', g, w); self.fists(pb)
            pa = ca.pose(D(i)); pa.rot('Spine1', axis([0, 1, 0], deg(-16)*ss(14, 22, i))); pa.rot('Head', axis([0, 1, 0], deg(-18)*ss(14, 22, i))); pa.floor(); self.fists(pa)
            self.key('S05', i, pa, pb, dict(angry=1, grit=.5), dict(angry=1, yell=1-ss(26, 36, i))); e = i/42; o, r = self.shake('S05', i); an = deg(-104+30*e)
            self.camera(base('S05')+i, V(0+3.05*math.cos(an), 2.95*math.sin(an), 1.05-.35*e)+o, V(-.12, 0, 1.22-.12*e), 30, -4+7*e+r, V(-.3, 0, 1.2), 4)
        self.burst('S05', 19, (-.7, -.5, 1.55), 50, 3.2, .7, 5, 18, .006, 4, (0, -1, .1)); return f
    # ---- S06: body - body - hook ----
    def S06(self):
        T = curve([(-1, 116), (4, 122), (9, 136), (13, 160), (17, 204), (21, 227), (26, 262), (30, 300), (34, 318), (40, 330), (49, 350)])
        ca = Clip(self.a, '143_23', 130, 0, (-.80, 0)); gb = Clip(self.b, '02_05', 93, math.pi, (.42, 0))
        def f(i):
            h1, h2, h3 = self.imp(i, 9), self.imp(i, 21), self.imp(i, 34, 1.5, 10); pb = gb.pose(90+i*.35); pb.shift([.06*h1+.10*ss(9, 13, i)+.16*ss(21, 25, i)+.22*ss(34, 39, i), 0, 0])
            for b in ('Spine', 'Spine1'): pb.rot(b, axis([0, 1, 0], -deg(17)*(h1+h2)))
            self.flinch(pb, .75*h3, V(.6, .8, 0), 1.0); pb.floor(); self.fists(pb); Q = pb.fk(); rib = Q['Spine1']; jaw = Q['Head']
            pa = ca.pose(T(i)); pa.shift([.20*ss(3, 9, i)+.12*ss(16, 21, i)+.20*ss(28, 34, i), 0, -.06]); pa.rot('Hips', axis([0, 0, 1], deg(14)*(math.exp(-((i-9)/3)**2)-math.exp(-((i-21)/3)**2)))); pa.floor()
            w1, w2, w3 = (math.exp(-((i-h)/2.6)**2) for h in (9, 21, 34))
            pa.ik('RightArm', 'RightForeArm', 'RightHand', rib+V(-.33, -.06, .00), w1); pa.ik('LeftArm', 'LeftForeArm', 'LeftHand', rib+V(-.33, .04, .06), w2); pa.ik('RightArm', 'RightForeArm', 'RightHand', jaw+V(-.17, -.17, .05), w3); self.fists(pa)
            self.key('S06', i, pa, pb, dict(angry=1, grit=.8), dict(angry=1, grit=max(h1, h2, .3), yell=.8*max(h2, h3))); o, r = self.shake('S06', i); e = i/47; an = deg(-68-34*e)
            self.camera(base('S06')+i, V(.05+2.45*math.cos(an), 2.65*math.sin(an), 1.28-.16*e)+o, V(-.02+.12*e, 0, 1.32), 31+3*e, 3-6*e+r, V(-.1, 0, 1.3), 3.4)
        for h, p in ((9, (.15, -.05, 1.15)), (21, (.2, -.05, 1.2)), (34, (.35, -.1, 1.72))): self.burst('S06', h, p, 70, 3.4, 1.4, 7, 14, .0055, h, (.8, 0, .4))
        return f
    # ---- S07: slow-motion straight to the jaw ----
    def S07(self):
        T = curve([(-1, 304), (4, 312), (9, 321), (37, 327)]); ca = Clip(self.a, '135_09', 321, 0, (-.50, .02)); gb = Clip(self.b, '02_05', 93, math.pi, (.42, 0))
        def f(i):
            h = 0 if i < 9 else 1-math.exp(-(i-8)/7.); pb = gb.pose(93); pb.floor(); jaw = pb.fk()['Head'].copy(); self.flinch(pb, .62*h, V(1, .25, 0), .85); pb.shift([.10*h, 0, 0]); self.fists(pb, .7)
            pre = ss(1, 9, i); pa = ca.pose(T(i)); pa.floor(); pa.shift([.10+.25*pre+.07*h, 0, .30]); tgt = jaw+V(-.185, -.055, .015)+V(.10*h, .02*h, .012*h); pa.ik('RightArm', 'RightForeArm', 'RightHand', tgt-V(.40, .10, .10)*(1-pre), 1.); self.fists(pa)
            self.key('S07', i, pa, pb, dict(angry=1, grit=1), dict(angry=.5, blink=ss(8, 10, i), yell=.65*h, grit=.6*(1-h))); o, r = self.shake('S07', i); e = i/35
            self.camera(base('S07')+i, jaw+V(-.30+.20*e, -1.42+.10*e, -.12-.02*e)+o*.8, jaw+V(-.13+.10*h, 0, .03), 40-2*e, -11+7*e+r, jaw+V(0, -.08, .05), 2.4)
        self.burst('S07', 9, (.27, -.10, 1.74), 170, 3.0, 1.1, 3.0, 40, .0036, 3, (1, -.15, .25), speed=.32); return f
    # ---- S08: the Bouncer hits back; Andile slides away ----
    def S08(self):
        T = curve([(-1, 836), (4, 850), (9, 873), (16, 884), (47, 930)]); cb = Clip(self.b, '02_05', 870, math.pi, (.70, 0)); ga = Clip(self.a, '17_10', 390, 0, (-.62, 0)); gl = Clip(self.a, '17_10', 80, 0, (-.62, 0))
        def f(i):
            sl = 0 if i < 9 else 1-math.exp(-(i-9)/9.); x = -4.4*sl; h = self.imp(i, 9, 1.2, 9); pa = blend(ga.pose(390), gl.pose(715), ss(9, 18, i)); self.flinch(pa, -.85*h, V(1, 0, 0)); pa.floor(.16*math.sin(math.pi*ss(9, 15, i))); pa.shift([x, 0, 0]); 
            if i > 14: pa.ik('LeftArm', 'LeftForeArm', 'LeftHand', pa.fk()['LeftFoot']+V(.34, .24, .02), .9*ss(14, 21, i))
            self.fists(pa, 1-.5*ss(14, 20, i)); pb = cb.pose(T(i)); pb.floor(); pre = ss(3, 9, i)
            pb.shift([-.26*pre, 0, 0]); chest = V(-.62, 0, 0)+ga.pose(390).floor().fk()['Spine2']*V(0, 1, 1)*1.; pb.ik('RightArm', 'RightForeArm', 'RightHand', V(-.47, -.02, 1.32), math.exp(-((i-10)/4.5)**2)); self.fists(pb)
            self.key('S08', i, pa, pb, dict(angry=1, grit=1, squint=.5*h), dict(angry=1, yell=1-ss(26, 38, i))); o, r = self.shake('S08', i); hx = pa.fk()['Hips'][0]; k = ss(8, 26, i)
            self.camera(base('S08')+i, V(-.2+.62*(hx+.4)*k-1.0*k, -3.1+.7*k, .95-.62*k)+o, V(-.15*(1-k)+(hx+.35)*k, 0, 1.22-.45*k), 27, -3+7*k+r, V(hx, 0, 1), 4.5)
        self.burst('S08', 9, (-.42, -.05, 1.3), 90, 4.4, 1.3, 7, 14, .006, 8, (-1, 0, .2))
        for k in range(10): self.burst('S08', 14+k*2, (-.8-4.3*(1-math.exp(-(5+2*k)/9.)), -.1, .02), 46, 2.6*(1-k*.06), .8, 9.8, 18, .0070, 50+k, (.9, -.35, .7), mist=1 if k % 3 == 0 else 0)
        return f
    # ---- S09: he wipes his lip; the swell explodes over the pier ----
    def S09(self):
        gl = Clip(self.a, '17_10', 80, 0, (-5.0, 0)); g2 = Clip(self.a, '17_10', 390, 0, (-5.0, 0)); sb = Clip(self.b, '17_10', 560, math.pi, (.7, 0))
        def f(i):
            p = blend(gl.pose(715), g2.pose(390+i*.3), .75*ss(0, 30, i)); p.rot('Head', axis([0, 1, 0], deg(18)*(1-ss(4, 15, i)))); p.floor(); self.fists(p, .9); P = p.fk(); m = P['Head']+p.D['Head']@V(-.10, -.165, .005)
            sw = ss(9, 21, i); p.ik('RightArm', 'RightForeArm', 'RightHand', m+V(-.02, -.02-.17*sw, -.03-.02*sw), ss(0, 7, i)*(1-ss(25, 34, i))); self.fists(p, .9)
            self.key('S09', i, p, sb.pose(560+i).floor(), dict(angry=1, smirk=1.*ss(19, 25, i), squint=.45), dict(angry=1)); h = p.fk()['Head']; o, r = self.shake('S09', i); e = i/39
            self.camera(base('S09')+i, h+V(1.38-.30*e, -.42, -.34+.10*e)+o*.7, h+V(0, .02, -.02+.04*e), 33+5*e, 5-4*e, h+V(.1, 0, .05), 2.6)
        for s, (x, y, sd) in enumerate(((-9, 5.3, 1), (-7.5, -5.3, 2), (-13, 5.4, 3), (-12, -5.4, 4))): self.burst('S09', -4+s*4, (x, y, -1.8), 1500, 11.6-s*.4, .30, 9.8, 60, .046, 70+s, (.02, -.10*np.sign(y), 1), mist=12)
        return f
    # ---- S10: jump spin kick ----
    def S10(self):
        T = curve([(-1, 6), (13, 36), (21, 49), (27, 57), (33, 63.5), (43, 67.5), (52, 80), (63, 106)]); ca = Clip(self.a, '88_06', 63, 0, (0, 0)); gb = Clip(self.b, '02_05', 93, math.pi, (.95, 0)); q = gb.pose(93).floor().fk()['Head']; ft = ca.pose(63.5).fk(); foot = 'Left' if ft['LeftFoot'][2] > ft['RightFoot'][2] else 'Right'
        d = ft[foot+'Foot']-ft['Hips']; Y = -math.atan2(d[1], d[0]); ca.Y = A.rz(Y)@ca.Y; ft = ca.pose(63.5).fk(); off = q+V(-.17, 0, .03)-ft[foot+'Foot']; ca.at = ca.at+V(off[0], off[1], 0); dz = off[2]; self.kick = foot
        def f(i):
            pa = ca.pose(T(i)); air = math.exp(-((i-33)/11)**2); pa.shift([-1.95*(1-ss(6, 33, i)), 0, dz*air+.10*air]); h = 0 if i < 33 else 1-math.exp(-(i-32)/6.); pb = gb.pose(90+min(i, 33)*.12)
            if i <= 12: pa.floor()
            pb.floor(); H = pb.fk()['Head'].copy(); self.flinch(pb, .95*h, V(.85, .35, 0), 1.0); pb.shift([.42*h*ss(33, 62, i)*1.6, 0, .28*ss(36, 62, i)]); pb.rot('Hips', axis([0, 1, 0], deg(24)*ss(35, 62, i))); self.fists(pb, 1-.6*h)
            if abs(i-33) < 7: pa.ik(foot+'UpLeg', foot+'Leg', foot+'Foot', pb.fk()['Head']+V(-.15, -.12, .03), math.exp(-((i-33.5)/3.2)**2)*.95)
            self.fists(pa, .9); self.key('S10', i, pa, pb, dict(angry=1, yell=.8*ss(22, 30, i)), dict(angry=1, blink=ss(32, 34, i), yell=h*.9, grit=.4)); o, r = self.shake('S10', i); e = ss(0, 61, i); an = deg(-128+72*e); hp = pa.fk()['Hips']; cx = .5*(hp[0]+.6)
            self.camera(base('S10')+i, V(cx+3.35*math.cos(an), 3.3*math.sin(an), .42+.30*e)+o, V(cx, 0, 1.38+.10*air), 23+2*e, -7+13*e+r, V(cx, 0, 1.4), 5.6)
        self.burst('S10', 33, (.72, -.05, 1.86), 260, 5.2, 1.3, 5, 40, .0080, 6, (.9, 0, .35), speed=.45); self.burst('S10', 19, (-.7, 0, .02), 160, 3.6, 1.0, 9.8, 26, .0085, 7, (-.2, 0, 1), speed=.7, ring=True); return f
    # ---- S11: launched down the pier ----
    def S11(self):
        T = curve([(-1, 113), (6, 124), (14, 137), (21, 150), (26, 172), (49, 240)]); fb = Clip(self.b, '90_18', 100, math.pi, (0, 0)); la = Clip(self.a, '77_09', 259, 0, (0, .1))
        def f(i):
            p = fb.pose(T(i)); k = min(1, max(0, i)/21); xx = .9+4.3*k+(.95*(1-math.exp(-(i-21)/7.)) if i > 21 else 0); hop = .62*4*k*(1-k)+.55*(1-k) if i < 21 else .08*math.sin(math.pi*min(1, (i-21)/6)); g = 0
            P = p.fk(); mz = min(P[n][2] for n in ('Hips', 'Spine2')); p.shift([xx-P['Hips'][0], -P['Hips'][1], hop+.115-mz]); self.fists(p, .35)
            q = la.pose(259+45*ss(4, 40, i)); q.floor(); self.fists(q); self.key('S11', i, q, p, dict(angry=1), dict(yell=1-ss(26, 34, i), blink=ss(22, 25, i), angry=.4)); o, r = self.shake('S11', i); e = i/47
            self.camera(base('S11')+i, V(7.75+.25*e, -1.35, .30+.20*ss(20, 47, i))+o, V(4.4, .0, 1.02-.42*ss(8, 24, i)), 25, 4-5*e+r, V(5.2, 0, .6) if i > 14 else V(3, 0, 1), 5)
        self.burst('S11', 21, (5.3, 0, .03), 1500, 6.4, .55, 9.8, 34, .0135, 9, (0, 0, 1), ring=True, mist=16, speed=.8); self.burst('S11', 21, (5.6, 0, .05), 500, 4.6, .8, 9.8, 34, .012, 10, (.5, 0, 1), speed=.8); return f
    # ---- S12: he fixes his jacket; Durban behind him; title ----
    def S12(self):
        st = Clip(self.a, '82_08', 40, deg(-68), (-.1, -.2)); fb = Clip(self.b, '90_18', 100, math.pi, (0, 0))
        def f(i):
            p = self.relax(st.pose(40+i*.5), 30); p.floor(); P = p.fk(); D = p.D['Spine2']; k = ss(6, 18, i)*(1-ss(46, 62, i)); tug = .05*math.sin(ss(20, 34, i)*math.pi)
            for s, sg in (('Left', 1), ('Right', -1)): p.ik(s+'Arm', s+'ForeArm', s+'Hand', P['Spine2']+D@V(sg*.115, -.235-tug, -.02-tug), k)
            self.fists(p, .25+.6*k); p.rot('Head', axis(D@V(1, 0, 0), deg(15))); p.rot('Head', axis([0, 0, 1], deg(34)*(1-ss(30, 46, i)))); q = fb.pose(300); Q = q.fk(); q.shift([3.0-Q['Hips'][0], 1.6-Q['Hips'][1], .13-min(Q[n][2] for n in ('Hips', 'Head', 'Spine2'))]); q.rot('Hips', axis([0, 0, 1], deg(24))); self.fists(q, .4)
            self.key('S12', i, p, q, dict(angry=.6, smirk=.6), dict(blink=1, yell=.2)); e = ss(-10, 100, i); o, r = self.shake('S12', i)
            k2 = ss(-.05, .55, e); self.camera(base('S12')+i, V(.55-.35*k2, -2.05-2.25*k2-.10*e, 1.02-.18*k2)+o*.5, V(-.02+.85*k2, 0, 1.30+.24*k2), 32-5*k2, -3+3*e, V(-.1, -.2, 1.3), 4+3*k2)
        return f
    # ---- the shades: worn until S07, knocked off there ----
    def shades(self):
        import mathutils
        for n in ('Bouncer_shades', 'Bouncer_frame'):
            o = bpy.data.objects[n]
            for s, d in SHOTS:
                off = s in ('S08', 'S09', 'S10', 'S11', 'S12'); o.hide_render = off; o.keyframe_insert('hide_render', frame=base(s)-1); 
        # free-flying copy for S07
        src = [bpy.data.objects[n] for n in ('Bouncer_shades', 'Bouncer_frame')]; hr = self.b.head['Head']; T0 = self.track[('S07', 8)]
        for o in src:
            c = bpy.data.objects.new(o.name+'_fly', o.data.copy()); bpy.context.scene.collection.objects.link(c); c.data.transform(mathutils.Matrix.Translation(-Vector(hr)-Vector((0, 0, .1)))); c.rotation_mode = 'QUATERNION'
            if 'shades' in o.name: m = c.modifiers.new('s', 'SOLIDIFY'); m.thickness = .003
            c.hide_render = True; c.keyframe_insert('hide_render', frame=0)
            for i in range(9, 37):
                t = (i-9)/24*.42; R = axis([.3, 1, .5], 5.5*t*1.6)@T0['bHD']; p = T0['bH']+T0['bHD']@V(0, 0, .1)+V(1.35*t, -.85*t, 1.0*t-2.2*t*t)+V(.03, -.05, .01)*min(1, t*20)
                c.location = p; c.rotation_quaternion = mathutils.Matrix(R.tolist()).to_quaternion(); fr = base('S07')+i
                c.keyframe_insert('location', frame=fr); c.keyframe_insert('rotation_quaternion', frame=fr)
            c.hide_render = False; c.keyframe_insert('hide_render', frame=base('S07')+9); c.hide_render = True; c.keyframe_insert('hide_render', frame=base('S07')+37)
            o.hide_render = True; o.keyframe_insert('hide_render', frame=base('S07')+9)

# ---------------------------------------------------------------------------- water / sweat FX
OCT = np.array([[0, 0, 1.6], [.5, 0, 0], [0, .5, 0], [-.5, 0, 0], [0, -.5, 0], [0, 0, -1.]]); OF = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1], [5, 2, 1], [5, 3, 2], [5, 4, 3], [5, 1, 4]])
def fx_build():
    from materials import NT
    m = NT('drops'); m.set(Base_Color=(.80, .90, .95, 1), Roughness=.08, Specular_IOR_Level=.9, Emission_Color=(1., .78, .52, 1), Emission_Strength=.38)
    o = bpy.data.objects.new('drops', bpy.data.meshes.new('drops')); bpy.context.scene.collection.objects.link(o); o.data.materials.append(m.m)
    m = NT('mist'); uv = m.n('ShaderNodeAttribute', attribute_name='puff').outputs['Vector']; s = m.n('ShaderNodeSeparateXYZ', {0: uv}); r = m.math('SQRT', m.math('ADD', m.math('POWER', s.outputs[0], 2.), m.math('POWER', s.outputs[1], 2.))); nz = m.noise(uv, 2.3, 6, .62)
    a = m.math('MULTIPLY', m.math('MULTIPLY', m.ramp(r, 1.0, .25), m.ramp(nz, .34, .68)), m.attr('dens').outputs[2]); e = m.n('ShaderNodeEmission', {'Color': (1., .86, .70, 1), 'Strength': 1.5}); t = m.n('ShaderNodeBsdfTransparent'); x = m.n('ShaderNodeMixShader', {0: a}); L = m.t.links; L.new(t.outputs[0], x.inputs[1]); L.new(e.outputs[0], x.inputs[2]); L.new(x.outputs[0], m.t.nodes['Material Output'].inputs[0])
    o = bpy.data.objects.new('mist', bpy.data.meshes.new('mist')); bpy.context.scene.collection.objects.link(o); o.data.materials.append(m.m); o.visible_shadow = o.visible_diffuse = False
def _set(name, V_, F_, attrs=()):
    o = bpy.data.objects[name]; me = o.data; me.clear_geometry(); o.hide_render = len(V_) == 0
    if not len(V_): return
    me.from_pydata(V_, [], F_)
    for n, t, v in attrs: a = me.attributes.new(n, t, 'POINT'); a.data.foreach_set('vector' if t == 'FLOAT_VECTOR' else 'value', np.asarray(v, np.float32).ravel())
    me.update()
def fx_update(fx, shot, i, campos):
    Vs, Fs, k = [], [], 0; MV, MF, MU, MD = [], [], [], []
    for e in fx:
        if e['shot'] != shot or i < e['h']: continue
        t = (i-e['h']+.6)/FPS*e['speed']; r = np.random.default_rng(e['seed']); n = e['n']; d = e['vec']/np.linalg.norm(e['vec']); v = r.normal(size=(n, 3))*e['spread']*.5; sp = e['v']*(.25+.95*r.random((n, 1))**1.6)
        if e['ring']: th = r.random(n)*2*math.pi; v = np.stack([np.cos(th), np.sin(th), .35+.75*r.random(n)], 1); vel = v*sp*[.8, .8, .75]
        else: vel = (d+v)*sp
        drag = .9; q = e['org']+r.normal(size=(n, 3))*.03*(8 if e['n'] > 700 and not e['ring'] else 1)+vel*(1-math.exp(-drag*t))/drag+V(0, 0, -.5*e['g']*t*t); vv = vel*math.exp(-drag*t)+V(0, 0, -e['g']*t)
        ok = (q[:, 2] > (.006 if abs(e['org'][1]) < 5 else -4.)) & (r.random(n)*.6+.4 > (i-e['h'])/e['life']); q, vv, sz = q[ok], vv[ok], (e['size']*(.35+1.3*r.random(n)**2.2))[ok]
        if len(q):
            w = vv/np.linalg.norm(vv, axis=1)[:, None].clip(1e-6); a = np.cross(w, [.3, .2, .93]); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(w, a); st = 1+np.linalg.norm(vv, axis=1)*.42*min(1, e['speed']*1.2)
            P = q[:, None]+(OCT[None, :, :1]*a[:, None]+OCT[None, :, 1:2]*b[:, None]+OCT[None, :, 2:]*w[:, None]*st[:, None, None])*sz[:, None, None]; Vs.append(P.reshape(-1, 3)); Fs.append((OF[None]+np.arange(len(q))[:, None, None]*6+k).reshape(-1, 3)); k += len(q)*6
        for m in range(e['mist']):
            big = e['n'] > 700 and not e['ring']; u = r.normal(size=3)*(.5 if big else .7); sp2 = e['v']*(.35+.6*r.random()); p = e['org']+((d+u*e['spread'])*sp2 if not e['ring'] else V(u[0], u[1], abs(u[2])*.35)*3.0)*(1-math.exp(-1.6*t))/1.6+V(0, 0, -.22*e['g']*t*t); s = (.85 if big else .42)*(.6+.8*r.random())*(1+1.7*t); life = (i-e['h'])/e['life']; dn = max(0, 1-life*1.25)*(.50 if big else .32)*min(1, (i-e['h']+1)/3)
            if dn <= 0: continue
            z = np.asarray(campos)-p; z /= np.linalg.norm(z); a = np.cross([0, 0, 1.], z); a /= np.linalg.norm(a); b = np.cross(z, a); c = len(MV); sd = r.random()*50
            for (x, y) in ((-1, -1), (1, -1), (1, 1), (-1, 1)): MV.append(p+(a*x+b*y)*s*1.3); MU.append((x*1.3, y*1.3, sd)); MD.append(dn)
            MF.append([c, c+1, c+2, c+3])
    _set('drops', np.concatenate(Vs).tolist() if Vs else [], np.concatenate(Fs).tolist() if Fs else []); _set('mist', MV, MF, (('puff', 'FLOAT_VECTOR', MU), ('dens', 'FLOAT', MD)))
