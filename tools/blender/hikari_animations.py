"""Animations vidéo de HIKARI DARTS (version 2) : vraies scènes 3D générées dans Blender.

Chaque award raconte ce qui vient de se passer, comme sur les bornes de bar : trois fléchettes en 3D
arrivent au ralenti dans une cible sombre aux anneaux néon et se plantent là où l'award a été fait
(3 × triple 20 pour TON 80, 3 bulls pour HAT TRICK…). Chaque case touchée s'allume. La caméra recule,
toute la cible s'illumine en vague, puis le titre s'écrase en lettres chromées ou dorées, avec un
contour néon et un reflet qui balaie les lettres. Fond transparent rendu en noir : la borne peut
superposer la vidéo à l'écran de jeu. Le halo et les traînées lumineuses sont ajoutés après le rendu
par tools/videos/finaliser.py.

    blender -b --python hikari_animations.py -- --out DOSSIER [--only award_ton80,winner] [--preview 8,30,56]

Chronologie (30 images/s) — les sons de tools/sons/generer_sons.py sont calés dessus :
  awards       impacts des fléchettes images 9, 19, 29 ; vague sur la cible 36-46 ; flash 42 ;
               titre écrasé image 48 ; fin image 96 (3,2 s)
  half         impacts 9, 19, 29 (rebonds) ; titre 48 ; le titre tombe à partir de 76
  checkout, killer : une seule fléchette au ralenti, impact image 22 ; titre 48
  game_start   la cible s'allume 4-30 ; titre écrasé image 34 ; fin image 78 (2,6 s)
  winner       titre écrasé image 12 ; trophée qui monte et tourne ; fin image 120 (4 s)
  next_player  fléchette qui traverse l'écran images 1-16 ; fin image 39 (1,3 s)
"""
import math
import os
import random
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
FPS = 30
RES = (1280, 720)


def lin(r, g, b):
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return (f(r), f(g), f(b))


CYAN = lin(0.224, 0.902, 1.0)
MAGENTA = lin(1.0, 0.239, 0.659)
YELLOW = lin(1.0, 0.824, 0.247)
WHITE = (1.0, 1.0, 1.0)
GREEN = lin(0.239, 1.0, 0.545)
RED = lin(1.0, 0.239, 0.239)
VIOLET = lin(0.608, 0.361, 1.0)
ORANGE = lin(1.0, 0.55, 0.15)
GOLD = (1.0, 0.70, 0.26)
CHROME = (0.92, 0.94, 1.0)

BOARD_ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
# rayons (1 unité = 100 mm, proportions d'une cible électronique)
R_DB, R_SB, R_T0, R_T1, R_D0, R_D1, R_RING = 0.11, 0.24, 0.97, 1.07, 1.60, 1.70, 2.12
RING_R = {'DB': 0.0, 'SB': 0.175, 'SI': 0.62, 'T': 1.02, 'SO': 1.34, 'D': 1.65, 'OUT': 1.92}

# texte, métal (or / chrome), couleur du contour néon, accent, fléchettes [(numéro, zone)]
AWARDS = {
    'ton80': ('TON 80', 'gold', MAGENTA, YELLOW, [(20, 'T'), (20, 'T'), (20, 'T')]),
    'hat_trick': ('HAT TRICK', 'chrome', YELLOW, CYAN, [(0, 'SB'), (0, 'DB'), (0, 'SB')]),
    'three_black': ('THREE IN\nTHE BLACK', 'gold', RED, RED, [(0, 'DB'), (0, 'DB'), (0, 'DB')]),
    'three_bed': ('THREE IN\nA BED', 'chrome', GREEN, GREEN, [(19, 'T'), (19, 'T'), (19, 'T')]),
    'white_horse': ('WHITE\nHORSE', 'chrome', CYAN, WHITE, [(20, 'T'), (19, 'T'), (18, 'T')]),
    'high_ton': ('HIGH TON', 'chrome', MAGENTA, MAGENTA, [(20, 'T'), (20, 'T'), (19, 'T')]),
    'low_ton': ('LOW TON', 'chrome', CYAN, CYAN, [(20, 'T'), (20, 'SO'), (20, 'SI')]),
    'marks9': ('9 MARKS', 'gold', MAGENTA, YELLOW, [(17, 'T'), (16, 'T'), (15, 'T')]),
    'marks8': ('8 MARKS', 'chrome', CYAN, MAGENTA, [(17, 'T'), (16, 'T'), (15, 'D')]),
    'marks7': ('7 MARKS', 'chrome', YELLOW, CYAN, [(17, 'T'), (16, 'T'), (15, 'SO')]),
    'marks6': ('6 MARKS', 'chrome', GREEN, CYAN, [(17, 'T'), (16, 'D'), (15, 'SO')]),
    'marks5': ('5 MARKS', 'chrome', VIOLET, CYAN, [(17, 'T'), (16, 'D'), (15, 'OUT')]),
    'shanghai': ('SHANGHAI', 'gold', RED, RED, [(20, 'SO'), (20, 'D'), (20, 'T')]),
    'jackpot': ('JACKPOT', 'gold', GREEN, YELLOW, [(0, 'DB'), (20, 'T'), (0, 'SB')]),
    'checkout': ('CHECK OUT', 'chrome', YELLOW, MAGENTA, [(16, 'D')]),
    'killer': ('KILLER', 'chrome', RED, RED, [(20, 'D')]),
    'perfect': ('PARFAIT', 'gold', YELLOW, CYAN, [(0, 'DB'), (0, 'DB'), (0, 'SB')]),
    'half': ('HALF-IT', 'chrome', RED, VIOLET, [(11, 'OUT'), (14, 'OUT'), (6, 'OUT')]),
    '': (None, 'chrome', MAGENTA, CYAN, [(19, 'T'), (0, 'SB'), (18, 'T')]),
}

ANIMATIONS = ['award_' + k for k in AWARDS if k] + ['award', 'game_start', 'winner', 'next_player']
IMPACTS = (9, 19, 29)
TITLE_HIT = 48
END_AWARD = 96


# ===================================================================================== outils
def font_path():
    for d in (HERE, os.getcwd()):
        p = os.path.join(d, 'Saira-BlackItalic.ttf')
        if os.path.exists(p):
            return p
    return None


def fcurves(action):
    """Courbes d'une action, Blender 4.x (action.fcurves) ou 5.x (couches / canaux)."""
    out = []
    try:
        out = list(action.fcurves)
    except (AttributeError, TypeError):
        pass
    if out:
        return out
    for layer in getattr(action, 'layers', []):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', []):
                out.extend(bag.fcurves)
    return out


def interp(idblock, mode='BEZIER', path=None):
    ad = idblock.animation_data
    if ad and ad.action:
        for fc in fcurves(ad.action):
            if path is None or fc.data_path == path:
                for k in fc.keyframe_points:
                    k.interpolation = mode


def key(obj, path, pts, mode='BEZIER'):
    for fr, v in pts:
        setattr(obj, path, v)
        obj.keyframe_insert(path, frame=fr)
    interp(obj, mode, path)


def key_input(owner, sock, pts, mode='LINEAR'):
    for fr, v in pts:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=fr)
    interp(owner.node_tree, mode)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def active():
    return bpy.context.view_layer.objects.active


def reset_scene(frames):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, frames
    for engine in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            sc.render.engine = engine
            break
        except TypeError:
            continue
    ee = sc.eevee
    for attr, val in (('taa_render_samples', 32), ('use_gtao', False), ('use_bloom', False),
                      ('use_shadows', True), ('use_raytracing', True)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except (AttributeError, TypeError):
                pass
    try:
        sc.render.use_motion_blur = True
        sc.render.motion_blur_shutter = 0.45
    except AttributeError:
        pass
    sc.render.film_transparent = False             # fond noir pur (le monde est noir pour la caméra)
    try:
        sc.view_settings.view_transform = 'Standard'
        sc.view_settings.look = 'None'
    except TypeError:
        pass
    make_world(sc)
    cam_data = bpy.data.cameras.new('Camera')
    cam_data.lens = 50
    cam = link(bpy.data.objects.new('Camera', cam_data))
    cam.location = (0, -12, 0)
    target = link(bpy.data.objects.new('Visee', None))
    c = cam.constraints.new('TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    sc.camera = cam
    random.seed(7)
    return sc, cam, target


def make_world(sc):
    """Environnement noir pour la caméra, mais reflété par l'or et le chrome : ciel blanc doré puis cyan,
    horizon net, sol magenta qui s'éteint (le look des lettres d'arcade). La valeur « Reflet » fait passer
    une barre blanche en diagonale : c'est l'éclat qui balaie le titre."""
    w = bpy.data.worlds.new('Studio')
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    X, Y, Z = sep.outputs['X'], sep.outputs['Y'], sep.outputs['Z']

    def mrange(v, lo, hi):
        r = nt.nodes.new('ShaderNodeMapRange')
        r.inputs['From Min'].default_value = lo
        r.inputs['From Max'].default_value = hi
        r.clamp = True
        nt.links.new(v, r.inputs['Value'])
        return r.outputs['Result']

    def mix(fac, a, b, blend='MIX'):
        m = nt.nodes.new('ShaderNodeMix')
        m.data_type = 'RGBA'
        m.blend_type = blend
        for sock, v in (('Factor', fac), ('A', a), ('B', b)):
            if isinstance(v, (int, float)):
                m.inputs[sock].default_value = v
            elif isinstance(v, tuple):
                m.inputs[sock].default_value = (*v, 1)
            else:
                nt.links.new(v, m.inputs[sock])
        return m.outputs['Result']

    def math(op, a, b):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    warm = (2.2, 1.9, 1.5)
    ciel = nt.nodes.new('ShaderNodeRGB')
    ciel.name = 'Ciel'
    ciel.outputs[0].default_value = (*[c * 1.3 for c in CYAN], 1)
    sky = mix(mrange(Z, 0.07, 0.7), warm, ciel.outputs[0])
    sol = nt.nodes.new('ShaderNodeRGB')
    sol.name = 'Sol'
    sol.outputs[0].default_value = (*[c * 1.1 for c in MAGENTA], 1)
    ground = mix(mrange(Z, 0.06, -0.35), sol.outputs[0], (0.0, 0.0, 0.0))
    col = mix(mrange(Z, 0.055, 0.075), ground, sky)
    # barre d'éclat en diagonale, déplacée par la valeur « Reflet »
    g = nt.nodes.new('ShaderNodeValue')
    g.name = 'Reflet'
    g.outputs[0].default_value = -3.0
    diag = math('SUBTRACT', math('ADD', X, math('MULTIPLY', Z, 0.8)), g.outputs[0])
    d = math('DIVIDE', diag, 0.06)
    stripe = math('EXPONENT', math('MULTIPLY', math('MULTIPLY', d, d), -1.0), 0)
    stripe = math('MULTIPLY', stripe, math('LESS_THAN', Y, 0.2))      # seulement derrière la caméra
    col = mix(stripe, col, (6.0, 6.0, 6.0))
    bg = nt.nodes.new('ShaderNodeBackground')
    nt.links.new(col, bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    black = nt.nodes.new('ShaderNodeBackground')
    black.inputs['Color'].default_value = (0, 0, 0, 1)
    lp = nt.nodes.new('ShaderNodeLightPath')
    mixs = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mixs.inputs['Fac'])
    nt.links.new(bg.outputs['Background'], mixs.inputs[1])
    nt.links.new(black.outputs['Background'], mixs.inputs[2])
    nt.links.new(mixs.outputs['Shader'], out.inputs['Surface'])
    sc.world = w


def glint(passes):
    """Éclat qui balaie le titre : passes = [(début, fin), ...]."""
    w = bpy.context.scene.world
    node = w.node_tree.nodes['Reflet']
    pts = []
    for a, b in passes:
        pts += [(a - 1, -3.0), (a, -1.6), (b, 1.6), (b + 1, -3.0)]
    for fr, v in pts:
        node.outputs[0].default_value = v
        node.outputs[0].keyframe_insert('default_value', frame=fr)
    interp(w.node_tree, 'LINEAR')


def fade_io(sc, end, fade_in=3, fade_out=8):
    """Fondu au noir au début et à la fin (exposition du film)."""
    vs = sc.view_settings
    for fr, v in ((1, -8.0), (1 + fade_in, 0.0), (end - fade_out, 0.0), (end, -8.0)):
        vs.exposure = v
        vs.keyframe_insert('exposure', frame=fr)
    interp(sc, 'LINEAR')


def area_light(name, loc, rot, energy, color=(1, 1, 1), size=3.0):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.color = color
    ld.size = size
    o = link(bpy.data.objects.new(name, ld))
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    return o


def principled(name, base, metallic=0.0, rough=0.4, emit=None, emit_strength=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metallic
    b.inputs['Roughness'].default_value = rough
    if emit is not None:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = emit_strength
    if coat and 'Coat Weight' in b.inputs:
        b.inputs['Coat Weight'].default_value = coat
    return m


def emission(name, color, strength=1.0, additive=True):
    """Matière lumineuse. Additive : la lumière s'ajoute à l'image, et à 0 l'objet devient invisible."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    e.inputs['Strength'].default_value = strength
    if additive:
        tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        add = nt.nodes.new('ShaderNodeAddShader')
        nt.links.new(tr.outputs[0], add.inputs[0])
        nt.links.new(e.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], o.inputs['Surface'])
        for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
            try:
                setattr(m, attr, val)
                break
            except (AttributeError, TypeError):
                continue
        try:
            m.use_transparent_shadow = True
        except AttributeError:
            pass
    else:
        nt.links.new(e.outputs[0], o.inputs['Surface'])
    return m


def no_shadow(obj):
    for attr in ('visible_shadow',):
        if hasattr(obj, attr):
            setattr(obj, attr, False)
    return obj


def emit_socket(m):
    for n in m.node_tree.nodes:
        if n.type == 'EMISSION':
            return n.inputs['Strength']
    for n in m.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n.inputs['Emission Strength']
    return None


def strength_keys(m, pts, mode='LINEAR'):
    key_input(m, emit_socket(m), pts, mode)


# ===================================================================================== cible
def polar(r, deg):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a))


def seg_angle(num):
    return 90 - 18 * BOARD_ORDER.index(num)


def seg_point(num, zone, rnd=None, slot=0, nslots=1):
    """Position (x, z) d'une fléchette dans une zone ; num = 0 pour les bulls. Plusieurs fléchettes dans la
    même zone (slot / nslots) sont réparties dans la case comme un vrai groupement."""
    rnd = rnd or random.Random(num * 7 + len(zone))
    if zone in ('DB', 'SB'):
        r = (rnd.uniform(0.025, 0.07) if zone == 'DB' else RING_R['SB'] + rnd.uniform(-0.025, 0.025))
        a = 70 + slot * 360 / max(nslots, 1) + rnd.uniform(-20, 20)
    else:
        r = RING_R[zone] + rnd.uniform(-0.015, 0.015)
        spread = (slot - (nslots - 1) / 2) * 5.0 if nslots > 1 else 0.0
        a = seg_angle(num) + spread + rnd.uniform(-1.2, 1.2)
    return polar(r, a)


def ring_mesh(name, r0, r1, a0, a1, steps=6, gap_deg=0.35, gap_r=0.006):
    """Une case de la cible (secteur d'anneau), dans le plan XY local."""
    bm = bmesh.new()
    a0g, a1g = a0 + gap_deg, a1 - gap_deg
    r0g, r1g = (r0 + gap_r) if r0 > 0 else 0.0, r1 - gap_r
    inner, outer = [], []
    for i in range(steps + 1):
        a = a0g + (a1g - a0g) * i / steps
        outer.append(bm.verts.new((*polar(r1g, a), 0)))
        inner.append(bm.verts.new((*polar(r0g, a), 0)) if r0g > 0 else None)
    if r0g > 0:
        for i in range(steps):
            bm.faces.new((inner[i], outer[i], outer[i + 1], inner[i + 1]))
    else:
        c = bm.verts.new((0, 0, 0))
        for i in range(steps):
            bm.faces.new((c, outer[i], outer[i + 1]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def board_material(name, base, glow, glow_base, holes=True):
    """Case de cible : plastique sombre perforé + lumière LED ; valeurs « Vague », « Force », « Base » animables."""
    m = principled(name, base, rough=0.55, emit=glow, emit_strength=glow_base)
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = 0.25
    tc = nt.nodes.new('ShaderNodeTexCoord')
    if holes:                                          # trous de cible électronique
        vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vor.inputs['Scale'].default_value = 55.0
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.45
        nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
        nt.links.new(vor.outputs['Distance'], bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])

    def math_node(op, a=None, b_=None):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = op
        if a is not None:
            if isinstance(a, (int, float)):
                n.inputs[0].default_value = a
            else:
                nt.links.new(a, n.inputs[0])
        if b_ is not None:
            if isinstance(b_, (int, float)):
                n.inputs[1].default_value = b_
            else:
                nt.links.new(b_, n.inputs[1])
        return n.outputs[0]

    def value(name_, v):
        n = nt.nodes.new('ShaderNodeValue')
        n.name = name_
        n.outputs[0].default_value = v
        return n.outputs[0]

    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], ln.inputs[0])
    d = math_node('DIVIDE', math_node('SUBTRACT', ln.outputs['Value'], value('Vague', -5.0)), 0.17)
    wave = math_node('EXPONENT', math_node('MULTIPLY', math_node('MULTIPLY', d, d), -1.0))
    total = math_node('ADD', math_node('MULTIPLY', wave, value('Force', 0.0)), value('Base', glow_base))
    nt.links.new(total, b.inputs['Emission Strength'])
    return m


def value_keys(m, node_name, pts, mode='BEZIER'):
    node = m.node_tree.nodes[node_name]
    for fr, v in pts:
        node.outputs[0].default_value = v
        node.outputs[0].keyframe_insert('default_value', frame=fr)
    interp(m.node_tree, mode)


class Board:
    def __init__(self):
        self.root = link(bpy.data.objects.new('Cible', None))
        self.root.rotation_euler = (math.radians(90), 0, 0)     # face vers la caméra (-Y)
        self.mats = {
            'SA': board_material('SimpleA', (0.012, 0.012, 0.016), CYAN, 0.0),
            'SB_': board_material('SimpleB', (0.010, 0.016, 0.035), CYAN, 0.0),
            'RA': board_material('AnneauA', (0.05, 0.005, 0.03), MAGENTA, 0.18),
            'RB': board_material('AnneauB', (0.005, 0.04, 0.06), CYAN, 0.18),
            'OB': board_material('BullExt', (0.005, 0.04, 0.03), GREEN, 0.25),
            'IB': board_material('BullInt', (0.06, 0.005, 0.01), RED, 0.35),
        }
        groups = {k: [] for k in self.mats}
        for i, num in enumerate(BOARD_ORDER):
            c = seg_angle(num)
            even = i % 2 == 0
            for (r0, r1, kind) in ((R_SB, R_T0, 'S'), (R_T0, R_T1, 'R'), (R_T1, R_D0, 'S'), (R_D0, R_D1, 'R')):
                k = ('SA' if even else 'SB_') if kind == 'S' else ('RA' if even else 'RB')
                groups[k].append(ring_mesh(f'c{num}{kind}{r0}', r0, r1, c - 9, c + 9))
        for i in range(20):
            groups['OB'].append(ring_mesh(f'ob{i}', R_DB, R_SB, i * 18, (i + 1) * 18, gap_deg=0.0))
            groups['IB'].append(ring_mesh(f'ib{i}', 0.0, R_DB, i * 18, (i + 1) * 18, gap_deg=0.0, gap_r=0.0))
        for k, meshes in groups.items():
            obj = self._join(f'Cases{k}', meshes)
            obj.data.materials.append(self.mats[k])
            mod = obj.modifiers.new('Epaisseur', 'SOLIDIFY')
            mod.thickness = 0.035
            mod.offset = 1.0
        couronne = self._join('Couronne', [ring_mesh(f'cr{i}', R_D1 + 0.01, R_RING, i * 18, (i + 1) * 18,
                                                      gap_deg=0.0, gap_r=0.0) for i in range(20)])
        couronne.data.materials.append(principled('Couronne', (0.006, 0.006, 0.008), rough=0.5))
        bpy.ops.mesh.primitive_cylinder_add(radius=R_RING + 0.06, depth=0.12, vertices=96, location=(0, 0, -0.07))
        back = active()
        back.data.materials.append(principled('Fond', (0.0, 0.0, 0.0), rough=0.9))
        back.parent = self.root
        self.numbers()

    def _join(self, name, meshes):
        bm = bmesh.new()
        for me in meshes:
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        obj = link(bpy.data.objects.new(name, me))
        obj.parent = self.root
        return obj

    def numbers(self):
        mat = principled('Chiffres', (0.85, 0.87, 0.95), metallic=0.6, rough=0.25, emit=(1, 1, 1), emit_strength=0.25)
        fp = font_path()
        for num in BOARD_ORDER:
            cu = bpy.data.curves.new(f'n{num}', 'FONT')
            cu.body = str(num)
            if fp:
                cu.font = bpy.data.fonts.load(fp, check_existing=True)
            cu.align_x, cu.align_y = 'CENTER', 'CENTER'
            cu.size = 0.26
            cu.extrude = 0.015
            o = link(bpy.data.objects.new(f'Num{num}', cu))
            x, y = polar(1.92, seg_angle(num))
            o.location = (x, y, 0.03)
            o.data.materials.append(mat)
            o.parent = self.root

    def overlay(self, num, zone, color, name):
        """Case qui s'allume quand une fléchette s'y plante."""
        if zone == 'OUT':
            return None
        if zone in ('DB', 'SB'):
            r0, r1 = (0.0, R_DB) if zone == 'DB' else (R_DB, R_SB)
            meshes = [ring_mesh(f'{name}{i}', r0, r1, i * 18, (i + 1) * 18, gap_deg=0.0, gap_r=0.0) for i in range(20)]
        else:
            r0, r1 = {'T': (R_T0, R_T1), 'D': (R_D0, R_D1), 'SI': (R_SB, R_T0), 'SO': (R_T1, R_D0)}[zone]
            c = seg_angle(num)
            meshes = [ring_mesh(name, r0, r1, c - 9, c + 9)]
        obj = self._join(name, meshes)
        obj.location = (0, 0, 0.040)
        m = emission(name, color, 0.0)
        obj.data.materials.append(m)
        return m

    def wave(self, start, end, peak=4.0, base_after=None):
        """Vague de lumière du centre vers l'extérieur sur toute la cible (comme les LED de la borne)."""
        for m in self.mats.values():
            value_keys(m, 'Vague', [(start, -0.3), (end, R_RING + 0.4)], 'LINEAR')
            value_keys(m, 'Force', [(start - 1, 0.0), (start, peak), (end, peak), (end + 1, 0.0)], 'LINEAR')
            if base_after is not None:
                b = m.node_tree.nodes['Base'].outputs[0].default_value
                value_keys(m, 'Base', [(start, b), (end, b * base_after)], 'LINEAR')


# ===================================================================================== fléchette
def make_dart(name, flight_col):
    """Fléchette (pointe en +Y local = vers la cible) : pointe acier, fût tungstène, grip, tige, ailettes."""
    root = link(bpy.data.objects.new(name, None))
    steel = principled(name + 'Acier', (0.8, 0.82, 0.86), metallic=1.0, rough=0.18)
    tung = principled(name + 'Tungstene', (0.55, 0.56, 0.6), metallic=1.0, rough=0.28)
    dark = principled(name + 'Noir', (0.02, 0.02, 0.025), metallic=0.8, rough=0.35)
    shaft = principled(name + 'Tige', flight_col, metallic=1.0, rough=0.25)
    flight = principled(name + 'Ailette', tuple(c * 0.4 for c in flight_col), rough=0.3, emit=flight_col, emit_strength=0.45)

    def cyl(r, depth, y, mat, verts=24):
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=(0, y, 0),
                                            rotation=(math.radians(90), 0, 0))
        o = active()
        o.data.materials.append(mat)
        o.parent = root
        return o

    bpy.ops.mesh.primitive_cone_add(radius1=0.012, radius2=0.0, depth=0.05, vertices=16, location=(0, -0.025, 0),
                                    rotation=(math.radians(-90), 0, 0))
    tip = active()
    tip.data.materials.append(steel)
    tip.parent = root
    cyl(0.012, 0.30, -0.20, steel, 16)                         # pointe
    cyl(0.046, 0.44, -0.57, tung, 32)                          # fût
    for k in range(6):                                         # grip
        bpy.ops.mesh.primitive_torus_add(major_radius=0.046, minor_radius=0.006, major_segments=32, minor_segments=6,
                                         location=(0, -0.42 - k * 0.05, 0), rotation=(math.radians(90), 0, 0))
        g = active()
        g.data.materials.append(dark)
        g.parent = root
    cyl(0.019, 0.36, -0.97, shaft, 16)                         # tige
    for k, rot in enumerate((0, 90)):                          # ailettes en croix
        bm = bmesh.new()
        prof = [(0.0, -1.00), (0.07, -1.05), (0.17, -1.24), (0.16, -1.40), (0.0, -1.34)]
        vs = [bm.verts.new((x, y, 0)) for x, y in prof]
        bm.faces.new(vs)
        vs2 = [bm.verts.new((-x, y, 0)) for x, y in prof]
        bm.faces.new(list(reversed(vs2)))
        me = bpy.data.meshes.new(name + f'Ail{k}')
        bm.to_mesh(me)
        bm.free()
        o = link(bpy.data.objects.new(name + f'Ail{k}', me))
        o.data.materials.append(flight)
        o.rotation_euler = (0, math.radians(rot), 0)
        o.parent = root
    return root


def throw(dart, cam_loc, target_xz, impact, flight_frames=7, seed=1, bounce=False):
    """Vol de la fléchette (de derrière la caméra jusqu'à la cible), rotation, puis petite vibration."""
    rnd = random.Random(seed)
    x, z = target_xz
    start = (cam_loc[0] + rnd.uniform(-0.8, 0.8), cam_loc[1] - 1.5, cam_loc[2] - 0.4)
    mid = ((start[0] + x) / 2, (start[1] - 0.06) / 2, (start[2] + z) / 2 + 0.35)
    t0 = impact - flight_frames
    key(dart, 'location', [(t0, start), ((t0 + impact) // 2, mid), (impact, (x, -0.06, z))], 'LINEAR')
    tilt = math.radians(rnd.uniform(6, 12))
    key(dart, 'scale', [(t0 - 1, (0.0, 0.0, 0.0)), (t0, (1, 1, 1))], 'CONSTANT')
    if bounce:                                                 # raté : rebondit et tombe
        key(dart, 'location', [(impact + 1, (x, -0.35, z + 0.05)), (impact + 6, (x + 0.2, -1.1, z - 0.4)),
                               (impact + 16, (x + 0.4, -1.8, z - 3.5))], 'LINEAR')
        key(dart, 'rotation_euler', [(t0, (0, math.radians(-540), 0)), (impact, (-tilt, 0, 0)), (impact + 1, (-tilt, 0, 0)),
                                     (impact + 16, (math.radians(-160), 0, math.radians(40)))], 'LINEAR')
    else:
        pts = [(t0, (0, math.radians(-540), 0)), (impact, (-tilt, 0, 0))]
        pts += [(impact + i, (-tilt + math.radians(5) * math.exp(-i / 3) * (1 if i % 2 else -1), 0, 0)) for i in range(1, 9)]
        key(dart, 'rotation_euler', pts, 'LINEAR')


# ===================================================================================== effets
def text_object(name, body, size=1.0, extrude=0.16, bevel=0.03, fill=True, offset=0.0, bevel_res=4):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    fp = font_path()
    if fp:
        cu.font = bpy.data.fonts.load(fp, check_existing=True)
    cu.align_x, cu.align_y = 'CENTER', 'CENTER'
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


def metal_title(body, metal, line_col, loc, max_w, size=1.2):
    """Titre en métal (or ou chrome) avec contour en tube néon."""
    base = GOLD if metal == 'gold' else CHROME
    core = text_object('Titre', body, size=size)
    mat = principled('Metal', base, metallic=1.0, rough=0.12 if metal == 'gold' else 0.06, coat=0.6)
    core.data.materials.append(mat)
    line = text_object('Contour', body, size=size, fill=False, bevel=0.02, offset=0.05)
    lm = emission('Neon', line_col, 1.6)
    line.data.materials.append(lm)
    bpy.context.view_layer.update()
    k = min(1.0, max_w / max(core.dimensions.x, 0.01))
    root = link(bpy.data.objects.new('Texte', None))
    root.location = loc
    for o in (core, line):
        o.parent = root
        o.scale = (k, k, k)
    line.location = (0, -0.09, 0)
    return root, mat, lm


def slam(root, hit, from_scale=2.6, settle=6, hold_end=None, out_end=None, drop=False):
    pts = [(hit - 6, (0, 0, 0)), (hit - 5, (from_scale,) * 3), (hit, (0.93,) * 3), (hit + settle, (1.0,) * 3)]
    if hold_end and out_end and not drop:
        pts += [(hold_end, (1.04,) * 3), (out_end, (1.10,) * 3)]
    key(root, 'scale', pts, 'BEZIER')
    rot = [(hit - 5, (math.radians(-40), 0, math.radians(10))), (hit, (0, 0, 0))]
    if hold_end and out_end and drop:                          # le titre tombe (raté)
        loc = tuple(root.location)
        key(root, 'location', [(hold_end, loc), (out_end, (loc[0], loc[1], loc[2] - 4.0))], 'BEZIER')
        rot += [(hold_end, (0, 0, 0)), (out_end, (math.radians(25), 0, math.radians(-28)))]
    key(root, 'rotation_euler', rot, 'BEZIER')


def ring(name, color, loc, start, end, r0=0.2, r1=6.0, thick=0.022, strength=1.6):
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=thick, major_segments=96, minor_segments=8,
                                     location=loc, rotation=(math.radians(90), 0, 0))
    t = no_shadow(active())
    t.name = name
    m = emission(name, color, strength)
    t.data.materials.append(m)
    key(t, 'scale', [(start - 1, (0, 0, 0)), (start, (r0,) * 3), (end, (r1,) * 3)], 'BEZIER')
    strength_keys(m, [(start - 1, 0.0), (start, strength), (end, 0.0)])
    return t


def streaks(color, loc, start, n=14, length=1.6, r0=0.8, r1=8.0, dur=11, strength=1.0, seed=1):
    rnd = random.Random(seed)
    m = emission('Traits', color, strength)
    for i in range(n):
        a = (i / n) * math.tau + rnd.uniform(-0.08, 0.08)
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        s = no_shadow(active())
        s.data.materials.append(m)
        sc_ = (length * rnd.uniform(0.6, 1.3), 0.010, 0.012)
        s.rotation_euler = (0, -a, 0)
        d0, d1 = r0 * rnd.uniform(0.8, 1.2), r1 * rnd.uniform(0.7, 1.1)
        st = start + rnd.randint(0, 3)
        key(s, 'location', [(st, (loc[0] + math.cos(a) * d0, loc[1], loc[2] + math.sin(a) * d0)),
                            (st + dur, (loc[0] + math.cos(a) * d1, loc[1], loc[2] + math.sin(a) * d1))], 'BEZIER')
        key(s, 'scale', [(st - 1, (0, 0, 0)), (st, sc_)], 'CONSTANT')
    strength_keys(m, [(start - 1, 0.0), (start, strength), (start + dur, 0.0)])


def sparks(colors, loc, f0, f1, count=200, speed=6.0, life=30, gravity=0.35, seed=3, size=0.03):
    for i, col in enumerate(colors):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0, 0, -60))
        inst = active()
        inst.data.materials.append(emission(f'Etincelle{seed}{i}', col, 3.0))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.12, location=loc)
        em = active()
        mod = em.modifiers.new('Etincelles', 'PARTICLE_SYSTEM')
        ps = mod.particle_system.settings
        ps.count = max(1, count // len(colors))
        ps.frame_start, ps.frame_end = f0, f1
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
        mod.particle_system.seed = seed * 10 + i
        em.show_instancer_for_render = False
        em.show_instancer_for_viewport = False


def shake(cam, frame, base, amount=0.06, n=6, seed=5):
    rnd = random.Random(seed)
    pts = [(frame - 1, base)]
    for i in range(n):
        a = amount * (1 - i / n)
        pts.append((frame + i, (base[0] + rnd.uniform(-a, a), base[1], base[2] + rnd.uniform(-a, a))))
    pts.append((frame + n, base))
    return pts


def flash(cam_y, frame, strength=1.1):
    """Éclair blanc plein écran (plan lumineux juste devant la caméra)."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, cam_y + 1.0, 0), rotation=(math.radians(90), 0, 0))
    p = no_shadow(active())
    p.scale = (4, 4, 1)
    m = emission('Eclair', (1, 1, 1), 0.0)
    p.data.materials.append(m)
    strength_keys(m, [(frame - 1, 0.0), (frame, strength), (frame + 2, 0.0)])


def particles_plane(name, inst, f0, f1, count, loc, scale, life, down, gravity, seed, size, spin):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    em = active()
    em.name = name
    em.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)   # taille réelle, pas d'échelle héritée
    mod = em.modifiers.new(name, 'PARTICLE_SYSTEM')
    ps = mod.particle_system.settings
    ps.count = count
    ps.frame_start, ps.frame_end = f0, f1
    ps.lifetime = life
    ps.emit_from = 'FACE'
    ps.normal_factor = 0.0
    ps.object_align_factor = (0, 0, -down)
    ps.factor_random = 0.7
    ps.effector_weights.gravity = gravity
    ps.render_type = 'OBJECT'
    ps.instance_object = inst
    ps.particle_size = size
    ps.size_random = 0.4
    ps.use_rotations = True
    ps.rotation_mode = 'NONE'
    ps.rotation_factor_random = 1.0
    ps.angular_velocity_mode = 'RAND'
    ps.angular_velocity_factor = spin
    mod.particle_system.seed = seed
    em.show_instancer_for_render = False
    em.show_instancer_for_viewport = False


def coins(f0, f1, count=140):
    """Pluie de pièces d'or (JACKPOT)."""
    bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=0.16, vertices=32, location=(0, 0, -60),
                                        rotation=(math.radians(90), 0, 0))
    inst = active()
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    inst.data.materials.append(principled('Piece', GOLD, metallic=1.0, rough=0.25, emit=GOLD, emit_strength=0.5))
    particles_plane('Pieces', inst, f0, f1, count, (0, -3.0, 2.6), (7.0, 1.5, 1.0), 70, 0.35, 0.12, 77, 0.11, 3.0)


def confetti(f0, f1, count=360):
    for i, col in enumerate((YELLOW, CYAN, MAGENTA)):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -60))
        inst = active()
        inst.scale = (1.0, 0.45, 1.0)
        inst.data.materials.append(emission(f'Confetti{i}', col, 1.0, additive=False))
        particles_plane(f'Confettis{i}', inst, f0, f1, count // 3, (0, -2.0, 3.2), (9.0, 1.5, 1.0), 90, 1.0, 0.12,
                        40 + i, 0.06, 6.0)


def studio_lights():
    area_light('Cle', (-4, -7, 5), (55, 0, -30), 900, size=4)
    area_light('BordC', (6, 2, 2), (90, 0, 110), 500, CYAN, 2)
    area_light('BordM', (-6, 2, -1), (90, 0, -110), 500, MAGENTA, 2)


# ===================================================================================== scènes
def scene_award(k):
    label, metal, line_col, accent, darts = AWARDS[k]
    sc, cam, target = reset_scene(END_AWARD)
    studio_lights()
    board = Board()
    single = len(darts) == 1
    impacts = (22,) if single else IMPACTS
    seed = sum(map(ord, k)) * 13
    zkeys = [(n if z not in ('DB', 'SB') else 0, z) for n, z in darts]
    pts_xz = [seg_point(num, zone, rnd=random.Random(seed + i), slot=zkeys[:i].count(zkeys[i]),
                        nslots=zkeys.count(zkeys[i])) for i, (num, zone) in enumerate(darts)]
    cx = sum(p[0] for p in pts_xz) / len(pts_xz)
    cz = sum(p[1] for p in pts_xz) / len(pts_xz)
    side = 1 if cx <= 0.4 else -1
    near = (cx + side * 2.6, -4.6, cz - 0.7)               # trois-quarts, de côté : les fléchettes en relief
    far = (0.0, -11.6, 0.2)
    cam_pts = [(1, near)]
    tpts = [(1, (cx, 0, cz))]
    lit = {}                                                # une seule case lumineuse par zone touchée
    for i, ((num, zone), imp) in enumerate(zip(darts, impacts)):
        x, z = pts_xz[i]
        col = YELLOW if k in ('ton80', 'perfect', 'jackpot') else [CYAN, MAGENTA, YELLOW][i % 3]
        dart = make_dart(f'F{i}', col)
        throw(dart, near, (x, z), imp, flight_frames=12 if single else 7, seed=i + 3, bounce=(zone == 'OUT'))
        if zone != 'OUT':
            zkey = (num, zone) if zone not in ('DB', 'SB') else (0, zone)
            if zkey not in lit:
                lit[zkey] = (board.overlay(num, zone, accent, f'Touche{i}'), [(imp - 1, 0.0)])
            m, keys = lit[zkey]
            keys += [(imp, 7.0), (imp + 5, 2.0)]
            ring(f'Choc{i}', accent, (x, -0.15, z), imp, imp + 9, r0=0.05, r1=1.1, thick=0.012, strength=2.2)
            sparks([accent, WHITE], (x, -0.2, z), imp, imp + 2, count=70, speed=3.5, life=16, seed=i + 11, size=0.02)
        tpts.append((imp, ((x + cx) / 2, 0, (z + cz) / 2)))
        cam_pts += [p for p in shake(cam, imp, near, amount=0.05, seed=i) if p[0] > cam_pts[-1][0]]
    for m, keys in lit.values():
        if m:
            keys = [kf for kf in keys if kf[0] < TITLE_HIT - 2] + [(TITLE_HIT - 2, 2.0), (TITLE_HIT + 8, 1.0)]
            strength_keys(m, keys)
    end_throw = impacts[-1] + 5
    cam_pts = [p for p in cam_pts if p[0] < end_throw]
    cam_pts += [(end_throw, (near[0] * 0.8, near[1] - 0.4, near[2])), (TITLE_HIT - 6, far)]
    cam_pts += [p for p in shake(cam, TITLE_HIT, far, amount=0.09, seed=9) if p[0] > TITLE_HIT - 6]
    cam_pts += [(END_AWARD, (0, -11.0, 0.25))]
    key(cam, 'location', cam_pts, 'BEZIER')
    tpts += [(end_throw, tpts[-1][1]), (TITLE_HIT - 6, (0, 0, 0.2)), (END_AWARD, (0, 0, 0.25))]
    key(target, 'location', tpts, 'BEZIER')
    board.wave(end_throw + 2, TITLE_HIT - 2, peak=3.5, base_after=0.5)
    flash(-11.6, TITLE_HIT, 0.25)
    loc = (0, -3.0, 0.75)
    if metal == 'gold':                                      # reflet de sol orangé : or plus chaud
        sc.world.node_tree.nodes['Sol'].outputs[0].default_value = (1.0, 0.28, 0.05, 1)
    if label:
        root, mat, lm = metal_title(label, metal, line_col, loc, max_w=4.4 if '\n' in label else 4.9)
        slam(root, TITLE_HIT, hold_end=82 if k != 'half' else 76, out_end=END_AWARD, drop=(k == 'half'))
        strength_keys(lm, [(TITLE_HIT - 6, 0.0), (TITLE_HIT, 4.0), (TITLE_HIT + 6, 1.6), (88, 1.6), (END_AWARD, 0.0)])
        glint([(TITLE_HIT + 4, TITLE_HIT + 22)])
    ring('Onde', accent, (loc[0], loc[1] + 0.4, loc[2]), TITLE_HIT, TITLE_HIT + 22, r1=6.5, thick=0.016, strength=1.2)
    ring('Onde2', line_col, (loc[0], loc[1] + 0.6, loc[2]), TITLE_HIT + 3, TITLE_HIT + 28, r1=8.0, thick=0.015, strength=1.2)
    streaks(WHITE, (loc[0], loc[1] + 0.3, loc[2]), TITLE_HIT, seed=21)
    sparks([accent, line_col, WHITE], (loc[0], loc[1] + 0.2, loc[2]), TITLE_HIT, TITLE_HIT + 4, count=240, speed=6.5)
    if k == 'jackpot':
        coins(TITLE_HIT, TITLE_HIT + 36)
    fade_io(sc, END_AWARD)
    return sc


def scene_game_start():
    sc, cam, target = reset_scene(78)
    studio_lights()
    board = Board()
    far = (0.0, -11.6, 0.2)
    pts = [(1, (0.0, -7.5, -2.6)), (30, far)] + [p for p in shake(cam, 34, far, amount=0.08) if p[0] > 30] + [(78, (0, -11.0, 0.25))]
    key(cam, 'location', pts, 'BEZIER')
    key(target, 'location', [(1, (0, 0, -0.3)), (30, (0, 0, 0.2))], 'BEZIER')
    board.wave(4, 30, peak=4.0, base_after=0.6)
    for i, m in enumerate(board.mats.values()):              # la cible s'allume
        b = m.node_tree.nodes['Base'].outputs[0].default_value
        value_keys(m, 'Base', [(1, 0.0), (8 + 2 * i, 0.0), (14 + 2 * i, b * 1.6), (30, b)], 'LINEAR')
    flash(-11.6, 34, 0.25)
    loc = (0, -3.0, 0.35)
    root, mat, lm = metal_title('GAME ON!', 'chrome', MAGENTA, loc, max_w=5.0, size=1.35)
    slam(root, 34, hold_end=64, out_end=78)
    strength_keys(lm, [(28, 0.0), (34, 4.0), (40, 1.6), (70, 1.6), (78, 0.0)])
    glint([(38, 56)])
    ring('Onde', YELLOW, (0, -2.6, 0.35), 34, 56, r1=6.5)
    streaks(WHITE, (0, -2.7, 0.35), 34, seed=31)
    sparks([CYAN, MAGENTA, YELLOW], (0, -2.8, 0.35), 34, 38, count=240, speed=6.5)
    fade_io(sc, 78)
    return sc


def trophy():
    """Trophée doré (profil tourné), avec deux anses et un socle."""
    prof = [(0.0, 0.0), (0.62, 0.0), (0.62, 0.1), (0.42, 0.16), (0.36, 0.36), (0.14, 0.44), (0.11, 0.86), (0.2, 0.96),
            (0.5, 1.06), (0.7, 1.36), (0.74, 1.8), (0.68, 1.82), (0.62, 1.42), (0.0, 1.18)]
    bm = bmesh.new()
    vs = [bm.verts.new((x, 0, z)) for x, z in prof]
    for a, b in zip(vs, vs[1:]):
        bm.edges.new((a, b))
    bmesh.ops.spin(bm, geom=bm.verts[:] + bm.edges[:], cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=64,
                   use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    me = bpy.data.meshes.new('Trophee')
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    t = link(bpy.data.objects.new('Trophee', me))
    gold = principled('Or', GOLD, metallic=1.0, rough=0.14, coat=0.5)
    t.data.materials.append(gold)
    for side in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.26, minor_radius=0.045, location=(side * 0.76, 0, 1.42),
                                         rotation=(math.radians(90), 0, 0))
        h = active()
        h.scale = (0.8, 1.2, 1.0)
        h.data.materials.append(gold)
        h.parent = t
    bpy.ops.mesh.primitive_cylinder_add(radius=0.75, depth=0.35, vertices=64, location=(0, 0, -0.17))
    base = active()
    base.data.materials.append(principled('Socle', (0.02, 0.02, 0.03), metallic=0.5, rough=0.2))
    base.parent = t
    return t


def scene_winner():
    sc, cam, target = reset_scene(120)
    studio_lights()
    start = (0, -12.5, 0.4)
    key(cam, 'location', [(1, start)] + [p for p in shake(cam, 12, start, amount=0.1) if p[0] > 1] + [(120, (0, -11.2, 0.45))],
        'BEZIER')
    target.location = (0, 0, 0.35)
    t = trophy()
    t.scale = (1.1, 1.1, 1.1)
    key(t, 'location', [(6, (0, 1.2, -4.8)), (22, (0, 1.2, -1.6))], 'BEZIER')
    key(t, 'rotation_euler', [(6, (0, 0, 0)), (120, (0, 0, math.radians(300)))], 'LINEAR')
    loc = (0, -3.0, 1.25)
    sc.world.node_tree.nodes['Sol'].outputs[0].default_value = (1.0, 0.28, 0.05, 1)
    sc.world.node_tree.nodes['Ciel'].outputs[0].default_value = (1.7, 1.25, 0.75, 1)
    root, mat, lm = metal_title('WINNER', 'gold', MAGENTA, loc, max_w=4.9, size=1.3)
    slam(root, 12, hold_end=104, out_end=120)
    strength_keys(lm, [(6, 0.0), (12, 4.0), (18, 1.6), (110, 1.6), (120, 0.0)])
    glint([(18, 38), (66, 86)])
    ring('Onde', YELLOW, (0, -2.6, 1.25), 12, 36, r1=8.0, thick=0.016, strength=1.2)
    ring('Onde2', CYAN, (0, -2.4, 1.25), 16, 44, r1=10.0, thick=0.012, strength=1.0)
    streaks(WHITE, (0, -2.7, 1.25), 12, seed=41)
    sparks([YELLOW, MAGENTA, CYAN], (0, -2.8, 1.25), 12, 17, count=300, speed=7.5)
    confetti(18, 100)
    area_light('LumTrophee', (0, -4, 4), (40, 0, 0), 600, (1.0, 0.9, 0.7), 3)
    flash(-12.5, 12, 0.25)
    fade_io(sc, 120, fade_out=10)
    return sc


def dart_pass(name, col, z, x0, x1, f0, f1, edge=3.9, hold=1.2, seed=1):
    """Une fléchette traverse l'écran ; sa traînée devient une ligne néon qui reste affichée."""
    d = make_dart(name, col)
    sgn = 1 if x1 > x0 else -1
    y = -2.0
    trail = None
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, y + 0.05, z), rotation=(math.radians(90), 0, 0))
    trail = no_shadow(active())
    m = emission(name + 'Ligne', col, 1.8)
    trail.data.materials.append(m)
    for f in range(f0 - 1, f1 + 2):
        t = min(max((f - f0) / (f1 - f0), 0.0), 1.0)
        e = 0.5 - 0.5 * math.cos(math.pi * t)                       # lent au centre, rapide aux bords
        e = 0.5 + (e - 0.5) * (1.0 + 0.6 * abs(e - 0.5))
        x = x0 + (x1 - x0) * (0.45 * t + 0.55 * e)
        d.location = (x, y, z)
        d.keyframe_insert('location', frame=f)
        tail = -sgn * edge if t < 1 else -sgn * edge
        head = max(min(x - sgn * 0.9, edge), -edge)
        lo, hi = sorted((tail, head))
        if (head - tail) * sgn <= 0.01:
            lo, hi = (tail, tail + 0.001) if sgn > 0 else (tail - 0.001, tail)
        trail.location = ((lo + hi) / 2, y + 0.05, z)
        trail.scale = (hi - lo, 0.022, 1)
        trail.keyframe_insert('location', frame=f)
        trail.keyframe_insert('scale', frame=f)
    interp(d, 'LINEAR')
    interp(trail, 'LINEAR')
    key(d, 'rotation_euler', [(f0 - 1, (0, 0, math.radians(-90 * sgn))),
                              (f1 + 1, (0, math.radians(900 * sgn), math.radians(-90 * sgn)))], 'LINEAR')
    strength_keys(m, [(f0 - 1, 0.0), (f0, 2.2), (f1 + 4, 1.6), (f1 + 12, hold)])
    return d, m


def scene_next_player():
    """Changement de joueur : deux fléchettes se croisent (cyan en haut, magenta en bas) et leurs traînées
    tracent les deux lignes néon qui encadrent le nom du joueur (affiché par la borne à 39 % de la hauteur)."""
    sc, cam, target = reset_scene(39)
    studio_lights()
    cam.location = (0, -12, 0)
    target.location = (0, 0, 0)
    name_z = 0.44                                              # hauteur du nom affiché par la borne
    _, m1 = dart_pass('Haut', CYAN, name_z + 0.62, -7.5, 7.5, 2, 20)
    _, m2 = dart_pass('Bas', MAGENTA, name_z - 0.62, 7.5, -7.5, 5, 23)
    ring('Croise', WHITE, (0, -1.9, name_z), 12, 24, r0=0.1, r1=1.5, thick=0.008, strength=1.0)
    sparks([CYAN, WHITE], (0, -2.1, name_z + 0.62), 10, 13, count=60, speed=2.5, life=14, seed=5, size=0.018)
    sparks([MAGENTA, WHITE], (0, -2.1, name_z - 0.62), 13, 16, count=60, speed=2.5, life=14, seed=6, size=0.018)
    for m in (m1, m2):
        strength_keys(m, [(34, 1.2), (39, 0.0)])
    fade_io(sc, 39, fade_in=1, fade_out=5)
    return sc


def build(name):
    if name.startswith('award'):
        return scene_award(name[6:] if name.startswith('award_') else '')
    return {'game_start': scene_game_start, 'winner': scene_winner, 'next_player': scene_next_player}[name]()


# ===================================================================================== rendu
def set_video_output(sc, path_noext):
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
        r.ffmpeg.constant_rate_factor = 'LOSSLESS'
    except TypeError:
        r.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'
    r.ffmpeg.audio_codec = 'NONE'
    im.color_mode = 'RGB'
    r.use_file_extension = True
    r.filepath = path_noext


def render(name, out_dir, preview_frames=None):
    os.makedirs(os.path.join(out_dir, 'blend'), exist_ok=True)
    sc = build(name)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, 'blend', name + '.blend'))
    if preview_frames:
        sc.render.image_settings.file_format = 'PNG'
        sc.render.image_settings.color_mode = 'RGB'
        paths = []
        for fr in preview_frames:
            sc.frame_set(fr)
            sc.render.filepath = os.path.join(out_dir, f'{name}_{fr:03d}.png')
            bpy.ops.render.render(write_still=True)
            paths.append(sc.render.filepath)
        return ' '.join(paths)
    tmp = os.path.join(out_dir, '_' + name + '_')
    set_video_output(sc, tmp)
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
    out, only, preview = os.path.join(os.getcwd(), 'rendus'), None, None
    i = 0
    while i < len(args):
        if args[i] == '--out':
            out = args[i + 1]
            i += 1
        elif args[i] == '--only':
            only = [s.strip() for s in args[i + 1].split(',') if s.strip()]
            i += 1
        elif args[i] == '--preview':
            preview = [int(x) for x in args[i + 1].split(',')]
            i += 1
        i += 1
    os.makedirs(out, exist_ok=True)
    todo = only or ANIMATIONS
    with open(os.path.join(out, 'progression.txt'), 'a', encoding='utf-8') as log:
        for n, name in enumerate(todo, 1):
            try:
                path = render(name, out, preview)
                log.write(f'OK {n}/{len(todo)} {name} {path}\n')
            except Exception as e:
                import traceback
                log.write(f'ERREUR {name} : {e!r}\n{traceback.format_exc()}\n')
            log.flush()
        log.write('FIN\n')


if __name__ == '__main__' and bpy.app.background:
    main(sys.argv)
