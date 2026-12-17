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
from mathutils import Quaternion, Vector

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
def lounge(board_loc):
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
    lc = area('LumiereCorniche', (0, -0.08, 2.58), (0, 0, 0), 420, WARM, size=5.0, shape='RECTANGLE')
    lc.data.size_y = 0.06
    lc.rotation_euler = (math.radians(12), 0, 0)                # vers le bas, un peu vers le mur : rasant
    # spot de cible (comme dans les bars)
    tgt = empty('ViseeSpot', (board_loc[0], board_loc[1], board_loc[2] + 0.02))
    spot('SpotCible', (0.05, -1.15, 2.75), tgt, 140, (1.0, 0.90, 0.80), angle=34, blend=0.55, radius=0.04)
    K.point('Reflets', (-0.45, -0.55, 2.15), 9, (0.85, 0.92, 1.0), radius=0.08)   # reflets sur les fûts et ailettes
    # néon HIKARI (original) et appliques, flous au fond
    neon = K.light_mat('Neon', K.MAGENTA, 14.0)
    t = text('NeonHIKARI', 'HIKARI', 0.24, neon, None, font='Saira-BlackItalic.ttf', bevel=0.0045, fill='NONE', bevel_res=3)
    t.location = (-0.76, 0.012, 2.06)
    t.rotation_euler = (math.radians(90), 0, 0)
    neon2 = K.light_mat('NeonLigne', K.CYAN, 10.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=0.66, location=(-0.76, 0.012, 1.90), rotation=(0, math.radians(90), 0))
    active().data.materials.append(neon2)
    sconce = K.light_mat('Applique', WARM, 9.0)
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
    pv.inputs['Density'].default_value = 0.035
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


SCENES = {'cible_reel': scene_cible}
