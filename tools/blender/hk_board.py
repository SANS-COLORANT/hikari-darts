"""Cible électronique réaliste (soft-tip) et scènes « premium » : bar lounge (B) + cible vivante (C).

Tout est à l'échelle réelle (mètres) : cible 15,5", fléchettes de 15 cm, bull à 1,73 m du sol.
- Segments en plastique percés en nid d'abeille (texture trous.png, pas de 2,4 mm), légèrement translucides :
  chaque segment a ses propriétés « base » (couleur), « led » (couleur des LED derrière) et « glow » (0 = éteint),
  animables. La lumière sort surtout par les trous, comme sur la vraie cible HIKARI.
- Anneau des numéros noir mat, chiffres en aluminium brossé (Saira Condensed), contour en plastique texturé,
  jonc chromé.
- Fléchettes : pointe souple translucide, fût en tungstène rainuré, bague anodisée, tige alu noire, ailettes
  imprimées (ailette.png, motif HIKARI original).

    blender -b --python hikari_animations.py -- apercu --only cible_reel --frames 1,2 --quality final
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import hk_kit as K
from hk_kit import active, area, camera, empty, hexc, key, link, mat, spot

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]

# rayons d'une cible électronique 15,5" (m) : bull, simple intérieur, triple, simple extérieur, double
RINGS = {'DB': (0.0, 0.0098), 'SB': (0.0108, 0.0215), 'SI': (0.0225, 0.104), 'T': (0.105, 0.127),
         'SO': (0.128, 0.176), 'D': (0.177, 0.199)}
GAP = 0.0008          # demi-jeu entre deux segments (le corps noir apparaît entre eux)
DEPTH = 0.007         # épaisseur des segments
HOLE_TILE = (0.0192, 0.0166)   # taille réelle d'un carreau de trous.png (8 trous de 2,4 mm)

BLACK = (0.006, 0.006, 0.007)
IVORY = (0.60, 0.56, 0.48)
RED = (0.48, 0.010, 0.018)
BLUE = (0.010, 0.055, 0.40)
LED_CYAN = K.CYAN
LED_GOLD = (1.0, 0.42, 0.06)
LED_MAGENTA = K.MAGENTA
WARM = (1.0, 0.66, 0.38)       # 2700 K


# ---------------------------------------------------------------------- petites aides de nœuds
def _n(nt, kind, x=0, y=0, **props):
    n = nt.nodes.new(kind)
    n.location = (x, y)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def _attr(nt, name, x, y):
    return _n(nt, 'ShaderNodeAttribute', x, y, attribute_type='OBJECT', attribute_name=name)


def _image(path, non_color=True):
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = 'Non-Color'
    return img


def _bsdf(m):
    return m.node_tree.nodes.get('Principled BSDF')


# ---------------------------------------------------------------------- matières
def segment_material():
    """Matière commune à tous les segments : couleur, LED et allumage lus sur chaque objet."""
    m = bpy.data.materials.new('Segment')
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    tc = _n(nt, 'ShaderNodeTexCoord', -1400, 0)
    mp = _n(nt, 'ShaderNodeMapping', -1200, 0)
    mp.inputs['Scale'].default_value = (1 / HOLE_TILE[0], 1 / HOLE_TILE[1], 1)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    im = _n(nt, 'ShaderNodeTexImage', -1000, 0, interpolation='Cubic', extension='REPEAT')
    im.image = _image(os.path.join(HERE, 'trous.png'))
    nt.links.new(mp.outputs['Vector'], im.inputs['Vector'])
    raw = _n(nt, 'ShaderNodeMath', -860, 0, operation='SUBTRACT')
    raw.inputs[0].default_value = 1.0
    nt.links.new(im.outputs['Color'], raw.inputs[1])
    sep = _n(nt, 'ShaderNodeSeparateXYZ', -1000, -160)
    nt.links.new(tc.outputs['Normal'], sep.inputs[0])
    front = _n(nt, 'ShaderNodeMath', -860, -160, operation='GREATER_THAN')   # face avant seulement
    front.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs['Z'], front.inputs[0])
    hole = _n(nt, 'ShaderNodeMath', -760, 0, operation='MULTIPLY')       # 1 = trou
    nt.links.new(raw.outputs[0], hole.inputs[0])
    nt.links.new(front.outputs[0], hole.inputs[1])
    # couleur : le fond des trous est presque noir
    base = _attr(nt, 'base', -760, 300)
    dark = _n(nt, 'ShaderNodeMapRange', -560, 200)
    dark.inputs['To Min'].default_value, dark.inputs['To Max'].default_value = 1.0, 0.04
    nt.links.new(hole.outputs[0], dark.inputs['Value'])
    col = _n(nt, 'ShaderNodeVectorMath', -340, 300, operation='SCALE')
    nt.links.new(base.outputs['Color'], col.inputs[0])
    nt.links.new(dark.outputs['Result'], col.inputs['Scale'])
    nt.links.new(col.outputs['Vector'], b.inputs['Base Color'])
    # rugosité : plastique satiné, micro-rayures, trous mats
    nz = _n(nt, 'ShaderNodeTexNoise', -760, -260)
    nz.inputs['Scale'].default_value = 900.0
    nz.inputs['Detail'].default_value = 6.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    rr = _n(nt, 'ShaderNodeMapRange', -560, -260)
    rr.inputs['To Min'].default_value, rr.inputs['To Max'].default_value = 0.26, 0.42
    nt.links.new(nz.outputs['Fac'], rr.inputs['Value'])
    rough = _n(nt, 'ShaderNodeMix', -340, -200, data_type='FLOAT')
    nt.links.new(hole.outputs[0], rough.inputs['Factor'])
    nt.links.new(rr.outputs['Result'], rough.inputs[2])
    rough.inputs[3].default_value = 0.85
    nt.links.new(rough.outputs[0], b.inputs['Roughness'])
    # relief des trous
    bump = _n(nt, 'ShaderNodeBump', -340, -420)
    bump.inputs['Strength'].default_value = 0.9
    bump.inputs['Distance'].default_value = 0.0006
    hgt = _n(nt, 'ShaderNodeMath', -500, -420, operation='SUBTRACT')
    hgt.inputs[0].default_value = 1.0
    nt.links.new(hole.outputs[0], hgt.inputs[1])
    nt.links.new(hgt.outputs[0], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    # LED derrière : lueur douce dans le plastique, forte par les trous
    led = _attr(nt, 'led', -760, 600)
    glow = _attr(nt, 'glow', -760, 800)
    leak = _n(nt, 'ShaderNodeMapRange', -560, 760)
    leak.inputs['To Min'].default_value, leak.inputs['To Max'].default_value = 0.07, 2.6
    nt.links.new(hole.outputs[0], leak.inputs['Value'])
    amt = _n(nt, 'ShaderNodeMath', -340, 760, operation='MULTIPLY')
    nt.links.new(glow.outputs['Fac'], amt.inputs[0])
    nt.links.new(leak.outputs['Result'], amt.inputs[1])
    em = _n(nt, 'ShaderNodeVectorMath', -140, 640, operation='SCALE')
    nt.links.new(led.outputs['Color'], em.inputs[0])
    nt.links.new(amt.outputs[0], em.inputs['Scale'])
    nt.links.new(em.outputs['Vector'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 1.0
    b.inputs['Coat Weight'].default_value = 0.25
    b.inputs['Coat Roughness'].default_value = 0.12
    return m


def textured_plastic(name, color, rough=0.62, scale=2500.0, strength=0.18):
    """Plastique noir texturé « peau d'orange » (contour de la cible)."""
    m = mat(name, color, rough=rough)
    nt = m.node_tree
    nz = _n(nt, 'ShaderNodeTexNoise', -600, -300)
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = 4.0
    bump = _n(nt, 'ShaderNodeBump', -300, -300)
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = 0.0004
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], _bsdf(m).inputs['Normal'])
    return m


def brushed(name, color=(0.80, 0.80, 0.82), rough=0.26):
    m = mat(name, color, metallic=1.0, rough=rough, aniso=0.7)
    return m


def walnut():
    """Noyer sombre des lattes du mur (veines le long des lattes)."""
    m = mat('Noyer', (0.06, 0.03, 0.015), rough=0.45, coat=0.25)
    nt = m.node_tree
    tc = _n(nt, 'ShaderNodeTexCoord', -1000, 0)
    wv = _n(nt, 'ShaderNodeTexWave', -800, 0, wave_type='BANDS', bands_direction='Z')
    wv.inputs['Scale'].default_value = 2.5
    wv.inputs['Distortion'].default_value = 9.0
    wv.inputs['Detail'].default_value = 5.0
    nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
    ramp = _n(nt, 'ShaderNodeValToRGB', -560, 0)
    ramp.color_ramp.elements[0].color = (0.030, 0.014, 0.007, 1)
    ramp.color_ramp.elements[1].color = (0.105, 0.055, 0.028, 1)
    nt.links.new(wv.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], _bsdf(m).inputs['Base Color'])
    return m


def flight_material():
    m = mat('Ailette', (1, 1, 1), rough=0.32, coat=0.5)
    nt = m.node_tree
    im = _n(nt, 'ShaderNodeTexImage', -500, 200)
    im.image = _image(os.path.join(HERE, 'ailette.png'), non_color=False)
    nt.links.new(im.outputs['Color'], _bsdf(m).inputs['Base Color'])
    return m


# ---------------------------------------------------------------------- géométrie
def _obj_from_bm(name, bm, material=None, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = link(bpy.data.objects.new(name, me))
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def _extrude_down(bm, depth):
    faces = list(bm.faces)
    ret = bmesh.ops.extrude_face_region(bm, geom=faces)
    vs = [e for e in ret['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=vs, vec=(0, 0, -depth))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def sector(name, r0, r1, a0, a1, material, parent, gap=GAP, steps=20, rsteps=2):
    """Segment de couronne (angles en radians, a0 < a1), jeu constant en mm sur les côtés."""
    bm = bmesh.new()
    rows = []
    for j in range(rsteps + 1):
        r = r0 + (r1 - r0) * j / rsteps
        g = gap / max(r, 1e-4)
        b0, b1 = a0 + g, a1 - g
        rows.append([bm.verts.new((r * math.cos(b0 + (b1 - b0) * i / steps), r * math.sin(b0 + (b1 - b0) * i / steps), 0.0))
                     for i in range(steps + 1)])
    for j in range(rsteps):
        for i in range(steps):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    _extrude_down(bm, DEPTH)
    o = _obj_from_bm(name, bm, material, parent)
    bv = o.modifiers.new('Biseau', 'BEVEL')
    bv.width = 0.0005
    bv.segments = 2
    bv.limit_method = 'ANGLE'
    return o


def disc(name, r, material, parent, segs=48):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=r, segments=segs)
    _extrude_down(bm, DEPTH)
    o = _obj_from_bm(name, bm, material, parent)
    bv = o.modifiers.new('Biseau', 'BEVEL')
    bv.width = 0.0005
    bv.segments = 2
    bv.limit_method = 'ANGLE'
    return o


def lathe(name, profile, material, parent=None, segs=48):
    """Pièce de révolution autour de Z, profil [(rayon, z), …] de bas en haut."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0.0, z)) for r, z in profile]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), angle=2 * math.pi, steps=segs, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj_from_bm(name, bm, material, parent, smooth=True)


def text(name, body, size, material, parent, font='SairaCondensed-ExtraBold.ttf', extrude=0.0, bevel=0.0,
         fill='BOTH', bevel_res=2):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    p = K.font_path(font)
    if p:
        cu.font = bpy.data.fonts.load(p, check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = bevel_res
    cu.fill_mode = fill
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    o = link(bpy.data.objects.new(name, cu))
    o.data.materials.append(material)
    o.parent = parent
    return o


# ---------------------------------------------------------------------- la cible
def segment_zone(ring, idx):
    """Couleur de base du segment (comme une cible électronique classique : noir/ivoire, rouge/bleu)."""
    even = idx % 2 == 0          # le 20 est en noir (simples) et en rouge (double, triple)
    if ring in ('SI', 'SO'):
        return BLACK if even else IVORY
    return RED if even else BLUE


def build_board(loc=(0.0, -0.015, 1.73)):
    """Cible complète face à -Y. Renvoie (racine, {zone: objet}) ; zones 'T20', 'SO5', 'DB'…"""
    root = empty('Cible', loc)
    root.rotation_euler = (math.radians(90), 0, 0)
    seg_m = segment_material()
    zones = {}

    def props(o, base):
        o['base'] = base
        o['led'] = LED_CYAN
        o['glow'] = 0.0

    for i, num in enumerate(ORDER):
        ac = math.radians(90 - 18 * i)
        a0, a1 = ac - math.radians(9), ac + math.radians(9)
        for ring in ('SI', 'T', 'SO', 'D'):
            r0, r1 = RINGS[ring]
            o = sector(f'{ring}{num}', r0, r1, a0, a1, seg_m, root, steps=24 if ring in ('SI', 'SO') else 18)
            props(o, segment_zone(ring, i))
            zones[f'{ring}{num}'] = o
    o = disc('DB', RINGS['DB'][1], seg_m, root)
    props(o, BLACK)
    zones['DB'] = o
    o = sector('SB', RINGS['SB'][0], RINGS['SB'][1], 0, 2 * math.pi, seg_m, root, gap=0.0, steps=96)
    props(o, RED)
    zones['SB'] = o

    body = mat('Corps', (0.010, 0.010, 0.011), rough=0.55)
    lathe('Corps', [(0.0, -0.030), (0.2005, -0.030), (0.2005, -0.0045), (0.0, -0.0045)], body, root, segs=96)
    ring_m = textured_plastic('AnneauNumeros', (0.010, 0.010, 0.011), rough=0.5, scale=4000, strength=0.08)
    lathe('AnneauNumeros', [(0.2004, -0.006), (0.2004, 0.0008), (0.2014, 0.0016), (0.2375, 0.0016), (0.2390, 0.0004),
                            (0.2390, -0.006)], ring_m, root, segs=128)
    num_m = brushed('Chiffres', (0.9, 0.9, 0.92), rough=0.2)
    for i, num in enumerate(ORDER):
        a = 90 - 18 * i
        r = 0.2195
        t = text(f'N{num}', str(num), 0.031, num_m, root, extrude=0.0009, bevel=0.0002)
        t.location = (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0.0025)
        rot = a - 90
        if 90 < (a % 360) < 270 or (a % 360) == 270:      # moitié basse : retourné pour rester lisible
            rot += 180
        t.rotation_euler = (0, 0, math.radians(rot))
    sur = textured_plastic('Contour', (0.007, 0.007, 0.008), rough=0.36, strength=0.08)
    lathe('Contour', [(0.2385, -0.006), (0.2385, 0.0020), (0.2420, 0.0042), (0.2900, 0.0120), (0.2990, 0.0080),
                      (0.3030, -0.0040), (0.3030, -0.0320)], sur, root, segs=160)
    trim = mat('Jonc', (0.9, 0.9, 0.92), metallic=1.0, rough=0.14)
    lathe('Jonc', [(0.3020 + 0.0045 * math.cos(t_), 0.0040 + 0.0045 * math.sin(t_))
                   for t_ in [math.radians(-90 + 15 * k) for k in range(13)]], trim, root, segs=160)
    return root, zones


def board_point(ring, num, frac=0.5, side=0.0):
    """Point (repère de la cible) au milieu d'une zone : frac = 0..1 dans l'épaisseur, side = -1..1 en largeur."""
    i = ORDER.index(num)
    r0, r1 = RINGS[ring]
    r = r0 + (r1 - r0) * frac
    a = math.radians(90 - 18 * i + 7 * side)
    return Vector((r * math.cos(a), r * math.sin(a), 0.0))


def to_world(root, p):
    bpy.context.view_layer.update()
    return root.matrix_world @ p


# ---------------------------------------------------------------------- fléchettes
def build_dart(name, mats, tip_col=(0.03, 0.05, 0.08)):
    """Fléchette souple le long de +Z, pointe à l'origine. Renvoie la racine (à orienter)."""
    root = empty(name)
    tip_m = mats.setdefault('tip', mat('Pointe', tip_col, rough=0.3, transmission=0.45))
    w_m = mats.setdefault('tungsten', mat('Tungstene', (0.58, 0.58, 0.60), metallic=1.0, rough=0.24))
    acc = mats.setdefault('accent', mat('Anodise', K.CYAN, metallic=1.0, rough=0.3))
    sh_m = mats.setdefault('shaft', mat('Tige', (0.015, 0.015, 0.017), metallic=1.0, rough=0.22))
    top_m = mats.setdefault('top', mat('TigeHaut', (0.85, 0.85, 0.87), metallic=1.0, rough=0.18))
    fl_m = mats.setdefault('flight', flight_material())
    tip = [(0.0, 0.0), (0.0006, 0.0004), (0.0011, 0.0020)]
    for k in range(5):                                   # petites stries de la pointe souple
        z = 0.004 + 0.0036 * k
        tip += [(0.00125 + 0.00006 * k, z), (0.00118 + 0.00006 * k, z + 0.0012)]
    tip += [(0.0017, 0.0215), (0.0019, 0.0240), (0.0015, 0.0250), (0.0, 0.0251)]
    lathe(name + '_pointe', tip, tip_m, root, segs=32)
    barrel = [(0.0, 0.0238), (0.0019, 0.0240), (0.0029, 0.0275), (0.0034, 0.0310), (0.0035, 0.0335)]
    z = 0.0340
    while z < 0.0590:                                   # rainures (grip)
        barrel += [(0.00355, z), (0.00318, z + 0.0003), (0.00318, z + 0.0009), (0.00355, z + 0.0012)]
        z += 0.0026
    barrel += [(0.00350, 0.0600), (0.0034, 0.0640), (0.0029, 0.0680), (0.0023, 0.0700), (0.0, 0.0702)]
    lathe(name + '_fut', barrel, w_m, root, segs=48)
    lathe(name + '_bague', [(0.00352, 0.0602), (0.00362, 0.0606), (0.00362, 0.0618), (0.00352, 0.0622)], acc, root, segs=48)
    lathe(name + '_tige', [(0.0, 0.0698), (0.0022, 0.0700), (0.0024, 0.0720), (0.0022, 0.0985), (0.0, 0.0987)],
          sh_m, root, segs=32)
    lathe(name + '_haut', [(0.0, 0.0985), (0.0026, 0.0986), (0.0027, 0.1000), (0.0025, 0.1015), (0.0, 0.1016)],
          top_m, root, segs=32)
    # ailettes : 4 ailes standard (37 × 17 mm)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new('UV')
    rin, rout, z0, z1, zc = 0.0016, 0.0172, 0.0965, 0.1395, 0.1170
    shape = [(rin, z0), (rout, zc), (rout, z1), (rin, z1)]
    for k in range(4):
        th = math.radians(45 + 90 * k)
        vs = [bm.verts.new((r * math.cos(th), r * math.sin(th), z)) for r, z in shape]
        f = bm.faces.new(vs)
        for lp, (r, z) in zip(f.loops, shape):
            lp[uv_l].uv = ((r - rin) / (rout - rin), (z - z0) / (z1 - z0))
    fl = _obj_from_bm(name + '_ailettes', bm, fl_m, root)
    so = fl.modifiers.new('Epaisseur', 'SOLIDIFY')
    so.thickness = 0.00025
    return root


def place_dart(root_board, d, ring, num, frac=0.5, side=0.0, depth=0.006, tilt=9.0, yaw=0.0, roll=0.0):
    """Plante la fléchette d dans la zone : pointe enfoncée, queue un peu relevée (trajectoire en cloche)."""
    p = to_world(root_board, board_point(ring, num, frac, side))
    out = Vector((math.sin(math.radians(yaw)), -1.0, math.sin(math.radians(tilt)))).normalized()
    d.location = p - out * depth
    q = out.to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), math.radians(roll))
    d.rotation_euler = q.to_euler()
    return d


# ---------------------------------------------------------------------- lumières des segments (cible vivante)
def set_glow(zones, fn):
    """fn(nom_de_zone, objet) -> (couleur LED, intensité) ou None (éteint)."""
    for z, o in zones.items():
        r = fn(z, o)
        if r is None:
            o['glow'] = 0.0
        else:
            o['led'], o['glow'] = r[0], r[1]


def zone_center(z):
    """Centre (repère cible) d'une zone 'T20', 'SO5', 'DB', 'SB'."""
    if z in ('DB', 'SB'):
        return Vector((0, 0, 0))
    ring, num = z[:2] if z[:2] in ('SI', 'SO') else z[:1], int(z[2:] if z[:2] in ('SI', 'SO') else z[1:])
    return board_point(ring, num)


def wave_from(origin, radius, width=0.035, color=LED_CYAN, peak=2.2):
    def fn(z, o):
        d = (zone_center(z) - origin).length
        v = peak * math.exp(-((d - radius) / width) ** 2)
        return (color, v) if v > 0.02 else None
    return fn


# ---------------------------------------------------------------------- décor : bar lounge
def lounge(board_loc, dim=1.0, haze=0.035):
    """dim < 1 : bar plus sombre, les LED de la cible ressortent (animation)."""
    # mur en lattes de noyer sur feutre noir
    felt = mat('Feutre', (0.004, 0.004, 0.005), rough=0.9)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.06, 1.5), rotation=(math.radians(90), 0, 0))
    w = active()
    w.name = 'MurFond'
    w.scale = (7, 3.2, 1)
    w.data.materials.append(felt)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-3.0, 0.042, 1.5))
    s = active()
    s.name = 'Lattes'
    s.scale = (0.030, 0.034, 3.0)
    s.data.materials.append(walnut())
    ar = s.modifiers.new('Repetition', 'ARRAY')
    ar.count = 134
    ar.use_relative_offset = True
    ar.relative_offset_displace = (1.5, 0, 0)
    bv = s.modifiers.new('Biseau', 'BEVEL')
    bv.width = 0.002
    bv.segments = 2
    # le mur s'arrête derrière la cible : cadre lumineux discret (corniche) en haut
    floor = mat('Sol', (0.012, 0.012, 0.014), rough=0.12, coat=0.4)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -2.5, 0.0))
    f = active()
    f.name = 'Sol'
    f.scale = (8, 6, 1)
    f.data.materials.append(floor)
    # corniche : bande chaude qui lèche les lattes
    cove = K.light_mat('Corniche', WARM, 6.0)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.0, 2.62))
    c = active()
    c.name = 'Corniche'
    c.scale = (5.5, 0.012, 0.012)
    c.data.materials.append(cove)
    lc = area('LumiereCorniche', (0, -0.08, 2.58), (0, 0, 0), 420 * dim, WARM, size=5.0, shape='RECTANGLE')
    lc.data.size_y = 0.06
    lc.rotation_euler = (math.radians(12), 0, 0)                # vers le bas, un peu vers le mur : rasant
    # spot de cible (comme dans les bars)
    tgt = empty('ViseeSpot', (board_loc[0], board_loc[1], board_loc[2] + 0.02))
    spot('SpotCible', (0.05, -1.15, 2.75), tgt, 140 * dim, (1.0, 0.90, 0.80), angle=34, blend=0.55, radius=0.04)
    K.point('Reflets', (-0.45, -0.55, 2.15), 9, (0.85, 0.92, 1.0), radius=0.08)   # reflets sur les fûts et ailettes
    # néon HIKARI (original) et appliques, flous au fond
    neon = K.light_mat('Neon', K.MAGENTA, 14.0)
    t = text('NeonHIKARI', 'HIKARI', 0.24, neon, None, font='Saira-BlackItalic.ttf', bevel=0.0045, fill='NONE', bevel_res=3)
    t.location = (-0.76, 0.012, 2.06)
    t.rotation_euler = (math.radians(90), 0, 0)
    neon2 = K.light_mat('NeonLigne', K.CYAN, 10.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=0.66, location=(-0.76, 0.012, 1.90), rotation=(0, math.radians(90), 0))
    active().data.materials.append(neon2)
    sconce = K.light_mat('Applique', WARM, 9.0 * dim * dim)
    for x, z in ((-2.0, 1.75), (1.35, 1.75)):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.016, depth=0.36, location=(x, 0.01, z))
        active().data.materials.append(sconce)
    # brume légère : rend visible le cône du spot
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -1.6, 1.6))
    v = active()
    v.name = 'Brume'
    v.scale = (7, 3.3, 3.2)
    vm = bpy.data.materials.new('Brume')
    vm.use_nodes = True
    nt = vm.node_tree
    nt.nodes.remove(nt.nodes.get('Principled BSDF'))
    pv = nt.nodes.new('ShaderNodeVolumePrincipled')
    pv.inputs['Density'].default_value = haze
    pv.inputs['Anisotropy'].default_value = 0.55
    nt.links.new(pv.outputs['Volume'], nt.nodes.get('Material Output').inputs['Volume'])
    v.data.materials.append(vm)
    v.visible_shadow = False


# ---------------------------------------------------------------------- scène test : image fixe
def scene_cible(quality):
    """2 images fixes : 1 = plan héros 3/4 dans le bar, 2 = macro sur le T20 (nid d'abeille éclairé)."""
    sc = K.reset(2, quality, world=(0.002, 0.002, 0.003), world_strength=1.0)
    sc.cycles.volume_bounces = 0
    sc.cycles.volume_step_rate = 4.0
    sc.render.use_motion_blur = False
    root, zones = build_board()
    lounge(tuple(root.location))
    mats = {}
    darts = [build_dart(f'Flechette{k}', mats) for k in range(3)]
    place_dart(root, darts[0], 'T', 20, frac=0.55, side=-0.45, tilt=10, yaw=-3, roll=10)
    place_dart(root, darts[1], 'T', 20, frac=0.45, side=0.05, tilt=8, yaw=1, roll=40)
    place_dart(root, darts[2], 'T', 20, frac=0.60, side=0.50, tilt=11, yaw=4, roll=75)
    # cible vivante : T20 en or incandescent, onde cyan qui s'éloigne, bull magenta
    t20 = board_point('T', 20)
    wave = wave_from(t20, 0.17, width=0.026, color=LED_CYAN, peak=1.5)

    def glow(z, o):
        if z == 'T20':
            return (LED_GOLD, 0.75)
        if z in ('DB', 'SB'):
            return (LED_MAGENTA, 0.6)
        return None            # l'onde cyan (wave) est pour l'animation : en image fixe elle délave la cible
    set_glow(zones, glow)
    # caméras
    focus = to_world(root, board_point('T', 20))
    cam1, tgt1 = camera((0.60, -1.00, 1.60), (focus.x - 0.10, focus.y, 1.75), lens=40, fstop=2.0)
    cam1.data.clip_start = 0.01
    cam1.data.dof.focus_object = None
    cam1.data.dof.focus_distance = (cam1.location - focus).length - 0.04
    tip = to_world(root, board_point('T', 20, 0.55, -0.45))
    cam2, tgt2 = camera((tip.x + 0.075, tip.y - 0.055, tip.z + 0.015), (tip.x - 0.005, tip.y - 0.012, tip.z + 0.006), lens=85, fstop=8)
    cam2.name = 'CameraMacro'
    cam2.data.clip_start = 0.004
    cam2.data.dof.focus_object = None
    cam2.data.dof.focus_distance = (cam2.location - tip).length
    sc.timeline_markers.new('heros', frame=1).camera = cam1
    sc.timeline_markers.new('macro', frame=2).camera = cam2
    sc.camera = cam1
    return sc


# ---------------------------------------------------------------------- animation démo : TON 80 « réaliste premium »
def zone_ring_num(z):
    if z in ('DB', 'SB'):
        return z, None
    ring = z[:2] if z[:2] in ('SI', 'SO') else z[:1]
    return ring, int(z[len(ring):])


def zone_angle(z):
    ring, num = zone_ring_num(z)
    return None if num is None else (90 - 18 * ORDER.index(num)) % 360


LIFT = {'DB': 0.060, 'SB': 0.050, 'SI': 0.070, 'T': 0.100, 'SO': 0.085, 'D': 0.120}


def led_pcb(root, zones):
    """Circuit des LED derrière les segments (vue éclatée) : une à trois LED par zone, même allumage que la zone."""
    pcb_m = mat('Circuit', (0.008, 0.028, 0.016), rough=0.45, coat=0.3)
    lathe('Circuit', [(0.0, -0.0050), (0.2003, -0.0050), (0.2003, -0.0043), (0.0, -0.0043)], pcb_m, root, segs=96)
    chip_m = bpy.data.materials.new('LED')
    chip_m.use_nodes = True
    nt = chip_m.node_tree
    b = _bsdf(chip_m)
    b.inputs['Base Color'].default_value = (0.8, 0.8, 0.78, 1)
    b.inputs['Roughness'].default_value = 0.3
    led = _attr(nt, 'led', -600, 300)
    glow = _attr(nt, 'glow', -600, 500)
    k = _n(nt, 'ShaderNodeMath', -400, 500, operation='MULTIPLY')
    k.inputs[1].default_value = 7.0
    nt.links.new(glow.outputs['Fac'], k.inputs[0])
    em = _n(nt, 'ShaderNodeVectorMath', -200, 400, operation='SCALE')
    nt.links.new(led.outputs['Color'], em.inputs[0])
    nt.links.new(k.outputs[0], em.inputs['Scale'])
    nt.links.new(em.outputs['Vector'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 1.0
    chips = {z: [] for z in zones}
    for z in zones:
        ring, num = zone_ring_num(z)
        if num is None:
            pts = [Vector((0, 0, 0))] if z == 'DB' else [Vector((0.016 * math.cos(math.radians(a)), 0.016 * math.sin(math.radians(a)), 0))
                                                         for a in range(0, 360, 60)]
        else:
            n = 3 if ring == 'SI' else 2 if ring == 'SO' else 1
            pts = [board_point(ring, num, (j + 0.5) / n) for j in range(n)]
        for j, p in enumerate(pts):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(p.x, p.y, -0.0036))
            c = active()
            c.name = f'LED_{z}_{j}'
            c.scale = (0.005, 0.005, 0.0014)
            c.parent = root
            c.location = (p.x, p.y, -0.0036)
            c.data.materials.append(chip_m)
            c['led'], c['glow'] = LED_CYAN, 0.0
            chips[z].append(c)
    return chips


def dart_rig(name, mats, root, seg, ring, num, frac, side, tilt, yaw, roll, depth=0.006, point=None):
    """Repère « pose » à la position finale (axe Z = sortie de la cible), fléchette enfant qui se déplace sur cet axe.
    La pose suit le segment : la fléchette bouge avec lui (enfoncement, vue éclatée). point = position libre (bull)."""
    p = to_world(root, point if point is not None else board_point(ring, num, frac, side))
    out = Vector((math.sin(math.radians(yaw)), -1.0, math.sin(math.radians(tilt)))).normalized()
    pose = empty(name + '_pose', tuple(p - out * depth))
    pose.rotation_euler = (out.to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), math.radians(roll))).to_euler()
    d = build_dart(name, mats)
    d.parent = pose
    bpy.context.view_layer.update()
    mw = pose.matrix_world.copy()
    pose.parent = seg
    pose.matrix_parent_inverse = seg.matrix_world.inverted()
    pose.matrix_world = mw
    return pose, d


def fly(d, f0, f1, dist, spin=540.0, frames=150):
    """Vol de la fléchette le long de son axe (arrivée en f1), rotation des ailettes, puis vibration à l'impact."""
    for f in range(1, frames + 1):
        if f < f0:
            loc, rz, rx, ry = (0, 0, 6.0), 0.0, 0.0, 0.0                     # hors champ (loin derrière la caméra)
        elif f <= f1:
            t = (f - f0) / max(1, f1 - f0)
            r = dist * (1 - t)
            loc = (0, 0.12 * r * r, r)
            rz, rx, ry = math.radians(spin * (1 - t)), 0.0, 0.0
        else:
            t = f - f1
            amp = math.radians(4.5) * math.exp(-t / 5.0)
            loc, rz = (0, 0, 0), 0.0
            rx, ry = amp * math.sin(2 * math.pi * t / 4.2), 0.6 * amp * math.cos(2 * math.pi * t / 4.2)
        d.location = loc
        d.rotation_euler = (rx, ry, rz)
        d.keyframe_insert('location', frame=f)
        d.keyframe_insert('rotation_euler', frame=f)
    K.interp(d, 'LINEAR')
    # saut instantané (pas de traînée de flou) entre « hors champ » et le début du vol
    ad = d.animation_data
    for fc in K.fcurves(ad.action):
        for kp in fc.keyframe_points:
            if kp.co[0] == f0 - 1:
                kp.interpolation = 'CONSTANT'


def scene_demo(quality):
    """TON 80 réaliste (5 s) : 1 ralenti macro, 2 deux fléchettes + ondes de lumière, 3 vue éclatée des LED,
    4 recul dans le bar, néon TON 80."""
    N = 150
    sc = K.reset(N, quality, world=(0.002, 0.002, 0.003), world_strength=1.0)
    sc.cycles.volume_step_rate = 4.0
    root, zones = build_board()
    lounge(tuple(root.location), dim=0.55)
    chips = led_pcb(root, zones)
    mats = {}
    seg = zones['T20']
    HITS = [18, 46, 58]
    rigs = [dart_rig('Flechette0', mats, root, seg, 'T', 20, 0.55, -0.45, 10, -3, 10),
            dart_rig('Flechette1', mats, root, seg, 'T', 20, 0.45, 0.05, 8, 1, 40),
            dart_rig('Flechette2', mats, root, seg, 'T', 20, 0.60, 0.50, 11, 4, 75)]
    fly(rigs[0][1], 3, HITS[0], 0.30, spin=200)            # ralenti
    fly(rigs[1][1], 40, HITS[1], 1.4)
    fly(rigs[2][1], 52, HITS[2], 1.4)

    # néon TON 80 qui s'allume en grésillant (plan 4)
    neon_m = K.light_mat('NeonTON80', (1.0, 0.55, 0.10), 0.0)
    t = text('NeonTON80', 'TON 80', 0.26, neon_m, None, font='Saira-BlackItalic.ttf', bevel=0.005, fill='NONE', bevel_res=3)
    t.location = (-0.78, 0.012, 1.62)
    t.rotation_euler = (math.radians(90), 0, 0)
    sock = K.emit_socket(neon_m)
    pts = [(1, 0.0), (117, 0.0), (118, 3.5), (119, 0.3), (121, 4.5), (122, 0.6), (124, 5.5), (150, 5.5)]
    K.key_socket(neon_m, sock, pts, mode='CONSTANT')

    # mouvements des segments : enfoncement à chaque impact, vue éclatée (montée 76-88, retour sec 100-104)
    rnd = random.Random(4)
    stag = {z: rnd.uniform(0, 3.0) for z in zones}

    def zpos(z, f):
        ring, _ = zone_ring_num(z)
        v = 0.0
        if z == 'T20':
            for h in HITS:
                dt = f - h
                if 0 <= dt <= 6:
                    v += -0.0018 * math.exp(-dt / 1.6) * math.cos(dt * 1.3)
        s0 = 76 + stag[z]
        if s0 <= f < 100:
            u = min(1.0, (f - s0) / 12.0)
            v += LIFT[ring] * (1 - (1 - u) ** 3)
        elif 100 <= f < 104:
            u = (f - 100) / 4.0
            v += LIFT[ring] * (1 - u * u)
        return v

    for z, o in zones.items():
        last = None
        for f in range(1, N + 1):
            v = zpos(z, f)
            if last is None or abs(v - last) > 1e-7 or f in (1, N):
                o.location = (0, 0, v)
                o.keyframe_insert('location', index=2, frame=f)
            last = v
        K.interp(o, 'LINEAR', 'location')

    # lumière : impacts et ondes, balayage en vue éclatée, flash de fermeture, final
    t20c = board_point('T', 20)
    wave_cols = [LED_CYAN, LED_MAGENTA, LED_GOLD]

    def light(z, f):
        best = (LED_CYAN, 0.0)

        def take(c, v):
            nonlocal best
            if v > best[1]:
                best = (c, v)
        d = (zone_center(z) - t20c).length
        ang = zone_angle(z)
        for k, h in enumerate(HITS):
            dt = f - h
            if dt < 0:
                continue
            if z == 'T20':
                take(LED_GOLD, 2.2 * math.exp(-dt / 6.0) + (0.75 if k == 2 else 0.35))
            r = dt * 0.016
            if r < 0.5:
                take(wave_cols[k], 1.1 * math.exp(-((d - r) / 0.018) ** 2) * math.exp(-dt / 24.0))
        if 74 <= f < 104 and ang is not None:                         # balayage en vue éclatée
            sweep = (90 - (f - 74) * 26) % 360
            da = min(abs(ang - sweep), 360 - abs(ang - sweep))
            take(LED_CYAN if (f // 8) % 2 == 0 else LED_MAGENTA, 1.5 * math.exp(-(da / 28.0) ** 2))
        if z in ('DB', 'SB') and 74 <= f < 104:
            take(LED_MAGENTA, 0.9 + 0.5 * math.sin(f * 0.6))
        if 104 <= f <= 112:                                            # « clac » : flash de fermeture
            take(LED_GOLD, 2.4 * math.exp(-(f - 104) / 2.5))
        if f > 112 and ang is not None:                                # final : couronnes qui tournent
            rot = (f - 112) * 9
            k3 = int(((ang + rot) % 360) // 120)
            ring, _ = zone_ring_num(z)
            if ring in ('T', 'D'):
                take((LED_CYAN, LED_MAGENTA, LED_GOLD)[k3], 0.9)
        if z == 'T20' and f > 112:
            take(LED_GOLD, 1.3)
        return best

    for z, o in zones.items():
        targets = [o] + chips[z]
        prev = None
        for f in range(1, N + 1):
            c, v = light(z, f)
            cur = (tuple(round(x, 3) for x in c), round(v, 3))
            if cur != prev or f == N:
                for ob in targets:
                    ob['led'], ob['glow'] = c, v
                    ob.keyframe_insert('["glow"]', frame=f)
                    ob.keyframe_insert('["led"]', frame=f)
            prev = cur

    # caméras (coupes en 37, 73, 111)
    tip = to_world(root, board_point('T', 20, 0.55, -0.45))
    C = Vector(root.location)
    cam1, t1 = camera((tip.x + 0.080, tip.y - 0.058, tip.z + 0.016), (tip.x - 0.005, tip.y - 0.012, tip.z + 0.006), lens=85, fstop=7)
    key(cam1, 'location', [(1, (tip.x + 0.080, tip.y - 0.058, tip.z + 0.016)), (36, (tip.x + 0.068, tip.y - 0.050, tip.z + 0.020))], 'LINEAR')
    cam1.data.dof.focus_object = None
    cam1.data.dof.focus_distance = 0.098
    cam1.data.clip_start = 0.004
    focus = to_world(root, t20c)
    cam2, t2 = camera((0.34, -0.62, 1.86), (focus.x - 0.02, focus.y, focus.z - 0.03), lens=50, fstop=2.8)
    key(cam2, 'location', [(37, (0.34, -0.62, 1.86)), (72, (0.27, -0.50, 1.86))], 'LINEAR')
    cam2.data.dof.focus_object = None
    cam2.data.dof.focus_distance = 0.66
    cam2.data.clip_start = 0.01
    pts3 = []
    for f in (73, 92, 110):
        a = math.radians(48 - (f - 73) * 0.8)
        pts3.append((f, (C.x + 0.78 * math.sin(a), C.y - 0.78 * math.cos(a), 1.56 + (f - 73) * 0.002)))
    cam3, t3 = camera(pts3[0][1], (C.x - 0.02, C.y, C.z + 0.02), lens=35, fstop=4)
    key(cam3, 'location', pts3, 'BEZIER')
    cam3.data.dof.focus_object = None
    cam3.data.dof.focus_distance = 0.78
    cam3.data.clip_start = 0.01
    cam4, t4 = camera((0.20, -0.48, 1.78), (C.x, C.y, C.z + 0.05), lens=32, fstop=2.8)
    key(cam4, 'location', [(111, (0.20, -0.48, 1.78)), (150, (0.62, -1.22, 1.64))], 'BEZIER', 'EASE_OUT')
    key(t4, 'location', [(111, (C.x, C.y, C.z + 0.05)), (150, (-0.24, 0.0, 1.78))], 'BEZIER', 'EASE_OUT')
    cam4.data.dof.focus_object = root
    cam4.data.clip_start = 0.01
    for f, c in ((1, cam1), (37, cam2), (73, cam3), (111, cam4)):
        sc.timeline_markers.new(f'plan{f}', frame=f).camera = c
    sc.camera = cam1
    K.fade_io(sc, N, fade_in=3, fade_out=8)
    return sc


RING_ORDER = ['DB', 'SB', 'SI', 'T', 'SO', 'D']


def bake_lights(objs_by_zone, fn, n):
    """Clés d'allumage image par image ; fn(zone, image) -> (couleur, intensité). Clés seulement aux changements."""
    for z, objs in objs_by_zone.items():
        prev = None
        for f in range(1, n + 1):
            c, v = fn(z, f)
            cur = (tuple(round(x, 3) for x in c), round(v, 3))
            if cur != prev or f == n:
                for ob in objs:
                    ob['led'], ob['glow'] = c, v
                    ob.keyframe_insert('["glow"]', frame=f)
                    ob.keyframe_insert('["led"]', frame=f)
            prev = cur


def bake_depth(zones, fn, n):
    """Avancée des segments vers la salle (m) image par image ; fn(zone, image) -> z."""
    for z, o in zones.items():
        last = None
        for f in range(1, n + 1):
            v = fn(z, f)
            if last is None or abs(v - last) > 1e-7 or f in (1, n):
                o.location = (0, 0, v)
                o.keyframe_insert('location', index=2, frame=f)
            last = v
        K.interp(o, 'LINEAR', 'location')


def scene_hattrick(quality):
    """HAT TRICK réaliste (5 s) : 1 trois fléchettes dans le bull, anneaux de lumière concentriques,
    2 macro en orbite autour des trois fléchettes, 3 la cible ondule comme une membrane + spirale de lumière,
    4 néon HAT TRICK dans le bar."""
    N = 150
    sc = K.reset(N, quality, world=(0.002, 0.002, 0.003), world_strength=1.0)
    sc.cycles.volume_step_rate = 4.0
    root, zones = build_board()
    lounge(tuple(root.location), dim=0.5)
    mats = {}
    bull = zones['DB']
    HITS = [14, 26, 38]
    spots = [Vector((-0.0042, 0.0030, 0)), Vector((0.0045, 0.0022, 0)), Vector((0.0004, -0.0046, 0))]
    rigs = [dart_rig(f'Flechette{k}', mats, root, bull, None, None, 0, 0, tilt, yaw, roll, point=spots[k])
            for k, (tilt, yaw, roll) in enumerate(((9, -4, 15), (11, 3, 55), (7, 0, 95)))]
    for k, h in enumerate(HITS):
        fly(rigs[k][1], h - 7, h, 1.5)

    neon_m = K.light_mat('NeonHAT', K.CYAN, 0.0)
    t = text('NeonHATTRICK', 'HAT TRICK', 0.17, neon_m, None, font='Saira-BlackItalic.ttf', bevel=0.0045, fill='NONE', bevel_res=3)
    t.location = (-0.80, 0.012, 1.63)
    t.rotation_euler = (math.radians(90), 0, 0)
    K.key_socket(neon_m, K.emit_socket(neon_m),
                 [(1, 0.0), (119, 0.0), (120, 3.0), (121, 0.2), (123, 4.0), (124, 0.4), (126, 5.0), (150, 5.0)], mode='CONSTANT')

    # la cible ondule : trois vagues de profondeur qui partent du bull (les fléchettes suivent le bull)
    PULSES = [86, 97, 108]

    def depth(z, f):
        ring, _ = zone_ring_num(z)
        i = RING_ORDER.index(ring)
        v = 0.0
        for k, p in enumerate(PULSES):
            dt = f - (p + 1.6 * i)
            v += (0.030 - 0.005 * k) * math.exp(-(dt / 2.4) ** 2)
        return v
    bake_depth(zones, depth, N)

    # lumière
    wave_cols = [LED_CYAN, LED_MAGENTA, LED_GOLD]

    def light(z, f):
        best = [LED_CYAN, 0.0]

        def take(c, v):
            if v > best[1]:
                best[0], best[1] = c, v
        ring, num = zone_ring_num(z)
        rz = zone_center(z).length
        ang = zone_angle(z)
        if f < HITS[0]:                                                     # la cible respire en attendant
            take(LED_CYAN, 0.035 + 0.03 * math.sin(f * 0.35 + rz * 30))
        for k, h in enumerate(HITS):
            dt = f - h
            if dt < 0:
                continue
            if z == 'DB':
                take(LED_GOLD, 2.6 * math.exp(-dt / 5.0) + 0.5)
            r = dt * 0.022                                                  # anneau de lumière qui s'éloigne du bull
            take(wave_cols[k], 1.15 * math.exp(-((rz - r) / 0.018) ** 2) * math.exp(-dt / 16.0))
        if 81 <= f < 118 and ang is not None:                              # spirale à trois bras
            u = 3 * ang / 360 + rz / 0.06 - (f - 81) * 0.09
            v = math.cos(2 * math.pi * u)
            if v > 0.35:
                take((LED_CYAN, LED_MAGENTA, LED_GOLD)[int(math.floor(u)) % 3], 1.15 * ((v - 0.35) / 0.65) ** 1.5)
        for p in PULSES:                                                    # chaque vague de profondeur s'éclaire
            dt = f - (p + 1.6 * RING_ORDER.index(ring))
            take(LED_GOLD if ring in ('DB', 'SB') else LED_CYAN, 0.55 * math.exp(-(dt / 1.6) ** 2))
        if f >= 118:                                                        # final : couronnes alternées
            pal = {'D': LED_GOLD, 'T': LED_MAGENTA, 'SB': LED_CYAN, 'DB': LED_GOLD}
            if ring in pal:
                take(pal[ring], 0.9 + 0.25 * math.sin((f - 118) * 0.4 + (ang or 0) / 30))
        return tuple(best[0]), best[1]
    bake_lights({z: [o] for z, o in zones.items()}, light, N)

    # caméras (coupes en 41, 81, 116)
    B = to_world(root, Vector((0, 0, 0)))
    cam1, t1 = camera((0.30, -0.80, 1.70), (B.x, B.y, B.z), lens=50, fstop=2.8)
    key(cam1, 'location', [(1, (0.30, -0.80, 1.70)), (40, (0.22, -0.66, 1.72))], 'LINEAR')
    cam1.data.dof.focus_object = None
    cam1.data.dof.focus_distance = 0.80
    cam1.data.clip_start = 0.01
    orbit = []
    for f in (41, 60, 80):
        th = math.radians(-35 + (f - 41) * 1.9)
        orbit.append((f, (B.x + 0.13 * math.cos(th), B.y - 0.11, B.z + 0.13 * math.sin(th))))
    cam2, t2 = camera(orbit[0][1], (B.x, B.y - 0.03, B.z), lens=60, fstop=7)
    key(cam2, 'location', orbit, 'BEZIER')
    cam2.data.dof.focus_object = t2
    cam2.data.clip_start = 0.004
    cam3, t3 = camera((0.22, -1.00, 1.62), (B.x, B.y, B.z), lens=40, fstop=3.5)
    key(cam3, 'location', [(81, (0.22, -1.00, 1.62)), (115, (0.31, -1.16, 1.60))], 'LINEAR')
    cam3.data.dof.focus_object = root
    cam3.data.clip_start = 0.01
    cam4, t4 = camera((0.52, -0.98, 1.63), (-0.16, 0.0, 1.76), lens=36, fstop=2.8)
    key(cam4, 'location', [(116, (0.52, -0.98, 1.63)), (150, (0.66, -1.20, 1.62))], 'BEZIER', 'EASE_OUT')
    cam4.data.dof.focus_object = root
    cam4.data.clip_start = 0.01
    for f, c in ((1, cam1), (41, cam2), (81, cam3), (116, cam4)):
        sc.timeline_markers.new(f'plan{f}', frame=f).camera = c
    sc.camera = cam1
    K.fade_io(sc, N, fade_in=3, fade_out=8)
    return sc


# ---------------------------------------------------------------------- démo explosion : THREE IN THE BLACK
def tau_of(f):
    """Temps de la simulation selon l'image : normal, figé (bullet time), rembobiné, puis cible reformée."""
    if f < 40:
        return float(f)
    frozen = 39.0 + (f - 40) * 0.04
    if f < 95:
        return frozen
    if f < 135:
        u = (f - 95) / 39.0
        e = u * u * (3 - 2 * u)
        top = 39.0 + 54 * 0.04
        return top + (29.0 - top) * e
    return 29.0


FEU_DENS = float(os.environ.get('HK_FEU_DENS', 40))   # densité de fumée au cœur (Cycles 5 : il en faut beaucoup)
FEU_EK = float(os.environ.get('HK_FEU_EK', 420))      # émission au cœur : radiance vue ≈ émission / densité


def fireball_material():
    """Boule de feu volumétrique : bruit 4D qui évolue, couleur de corps noir (flamme réelle), fumée qui gagne."""
    m = bpy.data.materials.new('BouleDeFeu')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes.get('Principled BSDF'))
    out = nt.nodes.get('Material Output')
    # coordonnées normalisées (P - centre) / rayon : calculées en espace monde, sans dépendre de l'espace objet
    geo = _n(nt, 'ShaderNodeNewGeometry', -1900, 100)
    oi = _n(nt, 'ShaderNodeObjectInfo', -1900, -100)
    rad = _n(nt, 'ShaderNodeValue', -1900, -300)
    rad.name = 'Rad'
    inv = _n(nt, 'ShaderNodeMath', -1700, -300, operation='DIVIDE')
    inv.inputs[0].default_value = 1.0
    nt.links.new(rad.outputs[0], inv.inputs[1])
    rel = _n(nt, 'ShaderNodeVectorMath', -1700, 0, operation='SUBTRACT')
    nt.links.new(geo.outputs['Position'], rel.inputs[0])
    nt.links.new(oi.outputs['Location'], rel.inputs[1])
    q = _n(nt, 'ShaderNodeVectorMath', -1500, 0, operation='SCALE')
    nt.links.new(rel.outputs['Vector'], q.inputs[0])
    nt.links.new(inv.outputs[0], q.inputs['Scale'])
    ln = _n(nt, 'ShaderNodeVectorMath', -1200, 200, operation='LENGTH')
    nt.links.new(q.outputs['Vector'], ln.inputs[0])
    wob = _n(nt, 'ShaderNodeMath', -1100, 300, operation='MULTIPLY_ADD')     # rayon + (bruit - 0,5) × 0,8
    wob.inputs[1].default_value = 0.8
    wob.inputs[2].default_value = -0.4
    pert = _n(nt, 'ShaderNodeMath', -1050, 200, operation='ADD')
    nt.links.new(ln.outputs['Value'], pert.inputs[0])
    nt.links.new(wob.outputs[0], pert.inputs[1])
    fall = _n(nt, 'ShaderNodeMapRange', -1000, 200)
    fall.inputs['From Min'].default_value, fall.inputs['From Max'].default_value = 0.15, 0.95
    fall.inputs['To Min'].default_value, fall.inputs['To Max'].default_value = 1.0, 0.0
    nt.links.new(pert.outputs[0], fall.inputs['Value'])
    evo = _n(nt, 'ShaderNodeValue', -1400, -300)
    evo.name = 'Evo'
    nz = _n(nt, 'ShaderNodeTexNoise', -1000, -100, noise_dimensions='4D')
    nz.inputs['Scale'].default_value = 3.0
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.58
    nt.links.new(q.outputs['Vector'], nz.inputs['Vector'])
    nt.links.new(evo.outputs[0], nz.inputs['W'])
    nt.links.new(nz.outputs['Fac'], wob.inputs[0])
    nd = _n(nt, 'ShaderNodeMapRange', -800, -100)
    nd.inputs['From Min'].default_value, nd.inputs['From Max'].default_value = 0.42, 0.62
    nt.links.new(nz.outputs['Fac'], nd.inputs['Value'])
    dens_shape = _n(nt, 'ShaderNodeMath', -600, 100, operation='MULTIPLY')
    nt.links.new(fall.outputs['Result'], dens_shape.inputs[0])
    nt.links.new(nd.outputs['Result'], dens_shape.inputs[1])
    dk = _n(nt, 'ShaderNodeValue', -800, 300)
    dk.name = 'Dens'
    dens = _n(nt, 'ShaderNodeMath', -400, 100, operation='MULTIPLY')
    nt.links.new(dens_shape.outputs[0], dens.inputs[0])
    nt.links.new(dk.outputs[0], dens.inputs[1])
    # température : poches de cœur chaudes, bords froids ; « Heat » baisse avec le temps
    core = _n(nt, 'ShaderNodeMapRange', -400, -150)
    core.inputs['From Min'].default_value, core.inputs['From Max'].default_value = 0.18, 0.58
    nt.links.new(dens_shape.outputs[0], core.inputs['Value'])
    hot = _n(nt, 'ShaderNodeMath', -250, -150, operation='POWER')
    nt.links.new(core.outputs['Result'], hot.inputs[0])
    hot.inputs[1].default_value = 2.0
    heat = _n(nt, 'ShaderNodeValue', -600, -350)
    heat.name = 'Heat'
    bi = _n(nt, 'ShaderNodeMath', -100, -250, operation='MULTIPLY')
    nt.links.new(hot.outputs[0], bi.inputs[0])
    nt.links.new(heat.outputs[0], bi.inputs[1])
    bi2 = _n(nt, 'ShaderNodeMath', 50, -250, operation='MULTIPLY')
    nt.links.new(bi.outputs[0], bi2.inputs[0])
    bi2.inputs[1].default_value = FEU_EK
    tcol = _n(nt, 'ShaderNodeMath', -100, -450, operation='MULTIPLY')      # couleur : jaune au début, rouge en refroidissant
    tcol.use_clamp = True
    nt.links.new(bi.outputs[0], tcol.inputs[0])
    tcol.inputs[1].default_value = 2.2
    ramp = _n(nt, 'ShaderNodeValToRGB', 50, -450)                  # palette de flamme : rouge sombre -> orange -> jaune
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.15, 0.01, 0.0, 1)
    els[1].position, els[1].color = 1.0, (1.0, 0.75, 0.25, 1)
    e2 = els.new(0.35)
    e2.color = (0.85, 0.12, 0.0, 1)
    e3 = els.new(0.7)
    e3.color = (1.0, 0.38, 0.03, 1)
    nt.links.new(tcol.outputs[0], ramp.inputs['Fac'])
    pv = _n(nt, 'ShaderNodeVolumePrincipled', 250, 0)
    pv.inputs['Color'].default_value = (0.018, 0.016, 0.015, 1)
    pv.inputs['Anisotropy'].default_value = 0.25
    for nom in ('Density Attribute', 'Temperature Attribute'):   # maillage : pas d'attribut de grille à multiplier
        if nom in pv.inputs:
            pv.inputs[nom].default_value = ''
    nt.links.new(dens.outputs[0], pv.inputs['Density'])
    nt.links.new(bi2.outputs[0], pv.inputs['Emission Strength'])
    nt.links.new(ramp.outputs['Color'], pv.inputs['Emission Color'])
    nt.links.new(pv.outputs['Volume'], out.inputs['Volume'])
    return m


def shock_material(name='OndeDeChoc', ior=1.05, rim=(1.0, 0.55, 0.2), blend=0.12, refraction_only=False):
    """Onde de choc : bulle de « verre » à peine plus dense que l'air (déforme le décor) + liseré lumineux.
    Avec un indice plus fort, c'est la lentille gravitationnelle du trou noir."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes.get('Principled BSDF'))
    out = nt.nodes.get('Material Output')
    # lentille du trou noir : réfraction seule (aucun reflet : la sphère elle-même ne se voit pas)
    gl = _n(nt, 'ShaderNodeBsdfRefraction' if refraction_only else 'ShaderNodeBsdfGlass', -400, 100)
    gl.inputs['IOR'].default_value = ior
    gl.inputs['Roughness'].default_value = 0.0
    tr = _n(nt, 'ShaderNodeBsdfTransparent', -400, -100)
    vis = _n(nt, 'ShaderNodeValue', -600, 300)
    vis.name = 'Vis'
    mix = _n(nt, 'ShaderNodeMixShader', -150, 0)
    nt.links.new(vis.outputs[0], mix.inputs['Fac'])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    lw = _n(nt, 'ShaderNodeLayerWeight', -600, -300)
    lw.inputs['Blend'].default_value = blend
    em = _n(nt, 'ShaderNodeEmission', -400, -300)
    em.inputs['Color'].default_value = (*rim, 1)
    rim = _n(nt, 'ShaderNodeMath', -400, -500, operation='MULTIPLY')
    nt.links.new(lw.outputs['Facing'], rim.inputs[0])
    nt.links.new(vis.outputs[0], rim.inputs[1])
    nt.links.new(rim.outputs[0], em.inputs['Strength'])
    add = _n(nt, 'ShaderNodeAddShader', 50, -100)
    nt.links.new(mix.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    not_a_lamp = K.not_a_lamp
    not_a_lamp(m)
    return m


def scene_explosion(quality):
    """THREE IN THE BLACK (6 s) : surcharge, explosion volumétrique + onde de choc, temps figé autour de l'explosion,
    rembobinage (la cible se reforme), néon dans le bar."""
    N = 180
    sc = K.reset(N, quality, world=(0.002, 0.002, 0.003), world_strength=1.0)
    sc.frame_end = N
    sc.cycles.volume_step_rate = 1.0
    sc.cycles.volume_biased = True        # Cycles 5 : sans ça, la densité procédurale est sous-estimée (fumée trop fine)
    sc.cycles.transmission_bounces = 4
    root, zones = build_board()
    lounge(tuple(root.location), dim=0.45, haze=0.010)
    chips = led_pcb(root, zones)
    rnd = random.Random(11)
    # chaque segment pivote sur son propre centre
    centers = {}
    for z, o in zones.items():
        c = zone_center(z) if z not in ('DB', 'SB') else Vector((0, 0, 0))
        o.data.transform(Matrix.Translation(-c))
        o.location = c
        centers[z] = c.copy()
    mats = {}
    bull = zones['DB']
    spots = [Vector((-0.0050, 0.0030, 0)), Vector((0.0052, 0.0022, 0)), Vector((0.0002, -0.0056, 0))]
    rigs = [dart_rig(f'Flechette{k}', mats, root, bull, None, None, 0, 0, tilt, yaw, roll, point=spots[k])
            for k, (tilt, yaw, roll) in enumerate(((10, -6, 15), (12, 6, 55), (6, 0, 95)))]
    fly(rigs[2][1], 7, 14, 1.4, frames=N)

    # trajectoires des segments (dans le repère de la cible : Z = vers la salle, -Y = vers le sol)
    traj = {}
    for z, o in zones.items():
        c = centers[z]
        d = c.normalized() if c.length > 1e-6 else Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)).normalized()
        vr = rnd.uniform(0.8, 1.5) * (0.6 if z in ('DB', 'SB') else 1.0)
        vz = rnd.uniform(0.9, 2.0) * (1.4 if z in ('DB', 'SB') else 1.0)
        w = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized() * rnd.uniform(5, 13)
        traj[z] = (c, d * vr + Vector((0, 0, vz)), w, rnd.uniform(0, 6.28))

    def seg_pose(z, tau):
        c, v, w, ph = traj[z]
        if tau <= 30:
            amp = 0.0 if tau < 14 else 0.0016 * (tau - 14) / 16
            return c + Vector((0, 0, amp * math.sin(tau * 2.7 + ph))), Vector((0, 0, 0))
        t = (tau - 30) / 30.0
        k = 1.3
        q = (1 - math.exp(-k * t)) / k
        p = c + v * q + Vector((0, -0.5 * 3.2 * t * t, 0))
        return p, w * q

    for f in range(1, N + 1):
        tau = tau_of(f)
        for z, o in zones.items():
            p, r = seg_pose(z, tau)
            o.location = p
            o.rotation_euler = (r.x, r.y, r.z)
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('rotation_euler', frame=f)
    for o in zones.values():
        K.interp(o, 'LINEAR')

    # lumière des segments et du circuit
    def light(z, f):
        tau = tau_of(f)
        rz = zone_center(z).length
        if f >= 135:                                                         # cible reformée : couronnes or/magenta
            ring, _ = zone_ring_num(z)
            if f < 141:
                return (LED_GOLD, 2.2 * math.exp(-(f - 135) / 2.5))
            if ring in ('DB', 'SB'):
                return (LED_GOLD, 1.4)
            if ring in ('D', 'T'):
                return (LED_MAGENTA if ring == 'T' else LED_GOLD, 0.7 + 0.25 * math.sin(f * 0.3 + rz * 40))
            return (LED_CYAN, 0.0)
        if tau < 14:
            return (LED_CYAN, 0.03)
        if tau <= 30:                                                        # la lumière converge vers le bull
            front = 0.21 - (tau - 14) * 0.0135
            v = 1.4 * math.exp(-((rz - front) / 0.025) ** 2)
            if z in ('DB', 'SB'):
                v = max(v, 0.6 + 2.4 * (tau - 14) / 16)
                return ((1.0, 0.85, 0.6), v)
            return (LED_GOLD, v)
        t = tau - 30                                                         # braises qui refroidissent
        return ((1.0, 0.30, 0.05), 2.2 * math.exp(-t / 9.0) + 0.35)
    bake_lights({z: [o] for z, o in zones.items()}, light, N)

    def chip_light(z, f):
        tau = tau_of(f)
        if f >= 135 or tau < 30:
            return (LED_CYAN, 0.0)
        return ((1.0, 0.25, 0.05), 0.8 + 0.3 * math.sin(f * 1.7 + len(z)))
    bake_lights(chips, chip_light, N)

    # boule de feu, onde de choc, flash, étincelles, éclats
    B = to_world(root, Vector((0, 0, 0.06)))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=48, ring_count=24, location=tuple(B))
    fb = active()
    fb.name = 'BouleDeFeu'
    fbm = fireball_material()
    fb.data.materials.append(fbm)
    fb.visible_shadow = False
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32, location=tuple(B))
    sh = active()
    sh.name = 'OndeDeChoc'
    shm = shock_material()
    sh.data.materials.append(shm)
    sh.visible_shadow = False
    lt = K.point('Explosion', tuple(B + Vector((0, -0.15, 0))), 0, (1.0, 0.55, 0.22), radius=0.0)
    for owner, attr in ((lt, 'visible_camera'), (lt, 'visible_glossy'), (lt.data, 'use_camera'), (lt.data, 'visible_camera')):
        try:
            setattr(owner, attr, False)          # la lampe éclaire mais ne se voit pas (selon la version de Blender)
        except (AttributeError, TypeError):
            pass
    sparks_m = K.not_a_lamp(K.light_mat('Etincelle', (1.0, 0.62, 0.22), 40.0))
    chip_m = mat('Eclat', (0.01, 0.01, 0.012), rough=0.4)
    sparks = []
    for i in range(140):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=rnd.uniform(0.0016, 0.0034), subdivisions=1, location=tuple(B))
        o = active()
        o.data.materials.append(sparks_m)
        d = Vector((rnd.gauss(0, 1), -abs(rnd.gauss(0.7, 0.6)), rnd.gauss(0.15, 1))).normalized()
        sparks.append((o, d * rnd.uniform(3.5, 10.0), 0.0))
    for i in range(50):
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=rnd.uniform(0.006, 0.016), depth=0.004, location=tuple(B))
        o = active()
        o.data.materials.append(chip_m)
        d = Vector((rnd.gauss(0, 1), -abs(rnd.gauss(0.6, 0.5)), rnd.gauss(0, 1))).normalized()
        sparks.append((o, d * rnd.uniform(1.5, 4.5), rnd.uniform(6, 16)))
    evo, dens, heat, radv = (fbm.node_tree.nodes[n].outputs[0] for n in ('Evo', 'Dens', 'Heat', 'Rad'))
    vis = shm.node_tree.nodes['Vis'].outputs[0]
    for f in range(1, N + 1):
        tau = tau_of(f)
        t = max(0.0, tau - 30)
        on = tau > 30
        # avant la détonation : boule et onde cachées (un volume minuscule fait planter le rendu)
        r = max(0.02, 0.42 * (1 - math.exp(-t / 3.5)) + 0.012 * t)
        fb.scale = (r, r * 0.92, r)
        fb.location = B + Vector((0, -0.09 * min(t, 12) / 12, 0.012 * t))
        fb.hide_render = sh.hide_render = not on
        fb.keyframe_insert('scale', frame=f)
        fb.keyframe_insert('location', frame=f)
        fb.keyframe_insert('hide_render', frame=f)
        sh.keyframe_insert('hide_render', frame=f)
        evo.default_value = tau * 0.07
        heat.default_value = math.exp(-t / 8.0) if on else 0.0
        dens.default_value = FEU_DENS if on else 0.0
        radv.default_value = r
        for sock in (evo, heat, dens, radv):
            sock.keyframe_insert('default_value', frame=f)
        rs = max(0.02, 0.72 * (1 - math.exp(-t / 2.6)))
        sh.scale = (rs, rs, rs)
        sh.keyframe_insert('scale', frame=f)
        vis.default_value = (0.85 * math.exp(-max(0.0, t - 6) / 10.0)) if on else 0.0
        vis.keyframe_insert('default_value', frame=f)
        lt.data.energy = (1800 * math.exp(-t / 2.2) + 20 * math.exp(-t / 12)) if on else 0.0
        lt.data.keyframe_insert('energy', frame=f)
        tt_ = t / 30.0
        for o, v, spin in sparks:
            o.hide_render = not on
            o.keyframe_insert('hide_render', frame=f)
            if not on:
                o.location = B
                o.scale = (1, 1, 1)
            else:
                kd = 2.6 if spin == 0 else 1.6
                q = (1 - math.exp(-kd * tt_)) / kd
                o.location = B + v * q + Vector((0, 0, -0.5 * 4.0 * tt_ * tt_))
                o.scale = (1, 1, 1)
                o.rotation_euler = (spin * q * 3, spin * q * 2, spin * q)
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('scale', frame=f)
            if spin:
                o.keyframe_insert('rotation_euler', frame=f)
    for o in [fb, sh] + [x[0] for x in sparks]:
        K.interp(o, 'LINEAR')
    for nt_owner in (fbm, shm):
        K.interp(nt_owner.node_tree, 'LINEAR')

    neon_m = K.light_mat('NeonBLACK', (1.0, 0.62, 0.18), 0.0)
    tx = text('Neon3BLACK', '3 IN THE BLACK', 0.13, neon_m, None, font='Saira-BlackItalic.ttf', bevel=0.004, fill='NONE', bevel_res=3)
    tx.location = (-0.80, 0.012, 1.64)
    tx.rotation_euler = (math.radians(90), 0, 0)
    K.key_socket(neon_m, K.emit_socket(neon_m),
                 [(1, 0.0), (141, 0.0), (142, 3.0), (143, 0.2), (145, 4.0), (146, 0.5), (148, 5.0), (180, 5.0)], mode='CONSTANT')

    # caméras : 1 surcharge + explosion (1-39), 2 temps figé en orbite (40-94), 3 rembobinage (95-135), 4 bar (136-180)
    C = to_world(root, Vector((0, 0, 0)))
    cam1, t1 = camera((0.34, -0.86, 1.72), (C.x, C.y, C.z), lens=45, fstop=3.2)
    pts = [(1, (0.34, -0.86, 1.72)), (29, (0.28, -0.74, 1.73))]
    rs_ = random.Random(3)
    for f in range(30, 40):
        a = 0.018 * math.exp(-(f - 30) / 4)
        pts.append((f, (0.28 + 0.06 * (f - 30) / 9 + rs_.uniform(-a, a), -0.74 - 0.10 * (f - 30) / 9 + rs_.uniform(-a, a),
                        1.73 + rs_.uniform(-a, a))))
    key(cam1, 'location', pts, 'LINEAR')
    cam1.data.dof.focus_object = None
    cam1.data.dof.focus_distance = 0.82
    cam1.data.clip_start = 0.01
    orbit = []
    for f in (40, 58, 76, 94):
        th = math.radians(38 - (f - 40) * 1.45)
        rr = 1.05 - (f - 40) * 0.004
        orbit.append((f, (C.x + rr * math.sin(th), C.y - rr * math.cos(th) - 0.15, C.z + 0.10 - (f - 40) * 0.002)))
    cam2, t2 = camera(orbit[0][1], (C.x, C.y - 0.22, C.z + 0.02), lens=26, fstop=4.5)
    key(cam2, 'location', orbit, 'BEZIER')
    cam2.data.dof.focus_object = t2
    cam2.data.clip_start = 0.01
    cam3, t3 = camera((0.05, -1.15, 1.74), (C.x, C.y - 0.15, C.z), lens=30, fstop=5)
    key(cam3, 'location', [(95, (0.05, -1.15, 1.74)), (135, (0.12, -0.95, 1.73))], 'BEZIER')
    cam3.data.dof.focus_object = t3
    cam3.data.clip_start = 0.01
    cam4, t4 = camera((0.50, -1.00, 1.64), (-0.18, 0.0, 1.76), lens=34, fstop=2.8)
    key(cam4, 'location', [(136, (0.50, -1.00, 1.64)), (180, (0.66, -1.24, 1.62))], 'BEZIER', 'EASE_OUT')
    cam4.data.dof.focus_object = root
    cam4.data.clip_start = 0.01
    for f, c in ((1, cam1), (40, cam2), (95, cam3), (136, cam4)):
        sc.timeline_markers.new(f'plan{f}', frame=f).camera = c
    sc.camera = cam1
    K.fade_io(sc, N, fade_in=3, fade_out=9)
    return sc


# ---------------------------------------------------------------------- THREE IN A BED : le trou noir
def horizon_material():
    """Horizon du trou noir : noir absolu (n'émet ni ne reflète rien) + anneau de photons au bord."""
    m = bpy.data.materials.new('Horizon')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes.get('Principled BSDF'))
    out = nt.nodes.get('Material Output')
    fr = _n(nt, 'ShaderNodeFresnel', -600, 0)                    # ~0 de face, 1 en rasant : seul le bord brille
    fr.inputs['IOR'].default_value = 1.05
    pw = _n(nt, 'ShaderNodeMath', -400, 0, operation='POWER')
    nt.links.new(fr.outputs['Fac'], pw.inputs[0])
    pw.inputs[1].default_value = 2.0
    ring = _n(nt, 'ShaderNodeValue', -600, -200)
    ring.name = 'Ring'
    k = _n(nt, 'ShaderNodeMath', -200, 0, operation='MULTIPLY')
    nt.links.new(pw.outputs[0], k.inputs[0])
    nt.links.new(ring.outputs[0], k.inputs[1])
    em = _n(nt, 'ShaderNodeEmission', 0, 0)
    em.inputs['Color'].default_value = (1.0, 0.80, 0.55, 1)
    nt.links.new(k.outputs[0], em.inputs['Strength'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return K.not_a_lamp(m)


def accretion_material():
    """Disque d'accrétion : stries de gaz qui tournent (plus vite près du centre), blanc au bord intérieur,
    orange puis rouge sombre vers l'extérieur ; un côté plus brillant (le gaz vient vers nous)."""
    m = bpy.data.materials.new('Accretion')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes.get('Principled BSDF'))
    out = nt.nodes.get('Material Output')
    tc = _n(nt, 'ShaderNodeTexCoord', -1800, 0)
    sp = _n(nt, 'ShaderNodeSeparateXYZ', -1600, 0)
    nt.links.new(tc.outputs['Object'], sp.inputs[0])
    ang = _n(nt, 'ShaderNodeMath', -1400, 100, operation='ARCTAN2')
    nt.links.new(sp.outputs['Y'], ang.inputs[0])
    nt.links.new(sp.outputs['X'], ang.inputs[1])
    rr = _n(nt, 'ShaderNodeVectorMath', -1400, -150, operation='LENGTH')
    nt.links.new(tc.outputs['Object'], rr.inputs[0])
    # rotation différentielle : angle + Spin × (1,3 / r)^1,5
    spin = _n(nt, 'ShaderNodeValue', -1600, 300)
    spin.name = 'Spin'
    inv = _n(nt, 'ShaderNodeMath', -1200, -150, operation='DIVIDE')
    inv.inputs[0].default_value = 1.3
    nt.links.new(rr.outputs['Value'], inv.inputs[1])
    pw = _n(nt, 'ShaderNodeMath', -1050, -150, operation='POWER')
    nt.links.new(inv.outputs[0], pw.inputs[0])
    pw.inputs[1].default_value = 1.5
    turn = _n(nt, 'ShaderNodeMath', -900, 100, operation='MULTIPLY_ADD')
    nt.links.new(spin.outputs[0], turn.inputs[0])
    nt.links.new(pw.outputs[0], turn.inputs[1])
    nt.links.new(ang.outputs[0], turn.inputs[2])
    cs = _n(nt, 'ShaderNodeMath', -700, 200, operation='COSINE')
    sn = _n(nt, 'ShaderNodeMath', -700, 50, operation='SINE')
    nt.links.new(turn.outputs[0], cs.inputs[0])
    nt.links.new(turn.outputs[0], sn.inputs[0])
    rad = _n(nt, 'ShaderNodeMath', -700, -150, operation='MULTIPLY')
    nt.links.new(rr.outputs['Value'], rad.inputs[0])
    rad.inputs[1].default_value = 7.0
    cb = _n(nt, 'ShaderNodeCombineXYZ', -500, 50)
    nt.links.new(cs.outputs[0], cb.inputs['X'])
    nt.links.new(sn.outputs[0], cb.inputs['Y'])
    nt.links.new(rad.outputs[0], cb.inputs['Z'])
    nz = _n(nt, 'ShaderNodeTexNoise', -300, 50)
    nz.inputs['Scale'].default_value = 1.6
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.6
    nt.links.new(cb.outputs[0], nz.inputs['Vector'])
    streak = _n(nt, 'ShaderNodeMapRange', -100, 50)
    streak.inputs['From Min'].default_value, streak.inputs['From Max'].default_value = 0.35, 0.72
    streak.inputs['To Min'].default_value, streak.inputs['To Max'].default_value = 0.15, 1.6
    nt.links.new(nz.outputs['Fac'], streak.inputs['Value'])
    # profil radial : bord intérieur net, extérieur qui s'éteint
    prof_in = _n(nt, 'ShaderNodeMapRange', -900, -400)
    prof_in.inputs['From Min'].default_value, prof_in.inputs['From Max'].default_value = 1.25, 1.45
    nt.links.new(rr.outputs['Value'], prof_in.inputs['Value'])
    prof_out = _n(nt, 'ShaderNodeMapRange', -900, -600)
    prof_out.inputs['From Min'].default_value, prof_out.inputs['From Max'].default_value = 3.6, 1.6
    nt.links.new(rr.outputs['Value'], prof_out.inputs['Value'])
    prof = _n(nt, 'ShaderNodeMath', -700, -500, operation='MULTIPLY')
    nt.links.new(prof_in.outputs['Result'], prof.inputs[0])
    nt.links.new(prof_out.outputs['Result'], prof.inputs[1])
    # côté qui vient vers nous plus brillant (angle fixe, ne tourne pas)
    dop = _n(nt, 'ShaderNodeMath', -1200, 300, operation='COSINE')
    nt.links.new(ang.outputs[0], dop.inputs[0])
    dop2 = _n(nt, 'ShaderNodeMath', -1050, 300, operation='MULTIPLY_ADD')
    nt.links.new(dop.outputs[0], dop2.inputs[0])
    dop2.inputs[1].default_value = 0.45
    dop2.inputs[2].default_value = 1.0
    heat = _n(nt, 'ShaderNodeValue', -500, -700)
    heat.name = 'Heat'
    e1 = _n(nt, 'ShaderNodeMath', 100, -300, operation='MULTIPLY')
    nt.links.new(streak.outputs['Result'], e1.inputs[0])
    nt.links.new(prof.outputs[0], e1.inputs[1])
    e2 = _n(nt, 'ShaderNodeMath', 250, -300, operation='MULTIPLY')
    nt.links.new(e1.outputs[0], e2.inputs[0])
    nt.links.new(dop2.outputs[0], e2.inputs[1])
    e3 = _n(nt, 'ShaderNodeMath', 400, -300, operation='MULTIPLY')
    nt.links.new(e2.outputs[0], e3.inputs[0])
    nt.links.new(heat.outputs[0], e3.inputs[1])
    ramp = _n(nt, 'ShaderNodeValToRGB', -300, -300)
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (1.0, 0.93, 0.82, 1)
    els[1].position, els[1].color = 1.0, (0.35, 0.05, 0.02, 1)
    e = els.new(0.25)
    e.color = (1.0, 0.62, 0.22, 1)
    e = els.new(0.6)
    e.color = (0.85, 0.22, 0.05, 1)
    rpos = _n(nt, 'ShaderNodeMapRange', -500, -300)
    rpos.inputs['From Min'].default_value, rpos.inputs['From Max'].default_value = 1.25, 3.6
    nt.links.new(rr.outputs['Value'], rpos.inputs['Value'])
    nt.links.new(rpos.outputs['Result'], ramp.inputs['Fac'])
    em = _n(nt, 'ShaderNodeEmission', 600, -100)
    nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    nt.links.new(e3.outputs[0], em.inputs['Strength'])
    tr = _n(nt, 'ShaderNodeBsdfTransparent', 600, 100)
    add = _n(nt, 'ShaderNodeAddShader', 800, 0)
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    return K.not_a_lamp(m)


def annulus(name, r0, r1, material, segs=128, rings=8):
    bm = bmesh.new()
    rows = []
    for j in range(rings + 1):
        r = r0 + (r1 - r0) * j / rings
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), 0))
                     for i in range(segs)])
    for j in range(rings):
        for i in range(segs):
            bm.faces.new((rows[j][i], rows[j][(i + 1) % segs], rows[j + 1][(i + 1) % segs], rows[j + 1][i]))
    return _obj_from_bm(name, bm, material, None, smooth=True)


def smooth01(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def scene_trou_noir(quality):
    """THREE IN A BED (6 s) : trois fléchettes dans le triple 20, le lit s'effondre en trou noir. La cible
    tourbillonne et se fait aspirer (lentille gravitationnelle, disque d'accrétion), tout disparaît dans un point,
    puis la cible se remet en place d'un coup (onde de choc dorée) ; néon « 3 IN A BED » dans le bar.
    Images : fléchettes 4-10, 16-22, 28-34 ; naissance du trou 38-50 ; tourbillon 50-108 ; effondrement 108-121 ;
    noir 121-124 ; retour 125 ; bar et néon 139-180."""
    N = 180
    sc = K.reset(N, quality, world=(0.002, 0.002, 0.003), world_strength=1.0)
    sc.frame_end = N
    sc.cycles.volume_step_rate = 4.0
    sc.cycles.transmission_bounces = 6
    root, zones = build_board()
    lounge(tuple(root.location), dim=0.5, haze=0.012)
    rnd = random.Random(23)
    S = zone_center('T20')                                   # le lit (repère de la cible)
    centers = {}
    for z, o in zones.items():
        c = zone_center(z) if z not in ('DB', 'SB') else Vector((0, 0, 0))
        o.data.transform(Matrix.Translation(-c))
        o.location = c
        centers[z] = c.copy()
    mats = {}
    seg20 = zones['T20']
    rigs = []
    for k, (side, frac, tilt, yaw, roll) in enumerate(((-0.55, 0.45, 10, -5, 20), (0.0, 0.55, 12, 4, 70), (0.55, 0.5, 8, 7, 110))):
        rigs.append(dart_rig(f'Flechette{k}', mats, root, seg20, 'T', 20, frac, side, tilt, yaw, roll))
    for k, (f0, f1) in enumerate(((4, 10), (16, 22), (28, 34))):
        fly(rigs[k][1], f0, f1, 1.3, frames=N)

    # forces du tourbillon selon l'image
    def P(f):                                                 # aspiration (0 = au repos, 1 = tout au centre)
        if f < 50:
            return 0.0
        if f < 108:
            return 0.45 * smooth01((f - 50) / 58) ** 1.3
        if f < 121:
            u = (f - 108) / 13
            return 0.45 + 0.55 * u ** 2.2
        return 1.0

    def A(f):                                                 # tourbillon (rad au centre)
        if f < 40:
            return 0.0
        if f < 108:
            return 3.0 * smooth01((f - 40) / 68)
        return 3.0 + 4.0 * min(1.0, (f - 108) / 13) ** 1.6

    def pose(z, f):
        c = centers[z]
        r = c - S
        r.z = 0.0
        d = r.length
        if f >= 125:                                          # retour : ressort qui se calme
            g = f - 125
            w = 0.075 * math.exp(-g / 4.5) * math.cos(g * 1.15)
            return S + r * (1 + w) + Vector((0, 0, 0.006 * math.exp(-g / 4) * math.sin(g * 1.3 + d * 30))), (0, 0, 0), 1.0
        if f >= 121:
            return S + Vector((0, 0, -0.03)), (0, 0, 0), 0.02
        p = P(f) ** (1 + d / 0.07) if P(f) > 0 else 0.0
        th = A(f) * math.exp(-d / 0.13) + (2.0 * min(1.0, (f - 108) / 13) ** 2 if f > 108 else 0.0)
        ct, st = math.cos(th), math.sin(th)
        q = r * (1 - p)
        rot = Vector((q.x * ct - q.y * st, q.x * st + q.y * ct, 0))
        tumble = 2.5 * p * p
        return S + rot + Vector((0, 0, -0.035 * p)), (tumble * math.sin(d * 40), tumble * math.cos(d * 33), th), max(0.02, 1 - 0.97 * p)

    for f in range(1, N + 1):
        for z, o in zones.items():
            loc, rot, k = pose(z, f)
            o.location = loc
            o.rotation_euler = rot
            o.scale = (k, k, k)
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('rotation_euler', frame=f)
            o.keyframe_insert('scale', frame=f)
    for o in zones.values():
        K.interp(o, 'LINEAR')
        for fc in K.fcurves(o.animation_data.action):        # saut net au retour (pas de traînée sur tout l'écran)
            for kp in fc.keyframe_points:
                if kp.co[0] in (120.0, 121.0, 124.0):
                    kp.interpolation = 'CONSTANT'

    # lumières des segments : coups au triple 20, tourbillon de couleurs, flash doré au retour, final
    pal = [LED_CYAN, LED_MAGENTA, LED_GOLD]

    def light(z, f):
        c = centers[z]
        r = c - S
        d = r.length
        if f >= 125:
            ring, num = zone_ring_num(z)
            if f < 132:
                return (LED_GOLD, 1.6 * math.exp(-(f - 125) / 2.5) + 0.2)
            if z == 'T20':
                return (LED_GOLD, 2.2)
            if ring == 'T':
                return (LED_MAGENTA, 0.65 + 0.3 * math.sin(f * 0.35 + d * 30))
            if ring in ('DB', 'SB'):
                return (LED_GOLD, 0.9)
            return (LED_CYAN, 0.0)
        if f < 38:
            if z != 'T20':
                return (LED_CYAN, 0.04)
            v = 0.15
            for hit in (10, 22, 34):
                if f >= hit:
                    v = max(v, 2.6 * math.exp(-(f - hit) / 4.0) + 0.6 * (hit / 34))
            return (LED_CYAN, v)
        if f >= 121:
            return (LED_GOLD, 0.0)
        p = P(f) ** (1 + d / 0.07) if P(f) > 0 else 0.0
        a = math.atan2(r.y, r.x) / (2 * math.pi) + f * 0.012 + d * 3
        col = pal[int(a * 3) % 3]
        heat = smooth01((f - 38) / 30)
        return (col, heat * (0.25 + 2.6 * p) * (0.7 + 0.3 * math.sin(f * 0.5 + d * 60)))
    bake_lights({z: [o] for z, o in zones.items()}, light, N)

    # le trou noir (repère monde) : horizon, lentille, disque d'accrétion, point final
    Sw = to_world(root, S + Vector((0, 0, 0.012)))
    hor_m = horizon_material()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32, location=tuple(Sw))
    hor = active()
    hor.name = 'Horizon'
    hor.data.materials.append(hor_m)
    bpy.ops.object.shade_smooth()
    lens_m = shock_material('Lentille', ior=1.42, rim=(0.0, 0.0, 0.0), blend=0.06, refraction_only=True)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32, location=tuple(Sw))
    lens = active()
    lens.name = 'Lentille'
    lens.data.materials.append(lens_m)
    lens.visible_shadow = False
    bpy.ops.object.shade_smooth()
    acc_m = accretion_material()
    disk = annulus('Disque', 1.25, 3.6, acc_m)
    disk.location = Sw
    disk.rotation_euler = (math.radians(-14), math.radians(8), 0)   # presque de profil, légèrement vu du dessus
    disk.visible_shadow = False
    pt_m = K.not_a_lamp(K.light_mat('Singularite', (1.0, 0.95, 0.9), 80.0))
    bpy.ops.mesh.primitive_ico_sphere_add(radius=1.0, subdivisions=3, location=tuple(Sw))
    pt = active()
    pt.name = 'Singularite'
    pt.data.materials.append(pt_m)
    lt = K.point('LumiereTrou', tuple(Sw + Vector((0, -0.05, 0))), 0, (1.0, 0.62, 0.3), radius=0.0)
    try:
        lt.visible_volume_scatter = False          # n'éclaire pas la brume devant le trou (sinon l'horizon paraît gris)
    except AttributeError:
        pass
    shock_m = shock_material('OndeRetour', ior=1.06, rim=(1.0, 0.75, 0.3))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=64, ring_count=32, location=tuple(Sw))
    shk = active()
    shk.name = 'OndeRetour'
    shk.data.materials.append(shock_m)
    shk.visible_shadow = False

    ring = hor_m.node_tree.nodes['Ring'].outputs[0]
    vis = lens_m.node_tree.nodes['Vis'].outputs[0]
    spin = acc_m.node_tree.nodes['Spin'].outputs[0]
    heat = acc_m.node_tree.nodes['Heat'].outputs[0]
    svis = shock_m.node_tree.nodes['Vis'].outputs[0]
    spin_v = 0.0
    for f in range(1, N + 1):
        grow = smooth01((f - 38) / 14)
        if f < 108:
            rh = 0.017 * grow + 0.011 * smooth01((f - 52) / 56)
        elif f < 118:
            rh = 0.028 + 0.016 * smooth01((f - 108) / 10)
        elif f < 121:
            rh = 0.044 * (1 - (f - 118) / 3) ** 2
        else:
            rh = 0.0
        on = f >= 38 and f < 121
        hk = max(rh, 0.0005)
        hor.scale = (hk, hk, hk)
        lk = max(2.7 * rh, 0.0005)
        lens.scale = (lk, lk, lk)
        disk.scale = (max(rh, 0.0005),) * 3
        for o in (hor, lens, disk):
            o.hide_render = not on
            o.keyframe_insert('scale', frame=f)
            o.keyframe_insert('hide_render', frame=f)
        ring.default_value = 16.0 * grow if on else 0.0
        vis.default_value = 0.92 * grow if on else 0.0
        spin_v += 0.10 + 0.5 * smooth01((f - 100) / 20)
        spin.default_value = -spin_v
        heat.default_value = (3.5 * grow + 4.0 * smooth01((f - 100) / 18)) if on else 0.0
        for sk in (ring, vis, spin, heat):
            sk.keyframe_insert('default_value', frame=f)
        # point de lumière quand tout est avalé, puis le retour
        pk = 0.0
        if 117 <= f <= 124:
            pk = 0.002 + 0.006 * (f - 117) / 7
        pt.scale = (max(pk, 0.0001),) * 3
        pt.hide_render = pk == 0.0
        pt.keyframe_insert('scale', frame=f)
        pt.keyframe_insert('hide_render', frame=f)
        if f < 38:
            e = 0.0
        elif f < 121:
            e = 1.5 + 6 * smooth01((f - 40) / 70) + 14 * smooth01((f - 108) / 12)
        elif f < 125:
            e = 0.0
        else:
            e = 60 * math.exp(-(f - 125) / 2.5) + 3 * math.exp(-(f - 125) / 15)
        lt.data.energy = e
        lt.data.keyframe_insert('energy', frame=f)
        t = f - 125
        rs = max(0.0005, 0.65 * (1 - math.exp(-t / 3.0))) if t >= 0 else 0.0005
        shk.scale = (rs, rs, rs)
        shk.hide_render = t < 0
        shk.keyframe_insert('scale', frame=f)
        shk.keyframe_insert('hide_render', frame=f)
        svis.default_value = 0.4 * math.exp(-max(0, t - 2) / 7.0) if t >= 0 else 0.0
        svis.keyframe_insert('default_value', frame=f)
    for o in (hor, lens, disk, pt, shk):
        K.interp(o, 'LINEAR')
    for m_ in (hor_m, lens_m, acc_m, shock_m):
        K.interp(m_.node_tree, 'LINEAR')

    # poussière de lumière qui spirale vers le trou (dans le plan du disque)
    dust_ms = [K.not_a_lamp(K.light_mat(f'Poussiere{i}', c, 30.0)) for i, c in enumerate(((1.0, 0.7, 0.35), LED_CYAN, (1.0, 0.9, 0.8)))]
    Rd = disk.rotation_euler.to_matrix()
    dust = []
    for i in range(110):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=rnd.uniform(0.0012, 0.0026), subdivisions=1, location=tuple(Sw))
        o = active()
        o.data.materials.append(dust_ms[i % 3])
        dust.append((o, rnd.uniform(0.05, 0.26), rnd.uniform(0, 6.28), rnd.gauss(0, 0.006), rnd.uniform(46, 70)))
    for f in range(1, N + 1):
        for o, r0, a0, h, fs in dust:
            on = fs <= f < 121
            o.hide_render = not on
            if on:
                u = (f - fs) / (121 - fs)
                r = r0 * (1 - 0.9 * u ** 1.4)
                a = a0 - 0.9 * (f - fs) * (0.05 / max(r, 0.012)) ** 1.2
                o.location = Sw + Rd @ Vector((r * math.cos(a), r * math.sin(a), h * (1 - u)))
            else:
                o.location = Sw
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('hide_render', frame=f)
    for o, *_ in dust:
        K.interp(o, 'LINEAR')

    neon_m = K.light_mat('NeonBED', (1.0, 0.45, 0.85), 0.0)
    tx = text('Neon3BED', '3 IN A BED', 0.15, neon_m, None, font='Saira-BlackItalic.ttf', bevel=0.004, fill='NONE', bevel_res=3)
    tx.location = (-0.80, 0.012, 1.62)
    tx.rotation_euler = (math.radians(90), 0, 0)
    K.key_socket(neon_m, K.emit_socket(neon_m),
                 [(1, 0.0), (142, 0.0), (143, 3.0), (144, 0.2), (146, 4.0), (147, 0.6), (149, 5.0), (180, 5.0)], mode='CONSTANT')

    # caméras : 1 les trois fléchettes (1-39), 2 orbite autour du trou (40-121), 3 face au retour (122-138), 4 bar (139-180)
    W20 = to_world(root, S)
    C = to_world(root, Vector((0, 0, 0)))
    cam1, t1 = camera((W20.x + 0.17, W20.y - 0.50, W20.z + 0.05), (W20.x, W20.y, W20.z - 0.02), lens=50, fstop=3.5)
    key(cam1, 'location', [(1, (W20.x + 0.17, W20.y - 0.50, W20.z + 0.05)), (39, (W20.x + 0.11, W20.y - 0.42, W20.z + 0.03))], 'BEZIER')
    cam1.data.dof.focus_object = t1
    cam1.data.clip_start = 0.01
    pts = []
    rs_ = random.Random(5)
    for f in range(40, 122, 3):
        u = (f - 40) / 81
        th = math.radians(32 - 60 * u)
        dd = 0.62 - 0.15 * smooth01((u - 0.55) / 0.45)
        jit = 0.002 + 0.010 * P(f)
        pts.append((f, (Sw.x + dd * math.sin(th) + rs_.uniform(-jit, jit), Sw.y - dd * math.cos(th) + rs_.uniform(-jit, jit),
                        Sw.z - 0.04 + 0.08 * u + rs_.uniform(-jit, jit))))
    cam2, t2 = camera(pts[0][1], tuple(Sw), lens=30, fstop=4.0)
    key(cam2, 'location', pts, 'BEZIER')
    cam2.data.dof.focus_object = t2
    cam2.data.clip_start = 0.005
    cam3, t3 = camera((0.04, -0.98, 1.80), (C.x, C.y, C.z + 0.04), lens=30, fstop=5)
    pts3 = [(122, (0.04, -0.98, 1.80))]
    for f in range(125, 139):
        a = 0.012 * math.exp(-(f - 125) / 4)
        pts3.append((f, (0.04 + rs_.uniform(-a, a) + 0.004 * (f - 125), -0.98 + rs_.uniform(-a, a) + 0.004 * (f - 125),
                         1.80 + rs_.uniform(-a, a))))
    key(cam3, 'location', pts3, 'LINEAR')
    cam3.data.dof.focus_object = t3
    cam3.data.clip_start = 0.01
    cam4, t4 = camera((0.50, -1.00, 1.64), (-0.18, 0.0, 1.76), lens=34, fstop=2.8)
    key(cam4, 'location', [(139, (0.50, -1.00, 1.64)), (180, (0.66, -1.24, 1.62))], 'BEZIER', 'EASE_OUT')
    cam4.data.dof.focus_object = root
    cam4.data.clip_start = 0.01
    for f, c in ((1, cam1), (40, cam2), (122, cam3), (139, cam4)):
        sc.timeline_markers.new(f'plan{f}', frame=f).camera = c
    sc.camera = cam1
    K.fade_io(sc, N, fade_in=3, fade_out=9)
    return sc


SCENES = {'cible_reel': scene_cible, 'demo_cible': scene_demo, 'demo_hattrick': scene_hattrick,
          'demo_explosion': scene_explosion, 'demo_trounoir': scene_trou_noir}
