"""Animations vidéo de HIKARI DARTS (version 3) : une mini-scène 3D à thème par award, rendue en Cycles.

    blender -b --python hikari_animations.py -- apercu  --only award_ton80 --frames 30,46,70 [--quality test]
    blender -b --python hikari_animations.py -- rendu   [--only a,b]     (images JPEG, reprend si interrompu)
    blender -b --python hikari_animations.py -- video   [--only a,b]     (assemble les images en .mkv)

Dossiers (à côté du script) : apercus/, images/<animation>/0001.jpg…, videos/<animation>.mkv, progression.txt.
Les scènes sont dans hk_scenes.py, les outils dans hk_kit.py. Le halo final et l'encodage pour la borne
sont faits par tools/videos/finaliser.py.
"""
import os
import sys
import time
import traceback

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import hk_scenes  # noqa: E402
import hk_board  # noqa: E402
import hk_fx3d  # noqa: E402

hk_scenes.SCENES.update(hk_board.SCENES)   # cible réaliste (scènes premium)
hk_scenes.SCENES.update(hk_fx3d.SCENES)    # effets 3D transparents joués par-dessus le jeu (PNG RGBA)


def rgba_output(sc):
    """Scènes à fond transparent : PNG RGBA au lieu de JPEG."""
    im = sc.render.image_settings
    im.file_format = 'PNG'
    im.color_mode = 'RGBA'
    im.color_depth = '8'
    im.compression = 15
    return '.png'

IMAGES = 'images3'   # dossier des images du rendu (images/, images2/ = rendus précédents)


def log(msg):
    with open(os.path.join(HERE, 'progression.txt'), 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S ') + msg + '\n')


def preview(name, frames, quality):
    sc = hk_scenes.SCENES[name](quality)
    gentle(sc)
    out = os.path.join(HERE, 'apercus')
    os.makedirs(out, exist_ok=True)
    im = sc.render.image_settings
    try:
        im.media_type = 'IMAGE'
    except (AttributeError, TypeError):
        pass
    im.file_format = 'JPEG'
    im.quality = 92
    ext = rgba_output(sc) if sc.get('rgba') else '.jpg'
    for fr in frames:
        sc.frame_set(fr)
        sc.render.filepath = os.path.join(out, f'{name}_{fr:03d}{ext}')
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        log(f'apercu {name} {fr} {time.time() - t0:.1f}s gpu={sc.get("gpu")}')


PAUSE = 3.0      # secondes de repos entre deux images (mode doux : la carte graphique refroidit)
THREADS = 4      # cœurs du processeur utilisés par Blender (préparation des images)


def gentle(sc):
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = THREADS


def render(name, quality):
    """Rendu image par image avec une pause entre chaque ; les images déjà faites sont sautées (reprise)."""
    from hk_kit import set_frames_output
    sc = hk_scenes.SCENES[name](quality)
    gentle(sc)
    folder = os.path.join(HERE, IMAGES, name)
    set_frames_output(sc, folder)
    ext = rgba_output(sc) if sc.get('rgba') else '.jpg'
    sc.render.use_overwrite = True
    sc.render.use_placeholder = False
    todo = [fr for fr in range(sc.frame_start, sc.frame_end + 1)
            if not (os.path.exists(os.path.join(folder, f'{fr:04d}{ext}')) and os.path.getsize(os.path.join(folder, f'{fr:04d}{ext}')) > 0)]
    if sc.get('rgba') and todo and todo[0] > sc.frame_start:   # particules : on resimule depuis le début
        todo = list(range(sc.frame_start, sc.frame_end + 1))
    if not todo:
        log(f'deja fait {name}')
        return
    t0 = time.time()
    log(f'debut {name} ({len(todo)} images a faire, gpu={sc.get("gpu")}, pause {PAUSE}s)')
    for fr in todo:
        sc.frame_set(fr)
        sc.render.filepath = os.path.join(folder, f'{fr:04d}')
        bpy.ops.render.render(write_still=True)
        time.sleep(PAUSE)
    log(f'fini {name} en {(time.time() - t0) / 60:.1f} min')


def video_assemble(name):
    folder = os.path.join(HERE, IMAGES, name)
    files = sorted(f for f in os.listdir(folder) if f.endswith('.jpg'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    img = bpy.data.images.load(os.path.join(folder, files[0]))
    w, h = img.size
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.fps = 30
    sc.frame_start, sc.frame_end = 1, len(files)
    sed = sc.sequence_editor_create()
    coll = sed.strips if hasattr(sed, 'strips') else sed.sequences
    st = coll.new_image(name, os.path.join(folder, files[0]), 1, 1)
    for f in files[1:]:
        st.elements.append(f)
    sc.view_settings.view_transform = 'Standard'
    r = sc.render
    im = r.image_settings
    try:
        im.media_type = 'VIDEO'
    except (AttributeError, TypeError):
        pass
    im.file_format = 'FFMPEG'
    r.ffmpeg.format = 'MKV'
    r.ffmpeg.codec = 'H264'
    try:
        r.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'
    except TypeError:
        r.ffmpeg.constant_rate_factor = 'HIGH'
    r.ffmpeg.audio_codec = 'NONE'
    out = os.path.join(HERE, 'videos')
    os.makedirs(out, exist_ok=True)
    r.filepath = os.path.join(out, '_' + name + '_')
    bpy.ops.render.render(animation=True)
    pre = '_' + name + '_'
    produced = [f for f in os.listdir(out) if f.startswith(pre)]
    os.replace(os.path.join(out, produced[0]), os.path.join(out, name + '.mkv'))
    log(f'video {name} ({len(files)} images)')


def main(argv):
    args = argv[argv.index('--') + 1:] if '--' in argv else []
    mode = args[0] if args else 'rendu'
    only, frames, quality = None, [1], None
    i = 1
    while i < len(args):
        if args[i] == '--only':
            only = [s.strip() for s in args[i + 1].split(',') if s.strip()]
            i += 1
        elif args[i] == '--frames':
            frames = [int(x) for x in args[i + 1].split(',')]
            i += 1
        elif args[i] == '--quality':
            quality = args[i + 1]
            i += 1
        elif args[i] == '--pause':          # repos entre deux images (s) ; 3 par défaut
            global PAUSE
            PAUSE = float(args[i + 1])
            i += 1
        i += 1
    todo = only or list(hk_scenes.SCENES)
    for name in todo:
        try:
            if mode == 'apercu':
                preview(name, frames, quality or 'apercu')
            elif mode == 'rendu':
                render(name, quality or 'final')
            elif mode == 'video':
                video_assemble(name)
        except Exception as e:  # noqa: BLE001
            log(f'ERREUR {name} : {e!r}\n{traceback.format_exc()}')
    log('FIN ' + mode)


if __name__ == '__main__' and bpy.app.background:
    main(sys.argv)
