"""Motion: CMU mocap retargeted onto the cast rigs, with root placement, slow-motion time curves,
additive hit reactions, two-bone IK for contacts, fists and facial expressions."""
import os, math, numpy as np, bpy
from bvh import BVH
MOCAP = os.environ.get('MOCAP_DIR', '/home/user/una-dinosauria/cmu-mocap/out')
MAP = dict(Hips='Hips', Spine='LowerBack', Spine1='Spine', Spine2='Spine1', Neck='Neck', Head='Head',
           **{s+k: s+k for s in ('Left', 'Right') for k in ('Shoulder', 'Arm', 'ForeArm', 'Hand', 'UpLeg', 'Leg', 'Foot', 'ToeBase')})
CONV = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])            # BVH Y-up/+Z-forward -> Blender Z-up/-Y-forward
_b = {}
def load(n):
    if n not in _b: _b[n] = BVH(f'{MOCAP}/{n}.bvh')
    return _b[n]
def rz(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
def axis(a, ang):
    a = np.asarray(a, float); a = a/np.linalg.norm(a); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3)+math.sin(ang)*K+(1-math.cos(ang))*K@K
def between(a, b):
    a = a/np.linalg.norm(a); b = b/np.linalg.norm(b); v = np.cross(a, b); s = np.linalg.norm(v); c = a@b
    return np.eye(3) if s < 1e-8 else axis(v, math.atan2(s, c))
def ortho(M): U, _, V = np.linalg.svd(M); return U@V
def ss(a, b, x): t = min(1, max(0, (x-a)/(b-a))); return t*t*(3-2*t)
def curve(keys):
    """monotone time curve through (t, value) keys"""
    T, Vv = zip(*keys); T = np.array(T, float); Vv = np.array(Vv, float)
    return lambda t: float(np.interp(t, T, Vv))

class Rig:
    def __init__(self, obj):
        self.o = obj; self.B = {}; self.names = []
        for b in obj.data.bones:
            n = b.name.split(':')[-1]; self.names.append(n); self.B[n] = b
        self.par = {n: (self.B[n].parent.name.split(':')[-1] if self.B[n].parent else None) for n in self.names}
        self.head = {n: np.array(self.B[n].head_local) for n in self.names}; self.R0 = {n: np.array(self.B[n].matrix_local.to_3x3()) for n in self.names}
        self.legs = self.head['LeftUpLeg'][2]-self.head['LeftFoot'][2]; self.mesh = [c for c in obj.children if c.type == 'MESH' and c.data.shape_keys]
        self.align = {}
        for n in self.names: self.B[n]; 
        for p in obj.pose.bones: p.rotation_mode = 'QUATERNION'
        self.desc = {n: [m for m in self.names if self.isdesc(m, n)] for n in self.names}; self.lastq = {}
    def isdesc(self, m, n):
        while m: 
            if m == n: return True
            m = self.par[m]
        return False
    def dirs(self, bv):
        """rest-pose alignment between the mocap T-pose and this rig's A-pose, per clip"""
        A = {}; nx = dict(Shoulder='Arm', Arm='ForeArm', ForeArm='Hand', UpLeg='Leg', Leg='Foot'); idx = {n: i for i, n in enumerate(bv.names)}
        for s in ('Left', 'Right'):
            for a, b in nx.items():
                d = CONV@(bv.P[0, idx[s+b]]-bv.P[0, idx[s+a]]); A[s+a] = between(self.head[s+b]-self.head[s+a], d)
            A[s+'Hand'] = A[s+'ForeArm']
        return A

class Pose:
    """world-space rotation deltas D (rest -> posed) per bone plus the hip position"""
    def __init__(self, rig): self.r = rig; self.D = {n: np.eye(3) for n in rig.names}; self.hip = rig.head['Hips'].copy()
    def fk(self):
        P = {}
        for n in self.r.names:
            q = self.r.par[n]; P[n] = self.hip.copy() if q is None else P[q]+self.D[q]@(self.r.head[n]-self.r.head[q])
        self.P = P; return P
    def rot(self, bone, Q):
        for m in self.r.desc[bone]: self.D[m] = Q@self.D[m]
        return self
    def ik(self, a, b, c, target, w=1., pole=None):
        """bend chain a-b-c so that joint c reaches target (blend w)"""
        if w <= 0: return self
        P = self.fk(); t = P[c]*(1-w)+np.asarray(target)*w; A, B, C = P[a], P[b], P[c]; l1, l2 = np.linalg.norm(B-A), np.linalg.norm(C-B); v = t-A; d = min(np.linalg.norm(v), (l1+l2)*.997); v = v/np.linalg.norm(v)
        ax = np.cross(B-A, C-B); ax = ax/np.linalg.norm(ax) if np.linalg.norm(ax) > 1e-6 else np.array([0, 0, 1.])
        cosb = np.clip((l1*l1+l2*l2-d*d)/(2*l1*l2), -1, 1); cur = math.acos(np.clip((B-A)@(C-B)/l1/l2, -1, 1)); self.rot(b, axis(ax, (math.pi-math.acos(cosb))-cur))
        P = self.fk(); self.rot(a, between(P[c]-P[a], v)); return self
    def fist(self, side, amt=1., thumb=True):
        r = self.r; i, p = r.head[side+'HandIndex1'], r.head[side+'HandPinky1']; ax = (p-i)/np.linalg.norm(p-i)*(1 if side == 'Left' else -1)
        for f in ('Index', 'Middle', 'Ring', 'Pinky'):
            D = self.D[side+'Hand'].copy()
            for k, a in ((1, 72), (2, 95), (3, 60)):
                n = f'{side}Hand{f}{k}'; D = D@axis(ax, math.radians(a*amt)); self.D[n] = D
                if f'{side}Hand{f}4' in self.D: self.D[f'{side}Hand{f}4'] = D
        D = self.D[side+'Hand'].copy(); d = r.head[side+'HandMiddle1']-r.head[side+'Hand']; d = d/np.linalg.norm(d)
        pm = np.cross(ax, d); rad = (i-p)/np.linalg.norm(i-p); sg = np.sign(d@np.cross(rad, pm))
        for k, a, b in ((1, 48, 8), (2, 20, 28), (3, 10, 42)):   # swing across the palm, then fold over the fingers
            n = f'{side}HandThumb{k}'; D = D@axis(d, math.radians(sg*a*amt))@axis(pm, math.radians(-sg*0+b*amt*(1 if (np.cross(pm, d)@(-rad)) > 0 else -1))); self.D[n] = D
            if k == 3 and f'{side}HandThumb4' in self.D: self.D[f'{side}HandThumb4'] = D
        return self
    def floor(self, lift=0.):
        P = self.fk(); r = self.r; m = 9
        for s in ('Left', 'Right'):
            for n, z in ((s+'Foot', r.head[s+'Foot'][2]), (s+'ToeBase', r.head[s+'ToeBase'][2])): m = min(m, P[n][2]-z*.92)
        self.hip = self.hip-np.array([0, 0, m-lift]); return self
    def shift(self, v): self.hip = self.hip+np.asarray(v, float); return self

class Clip:
    """a mocap take, re-oriented so that at frame `ref` the hips stand over `at` and face `face` (radians, 0 = +X)"""
    def __init__(self, rig, name, ref, face, at=(0, 0), mirror=False):
        self.rig, self.bv = rig, load(name); self.A = rig.dirs(self.bv); self.idx = {n: i for i, n in enumerate(self.bv.names)}; self.at = np.array([*at, 0.]); self.mir = mirror
        R = CONV@self.bv.R[ref, 0]@self.bv.R[0, 0].T@CONV.T; f = R@np.array([0, -1, 0.]); f[0] *= -1 if mirror else 1
        self.Y = rz(face-math.atan2(f[1], f[0])); self.scale = rig.legs/np.linalg.norm(self.bv.P[0, self.idx['LeftUpLeg']]-self.bv.P[0, self.idx['LeftFoot']]); self.ref = ref
        self.p0 = self.root(ref)
    def root(self, f):
        i = int(f); i = min(max(i, 1), len(self.bv.P)-2); a = f-i; p = CONV@(self.bv.P[i, 0]*(1-a)+self.bv.P[i+1, 0]*a)*self.scale
        if self.mir: p = p*[-1, 1, 1]
        return p
    def pose(self, f):
        bv = self.bv; f = min(max(f, 1), len(bv.P)-2); i = int(f); a = f-i; r = self.rig; p = Pose(r); M = np.diag([-1., 1, 1])
        for n in r.names:
            if n in MAP:
                src = MAP[n]
                if self.mir: src = src.replace('Left', '#').replace('Right', 'Left').replace('#', 'Right')
                j = self.idx[src]; R = bv.R[i, j] if a < 1e-3 else ortho(bv.R[i, j]*(1-a)+bv.R[i+1, j]*a); D = CONV@R@bv.R[0, j].T@CONV.T
                al = self.A.get(src, np.eye(3)); D = D@al
                if self.mir: D = M@D@M
                p.D[n] = self.Y@D
            else: p.D[n] = p.D[r.par[n]] if r.par[n] else np.eye(3)
        q = self.Y@(self.root(f)-self.p0*[1, 1, 0]); p.hip = q+self.at; return p

def blend(a, b, w):
    p = Pose(a.r); p.hip = a.hip*(1-w)+b.hip*w
    for n in a.D: p.D[n] = ortho(a.D[n]*(1-w)+b.D[n]*w)
    return p

def key(rig, pose, frame, face=None, look=None):
    """write the pose to the armature at a scene frame"""
    from mathutils import Matrix, Quaternion
    M = {}; P = pose.fk()
    for n in rig.names: m = np.eye(4); m[:3, :3] = pose.D[n]@rig.R0[n]; m[:3, 3] = P[n]; M[n] = m
    L0 = {}
    for n in rig.names:
        q = rig.par[n]; rest = np.array(rig.B[n].matrix_local); rel = rest if q is None else np.linalg.inv(np.array(rig.B[q].matrix_local))@rest
        b = np.linalg.inv(rel if q is None else M[q]@rel)@M[n]; pb = rig.o.pose.bones[rig.B[n].name]; w = Matrix(b[:3, :3].tolist()).to_quaternion()
        if n in rig.lastq and rig.lastq[n].dot(w) < 0: w = -w
        rig.lastq[n] = w; pb.rotation_quaternion = w; pb.keyframe_insert('rotation_quaternion', frame=frame)
        if q is None: pb.location = b[:3, 3]; pb.keyframe_insert('location', frame=frame)
    if face is not None:
        for o in rig.mesh:
            for k in ('yell', 'grit', 'smirk', 'squint', 'blink', 'angry'):
                if k in o.data.shape_keys.key_blocks: kb = o.data.shape_keys.key_blocks[k]; kb.value = face.get(k, 0.); kb.keyframe_insert('value', frame=frame)
