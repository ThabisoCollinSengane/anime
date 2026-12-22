# ANDILE: North Beach Pier

A 27-second 3D anime fight scene set on Durban's beachfront. Andile (C01) against the Bouncer (C05), using the looks from the ANDILE Cast Bible.

The finished film is `andile-north-beach-pier.mp4` (1080p, 24 fps, with sound).

## How it is made

Everything is code: Blender (as a Python module) for the 3D, numpy for the sound. No AI video.

| File | What it does |
| --- | --- |
| `src/characters.py`, `materials.py` | Builds Andile and the Bouncer, their clothes, faces and ink outlines |
| `src/env.py` | Pier, sea, clouds, city, Moses Mabhida arch, light |
| `src/bvh.py`, `anim.py` | Puts motion capture on the characters, plus punches, reactions and expressions |
| `src/shots.py` | The 12 shots: action, camera, water and sweat |
| `src/render.py` | Renders frames. Skips frames that already exist, so it can be stopped and restarted |
| `src/post.py` | Colour, glow, impact frames, speed lines, subtitles, title |
| `src/audio.py` | Music and sound effects, timed to the hits |

`look.py`, `stills.py`, `posetest.py` and `closetest.py` are test renders.

## Rebuild it

Needs Python with `bpy` (Blender 5.3), `numpy`, `scipy` and `pillow`, the MPFB2 Blender extension, the Inter fonts, `ffmpeg`, and the CMU motion-capture BVH files (set `MOCAP_DIR` to their folder).

```bash
cd src
python look.py test.png none chars.blend
python build_film.py film.blend chars.blend
python render.py film.blend frames 960 540 6 4 0-650
python post.py frames graded 1920 1080 0 651
python audio.py sound.wav
ffmpeg -framerate 24 -i graded/p%04d.png -i sound.wav -c:v libx264 -crf 19 -pix_fmt yuv420p -c:a aac -b:a 224k -shortest film.mp4
```

The render is 960x540, enlarged to 1080p. Pass `1920 1080` to `render.py` for a sharper version; it takes roughly four times as long.

## Credits

- Body base mesh: MakeHuman / MPFB2 (CC0)
- Motion: Carnegie Mellon University Graphics Lab Motion Capture Database, mocap.cs.cmu.edu (created with funding from NSF EIA-0196217)

The isiZulu lines ("Awudluli lapha." / "Sizobona.") should be checked by a first-language speaker.
