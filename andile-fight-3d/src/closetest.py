import sys, os, bpy, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
import numpy as np
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); bpy.ops.preferences.addon_enable(module='cycles'); import anim as A
s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 8; s.cycles.use_denoising = True; s.render.resolution_x = s.render.resolution_y = 400
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(c); s.camera = c; c.data.lens = 50
w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .6, .75, 1)
l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = 5; l.rotation_euler = (.9, .1, .7); s.collection.objects.link(l)
def cam(L, T, out): L = Vector(L); c.location = L; c.rotation_euler = (Vector(T)-L).to_track_quat('-Z', 'Y').to_euler(); s.render.filepath = out; bpy.ops.render.render(write_still=True)
bpy.data.objects['Bouncer'].location.y = 0
ra, rb = A.Rig(bpy.data.objects['Andile']), A.Rig(bpy.data.objects['Bouncer'])
pa = A.Clip(ra, '143_23', 120, 0, (0, 0)).pose(135).fist('Left').fist('Right').floor(); pb = A.Clip(rb, '02_05', 93, math.pi, (3, 0)).pose(150).fist('Left').fist('Right').floor()
A.key(ra, pa, 1, dict(angry=1, grit=1)); A.key(rb, pb, 1, dict(yell=1, angry=1)); s.frame_set(1); o = sys.argv[2]
P = pa.fk(); Q = pb.fk(); h = P['RightHand']; cam(h+[.1, -.55, .15], h+[.05, 0, 0], o+'0.png'); h = Q['RightHand']; cam(h+[-.35, -.5, .1], h, o+'1.png')
for r, p, k in ((ra, pa, 2), (rb, pb, 3)):
    h = p.fk()['Head']; f = p.D['Head']@np.array([.35, -1, 0]); cam(h+f*.75+[0, 0, .1], h+[0, 0, .09], o+f'{k}.png')
