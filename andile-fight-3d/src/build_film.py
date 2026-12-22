"""python build_film.py film.blend  -> characters + set + animation in one file (plus fx.json)"""
import sys, os, bpy, json, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
bpy.ops.wm.open_mainfile(filepath=sys.argv[2]); bpy.ops.preferences.addon_enable(module='cycles')
import env, shots
t = time.time(); env.build(); shots.fx_build(); f = shots.Film(); f.run(); print('built', time.time()-t, 'frames', shots.TOTAL)
json.dump([{k: (v.tolist() if hasattr(v, 'tolist') else v) for k, v in e.items()} for e in f.fx], open(sys.argv[1]+'.fx.json', 'w'))
json.dump({f'{s}:{i}': {k: np.asarray(v).tolist() for k, v in d.items()} for (s, i), d in f.track.items()}, open(sys.argv[1]+'.track.json', 'w'))
bpy.context.scene.render.fps = 24; bpy.ops.wm.save_as_mainfile(filepath=sys.argv[1])
