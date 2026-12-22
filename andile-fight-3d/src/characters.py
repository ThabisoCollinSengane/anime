"""Builds Andile (C01) and The Bouncer (C05) from the CC0 MakeHuman base mesh, dressed to match
the locked ANDILE cast sheet. Everything (clothes, hair, beard, props) is generated here."""
import bpy, bmesh, math, random, numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
from materials import *

SPEC = {
 'Andile': dict(
   macro=dict(gender=1., age=.46, muscle=.56, weight=.40, proportions=.85, height=.555, cupsize=.5, firmness=.5,
              race=dict(asian=.12, caucasian=0, african=.88)),
   targets={'chin/chin-jaw-drop-decr': .1, 'chin/chin-prominent-incr': .35, 'chin/chin-width-incr': .25,
            'head/head-scale-horiz-decr': .1, 'nose/nose-scale-horiz-decr': .35, 'nose/nose-volume-decr': .3,
            'neck/neck-scale-horiz-incr': .1, 'mouth/mouth-scale-vert-decr': .25,
            'eyes/@-eye-scale-incr': .5, 'eyes/@-eye-height2-incr': .35, 'eyes/@-eye-corner2-up': .35, 'eyes/@-eye-bag-decr': .6}),
 'Bouncer': dict(
   macro=dict(gender=1., age=.58, muscle=1., weight=.70, proportions=.75, height=.66, cupsize=.5, firmness=.5,
              race=dict(asian=0, caucasian=.05, african=.95)),
   targets={'chin/chin-width-incr': .5, 'chin/chin-prominent-incr': .4, 'neck/neck-scale-horiz-incr': .7,
            'neck/neck-scale-depth-incr': .5, 'nose/nose-width2-incr': .5, 'torso/torso-scale-horiz-incr': .25,
            'eyes/@-eye-scale-incr': .3, 'arms/@-upperarm-scale-horiz-incr': .3, 'arms/@-lowerarm-scale-horiz-incr': .3}),
}

def n3(p, f, seed=0.): return noise.noise(Vector((p[0]*f+seed, p[1]*f+seed*1.7, p[2]*f-seed)))
def sstep(a, b, x):
    t = np.clip((np.asarray(x, float)-a)/(b-a), 0, 1); return t*t*(3-2*t)

class Char:
    def __init__(self, name):
        from bl_ext.user_default.mpfb.services.humanservice import HumanService
        from bl_ext.user_default.mpfb.services.targetservice import TargetService
        import os
        sp = SPEC[name]; self.name = name; self.parts = {}
        tdir = os.path.join(os.path.dirname(os.path.dirname(__import__('bl_ext.user_default.mpfb.services.targetservice', fromlist=['x']).__file__)), 'data/targets')
        b = HumanService.create_human(macro_detail_dict=sp['macro'], mask_helpers=False)
        for k, w in sp['targets'].items():
            for t in ([k.replace('@', 'l'), k.replace('@', 'r')] if '@' in k else [k]):
                f = f'{tdir}/{t}.target.gz'
                if os.path.exists(f): TargetService.load_target(b, f, weight=w)
                else: print('MISSING TARGET', t)
        TargetService.bake_targets(b)
        self.rig = HumanService.add_builtin_rig(b, 'mixamo'); self.rig.name = name
        b.modifiers.clear(); b.parent = None
        self.base = b
        self.groups = {g.index: g.name for g in b.vertex_groups}
        self.members = {}
        for v in b.data.vertices:
            for g in v.groups:
                if g.weight > 0: self.members.setdefault(self.groups[g.group], set()).add(v.index)
        self.co = np.array([v.co for v in b.data.vertices])
        body = self.co[sorted(self.members['body'])]
        self.H = body[:, 2].max(); print(name, 'height', self.H)
        self.bones = {x.name.split(':')[-1]: x for x in self.rig.data.bones}
        self.j = lambda n: np.array(self.bones[n].head_local)

    # -- mesh helpers -------------------------------------------------------------------------
    def extract(self, tag, group, subdiv=1, facefilter=None):
        me = self.base.data.copy(); o = bpy.data.objects.new(f'{self.name}_{tag}', me)
        bpy.context.scene.collection.objects.link(o)
        for g in self.base.vertex_groups: o.vertex_groups.new(name=g.name) if g.name not in o.vertex_groups else None
        keep = set().union(*[self.members[g] for g in ([group] if isinstance(group, str) else group)])
        bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context='VERTS')
        if facefilter:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if not facefilter(f.calc_center_median())], context='FACES')
        bm.to_mesh(me); bm.free(); me.materials.clear()
        if subdiv:
            m = o.modifiers.new('s', 'SUBSURF'); m.levels = subdiv
            dg = bpy.context.evaluated_depsgraph_get(); new = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            o.modifiers.clear(); o.data = new
        for p in o.data.polygons: p.use_smooth = True
        self.parts[tag] = o; return o

    def arr(self, o):
        n = len(o.data.vertices); c = np.zeros(n*3); o.data.vertices.foreach_get('co', c); c = c.reshape(-1, 3)
        nn = np.zeros(n*3); o.data.vertices.foreach_get('normal', nn); return c, nn.reshape(-1, 3)
    def put(self, o, c): o.data.vertices.foreach_set('co', np.asarray(c, float).ravel()); o.data.update()
    def smooth(self, o, it, fac=.5, mask=None):
        c, _ = self.arr(o); e = np.array([x.vertices[:] for x in o.data.edges])
        deg = np.bincount(e.ravel(), minlength=len(c))[:, None].clip(1)
        # keep open borders where they are
        ec = {}
        for p in o.data.polygons:
            for k in p.edge_keys: ec[k] = ec.get(k, 0)+1
        bord = np.zeros(len(c), bool)
        for k, v in ec.items():
            if v == 1: bord[list(k)] = True
        w = np.where(bord, 0., fac)[:, None]
        be = np.array([k for k, v in ec.items() if v == 1]).reshape(-1, 2); bdeg = np.bincount(be.ravel(), minlength=len(c))[:, None].clip(1)
        if mask is not None: w = w*mask[:, None]
        for _ in range(it):
            s = np.zeros_like(c); np.add.at(s, e[:, 0], c[e[:, 1]]); np.add.at(s, e[:, 1], c[e[:, 0]])
            c = c*(1-w) + (s/deg)*w
            if len(be):  # relax open borders along themselves so hems and openings are clean curves
                s = np.zeros_like(c); np.add.at(s, be[:, 0], c[be[:, 1]]); np.add.at(s, be[:, 1], c[be[:, 0]])
                c = np.where(bord[:, None], c*.5+.5*s/bdeg, c)
        self.put(o, c)

    def attr(self, o, name, val):
        a = o.data.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(val, dtype=np.float32))
    def rest_attr(self, o):
        c, _ = self.arr(o); a = o.data.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', c.astype(np.float32).ravel())

    def slots(self, o, mats, idx):
        for m in mats: o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index', np.asarray(idx, dtype=np.int32)); o.data.update()
    def fc(self, o): return np.array([p.center for p in o.data.polygons])

    def bind(self, o, solidify=0., subsurf=0, csmooth=0, bevel=0):
        o.parent = self.rig
        m = o.modifiers.new('arm', 'ARMATURE'); m.object = self.rig; m.use_deform_preserve_volume = True
        if csmooth:
            m = o.modifiers.new('cs', 'CORRECTIVE_SMOOTH'); m.iterations = csmooth; m.factor = .5; m.use_only_smooth = True
        if solidify:
            m = o.modifiers.new('sol', 'SOLIDIFY'); m.thickness = solidify; m.offset = -1
        if subsurf:
            m = o.modifiers.new('sub', 'SUBSURF'); m.levels = subsurf; m.render_levels = subsurf

    def ink(self, tags, t=.0028):
        for tg in tags:
            o = self.parts[tg]; k = len(o.data.materials)
            while len(o.data.materials) < 6: o.data.materials.append(ink_mat())
            m = o.modifiers.new('ink', 'SOLIDIFY'); m.thickness = t; m.offset = 1; m.use_flip_normals = True; m.use_rim = False; m.material_offset = 5; m.show_viewport = True
            if tg == 'body':      # no hull lines in the folds around the mouth: they read as scars when the face moves
                hd = self.j('Head'); g = o.vertex_groups.new(name='inkw'); c, _ = self.arr(o)
                for i, p in enumerate(c):
                    q = p-hd; w = sstep(.064, .078, abs(q[0])) if q[1] < -.02 and -.09 < q[2] < .115 else 1.
                    g.add([i], float(.30+.70*w), 'REPLACE')
                m.vertex_group = 'inkw'

    def weights_from(self, o, src):
        """copy skin weights from the nearest vertices of an already-weighted part"""
        kd = KDTree(len(src.data.vertices))
        for v in src.data.vertices: kd.insert(v.co, v.index)
        kd.balance(); gn = {g.index: g.name for g in src.vertex_groups}; bn = {x.name for x in self.rig.data.bones}
        for v in o.data.vertices:
            acc = {}; tot = 0
            for co, i, d in kd.find_n(v.co, 4):
                w = 1/(d+.004); tot += w
                for g in src.data.vertices[i].groups:
                    if gn[g.group] in bn: acc[gn[g.group]] = acc.get(gn[g.group], 0)+w*g.weight
            for k, w in acc.items():
                (o.vertex_groups.get(k) or o.vertex_groups.new(name=k)).add([v.index], w/tot, 'REPLACE')

    def newmesh(self, tag, verts, faces, mat, smooth=True):
        me = bpy.data.meshes.new(tag); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
        o = bpy.data.objects.new(f'{self.name}_{tag}', me); bpy.context.scene.collection.objects.link(o)
        me.materials.append(mat)
        for p in me.polygons: p.use_smooth = smooth
        self.parts[tag] = o; return o

    def tobone(self, o, bone):
        """rigid attachment that also works for objects with an existing mesh in rig space"""
        b = self.bones[bone].name; o.vertex_groups.clear(); g = o.vertex_groups.new(name=b)
        g.add(list(range(len(o.data.vertices))), 1., 'REPLACE'); o.parent = self.rig
        m = o.modifiers.new('arm', 'ARMATURE'); m.object = self.rig

    # -- cloth fold displacement --------------------------------------------------------------
    def folds(self, c, n, amp, seed, limb=None):
        """ridged diagonal folds; `limb` gives a per-vertex 0..1 emphasis (elbows, knees, hems)"""
        out = np.zeros(len(c))
        for i, p in enumerate(c):
            a = noise.noise(Vector((p[0]*7+seed, p[1]*7, p[2]*19+p[0]*8)))
            b = noise.noise(Vector((p[0]*13-seed, p[1]*13+3, p[2]*34-p[0]*15)))
            out[i] = (1-abs(a)*2.2)*.75+(1-abs(b)*2.2)*.35-.45
        if limb is not None: out = out*(.35+limb)
        return c+n*(out*amp)[:, None]

    def limbdist(self, c, names, r):
        d = np.min([np.linalg.norm(c-self.j(x), axis=1) for x in names], axis=0); return np.exp(-(d/r)**2)

    def spheres(self, tag, pts, rad, mat, bone, sub=1, squash=1.):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.)
        v0 = np.array([v.co for v in bm.verts]); f0 = [[v.index for v in f.verts] for f in bm.faces]; bm.free()
        V, F = [], []; rnd = random.Random(5)
        for (p, nr, r) in pts:
            q = Vector(nr).to_track_quat('Z', 'Y').to_matrix() @ Matrix.Rotation(rnd.random()*6.28, 3, 'Z')
            k = len(V)*len(v0); V.append((v0*[r, r, r*squash]) @ np.array(q).T + p); F += [[a+k for a in f] for f in f0]
        o = self.newmesh(tag, np.concatenate(V), F, mat); self.tobone(o, bone); return o

    # -- head ------------------------------------------------------------------------------------
    def head(self, skin, brow_ang, beard):
        cutz = self.j('Neck')[2]-.05
        wr = [self.j('LeftHand'), self.j('RightHand')]
        fa = [self.j('LeftForeArm'), self.j('RightForeArm')]
        short = self.name == 'Bouncer'
        def keep(p):
            p = np.array(p)
            if p[2] > cutz-.06 and abs(p[0]) < .17: return True
            k = 0 if p[0] > 0 else 1
            ax = wr[k]-fa[k]; L = np.linalg.norm(ax); t = np.dot(p-fa[k], ax)/L/L
            lim = -.62 if short else .72
            return t > lim and np.linalg.norm(p-wr[k]) < (.62 if short else .30) and abs(p[0]) > .22
        o = self.extract('body', 'body', 2, keep)
        c, n = self.arr(o)
        L = lambda g: self.co[sorted(self.members[g])]
        self.eyeL, self.eyeR = L('helper-l-eye').mean(0), L('helper-r-eye').mean(0)
        self.eyer = (L('helper-l-eye').max(0)-L('helper-l-eye').min(0))[2]/2
        lips = L('lips'); self.mouth = lips.mean(0); ez = self.eyeL[2]; ex = self.eyeL[0]
        x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]
        front = sstep(.02, -.02, n[:, 1])*(y < self.eyeL[1]+.03)
        # eyebrows: tapered stroke in face space
        u = (x-ex*.34)/(ex*1.62); t = np.clip(u, 0, 1)
        mid = ez+.0215+brow_ang*(t-.40)*.021-.012*np.maximum(t-.62, 0)**1.2*2.4
        wid = .0058*(1-.55*t)*np.where((u > 0) & (u < 1), 1, 0)
        brow = sstep(1.25, .75, np.abs(z-mid)/np.maximum(wid, 1e-5))*front*((u > -.02) & (u < 1.02))
        if self.name == 'Andile':  # scar through the left eyebrow
            sc = np.abs((c[:, 0]-ex*1.22)-(z-(ez+.022))*.35); insc = (z > ez+.008) & (z < ez+.047)
            scar = sstep(.0017, .0008, sc)*insc*front; brow = brow*(1-sstep(.0026, .0016, sc)*insc)
        else: scar = np.zeros(len(c))
        lipmask = np.zeros(len(c)); kd = KDTree(len(lips))
        for i, p in enumerate(lips): kd.insert(p, i)
        kd.balance()
        for i, p in enumerate(c):
            if abs(p[2]-self.mouth[2]) < .03 and abs(p[0]) < .05: lipmask[i] = kd.find(p)[2]
            else: lipmask[i] = 1
        lipmask = sstep(.0065, .001, lipmask)
        chin = lips[:, 2].min()
        # hair / beard density in head space
        top = self.H; earz = ez-.005; hy = self.j('Head')[1]
        ye = y-self.co[sorted(self.members['ears'])][:, 1].mean(); hairline = ez+.064-.052*sstep(-.062, -.034, ye)-.045*sstep(-.020, .02, ye)-.040*sstep(.02, .07, ye)
        cap = sstep(-.004, .004, z-hairline)*(z > ez-.075)*(np.linalg.norm(c[:, :2]-[0, hy], axis=1) < .2)
        ears = self.co[sorted(self.members['ears'])]; kde = KDTree(len(ears))
        for i, p in enumerate(ears): kde.insert(p, i)
        kde.balance(); eard = np.array([kde.find(p)[2] for p in c])
        jaw = sstep(self.mouth[2]+.052, self.mouth[2]+.030, z+np.maximum(x-.045, 0)*-.9)*(z > self.mouth[2]-.115)
        moust = (z > self.mouth[2]+.0125) & (z < self.mouth[2]+.024) & (x < .034) & (y < self.mouth[1]+.03)
        around = ((np.abs(z-self.mouth[2]+.002) < .0185) & (x < .038)) | ((z > self.mouth[2]) & (x < .054+(z-self.mouth[2])*.55) & (x > .034))
        bd = jaw*(y < hy+.030)*(n[:, 2] < .75)*(~around | moust)*((z < self.mouth[2]+.008) | moust | (x > .052))*(z > self.mouth[2]-.085)
        bd = np.clip(bd, 0, 1)*(eard > .008)
        self._head = dict(ez=ez, ex=ex, hy=hy)
        if beard: fuzz = bd*1.; hair = cap*.10*(z > ez+.02)
        else:
            fade = sstep(ez-.030, ez+.040, z); hair = cap*(.22+.78*fade)*(eard > .004)
            fuzz = bd*.20+((x < .012) & (z < chin-.006) & (z > chin-.030))*.22*front
        inner = ((x < .036) & (np.abs(z-self.mouth[2]) < .030) & (y > self.mouth[1]+.016) & (y < self.mouth[1]+.10)).astype(float)
        self.attr(o, 'inner', inner); self.attr(o, 'brow', brow); self.attr(o, 'lip', lipmask); self.attr(o, 'hair', hair); self.attr(o, 'fuzz', fuzz); self.attr(o, 'scar', scar)
        socket = np.exp(-(np.minimum(np.linalg.norm(c-self.eyeL, axis=1), np.linalg.norm(c-self.eyeR, axis=1))/.021)**4)
        self.attr(o, 'socket', socket)
        # taped knuckles
        tape = np.zeros(len(c))
        for k in (0, 1):
            side = 'Left' if k == 0 else 'Right'; ax = wr[k]-fa[k]; Ln = np.linalg.norm(ax); ax = ax/Ln
            tt = (c-wr[k])@ax; near = (np.sign(c[:, 0]) == (1 if k == 0 else -1)) & (np.abs(c[:, 0]) > .22)
            kn = np.linalg.norm(self.j(side+'HandMiddle1')-wr[k])
            tape = np.maximum(tape, near*sstep(-.075, -.070, tt)*sstep(kn+.022, kn+.016, tt))
        if self.name != 'Bouncer': tape *= 0
        self.attr(o, 'tape', tape)
        disp = brow*.0016
        if beard: disp = disp+fuzz*.010
        self.put(o, c+n*(disp+tape*.0018)[:, None]); self.rest_attr(o)
        o.data.materials.append(skin); self.bind(o)
        self.shape_expressions(o)
        rnd = random.Random(3); pts = []
        # curls: tiny clumps scattered on hair / beard faces
        tri = [(p.center, p.normal, p.area, list(p.vertices)) for p in o.data.polygons]
        dens = fuzz if beard else sstep(ez+.028, ez+.052, z)*cap
        for ce, no, ar, vs in tri:
            d = dens[vs].mean()
            if d < .35: continue
            cnt = ar*(760000 if beard else 520000)*d; cnt = int(cnt)+(rnd.random() < cnt % 1)
            vv = [Vector(c[i]) for i in vs]
            for _ in range(cnt):
                a, b2 = rnd.random(), rnd.random(); p = vv[0].lerp(vv[1], a).lerp(vv[-1].lerp(vv[2 % len(vv)], a), b2)
                r = rnd.uniform(.0014, .0024)
                if beard:
                    h = rnd.uniform(.004, .016)*d+(.012 if p.z < self.mouth[2]-.03 else 0)*rnd.random()
                    pts.append((np.array(p)+np.array(no)*h, no, r*1.05))
                else:
                    h = rnd.uniform(.001, .009)*d; pts.append((np.array(p)+np.array(no)*h, no, r))
        cu = self.spheres('curls', pts, 0, hair_mat(), 'Head', sub=1, squash=1.2)
        if beard: self.shape_expressions(cu)
        # eyes, lashes, teeth
        for s, e in (('L', self.eyeL), ('R', self.eyeR)):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=self.eyer*1.0)
            q = bpy.context.object; q.name = f'{self.name}_eye{s}'; q.data.transform(Matrix.Rotation(math.pi/2, 4, 'X'))
            for p in q.data.polygons: p.use_smooth = True
            q.data.materials.append(eye_mat()); q.parent = self.rig; q.parent_type = 'BONE'; hb = self.bones['Head']; q.parent_bone = hb.name
            q.matrix_parent_inverse = (hb.matrix_local @ Matrix.Translation((0, hb.length, 0))).inverted()
            q.location = e; self.parts['eye'+s] = q
        la = self.extract('lash', ['helper-l-eyelashes-1', 'helper-r-eyelashes-1'], 1)
        la.data.materials.append(flat((.006, .004, .004), .7)); self.bind(la); self.shape_expressions(la, 'lash')
        te = self.extract('teeth', ['helper-upper-teeth', 'helper-lower-teeth'], 1); te.data.materials.append(flat((.75, .70, .62), .25)); self.bind(te); self.shape_expressions(te)
        return o

    def shape_expressions(self, o, kind='skin'):
        """procedural face shapes (work on any mesh in rest space): yell, grit, squint, smirk, blink"""
        c, _ = self.arr(o); o.shape_key_add(name='Basis'); m = self.mouth
        eye = [self.eyeL, self.eyeR]
        def key(nm, d): k = o.shape_key_add(name=nm); k.data.foreach_set('co', (c+d).ravel()); k.value = 0
        x, y, z = c.T; fr = sstep(m[1]+.11, m[1]+.03, y)
        # jaw drop: rotate everything below the lip line about the ear axis
        piv = np.array([0, self._head['hy']+.005, m[2]+.035])
        low = sstep(m[2]+.0022, m[2]-.0022, z)
        lipz = np.exp(-((x/.034)**4))
        inner = low*(np.abs(x) < .09)*sstep(m[2]-.125, m[2]-.055, z)*sstep(piv[1]+.03, piv[1]-.03, y)
        side = sstep(.052, .018, np.abs(x)); w = np.where(z > m[2]-.022, inner*(.35+.65*side), inner)
        if o.name.endswith('teeth'): w = (z < m[2]-.0).astype(float)*1.
        a = math.radians(19); r = c-piv; ro = r.copy(); ro[:, 1] = r[:, 1]*math.cos(a)-r[:, 2]*math.sin(a); ro[:, 2] = r[:, 1]*math.sin(a)+r[:, 2]*math.cos(a)
        key('yell', (ro-r)*w[:, None])
        if o.name.endswith('teeth'): return
        up = (1-low)*np.exp(-(((x/.040)**2+((z-m[2]-.008)/.016)**2)))*fr
        d = np.zeros_like(c); d[:, 2] = up*.007-low*np.exp(-(((x/.040)**2+((z-m[2]+.008)/.016)**2)))*fr*.007
        d[:, 0] = np.sign(x)*np.exp(-(((np.abs(x)-.03)/.018)**2+((z-m[2])/.02)**2))*fr*.006; key('grit', d)
        d = np.zeros_like(c); s = np.exp(-(((x-.030)/.020)**2+((z-m[2])/.022)**2))*fr; d[:, 2] = s*.008; d[:, 0] = s*.004; key('smirk', d)
        ds = np.zeros_like(c); db = np.zeros_like(c); an = np.zeros_like(c)
        for e in eye:
            q = c-e; rad = np.exp(-((q[:, 0]/.024)**4+(q[:, 2]/.017)**4))*(q[:, 1] < 0)*fr**0
            ds[:, 2] += rad*(-np.sign(q[:, 2])*np.minimum(np.abs(q[:, 2]), .006))*.42
            db[:, 2] += rad*(-np.clip(q[:, 2]+.002, -.002, .013))*.92
            bw = np.exp(-((q[:, 0]/.030)**2+((q[:, 2]-.022)/.013)**2))*(q[:, 1] < 0)
            inn = sstep(.02, -.016, q[:, 0]*np.sign(e[0])); an[:, 2] += -bw*inn*.0085; an[:, 0] += -np.sign(e[0])*bw*inn*.0035
        key('squint', ds); key('blink', db); key('angry', an)

    # -- clothing --------------------------------------------------------------------------------
    def pants(self, mat, loose, belt_mat, zcuff):
        hip = self.j('LeftUpLeg')[2]; waist = hip+.095; kn = self.j('LeftLeg')[2]
        o = self.extract('pants', 'helper-tights', 2, lambda p: p[2] < waist and p[2] > zcuff and abs(p[0]) < .33 and not (p[2] > hip-.12 and abs(p[0]) > .27))
        c, n = self.arr(o); z = c[:, 2]
        self.smooth(o, 14); c, n = self.arr(o)
        leg = sstep(hip-.02, hip-.22, z); below = sstep(kn+.05, kn-.18, z)
        off = .010+loose*(.55*leg+.75*below)
        cuff = np.exp(-((z-zcuff-.018)/.020)**2); off = off*(1-.62*cuff)
        # cargo pockets on the outer thighs
        s = np.sign(c[:, 0]); lx = np.interp(z, [kn, hip], [abs(self.j('LeftLeg')[0]), abs(self.j('LeftUpLeg')[0])])
        outw = n[:, 0]*s; pz = (hip+kn)/2-.055
        pk = sstep(.55, .75, outw)*sstep(.098, .090, np.abs(z-pz))
        flap = sstep(.55, .75, outw)*sstep(.026, .020, np.abs(z-pz-.075))
        off = off+pk*.013+flap*.007
        crot = np.exp(-((c[:, 0]/.05)**2+((z-hip+.09)/.05)**2)); off = off*(1-.5*crot)
        em = self.limbdist(c, ['LeftLeg', 'RightLeg'], .15)+self.limbdist(c, ['LeftFoot', 'RightFoot'], .20)*1.3+self.limbdist(c, ['LeftUpLeg', 'RightUpLeg'], .13)*.6
        c = c+n*off[:, None]; self.put(o, c); self.smooth(o, 3); c, n = self.arr(o); c = self.folds(c, n, .0105, 3.1, em); self.put(o, c); self.smooth(o, 1)
        self.attr(o, 'edge', np.clip(np.exp(-((np.abs(z-pz)-.092)/.004)**2)*(outw > .5)+np.exp(-((z-pz-.050)/.003)**2)*(outw > .5), 0, 1))
        self.rest_attr(o); o.data.materials.append(mat); self.bind(o, solidify=.006, csmooth=3)
        b = self.extract('belt', 'helper-tights', 2, lambda p: waist-.045 < p[2] < waist+.004 and abs(p[0]) < .26)
        self.smooth(b, 6); c, n = self.arr(b); self.put(b, c+n*.017); self.rest_attr(b); b.data.materials.append(belt_mat); self.bind(b, solidify=.008)
        c, _ = self.arr(b); fy = c[np.abs(c[:, 0]) < .02][:, 1].min(); bz = waist-.021
        V, F = box((0, fy-.004, bz), (.030, .005, .021)); bk = self.newmesh('buckle', V, F, metal_mat((.75, .74, .70)), False); self.weights_from(bk, b); self.bind(bk)
        m = bk.modifiers.new('bv', 'BEVEL'); m.width = .003; m.segments = 2; bk.modifiers.move(1, 0)
        self.waist = waist; return o

    def torso(self, tag, mat, off, ztop, zbot, sleeve=None, opening=None, amp=.006, sm=10, seed=1., rib=None, solid=.006, sub=2, extra=None, keepf=None):
        """generic upper-body garment cut from the tights helper"""
        sh = [self.j('LeftArm'), self.j('RightArm')]; el = [self.j('LeftForeArm'), self.j('RightForeArm')]; wr = [self.j('LeftHand'), self.j('RightHand')]
        def along(p):
            k = 0 if p[0] > 0 else 1; a, b, d = sh[k], el[k], wr[k]
            t1 = np.dot(p-a, b-a)/np.dot(b-a, b-a); t2 = np.dot(p-b, d-b)/np.dot(d-b, d-b)
            return t1 if t2 < 0 else 1+t2
        def keep(p):
            p = np.array(p); arm = abs(p[0]) > abs(sh[0][0])-.0 and p[2] > el[0][2]-.35
            t = along(p) if abs(p[0]) > abs(sh[0][0])*.86 else -1
            if t > .08 and abs(p[0]) > .20:
                if sleeve is None: return False
                return t < sleeve
            if not (zbot < p[2] < ztop): return False
            if opening and p[1] < self.j('Spine')[1]-.02 and abs(p[0]) < opening(p[2]): return False
            return keepf(p) if keepf else True
        o = self.extract(tag, 'helper-tights', sub, keep)
        self.smooth(o, sm); c, n = self.arr(o); t = np.array([along(p) if abs(p[0]) > .17 else -1 for p in c])
        of = off(c, t) if callable(off) else np.full(len(c), off); c = c+n*of[:, None]
        if extra: c = extra(c, n, t)
        self.put(o, c); self.smooth(o, 2); c, n = self.arr(o)
        em = self.limbdist(c, ['LeftForeArm', 'RightForeArm'], .13)*1.2+self.limbdist(c, ['LeftArm', 'RightArm'], .12)*.7+np.exp(-((c[:, 2]-zbot-.07)/.07)**2)*.8
        ribm = np.zeros(len(c))
        if rib: ribm = rib(c, t)
        c = self.folds(c, n, amp, seed, em*(1-ribm)); self.put(o, c); self.smooth(o, 1)
        self.attr(o, 'edge', np.zeros(len(c))); self.attr(o, 'rib', ribm); self.rest_attr(o); o.data.materials.append(mat); self.bind(o, solidify=solid, csmooth=3)
        return o

    def shoes(self, upper, sole, top, trim=None, chunk=.0):
        an = self.j('LeftFoot')
        o = self.extract('shoes', 'helper-tights', 2, lambda p: p[2] < top and abs(p[0]) < .45)
        self.smooth(o, 8); c, n = self.arr(o); z = c[:, 2]
        toe = sstep(an[1]-.02, an[1]-.14, c[:, 1])
        c = c+n*(.011+chunk*.004+.004*toe)[:, None]; zmin = -.004
        low = sstep(.050, .022, c[:, 2]); s = np.sign(c[:, 0]); cx = s*np.interp(c[:, 1], [an[1]-.16, an[1]+.05], [abs(self.j('LeftToeBase')[0]), abs(an[0])])
        d = np.stack([c[:, 0]-cx, np.zeros(len(c)), np.zeros(len(c))], 1); d /= np.linalg.norm(d, axis=1)[:, None].clip(1e-6)
        c = c+d*(low*(.007+chunk*.004))[:, None]; c[:, 1] -= toe*low*.007
        c[:, 2] = np.where(c[:, 2] < .016, zmin+np.maximum(c[:, 2]-zmin, 0)*.15, c[:, 2])
        self.put(o, c); self.smooth(o, 1); f = self.fc(o)
        idx = np.where(f[:, 2] < .030+chunk*.004, 1, 0)
        if trim is not None:
            tz = f[:, 2]; ty = f[:, 1]-an[1]
            idx = np.where((idx == 0) & ((ty < -.115) | ((ty > .012) & (tz < .075)) | ((tz > .045) & (ty > -.10) & (ty < -.03) & (np.abs(tz-.052-(ty+.10)*.25) < .010))), 2, idx)
        self.attr(o, 'edge', np.zeros(len(c))); self.rest_attr(o)
        self.slots(o, [upper, sole]+([trim] if trim else []), idx); self.bind(o, solidify=.004)
        # laces
        V, F = [], []
        for sd in (1, -1):
            cc, nn = self.arr(o); m = (cc[:, 0]*sd > 0); ct = cc[m]
            for i in range(5 if top < .15 else 8):
                y = an[1]-.105+i*.017 if i < 5 else an[1]-.040+(i-5)*.004; zz = None
                near = ct[(np.abs(ct[:, 1]-y) < .008) & (ct[:, 2] > (.04 if i < 5 else .09+(i-5)*.028))]
                if len(near) < 4: continue
                if i < 5: p = near[near[:, 2].argmax()]
                else:
                    near = ct[np.abs(ct[:, 2]-(.105+(i-5)*.026)) < .008]; p = near[near[:, 1].argmin()]
                v, f = box((p[0], p[1]-.002, p[2]+.002), (.021, .0035, .0035)); k = len(V); V += list(v); F += [[a+k for a in q] for q in f]
        if V:
            la = self.newmesh('laces', V, F, flat((.80, .79, .76), .8) if trim else flat((.01, .01, .01), .6)); self.weights_from(la, o); self.bind(la)
        return o

    def surf(self, o):
        dg = bpy.context.evaluated_depsgraph_get(); return BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])

def box(c, h):
    c = np.array(c); h = np.array(h); V = [c+h*np.array(s) for s in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))]
    return V, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]

def tube(path, rads, seg=14, closed=False, up=(0, 0, 1)):
    """sweep an ellipse (rx, ry) along a path"""
    P = np.array(path); N = len(P); V, F = [], []
    for i in range(N):
        t = P[(i+1) % N]-P[i-1] if closed else P[min(i+1, N-1)]-P[max(i-1, 0)]
        t = t/np.linalg.norm(t); a = np.cross(t, up); a /= np.linalg.norm(a)+1e-9; b = np.cross(a, t)
        for k in range(seg):
            th = 2*math.pi*k/seg; V.append(P[i]+a*math.cos(th)*rads[i][0]+b*math.sin(th)*rads[i][1])
    for i in range(N if closed else N-1):
        for k in range(seg): F.append([i*seg+k, i*seg+(k+1) % seg, ((i+1) % N)*seg+(k+1) % seg, ((i+1) % N)*seg+k])
    return V, F

def drape(ch, tag, pts2d, on, mat, lift=.004, bone=None, thick=.004):
    """grid of (x,z) points projected from the front onto a garment"""
    bvh = ch.surf(on); V = []; R, C = pts2d.shape[:2]
    for r in range(R):
        for q in range(C):
            x, z = pts2d[r, q]; h = bvh.ray_cast(Vector((x, -1.2, z)), Vector((0, 1, 0)))
            y = h[0].y if h[0] else (V[-1][1]+lift if V else -.1); V.append((x, y-lift, z))
    F = [[r*C+q, r*C+q+1, (r+1)*C+q+1, (r+1)*C+q] for r in range(R-1) for q in range(C-1)]
    o = ch.newmesh(tag, V, F, mat); ch.rest_attr(o); ch.attr(o, 'edge', np.zeros(len(V))); ch.weights_from(o, on); ch.bind(o, solidify=thick); return o

def build_andile():
    ch = Char('Andile'); J = ch.j; nk = J('Neck')[2]; sp = J('Spine')[1]
    ch.head(skin_mat('SkinA', (.265, .108, .048), (.36, .13, .085)), 1.05, False)
    ch.pants(cloth('CargoA', (.018, .019, .023), .9, 420), .023, flat((.012, .010, .010), .45), .088)
    zb = ch.waist-.055
    hood = ch.torso('hoodie', cloth('HoodieA', (.46, .455, .48), .95, 260), lambda c, t: .015-.017*sstep(.08, .14, np.abs(c[:, 0]))*sstep(nk-.32, nk-.16, c[:, 2]), nk+.045, ch.waist-.012, None, amp=.007, seed=7.)
    op = lambda z: .060+.030*sstep(nk-.05, ch.waist, z)+.012*sstep(nk-.12, nk, z)
    cuff = lambda c, t: np.maximum(sstep(zb+.012+.052, zb+.012+.046, c[:, 2])*(np.abs(t) < 50)*(t < .3), sstep(1.80, 1.815, t))
    def off(c, t):
        r = cuff(c, t); w = sstep(.09, .16, np.abs(c[:, 0]))*sstep(nk-.30, nk-.14, c[:, 2])   # slim over the shoulder caps
        return np.where(t > .3, .011+.012*sstep(.5, 1.5, t), (.029*(1-w)+.015*w)+.010*np.exp(-((c[:, 2]-zb-.10)/.06)**2))*(1-.38*r)
    def pockets(c, n, t):
        z, x = c[:, 2], np.abs(c[:, 0]); f = (n[:, 1] < -.35)*(t < .25)
        zc = nk-.175; p = sstep(.046, .042, np.abs(x-.150+.0*x))*sstep(.048, .044, np.abs(z-zc))*f; fl = sstep(.050, .046, np.abs(x-.150))*sstep(.016, .013, np.abs(z-zc-.040))*f
        return c+n*(p*.004+fl*.006)[:, None]
    jk = ch.torso('jacket', cloth('JacketA', (.030, .100, .285), .75, 330, rib=(.012, .030, .085)), off, nk+.018, zb+.012, 1.97, op, amp=.0125, sm=12, seed=2.3, rib=cuff, solid=.009, extra=pockets)
    # lapels / collar: folded band following the neck and the front opening
    bv = ch.surf(jk); blue = jk.data.materials[0]
    for s in (1, -1):
        rows = []
        for i in range(12):
            z = nk-.004-.0165*i; w = np.interp(i, [0, 2, 4, 6, 11], [.050, .058, .062, .050, .004]); x0 = op(z)*.93
            rows.append([(s*(x0+w*k/5), z+.018*(k/5)*(i < 4)-(.012*(k/5) if i > 4 else 0)) for k in range(6)])
        g = np.array(rows); drape(ch, 'lapel'+('L' if s > 0 else 'R'), g if s < 0 else g[:, ::-1], jk, blue, .010, thick=.007)
        # brass-look buttons
    bt = []
    for s in (1, -1):
        for i in range(5):
            z = nk-.20-.052*i; x = s*(op(z)+.013); h = bv.ray_cast(Vector((x, -1.2, z)), Vector((0, 1, 0)))
            if h[0]: bt.append((np.array(h[0])+np.array([0, -.002, 0]), (0, -1, 0), .0062))
    b = ch.spheres('buttons', bt, 0, metal_mat((.55, .42, .22)), 'Spine2', 2, .45); b.modifiers.clear(); ch.weights_from(b, jk); ch.bind(b)
    # hood bunched on the shoulders behind the neck, open at the throat
    c0 = J('Neck')+np.array([0, .004, .035]); path, rad = [], []
    for i in range(40):
        a = -math.pi/2+.42+(2*math.pi-.84)*i/39; bk = .5+.5*math.sin(a)
        path.append(c0+np.array([math.cos(a)*(.092+.018*bk), math.sin(a)*(.088+.045*bk), -.050+.075*bk])); e = min(1, min(i, 39-i)/6+.35)
        rad.append(((.026+.020*bk)*e, (.030+.026*bk)*e))
    V, F = tube(path, rad, 18); V = np.array(V)
    for i, p in enumerate(V): V[i] += (p-path[i//18])*(.32*n3(p, 22, 4)+.25*n3(p, 45, 9))
    ho = ch.newmesh('hood', V, F, hood.data.materials[0]); ch.rest_attr(ho); ch.attr(ho, 'edge', np.zeros(len(V))); ch.attr(ho, 'rib', np.zeros(len(V))); ch.weights_from(ho, hood); ch.bind(ho, subsurf=1)
    # shirt-collar shadow, tie and drawstrings
    zs = np.linspace(nk+.012, ch.waist+.03, 22); wd = np.interp(np.linspace(0, 1, 22), [0, .07, .11, .8, 1], [.019, .024, .015, .037, .003])
    drape(ch, 'tie', np.array([[(w*k/3, z) for k in range(-3, 4)] for z, w in zip(zs, wd)]), hood, cloth('TieA', (.012, .014, .035), .45, 700), .010)
    for s in (1, -1):
        zz = np.linspace(nk-.005, nk-.150, 14); drape(ch, 'string'+str(s), np.array([[(s*(.047+.004*math.sin(i*.8))+k*.0028, z) for k in (-1, 0, 1)] for i, z in enumerate(zz)]), hood, flat((.62, .61, .62), .9), .007, thick=.005)
    ch.shoes(cloth('ShoeA', (.018, .045, .150), .5, 500), flat((.72, .71, .68), .55), .098, flat((.66, .66, .65), .45))
    # ucu: red and white beaded wrist band from his gogo
    ax = J('LeftHand')-J('LeftForeArm'); ax /= np.linalg.norm(ax); u = np.cross(ax, (0, 0, 1)); u /= np.linalg.norm(u); v = np.cross(ax, u); red, wh = [], []
    for r in range(3):
        for i in range(30):
            a = 2*math.pi*i/30; p = J('LeftHand')+ax*(.004+r*.0058)+(u*math.cos(a)*.0335+v*math.sin(a)*.0270); (red if (i+r) % 4 < 2 else wh).append((p, tuple(u*math.cos(a)+v*math.sin(a)), .0034))
    ch.spheres('ucuR', red, 0, flat((.60, .02, .015), .25), 'LeftHand', 1); ch.spheres('ucuW', wh, 0, flat((.85, .83, .78), .25), 'LeftHand', 1)
    ch.ink(['body', 'jacket', 'pants', 'shoes', 'hood', 'hoodie', 'tie']); bpy.data.objects.remove(ch.base); return ch

def build_bouncer():
    ch = Char('Bouncer'); J = ch.j; nk = J('Neck')[2]
    ch.head(skin_mat('SkinB', (.195, .072, .031), (.26, .085, .055)), 1.5, True)
    ch.pants(cloth('CargoB', (.013, .013, .015), .9, 420), .021, flat((.010, .009, .009), .4), .20)
    zb = ch.waist-.030
    tee = ch.torso('tee', cloth('TeeB', (.017, .018, .024), .9, 500), lambda c, t: np.where(t > .3, .010, .012), nk+.010, zb, .60, amp=.006, seed=5., sm=5)
    sx = abs(J('LeftArm')[0])
    def vk(p): return abs(p[0]) < sx*.80 and not (p[2] > nk-.085 and (abs(p[0]) < .078 or abs(p[0]) > .150)) and not (p[2] > nk-.24 and abs(p[0]) > sx*.72 and p[1] < 9 and p[2] > nk-.20)
    def plates(c, n, t):
        z, x = c[:, 2], np.abs(c[:, 0]); f = np.abs(n[:, 1]) > .45
        pl = sstep(.150, .143, x)*sstep(nk-.10, nk-.107, z)*sstep(nk-.215, nk-.208, z)*f
        pouch = np.zeros(len(c))
        for cx in (.052, .140): pouch = np.maximum(pouch, sstep(.039, .034, np.abs(x-cx))*sstep(.050, .045, np.abs(z-(nk-.325)))*(n[:, 1] < -.4))
        fl = pouch*sstep(nk-.302, nk-.297, z); strap = sstep(.010, .008, np.abs(z-(nk-.245)))*f
        return c+n*(pl*.010+pouch*.020+fl*.005+strap*.005)[:, None]
    vest = ch.torso('vest', cloth('VestB', (.030, .029, .030), .8, 240), .030, nk+.075, ch.waist+.012, None, amp=.003, sm=26, seed=9., solid=.014, extra=plates, keepf=vk)
    # SECURITY lettering, wrapped on the chest plate
    for back in (0, 1):
        cu = bpy.data.curves.new('sec', 'FONT'); cu.body = 'SECURITY'; cu.size = .066; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.offset = .0011; cu.space_character = 1.06; cu.resolution_u = 4
        to = bpy.data.objects.new('sec', cu); bpy.context.scene.collection.objects.link(to); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(to.evaluated_get(dg)); bpy.data.objects.remove(to)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces)
        for _ in range(2): bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .012], cuts=1)
        bm.to_mesh(me); bm.free(); bv = ch.surf(vest); V = []
        for v in me.vertices:
            x = v.co.x*(-1 if back else 1); z = nk-.158+v.co.y; h = bv.ray_cast(Vector((x, 1.2 if back else -1.2, z)), Vector((0, -1 if back else 1, 0))); y = h[0].y if h[0] else -.2
            V.append((x, y+(.0035 if back else -.0035), z))
        o = ch.newmesh('sec%d' % back, V, [p.vertices[:] for p in me.polygons], flat((.86, .86, .84), .6), False); ch.weights_from(o, vest); ch.bind(o)
    ch.shoes(leather((.010, .009, .009)), flat((.012, .012, .012), .7), .27, None, 1.)
    # wraparound shades (separate object so they can fly off)
    ez, ex = ch._head['ez'], ch._head['ex']; yb = ch.eyeL[1]-ch.eyer; V, F = [], []; N = 41
    for i in range(N):
        a = (i/(N-1)*2-1); x = a*.079; fr = abs(a); y = yb-.0165+.105*max(0, fr-.45)**1.6; zt = ez+.0165+.0015*fr; zlo = ez+.0165-(.0085+.0275*float(sstep(.03, .24, fr))*(1-.72*float(sstep(.55, 1.02, fr)))); hz = (zt-zlo)/2; zc = (zt+zlo)/2
        for k in range(7): kk = k/6*2-1; V.append((x, y+.004*kk*kk, zc+kk*hz))
    F = [[i*7+k, (i+1)*7+k, (i+1)*7+k+1, i*7+k+1] for i in range(N-1) for k in range(6)]
    g = ch.newmesh('shades', V, F, glass_mat()); m = g.modifiers.new('s', 'SOLIDIFY'); m.thickness = .003
    V2, F2 = [], []
    for s in (1, -1):
        y0 = V[0][1]; p = [(s*(.079+.001*i), y0+.011*i, ez+.004) for i in range(9)]; v, f = tube(p, [(.0018, .0045)]*9, 8); k = len(V2); V2 += v; F2 += [[a+k for a in q] for q in f]
    fr = ch.newmesh('frame', V2, F2, flat((.005, .005, .005), .3))
    for o in (g, fr): ch.tobone(o, 'Head')
    ch.ink(['body', 'tee', 'vest', 'pants', 'shoes', 'belt'])
    bpy.data.objects.remove(ch.base); return ch
