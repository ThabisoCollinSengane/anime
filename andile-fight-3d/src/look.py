"""Turntable look-dev render: python look.py out.png [full|face]"""
import sys, bpy, math, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
for m in ('bl_ext.user_default.mpfb', 'cycles'): bpy.ops.preferences.addon_enable(module=m)
import characters as C
who = sys.argv[4] if len(sys.argv) > 4 else 'AB'
a = C.build_andile() if 'A' in who else None; b = C.build_bouncer() if 'B' in who else None
if len(sys.argv) > 3 and sys.argv[3] != '-': bpy.ops.wm.save_as_mainfile(filepath=sys.argv[3])
s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 20; s.cycles.use_denoising = True; s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'
w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.22, .30, .42, 1)
for r, e, col in (((.95, .1, .7), 4.5, (1, .86, .68)), ((1.2, 0, 3.6), 5, (1, .62, .36))):
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'SUN')); l.data.energy = e; l.data.color = col; l.data.angle = .05; l.rotation_euler = r; s.collection.objects.link(l)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera = cam; cam.data.sensor_width = 36
mode = sys.argv[2]
def shot(loc, look, lens, res, out):
    from mathutils import Vector
    cam.location = loc; cam.rotation_euler = (Vector(look)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; s.render.resolution_x, s.render.resolution_y = res; s.render.filepath = out; bpy.ops.render.render(write_still=True)
out = sys.argv[1]
if a: a.rig.location.x = -.75
if b: b.rig.location.x = .75
if mode == 'none': sys.exit()
if mode == 'full': shot((-.6, -6.2, 1.25), (0, 0, .98), 62, (910, 700), out)
else:
    for ch, x, t in ((a, -.75, '_a'), (b, .75, '_b')):
        if not ch: continue
        shot((x+.42, -1.25, ch.H-.10), (x, 0, ch.H-.13), 60, (560, 560), out.replace('.png', t+'1.png'))
        shot((x-.02, -1.35, ch.H-.16), (x, 0, ch.H-.13), 60, (560, 560), out.replace('.png', t+'2.png'))
