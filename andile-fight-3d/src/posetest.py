import sys, os, bpy, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); bpy.ops.preferences.addon_enable(module='cycles'); import anim as A
s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 6; s.cycles.use_denoising = True; s.render.resolution_x = s.render.resolution_y = 330; s.render.threads_mode = 'FIXED'; s.render.threads = 2
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(c); s.camera = c; c.data.lens = 45
w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .6, .75, 1)
l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = 5; l.rotation_euler = (.9, .1, .7); s.collection.objects.link(l)
who = sys.argv[3]; oth = 'Bouncer' if who == 'Andile' else 'Andile'
for o in [bpy.data.objects[oth]]+list(bpy.data.objects[oth].children): o.hide_render = True
r = A.Rig(bpy.data.objects[who]); fs = 0 if who == 'Andile' else math.pi
for i, a in enumerate(sys.argv[4:]):
    n, ref, f = a.split(',')[:3]; cl = A.Clip(r, n, int(ref), fs); p = cl.pose(float(f)).fist('Left').fist('Right'); p.floor() if 'F' in a else None; A.key(r, p, i+1, dict(yell=1. if 'Y' in a else 0, angry=.7))
    s.frame_set(i+1); L = Vector((p.hip[0]+.6, p.hip[1]-4.6, 1.3)); c.location = L; c.rotation_euler = (Vector((p.hip[0], p.hip[1], .95))-L).to_track_quat('-Z', 'Y').to_euler(); s.render.filepath = f'{sys.argv[2]}_{who}{i}.png'; bpy.ops.render.render(write_still=True)
