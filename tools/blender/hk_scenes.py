"""Scènes à thème des animations HIKARI DARTS (version 3). Une fonction par animation.

Chaque award dure 5 s (150 images). Le bas de l'image (15 %) reste calme : la borne y écrit le nom du
joueur. Chronologies détaillées dans SCENES (utilisées aussi par tools/sons/generer_sons.py).
"""
import math
import os
import random

import bpy
from mathutils import Vector

from hk_kit import (BLUE, CHROME, CYAN, GOLD, GREEN, MAGENTA, ORANGE, RED, VIOLET, WHITE, YELLOW, Title, area,
                    camera, chrome, city, confetti_coll, coin_coll, empty, fade_io, firework, flash_sphere, glint_bar,
                    gold, hexc, key, light_beam, light_mat, look_rot, make_dart, searchlight, mat, point, rain_from_plane, reset,
                    ring, shake_pts, sky_world, softbox, spark_burst, spot, strength_keys, sunburst, title_studio, trail)

AWARD_FRAMES = 150


def helix_path(start, end, f0, f1, turns=0.6, radius=1.5, phase=0.0, steps=8):
    """Points (image, position) d'une trajectoire en spirale qui se resserre vers « end »."""
    s, e = Vector(start), Vector(end)
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - (1 - t) ** 1.6                      # rapide au départ, ralentit en arrivant
        p = s.lerp(e, u)
        a = phase + turns * math.tau * t
        r = radius * (1 - t) ** 0.8
        p += Vector((math.cos(a) * r, math.sin(a) * r * 0.5, 0))
        pts.append((round(f0 + (f1 - f0) * t), tuple(p)))
    return pts


def fly_object(obj, pts, mode='BEZIER'):
    """Anime la position et oriente l'axe +Y de l'objet dans le sens du mouvement."""
    key(obj, 'location', pts, mode)
    rots = []
    for i, (fr, p) in enumerate(pts):
        nxt = pts[min(i + 1, len(pts) - 1)][1]
        prv = pts[max(i - 1, 0)][1]
        d = Vector(nxt) - Vector(prv)
        if d.length < 1e-4:
            d = Vector((0, 1, 0))
        rots.append((fr, tuple(look_rot(d))))
    key(obj, 'rotation_euler', rots, mode)


# ===================================================================================== TON 80
def scene_ton80(q):
    """TON 80 — « Feu d'artifice doré ». Nuit sur une ville néon ; trois fléchettes d'or montent comme des
    comètes en spirale, se rejoignent et explosent en un énorme bouquet doré (image 46). Les lettres TON 80
    jaillissent de l'explosion (48-70), d'autres bouquets éclatent derrière, pluie d'or, éclats sur le titre.
    Sons : départs 4/10/16, montée, explosion 46, lettres 48-70, bouquets 60/74/88/104/118."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('07051f'), horizon=hexc('4a1458'), bottom=(0, 0, 0), stars=25.0, light_strength=0.05)
    city(y=105, x_span=230, base_z=-20, seed=4)
    for i, (x, col, ph) in enumerate(((-30, CYAN, 0.0), (0, MAGENTA, 0.5), (30, CYAN, 0.25))):
        searchlight(f'Projo{i}', (x, 95, -6), col, 1, 150, sweep=(-35, 35), tilt=(68, 80), length=90, radius=4.0,
                    strength=0.14, phase=ph)
    B = Vector((0, 15, 10.5))                       # point de rencontre des comètes
    TC = Vector((0, 11, 10.0))                      # centre du titre
    cam, tgt = camera((0, -9, -2.5), (0, 8, 1.0), lens=30)
    cam_end = (0, -1.5, 9.3)
    key(cam, 'location', [(1, (0, -9, -2.5)), (30, (0, -8, 1.0))] + shake_pts(46, (0, -6.8, 4.5), 0.18, 8, 3)
        + [(64, (0, -1.8, 9.2))] + shake_pts(68, cam_end, 0.07, 6, 9) + [(150, (0, 0.6, 9.5))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 8, 1.0)), (26, (0, 12, 6.5)), (44, tuple(B)), (64, tuple(TC)), (150, tuple(TC))], 'BEZIER')
    # comètes
    starts = [(-5.5, 3, -9), (5.0, 5, -9), (0.5, 2, -10)]
    launches = [(4, 44), (10, 45), (16, 46)]
    for i, ((f0, f1), st) in enumerate(zip(launches, starts)):
        d = make_dart(f'Comete{i}', YELLOW, metal='gold', glow=3.0)
        pts = helix_path(st, B, f0, f1, turns=0.9, radius=2.2, phase=i * 2.1)
        fly_object(d, pts)
        key(d, 'scale', [(f0 - 1, (0, 0, 0)), (f0, (2.2,) * 3), (f1, (2.2,) * 3), (f1 + 1, (0, 0, 0))], 'CONSTANT')
        trail(d, f0, f1, [YELLOW, ORANGE, ORANGE], rate=70, life=18, size=0.035, seed=10 + i, strength=12,
              offset=(0, -1.5, 0), spread=0.35)
        p = point(f'LumComete{i}', (0, 0, 0), 400, (1.0, 0.7, 0.3), 0.3)
        p.parent = d
        key(p.data, 'energy', [(f0 - 1, 0), (f0, 400), (f1, 900), (f1 + 1, 0)], 'LINEAR')
    # l'explosion
    hit = 46
    firework(tuple(B), hit, [YELLOW, ORANGE, YELLOW], count=1800, speed=13, life=75, gravity=0.25, drag=0.5, size=0.03,
             seed=1, strength=18, light=15000)
    ring('Onde1', YELLOW, tuple(B - Vector((0, 1, 0))), hit, hit + 12, r0=0.5, r1=16, thick=0.06, strength=12)
    ring('Onde2', MAGENTA, tuple(B - Vector((0, 0.5, 0))), hit + 3, hit + 18, r0=0.5, r1=20, thick=0.035, strength=10)
    spark_burst(tuple(B), hit, [WHITE, YELLOW], count=500, speed=18, life=16, gravity=0.4, size=0.02, seed=4, strength=30)
    # le titre jaillit de l'explosion
    title_studio(tuple(TC), dist=7, warm=True, accent=MAGENTA, accent2=ORANGE, strength=16)
    t = Title('TON 80', tuple(TC), max_w=8.6, size=2.0, neon=MAGENTA, neon_strength=10)
    end = t.fly_in(48, stagger=2, dur=13, from_point=(0, 0, -(B.y - TC.y)), spin=(0, 0, 200), overshoot=1.15)
    t.neon_keys([(end - 4, 0.0), (end, 25.0), (end + 8, 10.0), (140, 10.0), (150, 0.0)])
    # le titre se pose : onde autour des lettres, étincelles, secousse
    ring('Pose', YELLOW, tuple(TC - Vector((0, -0.6, 0))), end, end + 14, r0=2.0, r1=11, thick=0.04, strength=10)
    spark_burst(tuple(TC - Vector((0, 0.5, 0))), end, [YELLOW, WHITE, MAGENTA], count=400, speed=10, life=22, gravity=0.5,
                size=0.02, seed=6, strength=25)
    t.drift(end, 150, 1.05)
    glint_bar(tuple(TC), 74, 92, dist=6, strength=80)
    glint_bar(tuple(TC), 112, 128, dist=6, strength=60)
    # bouquets en arrière-plan
    bouquets = [(58, (-10, 28, 16), [MAGENTA, WHITE]), (72, (10, 30, 14), [CYAN, WHITE]), (86, (-2, 34, 20), [YELLOW, ORANGE]),
                (98, (-12, 30, 9), [GREEN, YELLOW]), (110, (12, 28, 18), [MAGENTA, VIOLET]), (122, (2, 32, 16), [CYAN, YELLOW])]
    for n, (fr, loc, cols) in enumerate(bouquets):
        firework(loc, fr, cols, count=1100, speed=12, life=55, gravity=0.25, drag=0.5, size=0.035, seed=20 + n, strength=16,
                 light=6000)
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES = {
    'award_ton80': scene_ton80,
}


# ===================================================================================== outils communs aux scènes
def finale(text, TC, start, metal='gold', neon=MAGENTA, from_point=None, frm=(0, 0, 10), spin=(0, 0, 0), max_w=8.6,
           size=2.0, warm=True, accent=MAGENTA, accent2=CYAN, stagger=2, dur=12, end=AWARD_FRAMES, glints=None,
           ring_col=YELLOW, spark_cols=(YELLOW, WHITE), studio=14, order=None, face=None, side=None, impact=True):
    """Arrivée du titre 3D (lettre par lettre), studio de reflets, contour néon, onde + étincelles quand il se pose,
    éclats qui balaient les lettres. Renvoie (titre, image où la dernière lettre est posée)."""
    TC = Vector(TC)
    title_studio(tuple(TC), dist=7, warm=warm, accent=accent, accent2=accent2, strength=studio)
    if face is None:
        face, side = {'gold': (gold('OrFace', 0.12), gold('OrCote', 0.25)),
                      'chrome': (chrome('ChromeFace', 0.1), chrome('ChromeCote', 0.16)),
                      'black': (mat('NoirFace', (0.02, 0.02, 0.025), metallic=1.0, rough=0.06),
                                gold('OrCote', 0.2)),
                      'red': (mat('RougeFace', hexc('d0101e'), metallic=1.0, rough=0.1, coat=0.8),
                              chrome('ChromeCote', 0.1))}[metal]
    t = Title(text, tuple(TC), max_w=max_w, size=size, face=face, side=side, neon=neon, neon_strength=10)
    land = t.fly_in(start, stagger=stagger, dur=dur, frm=frm, from_point=from_point, spin=spin, overshoot=1.15, order=order)
    t.neon_keys([(land - 4, 0.0), (land, 25.0), (land + 8, 10.0), (end - 10, 10.0), (end, 0.0)])
    t.drift(land, end, 1.05)
    if impact:
        ring('Pose', ring_col, tuple(TC + Vector((0, 0.6, 0))), land, land + 14, r0=2.0, r1=12, thick=0.04, strength=10)
        spark_burst(tuple(TC - Vector((0, 0.5, 0))), land, list(spark_cols), count=400, speed=10, life=22, gravity=0.5,
                    size=0.02, seed=6, strength=25)
    for a, b in (glints or [(land + 6, land + 24), (land + 44, land + 60)]):
        if b < end - 4:
            glint_bar(tuple(TC), a, b, dist=6, strength=80)
    return t, land


def frame_title(TC, dist=10.4, up=0.7):
    """Position de caméra face au titre (titre un peu au-dessus du centre de l'image)."""
    TC = Vector(TC)
    return (TC.x, TC.y - dist, TC.z - up * 0.3), (TC.x, TC.y, TC.z - up)


def magic_dust(parent, f0, f1, cols, seed, rate=40, life=20, strength=18, offset=(0, 0, 0)):
    return trail(parent, f0, f1, cols, rate=rate, life=life, size=0.025, seed=seed, strength=strength, offset=offset,
                 spread=0.25)


def revolve(name, profile, segments=64, smooth=True):
    """Objet de révolution autour de Z à partir d'un profil [(rayon, z), …]."""
    import bmesh
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in profile]
    for a, b in zip(vs, vs[1:]):
        bm.edges.new((a, b))
    bmesh.ops.spin(bm, geom=bm.verts[:] + bm.edges[:], cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=segments,
                   use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def box(name, loc, size, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.view_layer.objects.active
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = o.modifiers.new('biseau', 'BEVEL')
        b.width = bevel
        b.segments = 3
    o.data.materials.append(m)
    return o


def bull_token(name, loc, r=0.55, rot=(90, 0, 0)):
    """Jeton « bull » : disque rouge au centre, anneau vert, bord doré (lumineux)."""
    root = empty(name, loc)
    root.rotation_euler = [math.radians(a) for a in rot]
    parts = [(r, 0.10, gold(name + 'Bord', 0.15), 0.0),
             (r * 0.82, 0.13, mat(name + 'Vert', hexc('0a8a3a'), rough=0.25, emit=GREEN, emit_strength=1.2, coat=1.0), 0.0),
             (r * 0.38, 0.16, mat(name + 'Rouge', hexc('c00010'), rough=0.25, emit=RED, emit_strength=1.8, coat=1.0), 0.0)]
    for rr, depth, m, _ in parts:
        bpy.ops.mesh.primitive_cylinder_add(radius=rr, depth=depth, vertices=64, location=(0, 0, 0))
        c = bpy.context.view_layer.objects.active
        b = c.modifiers.new('b', 'BEVEL')
        b.width = 0.02
        b.segments = 3
        bpy.ops.object.shade_smooth()
        c.data.materials.append(m)
        c.parent = root
    return root


def stage_floor(m=None, size=80, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    f = bpy.context.view_layer.objects.active
    f.name = 'Sol'
    f.data.materials.append(m or mat('Sol', (0.01, 0.01, 0.015), rough=0.15, coat=0.5))
    return f


def velvet(name, color):
    m = mat(name, color, rough=0.7)
    b = m.node_tree.nodes.get('Principled BSDF')
    if 'Sheen Weight' in b.inputs:
        b.inputs['Sheen Weight'].default_value = 1.0
        b.inputs['Sheen Tint'].default_value = (1.0, 0.6, 0.6, 1)
    return m


def curtain(name, x0, width, height, color, z0=0.0, y=2.0, folds=14, depth=0.35):
    """Rideau de velours plissé (plan ondulé)."""
    import bmesh
    bm = bmesh.new()
    nx, nz = folds * 8, 12
    grid = []
    for i in range(nx + 1):
        col = []
        for j in range(nz + 1):
            u, v = i / nx, j / nz
            x = x0 + width * u
            yy = y + math.sin(u * folds * math.tau) * depth * (0.6 + 0.4 * v)
            col.append(bm.verts.new((x, yy, z0 + height * v)))
        grid.append(col)
    for i in range(nx):
        for j in range(nz):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(velvet(name, color))
    return o


def text_obj(name, body, size, m, loc, rot=(90, 0, 0), extrude=0.04, font='Saira-BlackItalic.ttf', align='CENTER'):
    from hk_kit import font_path
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    fp = font_path(font)
    if fp:
        cu.font = bpy.data.fonts.load(fp, check_existing=True)
    cu.align_x, cu.align_y = align, 'CENTER'
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = extrude * 0.3
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    o.data.materials.append(m)
    return o


# ===================================================================================== HAT TRICK
def scene_hat_trick(q):
    """HAT TRICK — « Le chapeau du magicien ». Rideaux rouges qui s'ouvrent (1-22), chapeau haut-de-forme sous
    la poursuite ; il saute trois fois et crache un jeton bull à chaque saut (26, 40, 54) qui file se ranger
    en haut ; tout explose en étoiles (66), le titre sort du chapeau (68-92).
    Sons : rideau 1-22, sauts 26/40/54 (pop + carillon), roulement 56-66, explosion 66, titre 68-92."""
    sc = reset(AWARD_FRAMES, q, world=(0.0, 0.0, 0.0))
    floor_m = mat('Scene', (0.02, 0.012, 0.01), rough=0.18, coat=0.6)
    stage_floor(floor_m)
    # décor : fond de scène sombre avec rideaux plissés, lumières de rampe
    box('FondScene', (0, 9, 6), (40, 0.5, 16), velvet('FondVelours', hexc('3a0612')))
    for x0 in (-22, 6):
        curtain(f'Coulisse{x0}', x0, 16, 14, hexc('8a0a1e'), y=7.5, folds=10, depth=0.3)
    left = curtain('RideauG', -10.5, 10.5, 13, hexc('a50c24'), y=-1.5, folds=9, depth=0.35)
    right = curtain('RideauD', 0.0, 10.5, 13, hexc('a50c24'), y=-1.5, folds=9, depth=0.35)
    key(left, 'location', [(2, (0, 0, 0)), (24, (-9.5, 0, 0))], 'BEZIER')
    key(right, 'location', [(2, (0, 0, 0)), (24, (9.5, 0, 0))], 'BEZIER')
    box('Lambrequin', (0, -1.8, 12.6), (24, 0.6, 1.6), velvet('Lambrequin', hexc('7a0818')))
    box('Frise', (0, -2.15, 11.9), (24, 0.1, 0.12), gold('Frise', 0.2))
    for i in range(14):                                 # ampoules de rampe
        x = -9.75 + i * 1.5
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(x, -3.2, 0.15))
        b = bpy.context.view_layer.objects.active
        b.data.materials.append(light_mat(f'Ampoule{i}', (1.0, 0.8, 0.45), 12.0))
    # chapeau haut-de-forme
    hat = empty('Chapeau', (0, 2.0, 0))
    satin = velvet('Satin', (0.012, 0.012, 0.016))
    body = revolve('Forme', [(0.0, 0.08), (1.55, 0.08), (1.63, 0.15), (1.6, 0.22), (1.2, 0.22), (0.95, 0.26), (0.92, 0.32),
                             (0.95, 1.6), (1.02, 2.1), (1.02, 2.16), (0.0, 2.16)])
    body.data.materials.append(satin)
    body.parent = hat
    bpy.ops.mesh.primitive_cylinder_add(radius=0.955, depth=0.32, vertices=64, location=(0, 0, 0.55))
    band = bpy.context.view_layer.objects.active
    band.data.materials.append(mat('Ruban', hexc('c4102a'), rough=0.35, aniso=0.5))
    band.parent = hat
    pedestal = revolve('Socle', [(0, 0), (1.4, 0), (1.4, 0.15), (1.0, 0.25), (0.8, 0.9), (1.2, 1.0), (1.2, 1.1), (0, 1.1)])
    pedestal.location = (0, 2.0, 0)
    pedestal.data.materials.append(gold('SocleOr', 0.2))
    hat.location = (0, 2.0, 1.1)
    hat.scale = (1.2, 1.2, 1.2)
    # poursuite et lumières
    spot('Poursuite', (0, -6, 14), hat, 9000, (1.0, 0.92, 0.8), angle=22, blend=0.25, radius=0.3)
    light_beam('Faisceau', (0, -6, 14), (0, 8, -12.9), 17, 2.0, (1.0, 0.9, 0.75), 0.1)
    area('ContreBleu', (-6, 6, 3), (-100, 0, -40), 900, CYAN, 3)
    area('Contre', (0, 8, 8), (-120, 0, 0), 1500, (1.0, 0.4, 0.5), 6)
    area('Face', (0, -10, 4), (80, 0, 0), 300, (0.8, 0.85, 1.0), 8)
    # trois sauts, trois jetons bull
    pops = (26, 40, 54)
    slots = [(-3.8, 1.0, 8.5), (0.0, 1.0, 9.1), (3.8, 1.0, 8.5)]
    pts = [(1, (0, 2.0, 1.1))]
    spts = [(1, (1.2, 1.2, 1.2))]
    for n, (pf, slot) in enumerate(zip(pops, slots)):
        pts += [(pf - 3, (0, 2.0, 1.1)), (pf, (0, 2.0, 1.9)), (pf + 6, (0, 2.0, 1.1))]
        spts += [(pf - 4, (1.2, 1.2, 1.2)), (pf - 2, (1.35, 1.35, 1.0)), (pf, (1.05, 1.05, 1.45)), (pf + 6, (1.2, 1.2, 1.2))]
        tok = bull_token(f'Bull{n}', (0, 2.0, 3.0), 0.6)
        key(tok, 'location', [(pf, (0, 2.0, 3.0)), (pf + 6, (slot[0] * 0.6, 1.6, 7.5)), (pf + 14, slot)], 'BEZIER')
        key(tok, 'rotation_euler', [(pf, (math.radians(0), 0, 0)), (pf + 14, (math.radians(90 + 720), 0, 0))], 'BEZIER')
        key(tok, 'scale', [(pf - 1, (0, 0, 0)), (pf, (0.3,) * 3), (pf + 8, (1.15,) * 3), (pf + 14, (1, 1, 1))], 'BEZIER')
        magic_dust(tok, pf, pf + 16, [YELLOW, WHITE, MAGENTA], seed=30 + n, rate=60, strength=20)
        spark_burst((0, 1.8, 3.2), pf, [YELLOW, WHITE], count=150, speed=6, life=16, gravity=0.3, size=0.02, seed=40 + n,
                    strength=25)
        p = point(f'LumBull{n}', slot, 0.0, (1.0, 0.4, 0.3), 0.3)
        key(p.data, 'energy', [(pf + 13, 0), (pf + 14, 600), (pf + 30, 200)], 'LINEAR')
    key(hat, 'location', pts, 'BEZIER')
    key(hat, 'scale', spts, 'BEZIER')
    # explosion d'étoiles et titre qui sort du chapeau
    boom = 66
    firework((0, 1.6, 4.0), boom, [YELLOW, MAGENTA, CYAN], count=900, speed=9, life=45, gravity=0.35, drag=0.5, size=0.035,
             seed=2, strength=18, light=8000)
    ring('Onde', YELLOW, (0, 1.0, 4.5), boom, boom + 14, r0=0.4, r1=12, thick=0.05, strength=12)
    TC = Vector((0, -0.5, 6.4))
    # repère du titre : x = x, y = hauteur, z = vers la caméra ; le haut du chapeau est en (0, -2.8, -2.5)
    t, land = finale('HAT TRICK', TC, 68, metal='gold', neon=CYAN, from_point=(0, -2.8, -2.5), max_w=9.2,
                     accent=MAGENTA, accent2=ORANGE, spin=(0, 0, 0), stagger=2, dur=11, studio=18)
    rain_from_plane('Confettis', confetti_coll(), boom, 140, 500, (0, 0, 14), (18, 6), 90, down=1.0, gravity=0.15,
                    size=0.09, seed=3)
    cam, tgt = camera((0, -16, 5.5), (0, 2, 4.0), lens=32)
    key(cam, 'location', [(1, (0, -16, 5.5)), (30, (0, -13.5, 5.2)), (64, (0, -12.5, 5.6))] + shake_pts(66, (0, -12.2, 5.8), 0.1, 7, 2)
        + [(150, (0, -11.2, 6.0))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 2, 4.0)), (60, (0, 1.5, 6.0)), (150, (0, 1.0, 6.3))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_hat_trick'] = scene_hat_trick


# ===================================================================================== THREE IN THE BLACK
def accretion_disk(name, loc, r0, r1, tilt=76, strength=7.0):
    """Disque d'accrétion : anneau plat lumineux tourbillonnant (noir -> rouge -> orange -> blanc près du centre)."""
    bpy.ops.mesh.primitive_circle_add(vertices=256, radius=r1, fill_type='NOTHING', location=loc)
    d = bpy.context.view_layer.objects.active
    d.name = name
    import bmesh
    bm = bmesh.new()
    n = 256
    outer = [bm.verts.new((r1 * math.cos(i * math.tau / n), r1 * math.sin(i * math.tau / n), 0)) for i in range(n)]
    inner = [bm.verts.new((r0 * math.cos(i * math.tau / n), r0 * math.sin(i * math.tau / n), 0)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((inner[i], outer[i], outer[j], inner[j]))
    bm.to_mesh(d.data)
    bm.free()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    ang = nt.nodes.new('ShaderNodeMath')
    ang.operation = 'ARCTAN2'
    nt.links.new(sep.outputs['Y'], ang.inputs[0])
    nt.links.new(sep.outputs['X'], ang.inputs[1])
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], ln.inputs[0])
    spiral = nt.nodes.new('ShaderNodeMath')               # angle + 1.6 * rayon : bras en spirale
    spiral.operation = 'MULTIPLY_ADD'
    spiral.inputs[1].default_value = 1.6
    nt.links.new(ln.outputs['Value'], spiral.inputs[0])
    nt.links.new(ang.outputs[0], spiral.inputs[2])
    cmb = nt.nodes.new('ShaderNodeCombineXYZ')
    sx = nt.nodes.new('ShaderNodeMath')
    sx.operation = 'SINE'
    cx = nt.nodes.new('ShaderNodeMath')
    cx.operation = 'COSINE'
    nt.links.new(spiral.outputs[0], sx.inputs[0])
    nt.links.new(spiral.outputs[0], cx.inputs[0])
    nt.links.new(sx.outputs[0], cmb.inputs['X'])
    nt.links.new(cx.outputs[0], cmb.inputs['Y'])
    nt.links.new(ln.outputs['Value'], cmb.inputs['Z'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 2.5
    nz.inputs['Detail'].default_value = 8.0
    nz.inputs['Roughness'].default_value = 0.6
    nt.links.new(cmb.outputs[0], nz.inputs['Vector'])
    rad = nt.nodes.new('ShaderNodeMapRange')
    rad.inputs['From Min'].default_value = r1
    rad.inputs['From Max'].default_value = r0
    nt.links.new(ln.outputs['Value'], rad.inputs['Value'])
    pw = nt.nodes.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 2.2
    nt.links.new(rad.outputs['Result'], pw.inputs[0])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], mul.inputs[0])
    nt.links.new(nz.outputs['Fac'], mul.inputs[1])
    edge = nt.nodes.new('ShaderNodeMapRange')               # bord intérieur net
    edge.inputs['From Min'].default_value = r0
    edge.inputs['From Max'].default_value = r0 + 0.15
    nt.links.new(ln.outputs['Value'], edge.inputs['Value'])
    mul2 = nt.nodes.new('ShaderNodeMath')
    mul2.operation = 'MULTIPLY'
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    nt.links.new(edge.outputs['Result'], mul2.inputs[1])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    cr = ramp.color_ramp
    cr.elements[0].color = (0, 0, 0, 1)
    cr.elements[1].position = 0.75
    cr.elements[1].color = (1.0, 0.85, 0.6, 1)
    e1 = cr.elements.new(0.25)
    e1.color = (*hexc('b0101a'), 1)
    e2 = cr.elements.new(0.5)
    e2.color = (*hexc('ff6a1a'), 1)
    nt.links.new(mul2.outputs[0], ramp.inputs['Fac'])
    fv = nt.nodes.new('ShaderNodeValue')
    fv.name = 'Force'
    fv.outputs[0].default_value = strength
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    st = nt.nodes.new('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    nt.links.new(mul2.outputs[0], st.inputs[0])
    nt.links.new(fv.outputs[0], st.inputs[1])
    nt.links.new(st.outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], o.inputs['Surface'])
    from hk_kit import not_a_lamp
    not_a_lamp(m)
    d.data.materials.append(m)
    d.rotation_euler = (math.radians(tilt), 0, math.radians(8))
    return d, m


def scene_three_black(q):
    """THREE IN THE BLACK — « Le trou noir ». Espace étoilé, trou noir entouré d'un disque de feu qui tourne.
    Trois fléchettes rouges tombent en spirale et sont avalées (impacts 34, 44, 54) ; le trou noir se contracte
    puis explose (66) ; le titre noir et or sort du centre (68-96) devant le disque.
    Sons : grondement continu, sifflements 10-54, avalements 34/44/54, contraction 58-66, explosion 66."""
    from hk_kit import value_keys
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('05030d'), horizon=hexc('120410'), bottom=(0, 0, 0), stars=60.0, light_strength=0.02)
    BH = Vector((0, 14, 6.2))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.7, location=tuple(BH))
    hole = bpy.context.view_layer.objects.active
    hole.data.materials.append(mat('Horizon', (0, 0, 0), rough=1.0, spec=0.0))
    bpy.ops.object.shade_smooth()
    disk, dm = accretion_disk('Disque', tuple(BH), 1.9, 8.5, tilt=78, strength=9.0)
    key(disk, 'rotation_euler', [(1, (math.radians(78), 0, 0)), (150, (math.radians(78), 0, math.radians(-150)))], 'LINEAR')
    halo, hm = accretion_disk('Halo', tuple(BH), 1.72, 3.0, tilt=90, strength=6.0)   # anneau de photons (face caméra)
    key(halo, 'rotation_euler', [(1, (math.radians(90), 0, 0)), (150, (math.radians(90), 0, math.radians(-220)))], 'LINEAR')
    p = point('LueurDisque', tuple(BH + Vector((0, -3, 0))), 3000, (1.0, 0.4, 0.15), 3.0)
    # trois fléchettes avalées
    swallows = (34, 44, 54)
    for i, sw in enumerate(swallows):
        a0 = i * 2.2
        start = BH + Vector((math.cos(a0) * 12, -9 + i * 2, math.sin(a0) * 6 + 2))
        d = make_dart(f'Rouge{i}', RED, glow=6.0)
        pts = helix_path(tuple(start), tuple(BH), sw - 26, sw, turns=1.3, radius=4.0, phase=a0, steps=12)
        fly_object(d, pts)
        key(d, 'scale', [(sw - 27, (0, 0, 0)), (sw - 26, (1.6,) * 3), (sw - 4, (1.3,) * 3), (sw, (0.05,) * 3), (sw + 1, (0, 0, 0))],
            'BEZIER')
        trail(d, sw - 26, sw, [RED, ORANGE], rate=60, life=14, size=0.03, seed=50 + i, strength=16, offset=(0, -1.4, 0))
        ring(f'Avale{i}', ORANGE, tuple(BH - Vector((0, 1.9, 0))), sw, sw + 10, r0=1.7, r1=5.0, thick=0.05, strength=10)
        value_keys(dm, 'Force', [(sw - 1, 9.0), (sw + 1, 22.0), (sw + 10, 9.0)])
    # contraction puis explosion
    boom = 66
    key(hole, 'scale', [(56, (1, 1, 1)), (64, (0.7, 0.7, 0.7)), (boom, (1.25, 1.25, 1.25)), (boom + 10, (0.55, 0.55, 0.55))],
        'BEZIER')
    value_keys(dm, 'Force', [(56, 9.0), (64, 16.0), (boom, 40.0), (boom + 18, 5.0), (150, 4.0)])
    value_keys(hm, 'Force', [(56, 6.0), (boom, 30.0), (boom + 18, 4.0)])
    key(p.data, 'energy', [(60, 3000), (boom, 40000), (boom + 16, 2500)], 'LINEAR')
    firework(tuple(BH - Vector((0, 2, 0))), boom, [RED, ORANGE, WHITE], count=1400, speed=14, life=55, gravity=0.0, drag=0.6,
             size=0.03, seed=3, strength=18, light=0)
    ring('Onde', RED, tuple(BH - Vector((0, 2.2, 0))), boom, boom + 16, r0=1.0, r1=22, thick=0.08, strength=14)
    ring('Onde2', WHITE, tuple(BH - Vector((0, 2.0, 0))), boom + 2, boom + 20, r0=1.0, r1=28, thick=0.03, strength=10)
    TC = Vector((0, 9.0, 6.9))
    rel = BH - TC                                        # repère du titre : (x, z, -y)
    t, land = finale('THREE IN\nTHE BLACK', TC, 68, metal='black', neon=RED, from_point=(rel.x, rel.z, -rel.y), max_w=8.8,
                     accent=RED, accent2=ORANGE, warm=True, ring_col=RED, spark_cols=(RED, ORANGE, WHITE), stagger=1, dur=12)
    cam, tgt = camera((-9, -4, 10), tuple(BH), lens=30)
    key(cam, 'location', [(1, (-9, -4, 10)), (40, (-4, -3, 8.0)), (64, (0, -1.6, 6.7))] + shake_pts(66, (0, -1.6, 6.7), 0.2, 9, 4)
        + [(150, (0, -0.6, 6.7))], 'BEZIER')
    key(tgt, 'location', [(1, tuple(BH)), (64, tuple(BH)), (80, (0, 9, 6.3)), (150, (0, 9, 6.3))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_three_black'] = scene_three_black


# ===================================================================================== THREE IN A BED
def scene_three_bed(q):
    """THREE IN A BED — « Le lit ». Chambre néon la nuit (lune à la fenêtre, enseigne « Zzz »). Trois fléchettes
    tombent du plafond et se plantent côte à côte dans la couette (28, 36, 44) : le lit rebondit, plumes qui
    volent. Le titre monte de derrière la tête de lit (58-84), des « Z » s'envolent.
    Sons : tic-tac / ronflement 1-26, sifflements, « pouf » 28/36/44, plumes, ressorts, titre 58-84."""
    sc = reset(AWARD_FRAMES, q)
    stage_floor(mat('Parquet', hexc('2a1406'), rough=0.25, coat=0.6))
    wall = mat('Mur', hexc('140a2e'), rough=0.8)
    box('MurFond', (0, 6, 7), (30, 0.4, 14), wall)
    # fenêtre et lune
    box('Fenetre', (-6, 5.75, 7.5), (4.6, 0.1, 4.6), light_mat('Nuit', hexc('0a1440'), 1.0))
    for x in (-6,):
        box('MontantV', (x, 5.6, 7.5), (0.15, 0.2, 4.8), mat('Bois', hexc('3a2010'), rough=0.4))
        box('MontantH', (x, 5.6, 7.5), (4.8, 0.2, 0.15), mat('Bois2', hexc('3a2010'), rough=0.4))
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=1.0, fill_type='NGON', location=(-6.9, 5.65, 8.5),
                                      rotation=(math.radians(90), 0, 0))
    moon = bpy.context.view_layer.objects.active
    moon.data.materials.append(light_mat('Lune', (1.0, 0.95, 0.8), 6.0))
    area('LumLune', (-6, 4.5, 8), (-80, 0, 0), 800, (0.6, 0.7, 1.0), 4)
    zz = text_obj('Enseigne', 'Zzz', 1.6, light_mat('NeonZ', CYAN, 0.0), (5.5, 5.7, 8.5), extrude=0.05)
    strength_keys(zz.data.materials[0], [(8, 0.0), (9, 14.0), (11, 2.0), (12, 14.0), (150, 14.0)])
    # lit
    wood = mat('BoisLit', hexc('5a2c12'), rough=0.35, coat=0.4)
    bed = empty('Lit', (0, 2.0, 0))
    parts = [box('Cadre', (0, 0, 0.45), (4.2, 6.0, 0.5), wood, 0.08),
             box('Tete', (0, 3.0, 1.6), (4.4, 0.35, 2.8), velvet('Tete', hexc('5a1a6e')), 0.15),
             box('Pied', (0, -3.0, 0.9), (4.4, 0.3, 1.2), wood, 0.08),
             box('Matelas', (0, 0, 1.0), (4.0, 5.8, 0.6), mat('Matelas', (0.9, 0.9, 0.92), rough=0.6), 0.2)]
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=1.0, location=(0, -0.6, 1.36))
    duvet = bpy.context.view_layer.objects.active
    duvet.scale = (4.5, 4.9, 1)
    bpy.ops.object.transform_apply(scale=True)
    tex = bpy.data.textures.new('Plis', 'CLOUDS')
    tex.noise_scale = 1.6
    dm = duvet.modifiers.new('plis', 'DISPLACE')
    dm.texture = tex
    dm.strength = 0.12
    sol = duvet.modifiers.new('ep', 'SOLIDIFY')
    sol.thickness = 0.12
    bpy.ops.object.shade_smooth()
    satin = mat('Couette', hexc('c2186a'), rough=0.3, aniso=0.4, coat=0.2)
    duvet.data.materials.append(satin)
    parts.append(duvet)
    for x in (-1.0, 1.0):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, 2.2, 1.55))
        pil = bpy.context.view_layer.objects.active
        pil.scale = (1.7, 0.9, 0.35)
        sub = pil.modifiers.new('s', 'SUBSURF')
        sub.levels = 3
        sub.render_levels = 3
        cast = pil.modifiers.new('c', 'CAST')
        cast.factor = 0.4
        bpy.ops.object.shade_smooth()
        pil.data.materials.append(mat('Oreiller', (0.95, 0.95, 0.97), rough=0.5))
        parts.append(pil)
    for o in parts:
        o.parent = bed
    point('Lampe', (3.2, 4.0, 2.6), 900, (1.0, 0.65, 0.3), 0.4)
    area('Rose', (5, -2, 6), (60, 0, 50), 1200, MAGENTA, 3)
    area('Face', (0, -10, 6), (70, 0, 0), 400, (0.85, 0.85, 1.0), 8)
    # trois fléchettes dans la couette
    hits = (28, 36, 44)
    xs = (-0.7, 0.0, 0.7)
    for i, (h, x) in enumerate(zip(hits, xs)):
        d = make_dart(f'Lit{i}', GREEN, glow=4.0)
        d.scale = (1.3, 1.3, 1.3)
        target = (x, 1.3, 1.42)
        start = (x + 0.5, -4, 11)
        direction = Vector(target) - Vector(start)
        d.rotation_euler = look_rot(direction)
        key(d, 'location', [(h - 9, start), (h, (target[0] - direction.normalized().x * 0.05, target[1], target[2]))], 'LINEAR')
        key(d, 'scale', [(h - 10, (0, 0, 0)), (h - 9, (1.3,) * 3)], 'CONSTANT')
        feathers = bpy.data.collections.get('Plumes')
        if feathers is None:
            from hk_kit import exclude, source_coll
            feathers = source_coll('Plumes')
            bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -300))
            fo = bpy.context.view_layer.objects.active
            fo.scale = (0.35, 1.0, 1)
            bpy.ops.object.transform_apply(scale=True)
            fo.data.materials.append(mat('Plume', (0.97, 0.97, 1.0), rough=0.6, transmission=0.3))
            for c in fo.users_collection:
                c.objects.unlink(fo)
            feathers.objects.link(fo)
            exclude(feathers)
        rain_from_plane(f'Plumes{i}', feathers, h, h + 2, 40, (target[0], 2.0 + target[1], 1.8), (0.6, 0.6), 80, down=-2.5,
                        gravity=0.04, size=0.12, spin=3.0, seed=60 + i)
        spark_burst((target[0], 2.0 + target[1], 1.6), h, [GREEN, WHITE], count=120, speed=5, life=14, gravity=0.6, size=0.02,
                    seed=70 + i, strength=20)
    bounce = [(1, (0, 2.0, 0))]
    for h in hits:
        bounce += [(h, (0, 2.0, -0.12)), (h + 4, (0, 2.0, 0.1)), (h + 8, (0, 2.0, 0))]
    key(bed, 'location', bounce, 'BEZIER')
    # des Z qui s'envolent
    for i in range(6):
        z = text_obj(f'Z{i}', 'Z', 0.5 + 0.12 * i, light_mat(f'Zm{i}', CYAN if i % 2 else MAGENTA, 0.0), (0.8 + 0.3 * i, 4.2, 3.0))
        f0 = 60 + i * 12
        key(z, 'location', [(f0, (0.6 + 0.25 * i, 4.0, 2.6)), (f0 + 40, (2.0 + 0.5 * i, 4.6, 7.5 + i * 0.4))], 'LINEAR')
        key(z, 'scale', [(f0 - 1, (0, 0, 0)), (f0, (1, 1, 1)), (f0 + 40, (1, 1, 1)), (f0 + 41, (0, 0, 0))], 'CONSTANT')
        strength_keys(z.data.materials[0], [(f0 - 1, 0.0), (f0 + 4, 8.0), (f0 + 30, 8.0), (f0 + 40, 0.0)])
    TC = Vector((0, 1.0, 6.4))
    t, land = finale('THREE IN\nA BED', TC, 58, metal='chrome', neon=GREEN, frm=(0, -5.0, -1.0), max_w=8.0, accent=MAGENTA,
                     accent2=GREEN, warm=False, ring_col=GREEN, spark_cols=(GREEN, WHITE), stagger=2, dur=12)
    cam, tgt = camera((5, -9, 7), (0, 2.6, 1.6), lens=32)
    key(cam, 'location', [(1, (5, -9, 7)), (26, (2.5, -8.5, 5.0)), (50, (1.0, -9.5, 5.0)), (80, (0, -10.5, 5.4)),
                          (150, (0, -9.8, 5.6))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 2.6, 1.6)), (46, (0, 2.8, 1.8)), (80, (0, 1.5, 4.7)), (150, (0, 1.5, 4.8))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_three_bed'] = scene_three_bed


# ===================================================================================== WHITE HORSE
def knight_piece(name, height=5.0):
    """Cavalier d'échecs en marbre blanc : socle tourné + tête de cheval extrudée et biseautée."""
    import bmesh
    root = empty(name)
    marble = bpy.data.materials.new('Marbre')
    marble.use_nodes = True
    nt = marble.node_tree
    b = nt.nodes.get('Principled BSDF')
    b.inputs['Roughness'].default_value = 0.18
    b.inputs['Coat Weight'].default_value = 0.6
    if 'Subsurface Weight' in b.inputs:
        b.inputs['Subsurface Weight'].default_value = 0.15
        b.inputs['Subsurface Radius'].default_value = (0.6, 0.6, 0.7)
    wave = nt.nodes.new('ShaderNodeTexWave')
    wave.inputs['Scale'].default_value = 1.2
    wave.inputs['Distortion'].default_value = 14.0
    wave.inputs['Detail'].default_value = 6.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.55, 0.57, 0.62, 1)
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.97, 1)
    ramp.color_ramp.elements[1].position = 0.12
    nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    s = height / 5.0
    base = revolve(name + 'Socle', [(0, 0), (1.45, 0), (1.45, 0.18), (1.3, 0.3), (1.32, 0.42), (1.05, 0.55), (0.95, 0.75),
                                    (1.12, 0.85), (1.12, 0.98), (0, 0.98)])
    base.data.materials.append(marble)
    base.parent = root
    base.scale = (s, s, s)
    prof = [(0.15, 0), (1.65, 0), (1.72, 0.5), (1.78, 1.1), (1.72, 1.7), (1.55, 2.2), (1.32, 2.6), (1.2, 2.85), (1.18, 3.25),
            (1.02, 3.45), (0.9, 3.05), (0.62, 2.92), (0.2, 2.7), (-0.35, 2.35), (-0.75, 1.98), (-0.92, 1.72), (-0.9, 1.52),
            (-0.72, 1.38), (-0.45, 1.42), (-0.05, 1.62), (0.25, 1.55), (0.42, 1.25), (0.3, 0.75), (0.18, 0.35)]
    bm = bmesh.new()
    vs = [bm.verts.new((x - 0.7, -0.45, z)) for x, z in prof]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y += 0.9
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name + 'Tete')
    bm.to_mesh(me)
    bm.free()
    head = bpy.data.objects.new(name + 'Tete', me)
    bpy.context.scene.collection.objects.link(head)
    bev = head.modifiers.new('biseau', 'BEVEL')
    bev.width = 0.09
    bev.segments = 4
    bev.limit_method = 'ANGLE'
    head.data.materials.append(marble)
    head.parent = root
    head.location = (0, 0, 0.95 * s)
    head.scale = (s, s * 1.1, s)
    mane = [(1.72, 0.5), (1.78, 1.1), (1.72, 1.7), (1.55, 2.2), (1.32, 2.6)]
    for i, (mx, mz) in enumerate(mane):                # crinière le long de l'encolure
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.26, location=((mx - 0.72) * s, 0, (mz + 0.95) * s))
        m_ = bpy.context.view_layer.objects.active
        m_.scale = (0.8, 1.9, 1.2)
        m_.data.materials.append(marble)
        m_.parent = root
        bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(-0.25 * s, -0.47 * s * 1.1, (2.45 + 0.95) * s))
    eye = bpy.context.view_layer.objects.active
    eye.data.materials.append(mat('Oeil', (0.02, 0.02, 0.03), rough=0.05, coat=1.0))
    eye.parent = root
    return root


def chess_floor(size=60, tiles=24):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, 0))
    f = bpy.context.view_layer.objects.active
    f.name = 'Echiquier'
    m = bpy.data.materials.new('Echiquier')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    b.inputs['Roughness'].default_value = 0.12
    b.inputs['Coat Weight'].default_value = 0.8
    ck = nt.nodes.new('ShaderNodeTexChecker')
    ck.inputs['Scale'].default_value = tiles
    ck.inputs['Color1'].default_value = (0.75, 0.77, 0.82, 1)
    ck.inputs['Color2'].default_value = (0.008, 0.01, 0.02, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['UV'], ck.inputs['Vector'])
    nt.links.new(ck.outputs['Color'], b.inputs['Base Color'])
    f.data.materials.append(m)
    return f


def scene_white_horse(q):
    """WHITE HORSE — « Le cavalier blanc ». Nuit d'orage sur un échiquier géant. Trois arcs de lumière cyan
    (les trois triples) frappent le sol autour d'une case (10, 18, 26) ; la case s'ouvre, le cavalier en marbre
    blanc monte dans des faisceaux de lumière (30-58), éclair (44), il se cabre (58-74) ; titre (64-88).
    Sons : vent / tonnerre lointain, impacts 10/18/26, grondement de montée 30-58, éclair 44, hennissement 58."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('0a1430'), horizon=hexc('2a3a66'), bottom=(0, 0, 0), stars=8.0, light_strength=0.08)
    chess_floor()
    sun = bpy.data.lights.new('Eclair', 'SUN')            # éclairs d'orage
    sun.color = (0.75, 0.85, 1.0)
    so = bpy.data.objects.new('Eclair', sun)
    bpy.context.scene.collection.objects.link(so)
    so.rotation_euler = (math.radians(30), math.radians(-20), 0)
    key(sun, 'energy', [(1, 0.4), (40, 0.4), (42, 12.0), (43, 1.0), (45, 15.0), (49, 0.4), (150, 0.4)], 'LINEAR')
    H = Vector((0, 3.0, 0))
    knight = knight_piece('Cavalier', 6.2)
    knight.location = H - Vector((0, 0, 6.0))
    key(knight, 'location', [(30, tuple(H - Vector((0, 0, 6.0)))), (58, tuple(H)), (150, tuple(H))], 'BEZIER')
    key(knight, 'rotation_euler', [(30, (0, 0, math.radians(-70))), (58, (0, 0, math.radians(-18))), (62, (0, math.radians(10), math.radians(-16))),
                                   (68, (0, math.radians(-4), math.radians(-14))), (74, (0, 0, math.radians(-14))),
                                   (150, (0, 0, math.radians(-6)))], 'BEZIER')
    # case qui s'ouvre (anneau lumineux au sol) et faisceaux
    ring('Case', CYAN, (H.x, H.y, 0.02), 28, 44, r0=0.5, r1=3.2, thick=0.08, strength=14, rot=(0, 0, 0))
    for i, a in enumerate((0, 72, 144, 216, 288)):
        ang = math.radians(a)
        root, bm = light_beam(f'Colonne{i}', (H.x + math.cos(ang) * 1.9, H.y + math.sin(ang) * 1.9, 0.0), (0, 0, 1), 16, 0.45,
                              (0.75, 0.9, 1.0), 0.0)
        node = bm.node_tree.nodes['Force']
        for fr, v in ((28, 0.0), (34, 0.6), (58, 0.4), (80, 0.0)):
            node.inputs[1].default_value = v
            node.inputs[1].keyframe_insert('default_value', frame=fr)
    spark_burst((H.x, H.y, 0.3), 30, [CYAN, WHITE], count=500, speed=6, life=40, gravity=-0.05, size=0.02, seed=81, strength=14,
                frames=26)
    # trois triples : arcs de néon qui tombent du ciel et frappent le sol
    for i, (fr, a) in enumerate(((10, 200), (18, 320), (26, 80))):
        ang = math.radians(a)
        c = (H.x + math.cos(ang) * 4.2, H.y + math.sin(ang) * 4.2)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.6, minor_radius=0.07, major_segments=64, minor_segments=8,
                                         location=(c[0], c[1], 14))
        arc = bpy.context.view_layer.objects.active
        am = light_mat(f'Triple{i}', CYAN, 16.0)
        arc.data.materials.append(am)
        strength_keys(am, [(fr, 16.0), (fr + 3, 30.0), (fr + 20, 0.0)])
        arc.scale = (1.0, 0.25, 1.0)
        arc.rotation_euler = (0, 0, ang + math.pi / 2)
        key(arc, 'location', [(fr - 7, (c[0], c[1], 14)), (fr, (c[0], c[1], 0.1))], 'LINEAR')
        key(arc, 'scale', [(fr - 8, (0, 0, 0)), (fr - 7, (1.0, 0.25, 1.0)), (fr + 1, (1.0, 0.25, 1.0)), (fr + 2, (1.2, 0.25, 0.01))],
            'CONSTANT')
        ring(f'Impact{i}', CYAN, (c[0], c[1], 0.03), fr, fr + 14, r0=0.4, r1=5.5, thick=0.06, strength=14, rot=(0, 0, 0))
        spark_burst((c[0], c[1], 0.2), fr, [CYAN, WHITE], count=200, speed=7, life=18, gravity=0.6, size=0.02, seed=90 + i,
                    strength=22)
        root, bm = light_beam(f'Rayon{i}', (c[0], c[1], 0.0), (0, 0, 1), 30, 0.8, CYAN, 0.0)
        node = bm.node_tree.nodes['Force']
        for f_, v in ((fr - 1, 0.0), (fr, 3.0), (fr + 12, 0.0)):
            node.inputs[1].default_value = v
            node.inputs[1].keyframe_insert('default_value', frame=f_)
    area('ContreJour', (0, 12, 9), (-125, 0, 0), 3000, (0.7, 0.85, 1.0), 6)
    area('Cle', (-6, -6, 9), (55, 0, -40), 1200, (1.0, 0.95, 0.9), 5)
    TC = Vector((0, 0.5, 6.5))
    t, land = finale('WHITE\nHORSE', TC, 64, metal='chrome', neon=CYAN, frm=(0, 0, 12), max_w=7.6, accent=CYAN, accent2=WHITE,
                     warm=False, ring_col=CYAN, spark_cols=(CYAN, WHITE), stagger=2, dur=12, order='center')
    rain_from_plane('Neige', confetti_coll('Etoiles', (WHITE, CYAN, (0.8, 0.9, 1.0))), 60, 150, 300, (0, 2, 13), (20, 8), 100,
                    down=0.5, gravity=0.05, size=0.05, seed=9)
    cam, tgt = camera((-7, -6, 1.2), (0, 3, 1.0), lens=28)
    key(cam, 'location', [(1, (-7, -6, 1.2)), (28, (-3, -8, 1.8)), (58, (0, -11, 3.6)), (90, (0, -11.6, 4.6)), (150, (0, -11.0, 4.8))],
        'BEZIER')
    key(tgt, 'location', [(1, (0, 3, 1.0)), (40, (0, 3, 3.0)), (70, (0, 2.0, 4.9)), (150, (0, 2.0, 5.0))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_white_horse'] = scene_white_horse


# ===================================================================================== HIGH TON
def band_paint(name, colors, period=0.9, metallic=0.3):
    """Peinture en bandes horizontales (fusée) selon la hauteur de l'objet."""
    m = mat(name, colors[0], metallic=metallic, rough=0.25, coat=0.8)
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    dv = nt.nodes.new('ShaderNodeMath')
    dv.operation = 'DIVIDE'
    dv.inputs[1].default_value = period
    nt.links.new(sep.outputs['Z'], dv.inputs[0])
    fr = nt.nodes.new('ShaderNodeMath')
    fr.operation = 'FRACT'
    nt.links.new(dv.outputs[0], fr.inputs[0])
    gt = nt.nodes.new('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = 0.5
    nt.links.new(fr.outputs[0], gt.inputs[0])
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.inputs['A'].default_value = (*colors[0], 1)
    mx.inputs['B'].default_value = (*colors[1], 1)
    nt.links.new(gt.outputs[0], mx.inputs['Factor'])
    nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
    return m


def make_rocket(name, scale=1.0):
    import bmesh
    root = empty(name)
    body = revolve(name + 'Corps', [(0, 0.15), (0.5, 0.15), (0.7, 0.4), (0.8, 1.0), (0.8, 3.0), (0.75, 4.0), (0.55, 4.9),
                                     (0.25, 5.6), (0.0, 6.0)])
    body.data.materials.append(band_paint(name + 'Peinture', (hexc('d0101e'), (0.92, 0.92, 0.95)), period=1.5))
    body.parent = root
    nose = revolve(name + 'Nez', [(0.0, 5.3), (0.36, 5.3), (0.25, 5.6), (0.0, 6.02)])
    nose.data.materials.append(chrome(name + 'NezChrome', 0.08))
    nose.parent = root
    fin_m = mat(name + 'Aileron', hexc('d0101e'), metallic=0.4, rough=0.25, coat=0.8)
    for k in range(4):
        bm = bmesh.new()
        pts = [(0.75, 0.2), (1.6, -0.2), (1.6, 0.4), (0.8, 1.9)]
        a = [bm.verts.new((x, -0.06, z)) for x, z in pts]
        f_ = bm.faces.new(a)
        ext = bmesh.ops.extrude_face_region(bm, geom=[f_])
        for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
            v.co.y += 0.12
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(name + f'Ail{k}')
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name + f'Ail{k}', me)
        bpy.context.scene.collection.objects.link(o)
        o.data.materials.append(fin_m)
        bv = o.modifiers.new('b', 'BEVEL')
        bv.width = 0.03
        bv.segments = 2
        o.rotation_euler = (0, 0, k * math.pi / 2)
        o.parent = root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.32, minor_radius=0.06, location=(0, -0.79, 3.7),
                                     rotation=(math.radians(90), 0, 0))
    port = bpy.context.view_layer.objects.active
    port.data.materials.append(chrome(name + 'Hublot', 0.05))
    port.parent = root
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=0.3, fill_type='NGON', location=(0, -0.8, 3.7),
                                      rotation=(math.radians(90), 0, 0))
    glass = bpy.context.view_layer.objects.active
    glass.data.materials.append(mat(name + 'Vitre', CYAN, rough=0.05, emit=CYAN, emit_strength=2.0, coat=1.0))
    glass.parent = root
    nozzle = revolve(name + 'Tuyere', [(0.35, 0.18), (0.5, -0.25), (0.55, -0.3), (0.3, 0.18)])
    nozzle.data.materials.append(mat(name + 'Acier', (0.3, 0.3, 0.33), metallic=1.0, rough=0.35))
    nozzle.parent = root
    root.scale = (scale, scale, scale)
    return root


def flame(name, parent, f_on, f_off=200, length=4.0, radius=0.5):
    """Flamme de réacteur : cône lumineux (cœur blanc, bord orange) qui vacille."""
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=radius, radius2=0.02, depth=length, location=(0, 0, -length / 2 - 0.25),
                                    rotation=(math.pi, 0, 0))
    c = no_shadow_obj(bpy.context.view_layer.objects.active)
    c.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.35
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (1.0, 0.95, 0.8, 1)
    ramp.color_ramp.elements[1].color = (1.0, 0.25, 0.02, 1)
    nt.links.new(lw.outputs['Facing'], ramp.inputs['Fac'])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 6.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    w = nt.nodes.new('ShaderNodeValue')
    w.name = 'Vie'
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(sep.outputs['Z'], mul.inputs[0])
    nt.links.new(nz.outputs['Fac'], mul.inputs[1])
    st = nt.nodes.new('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    nt.links.new(mul.outputs[0], st.inputs[0])
    nt.links.new(w.outputs[0], st.inputs[1])
    e = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(ramp.outputs['Color'], e.inputs['Color'])
    nt.links.new(st.outputs[0], e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(e.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], o.inputs['Surface'])
    from hk_kit import not_a_lamp, value_keys
    not_a_lamp(m)
    c.data.materials.append(m)
    c.parent = parent
    value_keys(m, 'Vie', [(f_on - 1, 0.0), (f_on, 30.0), (f_off, 30.0), (f_off + 1, 0.0)])
    pts = []
    rnd = random.Random(len(name))
    for fr in range(f_on, min(f_off, 150), 2):
        k = rnd.uniform(0.85, 1.2)
        pts.append((fr, (rnd.uniform(0.9, 1.1), rnd.uniform(0.9, 1.1), k)))
    key(c, 'scale', [(f_on - 1, (0.2, 0.2, 0.05))] + pts, 'LINEAR')
    return c


def no_shadow_obj(o):
    o.visible_shadow = False
    return o


def smoke_coll(name='Fumee', tint=(0.75, 0.72, 0.7)):
    from hk_kit import exclude, source_coll
    coll = source_coll(name)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(0, 0, -300))
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.shade_smooth()
    m = mat(name, tint, rough=1.0, spec=0.0)
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Alpha'].default_value = 0.35
    o.data.materials.append(m)
    for c in o.users_collection:
        c.objects.unlink(o)
    coll.objects.link(o)
    return exclude(coll)


def scene_high_ton(q):
    """HIGH TON — « Décollage ». Pas de tir néon au crépuscule, fusée rouge et blanche. Compte à rebours :
    trois flashs (6, 14, 22) et jets de vapeur ; allumage (30), décollage (34-90) dans la fumée, la caméra suit ;
    la fusée explose en feu d'artifice tout en haut (88) ; le titre tombe du ciel (90-112).
    Sons : bips 6/14/22, vapeur, allumage 30, grondement 30-90, explosion 88, titre 90-112."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('0a0a2a'), horizon=hexc('d0502a'), bottom=(0, 0, 0), stars=20.0, light_strength=0.12)
    city(y=110, x_span=240, base_z=-9, seed=8, colors=(MAGENTA, CYAN, YELLOW))
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, 0))
    ground = bpy.context.view_layer.objects.active
    ground.data.materials.append(mat('Piste', (0.02, 0.02, 0.025), metallic=0.3, rough=0.35, coat=0.3))
    pad = revolve('Pas', [(0, 0), (4.0, 0), (4.0, 0.5), (3.6, 0.6), (0, 0.6)])
    pad.data.materials.append(mat('Beton', (0.15, 0.15, 0.17), rough=0.7))
    pad.location = (0, 8, 0)
    for i, r in enumerate((4.3, 6.0, 8.0)):
        ring(f'Balise{i}', MAGENTA if i % 2 else CYAN, (0, 8, 0.05), 1, 150, r0=r, r1=r, thick=0.06, strength=6, rot=(0, 0, 0))
    tower = box('Tour', (-3.2, 9.5, 6.5), (0.9, 0.9, 13), mat('Tour', (0.2, 0.2, 0.22), metallic=0.8, rough=0.4), 0.05)
    for z in range(1, 13, 2):
        box(f'Neon{z}', (-3.2, 9.02, z), (0.95, 0.05, 0.12), light_mat(f'NeonT{z}', MAGENTA if z % 4 == 1 else CYAN, 6.0))
    rocket = make_rocket('Fusee', 1.3)
    base = (0, 8, 0.75)
    lift = [(1, base), (34, base), (50, (0, 8, 3.5)), (66, (0, 8, 12)), (78, (0, 8, 26)), (88, (0, 8, 46))]
    key(rocket, 'location', lift, 'BEZIER')
    key(rocket, 'scale', [(88, (1.3,) * 3), (89, (0, 0, 0))], 'CONSTANT')
    flame('Flamme', rocket, 30, 88, length=4.5, radius=0.55)
    p = point('Reacteur', (0, 0, -1.2), 0.0, (1.0, 0.5, 0.15), 0.5)
    p.parent = rocket
    key(p.data, 'energy', [(29, 0), (31, 30000), (88, 30000), (89, 0)], 'LINEAR')
    for i, fr in enumerate((6, 14, 22)):                     # compte à rebours : flashs du pas de tir
        ring(f'Compte{i}', YELLOW, (0, 8, 0.65), fr, fr + 8, r0=1.0, r1=4.2, thick=0.08, strength=14, rot=(0, 0, 0))
    smoke = smoke_coll()
    em = rain_from_plane('Vapeur', smoke, 10, 34, 60, (0, 8, 0.7), (2.5, 2.5), 50, down=-0.6, gravity=-0.02, size=0.5,
                         spin=0.5, seed=5, size_rand=0.5)
    em2 = rain_from_plane('Nuage', smoke, 30, 90, 260, (0, 8, 0.8), (3.0, 3.0), 90, down=-0.2, gravity=0.0, size=1.1,
                          spin=0.3, seed=6, size_rand=0.6)
    for e in (em, em2):
        ps = e.particle_systems[0].settings
        ps.normal_factor = 0.0
        ps.factor_random = 2.5
        ps.drag_factor = 0.7
    trail(rocket, 34, 88, [ORANGE, YELLOW], rate=80, life=26, size=0.08, seed=17, strength=12, offset=(0, 0, -1.6), spread=0.6)
    boom = 88
    top = Vector((0, 8, 46))
    firework(tuple(top), boom, [MAGENTA, YELLOW, WHITE], count=1500, speed=13, life=60, gravity=0.3, drag=0.55, size=0.05,
             seed=7, strength=18, light=30000)
    for n, (fr, loc, cols) in enumerate(((96, (-12, 20, 40), [CYAN, WHITE]), (104, (12, 22, 44), [YELLOW, ORANGE]),
                                         (116, (0, 26, 50), [MAGENTA, VIOLET]), (128, (-8, 24, 36), [GREEN, YELLOW]))):
        firework(loc, fr, cols, count=900, speed=10, life=50, gravity=0.3, drag=0.5, size=0.05, seed=70 + n, strength=16,
                 light=8000)
    TC = Vector((0, 4, 40.5))
    t, land = finale('HIGH TON', TC, 90, metal='chrome', neon=MAGENTA, frm=(0, 14, 0), spin=(0, 0, 90), max_w=8.6,
                     accent=MAGENTA, accent2=CYAN, warm=False, ring_col=MAGENTA, spark_cols=(MAGENTA, WHITE), stagger=2, dur=10)
    cam, tgt = camera((0, -12, 2.2), (0, 8, 4.0), lens=28)
    key(cam, 'location', [(1, (2.0, -14, 1.6)), (34, (0.5, -12, 2.0))] + shake_pts(36, (0.5, -12, 2.0), 0.08, 30, 7)
        + [(80, (0, -8, 30)), (100, (0, -6.4, 39.8)), (150, (0, -5.6, 40.0))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 8, 4.0)), (34, (0, 8, 4.5)), (50, (0, 8, 7)), (66, (0, 8, 16)), (80, (0, 8, 32)),
                          (92, tuple(TC - Vector((0, 0, 0.7)))), (150, tuple(TC - Vector((0, 0, 0.7))))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_high_ton'] = scene_high_ton


# ===================================================================================== LOW TON
def scene_low_ton(q):
    """LOW TON — « Compteur de vitesse ». Tunnel de vitesse ; gros compteur chromé dont l'aiguille monte de 0 à
    120 (8-44), dépasse (46) et vibre ; graduations qui s'allument au passage ; étincelles au bout de l'aiguille ;
    le compteur recule et le titre arrive (52-74).
    Sons : moteur qui monte 8-44, cliquetis des graduations, coup 46, titre 52-74."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('020818'), horizon=hexc('06182e'), bottom=(0, 0, 0), stars=0.0, light_strength=0.05)
    sunburst('Rayons', (0, 30, 3), 40, (hexc('062a40'), hexc('020a14')), rays=24, spin_deg=60, strength=1.2)
    # lignes de vitesse qui foncent vers la caméra
    from hk_kit import _instances
    coll = _instances('Vitesse', [CYAN, WHITE, MAGENTA], 6.0)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 60, 3))
    em = bpy.context.view_layer.objects.active
    em.scale = (40, 1, 1)
    em.rotation_euler = (math.radians(90), 0, 0)
    em.scale = (30, 18, 1)
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    mod = em.modifiers.new('v', 'PARTICLE_SYSTEM')
    ps = mod.particle_system.settings
    ps.count = 900
    ps.frame_start, ps.frame_end = -40, 150
    ps.lifetime = 40
    ps.emit_from = 'FACE'
    ps.normal_factor = 0.0
    ps.object_align_factor = (0, -3.0, 0)
    ps.effector_weights.gravity = 0.0
    ps.render_type = 'COLLECTION'
    ps.instance_collection = coll
    ps.use_collection_pick_random = True
    ps.particle_size = 0.03
    em.show_instancer_for_render = False
    G0 = Vector((0, 4, 4.2))
    gauge = empty('Compteur', tuple(G0))
    gauge.rotation_euler = (math.radians(90), 0, 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=3.3, minor_radius=0.22, major_segments=128, minor_segments=24)
    bez = bpy.context.view_layer.objects.active
    bez.data.materials.append(chrome('Lunette', 0.06))
    bez.parent = gauge
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(radius=3.2, depth=0.1, vertices=128, location=(0, 0, -0.1))
    face = bpy.context.view_layer.objects.active
    face.data.materials.append(mat('Cadran', (0.01, 0.012, 0.02), rough=0.4, coat=0.25))
    face.parent = gauge
    a0, a1, vmax = 225.0, -45.0, 180.0

    def ang(v):
        return math.radians(a0 + (a1 - a0) * v / vmax)

    sweep = [(1, 0.0), (8, 0.0), (20, 35.0), (32, 80.0), (44, 120.0), (46, 128.0), (50, 116.0), (54, 122.0), (60, 119.0),
             (150, 121.0)]
    for i in range(37):
        v = i * 5
        a = ang(v)
        major = v % 20 == 0
        col = RED if v >= 140 else CYAN
        L = 0.42 if major else 0.22
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(math.cos(a) * (2.85 - L / 2), math.sin(a) * (2.85 - L / 2), 0.0))
        tk = bpy.context.view_layer.objects.active
        tk.scale = (L, 0.05 if major else 0.03, 0.04)
        tk.rotation_euler = (0, 0, a)
        tm = light_mat(f'Grad{i}', col, 0.4)
        tk.data.materials.append(tm)
        tk.parent = gauge
        t_pass = next((fr for (fr, vv), (fr2, vv2) in zip(sweep, sweep[1:]) if vv <= v <= vv2 and vv2 > vv), None)
        if t_pass is not None:
            strength_keys(tm, [(t_pass - 1, 0.4), (t_pass, 14.0), (t_pass + 6, 6.0)])
        if major:
            text_obj(f'N{v}', str(v), 0.34, light_mat(f'Nm{v}', (0.9, 0.95, 1.0), 3.0),
                     (math.cos(a) * 2.05, math.sin(a) * 2.05, 0.02), rot=(0, 0, 0), extrude=0.02).parent = gauge
    arc = text_obj('Unite', 'TON', 0.45, light_mat('Unite', CYAN, 6.0), (0, -1.3, 0.02), rot=(0, 0, 0), extrude=0.02)
    arc.parent = gauge
    needle = empty('Aiguille', (0, 0, 0.12))
    needle.parent = gauge
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.12, radius2=0.01, depth=2.7, location=(1.25, 0, 0),
                                    rotation=(0, math.radians(90), 0))
    nd = bpy.context.view_layer.objects.active
    nd.scale = (1, 0.35, 1)
    nd.data.materials.append(mat('Aiguille', RED, rough=0.3, emit=RED, emit_strength=8.0))
    nd.parent = needle
    key(needle, 'rotation_euler', [(fr, (0, 0, ang(v))) for fr, v in sweep], 'BEZIER')
    rnd = random.Random(3)
    vib = [(fr, (0, 0, ang(121 + rnd.uniform(-1.5, 1.5)))) for fr in range(62, 150, 3)]
    key(needle, 'rotation_euler', vib, 'BEZIER')
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.32, location=(0, 0, 0.15))
    hub = bpy.context.view_layer.objects.active
    hub.scale = (1, 1, 0.5)
    hub.data.materials.append(chrome('Moyeu', 0.05))
    hub.parent = gauge
    tip = empty('Pointe', (2.6, 0, 0))
    tip.parent = needle
    trail(tip, 32, 60, [WHITE, CYAN, YELLOW], rate=70, life=12, size=0.025, seed=19, strength=25, offset=(0, 0, 0), spread=1.0)
    ring('Ton', CYAN, (0, 3.6, 4.2), 46, 60, r0=3.3, r1=9, thick=0.05, strength=12)
    key(gauge, 'location', [(48, tuple(G0)), (70, (0, 7, 1.0))], 'BEZIER')
    key(gauge, 'scale', [(48, (1, 1, 1)), (70, (0.75, 0.75, 0.75))], 'BEZIER')
    area('Cle', (-4, -4, 9), (50, 0, -30), 900, (0.9, 0.95, 1.0), 4)
    TC = Vector((0, 1.5, 6.0))
    t, land = finale('LOW TON', TC, 52, metal='chrome', neon=CYAN, frm=(0, 0, 10), spin=(0, 90, 0), max_w=8.2, accent=CYAN,
                     accent2=MAGENTA, warm=False, ring_col=CYAN, spark_cols=(CYAN, WHITE), stagger=2, dur=12)
    cam, tgt = camera((0, -4.5, 4.2), tuple(G0), lens=35)
    key(cam, 'location', [(1, (1.2, -3.8, 3.6)), (44, (0.3, -4.4, 4.2))] + shake_pts(46, (0.3, -4.4, 4.2), 0.08, 6, 5)
        + [(70, (0, -9.0, 4.5)), (150, (0, -8.4, 4.6))], 'BEZIER')
    key(tgt, 'location', [(1, tuple(G0)), (46, tuple(G0)), (70, (0, 3, 4.1)), (150, (0, 3, 4.1))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_low_ton'] = scene_low_ton


# ===================================================================================== MARKS (cricket)
MARKS = {9: ([3, 3, 3], 'gold', YELLOW, MAGENTA), 8: ([3, 3, 2], 'chrome', MAGENTA, CYAN),
         7: ([3, 3, 1], 'chrome', CYAN, MAGENTA), 6: ([3, 2, 1], 'chrome', GREEN, CYAN), 5: ([3, 2, 0], 'chrome', VIOLET, CYAN)}


def neon_tube(name, a, b, r, m, parent):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, vertices=24, location=tuple((a + b) / 2))
    c = bpy.context.view_layer.objects.active
    c.name = name
    c.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    c.data.materials.append(m)
    c.parent = parent
    return c


def cricket_mark(name, k, loc, size, color, parent):
    """Symbole de cricket : 1 = « / », 2 = « X », 3 = X entouré ; tubes néon."""
    root = empty(name, loc)
    root.parent = parent
    m = light_mat(name, color, 0.0)
    s = size
    if k >= 1:
        neon_tube(name + 'a', (-s, -s, 0), (s, s, 0), 0.07, m, root)
    if k >= 2:
        neon_tube(name + 'b', (-s, s, 0), (s, -s, 0), 0.07, m, root)
    if k >= 3:
        bpy.ops.mesh.primitive_torus_add(major_radius=s * 1.55, minor_radius=0.07, major_segments=96, minor_segments=10)
        t = bpy.context.view_layer.objects.active
        t.data.materials.append(m)
        t.parent = root
    return root, m


def scene_marks(n):
    def scene(q):
        marks, metal, col, col2 = MARKS[n]
        sc = reset(AWARD_FRAMES, q)
        sky_world(top=(0.0, 0.0, 0.0), horizon=tuple(c * 0.05 for c in col), stars=0.0, light_strength=0.03)
        sunburst('Rayons', (0, 25, 4), 32, (tuple(c * 0.35 for c in col), (0.005, 0.005, 0.01)), rays=20, spin_deg=50,
                 strength=1.5)
        P = Vector((0, 3, 4.0))
        panel = empty('Panneau', tuple(P))
        panel.rotation_euler = (math.radians(90), 0, 0)
        frame_ = box('Cadre', (0, 0, -0.15), (8.4, 5.6, 0.2), chrome('CadreChrome', 0.12), 0.12)
        frame_.parent = panel
        glass = box('Ecran', (0, 0, -0.02), (8.0, 5.2, 0.06), mat('Verre', (0.01, 0.012, 0.025), rough=0.4, coat=0.2))
        glass.parent = panel
        nums = (17, 16, 15)
        rows = (1.7, 0.0, -1.7)
        hits = (14, 30, 46)
        for i, (k, y, h, num) in enumerate(zip(marks, rows, hits, nums)):
            d = make_dart(f'D{i}', col, glow=3.0)
            d.parent = panel
            d.rotation_euler = (0, 0, math.radians(-90))
            d.scale = (1.1, 1.1, 1.1)
            key(d, 'location', [(h - 8, (-9, y, 0.3)), (h - 2, (-2.0, y, 0.3))], 'BEZIER')
            key(d, 'scale', [(h - 9, (0, 0, 0)), (h - 8, (1.1,) * 3)], 'CONSTANT')
            lbl = text_obj(f'Num{i}', str(num), 0.9, light_mat(f'NumM{i}', (0.95, 0.95, 1.0), 0.0), (0.4, y, 0.05), rot=(0, 0, 0),
                           extrude=0.04)
            lbl.parent = panel
            strength_keys(lbl.data.materials[0], [(h - 1, 0.0), (h, 12.0), (h + 6, 4.0)])
            if k:
                mk, mm = cricket_mark(f'Marque{i}', k, (2.6, y, 0.1), 0.42, col, panel)
                strength_keys(mm, [(h - 1, 0.0), (h, 30.0), (h + 6, 10.0)])
                key(mk, 'scale', [(h - 1, (0, 0, 0)), (h, (2.6,) * 3), (h + 5, (0.9,) * 3), (h + 9, (1, 1, 1))], 'BEZIER')
                spark_burst((2.6, P.y - 0.3, P.z + y), h, [col, WHITE], count=160, speed=7, life=16, gravity=0.5, size=0.02,
                            seed=100 + i, strength=25)
            else:
                lbl2 = text_obj(f'Rate{i}', '—', 0.9, light_mat(f'RateM{i}', (0.4, 0.4, 0.5), 2.0), (2.6, y, 0.05), rot=(0, 0, 0))
                lbl2.parent = panel
            ring(f'Tampon{i}', col, (2.6, P.y - 0.4, P.z + y), h, h + 10, r0=0.3, r1=2.6, thick=0.04, strength=12)
        key(panel, 'location', [(56, tuple(P)), (74, (0, 7, 1.3))], 'BEZIER')
        key(panel, 'scale', [(56, (1, 1, 1)), (74, (0.62, 0.62, 0.62))], 'BEZIER')
        area('Cle', (-4, -5, 9), (50, 0, -30), 700, (0.9, 0.95, 1.0), 4)
        TC = Vector((0, 1.5, 6.1))
        if n == 9:
            for j, (fr, loc) in enumerate(((60, (-9, 20, 9)), (76, (9, 22, 10)), (96, (0, 24, 12)), (116, (-6, 20, 6)))):
                firework(loc, fr, [YELLOW, MAGENTA, WHITE], count=900, speed=10, life=50, gravity=0.3, drag=0.5, size=0.04,
                         seed=110 + j, strength=16, light=6000)
        t, land = finale(f'{n} MARKS', TC, 56, metal=metal, neon=col, frm=(0, 0, 11), spin=(0, 0, 120), max_w=8.6, accent=col,
                         accent2=col2, warm=(metal == 'gold'), ring_col=col, spark_cols=(col, WHITE), stagger=2, dur=12)
        cam, tgt = camera((0, -7.5, 4.0), tuple(P), lens=32)
        key(cam, 'location', [(1, (-1.5, -7.0, 4.5)), (48, (0.4, -7.5, 4.0)), (74, (0, -9.2, 4.5)), (150, (0, -8.6, 4.6))], 'BEZIER')
        key(tgt, 'location', [(1, tuple(P)), (50, tuple(P)), (74, (0, 3, 4.0)), (150, (0, 3, 4.0))], 'BEZIER')
        fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
        return sc
    scene.__doc__ = (f"{n} MARKS — « Tableau de cricket ». Trois lignes (17, 16, 15) : chaque fléchette arrive (images 14, 30, 46) "
                     f"et tamponne son symbole ; le tableau recule, titre (56-80). Sons : tampons 14/30/46, titre 56-80.")
    return scene


for _n in (9, 8, 7, 6, 5):
    SCENES[f'award_marks{_n}'] = scene_marks(_n)


# ===================================================================================== SHANGHAI
def lantern_coll(name='Lanternes'):
    from hk_kit import exclude, source_coll
    coll = source_coll(name)
    for i, col in enumerate((hexc('ff3a14'), hexc('ff7a10'), hexc('ff2a3a'))):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1.0, location=(0, 0, -300))
        o = bpy.context.view_layer.objects.active
        o.scale = (1.0, 1.0, 1.25)
        bpy.ops.object.transform_apply(scale=True)
        bpy.ops.object.shade_smooth()
        m = mat(f'{name}{i}', col, rough=0.6, emit=col, emit_strength=2.2, transmission=0.0)
        from hk_kit import not_a_lamp
        not_a_lamp(m)
        o.data.materials.append(m)
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    return exclude(coll)


def big_lantern(name, loc, col, letter):
    root = empty(name, loc)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0)
    b = bpy.context.view_layer.objects.active
    b.scale = (1.1, 1.1, 1.3)
    bpy.ops.object.shade_smooth()
    m = mat(name, col, rough=0.55, emit=col, emit_strength=0.0)
    b.data.materials.append(m)
    b.parent = root
    for z in (1.22, -1.22):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.18, vertices=32, location=(0, 0, z))
        c = bpy.context.view_layer.objects.active
        c.data.materials.append(gold(name + 'Cap', 0.25))
        c.parent = root
    for k in range(8):                                   # côtes
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.02, major_segments=48, minor_segments=6,
                                         rotation=(math.radians(90), 0, k * math.pi / 8))
        r = bpy.context.view_layer.objects.active
        r.scale = (1.11, 1.11, 1.31)
        r.data.materials.append(mat(name + 'Cote', (0.25, 0.05, 0.02), rough=0.6))
        r.parent = root
    t = text_obj(name + 'Lettre', letter, 1.0, gold(name + 'Or', 0.2), (0, -1.12, 0), extrude=0.06)
    t.parent = root
    return root, m


def scene_shanghai(q):
    """SHANGHAI — « Lanternes sur le fleuve ». Nuit sur un fleuve, tours futuristes, centaines de lanternes
    rouges qui montent. Trois grandes lanternes S, D, T s'allument l'une après l'autre (14, 28, 42) et
    montent ; elles éclatent en feu d'artifice (54) ; le titre en or arrive (56-80) au-dessus du fleuve.
    Sons : gong 1, carillons 14/28/42, montée, explosion 54, titre 56-80."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('080418'), horizon=hexc('3a0a20'), bottom=(0, 0, 0), stars=15.0, light_strength=0.06)
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
    water = bpy.context.view_layer.objects.active
    wm = mat('Eau', (0.005, 0.008, 0.015), rough=0.04, coat=0.0)
    nt = wm.node_tree
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 0.8
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.25
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], nt.nodes.get('Principled BSDF').inputs['Normal'])
    water.data.materials.append(wm)
    city(y=120, x_span=260, base_z=-8, seed=12, colors=(MAGENTA, YELLOW, CYAN))
    for x, h, col in ((-22, 40, MAGENTA), (12, 50, CYAN), (34, 32, YELLOW)):          # tours phares
        box(f'Tour{x}', (x, 110, h / 2 - 6), (2.6, 2.6, h), mat(f'TourM{x}', (0.03, 0.03, 0.05), metallic=0.8, rough=0.3), 0.1)
        for k, z in enumerate((h * 0.45 - 6, h * 0.8 - 6)):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=2.8 - k * 0.8, location=(x, 110, z))
            sp = bpy.context.view_layer.objects.active
            sp.data.materials.append(mat(f'Sphere{x}{k}', col, rough=0.2, emit=col, emit_strength=3.0))
        bpy.ops.mesh.primitive_cone_add(radius1=0.6, radius2=0.02, depth=10, location=(x, 110, h - 1))
        bpy.ops.object.shade_smooth()
        bpy.context.view_layer.objects.active.data.materials.append(light_mat(f'Antenne{x}', col, 6.0))
    lc = lantern_coll()
    em = rain_from_plane('Envol', lc, -80, 150, 420, (0, 18, 0.4), (36, 26), 260, down=-0.35, gravity=-0.004, size=0.35,
                         spin=0.4, seed=12, size_rand=0.35)
    ps = em.particle_systems[0].settings
    ps.drag_factor = 0.0
    ps.factor_random = 0.15
    glow = point('LueurLanternes', (0, 16, 6), 4000, (1.0, 0.35, 0.1), 6.0)
    glow.visible_glossy = False                              # pas de reflet de la lampe sur le fleuve
    big = []
    for i, (fr, x, letter) in enumerate(((14, -3.6, 'S'), (28, 0.0, 'D'), (42, 3.6, 'T'))):
        lt, lm = big_lantern(f'Grande{i}', (x, 6, 1.6), hexc('ff3010'), letter)
        strength_keys(lm, [(fr - 1, 0.2), (fr, 9.0), (fr + 8, 3.5)])
        key(lt, 'location', [(1, (x, 6, 1.6)), (fr, (x, 6, 1.8)), (54, (x * 1.1, 6.5, 6.5 + 0.4 * i))], 'BEZIER')
        key(lt, 'rotation_euler', [(1, (0, 0, -0.2)), (54, (0, 0, 0.3))], 'LINEAR')
        key(lt, 'scale', [(54, (1, 1, 1)), (55, (0, 0, 0))], 'CONSTANT')
        ring(f'Allume{i}', ORANGE, (x, 4.6, 1.8), fr, fr + 12, r0=0.6, r1=4.0, thick=0.05, strength=12)
        lp = point(f'LumGrande{i}', (0, 0, 0), 0.0, (1.0, 0.4, 0.1), 0.8)
        lp.parent = lt
        key(lp.data, 'energy', [(fr - 1, 0), (fr, 3000), (54, 1500), (55, 0)], 'LINEAR')
        big.append(lt)
    boom = 54
    for i, x in enumerate((-4.0, 0.0, 4.0)):
        firework((x, 6.5, 6.5 + 0.4 * i), boom + i, [RED, YELLOW, ORANGE], count=900, speed=10, life=55, gravity=0.3, drag=0.55,
                 size=0.04, seed=120 + i, strength=18, light=6000)
    for j, (fr, loc, cols) in enumerate(((72, (-16, 40, 22), [YELLOW, RED]), (90, (16, 44, 26), [MAGENTA, WHITE]),
                                         (108, (0, 48, 30), [ORANGE, YELLOW]), (124, (-10, 42, 18), [CYAN, WHITE]))):
        firework(loc, fr, cols, count=900, speed=11, life=55, gravity=0.3, drag=0.5, size=0.05, seed=130 + j, strength=16,
                 light=6000)
    TC = Vector((0, 1.5, 7.4))
    t, land = finale('SHANGHAI', TC, 56, metal='gold', neon=RED, frm=(0, -3, 10), max_w=8.8, accent=RED, accent2=ORANGE,
                     warm=True, ring_col=RED, spark_cols=(RED, YELLOW), stagger=2, dur=12, order='center')
    cam, tgt = camera((0, -9, 2.0), (0, 6, 2.6), lens=30)
    key(cam, 'location', [(1, (-2, -8.5, 1.4)), (46, (0, -8.6, 2.2)), (70, (0, -9.6, 5.2)), (150, (0, -9.0, 5.4))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 6, 2.2)), (46, (0, 6, 3.4)), (70, (0, 4, 6.4)), (150, (0, 4, 6.6))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_shanghai'] = scene_shanghai


# ===================================================================================== JACKPOT
def reel_mesh(name, radius, width, segs=64):
    """Rouleau de machine à sous (axe X) avec UV : v = angle / 2π (symboles de l'image rouleau.png)."""
    import bmesh
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    ring_a, ring_b = [], []
    for i in range(segs + 1):
        th = i / segs * math.tau
        y, z = -radius * math.cos(th), radius * math.sin(th)
        ring_a.append(bm.verts.new((-width / 2, y, z)))
        ring_b.append(bm.verts.new((width / 2, y, z)))
    for i in range(segs):
        f_ = bm.faces.new((ring_a[i], ring_b[i], ring_b[i + 1], ring_a[i + 1]))
        for loop, (u, v) in zip(f_.loops, ((0, i / segs), (1, i / segs), (1, (i + 1) / segs), (0, (i + 1) / segs))):
            loop[uv].uv = (u, v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f_ in bm.faces:                                  # normales vers l'extérieur
        if f_.normal.dot(f_.calc_center_median() - Vector((f_.calc_center_median().x, 0, 0))) < 0:
            f_.normal_flip()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def reel_material():
    from hk_kit import HERE
    m = mat('Rouleau', (1, 1, 1), rough=0.3, coat=0.5)
    nt = m.node_tree
    tex = nt.nodes.new('ShaderNodeTexImage')
    img = bpy.data.images.load(os.path.join(HERE, 'rouleau.png'))
    tex.image = img
    nt.links.new(tex.outputs['Color'], nt.nodes.get('Principled BSDF').inputs['Base Color'])
    return m


def scene_jackpot(q):
    """JACKPOT — « Machine à sous ». Casino flou derrière ; machine rouge et chrome ; le levier se baisse (14-22),
    les rouleaux tournent puis s'arrêtent sur le bull (46, 58, 70) ; JACKPOT : ampoules qui clignotent,
    geyser de pièces (74-130), titre en or (76-98).
    Sons : levier 14-22, rouleaux 20-70, arrêts 46/58/70, sonnerie + pièces 72-130, titre."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('12040a'), horizon=hexc('2a0810'), bottom=(0, 0, 0), stars=0.0, light_strength=0.05)
    sunburst('Rayons', (0, 26, 6), 34, (hexc('3a2004'), hexc('0a0402')), rays=28, spin_deg=40, strength=1.2)
    rnd = random.Random(5)
    for i in range(60):                                   # lumières de casino floues
        x, z = rnd.uniform(-22, 22), rnd.uniform(-2, 16)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rnd.uniform(0.15, 0.4), location=(x, rnd.uniform(16, 24), z))
        bl = bpy.context.view_layer.objects.active
        col = rnd.choice([YELLOW, MAGENTA, CYAN, ORANGE, RED])
        bl.data.materials.append(light_mat(f'Bokeh{i}', col, rnd.uniform(3, 10), additive=False))
    stage_floor(mat('Moquette', hexc('3a0614'), rough=0.9))
    M = Vector((0, 3, 0))
    red = mat('Carrosserie', hexc('b80c1c'), metallic=0.6, rough=0.22, coat=1.0)
    chr_ = chrome('ChromeMachine', 0.08)
    box('CaisseBas', (0, 3, 1.25), (5.2, 2.6, 2.5), red, 0.15)
    box('CaisseHaut', (0, 3, 4.85), (5.2, 2.6, 0.7), red, 0.1)
    for sx in (-1, 1):
        box(f'Montant{sx}', (sx * 2.35, 3, 3.5), (0.5, 2.6, 2.3), red, 0.1)
    box('FondRouleaux', (0, 3.9, 3.5), (4.4, 0.2, 2.2), mat('FondR', (0.01, 0.01, 0.01), rough=0.9))
    box('Socle', (0, 3, 0.25), (5.6, 2.9, 0.5), chr_, 0.08)
    box('Fronton', (0, 3, 5.9), (5.6, 2.8, 1.4), chr_, 0.25)
    for z in (2.45, 4.55):
        box(f'Bord{z}', (0, 1.68, z), (4.4, 0.12, 0.12), chr_, 0.03)
    for x in (-2.1, 2.1):
        box(f'BordV{x}', (x, 1.68, 3.5), (0.12, 0.12, 2.2), chr_, 0.03)
    for x in (-0.7, 0.7):
        box(f'Sep{x}', (x, 2.2, 3.5), (0.06, 1.2, 2.0), chr_, 0.02)
    box('Bac', (0, 1.6, 1.0), (3.6, 0.6, 0.6), chr_, 0.1)
    bulbs = []
    for i in range(18):                                   # ampoules du fronton
        x = -2.55 + i * 0.3
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(x, 1.58, 6.45))
        b = bpy.context.view_layer.objects.active
        bm_ = light_mat(f'Ampoule{i}', YELLOW if i % 2 else (1.0, 0.95, 0.85), 4.0)
        b.data.materials.append(bm_)
        bulbs.append(bm_)
    for i, bm_ in enumerate(bulbs):                       # chenillard puis clignotement JACKPOT
        pts = [(1, 2.0)]
        for fr in range(2, 72, 6):
            on = ((fr // 6) + i) % 3 == 0
            pts.append((fr, 12.0 if on else 1.5))
        for fr in range(72, 150, 4):
            pts.append((fr, 25.0 if ((fr // 4) % 2) else 3.0))
        strength_keys(bm_, pts, 'CONSTANT')
    text_obj('Marquee', 'HIKARI', 0.7, light_mat('Marquee', MAGENTA, 10.0), (0, 1.55, 5.75), extrude=0.04)
    rm = reel_material()
    stops = (46, 58, 70)
    bull_theta = math.tau * (1 - 0.5 / 8)
    for i, (x, st) in enumerate(zip((-1.4, 0.0, 1.4), stops)):
        r = reel_mesh(f'Rouleau{i}', 0.95, 1.25)
        r.location = (x, 2.75, 3.5)
        r.data.materials.append(rm)
        spins = 6 + 2 * i
        final = bull_theta + spins * math.tau
        key(r, 'rotation_euler', [(1, (0.3 + i, 0, 0)), (20, (0.3 + i, 0, 0)), (st - 6, (final - 0.7, 0, 0)), (st, (final + 0.06, 0, 0)),
                                  (st + 3, (final, 0, 0))], 'BEZIER')
        ring(f'Arret{i}', YELLOW, (x, 1.5, 3.5), st, st + 10, r0=0.4, r1=2.0, thick=0.04, strength=12)
    area('LumVitre', (0, 0.2, 4.6), (-60, 0, 0), 120, (1.0, 0.95, 0.85), 2)
    lever = empty('Levier', (2.9, 3, 3.0))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=2.2, location=(0.35, 0, 1.1))
    lv = bpy.context.view_layer.objects.active
    lv.data.materials.append(chr_)
    lv.parent = lever
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.32, location=(0.35, 0, 2.25))
    ball = bpy.context.view_layer.objects.active
    ball.data.materials.append(mat('Boule', RED, rough=0.15, coat=1.0, emit=RED, emit_strength=0.6))
    ball.parent = lever
    bpy.ops.object.shade_smooth()
    key(lever, 'rotation_euler', [(12, (0, 0, 0)), (18, (math.radians(-95), 0, 0)), (24, (math.radians(-95), 0, 0)), (32, (0, 0, 0))],
        'BEZIER')
    jack = 72
    coins = coin_coll()
    em = rain_from_plane('Geyser', coins, jack + 2, 130, 700, (0, 1.4, 1.3), (2.6, 0.3), 70, down=-9.0, gravity=1.0, size=0.16,
                         spin=10.0, seed=14, size_rand=0.2)
    em.particle_systems[0].settings.factor_random = 3.0
    rain_from_plane('Pluie', coins, jack + 10, 140, 400, (0, 2, 14), (16, 6), 60, down=1.0, gravity=0.6, size=0.14, spin=8.0,
                    seed=15, size_rand=0.2)
    spark_burst((0, 1.3, 3.5), jack, [YELLOW, WHITE], count=500, speed=10, life=20, gravity=0.6, size=0.025, seed=16, strength=25)
    spot('Poursuite', (0, -8, 12), empty('CibleMachine', (0, 3, 3.5)), 6000, (1.0, 0.92, 0.8), angle=30, blend=0.4)
    area('Contre', (0, 9, 8), (-120, 0, 0), 2500, MAGENTA, 6)
    TC = Vector((0, 0.5, 8.3))
    t, land = finale('JACKPOT', TC, 76, metal='gold', neon=GREEN, frm=(0, 9, 0), spin=(0, 0, 0), max_w=8.6, accent=MAGENTA,
                     accent2=ORANGE, warm=True, ring_col=YELLOW, spark_cols=(YELLOW, WHITE), stagger=2, dur=10, studio=18)
    cam, tgt = camera((3, -7, 4.2), (0, 2.6, 3.5), lens=30, fstop=4.0)
    key(cam, 'location', [(1, (3.0, -7.5, 4.0)), (20, (1.2, -6.0, 3.8)), (68, (0.4, -5.4, 3.7))] + shake_pts(72, (0.4, -5.4, 3.7), 0.08, 6, 3)
        + [(96, (0, -10.5, 5.6)), (150, (0, -10.0, 5.8))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 2.6, 3.6)), (70, (0, 2.6, 3.5)), (96, (0, 2.0, 5.4)), (150, (0, 2.0, 5.5))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_jackpot'] = scene_jackpot


# ===================================================================================== CHECK OUT
def checker_flag(name, loc, size=(3.0, 2.0), squares=8):
    root = empty(name, loc)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=5.5, location=(0, 0, 2.75))
    pole = bpy.context.view_layer.objects.active
    pole.data.materials.append(chrome('Mat', 0.1))
    pole.parent = root
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=40, y_subdivisions=28, size=1.0, location=(size[0] / 2 + 0.05, 0, 4.4),
                                    rotation=(math.radians(90), 0, 0))
    fl = bpy.context.view_layer.objects.active
    fl.scale = (size[0], size[1], 1)
    bpy.ops.object.transform_apply(scale=True)
    wv = fl.modifiers.new('vent', 'WAVE')
    wv.use_x = True
    wv.use_y = False
    wv.height = 0.25
    wv.width = 1.2
    wv.narrowness = 1.0
    wv.speed = 0.08
    wv.start_position_x = -size[0] / 2
    wv.falloff_radius = 0
    sol = fl.modifiers.new('ep', 'SOLIDIFY')
    sol.thickness = 0.02
    bpy.ops.object.shade_smooth()
    m = mat(name + 'Damier', (1, 1, 1), rough=0.6)
    nt = m.node_tree
    ck = nt.nodes.new('ShaderNodeTexChecker')
    ck.inputs['Scale'].default_value = squares
    ck.inputs['Color1'].default_value = (0.9, 0.9, 0.9, 1)
    ck.inputs['Color2'].default_value = (0.01, 0.01, 0.01, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['UV'], ck.inputs['Vector'])
    nt.links.new(ck.outputs['Color'], nt.nodes.get('Principled BSDF').inputs['Base Color'])
    fl.data.materials.append(m)
    fl.parent = root
    return root


def scene_checkout(q):
    """CHECK OUT — « Ligne d'arrivée ». Stade la nuit, piste, arche d'arrivée néon, drapeaux à damier.
    Une fléchette file au ralenti (8-30), coupe le ruban d'arrivée (30) : les deux moitiés s'envolent,
    canons à confettis (34), feux d'artifice, titre (40-64).
    Sons : foule qui monte, sifflement de la fléchette, ruban qui claque 30, canons 34, titre 40-64."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('050818'), horizon=hexc('1a1040'), bottom=(0, 0, 0), stars=6.0, light_strength=0.06)
    track = mat('Piste', hexc('5a1010'), rough=0.7)
    stage_floor(track, size=200)
    for x in (-4.5, -1.5, 1.5, 4.5):                        # couloirs
        box(f'Ligne{x}', (x, 20, 0.01), (0.1, 80, 0.02), mat(f'Blanc{x}', (0.85, 0.85, 0.85), rough=0.6))
    for i in range(16):                                     # ligne d'arrivée en damier
        for j in range(2):
            c = (0.9, 0.9, 0.9) if (i + j) % 2 else (0.02, 0.02, 0.02)
            box(f'Dam{i}{j}', (-6 + i * 0.75 + 0.375, 4 + j * 0.75, 0.015), (0.75, 0.75, 0.02), mat(f'DamM{i}{j}', c, rough=0.6))
    neon_y = light_mat('ArcheNeon', YELLOW, 10.0)
    for x in (-6.4, 6.4):
        box(f'Pilier{x}', (x, 4.4, 3.5), (0.6, 0.6, 7.0), chrome(f'Pil{x}', 0.15), 0.06)
        box(f'PilNeon{x}', (x, 4.08, 3.5), (0.12, 0.05, 6.6), neon_y)
    box('Poutre', (0, 4.4, 7.2), (13.4, 0.7, 1.0), chrome('Poutre', 0.15), 0.08)
    box('PoutreNeon', (0, 4.02, 7.2), (12.6, 0.05, 0.14), neon_y)
    text_obj('Arrivee', 'FINISH', 0.75, light_mat('Finish', WHITE, 8.0), (0, 4.0, 7.2), extrude=0.03)
    for x, col in ((-12, CYAN), (12, MAGENTA)):              # tribunes et projecteurs
        box(f'Tribune{x}', (x * 1.6, 24, 4), (14, 10, 8), mat(f'Trib{x}', (0.02, 0.02, 0.03), rough=0.8), 0.1)
        light_beam(f'Proj{x}', (x * 1.4, 28, 16), (-x * 0.6, -18, -15), 30, 4, (0.9, 0.95, 1.0), 0.025)
        area(f'Stade{x}', (x * 1.4, 28, 16), (-55, 0, x * 3), 6000, (0.9, 0.95, 1.0), 8)
    ribbon_l = box('RubanG', (-3.2, 4.4, 1.3), (6.3, 0.05, 0.25), mat('Ruban', hexc('e01020'), rough=0.4))
    ribbon_r = box('RubanD', (3.2, 4.4, 1.3), (6.3, 0.05, 0.25), mat('Ruban2', hexc('e01020'), rough=0.4))
    cut = 30
    key(ribbon_l, 'location', [(cut, (0, 0, 0)), (cut + 18, (-2.5, 3, 1.5))], 'BEZIER')
    key(ribbon_l, 'rotation_euler', [(cut, (0, 0, 0)), (cut + 18, (0.6, 0.3, 1.2))], 'BEZIER')
    key(ribbon_r, 'location', [(cut, (0, 0, 0)), (cut + 18, (2.5, 3, 1.2))], 'BEZIER')
    key(ribbon_r, 'rotation_euler', [(cut, (0, 0, 0)), (cut + 18, (-0.5, -0.2, -1.1))], 'BEZIER')
    d = make_dart('Fleche', YELLOW, metal='gold', glow=4.0)
    d.scale = (1.6, 1.6, 1.6)
    fly_object(d, [(8, (0.6, -14, 2.2)), (30, (0, 4.4, 1.3)), (44, (-0.4, 18, 0.8))], 'LINEAR')
    trail(d, 8, 44, [YELLOW, WHITE], rate=70, life=14, size=0.03, seed=21, strength=20, offset=(0, -1.6, 0))
    spark_burst((0, 4.3, 1.3), cut, [YELLOW, WHITE, RED], count=300, speed=8, life=18, gravity=0.6, size=0.02, seed=22, strength=25)
    ring('Coupe', YELLOW, (0, 4.2, 1.3), cut, cut + 12, r0=0.3, r1=5, thick=0.05, strength=12)
    cc = confetti_coll()
    for x, dirx in ((-6.4, 1.0), (6.4, -1.0)):              # canons à confettis
        em = rain_from_plane(f'Canon{x}', cc, 34, 40, 500, (x, 3.6, 1.0), (0.3, 0.3), 110, down=-1.0, gravity=0.25, size=0.08,
                             spin=8, seed=int(23 + x))
        ps = em.particle_systems[0].settings
        ps.object_align_factor = (dirx * 4.0, -2.0, 9.0)
        ps.factor_random = 2.5
    for j, (fr, loc, cols) in enumerate(((38, (-10, 30, 18), [YELLOW, WHITE]), (52, (10, 32, 20), [CYAN, WHITE]),
                                         (70, (0, 36, 24), [MAGENTA, YELLOW]), (96, (-8, 34, 16), [GREEN, WHITE]),
                                         (116, (8, 30, 22), [YELLOW, ORANGE]))):
        firework(loc, fr, cols, count=800, speed=10, life=50, gravity=0.3, drag=0.5, size=0.05, seed=140 + j, strength=16,
                 light=5000)
    checker_flag('DrapeauG', (-7.6, 2.4, 0))
    fr_ = checker_flag('DrapeauD', (7.6, 2.4, 0))
    fr_.scale = (-1, 1, 1)
    TC = Vector((0, 2.2, 5.6))
    t, land = finale('CHECK OUT', TC, 40, metal='chrome', neon=YELLOW, frm=(0, 0, 12), spin=(0, 0, 0), max_w=9.0, accent=YELLOW,
                     accent2=MAGENTA, warm=False, ring_col=YELLOW, spark_cols=(YELLOW, WHITE), stagger=2, dur=11)
    cam, tgt = camera((0.6, -10, 1.0), (0, 4.4, 1.6), lens=28)
    key(cam, 'location', [(1, (1.5, -9, 0.8)), (28, (0.4, -6, 1.2))] + shake_pts(30, (0.4, -6, 1.2), 0.08, 6, 6)
        + [(52, (0, -8.6, 3.6)), (150, (0, -8.0, 3.8))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 4.4, 1.5)), (30, (0, 4.4, 1.4)), (52, (0, 3, 4.6)), (150, (0, 3, 4.7))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_checkout'] = scene_checkout


# ===================================================================================== KILLER
def red_grid_floor():
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
    f_ = bpy.context.view_layer.objects.active
    m = mat('Grille', (0.01, 0.0, 0.0), rough=0.25, coat=0.6)
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    br = nt.nodes.new('ShaderNodeTexBrick')
    br.inputs['Scale'].default_value = 0.5
    br.inputs['Mortar Size'].default_value = 0.025
    br.inputs['Brick Width'].default_value = 1.0
    br.inputs['Row Height'].default_value = 1.0
    br.offset = 0.0
    nt.links.new(tc.outputs['Object'], br.inputs['Vector'])
    st = nt.nodes.new('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    st.inputs[1].default_value = 6.0
    nt.links.new(br.outputs['Fac'], st.inputs[0])
    b.inputs['Emission Color'].default_value = (*RED, 1)
    nt.links.new(st.outputs[0], b.inputs['Emission Strength'])
    f_.data.materials.append(m)
    return f_


def shatter(name, center, size, f_hit, pieces=(12, 8), seed=3, m=None):
    """Vitre qui vole en éclats : grille de triangles irréguliers qui partent en tournoyant."""
    import bmesh
    rnd = random.Random(seed)
    nx, nz = pieces
    w, h = size
    pts = {}
    for i in range(nx + 1):
        for j in range(nz + 1):
            jx = 0 if i in (0, nx) else rnd.uniform(-0.35, 0.35)
            jz = 0 if j in (0, nz) else rnd.uniform(-0.35, 0.35)
            pts[i, j] = Vector((-w / 2 + w * (i + jx) / nx, 0, -h / 2 + h * (j + jz) / nz))
    m = m or mat('Vitre', (0.9, 0.95, 1.0), rough=0.02, transmission=1.0, ior=1.5)
    C = Vector(center)
    out = []
    for i in range(nx):
        for j in range(nz):
            quads = [(pts[i, j], pts[i + 1, j], pts[i + 1, j + 1]), (pts[i, j], pts[i + 1, j + 1], pts[i, j + 1])]
            for k, tri in enumerate(quads):
                c = sum(tri, Vector()) / 3
                bm = bmesh.new()
                vs = [bm.verts.new(tuple(p - c)) for p in tri]
                face = bm.faces.new(vs)
                ext = bmesh.ops.extrude_face_region(bm, geom=[face])
                for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
                    v.co.y += 0.05
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
                me = bpy.data.meshes.new(f'{name}{i}_{j}_{k}')
                bm.to_mesh(me)
                bm.free()
                o = bpy.data.objects.new(me.name, me)
                bpy.context.scene.collection.objects.link(o)
                o.data.materials.append(m)
                home = C + c
                o.location = home
                r = c.length
                outward = Vector((c.x, -1.6 - rnd.uniform(0, 2.5), c.z)).normalized()
                dist = rnd.uniform(5, 12) * (1.2 - min(r / max(w, h), 0.8))
                dest = home + outward * dist + Vector((0, 0, -rnd.uniform(1, 4)))
                delay = int(r * 1.5)
                key(o, 'location', [(f_hit + delay, tuple(home)), (f_hit + delay + 26, tuple(dest))], 'BEZIER', easing='EASE_OUT')
                key(o, 'rotation_euler', [(f_hit + delay, (0, 0, 0)),
                                          (f_hit + delay + 26, (rnd.uniform(-6, 6), rnd.uniform(-6, 6), rnd.uniform(-6, 6)))], 'LINEAR')
                out.append(o)
    return out


def scene_killer(q):
    """KILLER — « Cible verrouillée ». Néant rouge, grille au sol ; derrière une vitre, une cible ; un viseur laser
    tourne, se resserre et verrouille (1-36, bips) ; une fléchette frappe la vitre au centre (44) : elle vole en
    éclats vers la caméra, éclair rouge ; titre rouge métal (50-70).
    Sons : bips de visée qui accélèrent, verrouillage 36, sifflement, verre brisé 44, titre 50-70."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=(0.0, 0.0, 0.0), horizon=hexc('2a0004'), bottom=(0, 0, 0), stars=0.0, light_strength=0.03)
    red_grid_floor()
    P = Vector((0, 4, 3.2))
    bull = bull_token('Cible', (0, 6.5, 3.2), 1.6)
    # viseur : anneaux et réticule néon rouges
    reticle = empty('Viseur', (0, 3.6, 3.2))
    reticle.rotation_euler = (math.radians(90), 0, 0)
    rm = light_mat('Viseur', RED, 14.0)
    for r in (2.6, 1.9):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.035, major_segments=128, minor_segments=8)
        t_ = bpy.context.view_layer.objects.active
        t_.data.materials.append(rm)
        t_.parent = reticle
    for k in range(4):
        a = k * math.pi / 2
        neon_tube(f'Trait{k}', (math.cos(a) * 1.2, math.sin(a) * 1.2, 0), (math.cos(a) * 3.2, math.sin(a) * 3.2, 0), 0.04, rm, reticle)
    key(reticle, 'rotation_euler', [(1, (math.radians(90), 0, math.radians(-160))), (30, (math.radians(90), 0, math.radians(10))),
                                    (36, (math.radians(90), 0, 0))], 'BEZIER')
    key(reticle, 'scale', [(1, (2.4, 2.4, 2.4)), (30, (1.1, 1.1, 1.1)), (34, (0.9, 0.9, 0.9)), (36, (1, 1, 1))], 'BEZIER')
    pts = [(1, 6.0)]
    for fr in (6, 12, 17, 22, 26, 30, 33):
        pts += [(fr, 22.0), (fr + 1, 6.0)]
    pts += [(36, 40.0), (40, 14.0), (44, 14.0), (45, 0.0)]
    strength_keys(rm, pts, 'CONSTANT')
    key(reticle, 'location', [(44, (0, 3.6, 3.2)), (45, (0, 3.6, -50))], 'CONSTANT')
    hit = 44
    shards = shatter('Eclat', (0, 3.0, 3.2), (9, 5.6), hit, pieces=(14, 9), seed=7,
                     m=mat('Verre', (0.95, 0.9, 0.9), rough=0.03, transmission=1.0, ior=1.45))
    d = make_dart('Tueuse', RED, glow=6.0)
    d.scale = (1.5, 1.5, 1.5)
    fly_object(d, [(36, (1.0, -10, 4.2)), (hit, (0, 3.0, 3.2)), (hit + 6, (0, 6.3, 3.2))], 'LINEAR')
    key(d, 'scale', [(35, (0, 0, 0)), (36, (1.5,) * 3)], 'CONSTANT')
    flash_sphere((0, 2.8, 3.2), hit, (1.0, 0.2, 0.15), r=4, strength=3.0, dur=5)
    ring('Choc', RED, (0, 2.7, 3.2), hit, hit + 14, r0=0.4, r1=14, thick=0.06, strength=14)
    spark_burst((0, 2.8, 3.2), hit, [RED, WHITE, ORANGE], count=600, speed=14, life=22, gravity=0.6, size=0.025, seed=31, strength=30)
    p = point('Eclair', (0, 2.0, 3.2), 0.0, (1.0, 0.2, 0.15), 1.0)
    key(p.data, 'energy', [(hit - 1, 0), (hit, 40000), (hit + 10, 3000), (150, 2000)], 'LINEAR')
    key(bull, 'scale', [(hit + 6, (1, 1, 1)), (hit + 8, (1.3, 1.3, 1.3)), (hit + 16, (0.0, 0.0, 0.0))], 'BEZIER')
    embers = spark_burst((0, 8, -1), 46, [RED, ORANGE], count=500, speed=1.5, life=100, gravity=-0.08, size=0.03, seed=32,
                         strength=10, frames=100)
    embers.scale = (30, 4, 1)
    area('Cle', (-5, -6, 9), (55, 0, -30), 600, (1.0, 0.8, 0.8), 4)
    TC = Vector((0, 1.0, 5.4))
    t, land = finale('KILLER', TC, 50, metal='red', neon=RED, frm=(0, 0, 14), spin=(0, 0, 0), max_w=8.6, accent=RED,
                     accent2=ORANGE, warm=True, ring_col=RED, spark_cols=(RED, WHITE), stagger=2, dur=10, studio=18)
    cam, tgt = camera((0, -8, 3.2), (0, 4, 3.2), lens=32)
    key(cam, 'location', [(1, (0.8, -9, 3.0)), (40, (0.2, -7.2, 3.2))] + shake_pts(hit, (0.2, -7.2, 3.2), 0.25, 10, 8)
        + [(64, (0, -8.6, 4.0)), (150, (0, -8.0, 4.1))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 4, 3.2)), (46, (0, 4, 3.2)), (64, (0, 2.5, 4.5)), (150, (0, 2.5, 4.6))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_killer'] = scene_killer


# ===================================================================================== PARFAIT
def diamond(name, r=1.0):
    """Diamant taille brillant simplifié : table, couronne, rondiste, pavillon (faces planes)."""
    import bmesh
    bm = bmesh.new()

    def ringv(n, rad, z, off=0.0):
        return [bm.verts.new((rad * math.cos(off + i * math.tau / n), rad * math.sin(off + i * math.tau / n), z)) for i in range(n)]

    def stitch(a, b):
        na, nb = len(a), len(b)
        i = j = 0
        while i < na or j < nb:
            if (i / na if na else 1) <= (j / nb if nb else 1):
                bm.faces.new((a[i % na], a[(i + 1) % na], b[j % nb]))
                i += 1
            else:
                bm.faces.new((a[i % na], b[(j + 1) % nb], b[j % nb]))
                j += 1

    table = ringv(8, 0.55 * r, 0.36 * r, math.pi / 8)
    upper = ringv(16, 0.86 * r, 0.17 * r)
    gird_t = ringv(32, 1.0 * r, 0.03 * r)
    gird_b = ringv(32, 1.0 * r, -0.03 * r)
    lower = ringv(16, 0.55 * r, -0.45 * r, math.pi / 16)
    culet = bm.verts.new((0, 0, -0.86 * r))
    bm.faces.new(table)
    stitch(table, upper)
    stitch(upper, gird_t)
    for i in range(32):
        bm.faces.new((gird_t[i], gird_b[i], gird_b[(i + 1) % 32], gird_t[(i + 1) % 32]))
    stitch(gird_b, lower)
    for i in range(16):
        bm.faces.new((lower[i], lower[(i + 1) % 16], culet))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    g = nt.nodes.new('ShaderNodeBsdfGlass')
    g.inputs['IOR'].default_value = 2.42
    g.inputs['Roughness'].default_value = 0.0
    if 'Dispersion' in g.inputs:
        g.inputs['Dispersion'].default_value = 0.6
    nt.links.new(g.outputs[0], out.inputs['Surface'])
    o.data.materials.append(m)
    return o


def scene_perfect(q):
    """PARFAIT — « Le diamant ». Studio noir, diamant géant qui tourne au-dessus d'un miroir ; trois rayons blancs
    (les trois fléchettes) le frappent (20, 30, 40) et ressortent en éventails arc-en-ciel ; éclat en étoile (52),
    titre (54-78), paillettes.
    Sons : nappe cristalline, trois « ting » 20/30/40 qui montent, éclat 52, titre 54-78."""
    sc = reset(AWARD_FRAMES, q, caustics=True)
    sc.cycles.samples = int(sc.cycles.samples * 2)
    sky_world(top=(0.0, 0.0, 0.0), horizon=hexc('060816'), bottom=(0, 0, 0), stars=0.0, light_strength=0.02)
    stage_floor(mat('Miroir', (0.02, 0.02, 0.03), metallic=1.0, rough=0.05))
    D = Vector((0, 4, 3.2))
    dia = diamond('Diamant', 1.8)
    dia.location = tuple(D)
    key(dia, 'location', [(1, tuple(D + Vector((0, 0, 4)))), (18, tuple(D))], 'BEZIER')
    key(dia, 'rotation_euler', [(1, (math.radians(-12), 0, 0)), (150, (math.radians(-12), 0, math.radians(240)))], 'LINEAR')
    softbox('BoiteDia', (0, 1, 9), (0, 0, 0), (6, 6), 6.0)
    softbox('BandeDia1', (-6, 1, 4), (90, 0, -70), (1.0, 6), 8.0, CYAN)
    softbox('BandeDia2', (6, 1, 4), (90, 0, 70), (1.0, 6), 8.0, MAGENTA)
    spot('Douche', (0, 4, 12), empty('CibleDia', tuple(D)), 3000, (1, 1, 1), angle=18, blend=0.2, radius=0.05)
    rainbow = [RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, VIOLET]
    for i, (fr, src) in enumerate(((20, (-12, -2, 9)), (30, (12, -1, 8)), (40, (0, -12, 6)))):
        dirv = D - Vector(src)
        root, bm_ = light_beam(f'Rayon{i}', src, tuple(dirv), dirv.length, 0.035, (1, 1, 1), 0.0)
        node = bm_.node_tree.nodes['Force']
        for f_, v in ((fr - 4, 0.0), (fr, 2.5), (fr + 20, 0.6), (fr + 40, 0.0)):
            node.inputs[1].default_value = v
            node.inputs[1].keyframe_insert('default_value', frame=f_)
        out_dir = dirv.normalized()
        for k, col in enumerate(rainbow):                 # éventail arc-en-ciel qui ressort
            a = math.radians(-18 + 6 * k)
            dv = Vector((out_dir.x * math.cos(a) - out_dir.y * math.sin(a), out_dir.x * math.sin(a) + out_dir.y * math.cos(a),
                         out_dir.z + 0.15 * (k - 3) * 0.2))
            rr, mm = light_beam(f'Prisme{i}{k}', tuple(D), tuple(dv), 18, 0.5, col, 0.0)
            nd = mm.node_tree.nodes['Force']
            for f_, v in ((fr, 0.0), (fr + 3, 2.2), (fr + 40, 0.8), (fr + 70, 0.0)):
                nd.inputs[1].default_value = v
                nd.inputs[1].keyframe_insert('default_value', frame=f_)
        spark_burst(tuple(D), fr, [WHITE, CYAN], count=150, speed=6, life=16, gravity=0.0, size=0.015, seed=150 + i, strength=30)
        ring(f'Ting{i}', WHITE, tuple(D - Vector((0, 1.9, 0))), fr, fr + 12, r0=1.5, r1=4.5, thick=0.02, strength=6)
    star = 52
    for k, rot in enumerate((0, 90, 45, 135)):            # éclat en étoile
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=tuple(D - Vector((0, 2.2, -1.2))),
                                         rotation=(math.radians(90), math.radians(rot), 0))
        pl = bpy.context.view_layer.objects.active
        pl.scale = (12 if k < 2 else 6, 0.05, 1)
        sm = light_mat(f'Etoile{k}', (0.9, 0.95, 1.0), 0.0, additive=True)
        pl.data.materials.append(sm)
        strength_keys(sm, [(star - 1, 0.0), (star, 30.0), (star + 10, 0.0)])
    glitter = _glitter_coll()
    rain_from_plane('Paillettes', glitter, 1, 150, 500, (0, 3, 12), (18, 8), 120, down=0.3, gravity=0.03, size=0.04, spin=4, seed=33)
    TC = Vector((0, 0.8, 6.9))
    t, land = finale('PARFAIT', TC, 54, metal='chrome', neon=CYAN, frm=(0, 0, 12), spin=(0, 180, 0), max_w=8.4, accent=CYAN,
                     accent2=MAGENTA, warm=False, ring_col=WHITE, spark_cols=(WHITE, CYAN), stagger=2, dur=12, studio=16)
    cam, tgt = camera((5, -6, 4.5), tuple(D), lens=35, fstop=5.6)
    key(cam, 'location', [(1, (5, -6, 4.5)), (48, (1.5, -7.5, 4.0)), (72, (0, -10.5, 5.2)), (150, (0, -9.8, 5.3))], 'BEZIER')
    key(tgt, 'location', [(1, tuple(D)), (50, tuple(D)), (72, (0, 3, 5.0)), (150, (0, 3, 5.1))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


def _glitter_coll():
    from hk_kit import _instances
    return _instances('Paillette', [WHITE, CYAN, (0.8, 0.85, 1.0)], 30.0, flicker=True)


SCENES['award_perfect'] = scene_perfect


# ===================================================================================== HALF-IT
def scene_half(q):
    """HALF-IT — « Pétard mouillé ». Scène violette, une grosse bombe de dessin animé ; la mèche brûle en
    crépitant (1-56), la bombe gonfle et tremble (56-66)… et fait « pfff » (68) : petit nuage, un drapeau
    « PLOUF » sort ; la bombe se dégonfle ; le titre tombe (84-104) puis ses lettres s'affaissent (116-140).
    Sons : mèche 1-56, tension (roulement) 40-66, « pfff » 68, trombone triste 74, titre qui tombe."""
    import bmesh
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('0a0618'), horizon=hexc('1c0c30'), bottom=(0, 0, 0), stars=0.0, light_strength=0.05)
    stage_floor(mat('Scene', hexc('140a22'), rough=0.3, coat=0.4))
    box('Fond', (0, 9, 6), (40, 0.5, 16), velvet('FondViolet', hexc('2a0e40')))
    B = Vector((0, 3, 1.6))
    bomb = empty('Bombe', tuple(B))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.6)
    body = bpy.context.view_layer.objects.active
    bpy.ops.object.shade_smooth()
    body.data.materials.append(mat('Fonte', (0.02, 0.02, 0.025), metallic=0.6, rough=0.3, coat=0.8))
    body.parent = bomb
    bpy.ops.mesh.primitive_cylinder_add(radius=0.45, depth=0.5, vertices=48, location=(0.55, 0, 1.55), rotation=(0, math.radians(20), 0))
    cap = bpy.context.view_layer.objects.active
    cap.data.materials.append(mat('Bouchon', (0.2, 0.2, 0.22), metallic=1.0, rough=0.35))
    cap.parent = bomb
    curve = bpy.data.curves.new('Meche', 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = 0.06
    sp = curve.splines.new('BEZIER')
    pts = [(0.65, 0, 1.75), (1.1, 0, 2.5), (1.7, 0, 2.7), (2.1, 0, 2.3)]
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    fuse = bpy.data.objects.new('Meche', curve)
    bpy.context.scene.collection.objects.link(fuse)
    fuse.data.materials.append(mat('Corde', hexc('b08850'), rough=0.8))
    fuse.parent = bomb
    curve.bevel_factor_mapping_end = 'SPLINE'
    curve.bevel_factor_end = 1.0
    curve.keyframe_insert('bevel_factor_end', frame=1)
    curve.bevel_factor_end = 0.05
    curve.keyframe_insert('bevel_factor_end', frame=56)
    spark = empty('Etincelle', pts[-1])
    spark.parent = bomb
    key(spark, 'location', [(1, pts[-1]), (20, pts[2]), (40, pts[1]), (56, pts[0])], 'LINEAR')
    trail(spark, 1, 56, [YELLOW, ORANGE, WHITE], rate=80, life=10, size=0.02, seed=41, strength=30, offset=(0, 0, 0), spread=1.2)
    p = point('Feu', (0, 0, 0), 300, (1.0, 0.6, 0.2), 0.1)
    p.parent = spark
    key(p.data, 'energy', [(1, 300), (56, 300), (57, 0)], 'LINEAR')
    swell = [(1, (1, 1, 1)), (56, (1, 1, 1))]
    rnd = random.Random(2)
    for fr in range(57, 67):
        k = 1 + 0.025 * (fr - 56)
        swell.append((fr, (k + rnd.uniform(-0.02, 0.02), k + rnd.uniform(-0.02, 0.02), k)))
    swell += [(70, (1.05, 1.05, 0.95)), (80, (0.85, 0.85, 0.62)), (92, (0.9, 0.9, 0.7))]
    key(bomb, 'scale', swell, 'LINEAR')
    key(bomb, 'location', [(56, tuple(B)), (80, tuple(B - Vector((0, 0, 0.55)))), (92, tuple(B - Vector((0, 0, 0.45))))], 'BEZIER')
    pf = 68
    smoke = smoke_coll('Pfff', (0.55, 0.55, 0.6))
    em = rain_from_plane('Pfff', smoke, pf, pf + 3, 25, (0.6, 3, 3.3), (0.3, 0.3), 50, down=-1.2, gravity=-0.02, size=0.35,
                         spin=0.5, seed=42)
    em.particle_systems[0].settings.factor_random = 0.6
    flag = empty('Drapeau', (0.55, 3, 3.0))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=1.4, location=(0, 0, 0.7))
    stick = bpy.context.view_layer.objects.active
    stick.data.materials.append(mat('Bois', hexc('8a6030'), rough=0.6))
    stick.parent = flag
    box('Toile', (0.55, 0, 1.2), (1.0, 0.02, 0.45), mat('Toile', (0.95, 0.95, 0.95), rough=0.6)).parent = flag
    t_ = text_obj('Plouf', 'PLOUF', 0.24, mat('Encre', RED, rough=0.5), (0.55, -0.02, 1.2), extrude=0.01)
    t_.parent = flag
    key(flag, 'scale', [(pf + 1, (0, 0, 0)), (pf + 6, (1.2, 1.2, 1.2)), (pf + 10, (1, 1, 1))], 'BEZIER')
    key(flag, 'rotation_euler', [(pf + 6, (0, 0.3, 0)), (pf + 14, (0, -0.2, 0)), (pf + 22, (0, 0.1, 0)), (pf + 30, (0, 0, 0))], 'BEZIER')
    spot('Poursuite', (0, -6, 12), empty('CibleBombe', tuple(B)), 7000, (0.9, 0.8, 1.0), angle=26, blend=0.3)
    area('Contre', (0, 8, 7), (-120, 0, 0), 1200, VIOLET, 6)
    TC = Vector((0, 0.5, 5.9))
    t, land = finale('HALF-IT', TC, 84, metal='chrome', neon=VIOLET, frm=(0, 12, 0), spin=(0, 0, 30), max_w=7.8, accent=VIOLET,
                     accent2=CYAN, warm=False, ring_col=VIOLET, spark_cols=(VIOLET, WHITE), stagger=2, dur=10, impact=False,
                     glints=[(108, 122)], studio=24)
    rnd = random.Random(9)
    for i, L in enumerate(t.letters):                      # les lettres s'affaissent, déçues
        f0 = 116 + i * 3
        home = tuple(L.location)
        key(L, 'location', [(f0, home), (f0 + 14, (home[0], home[1] - rnd.uniform(0.3, 0.9), home[2]))], 'BEZIER')
        key(L, 'rotation_euler', [(f0, (0, 0, 0)), (f0 + 14, (rnd.uniform(-0.3, 0.3), 0, rnd.uniform(-0.35, 0.35)))], 'BEZIER')
    cam, tgt = camera((0, -9, 2.4), tuple(B), lens=32)
    key(cam, 'location', [(1, (1.5, -10, 2.6)), (56, (0.4, -6.8, 2.2))] + shake_pts(58, (0.4, -6.8, 2.2), 0.05, 9, 3)
        + [(84, (0, -9.4, 3.8)), (150, (0, -9.0, 3.9))], 'BEZIER')
    key(tgt, 'location', [(1, tuple(B)), (66, tuple(B)), (84, (0, 2, 3.9)), (150, (0, 2, 4.0))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_half'] = scene_half


# ===================================================================================== award générique (texte écrit par la borne)
def scene_award_generic(q):
    """Award générique (sans titre 3D : la borne écrit le nom de l'award vers 26 % de la hauteur).
    Tunnel de lumière à grande vitesse (1-54), éclatement (56), rayons tournants et paillettes ; le haut-centre
    reste libre pour le texte. Sons : souffle du tunnel 1-54, explosion 56, ritournelle."""
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=(0.0, 0.0, 0.0), horizon=hexc('06041a'), bottom=(0, 0, 0), stars=0.0, light_strength=0.02)
    for i in range(24):                                   # anneaux du tunnel
        y = 6 + i * 4
        col = (CYAN, MAGENTA, YELLOW)[i % 3]
        bpy.ops.mesh.primitive_torus_add(major_radius=5.0, minor_radius=0.06, major_segments=96, minor_segments=8,
                                         location=(0, y, 3), rotation=(math.radians(90), 0, 0))
        r = bpy.context.view_layer.objects.active
        m = light_mat(f'Tunnel{i}', col, 10.0)
        r.data.materials.append(m)
        key(r, 'location', [(1, (0, y, 3)), (56, (0, y - 96, 3))], 'LINEAR')
        strength_keys(m, [(54, 10.0), (58, 0.0)])
    boom = 56
    sunburst('Rayons', (0, 18, 3), 30, (hexc('2a0a40'), hexc('040208')), rays=22, spin_deg=60, frames=(boom, 150), strength=0.0)
    rm = bpy.data.materials['Rayons']
    from hk_kit import value_keys
    value_keys(rm, 'Force', [(boom - 1, 0.0), (boom, 6.0), (boom + 20, 2.0), (150, 2.0)])
    firework((0, 10, 3), boom, [CYAN, MAGENTA, YELLOW, WHITE], count=1500, speed=12, life=60, gravity=0.2, drag=0.55, size=0.04,
             seed=160, strength=18, light=12000)
    ring('Onde', WHITE, (0, 8, 3), boom, boom + 16, r0=1, r1=18, thick=0.06, strength=14)
    ring('Onde2', MAGENTA, (0, 8.2, 3), boom + 3, boom + 22, r0=1, r1=22, thick=0.03, strength=10)
    rain_from_plane('Paillettes', _glitter_coll(), boom, 150, 400, (0, 6, 10), (16, 6), 100, down=0.4, gravity=0.04, size=0.04,
                    spin=4, seed=161)
    import bmesh
    bm = bmesh.new()                                      # emblème : étoile dorée à cinq branches, biseautée
    pts = [(math.sin(i * math.pi / 5) * (1.0 if i % 2 == 0 else 0.42), math.cos(i * math.pi / 5) * (1.0 if i % 2 == 0 else 0.42))
           for i in range(10)]
    vs = [bm.verts.new((x, 0, z)) for x, z in pts]
    face = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y += 0.25
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('Etoile')
    bm.to_mesh(me)
    bm.free()
    star = bpy.data.objects.new('Etoile', me)
    bpy.context.scene.collection.objects.link(star)
    bv = star.modifiers.new('b', 'BEVEL')
    bv.width = 0.08
    bv.segments = 3
    star.data.materials.append(gold('EtoileOr', 0.12))
    star.location = (0, 6, 1.2)
    key(star, 'scale', [(boom - 1, (0, 0, 0)), (boom + 8, (2.8, 2.8, 2.8)), (boom + 14, (2.4, 2.4, 2.4))], 'BEZIER')
    key(star, 'rotation_euler', [(boom, (0, 0, math.radians(-30))), (boom + 14, (0, 0, math.radians(8))),
                                 (150, (0, 0, math.radians(-8)))], 'BEZIER')
    title_studio((0, 6, 1.2), dist=6, warm=True, accent=MAGENTA, accent2=ORANGE, strength=14)
    glint_bar((0, 6, 1.2), 90, 108, dist=5, strength=80)
    cam, tgt = camera((0, -4, 3), (0, 10, 3), lens=24)
    key(cam, 'location', [(1, (0, -4, 3))] + shake_pts(boom, (0, -4, 3), 0.15, 8, 2) + [(150, (0, -3.2, 3))], 'BEZIER')
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award'] = scene_award_generic


# ===================================================================================== GAME ON (3 s)
BOARD_ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]


def ring_sector(name, r0, r1, a0, a1, steps=6, gap=0.4):
    import bmesh
    bm = bmesh.new()
    a0, a1 = math.radians(a0 + gap), math.radians(a1 - gap)
    inner, outer = [], []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        outer.append(bm.verts.new((r1 * math.cos(a), r1 * math.sin(a), 0)))
        inner.append(bm.verts.new((r0 * math.cos(a), r0 * math.sin(a), 0)) if r0 > 0 else None)
    c = bm.verts.new((0, 0, 0)) if r0 <= 0 else None
    for i in range(steps):
        if c:
            bm.faces.new((c, outer[i], outer[i + 1]))
        else:
            bm.faces.new((inner[i], outer[i], outer[i + 1], inner[i + 1]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def neon_board(name, loc, radius=3.4):
    """Cible de borne lumineuse (face -Y). Renvoie les matières par anneau, du centre vers l'extérieur."""
    import bmesh
    root = empty(name, loc)
    root.rotation_euler = (math.radians(90), 0, 0)
    k = radius / 2.12
    bands = [('IB', 0.0, 0.11, RED), ('OB', 0.11, 0.24, GREEN), ('SI', 0.24, 0.97, None), ('T', 0.97, 1.07, 'ring'),
             ('SO', 1.07, 1.60, None), ('D', 1.60, 1.70, 'ring')]
    mats = []
    for tag, r0, r1, col in bands:
        groups = {}
        for i, num in enumerate(BOARD_ORDER):
            c = 90 - 18 * i
            if col is None:
                base, glow = ((0.012, 0.012, 0.018), CYAN) if i % 2 == 0 else ((0.01, 0.018, 0.04), CYAN)
            elif col == 'ring':
                base, glow = ((0.06, 0.005, 0.03), MAGENTA) if i % 2 == 0 else ((0.005, 0.04, 0.06), CYAN)
            else:
                base, glow = (tuple(x * 0.25 for x in col), col)
            key_ = (base, glow)
            if r0 <= 0.24:
                groups.setdefault(key_, []).append(ring_sector(f'{tag}{i}', r0 * k, r1 * k, i * 18, (i + 1) * 18, gap=0.0))
            else:
                groups.setdefault(key_, []).append(ring_sector(f'{tag}{i}', r0 * k, r1 * k, c - 9, c + 9))
        band_mats = []
        for (base, glow), meshes in groups.items():
            bm = bmesh.new()
            for me in meshes:
                bm.from_mesh(me)
                bpy.data.meshes.remove(me)
            me = bpy.data.meshes.new(f'{name}{tag}')
            bm.to_mesh(me)
            bm.free()
            o = bpy.data.objects.new(me.name, me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
            sol = o.modifiers.new('ep', 'SOLIDIFY')
            sol.thickness = 0.05
            m = mat(f'{name}{tag}M', base, rough=0.45, emit=glow, emit_strength=0.0, coat=0.3)
            o.data.materials.append(m)
            band_mats.append(m)
        mats.append(band_mats)
    bpy.ops.mesh.primitive_cylinder_add(radius=radius * 1.02, depth=0.12, vertices=128, location=(0, 0, -0.08))
    back = bpy.context.view_layer.objects.active
    back.data.materials.append(mat(name + 'Fond', (0.004, 0.004, 0.006), rough=0.8))
    back.parent = root
    nm = mat(name + 'Num', (0.9, 0.9, 0.95), metallic=0.5, rough=0.3, emit=(1, 1, 1), emit_strength=0.0)
    for i, num in enumerate(BOARD_ORDER):
        a = math.radians(90 - 18 * i)
        t = text_obj(f'{name}N{num}', str(num), 0.28 * k, nm, (math.cos(a) * 1.92 * k, math.sin(a) * 1.92 * k, 0.04), rot=(0, 0, 0),
                     extrude=0.02)
        t.parent = root
    mats.append([nm])
    return root, mats


def scene_game_start(q):
    """GAME ON — « L'arène s'allume » (3 s). Arène noire ; six projecteurs s'allument un par un (4-24, clac),
    la cible s'illumine du centre vers l'extérieur (26-42), lasers qui balaient ; titre (46-64).
    Sons : clacs 4/8/12/16/20/24, montée électrique 26-42, titre 46-64."""
    frames = 90
    sc = reset(frames, q)
    sky_world(top=(0.0, 0.0, 0.0), horizon=hexc('08041a'), bottom=(0, 0, 0), stars=0.0, light_strength=0.02)
    stage_floor(mat('Sol', (0.01, 0.01, 0.015), rough=0.12, coat=0.6))
    box('Mur', (0, 9, 8), (40, 0.5, 18), mat('Mur', (0.01, 0.008, 0.02), rough=0.7))
    board, mats = neon_board('Cible', (0, 8.6, 5.2), 3.4)
    for n, band in enumerate(mats):
        f0 = 26 + n * 3
        for m in band:
            peak, rest = ((5.0, 1.2) if n in (2, 4) else (7.0, 2.2)) if n < 6 else (4.0, 1.0)
            strength_keys(m, [(f0 - 1, 0.0), (f0, peak), (f0 + 4, rest)])
    truss = box('Portique', (0, 3, 12.5), (18, 0.4, 0.4), mat('Portique', (0.2, 0.2, 0.22), metallic=1.0, rough=0.4), 0.04)
    tgt_board = empty('CibleTir', (0, 8.6, 5.2))
    for i in range(6):
        x = -7.5 + i * 3
        f_on = 4 + i * 4
        col = (CYAN, MAGENTA, WHITE, WHITE, MAGENTA, CYAN)[i]
        s_ = spot(f'Proj{i}', (x, 3, 12.2), tgt_board, 0.0, col, angle=16, blend=0.3)
        key(s_.data, 'energy', [(f_on - 1, 0.0), (f_on, 6000.0)], 'CONSTANT')
        d = Vector((0, 8.6, 5.2)) - Vector((x, 3, 12.2))
        root, bm_ = light_beam(f'Faisceau{i}', (x, 3, 12.2), tuple(d), d.length, 1.0, col, 0.0)
        node = bm_.node_tree.nodes['Force']
        for f_, v in ((f_on - 1, 0.0), (f_on, 0.45)):
            node.inputs[1].default_value = v
            node.inputs[1].keyframe_insert('default_value', frame=f_)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=0.6, location=(x, 3, 12.1))
        can = bpy.context.view_layer.objects.active
        can.data.materials.append(mat(f'Lanterne{i}', (0.05, 0.05, 0.06), metallic=0.9, rough=0.3, emit=col, emit_strength=0.0))
        strength_keys(can.data.materials[0], [(f_on - 1, 0.0), (f_on, 3.0)])
    for i, (x, col) in enumerate(((-10, MAGENTA), (10, CYAN), (-10, CYAN), (10, MAGENTA))):   # lasers
        root, lm = light_beam(f'Laser{i}', (x, 6, 0.3 + (i // 2) * 9), (-x * 0.5, -10, 3), 30, 0.03, col, 0.0)
        node = lm.node_tree.nodes['Force']
        for f_, v in ((38, 0.0), (40, 8.0), (frames, 8.0)):
            node.inputs[1].default_value = v
            node.inputs[1].keyframe_insert('default_value', frame=f_)
        d0 = Vector((-x * 0.5, -10, 3)).normalized()
        d1 = Vector((-x * 0.2, -10, -1 if i < 2 else 5)).normalized()
        key(root, 'rotation_euler', [(38, tuple(d0.to_track_quat('-Z', 'Y').to_euler())),
                                     (frames, tuple(d1.to_track_quat('-Z', 'Y').to_euler()))], 'LINEAR')
    TC = Vector((0, 2.5, 6.2))
    t, land = finale('GAME ON!', TC, 46, metal='chrome', neon=MAGENTA, frm=(0, 0, 12), spin=(0, 0, 0), max_w=8.4,
                     accent=MAGENTA, accent2=CYAN, warm=False, ring_col=YELLOW, spark_cols=(CYAN, MAGENTA, WHITE), stagger=1,
                     dur=10, end=frames, glints=[(60, 74)])
    cam, tgt = camera((0, -9, 2.2), (0, 8.6, 5.2), lens=28)
    key(cam, 'location', [(1, (0, -6, 1.6)), (44, (0, -8.5, 3.0)), (frames, (0, -9.6, 3.6))], 'BEZIER')
    key(tgt, 'location', [(1, (0, 8.6, 5.0)), (44, (0, 8.6, 5.2)), (64, (0, 4, 5.4)), (frames, (0, 4, 5.5))], 'BEZIER')
    fade_io(sc, frames, fade_in=2, fade_out=6)
    return sc


SCENES['game_start'] = scene_game_start


# ===================================================================================== WINNER (6 s)
def trophy(name, h=2.3):
    t = revolve(name, [(0.0, 0.0), (0.62, 0.0), (0.62, 0.1), (0.42, 0.16), (0.36, 0.36), (0.14, 0.44), (0.11, 0.86), (0.2, 0.96),
                       (0.5, 1.06), (0.7, 1.36), (0.74, 1.8), (0.68, 1.82), (0.62, 1.42), (0.0, 1.18)])
    g = gold(name + 'Or', 0.12)
    t.data.materials.append(g)
    for side in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.26, minor_radius=0.045, location=(side * 0.76, 0, 1.42),
                                         rotation=(math.radians(90), 0, 0))
        hd = bpy.context.view_layer.objects.active
        hd.scale = (0.8, 1.2, 1.0)
        hd.data.materials.append(g)
        hd.parent = t
        bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(radius=0.75, depth=0.35, vertices=64, location=(0, 0, -0.17))
    base = bpy.context.view_layer.objects.active
    base.data.materials.append(mat(name + 'Socle', (0.02, 0.02, 0.03), metallic=0.5, rough=0.15, coat=1.0))
    base.parent = t
    s = h / 2.0
    t.scale = (s, s, s)
    return t


def scene_winner(q):
    """WINNER — « Le podium » (6 s). Scène sombre, trois projecteurs se croisent sur le podium (1-20), le trophée
    d'or monte sur la première marche en tournant (10-34), titre (24-46), canons à confettis (40), feux
    d'artifice, la caméra tourne lentement autour. La borne écrit le nom du gagnant sous le titre.
    Sons : roulement 1-24, coups de projecteurs 4/10/16, titre 24-46, canons 40, fanfare, foule."""
    frames = 180
    sc = reset(frames, q)
    sky_world(top=hexc('05030f'), horizon=hexc('1a0a30'), bottom=(0, 0, 0), stars=12.0, light_strength=0.04)
    stage_floor(mat('Scene', (0.01, 0.01, 0.015), rough=0.1, coat=0.7))
    goldtrim = gold('Liseré', 0.2)
    black = mat('Podium', (0.015, 0.015, 0.02), metallic=0.3, rough=0.12, coat=1.0)
    for x, h, lbl in ((0, 2.0, '1'), (-2.4, 1.3, '2'), (2.4, 0.9, '3')):
        box(f'Marche{lbl}', (x, 3, h / 2), (2.3, 2.3, h), black, 0.06)
        box(f'Lisere{lbl}', (x, 3, h - 0.03), (2.36, 2.36, 0.06), goldtrim, 0.02)
        text_obj(f'Rang{lbl}', lbl, 0.8, gold(f'Rang{lbl}', 0.18), (x, 1.83, h * 0.5), extrude=0.08)
    tr = trophy('Trophee', 2.3)
    key(tr, 'location', [(10, (0, 3, -2.5)), (34, (0, 3, 2.0))], 'BEZIER')
    key(tr, 'rotation_euler', [(10, (0, 0, 0)), (frames, (0, 0, math.radians(420)))], 'LINEAR')
    tgt_tr = empty('CibleTrophee', (0, 3, 3.1))
    for i, (x, col, fr) in enumerate(((-9, CYAN, 4), (9, MAGENTA, 10), (0, (1.0, 0.92, 0.8), 16))):
        src = (x, -2 if x else 6, 13)
        s_ = spot(f'Poursuite{i}', src, tgt_tr, 0.0, col, angle=14, blend=0.25)
        key(s_.data, 'energy', [(fr - 1, 0.0), (fr, 9000.0)], 'CONSTANT')
        d = Vector((0, 3, 3.1)) - Vector(src)
        root, bm_ = light_beam(f'Faisceau{i}', src, tuple(d), d.length, 0.9, col, 0.0)
        node = bm_.node_tree.nodes['Force']
        for f_, v in ((fr - 1, 0.0), (fr, 0.35)):
            node.inputs[1].default_value = v
            node.inputs[1].keyframe_insert('default_value', frame=f_)
    spark_burst((0, 3, 2.2), 34, [YELLOW, WHITE], count=400, speed=7, life=24, gravity=0.6, size=0.02, seed=170, strength=25)
    ring('Pose', YELLOW, (0, 1.8, 2.3), 34, 48, r0=0.8, r1=7, thick=0.04, strength=10)
    cc = confetti_coll()
    for x, dirx in ((-5.5, 1.0), (5.5, -1.0)):
        em = rain_from_plane(f'Canon{x}', cc, 40, 46, 700, (x, 2.5, 0.5), (0.3, 0.3), 150, down=-1.0, gravity=0.2, size=0.08,
                             spin=8, seed=int(171 + x))
        ps = em.particle_systems[0].settings
        ps.object_align_factor = (dirx * 3.0, -1.5, 11.0)
        ps.factor_random = 2.5
    rain_from_plane('Pluie', cc, 60, 170, 500, (0, 2, 14), (16, 6), 140, down=0.6, gravity=0.12, size=0.08, spin=6, seed=175)
    for j, (fr, loc, cols) in enumerate(((44, (-10, 24, 14), [YELLOW, WHITE]), (58, (10, 26, 16), [MAGENTA, WHITE]),
                                         (74, (0, 30, 20), [CYAN, YELLOW]), (92, (-12, 28, 12), [GREEN, WHITE]),
                                         (110, (12, 26, 18), [YELLOW, ORANGE]), (130, (-4, 30, 16), [MAGENTA, CYAN]),
                                         (150, (6, 28, 14), [YELLOW, WHITE]))):
        firework(loc, fr, cols, count=900, speed=11, life=55, gravity=0.3, drag=0.5, size=0.05, seed=180 + j, strength=16,
                 light=5000)
    TC = Vector((0, 1.5, 6.1))
    t, land = finale('WINNER', TC, 24, metal='gold', neon=MAGENTA, frm=(0, 0, 14), spin=(0, 0, 0), max_w=8.4, accent=MAGENTA,
                     accent2=ORANGE, warm=True, ring_col=YELLOW, spark_cols=(YELLOW, WHITE), stagger=2, dur=12, end=frames,
                     glints=[(56, 74), (110, 128)], studio=16)
    cam, tgt = camera((0, -12, 4.5), (0, 3, 4.4), lens=30)
    pts = []
    for i in range(7):
        fr = 1 + i * (frames - 1) // 6
        a = math.radians(-14 + 28 * i / 6)
        pts.append((fr, (math.sin(a) * 11, 3 - math.cos(a) * 11, 4.6 + 0.2 * math.sin(i))))
    key(cam, 'location', pts, 'BEZIER')
    tgt.location = (0, 3, 4.15)
    fade_io(sc, frames, fade_in=3, fade_out=12)
    return sc


SCENES['winner'] = scene_winner


# ===================================================================================== changement de joueur (1,3 s, superposé)
def scene_next_player(q):
    """Changement de joueur (39 images, superposé à l'écran de jeu : fond noir). Deux fléchettes se croisent
    (cyan en haut 2-20, magenta en bas 5-23) et leurs traînées tracent les lignes qui encadrent le nom du joueur
    (écrit par la borne à 39 % de la hauteur) ; croisement 12. Sons : deux passages + carillon 12."""
    frames = 39
    sc = reset(frames, q)
    cam, tgt = camera((0, -12, 0), (0, 0, 0), lens=50)
    name_z = 0.44
    for nm, col, z, x0, x1, f0, f1 in (('Haut', CYAN, name_z + 0.62, -7.5, 7.5, 2, 20),
                                        ('Bas', MAGENTA, name_z - 0.62, 7.5, -7.5, 5, 23)):
        d = make_dart(nm, col, glow=5.0)
        sgn = 1 if x1 > x0 else -1
        d.rotation_euler = (0, 0, math.radians(-90 * sgn))
        key(d, 'location', [(f0, (x0, -2.0, z)), (f1, (x1, -2.0, z))], 'BEZIER')
        key(d, 'rotation_euler', [(f0, (0, 0, math.radians(-90 * sgn))), (f1, (0, math.radians(900 * sgn), math.radians(-90 * sgn)))],
            'LINEAR')
        trail(d, f0, f1, [col, WHITE], rate=120, life=10, size=0.02, seed=hash(nm) % 100, strength=30, offset=(0, -1.4, 0),
              spread=0.15)
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -1.95, z), rotation=(math.radians(90), 0, 0))
        line = bpy.context.view_layer.objects.active
        lm = light_mat(nm + 'Ligne', col, 0.0, additive=True)
        line.data.materials.append(lm)
        pts = []
        for fr in range(f0 - 1, f1 + 2):
            t = min(max((fr - f0) / (f1 - f0), 0), 1)
            e = 3 * t * t - 2 * t * t * t
            x = x0 + (x1 - x0) * e
            tail, head = -sgn * 3.9, max(min(x - sgn * 0.9, 3.9), -3.9)
            lo, hi = sorted((tail, head))
            if hi - lo < 0.01:
                hi = lo + 0.01
            pts.append((fr, ((lo + hi) / 2, -1.95, z), (hi - lo, 0.02, 1)))
        key(line, 'location', [(p[0], p[1]) for p in pts], 'LINEAR')
        key(line, 'scale', [(p[0], p[2]) for p in pts], 'LINEAR')
        strength_keys(lm, [(f0 - 1, 0.0), (f0, 14.0), (f1 + 6, 9.0), (34, 9.0), (39, 0.0)])
    ring('Croise', WHITE, (0, -1.9, name_z), 12, 24, r0=0.1, r1=1.6, thick=0.02, strength=8)
    spark_burst((0, -2.1, name_z), 12, [CYAN, MAGENTA, WHITE], count=120, speed=3, life=14, gravity=0.2, size=0.012, seed=190,
                strength=25)
    fade_io(sc, frames, fade_in=1, fade_out=5)
    return sc


SCENES['next_player'] = scene_next_player


# ===================================================================================== TON 80 — version « grand spectacle »
def star_glint(name, loc, frame, size=0.9, color=(1.0, 0.92, 0.75), dur=8, strength=40.0):
    """Éclat en étoile à quatre branches qui apparaît et s'éteint (scintillement sur l'or)."""
    root = empty(name, loc)
    m = light_mat(name, color, 0.0, additive=True)
    for k, (sx, rot) in enumerate(((1.0, 0), (1.0, 90), (0.45, 45), (0.45, 135))):
        bpy.ops.mesh.primitive_plane_add(size=1.0, rotation=(math.radians(90), math.radians(rot), 0))
        p = bpy.context.view_layer.objects.active
        p.scale = (size * sx, size * 0.025, 1)
        p.data.materials.append(m)
        p.parent = root
        p.visible_shadow = False
    key(root, 'scale', [(frame - 1, (0, 0, 0)), (frame + dur * 0.35, (1, 1, 1)), (frame + dur, (0, 0, 0))], 'BEZIER')
    key(root, 'rotation_euler', [(frame - 1, (0, math.radians(-20), 0)), (frame + dur, (0, math.radians(25), 0))], 'LINEAR')
    strength_keys(m, [(frame - 1, 0.0), (frame + dur * 0.35, strength), (frame + dur, 0.0)])
    return root


def aurora(name, loc, width, height, colors, f_end=150, strength=1.2, seed=1):
    """Rideau d'aurore boréale : grand plan courbe aux bandes verticales lumineuses qui ondulent."""
    import bmesh
    bm = bmesh.new()
    nx, nz = 80, 4
    vs = [[bm.verts.new((-width / 2 + width * i / nx, math.sin(i / nx * math.pi * 2.2 + seed) * width * 0.08, height * j / nz))
           for j in range(nz + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(nz):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    nz_ = nt.nodes.new('ShaderNodeTexNoise')
    nz_.inputs['Scale'].default_value = 3.0
    nz_.inputs['Detail'].default_value = 4.0
    nt.links.new(mp.outputs['Vector'], nz_.inputs['Vector'])
    wave = nt.nodes.new('ShaderNodeTexWave')
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X'
    wave.inputs['Scale'].default_value = 3.0
    wave.inputs['Distortion'].default_value = 3.0
    wave.inputs['Detail'].default_value = 1.0
    nt.links.new(mp.outputs['Vector'], wave.inputs['Vector'])
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    vert = nt.nodes.new('ShaderNodeFloatCurve')              # bas qui monte vite, haut qui s'efface
    cm = vert.mapping
    cm.curves[0].points[0].location = (0.0, 0.0)
    cm.curves[0].points[1].location = (1.0, 0.0)
    cm.curves[0].points.new(0.12, 1.0)
    cm.curves[0].points.new(0.5, 0.35)
    cm.update()
    nt.links.new(sep.outputs['Z'], vert.inputs['Value'])
    sx = nt.nodes.new('ShaderNodeMath')                      # côtés fondus
    sx.operation = 'MULTIPLY'
    sx.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs['X'], sx.inputs[0])
    sn = nt.nodes.new('ShaderNodeMath')
    sn.operation = 'SINE'
    nt.links.new(sx.outputs[0], sn.inputs[0])
    side = nt.nodes.new('ShaderNodeMath')
    side.operation = 'POWER'
    side.inputs[1].default_value = 1.5
    nt.links.new(sn.outputs[0], side.inputs[0])
    soft = nt.nodes.new('ShaderNodeMapRange')               # bandes douces, pas des rayures
    soft.inputs['To Min'].default_value = 0.35
    soft.inputs['To Max'].default_value = 1.0
    nt.links.new(wave.outputs['Fac'], soft.inputs['Value'])
    m0 = nt.nodes.new('ShaderNodeMath')
    m0.operation = 'MULTIPLY'
    nt.links.new(vert.outputs['Value'], m0.inputs[0])
    nt.links.new(side.outputs[0], m0.inputs[1])
    m1 = nt.nodes.new('ShaderNodeMath')
    m1.operation = 'MULTIPLY'
    nt.links.new(soft.outputs['Result'], m1.inputs[0])
    nt.links.new(m0.outputs[0], m1.inputs[1])
    m2 = nt.nodes.new('ShaderNodeMath')
    m2.operation = 'MULTIPLY'
    m2.inputs[1].default_value = strength
    nt.links.new(m1.outputs[0], m2.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*colors[0], 1)
    ramp.color_ramp.elements[1].color = (*colors[1], 1)
    nt.links.new(nz_.outputs['Fac'], ramp.inputs['Fac'])
    e = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(ramp.outputs['Color'], e.inputs['Color'])
    nt.links.new(m2.outputs[0], e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(e.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    from hk_kit import not_a_lamp
    not_a_lamp(m)
    o.data.materials.append(m)
    o.visible_shadow = False
    sock = mp.inputs['Location']
    for fr, v in ((1, (0, 0, 0)), (f_end, (0.35, 0.05, 0))):
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=fr)
    from hk_kit import interp
    interp(nt, 'LINEAR')
    return o


def scene_ton80_v4(q):
    """TON 80 — « Grand spectacle » (4 plans, 150 images).
    Plan 1 (1-24)  : ralenti macro, une fléchette dorée frôle l'objectif, bokeh de la ville, ondes de choc.
    Plan 2 (25-44) : accélération, trois comètes montent vers une cible néon géante flottant dans le ciel.
    Plan 3 (45-80) : impacts dans le T20 (50, 58, 66), surchauffe et fissures (66-76), explosion (76).
    Plan 4 (81-150): lettres qui s'écrasent une à une (84, 87, 90, 93, 96), rayons, anneaux d'or, éclats,
                     paillettes, confettis, feux d'artifice (104, 116, 128, 140).
    Les « coups » d'image (zoom radial, aberration, flash) sont ajoutés par tools/videos/post_fx.py."""
    from hk_kit import _instances, value_keys
    sc = reset(AWARD_FRAMES, q)
    sky_world(top=hexc('05031a'), horizon=hexc('3a0f55'), bottom=(0, 0, 0), stars=35.0, light_strength=0.05)
    city(y=105, x_span=240, base_z=-22, seed=4)
    aurora('Aurore1', (-30, 190, 34), 160, 70, (GREEN, CYAN), strength=0.5, seed=1)
    aurora('Aurore2', (35, 200, 40), 150, 60, (MAGENTA, VIOLET), strength=0.45, seed=2)
    B = Vector((0, 40, 22))
    R = 6.0
    k = R / 2.12
    board, bmats = neon_board('CibleCiel', tuple(B), R)
    bpy.ops.mesh.primitive_torus_add(major_radius=R * 1.06, minor_radius=0.22, major_segments=160, minor_segments=24,
                                     location=(0, 0, -0.05))
    rim = bpy.context.view_layer.objects.active
    rim.data.materials.append(chrome('Jante', 0.08))
    rim.parent = board
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_torus_add(major_radius=R * 1.13, minor_radius=0.05, major_segments=160, minor_segments=8,
                                     location=(0, 0, -0.05))
    halo = bpy.context.view_layer.objects.active
    hm = light_mat('HaloCible', MAGENTA, 12.0)
    halo.data.materials.append(hm)
    halo.parent = board
    rest = (2.0, 1.6, 0.08, 1.4, 0.08, 1.4, 0.5)            # bulls, simples sombres, anneaux néon, chiffres
    for n, band in enumerate(bmats):                        # la cible est allumée au repos
        for m in band:
            strength_keys(m, [(1, rest[n])])
    for i, (x, col) in enumerate(((-40, CYAN), (0, MAGENTA), (40, CYAN))):
        d = B - Vector((x, 100, -16))
        light_beam(f'ProjCible{i}', (x, 100, -16), tuple(-d), d.length, 5.0, col, 0.12)
    # T20 qui s'allume à chaque impact
    t20 = ring_sector('T20', 0.97 * k, 1.07 * k, 81, 99)
    t20o = bpy.data.objects.new('T20', t20)
    bpy.context.scene.collection.objects.link(t20o)
    t20o.parent = board
    t20o.location = (0, 0, 0.08)
    t20m = light_mat('T20', YELLOW, 0.0, additive=True)
    t20o.data.materials.append(t20m)
    hits = (50, 58, 66)
    keys_t20 = [(1, 0.0)]
    for h in hits:
        keys_t20 += [(h - 1, keys_t20[-1][1]), (h, 60.0), (h + 6, 18.0)]
    keys_t20 += [(70, 30.0), (76, 120.0), (77, 0.0)]
    strength_keys(t20m, keys_t20)
    # trois fléchettes dorées : départ près de la caméra 1, montée en comètes, impact dans le T20
    launches = ((1, 50), (12, 58), (22, 66))
    tips = []
    for i, (f0, f1) in enumerate(launches):
        a = math.radians(90 + (-4.0, 0.5, 4.5)[i])
        rr = 1.02 * k + (0.03, -0.04, 0.02)[i]
        tip = Vector((math.cos(a) * rr, -0.06, math.sin(a) * rr))
        tip_w = Vector((B.x + tip.x, B.y - 0.1, B.z + tip.z))
        tips.append(tip_w)
        d = make_dart(f'Or{i}', YELLOW, metal='gold', glow=4.0)
        start = Vector(((-5.2, 3.0, -1.5)[i], (-5.0, -9.0, -8.0)[i], (-1.4, -3.0, -2.6)[i]))
        if i == 0:                                           # ralenti puis accélération brutale
            pts = [(1, tuple(start)), (24, tuple(start + Vector((1.7, 0.6, 0.35))))]
            mid1 = start + Vector((2.6, 9, 6))
            mid2 = tip_w + Vector((-1.0, -18, -5))
            pts += [(32, tuple(mid1)), (42, tuple(mid2)), (f1, tuple(tip_w))]
        else:
            pts = helix_path(tuple(start), tuple(tip_w + Vector((0, -12, -3))), f0, f1 - 6, turns=0.7, radius=3.0,
                             phase=i * 2.0, steps=8)
            pts += [(f1, tuple(tip_w))]
        key(d, 'location', pts, 'LINEAR' if i == 0 else 'BEZIER')
        rots = []
        for j, (fr, p) in enumerate(pts):
            nxt = pts[min(j + 1, len(pts) - 1)][1]
            prv = pts[max(j - 1, 0)][1]
            dv = Vector(nxt) - Vector(prv)
            rots.append((fr, tuple(look_rot(dv if dv.length > 1e-3 else Vector((0, 1, 0))))))
        rots.append((f1 + 1, tuple(look_rot(Vector((0.05, 1, 0.12))))))
        key(d, 'rotation_euler', rots, 'LINEAR')
        wob = [(f1 + j, tuple(look_rot(Vector((0.05 + 0.04 * math.exp(-j / 3) * (1 if j % 2 else -1), 1, 0.12))))) for j in range(1, 10)]
        key(d, 'rotation_euler', wob, 'LINEAR')
        d.scale = (1.0, 1.0, 1.0)
        key(d, 'scale', [(f0 - 1, (0, 0, 0)), (f0, (1, 1, 1)), (44, (2.6, 2.6, 2.6)), (76, (2.6, 2.6, 2.6)), (77, (0, 0, 0))], 'CONSTANT')
        trail(d, f0, f1, [YELLOW, ORANGE, WHITE], rate=90, life=18, size=0.03 if i else 0.012, seed=300 + i,
              strength=14, offset=(0, -1.45, 0), spread=0.45 if i else 0.15)
        p = point(f'LumOr{i}', (0, -0.8, 0), 60, (1.0, 0.75, 0.35), 0.15)
        p.parent = d
    # ondes de choc qui se détachent de la pointe pendant le ralenti (plan 1)
    lead = bpy.data.objects['Or0']
    for j, fr in enumerate((5, 11, 17)):
        loc = lead.location.copy()
        sc.frame_set(fr)
        loc = lead.matrix_world.translation.copy()
        ring(f'Mach{j}', (1.0, 0.75, 0.4), tuple(loc), fr, fr + 9, r0=0.05, r1=1.7, thick=0.006, strength=5, rot=(0, 90, 0))
    sc.frame_set(1)
    # impacts dans le T20
    for n, (h, tw) in enumerate(zip(hits, tips)):
        ring(f'ChocT{n}', YELLOW, tuple(tw - Vector((0, 0.3, 0))), h, h + 12, r0=0.2, r1=6 + 2 * n, thick=0.05, strength=14)
        spark_burst(tuple(tw - Vector((0, 0.3, 0))), h, [YELLOW, WHITE, ORANGE], count=420 + 150 * n, speed=9 + 2 * n, life=22,
                    gravity=0.5, size=0.02, seed=320 + n, strength=30)
        fl = point(f'FlashT{n}', tuple(tw - Vector((0, 1.5, 0))), 0.0, (1.0, 0.8, 0.45), 0.5)
        key(fl.data, 'energy', [(h - 1, 0), (h, 40000 + 15000 * n), (h + 8, 2000)], 'LINEAR')
    wob = [(1, (math.radians(90), 0, 0))]
    for n, h in enumerate(hits):
        a = math.radians(1.5 + 0.8 * n)
        wob += [(h - 1, (math.radians(90), 0, 0)), (h + 1, (math.radians(90) + a, 0, a * 0.4)), (h + 4, (math.radians(90) - a * 0.5, 0, -a * 0.2)),
                (h + 7, (math.radians(90), 0, 0))]
    key(board, 'rotation_euler', wob, 'BEZIER')
    # surchauffe : toute la cible chauffe à blanc, fissures de lumière, puis explosion
    for n, band in enumerate(bmats):
        for m in band:
            base = rest[n]
            strength_keys(m, [(1, base), (66, base), (75, max(base, 0.6) * 12), (76, max(base, 0.6) * 25), (77, 0.0)])
    strength_keys(hm, [(1, 12.0), (66, 12.0), (76, 80.0), (77, 0.0)])
    crack_m = light_mat('Fissure', (1.0, 0.62, 0.22), 0.0)
    rnd = random.Random(11)
    for c in range(14):
        ang = rnd.uniform(0, math.tau)
        pts_c = [Vector((math.cos(ang) * 0.3, math.sin(ang) * 0.3, 0.09))]
        for s_ in range(5):
            ang += rnd.uniform(-0.6, 0.6)
            step = rnd.uniform(0.6, 1.3)
            pts_c.append(pts_c[-1] + Vector((math.cos(ang) * step, math.sin(ang) * step, 0)))
        f_c = 67 + rnd.randint(0, 7)
        for s_, (a_, b_) in enumerate(zip(pts_c, pts_c[1:])):
            if b_.length > R:
                break
            tube = neon_tube(f'Fis{c}_{s_}', tuple(a_), tuple(b_), 0.018, crack_m, board)
            key(tube, 'scale', [(f_c + s_ - 1, (0, 0, 0)), (f_c + s_, (1, 1, 1)), (76, (1, 1, 1)), (77, (0, 0, 0))], 'CONSTANT')
    strength_keys(crack_m, [(66, 0.0), (68, 25.0), (76, 80.0)])
    boom = 76
    key(board, 'scale', [(boom, (1, 1, 1)), (boom + 1, (0, 0, 0))], 'CONSTANT')
    shard_m = mat('Eclat', (0.03, 0.025, 0.03), metallic=0.8, rough=0.25, emit=(1.0, 0.45, 0.1), emit_strength=2.0)
    rnd = random.Random(5)
    for s_ in range(150):                                    # éclats de la cible
        a_ = rnd.uniform(0, math.tau)
        r_ = R * math.sqrt(rnd.random())
        home = B + Vector((math.cos(a_) * r_, -0.1, math.sin(a_) * r_))
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=rnd.uniform(0.15, 0.45), depth=0.05, location=tuple(home),
                                        rotation=(math.radians(90), 0, rnd.uniform(0, 6)))
        sh = bpy.context.view_layer.objects.active
        sh.data.materials.append(shard_m)
        dirv = (home - B).normalized() * rnd.uniform(6, 16) + Vector((0, -rnd.uniform(4, 14), rnd.uniform(-2, 4)))
        key(sh, 'location', [(boom, tuple(home)), (boom + 30, tuple(home + dirv))], 'BEZIER', easing='EASE_OUT')
        key(sh, 'rotation_euler', [(boom, tuple(sh.rotation_euler)), (boom + 30, (rnd.uniform(-8, 8), rnd.uniform(-8, 8), rnd.uniform(-8, 8)))],
            'LINEAR')
        key(sh, 'scale', [(boom - 1, (0, 0, 0)), (boom, (1, 1, 1)), (boom + 34, (1, 1, 1)), (boom + 44, (0, 0, 0))], 'BEZIER')
    strength_keys(shard_m, [(boom, 4.0), (boom + 24, 0.3)])
    firework(tuple(B - Vector((0, 1, 0))), boom, [YELLOW, ORANGE, WHITE], count=2600, speed=16, life=70, gravity=0.22, drag=0.5,
             size=0.03, seed=330, strength=18, light=60000)
    spark_burst(tuple(B - Vector((0, 1, 0))), boom, [WHITE, YELLOW], count=900, speed=24, life=16, gravity=0.3, size=0.018,
                seed=331, strength=40)
    for j, (col, r1, th) in enumerate(((YELLOW, 28, 0.12), (MAGENTA, 36, 0.06), (CYAN, 44, 0.04))):
        ring(f'Explosion{j}', col, tuple(B - Vector((0, 1.5 + 0.3 * j, 0))), boom + 2 * j, boom + 18 + 3 * j, r0=1.0, r1=r1, thick=th,
             strength=16)
    # titre : rayons tournants, anneaux d'or, lettres qui s'écrasent une à une
    TC = Vector((0, 34, 22))
    sunburst('RayonsTitre', tuple(TC + Vector((0, 10, 0))), 26, (hexc('4a2a08'), hexc('050208')), rays=32, spin_deg=45,
             frames=(80, 150), strength=0.0, softness=0.6)
    sbm = bpy.data.materials['RayonsTitre']
    key(bpy.data.objects['RayonsTitre'], 'scale', [(79, (0, 0, 0)), (80, (1, 1, 1))], 'CONSTANT')
    value_keys(sbm, 'Force', [(80, 0.0), (84, 2.2), (150, 1.3)])
    fan = empty('Gerbe', tuple(TC + Vector((0, 4, 0))))
    for j in range(12):
        a_ = j * math.tau / 12
        root, bm_ = light_beam(f'Rai{j}', (0, 0, 0), (math.cos(a_), 0, math.sin(a_)), 40, 2.6, (1.0, 0.8, 0.5) if j % 2 else MAGENTA, 0.0)
        root.parent = fan
        nd = bm_.node_tree.nodes['Force']
        for fr, v in ((82, 0.0), (86, 0.1), (150, 0.07)):
            nd.inputs[1].default_value = v
            nd.inputs[1].keyframe_insert('default_value', frame=fr)
    key(fan, 'rotation_euler', [(80, (0, 0, 0)), (150, (0, math.radians(40), 0))], 'LINEAR')
    title_studio(tuple(TC), dist=7, warm=True, accent=MAGENTA, accent2=ORANGE, strength=18)
    for nm in ('BoiteHaut', 'BandeG', 'BandeD', 'Horizon', 'CleTitre'):   # le studio du titre n'existe qu'au plan 4
        o = bpy.data.objects[nm]
        key(o, 'scale', [(80, (0, 0, 0)), (81, tuple(o.scale))], 'CONSTANT')
    t = Title('TON 80', tuple(TC), max_w=9.4, size=2.0, neon=MAGENTA, neon_strength=10)
    homes = [tuple(L.location) for L in t.letters]
    beats = (84, 87, 90, 93, 96)
    for i, (L, b_) in enumerate(zip(t.letters, beats)):
        home = tuple(L.location)
        s_ = L.scale[0]
        key(L, 'location', [(b_ - 5, (home[0] * 1.6, home[1] + 2.5, home[2] + 16)), (b_, home)], 'BEZIER', easing='EASE_IN')
        key(L, 'rotation_euler', [(b_ - 5, (math.radians(-60), math.radians(30 * (1 if i % 2 else -1)), 0)), (b_, (0, 0, 0))], 'BEZIER')
        key(L, 'scale', [(b_ - 6, (0, 0, 0)), (b_ - 5, (s_ * 1.4,) * 3), (b_, (s_ * 0.86, s_ * 0.86, s_ * 1.2)), (b_ + 3, (s_ * 1.08,) * 3),
                         (b_ + 6, (s_,) * 3)], 'BEZIER')
        lw = TC + Vector((home[0], -0.6, home[1]))
        ring(f'Lettre{i}', YELLOW if i % 2 else MAGENTA, tuple(lw), b_, b_ + 10, r0=0.3, r1=3.5, thick=0.03, strength=12)
        spark_burst(tuple(lw), b_, [YELLOW, WHITE], count=180, speed=7, life=18, gravity=0.6, size=0.016, seed=340 + i, strength=30)
    land = beats[-1]
    t.neon_keys([(land - 2, 0.0), (land + 1, 30.0), (land + 8, 11.0), (140, 11.0), (150, 0.0)])
    key(t.root, 'scale', [(land, (1, 1, 1)), (150, (1.07, 1.07, 1.07))], 'LINEAR')
    ring('TitrePose', YELLOW, tuple(TC + Vector((0, 0.8, 0))), land + 1, land + 18, r0=3, r1=20, thick=0.08, strength=14)
    glint_bar(tuple(TC), 104, 120, dist=6, strength=90)
    glint_bar(tuple(TC), 130, 142, dist=6, strength=70)
    for j, (axis_rot, col, f_in) in enumerate((((80, 0, 0), YELLOW, 98), ((100, 30, 0), MAGENTA, 102))):   # anneaux gyroscope
        g = empty(f'Gyro{j}', tuple(TC + Vector((0, 0.5, 0))))
        bpy.ops.mesh.primitive_torus_add(major_radius=6.3 - 0.5 * j, minor_radius=0.07, major_segments=192, minor_segments=12)
        ring_o = bpy.context.view_layer.objects.active
        ring_o.data.materials.append(gold(f'GyroOr{j}', 0.12))
        ring_o.parent = g
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=6.3 - 0.5 * j, minor_radius=0.02, major_segments=192, minor_segments=6,
                                         location=(0, 0, 0.09))
        glow = bpy.context.view_layer.objects.active
        glow.data.materials.append(light_mat(f'GyroNeon{j}', col, 14.0))
        glow.parent = g
        key(g, 'scale', [(f_in - 1, (0, 0, 0)), (f_in + 6, (1.15, 1.15, 1.15)), (f_in + 10, (1, 1, 1))], 'BEZIER')
        key(g, 'rotation_euler', [(f_in, tuple(math.radians(a) for a in axis_rot)),
                                  (150, (math.radians(axis_rot[0] + 25), math.radians(axis_rot[1] + 70 * (1 if j else -1)), math.radians(140)))],
            'LINEAR')
    rnd = random.Random(21)
    for g_ in range(26):                                     # éclats en étoile sur les lettres
        hx, hy, hz = rnd.choice(homes)
        fr = rnd.randint(100, 140)
        p = TC + Vector((hx + rnd.uniform(-0.6, 0.6), -1.0, hy + rnd.uniform(-0.9, 0.9)))
        star_glint(f'Etincelle{g_}', tuple(p), fr, size=rnd.uniform(0.6, 1.4))
    glitter = _instances('PailletteOr', [YELLOW, (1.0, 0.85, 0.6), WHITE], 30.0, flicker=True)
    rain_from_plane('PluieOr', glitter, 92, 150, 900, tuple(TC + Vector((0, -2, 9))), (20, 6), 90, down=0.6, gravity=0.08,
                    size=0.035, spin=4, seed=350)
    rain_from_plane('Confettis', confetti_coll(), 96, 150, 500, tuple(TC + Vector((0, -2, 10))), (22, 6), 90, down=1.0,
                    gravity=0.15, size=0.08, seed=351)
    for j, (fr, off, cols) in enumerate(((104, (-12, 14, 8), [MAGENTA, WHITE]), (116, (12, 16, 6), [CYAN, WHITE]),
                                         (128, (0, 18, 11), [YELLOW, ORANGE]), (140, (-8, 15, -2), [GREEN, YELLOW]))):
        firework(tuple(TC + Vector(off)), fr, cols, count=1100, speed=11, life=50, gravity=0.3, drag=0.5, size=0.035, seed=360 + j,
                 strength=16, light=8000)
    # caméras et montage
    cam1, tg1 = camera((-3.2, -4.6, -1.0), (-4.2, -4.6, -1.25), lens=65, fstop=1.4)
    cam1.data.dof.focus_object = lead
    key(cam1, 'location', [(1, (-5.3, -8.4, -1.3)), (24, (-3.0, -8.0, -1.0))], 'LINEAR')
    key(tg1, 'location', [(1, (-5.2, -5.0, -1.4)), (24, (-3.5, -4.4, -1.05))], 'LINEAR')
    cam2, tg2 = camera((0, -16, -3), (0, 10, 8), lens=28)
    key(cam2, 'location', [(25, (2.5, -12, -3.0)), (44, (1.0, -6, 1.0))], 'BEZIER')
    key(tg2, 'location', [(25, (0, 8, 4)), (44, tuple(B))], 'BEZIER')
    cam3, tg3 = camera((3, 30, 24), tuple(B), lens=35)
    c3 = [(45, (4.5, 28.5, 24.5))]
    for n, h in enumerate(hits):
        base = Vector((4.0 - 0.8 * n, 30.0 + 0.6 * n, 24.4))
        c3 += shake_pts(h, tuple(base), 0.12 + 0.05 * n, 7, 40 + n)
    c3 += [(72, (1.0, 26, 23.0))] + shake_pts(boom, (0.4, 22.5, 22.4), 0.6, 10, 49)
    key(cam3, 'location', c3, 'BEZIER')
    key(tg3, 'location', [(45, tuple(B + Vector((0, 0, 2.9)))), (66, tuple(B + Vector((0, 0, 2.6)))), (76, tuple(B))], 'BEZIER')
    cam4, tg4 = camera((-1.5, 22.6, 21.0), tuple(TC - Vector((0, 0, 0.6))), lens=30, fstop=8.0)
    c4 = [(81, (-1.6, 21.8, 20.6))]
    for b_ in beats:
        c4 += shake_pts(b_, (-1.6 + 0.25 * (b_ - 84) / 3, 22.0 + 0.1 * (b_ - 84) / 3, 20.8), 0.06, 4, b_)
    c4 += [(150, (0.8, 24.0, 21.3))]
    key(cam4, 'location', c4, 'BEZIER')
    for fr, c in ((1, cam1), (25, cam2), (45, cam3), (81, cam4)):
        mk = sc.timeline_markers.new(f'Plan{fr}', frame=fr)
        mk.camera = c
    sc.camera = cam1
    fade_io(sc, AWARD_FRAMES, fade_in=3, fade_out=10)
    return sc


SCENES['award_ton80_v4'] = scene_ton80_v4
