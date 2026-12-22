"""python render.py film.blend outdir W H SPP THREADS frame|a-b|a-b:step ...   (skips frames already on disk)"""
import sys, os, bpy, json, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
blend, out, W, H, spp, th = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:7]); os.makedirs(out, exist_ok=True)
frames = []
for a in sys.argv[7:]:
    r, _, st = a.partition(':'); p = r.split('-'); frames += list(range(int(p[0]), int(p[-1])+1, int(st or 1)))
bpy.ops.wm.open_mainfile(filepath=blend); bpy.ops.preferences.addon_enable(module='cycles'); import shots, env
fx = json.load(open(blend+'.fx.json'))
for e in fx: e['org'] = np.array(e['org']); e['vec'] = np.array(e['vec'])
s = bpy.context.scene; r = s.render; r.engine = 'CYCLES'; c = s.cycles; c.samples = spp; c.use_adaptive_sampling = os.environ.get('AD', '1') == '1'; c.adaptive_threshold = .03; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_prefilter = 'FAST'
c.max_bounces = 4; c.diffuse_bounces = int(os.environ.get('DB', '1')); c.glossy_bounces = 2; c.transparent_max_bounces = 40; c.sample_clamp_indirect = 3.; c.use_light_tree = os.environ.get('LT', '0') == '1'; c.caustics_reflective = c.caustics_refractive = False; r.use_persistent_data = False
r.resolution_x, r.resolution_y = W, H; r.threads_mode = 'FIXED'; r.threads = th; r.use_motion_blur = os.environ.get('MB', '1') == '1'; r.motion_blur_shutter = .42; r.motion_blur_position = 'START'
s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Punchy'; s.view_settings.exposure = .62; r.image_settings.file_format = 'PNG'
for f in ('Andile', 'Bouncer'):
    for o in bpy.data.objects[f].children:
        o.cycles.use_deform_motion = True
sea = bpy.data.objects['sea']; sea.cycles.use_motion_blur = False
for n in ('drops', 'mist'): bpy.data.objects[n].cycles.use_motion_blur = False
for fr in frames:
    p = f'{out}/f{fr:04d}.png'
    if os.path.exists(p): continue
    t = time.time(); shot, i = shots.locate(fr); s.frame_set(shots.base(shot)+i); env.set_time(fr/24); shots.fx_update(fx, shot, i, s.camera.matrix_world.translation)
    r.filepath = p[:-4]+f'.tmp{os.getpid()}.png'; bpy.ops.render.render(write_still=True); os.replace(r.filepath, p); print('FRAME', fr, shot, i, round(time.time()-t, 2), flush=True)
