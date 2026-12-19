"""Effets 3D « LIVE EFFECT » de HIKARI DARTS : courtes animations rendues en Cycles sur fond transparent,
jouées par-dessus l'écran de jeu de la tablette (couleur + masque, voir tools/videos/fx3d_pack.py).

Règles pour que tout passe en transparence :
- pas de matière « additive » (transparent + émission : alpha 0, la lumière serait perdue) : les lueurs sont
  des émissions avec un alpha (glow_mat) ; le halo final est ajouté après coup, en additif ;
- impact tôt (image 5 sur 30 i/s) : la fléchette vient de toucher, l'effet doit répondre tout de suite ;
- anticipation et coup sec (« tame tsume ») : arrivée très rapide avec flou de mouvement, dépassement,
  stabilisation, puis sortie franche vers la caméra.
"""
import math
import random

import bpy

from hk_kit import (CHROME, FPS, GOLD, RED, WHITE, Title, active, area, camera, empty, glint_bar, gold, hexc,  # noqa: F401
                    key, link, mat, no_shadow, reset, shake_pts, spark_burst, strength_keys)

GREEN_BULL = hexc('19c26b')
RED_BULL = hexc('ff2438')
HOT = (1.0, 0.86, 0.55)


# ------------------------------------------------------------------ outils propres aux effets transparents
def glow_mat(name, color, strength=6.0, alpha=1.0):
    """Lueur qui garde son alpha : mélange transparent / émission, « Fac » animable (0 = invisible)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    e.inputs['Strength'].default_value = strength
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    mix.name = 'Fac'
    mix.inputs[0].default_value = alpha
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(e.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], o.inputs['Surface'])
    for owner in (m, getattr(m, 'cycles', None)):
        try:
            owner.emission_sampling = 'NONE'
            break
        except (AttributeError, TypeError):
            continue
    return m


def fade(m, pts, mode='LINEAR'):
    """Alpha d'une glow_mat dans le temps : [(image, alpha), …]."""
    sock = m.node_tree.nodes['Fac'].inputs[0]
    for f, v in pts:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=f)
    act = m.node_tree.animation_data.action if m.node_tree.animation_data else None
    if act and mode != 'BEZIER':
        try:
            curves = act.fcurves
        except AttributeError:                      # Blender 5 : actions en couches
            curves = [c for layer in act.layers for st in layer.strips for cb in st.channelbags for c in cb.fcurves]
        for c in curves:
            for kp in c.keyframe_points:
                kp.interpolation = mode


def radial_mat(name, color, strength=8.0, inner=0.0, outer=1.0, power=2.0):
    """Disque de lumière : fort au centre, s'efface vers le bord (alpha et lumière suivent le rayon)."""
    m = glow_mat(name, color, strength)
    nt = m.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord')
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], ln.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = inner
    mr.inputs['From Max'].default_value = outer
    mr.inputs['To Min'].default_value = 1.0
    mr.inputs['To Max'].default_value = 0.0
    nt.links.new(ln.outputs['Value'], mr.inputs['Value'])
    pw = nt.nodes.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.inputs[1].default_value = power
    pw.use_clamp = True
    nt.links.new(mr.outputs['Result'], pw.inputs[0])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.name = 'Fall'
    nt.links.new(pw.outputs[0], mul.inputs[0])
    mul.inputs[1].default_value = 1.0
    mix = nt.nodes['Fac']
    # alpha final = fondu (Fac) × dégradé radial
    fac_val = nt.nodes.new('ShaderNodeValue')
    fac_val.name = 'FacValue'
    fac_val.outputs[0].default_value = 1.0
    prod = nt.nodes.new('ShaderNodeMath')
    prod.operation = 'MULTIPLY'
    nt.links.new(mul.outputs[0], prod.inputs[0])
    nt.links.new(fac_val.outputs[0], prod.inputs[1])
    nt.links.new(prod.outputs[0], mix.inputs[0])
    return m


def fade_radial(m, pts):
    sock = m.node_tree.nodes['FacValue'].outputs[0]
    for f, v in pts:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=f)


def studio_world(sc, strength=1.0):
    """Monde invisible (film transparent) mais reflété : haut clair, bandes lumineuses, bas sombre.
    C'est ce qui donne aux métaux l'aspect chromé des logos d'arcade."""
    wd = sc.world
    nt = wd.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    cr = ramp.color_ramp
    stops = [(0.0, (0.0, 0.0, 0.0)), (0.40, (0.01, 0.012, 0.02)), (0.47, (0.9, 0.95, 1.0)), (0.49, (0.02, 0.02, 0.03)),
             (0.56, (0.05, 0.06, 0.1)), (0.62, (1.6, 1.5, 1.3)), (0.66, (0.08, 0.08, 0.1)), (0.8, (0.35, 0.4, 0.55)),
             (1.0, (2.2, 2.2, 2.2))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        el = cr.elements.new(p)
        el.color = (*c, 1)
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    nt.links.new(bg.outputs[0], o.inputs['Surface'])


def fx_reset(frames, quality, spp_scale=1.0):
    sc = reset(frames, 'final' if quality == 'fx' else quality)
    if quality == 'fx':                             # taille des effets sur la tablette : 1280 × 720
        sc.render.resolution_x, sc.render.resolution_y = 1280, 720
        sc.cycles.samples = 64
    sc.render.film_transparent = True
    sc.render.motion_blur_shutter = 0.7
    sc.cycles.samples = int(sc.cycles.samples * spp_scale)
    sc['rgba'] = True                               # images PNG RGBA (couleur + transparence)
    studio_world(sc, 0.35)
    return sc


def disc(name, r, depth, loc, m, verts=128):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=(math.radians(90), 0, 0))
    o = active()
    o.name = name
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def torus(name, R, r, loc, m, major=128, minor=24):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=major, minor_segments=minor,
                                     location=loc, rotation=(math.radians(90), 0, 0))
    o = active()
    o.name = name
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def light_disc(name, r, loc, color, strength, inner=0.0, power=2.0):
    """Disque face caméra pour flash, onde, halo : radial_mat sur un plan rond."""
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=r, fill_type='TRIFAN', location=loc, rotation=(math.radians(90), 0, 0))
    o = no_shadow(active())
    o.name = name
    m = radial_mat(name, color, strength, inner=inner * r, outer=r, power=power)
    o.data.materials.append(m)
    return o, m


def shock_ring(name, color, loc, f0, dur, r1, strength=10.0, width=0.12):
    """Onde de choc : anneau fin qui grandit et s'éteint (tore aplati, alpha qui tombe)."""
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=width, major_segments=128, minor_segments=12,
                                     location=loc, rotation=(math.radians(90), 0, 0))
    o = no_shadow(active())
    o.name = name
    m = glow_mat(name, color, strength, 0.0)
    o.data.materials.append(m)
    key(o, 'scale', [(f0 - 1, (0.2, 0.2, 0.2)), (f0, (0.3, 0.3, 0.3)), (f0 + dur, (r1, r1, 0.4))], 'BEZIER')
    fade(m, [(f0 - 1, 0.0), (f0, 1.0), (f0 + dur * 0.5, 0.7), (f0 + dur, 0.0)])
    return o


def rays(name, loc, color, n=24, length=7.0, width=0.08, f_in=5, f_hold=16, f_out=34, spin_deg=25, strength=6.0, seed=3):
    """Faisceaux qui jaillissent du centre derrière l'emblème (lames effilées), tournent et s'éteignent."""
    rnd = random.Random(seed)
    root = empty(name, loc)
    m = glow_mat(name, color, strength, 0.0)
    for i in range(n):
        L = length * rnd.uniform(0.55, 1.0)
        w = width * rnd.uniform(0.5, 1.4)
        me = bpy.data.meshes.new(f'{name}{i}')
        me.from_pydata([(0, 0, 0), (L, -w, 0), (L * 1.04, 0, 0), (L, w, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(m)
        ob = link(bpy.data.objects.new(f'{name}{i}', me))
        ob.parent = root
        ob.rotation_euler = (0, 0, 2 * math.pi * i / n + rnd.uniform(-0.08, 0.08))
        no_shadow(ob)
    root.rotation_euler = (math.radians(90), 0, 0)
    key(root, 'scale', [(f_in - 1, (0.05, 0.05, 0.05)), (f_in + 3, (1.0, 1.0, 1.0)), (f_out, (1.15, 1.15, 1.15))], 'BEZIER')
    key(root, 'rotation_euler', [(f_in, (math.radians(90), 0, 0)), (f_out, (math.radians(90), math.radians(spin_deg), 0))], 'LINEAR')
    fade(m, [(f_in - 1, 0.0), (f_in, 1.0), (f_hold, 0.8), (f_out, 0.0)])
    return root


def comet(name, radius, tilt, color, f0, f1, loc=(0, 0, 0), turns=1.0, length=0.35, thick=0.05, strength=14.0, phase=0.0):
    """Traînée de lumière qui tourne autour de l'emblème : un arc de cercle (courbe biseautée) dont le début
    et la fin avancent ; la tête est plus épaisse et plus chaude que la queue."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    pts = 160
    sp.points.add(pts - 1)
    for i in range(pts):
        a = 2 * math.pi * i / (pts - 1)
        sp.points[i].co = (radius * math.cos(a), radius * math.sin(a), 0, 1)
        sp.points[i].radius = 0.2 + 0.8 * (i / (pts - 1)) ** 2
    cu.bevel_depth = thick
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    ob = link(bpy.data.objects.new(name, cu))
    ob.location = loc
    ob.rotation_euler = [math.radians(a) for a in tilt]
    no_shadow(ob)
    m = glow_mat(name, color, strength, 1.0)
    cu.materials.append(m)
    # la tête avance (bevel_factor_end) et la queue suit à distance « length »
    steps = 12
    key_pts = []
    for k in range(steps + 1):
        f = round(f0 + (f1 - f0) * k / steps)
        e = min(1.0, phase + turns * k / steps)
        key_pts.append((f, e))
    for f, e in key_pts:
        cu.bevel_factor_end = e
        cu.keyframe_insert('bevel_factor_end', frame=f)
        cu.bevel_factor_start = max(0.0, e - length)
        cu.keyframe_insert('bevel_factor_start', frame=f)
    fade(m, [(f0, 0.0), (f0 + 2, 1.0), (f1 - 4, 1.0), (f1, 0.0)])
    return ob


def reflect_card(y=-24.0, width=44.0, height=16.0, strength=0.9, warm=True):
    """Grand panneau derrière la caméra, vu seulement dans les reflets : ciel clair en haut, ligne d'horizon
    sombre, sol doré en bas. Les faces plates des lettres et des laques le reflètent : dégradé « logo chromé »."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, y, 0), rotation=(math.radians(-90), 0, 0))
    p = active()
    p.name = 'PanneauReflet'
    p.scale = (width, height, 1)
    m = bpy.data.materials.new('PanneauReflet')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Strength'].default_value = strength
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    sky = (1.0, 0.95, 0.85) if warm else (0.85, 0.93, 1.0)
    floor = (0.62, 0.33, 0.08) if warm else (0.2, 0.35, 0.75)
    stops = [(0.0, (0.01, 0.008, 0.005)), (0.34, floor), (0.45, (0.18, 0.1, 0.03)), (0.47, (0.0, 0.0, 0.0)),
             (0.53, (0.0, 0.0, 0.0)), (0.56, (0.2, 0.2, 0.24)), (0.66, sky), (0.82, (1.35, 1.3, 1.22)), (1.0, (0.35, 0.35, 0.4))]
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, c in stops[1:-1]:
        el = cr.elements.new(pos)
        el.color = (*c, 1)
    nt.links.new(sep.outputs['Y'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], e.inputs['Color'])
    nt.links.new(e.outputs[0], o.inputs['Surface'])
    p.data.materials.append(m)
    for attr in ('visible_camera', 'visible_diffuse', 'visible_shadow', 'visible_transmission', 'visible_volume_scatter'):
        try:
            setattr(p, attr, False)
        except AttributeError:
            pass
    try:
        m.emission_sampling = 'NONE'
    except (AttributeError, TypeError):
        pass
    return p


def lacquer(name, base, rough=0.12, emit=None, emit_strength=0.0):
    """Laque brillante (vernis épais) : couleurs de cible profondes avec un reflet net."""
    return mat(name, base, metallic=0.0, rough=rough, coat=1.0, emit=emit, emit_strength=emit_strength)


# ------------------------------------------------------------------ emblème de cible
def bull_emblem(center, scale=1.0):
    """Emblème « bull » : anneaux chromés et dorés, segments de cible laqués, bull rouge et vert lumineux."""
    root = empty('Embleme', center)
    gm = gold('OrEmbleme', 0.1)
    cm = mat('ChromeEmbleme', CHROME, metallic=1.0, rough=0.04)
    black = lacquer('LaqueNoire', (0.006, 0.006, 0.008), 0.08)
    parts = [
        torus('AnneauExt', 2.25, 0.16, (0, 0, 0), gm),
        torus('AnneauExt2', 2.02, 0.05, (0, 0.05, 0), cm),
        disc('Fond', 2.0, 0.18, (0, 0.12, 0), black),
        torus('AnneauVert', 0.9, 0.05, (0, -0.05, 0), cm),
    ]
    # 20 segments alternés (laque crème / noire) avec fils chromés : on lit une cible au premier coup d'œil
    cream = lacquer('LaqueCreme', (0.5, 0.36, 0.2), 0.3)
    for i in range(20):
        a0 = 2 * math.pi * i / 20 + math.pi / 20
        a1 = a0 + 2 * math.pi / 20
        verts, faces = [], []
        steps = 6
        for k in range(steps + 1):
            a = a0 + (a1 - a0) * k / steps
            verts.append((0.95 * math.cos(a), 0, 0.95 * math.sin(a)))
            verts.append((1.92 * math.cos(a), 0, 1.92 * math.sin(a)))
        for k in range(steps):
            faces.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
        me = bpy.data.meshes.new(f'Seg{i}')
        me.from_pydata(verts, [], faces)
        me.materials.append(cream if i % 2 else black)
        ob = link(bpy.data.objects.new(f'Seg{i}', me))
        ob.location = (0, 0.02, 0)
        mod = ob.modifiers.new('ep', 'SOLIDIFY')
        mod.thickness = 0.06
        parts.append(ob)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.43 * math.cos(a0), -0.05, 1.43 * math.sin(a0)))
        w = active()
        w.name = f'Fil{i}'
        w.scale = (0.98, 0.022, 0.022)
        w.rotation_euler = (0, -a0, 0)
        w.data.materials.append(cm)
        parts.append(w)
    green = lacquer('BullVert', GREEN_BULL, 0.1, GREEN_BULL, 0.6)
    red = lacquer('BullRouge', RED_BULL, 0.08, RED_BULL, 1.2)
    parts.append(disc('SimpleBull', 0.86, 0.22, (0, -0.02, 0), green))
    parts.append(disc('DoubleBull', 0.42, 0.3, (0, -0.07, 0), red))
    parts.append(torus('AnneauBull', 0.43, 0.035, (0, -0.21, 0), gm))
    for p in parts:
        p.parent = root
    root.scale = (scale, scale, scale)
    return root, red, green


# ------------------------------------------------------------------ scène pilote : BULL
def scene_fx_bull(quality='final'):
    """BULL (1,4 s) : l'emblème jaillit du fond en tournant, choc au centre (image 5), le mot BULL claque devant,
    traînées de lumière autour, faisceaux, étincelles, éclat qui balaie le chrome, puis tout file vers la caméra."""
    F = 42
    sc = fx_reset(F, quality)
    HIT = 5
    cam, _ = camera((0, -13.0, 0.0), (0, 0, 0), lens=50)
    shake = shake_pts(HIT, (0, -13.0, 0.0), amount=0.18, n=8, seed=4)
    key(cam, 'location', [(1, (0, -13.6, 0.0))] + shake + [(F, (0, -12.2, 0.15))], 'BEZIER')

    # lumière de studio : boîte chaude en haut, bandes froides et rouges sur les côtés (reflets du chrome)
    from hk_kit import softbox
    softbox('Haut', (0, -6, 6.5), (-50, 0, 0), (14, 4), 3.0, HOT)
    softbox('Gauche', (-8, -5, 0.5), (90, 0, -55), (2.5, 9), 2.5, (0.35, 0.75, 1.0))
    softbox('Droite', (8, -5, 0.5), (90, 0, 55), (2.5, 9), 2.5, (1.0, 0.3, 0.35))
    area('Cle', (-3, -9, 4), (55, 0, -15), 350, HOT, 5)
    area('Contre', (2, 4, 3), (-120, 0, 20), 300, (0.6, 0.8, 1.0), 4)
    reflect_card()

    # emblème : arrive du fond en 4 images en tournant, dépasse, se pose ; vit ; file vers la caméra
    emb, red, green = bull_emblem((0, 0, 0), 1.0)
    OUT = F - 9                                     # début de la sortie
    key(emb, 'location', [(1, (0, 26, 0.4)), (HIT, (0, 0, 0)), (HIT + 22, (0, 0.3, 0)), (OUT, (0, 0.2, 0))], 'BEZIER')
    key(emb, 'rotation_euler', [(1, (0, math.radians(-200), math.radians(-25))), (HIT, (0, math.radians(8), math.radians(4))),
                                (HIT + 6, (0, math.radians(-3), 0)), (OUT, (0, math.radians(6), math.radians(-2))),
                                (F - 2, (0, math.radians(-160), math.radians(10)))], 'BEZIER')
    key(emb, 'scale', [(HIT - 1, (1.0, 1.0, 1.0)), (HIT + 1, (1.16, 1.16, 1.16)), (HIT + 6, (0.97, 0.97, 0.97)),
                       (HIT + 10, (1.0, 1.0, 1.0)), (OUT, (1.0, 1.0, 1.0)), (OUT + 3, (1.1, 1.1, 1.1)), (F - 2, (0.0, 0.0, 0.0))],
        'BEZIER')
    strength_keys(red, [(HIT - 1, 1.0), (HIT, 6.0), (HIT + 8, 1.2), (HIT + 16, 2.5), (HIT + 24, 1.2), (F, 1.5)])
    strength_keys(green, [(HIT - 1, 0.4), (HIT, 3.0), (HIT + 10, 0.6), (F, 0.8)])

    # le mot BULL devant l'emblème : chrome à face dorée, il claque juste après le choc
    t = Title('BULL', (0, -1.4, -0.05), max_w=5.2, size=1.6, face=gold('OrMot', 0.14),
              side=mat('ChromeMot', CHROME, metallic=1.0, rough=0.06), neon=RED_BULL, neon_strength=9.0,
              extrude=0.32, bevel=0.07)
    key(t.root, 'scale', [(HIT, (0, 0, 0)), (HIT + 1, (1.9, 1.9, 1.9)), (HIT + 3, (0.93, 0.93, 0.93)),
                          (HIT + 8, (1.0, 1.0, 1.0))], 'BEZIER')
    t.neon_keys([(HIT + 2, 0.0), (HIT + 3, 16.0), (HIT + 10, 7.0), (F, 7.0)])
    key(t.root, 'scale', [(OUT, (1.0, 1.0, 1.0)), (OUT + 3, (1.12, 1.12, 1.12)), (F - 3, (0.0, 0.0, 0.0))], 'BEZIER')
    # scintillement final au centre : là où tout disparaît
    tw, twm = light_disc('Scintille', 1.2, (0, -2.4, 0), (1.0, 0.95, 0.85), 4.0, power=4.0)
    key(tw, 'scale', [(F - 4, (0.2, 0.2, 0.2)), (F - 2, (1.0, 1.0, 1.0)), (F, (0.3, 0.3, 0.3))], 'BEZIER')
    fade_radial(twm, [(F - 5, 0.0), (F - 3, 0.8), (F, 0.0)])

    # choc : éclair bref au centre, deux ondes, halo chaud discret derrière l'emblème
    fl, flm = light_disc('Eclair', 1.7, (0, -2.2, 0), (1.0, 0.93, 0.8), 3.0, power=3.0)
    key(fl, 'scale', [(HIT - 1, (0.1, 0.1, 0.1)), (HIT, (0.6, 0.6, 0.6)), (HIT + 3, (1.0, 1.0, 1.0))], 'BEZIER')
    fade_radial(flm, [(HIT - 1, 0.0), (HIT, 0.7), (HIT + 1, 0.45), (HIT + 3, 0.0)])
    halo, halm = light_disc('Halo', 3.4, (0, 0.8, 0), (1.0, 0.42, 0.18), 1.0, power=2.4)
    fade_radial(halm, [(HIT - 1, 0.0), (HIT, 0.4), (HIT + 14, 0.22), (F - 8, 0.12), (F - 3, 0.0)])
    shock_ring('Onde1', (1.0, 0.85, 0.55), (0, -0.3, 0), HIT, 10, 9.5, strength=7.0, width=0.05)
    shock_ring('Onde2', (1.0, 0.35, 0.3), (0, -0.2, 0), HIT + 3, 12, 7.5, strength=5.0, width=0.035)
    rays('Rayons', (0, 1.2, 0), (1.0, 0.7, 0.35), n=16, length=6.5, width=0.04, f_in=HIT + 1, f_hold=HIT + 10,
         f_out=HIT + 24, strength=1.6)

    # traînées de lumière qui tournent autour (or et rouge)
    comet('Comete1', 2.75, (90, 0, 15), (1.0, 0.8, 0.4), 2, 30, turns=1.4, length=0.3, phase=0.05, strength=8.0)
    comet('Comete2', 3.05, (75, 25, -10), (1.0, 0.25, 0.3), 4, 32, turns=1.2, length=0.25, phase=0.5, strength=8.0)
    comet('Comete3', 2.55, (105, -20, 40), (0.6, 0.85, 1.0), 6, 30, turns=1.1, length=0.2, phase=0.25, thick=0.035,
          strength=8.0)

    # étincelles : gerbe dorée au choc, puis braises qui retombent
    spark_burst((0, -0.6, 0), HIT, [(1.0, 0.85, 0.5), (1.0, 0.55, 0.2), (1.0, 1.0, 1.0)], count=320, speed=11.0, life=22,
                gravity=0.4, size=0.024, seed=11, strength=18.0)
    spark_burst((0, -0.6, 0), HIT + 2, [(1.0, 0.3, 0.3), (1.0, 0.7, 0.3)], count=120, speed=6.0, life=30, gravity=0.8,
                size=0.02, seed=12, strength=14.0, frames=6)

    # éclat qui balaie le chrome et l'or
    glint_bar((0, -1.4, 0), HIT + 3, HIT + 18, dist=5.0, strength=80.0)
    return sc


SCENES = {'fx_bull': scene_fx_bull}
