"""Animations vidéo néon de HIKARI DARTS, générées dans Blender.

Une vidéo par moment : award_<nom>.mp4 (TON 80, HAT TRICK…), award (générique, sans texte),
game_start, winner, next_player. Fond noir pur : la borne peut superposer la vidéo à l'écran de jeu
(le noir devient transparent). Le halo lumineux (bloom) est ajouté après le rendu par
tools/videos/finaliser.py, pour garder le même rendu quelle que soit la version de Blender.

Utilisation (Blender 4.2 ou plus récent) :
    blender -b --python hikari_animations.py -- --out DOSSIER [--only award_ton80,winner] [--preview]
Dans Blender (onglet Scripting) : importer le module et appeler build('award_ton80') pour voir la scène.

Chaque animation est aussi enregistrée en .blend (DOSSIER/blend/) pour être retouchée à la main.
"""
import math
import os
import random
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
FPS = 30
RES = (1280, 720)

def lin(r, g, b):
    """Couleur d'écran (sRGB, comme dans l'interface web) -> couleur linéaire attendue par Blender."""
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return (f(r), f(g), f(b))


# couleurs de l'interface HIKARI (#39E6FF, #FF3DA8, #FFD23F…)
CYAN = lin(0.224, 0.902, 1.0)
MAGENTA = lin(1.0, 0.239, 0.659)
YELLOW = lin(1.0, 0.824, 0.247)
WHITE = (1.0, 1.0, 1.0)
PEARL = lin(0.86, 0.93, 1.0)      # blanc légèrement bleuté pour les textes blancs (moins de halo)
NIGHT = (0.03, 0.03, 0.045)       # lettres presque noires : seul le contour néon brille
GREEN = lin(0.239, 1.0, 0.545)
RED = lin(1.0, 0.239, 0.239)
VIOLET = lin(0.608, 0.361, 1.0)
ORANGE = lin(1.0, 0.55, 0.15)

# nom de fichier : (texte, couleur du texte, couleur du contour néon, couleur d'accent)
AWARDS = {
    'ton80': ('TON 80', YELLOW, MAGENTA, CYAN),
    'hat_trick': ('HAT TRICK', CYAN, YELLOW, RED),
    'high_ton': ('HIGH TON', MAGENTA, CYAN, YELLOW),
    'low_ton': ('LOW TON', CYAN, MAGENTA, YELLOW),
    'three_bed': ('THREE IN\nA BED', GREEN, CYAN, MAGENTA),
    'three_black': ('THREE IN\nTHE BLACK', NIGHT, RED, MAGENTA),
    'white_horse': ('WHITE\nHORSE', PEARL, CYAN, VIOLET),
    'marks9': ('9 MARKS', YELLOW, MAGENTA, CYAN),
    'marks8': ('8 MARKS', MAGENTA, CYAN, YELLOW),
    'marks7': ('7 MARKS', CYAN, YELLOW, MAGENTA),
    'marks6': ('6 MARKS', GREEN, CYAN, YELLOW),
    'marks5': ('5 MARKS', VIOLET, CYAN, MAGENTA),
    'shanghai': ('SHANGHAI', RED, YELLOW, CYAN),
    'jackpot': ('JACKPOT', YELLOW, GREEN, MAGENTA),
    'checkout': ('CHECK OUT', CYAN, YELLOW, MAGENTA),
    'killer': ('KILLER', RED, MAGENTA, YELLOW),
    'perfect': ('PARFAIT', PEARL, YELLOW, CYAN),
    'half': ('HALF-IT', VIOLET, RED, ORANGE),
}

ANIMATIONS = ['award_' + k for k in AWARDS] + ['award', 'game_start', 'winner', 'next_player']

# repères écran (caméra 50 mm à 12 m : 8,64 × 4,86 unités visibles ; 1 unité ≈ 222 px en 1080p)
Z_AWARD = 0.6        # texte de l'award ; le nom du joueur s'écrit dessous (70 % de la hauteur)
Z_START = 0.35       # GAME ON ; le nom du jeu s'écrit en bas (76 %)
Z_WINNER = 0.97      # WINNER ; les noms s'écrivent au milieu (56 %)
MAX_TEXT_W = 7.4


# ---------------------------------------------------------------------------------------- outils
def font_path():
    for name in ('Saira-BlackItalic.ttf',):
        for d in (HERE, os.getcwd()):
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
    return None


def reset_scene(frames):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, frames
    for engine in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    ee = scene.eevee
    for attr, val in (('taa_render_samples', 32), ('use_gtao', False), ('use_bloom', False)):
        if hasattr(ee, attr):
            setattr(ee, attr, val)
    try:
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.3
    except AttributeError:
        pass
    vs = scene.view_settings
    try:
        vs.view_transform = 'Standard'
        vs.look = 'None'
    except TypeError:
        pass
    world = bpy.data.worlds.new('Noir')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    if bg:
        bg.inputs['Color'].default_value = (0, 0, 0, 1)
        bg.inputs['Strength'].default_value = 0.0
    scene.world = world
    cam_data = bpy.data.cameras.new('Camera')
    cam_data.lens = 50
    cam = bpy.data.objects.new('Camera', cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0, -12, 0)
    cam.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = cam
    random.seed(7)
    return scene, cam


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def emission_material(name, color, strength=4.0, edge_white=0.0):
    """Émission pure ; edge_white > 0 éclaircit les bords (effet tube néon)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*color, 1)
    em.inputs['Strength'].default_value = strength
    if edge_white > 0:
        lw = nt.nodes.new('ShaderNodeLayerWeight')
        lw.inputs['Blend'].default_value = edge_white
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.inputs['A'].default_value = (*color, 1)
        mix.inputs['B'].default_value = (1, 1, 1, 1)
        nt.links.new(lw.outputs['Facing'], mix.inputs['Factor'])
        nt.links.new(mix.outputs['Result'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return mat


def strength_socket(mat):
    for n in mat.node_tree.nodes:
        if n.type == 'EMISSION':
            return n.inputs['Strength']
    return None


def key_strength(mat, frames_values, interp='BEZIER'):
    sock = strength_socket(mat)
    for f, v in frames_values:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=f)
    set_interp(mat.node_tree, interp)


def set_interp(idblock, interp, easing=None):
    ad = idblock.animation_data
    if not ad or not ad.action:
        return
    for fc in fcurves(ad.action):
        for k in fc.keyframe_points:
            k.interpolation = interp
            if easing:
                k.easing = easing


def fcurves(action):
    """Courbes d'une action, Blender 4.x (action.fcurves) ou 5.x (couches / canaux)."""
    if hasattr(action, 'fcurves') and action.fcurves is not None:
        try:
            return list(action.fcurves)
        except TypeError:
            pass
    out = []
    for layer in getattr(action, 'layers', []):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', []):
                out.extend(bag.fcurves)
    return out


def key(obj, path, frames_values, interp='BEZIER', easing=None):
    for f, v in frames_values:
        setattr(obj, path, v)
        obj.keyframe_insert(path, frame=f)
    if obj.animation_data and obj.animation_data.action:
        for fc in fcurves(obj.animation_data.action):
            if fc.data_path == path:
                for k in fc.keyframe_points:
                    k.interpolation = interp
                    if easing:
                        k.easing = easing


def text_object(name, body, size=1.0, extrude=0.12, bevel=0.025, fill=True, offset=0.0, bevel_res=3):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    fp = font_path()
    if fp:
        cu.font = bpy.data.fonts.load(fp, check_existing=True)
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.size = size
    cu.space_line = 0.95
    cu.extrude = extrude if fill else 0.0
    cu.bevel_depth = bevel
    cu.bevel_resolution = bevel_res
    cu.offset = offset
    if not fill:
        cu.fill_mode = 'NONE'
    obj = link(bpy.data.objects.new(name, cu))
    obj.rotation_euler = (math.radians(90), 0, 0)
    return obj


def fit_width(objs, max_w):
    bpy.context.view_layer.update()
    w = max(o.dimensions.x for o in objs)
    return min(1.0, max_w / w) if w > 0 else 1.0


def neon_title(body, fill_col, line_col, z, max_w=MAX_TEXT_W, size=1.25):
    """Texte néon : lettres en relief qui brillent + contour en tube néon d'une autre couleur."""
    core = text_object('Titre', body, size=size, extrude=0.10, bevel=0.018)
    core.data.materials.append(emission_material('Titre', fill_col, strength=0.85, edge_white=0.18))
    line = text_object('Contour', body, size=size, fill=False, bevel=0.022, offset=0.045, bevel_res=4)
    line.data.materials.append(emission_material('Contour', line_col, strength=1.4))
    k = fit_width([core, line], max_w)
    root = link(bpy.data.objects.new('Texte', None))
    root.location = (0, 0, z)
    for o in (core, line):
        o.parent = root
        o.scale = (k, k, k)
        o.location = (0, -0.06 if o is line else 0, 0)
    return root, core, line


def slam_in(root, start=1, hit=8, settle=13, hold_end=None, out_end=None, from_scale=2.8):
    """Arrivée en force (écrasement), légère respiration, puis sortie en grandissant."""
    key(root, 'scale', [(start, (from_scale,) * 3), (hit, (0.94,) * 3), (settle, (1.0,) * 3)], 'BEZIER')
    key(root, 'rotation_euler', [(start, (math.radians(-35), 0, math.radians(8))), (hit, (0, 0, 0))], 'BEZIER')
    if hold_end and out_end:
        key(root, 'scale', [(hold_end, (1.05,) * 3), (out_end, (1.3,) * 3)], 'BEZIER')


def fade(mat, pts):
    key_strength(mat, pts, 'LINEAR')


def ring(name, color, z, start, end, r0=0.3, r1=7.0, thick=0.025, strength=1.5, y=0.4):
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=thick, major_segments=96, minor_segments=8)
    t = bpy.context.active_object
    t.name = name
    t.location = (0, y, z)
    t.rotation_euler = (math.radians(90), 0, 0)
    mat = emission_material(name, color, strength)
    t.data.materials.append(mat)
    key(t, 'scale', [(start, (r0,) * 3), (end, (r1,) * 3)], 'BEZIER')
    fade(mat, [(start - 1, 0.0), (start, strength), (int(start + (end - start) * 0.5), strength * 0.6), (end, 0.0)])
    return t


def streaks(color, z, start, n=20, length=2.2, r0=0.6, r1=9.5, dur=16, strength=1.6, seed=1):
    """Traits de lumière qui partent du centre."""
    rnd = random.Random(seed)
    mat = emission_material('Traits', color, strength)
    objs = []
    for i in range(n):
        a = (i / n) * math.tau + rnd.uniform(-0.08, 0.08)
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        s = bpy.context.active_object
        s.name = f'Trait{i}'
        s.data.materials.append(mat)
        ln = length * rnd.uniform(0.6, 1.3)
        s.scale = (ln, 0.010, 0.012 * rnd.uniform(0.7, 1.3))
        s.rotation_euler = (0, -a, 0)
        d0, d1 = r0 * rnd.uniform(0.8, 1.2), r1 * rnd.uniform(0.7, 1.1)
        st = start + rnd.randint(0, 3)
        key(s, 'location', [(st, (math.cos(a) * d0, 0.3, z + math.sin(a) * d0)),
                            (st + dur, (math.cos(a) * d1, 0.3, z + math.sin(a) * d1))], 'BEZIER')
        objs.append(s)
    fade(mat, [(start - 1, 0.0), (start, strength), (start + dur, 0.0)])
    return objs


def sparks(colors, z, frame_start, frame_end, count=260, speed=7.0, life=34, gravity=0.35, seed=3, size=0.035):
    """Étincelles : un système de particules par couleur, petites sphères lumineuses."""
    for i, col in enumerate(colors):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0)
        inst = bpy.context.active_object
        inst.name = f'Etincelle{i}'
        inst.data.materials.append(emission_material(f'Etincelle{i}', col, 2.5))
        inst.location = (0, 0, -50)                          # modèle caché hors champ
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.25, location=(0, 0.2, z))
        em = bpy.context.active_object
        em.name = f'Emetteur{i}'
        mod = em.modifiers.new('Etincelles', 'PARTICLE_SYSTEM')
        ps = mod.particle_system.settings
        ps.count = count // len(colors)
        ps.frame_start, ps.frame_end = frame_start, frame_end
        ps.lifetime = life
        ps.lifetime_random = 0.5
        ps.emit_from = 'FACE'
        ps.normal_factor = speed
        ps.factor_random = speed * 0.4
        ps.effector_weights.gravity = gravity
        ps.render_type = 'OBJECT'
        ps.instance_object = inst
        ps.particle_size = size
        ps.size_random = 0.6
        ps.use_rotations = False
        mod.particle_system.seed = seed + i
        em.show_instancer_for_render = False
        em.show_instancer_for_viewport = False


def shake(cam, frame, amount=0.08, n=6, seed=5):
    rnd = random.Random(seed)
    pts = [(frame - 1, (0, -12, 0))]
    for i in range(n):
        a = amount * (1 - i / n)
        pts.append((frame + i, (rnd.uniform(-a, a), -12, rnd.uniform(-a, a))))
    pts.append((frame + n, (0, -12, 0)))
    key(cam, 'location', pts, 'LINEAR')


def flicker(mat, base, frames):
    """Petit grésillement du néon."""
    sock = strength_socket(mat)
    for f in frames:
        for df, v in ((0, base), (1, base * 0.25), (2, base)):
            sock.default_value = v
            sock.keyframe_insert('default_value', frame=f + df)


# ---------------------------------------------------------------------------------------- scènes
def scene_award(key_name):
    label, fill, line, accent = AWARDS[key_name] if key_name in AWARDS else (None, CYAN, MAGENTA, YELLOW)
    scene, cam = reset_scene(84)
    z = Z_AWARD
    if label:
        root, core, linec = neon_title(label, fill, line, z)
        slam_in(root, 1, 8, 13, hold_end=68, out_end=84)
        cm, lm = core.data.materials[0], linec.data.materials[0]
        fade(cm, [(1, 0.0), (4, 2.0), (8, 4.0), (14, 0.85), (68, 0.85), (82, 0.0)])
        fade(lm, [(1, 0.0), (6, 2.5), (9, 5.0), (16, 1.4), (66, 1.4), (78, 0.0)])
        flicker(lm, 1.4, (30, 47))
    ring('Onde1', accent, z, 8, 32)
    ring('Onde2', line, z, 11, 40, r1=9.0, thick=0.018, strength=1.2, y=0.6)
    streaks(WHITE, z, 8, n=18, seed=11)
    streaks(accent, z, 10, n=12, seed=12, strength=1.3)
    sparks([fill, accent, WHITE], z, 8, 13, count=300, speed=7.5)
    shake(cam, 8)
    return scene


def scene_game_start():
    scene, cam = reset_scene(72)
    z = Z_START
    root, core, linec = neon_title('GAME ON!', CYAN, MAGENTA, z, size=1.45)
    slam_in(root, 1, 8, 13, hold_end=58, out_end=72)
    cm, lm = core.data.materials[0], linec.data.materials[0]
    fade(cm, [(1, 0.0), (8, 4.0), (14, 0.85), (58, 0.85), (70, 0.0)])
    fade(lm, [(1, 0.0), (9, 5.0), (16, 1.4), (56, 1.4), (66, 0.0)])
    ring('Onde1', YELLOW, z, 8, 30)
    ring('Onde2', CYAN, z, 12, 38, r1=9.5, thick=0.018, strength=1.2, y=0.6)
    streaks(WHITE, z, 8, seed=21)
    sweep_bar(CYAN, z - 1.25, 14, 34, direction=1)
    sweep_bar(MAGENTA, z + 1.25, 16, 36, direction=-1)
    sparks([CYAN, MAGENTA, YELLOW], z, 8, 12, count=280)
    shake(cam, 8)
    return scene


def sweep_bar(color, z, start, end, direction=1, length=6.0, strength=1.7, y=0.5):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=length, vertices=12)
    b = bpy.context.active_object
    b.name = 'Barre'
    b.rotation_euler = (0, math.radians(90), 0)
    mat = emission_material('Barre', color, strength)
    b.data.materials.append(mat)
    x0, x1 = -9.0 * direction, 9.0 * direction
    key(b, 'location', [(start, (x0, y, z)), (end, (x1, y, z))], 'BEZIER')
    fade(mat, [(start - 1, 0.0), (start, strength), (end - 4, strength), (end, 0.0)])
    return b


def scene_next_player():
    scene, cam = reset_scene(39)
    # deux barres qui se croisent au-dessus et au-dessous du nom du joueur (écrit par la borne)
    sweep_bar(CYAN, 0.75, 1, 20, direction=1, length=7.0)
    sweep_bar(MAGENTA, -0.5, 3, 22, direction=-1, length=7.0)
    sweep_bar(WHITE, 0.78, 4, 21, direction=1, length=3.0, strength=1.4, y=0.3)
    sweep_bar(WHITE, -0.53, 6, 23, direction=-1, length=3.0, strength=1.4, y=0.3)
    # éclair horizontal derrière le nom
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    fl = bpy.context.active_object
    fl.name = 'Eclair'
    fl.rotation_euler = (math.radians(90), 0, 0)
    fl.location = (0, 1.0, 0.12)
    mat = emission_material('Eclair', CYAN, 1.0)
    fl.data.materials.append(mat)
    key(fl, 'scale', [(8, (0.2, 0.02, 1)), (16, (12.0, 0.02, 1)), (30, (14.0, 0.005, 1))], 'BEZIER')
    fade(mat, [(7, 0.0), (10, 2.0), (24, 0.8), (36, 0.0)])
    sparks([CYAN, MAGENTA, WHITE], 0.12, 10, 14, count=120, speed=4.0, life=24, gravity=0.1)
    return scene


def scene_winner():
    scene, cam = reset_scene(120)
    z = Z_WINNER
    root, core, linec = neon_title('WINNER', YELLOW, MAGENTA, z, size=1.35, max_w=6.6)
    slam_in(root, 1, 9, 15, hold_end=104, out_end=120)
    cm, lm = core.data.materials[0], linec.data.materials[0]
    fade(cm, [(1, 0.0), (9, 4.0), (16, 0.85), (104, 0.85), (118, 0.0)])
    fade(lm, [(1, 0.0), (10, 5.0), (18, 1.4), (100, 1.4), (114, 0.0)])
    flicker(lm, 1.4, (40, 76))
    rays(z, 9, 120)
    ring('Onde1', YELLOW, z, 9, 34, r1=8.0)
    ring('Onde2', CYAN, z, 13, 44, r1=10.0, thick=0.018, strength=1.2, y=0.6)
    streaks(WHITE, z, 9, seed=31)
    sparks([YELLOW, MAGENTA, CYAN], z, 9, 14, count=320, speed=8.0)
    confetti(16, 100)
    shake(cam, 9, amount=0.1)
    return scene


def rays(z, start, end, n=14, strength=0.15):
    """Rayons lents derrière le titre, en alternance cyan / magenta."""
    root = link(bpy.data.objects.new('Rayons', None))
    root.location = (0, 3.0, z)
    mats = [emission_material('RayonC', CYAN, strength), emission_material('RayonM', MAGENTA, strength)]
    for i in range(n):
        bpy.ops.mesh.primitive_plane_add(size=1.0)
        p = bpy.context.active_object
        p.name = f'Rayon{i}'
        p.data.materials.append(mats[i % 2])
        p.scale = (7.0, 0.09, 1)
        p.location = (3.5, 0, 0)
        piv = link(bpy.data.objects.new(f'Pivot{i}', None))
        piv.parent = root
        piv.rotation_euler = (0, i / n * math.tau, 0)
        p.parent = piv
        p.rotation_euler = (math.radians(90), 0, 0)
    key(root, 'rotation_euler', [(start, (0, 0, 0)), (end, (0, math.radians(40), 0))], 'LINEAR')
    for m in mats:
        fade(m, [(start, 0.0), (start + 8, strength), (end - 14, strength), (end, 0.0)])


def confetti(start, end, count=360):
    """Confettis qui tombent du haut, trois couleurs."""
    for i, col in enumerate((YELLOW, CYAN, MAGENTA)):
        bpy.ops.mesh.primitive_plane_add(size=1.0)
        inst = bpy.context.active_object
        inst.name = f'Confetti{i}'
        inst.scale = (1.0, 0.45, 1.0)
        inst.data.materials.append(emission_material(f'Confetti{i}', col, 1.0))
        inst.location = (0, 0, -50)
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0.5, 3.2))
        em = bpy.context.active_object
        em.name = f'Pluie{i}'
        em.scale = (9.0, 1.5, 1.0)
        mod = em.modifiers.new('Confettis', 'PARTICLE_SYSTEM')
        ps = mod.particle_system.settings
        ps.count = count // 3
        ps.frame_start, ps.frame_end = start, end - 30
        ps.lifetime = 90
        ps.emit_from = 'FACE'
        ps.normal_factor = 0.0
        ps.object_align_factor = (0, 0, -1.0)
        ps.factor_random = 0.6
        ps.effector_weights.gravity = 0.12
        ps.render_type = 'OBJECT'
        ps.instance_object = inst
        ps.particle_size = 0.06
        ps.size_random = 0.5
        ps.use_rotations = True
        ps.rotation_mode = 'NONE'
        ps.rotation_factor_random = 1.0
        ps.angular_velocity_mode = 'RAND'
        ps.angular_velocity_factor = 6.0
        mod.particle_system.seed = 40 + i
        em.show_instancer_for_render = False
        em.show_instancer_for_viewport = False


def build(name):
    if name.startswith('award_') or name == 'award':
        return scene_award(name[6:] if name.startswith('award_') else '')
    return {'game_start': scene_game_start, 'winner': scene_winner, 'next_player': scene_next_player}[name]()


# ---------------------------------------------------------------------------------------- rendu
def set_video_output(scene, path_noext):
    r = scene.render
    im = r.image_settings
    try:
        im.media_type = 'VIDEO'                 # Blender 5
    except (AttributeError, TypeError):
        pass
    im.file_format = 'FFMPEG'
    r.ffmpeg.format = 'MKV'
    r.ffmpeg.codec = 'H264'
    try:
        r.ffmpeg.constant_rate_factor = 'LOSSLESS'
    except TypeError:
        r.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'
    r.ffmpeg.audio_codec = 'NONE'
    im.color_mode = 'RGB'
    r.use_file_extension = True
    r.filepath = path_noext


def render(name, out_dir, preview=False):
    os.makedirs(os.path.join(out_dir, 'blend'), exist_ok=True)
    scene = build(name)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, 'blend', name + '.blend'))
    if preview:                                 # une image au moment fort, pour vérifier
        scene.frame_set(14 if name != 'next_player' else 12)
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = os.path.join(out_dir, name + '_apercu.png')
        bpy.ops.render.render(write_still=True)
        return scene.render.filepath
    tmp = os.path.join(out_dir, '_' + name + '_')
    set_video_output(scene, tmp)
    bpy.ops.render.render(animation=True)
    pre = '_' + name + '_'
    produced = [f for f in os.listdir(out_dir) if f.startswith(pre) and f[len(pre):len(pre) + 4].isdigit()]
    if not produced:
        raise RuntimeError('aucune vidéo produite pour ' + name)
    final = os.path.join(out_dir, name + '.mkv')
    os.replace(os.path.join(out_dir, produced[0]), final)
    return final


def main(argv):
    args = argv[argv.index('--') + 1:] if '--' in argv else []
    out = os.path.join(os.getcwd(), 'rendus')
    only, preview = None, False
    i = 0
    while i < len(args):
        if args[i] == '--out':
            out = args[i + 1]
            i += 1
        elif args[i] == '--only':
            only = [s.strip() for s in args[i + 1].split(',') if s.strip()]
            i += 1
        elif args[i] == '--preview':
            preview = True
        i += 1
    os.makedirs(out, exist_ok=True)
    todo = only or ANIMATIONS
    log = open(os.path.join(out, 'progression.txt'), 'a', encoding='utf-8')
    for n, name in enumerate(todo, 1):
        try:
            path = render(name, out, preview)
            log.write(f'OK {n}/{len(todo)} {name} {path}\n')
        except Exception as e:                  # on continue avec les autres
            log.write(f'ERREUR {name} : {e!r}\n')
        log.flush()
    log.write('FIN\n')
    log.close()


if __name__ == '__main__' and bpy.app.background:
    main(sys.argv)
