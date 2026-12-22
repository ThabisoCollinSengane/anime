import sys, os, bpy, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
if sys.argv[1] == 'build':
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.preferences.addon_enable(module='cycles'); import env; t = time.time(); env.build(); env.set_time(0); print('ENV', time.time()-t); bpy.ops.wm.save_as_mainfile(filepath=sys.argv[2]); sys.exit()
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); bpy.ops.preferences.addon_enable(module='cycles')
s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 10; s.cycles.use_denoising = True; s.render.resolution_x, s.render.resolution_y = 640, 360; s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Punchy'
s.cycles.max_bounces = 4; s.render.threads_mode = 'FIXED'; s.render.threads = 2
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(c); s.camera = c; c.data.clip_end = 20000
for a in sys.argv[3:]:
    n, x, y, z, u, v, w, l = a.split(','); L = Vector(map(float, (x, y, z))); c.location = L; c.rotation_euler = (Vector(map(float, (u, v, w)))-L).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = float(l); s.render.filepath = f'{sys.argv[2]}_{n}.png'; t = time.time(); bpy.ops.render.render(write_still=True); print('SHOT', n, time.time()-t)
