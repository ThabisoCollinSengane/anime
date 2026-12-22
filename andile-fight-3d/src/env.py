"""Durban North Beach at golden hour: pier, sea, Golden Mile skyline, Moses Mabhida arch, palms, clouds.
Axes: the fight runs along X on the pier; +Y looks at the city and the low sun; -Y looks out to sea."""
import bpy, bmesh, math, random, numpy as np
from mathutils import Vector, Matrix, noise
from materials import NT, flat, metal_mat, cached

SUN_AZ, SUN_EL = math.radians(62), math.radians(13)      # azimuth from +X towards +Y
SUN = Vector((math.cos(SUN_AZ)*math.cos(SUN_EL), math.sin(SUN_AZ)*math.cos(SUN_EL), math.sin(SUN_EL)))
DECK_W, SEA_Z = 4.6, -4.2                                  # deck half width, sea level (deck top = 0)

def link(o): bpy.context.scene.collection.objects.link(o); return o
def mesh(name, V, F, mat, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], F); me.update()
    for m in (mat if isinstance(mat, (list, tuple)) else [mat]): me.materials.append(m)
    if smooth: me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    return link(bpy.data.objects.new(name, me))
class Acc:
    def __init__(self): self.V, self.F, self.I = [], [], []
    def box(self, c, h, rot=0., mi=0):
        k = len(self.V); cr, sr = math.cos(rot), math.sin(rot)
        for s in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)):
            x, y = s[0]*h[0], s[1]*h[1]; self.V.append((c[0]+x*cr-y*sr, c[1]+x*sr+y*cr, c[2]+s[2]*h[2]))
        for f in ([0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]): self.F.append([a+k for a in f]); self.I.append(mi)
    def tube(self, pts, r, seg=8, mi=0):
        P = [Vector(p) for p in pts]; k = len(self.V); rs = r if isinstance(r, (list, tuple, np.ndarray)) else [r]*len(P)
        for i, p in enumerate(P):
            t = (P[min(i+1, len(P)-1)]-P[max(i-1, 0)]).normalized(); a = t.cross(Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((1, 0, 0))).normalized(); b = a.cross(t)
            for s in range(seg): th = 2*math.pi*s/seg; self.V.append(tuple(p+(a*math.cos(th)+b*math.sin(th))*rs[i]))
        for i in range(len(P)-1):
            for s in range(seg): self.F.append([k+i*seg+s, k+i*seg+(s+1) % seg, k+(i+1)*seg+(s+1) % seg, k+(i+1)*seg+s]); self.I.append(mi)
    def obj(self, name, mat, smooth=False):
        o = mesh(name, self.V, self.F, mat, smooth); o.data.polygons.foreach_set('material_index', self.I); return o

def haze(m, amount=1., dist=900.):
    dist *= 1.9
    """aerial perspective: blend the surface towards warm horizon haze with camera distance"""
    t = m.t; out = t.nodes['Material Output']; src = out.inputs['Surface'].links[0].from_socket
    cd = m.n('ShaderNodeCameraData').outputs['View Distance']; f = m.math('MULTIPLY', m.math('SUBTRACT', 1., m.math('EXPONENT', m.math('MULTIPLY', cd, -1/dist))), amount)
    g = m.n('ShaderNodeNewGeometry').outputs['Incoming']; d = m.n('ShaderNodeVectorMath', {0: g, 1: tuple(-SUN)}, operation='DOT_PRODUCT').outputs['Value']
    c = m.mix(m.ramp(d, .2, 1.), (.36, .54, .78), (1.30, .74, .36)); e = m.n('ShaderNodeEmission', {'Color': c, 'Strength': .85})
    x = m.n('ShaderNodeMixShader', {0: f}); t.links.new(src, x.inputs[1]); t.links.new(e.outputs[0], x.inputs[2]); t.links.new(x.outputs[0], out.inputs['Surface']); return m.m

def world():
    w = bpy.data.worlds.new('sky'); bpy.context.scene.world = w; w.use_nodes = True; t = w.node_tree; m = NT.__new__(NT); m.t = t
    n = m.n; g = n('ShaderNodeNewGeometry').outputs['Incoming']; d = n('ShaderNodeVectorMath', {0: g, 'Scale': -1.}, operation='SCALE').outputs[0]
    z = n('ShaderNodeSeparateXYZ', {0: d}).outputs[2]; s = n('ShaderNodeVectorMath', {0: d, 1: tuple(SUN)}, operation='DOT_PRODUCT').outputs['Value']
    c = m.mix(m.ramp(z, .0, .20), (.62, .74, .80), (.17, .42, .74)); c = m.mix(m.ramp(z, .16, .75), c, (.035, .125, .40))
    warm = m.math('MULTIPLY', m.math('POWER', m.math('MAXIMUM', s, 0.), 5.), m.ramp(z, .50, .0)); c = m.mix(warm, c, (1.35, .72, .33))
    band = m.math('MULTIPLY', m.ramp(z, .13, .0), m.ramp(s, -1., .9)); c = m.mix(m.math('MULTIPLY', band, .55), c, (1.15, .66, .42))
    glow = m.math('ADD', m.math('MULTIPLY', m.math('POWER', m.math('MAXIMUM', s, 0.), 90.), 1.6), m.math('MULTIPLY', m.math('POWER', m.math('MAXIMUM', s, 0.), 2600.), 26.))
    # high cirrus streaks
    v = n('ShaderNodeVectorMath', {0: n('ShaderNodeVectorMath', {0: d, 1: n('ShaderNodeCombineXYZ', {0: m.math('ADD', z, .12), 1: m.math('ADD', z, .12), 2: 1.}).outputs[0]}, operation='DIVIDE').outputs[0], 1: (.55, 1.5, 0.)}, operation='MULTIPLY').outputs[0]
    ci = m.math('MULTIPLY', m.ramp(m.noise(v, 1.9, 7, .62), .53, .80), m.ramp(z, .05, .22)); c = m.mix(m.math('MULTIPLY', ci, .75), c, m.mix(m.ramp(s, -.2, .95), (.80, .84, .90), (1.5, 1.05, .72)))
    c = m.mix(1., c, n('ShaderNodeCombineColor', {0: glow, 1: m.math('MULTIPLY', glow, .74), 2: m.math('MULTIPLY', glow, .42)}).outputs[0], 'ADD')
    bg = t.nodes['Background']; t.links.new(c, bg.inputs[0]); bg.inputs[1].default_value = 1.
    l = link(bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))); l.data.energy = 8.0; l.data.color = (1, .66, .37); l.data.angle = math.radians(1.2); l.rotation_euler = SUN.to_track_quat('Z', 'Y').to_euler()
    f = link(bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'SUN'))); f.data.energy = 2.9; f.data.color = (1, .84, .70); f.data.angle = math.radians(35); f.rotation_euler = Vector((-.25, -1, .62)).to_track_quat('Z', 'Y').to_euler(); f.data.specular_factor = .35; f.visible_glossy = False
    return l

def sea():
    m = NT('sea'); geo = m.n('ShaderNodeNewGeometry').outputs['Position']; s = m.n('ShaderNodeSeparateXYZ', {0: geo})
    foam = m.n('ShaderNodeAttribute', attribute_name='foam').outputs['Color']
    tm = m.n('ShaderNodeValue'); tm.name = 'time'; tm.outputs[0].default_value = 0.
    crest = m.ramp(s.outputs[2], SEA_Z-.2, SEA_Z+1.5); c = m.mix(crest, (.002, .030, .062), (.006, .210, .230))
    shore = m.ramp(s.outputs[1], 45., 175.); c = m.mix(shore, c, (.030, .260, .270))
    p2 = m.n('ShaderNodeCombineXYZ', {0: m.math('MULTIPLY', s.outputs[0], .30), 1: m.math('SUBTRACT', s.outputs[1], m.math('MULTIPLY', tm.outputs[0], 2.2)), 2: m.math('MULTIPLY', tm.outputs[0], .25)}).outputs[0]
    # rolling breaker lines close to the beach, streaky foam elsewhere
    wn = m.math('MULTIPLY', m.noise(p2, .05, 3), 26.); ph = m.math('SINE', m.math('MULTIPLY', m.math('ADD', m.math('SUBTRACT', s.outputs[1], m.math('MULTIPLY', tm.outputs[0], 4.)), wn), .19))
    br = m.math('MULTIPLY', m.ramp(ph, .45, .92), m.ramp(s.outputs[1], 70., 120.)); lace = m.ramp(m.noise(p2, .8, 8, .72), .40, .58); br = m.math('MULTIPLY', br, m.math('ADD', m.math('MULTIPLY', lace, .7), .3))
    vor = m.n('ShaderNodeTexVoronoi', {'Vector': m.n('ShaderNodeVectorMath', {0: geo, 1: m.n('ShaderNodeTexNoise', {'Vector': geo, 'Scale': .35, 'Detail': 4.}).outputs[1]}, operation='ADD').outputs[0], 'Scale': .75}, feature='DISTANCE_TO_EDGE').outputs[0]
    web = m.math('MULTIPLY', m.ramp(vor, .07, .005), m.ramp(m.noise(geo, .055, 5, .6), .54, .70)); f = m.math('MAXIMUM', m.math('MAXIMUM', br, m.math('MULTIPLY', web, .85)), m.ramp(foam, .05, .5)); f = m.math('MINIMUM', f, 1.)
    c = m.mix(f, c, (.86, .90, .90)); h = m.math('ADD', m.noise(geo, 1.1, 9, .62), m.math('MULTIPLY', f, .35))
    ro = m.n('ShaderNodeMix', {0: f, 2: .10, 3: .8}).outputs[0]; em = m.mix(crest, (0, 0, 0), (.004, .055, .060))
    m.set(Base_Color=c, Roughness=ro, Normal=m.bump(h, .65, .30), IOR=1.33, Emission_Color=em, Emission_Strength=1.)
    mt = haze(m, .92, 1500.)
    me = bpy.data.meshes.new('sea'); o = link(bpy.data.objects.new('sea', me)); o.location = (-330, -330, SEA_Z); me.materials.append(mt)
    md = o.modifiers.new('oc', 'OCEAN'); md.geometry_mode = 'GENERATE'; md.repeat_x = 6; md.repeat_y = 6; md.resolution = md.viewport_resolution = 9; md.spatial_size = 110; md.size = 1.
    md.wave_scale = 1.15; md.wave_scale_min = .02; md.choppiness = 1.15; md.wind_velocity = 9; md.wave_alignment = .35; md.wave_direction = 1.2; md.random_seed = 4; md.use_foam = True; md.foam_layer_name = 'foam'; md.foam_coverage = .05; md.use_normals = False
    far = mesh('seafar', [(-5000, -6000, SEA_Z-.75), (5000, -6000, SEA_Z-.75), (5000, 400, SEA_Z-.75), (-5000, 400, SEA_Z-.75)], [[0, 1, 2, 3]], mt)
    return o

def deck():
    m = NT('deck'); g = m.n('ShaderNodeNewGeometry').outputs['Position']; s = m.n('ShaderNodeSeparateXYZ', {0: g})
    pl = m.math('MULTIPLY', s.outputs[0], 1/.19); idx = m.math('FLOOR', pl); fr = m.math('FRACT', pl)
    rnd = m.n('ShaderNodeTexWhiteNoise', {'W': idx}, noise_dimensions='1D').outputs[0]
    gv = m.n('ShaderNodeCombineXYZ', {0: m.math('MULTIPLY', s.outputs[0], 26.), 1: m.math('MULTIPLY', s.outputs[1], 1.6), 2: m.math('MULTIPLY', idx, 3.7)}).outputs[0]
    grain = m.noise(gv, 1.6, 6, .65); c = m.mix(grain, (.075, .046, .030), (.270, .185, .125)); c = m.mix(m.math('MULTIPLY', rnd, .55), c, (.150, .125, .105))
    gap = m.math('MAXIMUM', m.ramp(fr, .045, .012), m.ramp(fr, .955, .988)); wet = m.ramp(m.noise(g, .55, 5, .58), .46, .56)
    c = m.mix(m.math('MULTIPLY', wet, .62), c, (.018, .014, .013)); c = m.mix(gap, c, (.003, .002, .002))
    nails = m.n('ShaderNodeTexVoronoi', {'Vector': g, 'Scale': 1.}).outputs[0]
    h = m.math('SUBTRACT', m.math('MULTIPLY', grain, m.n('ShaderNodeMix', {0: wet, 2: .35, 3: .02}).outputs[0]), m.math('MULTIPLY', gap, 1.4))
    m.set(Base_Color=c, Roughness=m.n('ShaderNodeMix', {0: wet, 2: .58, 3: .055}).outputs[0], Normal=m.bump(h, .8, .012), Specular_IOR_Level=.6)
    a = Acc(); a.box((0, 0, -.10), (90, DECK_W, .10)); a.obj('deck', m.m)
    con = NT('pier_con'); gg = con.n('ShaderNodeNewGeometry').outputs['Position']; con.set(Base_Color=con.mix(con.noise(gg, 1.4, 6, .6), (.16, .15, .14), (.42, .39, .35)), Roughness=.85)
    a = Acc()
    for sgn in (1, -1): a.box((0, sgn*(DECK_W-.02), -.02), (90, .17, .14))
    for i in range(-9, 10):
        for sgn in (1, -1): a.tube([(i*9, sgn*3.6, 0), (i*9, sgn*3.6, -9)], .42, 14)
        a.box((i*9, 0, -.55), (.4, DECK_W, .35))
    a.obj('pier', con.m)
    # white tubular railings, lamp posts
    a = Acc(); y = DECK_W-.02
    for sgn in (1, -1):
        for z, r in ((1.08, .036), (.74, .020), (.42, .020)): a.tube([(-90, sgn*y, z), (90, sgn*y, z)], r, 10)
        for i in range(-45, 46): a.tube([(i*2, sgn*y, .08), (i*2, sgn*y, 1.08)], .030, 10)
    a.obj('rails', flat((.80, .79, .76), .35), True)
    a = Acc(); b = Acc()
    for i in range(-6, 7):
        for sgn in (1, -1):
            x = i*14+7; a.tube([(x, sgn*y, 0), (x, sgn*y, 3.9)], .055, 10); a.tube([(x, sgn*y, 3.85), (x, sgn*(y-.25), 4.12), (x, sgn*(y-.8), 4.16)], .035, 8); b.box((x, sgn*(y-.85), 4.10), (.13, .26, .045))
    a.obj('posts', flat((.055, .075, .085), .4), True); em = NT('lamp'); em.set(Emission_Color=(1, .62, .28, 1), Emission_Strength=16.); b.obj('lamps', em.m)
    # sign boards
    for (x, sgn, txt, sz) in ((-5.6, 1, 'NORTH BEACH PIER', .20), (17.5, 1, 'DURBAN', .30)):
        a = Acc(); a.box((x, sgn*(y+.06), .74), (1.25, .02, .30)); a.obj('board', flat((.015, .13, .24), .4))
        cu = bpy.data.curves.new('t', 'FONT'); cu.body = txt; cu.size = sz; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = .003; cu.materials.append(flat((.88, .86, .80), .5)); o = link(bpy.data.objects.new('t', cu)); o.location = (x, sgn*(y+.036), .74); o.rotation_euler = (math.pi/2, 0, 0)

def arch():
    """Moses Mabhida Stadium: bowl with slender ribs and the Y-split arch above it"""
    con = NT('stad'); con.set(Base_Color=(.80, .78, .74, 1), Roughness=.6); c = haze(con, .75, 1100.)
    mem = NT('memb'); mem.set(Base_Color=(.62, .64, .66, 1), Roughness=.5); mem = haze(mem, .75, 1100.); a = Acc(); RX, RY = 150, 118
    N = 90; V, F = [], []
    for i in range(N):
        th = 2*math.pi*i/N; hh = 34+9*math.cos(2*th)
        for k, (r, z) in enumerate(((.86, 0), (.97, .55), (1., 1.), (.80, 1.10), (.55, 1.02))): V.append((RX*r*math.cos(th), RY*r*math.sin(th), hh*z))
        a.tube([(RX*.88*math.cos(th), RY*.88*math.sin(th), 0), (RX*1.0*math.cos(th), RY*1.0*math.sin(th), hh*.55), (RX*1.02*math.cos(th), RY*1.02*math.sin(th), hh*1.03)], .9, 5)
    for i in range(N):
        for k in range(4): F.append([i*5+k, ((i+1) % N)*5+k, ((i+1) % N)*5+k+1, i*5+k+1])
    o1 = mesh('bowl', V, F, mem, True); L, H = 185, 122
    A = lambda u: Vector((L*u, 0, H*(1-u*u)))
    split = .28
    a.tube([A(u) for u in np.linspace(-1, split, 40)], [5.2]*40, 10)
    for s in (1, -1): a.tube([A(u)+Vector((0, s*46*((u-split)/(1-split))**1.25, 0)) for u in np.linspace(split, 1, 26)], np.linspace(4.6, 3.8, 26), 10)
    for u in np.linspace(-.66, .66, 25):
        p = A(u)
        for s in (1, -1): a.tube([tuple(p), (p.x*.82, s*RY*.74*math.sqrt(max(.02, 1-(p.x*.82/RX)**2)), 38)], .32, 4)
    o2 = a.obj('arch', c, True)
    for o in (o1, o2): o.location = (-95, 520, SEA_Z+4); o.rotation_euler = (0, 0, math.radians(-14))

def city():
    m = NT('tower'); tc = m.n('ShaderNodeNewGeometry'); s = m.n('ShaderNodeSeparateXYZ', {0: tc.outputs['Position']}); nz = m.n('ShaderNodeSeparateXYZ', {0: tc.outputs['Normal']})
    u = m.math('ADD', m.math('MULTIPLY', s.outputs[0], m.math('ABSOLUTE', nz.outputs[1])), m.math('MULTIPLY', s.outputs[1], m.math('ABSOLUTE', nz.outputs[0])))
    fu, fz = m.math('MULTIPLY', u, 1/4.2), m.math('MULTIPLY', s.outputs[2], 1/3.3); win = m.math('MULTIPLY', m.math('MULTIPLY', m.math('GREATER_THAN', m.math('FRACT', fu), .22), m.math('GREATER_THAN', m.math('FRACT', fz), .42)), m.math('LESS_THAN', nz.outputs[2], .5))
    rn = m.n('ShaderNodeTexWhiteNoise', {0: m.n('ShaderNodeCombineXYZ', {0: m.math('FLOOR', fu), 1: m.math('FLOOR', fz), 2: tc.outputs['Random Per Island']}).outputs[0]}, noise_dimensions='3D').outputs[0]
    isl = m.n('ShaderNodeValToRGB', {0: tc.outputs['Random Per Island']}); cr = isl.color_ramp; cr.interpolation = 'CONSTANT'; cols = [(.62, .52, .42), (.70, .66, .60), (.50, .30, .22), (.40, .47, .52), (.72, .60, .44), (.58, .58, .58)]
    while len(cr.elements) < 6: cr.elements.new(.5)
    for i, e in enumerate(cr.elements): e.position = i/6; e.color = (*cols[i], 1)
    c = m.mix(win, isl.outputs[0], (.05, .08, .11)); lit = m.math('MULTIPLY', win, m.math('GREATER_THAN', rn, .90))
    m.set(Base_Color=c, Roughness=m.n('ShaderNodeMix', {0: win, 2: .75, 3: .15}).outputs[0], Emission_Color=(1, .66, .30, 1), Emission_Strength=m.math('MULTIPLY', lit, 1.3)); mt = haze(m, .80, 850.)
    rnd = random.Random(11); a = Acc(); z0 = SEA_Z+3
    for row, (y, n, h0, h1) in enumerate(((225, 34, 26, 78), (300, 38, 30, 98), (390, 36, 30, 120))):
        for i in range(n):
            x = -720+1440*(i+rnd.random()*.7)/n
            if -330 < x < 130 and row == 2: continue
            h = rnd.uniform(h0, h1)*(.42 if -250 < x < 60 else .30 if 60 <= x < 330 else 1); w, d = rnd.uniform(10, 19), rnd.uniform(9, 14); a.box((x, y+rnd.uniform(-12, 12), z0+h/2), (w, d, h/2)); a.box((x, y, z0+h+1.8), (w*.4, d*.5, 1.8))
            if rnd.random() < .4: a.box((x+w*.6, y-3, z0+h*.36), (w*.7, d*.9, h*.36))
    a.obj('city', mt)
    sd = NT('sand'); sd.set(Base_Color=(.66, .48, .30, 1), Roughness=.95); sm = haze(sd, .7, 1100.)
    V = []; F = []; xs = np.linspace(-1400, 1400, 57)
    for x in xs:
        for y, z in ((165, SEA_Z-1.5), (178, SEA_Z+.3), (200, SEA_Z+2.6), (215, SEA_Z+3), (900, SEA_Z+3)): V.append((x, y+6*math.sin(x*.011), z))
    for i in range(56):
        for k in range(4): F.append([i*5+k, (i+1)*5+k, (i+1)*5+k+1, i*5+k+1])
    mesh('beach', V, F, sm, True)
    gr = NT('berea'); g = gr.n('ShaderNodeNewGeometry').outputs['Position']; gr.set(Base_Color=gr.mix(gr.noise(g, .03, 8, .7), (.018, .050, .015), (.095, .150, .040)), Roughness=.95); gm = haze(gr, .85, 1000.)
    V, F = [], []; nx, ny = 160, 26
    for i in range(nx):
        for j in range(ny):
            x, y = -2200+4400*i/(nx-1), 560+1000*j/(ny-1); t = j/(ny-1); V.append((x, y, SEA_Z+2+(1-(2*t-1)**2)*(95+75*noise.noise(Vector((x*.0021, 3, 1)))+22*noise.noise(Vector((x*.012, y*.012, 2))))+5*noise.noise(Vector((x*.05, y*.05, 0)))))
    for i in range(nx-1):
        for j in range(ny-1): F.append([i*ny+j, (i+1)*ny+j, (i+1)*ny+j+1, i*ny+j+1])
    mesh('berea', V, F, gm, True)

def palms():
    rnd = random.Random(4); tr = NT('trunk'); tr.set(Base_Color=(.16, .11, .07, 1), Roughness=.9); lf = NT('frond'); lf.set(Base_Color=(.045, .115, .022, 1), Roughness=.45, Subsurface_Weight=0.); mats = [haze(tr, .7, 1100.), haze(lf, .7, 1100.)]; me = []
    for k in range(3):
        a = Acc(); H = rnd.uniform(9, 12); bx = rnd.uniform(-1.4, 1.4); P = [(bx*(t**2), .4*t, H*t) for t in np.linspace(0, 1, 9)]; a.tube(P, np.linspace(.26, .14, 9), 7); top = Vector(P[-1])
        for f in range(17):
            az = f*2.4+rnd.random()*.4; el = rnd.uniform(-.1, 1.0); d = Vector((math.cos(az), math.sin(az), 0)); L = rnd.uniform(3.2, 4.3); pr = None
            for i in range(15):
                t = i/14; p = top+d*(L*t*math.cos(el*.6))+Vector((0, 0, L*(math.sin(el)*t-1.0*t*t))); sd = Vector((-d.y, d.x, 0)); w = .95*math.sin(math.pi*min(1, t*.93+.07))**.6
                if pr is not None:
                    for s in (1, -1):
                        q = len(a.V); mid = (p+pr)/2; a.V += [tuple(pr), tuple(p), tuple(mid+sd*s*w+d*.35+Vector((0, 0, -w*.62)))]; a.F.append([q, q+1, q+2]); a.I.append(1)
                pr = p
        o = a.obj('palm%d' % k, mats); o.location = (0, 0, -500); me.append(o.data)
    for i in range(64): o = link(bpy.data.objects.new('p', me[i % 3])); o.location = (-430+860*i/64+rnd.uniform(-4, 4), 204+rnd.uniform(-4, 7), SEA_Z+2.5); o.rotation_euler = (0, 0, rnd.random()*6.3); s = rnd.uniform(.9, 1.35); o.scale = (s, s, s)

def clouds():
    m = NT('cloud'); g = m.n('ShaderNodeNewGeometry'); nrm = g.outputs['Normal']; d = m.n('ShaderNodeVectorMath', {0: nrm, 1: tuple(SUN)}, operation='DOT_PRODUCT').outputs['Value']; up = m.n('ShaderNodeSeparateXYZ', {0: nrm}).outputs[2]
    c = m.mix(m.ramp(d, -.45, .55), (.33, .43, .68), (1.70, 1.08, .66)); c = m.mix(m.ramp(up, .1, -.7), c, (.30, .34, .48)); lw = m.n('ShaderNodeLayerWeight', {0: .35}).outputs[1]
    inc = m.n('ShaderNodeVectorMath', {0: g.outputs['Incoming'], 1: tuple(-SUN)}, operation='DOT_PRODUCT').outputs['Value']; rim = m.math('MULTIPLY', m.ramp(lw, .45, .95), m.ramp(inc, .3, .95)); c = m.mix(rim, c, (2.4, 1.6, .95))
    em = m.n('ShaderNodeEmission', {'Color': c, 'Strength': .92}); tr = m.n('ShaderNodeBsdfTransparent'); edge = m.ramp(lw, .97, .80); ms = m.n('ShaderNodeMixShader', {0: edge}); m.t.links.new(tr.outputs[0], ms.inputs[1]); m.t.links.new(em.outputs[0], ms.inputs[2]); m.t.links.new(ms.outputs[0], m.t.nodes['Material Output'].inputs[0]); mt = m.m; haze(m, .55, 5200.)
    rnd = random.Random(21); me = []
    for k in range(5):
        bm = bmesh.new()
        for i in range(34):
            t = rnd.gauss(0, .42); r = rnd.uniform(.16, .36)*(1-min(.75, abs(t))*.7); h = rnd.random()**1.4*(1-min(1, abs(t)*1.1))*.85; x = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r); bmesh.ops.translate(bm, verts=x['verts'], vec=(t, rnd.gauss(0, .12), max(0, h)))
        q = bpy.data.meshes.new('cl'); bm.to_mesh(q); bm.free(); o = link(bpy.data.objects.new('cl', q)); r = o.modifiers.new('r', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = .021; sm = o.modifiers.new('sm', 'SMOOTH'); sm.iterations = 2
        q2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); n = len(q2.vertices); co = np.zeros(n*3); no = np.zeros(n*3); q2.vertices.foreach_get('co', co); q2.vertices.foreach_get('normal', no); co = co.reshape(-1, 3); no = no.reshape(-1, 3)
        for i in range(n):
            p = Vector(co[i])+Vector((k*9, 0, 0)); b = abs(noise.noise(p*5))*.11+abs(noise.noise(p*12))*.055+abs(noise.noise(p*27))*.026; co[i] += no[i]*(b-.05)
            if co[i][2] < -.05: co[i][2] = -.05+(co[i][2]+.05)*.25
        q2.vertices.foreach_set('co', co.ravel()); q2.polygons.foreach_set('use_smooth', [True]*len(q2.polygons)); q2.materials.clear(); q2.materials.append(mt); q2.update(); me.append(q2)
    for i in range(34):
        az = 2*math.pi*(i+rnd.random()*.8)/34; far = rnd.random(); R = 2300+2300*far; s = rnd.uniform(420, 1050)*(.7+.6*far); o = link(bpy.data.objects.new('cloud', me[i % 5])); o.location = (R*math.cos(az), R*math.sin(az), rnd.uniform(70, 560)+120*far); o.scale = (s*1.25, s*.8, s*rnd.uniform(.55, .95)); o.rotation_euler = (0, 0, az+math.pi/2+(math.pi if rnd.random() < .5 else 0)); o.visible_shadow = False; o.visible_diffuse = False

def ships():
    hull = haze_mat('hull', (.09, .015, .012)); wh = haze_mat('shipw', (.7, .68, .64)); cols = [haze_mat('ct%d' % i, c) for i, c in enumerate(((.50, .06, .03), (.03, .16, .42), (.55, .33, .04), (.05, .28, .16)))]; rnd = random.Random(2)
    for x, y, r in ((-420, -1250, .25), (520, -1700, -.15), (90, -2300, .5)):
        a = Acc(); a.box((0, 0, 6), (105, 15, 8)); a.box((-82, 0, 27), (9, 13, 16), 0, 1); a.box((-84, 0, 47), (3, 4, 5), 0, 1)
        for i in range(12):
            for k in range(rnd.randint(2, 5)): a.box((-62+i*13.4, 0, 16.5+k*5.2), (6.2, 14, 2.5), 0, 2+rnd.randint(0, 3))
        o = a.obj('ship', [hull, wh]+cols); o.location = (x, y, SEA_Z-2); o.rotation_euler = (0, 0, r)
def haze_mat(n, c): m = NT(n); m.set(Base_Color=(*c, 1), Roughness=.6); return haze(m, .8, 2600.)

def build():
    s = world(); o = sea(); deck(); arch(); city(); palms(); clouds(); ships(); return dict(sun=s, sea=o)
def set_time(t):
    bpy.data.objects['sea'].modifiers['oc'].time = 20+t*1.15
    bpy.data.materials['sea'].node_tree.nodes['time'].outputs[0].default_value = t
