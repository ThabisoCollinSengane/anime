"""Cycles materials: painterly-anime PBR (saturated base colours, soft skin, woven cloth)."""
import bpy

class NT:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name); self.m.use_nodes = True; self.t = self.m.node_tree; self.b = self.t.nodes['Principled BSDF']
    def n(self, typ, inp=None, **kw):
        x = self.t.nodes.new(typ)
        for k, v in kw.items(): setattr(x, k, v)
        for k, v in (inp or {}).items():
            if hasattr(v, 'is_output'): self.t.links.new(v, x.inputs[k])
            else: x.inputs[k].default_value = v
        return x
    def set(self, **kw):
        for k, v in kw.items():
            k = k.replace('_', ' ')
            if hasattr(v, 'is_output'): self.t.links.new(v, self.b.inputs[k])
            else: self.b.inputs[k].default_value = v
    def attr(self, name): return self.n('ShaderNodeAttribute', attribute_name=name)
    def mix(self, f, a, b, mode='MIX'):
        x = self.n('ShaderNodeMix', data_type='RGBA', blend_type=mode); L = self.t.links
        for s, v in ((0, f), (6, a), (7, b)):
            if hasattr(v, 'is_output'): L.new(v, x.inputs[s])
            else: x.inputs[s].default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v
        return x.outputs[2]
    def math(self, op, a, b=0.): return self.n('ShaderNodeMath', {0: a, 1: b}, operation=op).outputs[0]
    def noise(self, vec, scale, detail=3, rough=.5): return self.n('ShaderNodeTexNoise', {'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough}).outputs[0]
    def ramp(self, f, a, b): return self.n('ShaderNodeMapRange', {0: f, 1: a, 2: b}).outputs[0]
    def bump(self, h, s, d=.002): return self.n('ShaderNodeBump', {'Height': h, 'Strength': s, 'Distance': d}).outputs[0]

_c = {}
def cached(f):
    def w(*a, **k):
        key = (f.__name__, repr(a), repr(k))
        if key not in _c: _c[key] = f(*a, **k)
        return _c[key]
    return w

@cached
def flat(col, rough, spec=.5):
    m = NT('flat'); m.set(Base_Color=(*col, 1), Roughness=rough); return m.m
@cached
def metal_mat(col): m = NT('metal'); m.set(Base_Color=(*col, 1), Metallic=1., Roughness=.28); return m.m
@cached
def leather(col):
    m = NT('leather'); r = m.attr('rest').outputs[1]; m.set(Base_Color=(*col, 1), Roughness=.32, Normal=m.bump(m.noise(r, 160), .5), Coat_Weight=.3); return m.m
@cached
def glass_mat():
    m = NT('shades'); m.set(Base_Color=(.004, .005, .008, 1), Roughness=.04, Coat_Weight=1., Specular_IOR_Level=.9); return m.m
@cached
def hair_mat(): m = NT('hair'); m.set(Base_Color=(.0075, .0055, .005, 1), Roughness=.62, Sheen_Weight=.12); return m.m

@cached
def cloth(name, col, rough, weave, rib=None):
    m = NT(name); r = m.attr('rest').outputs[1]
    big = m.ramp(m.noise(r, 9, 4), .3, .7); c = m.mix(big, tuple(x*.78 for x in col), tuple(min(1, x*1.18) for x in col))
    c = m.mix(m.attr('edge').outputs[2], c, tuple(x*.35 for x in col))
    h = m.n('ShaderNodeTexWave', {'Vector': r, 'Scale': weave/6, 'Distortion': 1.5}, bands_direction='DIAGONAL').outputs[1]
    h2 = m.math('ADD', m.math('MULTIPLY', h, .12), m.math('MULTIPLY', m.noise(r, 38, 4, .6), .9))
    if rib:
        ra = m.attr('rib').outputs[2]; c = m.mix(ra, c, rib)
    m.set(Base_Color=c, Roughness=rough, Normal=m.bump(h2, .45, .004), Sheen_Weight=.25, Sheen_Roughness=.5, Specular_IOR_Level=.3); return m.m

@cached
def skin_mat(name, col, lip):
    m = NT(name); r = m.attr('rest').outputs[1]
    v = m.ramp(m.noise(r, 22, 3), .3, .7); c = m.mix(v, tuple(x*.90 for x in col), tuple(x*1.12 for x in col))
    c = m.mix(m.math('MULTIPLY', m.attr('lip').outputs[2], .75), c, lip)
    c = m.mix(m.math('MULTIPLY', m.attr('socket').outputs[2], .15), c, tuple(x*.45 for x in col))
    c = m.mix(m.attr('scar').outputs[2], c, tuple(min(1, x*2.1+.03) for x in col))
    fz = m.math('MAXIMUM', m.attr('hair').outputs[2], m.attr('fuzz').outputs[2])
    speck = m.ramp(m.noise(r, 900, 1), .32, .62); fz2 = m.math('MULTIPLY', fz, m.math('ADD', m.math('MULTIPLY', speck, .35), .68))
    c = m.mix(m.math('MINIMUM', fz2, 1.), c, (.009, .0065, .006)); c = m.mix(m.attr('brow').outputs[2], c, (.006, .0045, .004))
    c = m.mix(m.attr('inner').outputs[2], c, (.045, .006, .006))
    tp = m.attr('tape').outputs[2]; w = m.n('ShaderNodeTexWave', {'Vector': r, 'Scale': 28., 'Distortion': 2.}).outputs[1]
    c = m.mix(tp, c, m.mix(w, (.50, .48, .44), (.72, .70, .66)))
    ro = m.n('ShaderNodeMix', {0: m.math('MAXIMUM', tp, fz), 2: .47, 3: .85}).outputs[0]
    m.set(Base_Color=c, Roughness=ro, Normal=m.bump(m.noise(r, 420, 2), .10, .001), Subsurface_Weight=.10, Subsurface_Radius=(.012, .005, .003), Subsurface_Scale=1., Coat_Weight=.05, Coat_Roughness=.35); return m.m

@cached
def eye_mat():
    m = NT('eye'); o = m.n('ShaderNodeTexCoord').outputs['Object']; s = m.n('ShaderNodeSeparateXYZ', {0: m.n('ShaderNodeVectorMath', {0: o}, operation='NORMALIZE').outputs[0]})
    rad = m.math('SQRT', m.math('ADD', m.math('POWER', s.outputs[0], 2.), m.math('POWER', s.outputs[2], 2.)))
    back = m.math('GREATER_THAN', s.outputs[1], 0.); rad = m.math('ADD', rad, back)
    c = m.mix(m.ramp(rad, .50, .47), (.80, .77, .73), (.014, .006, .003)); c = m.mix(m.ramp(rad, .44, .38), c, m.mix(m.ramp(rad, .2, .42), (.16, .062, .018), (.050, .018, .007)))
    c = m.mix(m.ramp(rad, .205, .18), c, (.001, .001, .001)); m.set(Base_Color=c, Roughness=.12, Coat_Weight=1., Coat_Roughness=.02); return m.m

@cached
def ink_mat():
    """inverted-hull ink line: visible only where the flipped shell faces away, and only to the camera"""
    m = NT('ink'); g = m.n('ShaderNodeNewGeometry').outputs['Backfacing']; lp = m.n('ShaderNodeLightPath').outputs['Is Camera Ray']
    e = m.n('ShaderNodeEmission', {'Color': (.012, .006, .010, 1), 'Strength': 1.}); t = m.n('ShaderNodeBsdfTransparent')
    f = m.math('MULTIPLY', m.math('SUBTRACT', 1., g), lp); x = m.n('ShaderNodeMixShader', {0: f}); m.t.links.new(t.outputs[0], x.inputs[1]); m.t.links.new(e.outputs[0], x.inputs[2]); m.t.links.new(x.outputs[0], m.t.nodes['Material Output'].inputs[0]); return m.m
