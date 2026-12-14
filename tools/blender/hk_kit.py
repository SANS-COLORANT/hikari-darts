"""Boîte à outils des animations HIKARI DARTS (version 3, rendu Cycles).

Tout est construit par le code : matières, lumières de studio, titres 3D lettre par lettre, feux d'artifice,
étincelles, confettis, fonds animés, caméras. Les scènes à thème (hk_scenes.py) s'en servent.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30


def lin(r, g, b):
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return (f(r), f(g), f(b))


def hexc(h):
    h = h.lstrip('#')
    return lin(int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)


CYAN = hexc('39e6ff')
MAGENTA = hexc('ff3da8')
YELLOW = hexc('ffd23f')
GREEN = hexc('3dff8b')
RED = hexc('ff3b3b')
VIOLET = hexc('9b5cff')
ORANGE = hexc('ff8a1f')
BLUE = hexc('2f6bff')
WHITE = (1.0, 1.0, 1.0)
GOLD = (1.0, 0.71, 0.29)
CHROME = (0.93, 0.94, 0.97)


# ===================================================================================== animation
def fcurves(action):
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


def interp(idblock, mode='BEZIER', path=None, easing=None):
    ad = idblock.animation_data
    if ad and ad.action:
        for fc in fcurves(ad.action):
            if path is None or fc.data_path == path:
                for k in fc.keyframe_points:
                    k.interpolation = mode
                    if easing:
                        k.easing = easing


def key(obj, path, pts, mode='BEZIER', easing=None):
    for fr, v in pts:
        setattr(obj, path, v)
        obj.keyframe_insert(path, frame=fr)
    interp(obj, mode, path, easing)


def key_socket(tree_owner, sock, pts, mode='LINEAR'):
    for fr, v in pts:
        sock.default_value = v
        sock.keyframe_insert('default_value', frame=fr)
    interp(tree_owner.node_tree, mode)


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def active():
    return bpy.context.view_layer.objects.active


def empty(name, loc=(0, 0, 0), parent=None):
    e = link(bpy.data.objects.new(name, None))
    e.location = loc
    if parent:
        e.parent = parent
    return e


def hide_from_camera(o):
    o.visible_camera = False
    o.visible_shadow = False
    return o


def no_shadow(o):
    o.visible_shadow = False
    return o


# ===================================================================================== scène et rendu
def enable_gpu():
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
    except KeyError:
        return 'CPU'
    for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices:
                d.use = d.type == kind
            bpy.context.scene.cycles.device = 'GPU'
            return kind
    return 'CPU'


QUALITY = {'final': (1920, 1080, 40), 'apercu': (960, 540, 24), 'test': (640, 360, 12)}


def reset(frames, quality='final', world=(0.0, 0.0, 0.0), world_strength=1.0, caustics=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    w, h, spp = QUALITY[quality]
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.engine = 'CYCLES'
    sc['gpu'] = enable_gpu()
    cy = sc.cycles
    cy.samples = spp
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.05
    cy.use_denoising = True
    for attr, val in (('denoiser', 'OPTIX'), ('denoising_input_passes', 'RGB_ALBEDO_NORMAL')):
        try:
            setattr(cy, attr, val)
        except (TypeError, AttributeError):
            pass
    cy.max_bounces = 6
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 3
    cy.transmission_bounces = 6
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 8
    cy.caustics_reflective = caustics
    cy.caustics_refractive = caustics
    cy.blur_glossy = 1.0
    cy.sample_clamp_indirect = 8.0
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.film_transparent = False
    sc.render.use_persistent_data = True
    try:
        sc.view_settings.view_transform = 'AgX'
        for look in ('AgX - Punchy', 'Punchy', 'AgX - Medium High Contrast'):
            try:
                sc.view_settings.look = look
                break
            except TypeError:
                continue
    except TypeError:
        sc.view_settings.view_transform = 'Standard'
    wd = bpy.data.worlds.new('Monde')
    wd.use_nodes = True
    bg = wd.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (*world, 1)
    bg.inputs['Strength'].default_value = world_strength
    sc.world = wd
    random.seed(7)
    return sc


def camera(loc, target, lens=40, fstop=None):
    cd = bpy.data.cameras.new('Camera')
    cd.lens = lens
    cd.clip_end = 600
    cam = link(bpy.data.objects.new('Camera', cd))
    cam.location = loc
    tgt = empty('Visee', target)
    c = cam.constraints.new('TRACK_TO')
    c.target = tgt
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    bpy.context.scene.camera = cam
    if fstop:
        cd.dof.use_dof = True
        cd.dof.focus_object = tgt
        cd.dof.aperture_fstop = fstop
    return cam, tgt


def shake_pts(frame, base, amount=0.08, n=7, seed=5):
    rnd = random.Random(seed)
    pts = []
    for i in range(n):
        a = amount * (1 - i / n) ** 1.5
        pts.append((frame + i, (base[0] + rnd.uniform(-a, a), base[1] + rnd.uniform(-a, a) * 0.3,
                                base[2] + rnd.uniform(-a, a))))
    pts.append((frame + n, base))
    return pts


def fade_io(sc, end, fade_in=4, fade_out=10):
    vs = sc.view_settings
    for fr, v in ((1, -9.0), (1 + fade_in, 0.0), (end - fade_out, 0.0), (end, -9.0)):
        vs.exposure = v
        vs.keyframe_insert('exposure', frame=fr)
    interp(sc, 'LINEAR')


# ===================================================================================== matières
def mat(name, base=(0.8, 0.8, 0.8), metallic=0.0, rough=0.4, emit=None, emit_strength=0.0, coat=0.0,
        transmission=0.0, ior=1.45, aniso=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metallic
    b.inputs['Roughness'].default_value = rough
    b.inputs['IOR'].default_value = ior
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = spec
    if emit is not None:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = emit_strength
    if coat:
        b.inputs['Coat Weight'].default_value = coat
        b.inputs['Coat Roughness'].default_value = 0.05
    if transmission:
        b.inputs['Transmission Weight'].default_value = transmission
    if aniso and 'Anisotropic' in b.inputs:
        b.inputs['Anisotropic'].default_value = aniso
    return m


def gold(name='Or', rough=0.16):
    return mat(name, GOLD, metallic=1.0, rough=rough, coat=0.3)


def chrome(name='Chrome', rough=0.05):
    return mat(name, CHROME, metallic=1.0, rough=rough)


def not_a_lamp(m):
    """La matière brille mais n'est pas traitée comme une lampe (étincelles, anneaux, faisceaux) : rendu rapide."""
    for owner in (m, getattr(m, 'cycles', None)):
        try:
            owner.emission_sampling = 'NONE'
            return m
        except (AttributeError, TypeError):
            continue
    return m


def light_mat(name, color, strength=5.0, additive=False):
    """Matière lumineuse pure. Additive : invisible à 0, n'occulte rien (et n'est pas une lampe)."""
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
        not_a_lamp(m)
    else:
        nt.links.new(e.outputs[0], o.inputs['Surface'])
    return m


def emit_socket(m):
    for n in m.node_tree.nodes:
        if n.type == 'EMISSION':
            return n.inputs['Strength']
    for n in m.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n.inputs['Emission Strength']
    return None


def strength_keys(m, pts, mode='LINEAR'):
    key_socket(m, emit_socket(m), pts, mode)


def particle_fade_mat(name, color, strength=20.0, power=1.5, flicker=False):
    """Étincelle de particule : s'éteint avec l'âge de la particule (Particle Info)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    pi = nt.nodes.new('ShaderNodeParticleInfo')
    dv = nt.nodes.new('ShaderNodeMath')
    dv.operation = 'DIVIDE'
    nt.links.new(pi.outputs['Age'], dv.inputs[0])
    nt.links.new(pi.outputs['Lifetime'], dv.inputs[1])
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    inv.use_clamp = True
    nt.links.new(dv.outputs[0], inv.inputs[1])
    pw = nt.nodes.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.inputs[1].default_value = power
    nt.links.new(inv.outputs[0], pw.inputs[0])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = strength
    nt.links.new(pw.outputs[0], mul.inputs[0])
    out = mul.outputs[0]
    if flicker:                                     # scintillement (paillettes)
        wn = nt.nodes.new('ShaderNodeTexWhiteNoise')
        wn.noise_dimensions = '2D'
        cm = nt.nodes.new('ShaderNodeCombineXYZ')
        nt.links.new(pi.outputs['Index'], cm.inputs[0])
        nt.links.new(pi.outputs['Age'], cm.inputs[1])
        nt.links.new(cm.outputs[0], wn.inputs['Vector'])
        m2 = nt.nodes.new('ShaderNodeMath')
        m2.operation = 'MULTIPLY'
        nt.links.new(out, m2.inputs[0])
        nt.links.new(wn.outputs['Value'], m2.inputs[1])
        out = m2.outputs[0]
    nt.links.new(out, e.inputs['Strength'])
    nt.links.new(e.outputs[0], o.inputs['Surface'])
    return not_a_lamp(m)


# ===================================================================================== studio
def softbox(name, loc, rot, size, strength, color=(1, 1, 1)):
    """Panneau lumineux invisible à la caméra mais reflété (or, chrome, verre)."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc, rotation=[math.radians(a) for a in rot])
    p = active()
    p.name = name
    p.scale = (size[0], size[1], 1)
    p.data.materials.append(light_mat(name, color, strength))
    p.visible_camera = False
    p.visible_shadow = False
    return p


def area(name, loc, rot, energy, color=(1, 1, 1), size=2.0, shape='SQUARE'):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.color = color
    ld.shape = shape
    ld.size = size
    o = link(bpy.data.objects.new(name, ld))
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot]
    o.visible_camera = False
    return o


def point(name, loc, energy, color=(1, 1, 1), radius=0.2):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    o = link(bpy.data.objects.new(name, ld))
    o.location = loc
    o.visible_camera = False
    return o


def spot(name, loc, target, energy, color=(1, 1, 1), angle=30, blend=0.4, radius=0.1):
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.energy = energy
    ld.color = color
    ld.spot_size = math.radians(angle)
    ld.spot_blend = blend
    ld.shadow_soft_size = radius
    o = link(bpy.data.objects.new(name, ld))
    o.location = loc
    o.visible_camera = False
    c = o.constraints.new('TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    return o


def title_studio(center, dist=6.0, warm=False, accent=MAGENTA, accent2=CYAN, strength=6.0):
    """Studio de reflets autour d'un titre qui regarde vers -Y : grande boîte au-dessus (haut des lettres
    clair), bandes colorées sur les côtés, sol sombre (bas des lettres foncé) = look des logos d'arcade."""
    x, y, z = center
    top = (1.0, 0.86, 0.62) if warm else (0.9, 0.95, 1.0)
    softbox('BoiteHaut', (x, y - dist, z + dist * 0.9), (-45, 0, 0), (dist * 2.6, dist * 0.7), strength, top)
    softbox('BandeG', (x - dist * 1.1, y - dist * 0.6, z), (90, 0, -60), (dist * 0.35, dist * 1.6), strength * 0.8, accent2)
    softbox('BandeD', (x + dist * 1.1, y - dist * 0.6, z), (90, 0, 60), (dist * 0.35, dist * 1.6), strength * 0.8, accent)
    softbox('Horizon', (x, y - dist * 1.2, z - dist * 0.12), (90, 0, 0), (dist * 3, dist * 0.04), strength * 1.4, top)
    area('CleTitre', (x - 2, y - dist, z + 3), (60, 0, -15), 600, top, 4)


def glint_bar(center, start, end, dist=5.0, strength=60.0):
    """Barre de lumière (invisible à la caméra) qui balaie le titre : l'éclat se déplace sur les lettres."""
    x, y, z = center
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(x - dist * 1.5, y - dist, z + dist * 0.3),
                                     rotation=(math.radians(80), 0, math.radians(-25)))
    p = active()
    p.name = 'Eclat'
    p.scale = (0.25, dist * 2, 1)
    m = light_mat('Eclat', (1, 1, 1), 0.0)
    p.data.materials.append(m)
    p.visible_camera = False
    p.visible_shadow = False
    p.visible_diffuse = False
    key(p, 'location', [(start, (x - dist * 1.5, y - dist, z + dist * 0.3)), (end, (x + dist * 1.5, y - dist, z + dist * 0.3))],
        'LINEAR')
    strength_keys(m, [(start - 1, 0.0), (start, strength), (end, strength), (end + 1, 0.0)])
    return p


# ===================================================================================== titres 3D
def font_path(name='Saira-BlackItalic.ttf'):
    for d in (HERE, os.getcwd()):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


def _text_mesh(body, size, extrude, bevel, bevel_res=5, fill=True, offset=0.0, font='Saira-BlackItalic.ttf'):
    cu = bpy.data.curves.new('tmp', 'FONT')
    cu.body = body
    fp = font_path(font)
    if fp:
        cu.font = bpy.data.fonts.load(fp, check_existing=True)
    cu.align_x, cu.align_y = 'CENTER', 'CENTER'
    cu.size = size
    cu.space_line = 0.92
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = bevel_res
    cu.offset = offset
    if not fill:
        cu.fill_mode = 'NONE'
    o = link(bpy.data.objects.new('tmp', cu))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(cu)
    return me


def _components(me):
    """Découpe un maillage en morceaux connectés (les lettres)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur.index)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        parts.append(comp)
    out = []
    for comp in parts:
        sub = bm.copy()
        keep = set(comp)
        bmesh.ops.delete(sub, geom=[v for v in sub.verts if v.index not in keep], context='VERTS')
        nm = bpy.data.meshes.new('lettre')
        sub.to_mesh(nm)
        sub.free()
        out.append(nm)
    bm.free()
    return out


class Title:
    """Titre 3D en lettres séparées : face avant (matière 0) et biseaux/côtés (matière 1), contour néon.
    Le titre regarde vers -Y ; root porte la position, chaque lettre est animable."""

    def __init__(self, body, center, max_w=7.0, size=1.6, face=None, side=None, neon=None, neon_strength=6.0,
                 extrude=0.28, bevel=0.06, depth_letter_gap=0.0):
        self.root = empty('Titre', center)
        self.root.rotation_euler = (math.radians(90), 0, 0)
        me = _text_mesh(body, size, extrude, bevel)
        xs = [v.co.x for v in me.vertices]
        width = max(xs) - min(xs)
        k = max_w / max(width, 0.01)
        self.scale = k
        self.face = face or gold('OrFace', 0.12)
        self.side = side or gold('OrCote', 0.25)
        self.neon_mat = light_mat('Neon', neon, neon_strength) if neon else None
        self.letters = []
        parts = _components(me)
        bpy.data.meshes.remove(me)
        groups = {}
        for nm in parts:                            # regroupe les morceaux d'une même lettre (accents, points)
            xs = [v.co.x for v in nm.vertices]
            ys = [v.co.y for v in nm.vertices]
            cx = (min(xs) + max(xs)) / 2
            cy = (min(ys) + max(ys)) / 2
            span = max(xs) - min(xs)
            placed = False
            for g in groups.values():
                if abs(g['cx'] - cx) < max(span, g['span']) * 0.45 and abs(g['cy'] - cy) < size * 0.9:
                    g['meshes'].append(nm)
                    placed = True
                    break
            if not placed:
                groups[len(groups)] = {'cx': cx, 'cy': cy, 'span': span, 'meshes': [nm]}
        order = sorted(groups.values(), key=lambda g: (-round(g['cy'] / size), g['cx']))
        for i, g in enumerate(order):
            bm = bmesh.new()
            for nm in g['meshes']:
                bm.from_mesh(nm)
                bpy.data.meshes.remove(nm)
            xs = [v.co.x for v in bm.verts]
            ys = [v.co.y for v in bm.verts]
            zs = [v.co.z for v in bm.verts]
            c = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2))
            for v in bm.verts:
                v.co -= c
            bm.normal_update()
            for f in bm.faces:
                f.material_index = 0 if f.normal.z > 0.6 else 1
                f.smooth = f.material_index == 1
            nm = bpy.data.meshes.new(f'Lettre{i}')
            bm.to_mesh(nm)
            bm.free()
            nm.materials.append(self.face)
            nm.materials.append(self.side)
            ob = link(bpy.data.objects.new(f'Lettre{i}', nm))
            ob.parent = self.root
            ob.location = c * k
            ob.scale = (k, k, k)
            self.letters.append(ob)
        if neon:                                    # contour en tube néon, une seule pièce derrière
            line = _text_mesh(body, size, 0.0, 0.028, 3, fill=False, offset=0.07)
            lo = link(bpy.data.objects.new('Contour', line))
            line.materials.append(self.neon_mat)
            lo.parent = self.root
            lo.scale = (k, k, k)
            lo.location = (0, 0, -0.12 * k)
            self.outline = lo
        else:
            self.outline = None

    def width(self):
        xs = [l.location.x for l in self.letters]
        return max(xs) - min(xs)

    def fly_in(self, start, stagger=2, dur=10, frm=(0, 0, 9.0), spin=(0, 0, 0), overshoot=1.12, seed=1,
               order=None, scatter=0.0, from_point=None):
        """Chaque lettre arrive de « frm » (repère du titre : +Z = vers la caméra) avec rotation, puis se pose."""
        rnd = random.Random(seed)
        idx = list(range(len(self.letters)))
        if order == 'center':
            mid = (len(idx) - 1) / 2
            idx.sort(key=lambda i: abs(i - mid))
        elif order == 'random':
            rnd.shuffle(idx)
        for n, i in enumerate(idx):
            L = self.letters[i]
            home = tuple(L.location)
            f0 = start + n * stagger
            if from_point is not None:              # toutes les lettres jaillissent d'un même point (repère du titre)
                off = (from_point[0] - home[0], from_point[1] - home[1], from_point[2] - home[2])
            else:
                off = (frm[0] + rnd.uniform(-scatter, scatter), frm[1] + rnd.uniform(-scatter, scatter), frm[2])
            key(L, 'location', [(f0, (home[0] + off[0], home[1] + off[1], home[2] + off[2])), (f0 + dur, home)],
                'BEZIER')
            key(L, 'rotation_euler', [(f0, tuple(math.radians(a) * (1 if n % 2 else -1) for a in spin)), (f0 + dur, (0, 0, 0))],
                'BEZIER')
            s = L.scale[0]
            key(L, 'scale', [(f0 - 1, (0, 0, 0)), (f0, (s, s, s)), (f0 + dur, (s * overshoot,) * 3),
                             (f0 + dur + 4, (s, s, s))], 'BEZIER')
        return start + (len(idx) - 1) * stagger + dur

    def slam(self, hit, from_scale=3.0, settle=8):
        s = self.root.scale[0]
        key(self.root, 'scale', [(hit - 7, (0, 0, 0)), (hit - 6, (from_scale,) * 3), (hit, (0.9,) * 3), (hit + settle, (1.0,) * 3)])

    def bounce_letters(self, start, every=3, height=0.35):
        for i, L in enumerate(self.letters):
            home = tuple(L.location)
            f = start + i * every
            key(L, 'location', [(f, home), (f + 4, (home[0], home[1] + height, home[2])), (f + 9, home)], 'BEZIER')

    def drift(self, start, end, scale_to=1.06):
        key(self.root, 'scale', [(start, (1, 1, 1)), (end, (scale_to,) * 3)], 'LINEAR')

    def neon_keys(self, pts):
        if self.neon_mat:
            strength_keys(self.neon_mat, pts)
        if self.outline:
            key(self.outline, 'scale', [(pts[0][0] - 1, (0, 0, 0)), (pts[0][0], (self.scale,) * 3)], 'CONSTANT')


# ===================================================================================== objets
def make_dart(name, flight_col, metal='steel', glow=1.5):
    """Fléchette (pointe vers +Y local), pointe acier, fût tungstène moleté, tige, ailettes lumineuses."""
    root = empty(name)
    steel = mat(name + 'Acier', (0.82, 0.83, 0.86), metallic=1.0, rough=0.15)
    barrel = gold(name + 'Fut', 0.22) if metal == 'gold' else mat(name + 'Fut', (0.5, 0.51, 0.55), metallic=1.0, rough=0.3)
    dark = mat(name + 'Grip', (0.03, 0.03, 0.035), metallic=0.9, rough=0.35)
    shaft = mat(name + 'Tige', flight_col, metallic=1.0, rough=0.2)
    flight = mat(name + 'Ailette', tuple(c * 0.5 for c in flight_col), rough=0.25, emit=flight_col, emit_strength=glow,
                 transmission=0.0)

    def cyl(r, depth, y, m, verts=32):
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=(0, y, 0),
                                            rotation=(math.radians(90), 0, 0))
        o = active()
        o.data.materials.append(m)
        o.parent = root
        bpy.ops.object.shade_smooth()
        return o

    bpy.ops.mesh.primitive_cone_add(radius1=0.014, radius2=0.002, depth=0.06, vertices=16, location=(0, -0.03, 0),
                                    rotation=(math.radians(-90), 0, 0))
    t = active()
    t.data.materials.append(steel)
    t.parent = root
    cyl(0.014, 0.30, -0.21, steel, 16)
    cyl(0.05, 0.46, -0.59, barrel, 48)
    for k in range(7):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.05, minor_radius=0.007, major_segments=48, minor_segments=8,
                                         location=(0, -0.43 - k * 0.048, 0), rotation=(math.radians(90), 0, 0))
        g = active()
        g.data.materials.append(dark)
        g.parent = root
    cyl(0.021, 0.38, -1.01, shaft, 24)
    for k, rot in enumerate((0, 90)):
        bm = bmesh.new()
        prof = [(0.0, -1.03), (0.08, -1.08), (0.19, -1.28), (0.18, -1.46), (0.0, -1.40)]
        a = [bm.verts.new((x, y, 0)) for x, y in prof]
        bm.faces.new(a)
        b = [bm.verts.new((-x, y, 0)) for x, y in prof]
        bm.faces.new(list(reversed(b)))
        me = bpy.data.meshes.new(name + f'Ail{k}')
        bm.to_mesh(me)
        bm.free()
        o = link(bpy.data.objects.new(name + f'Ail{k}', me))
        o.data.materials.append(flight)
        o.rotation_euler = (0, math.radians(rot), 0)
        o.parent = root
        sol = o.modifiers.new('ep', 'SOLIDIFY')
        sol.thickness = 0.006
    return root


def look_rot(direction):
    """Rotation d'un objet dont l'axe +Y doit pointer vers « direction »."""
    return Vector(direction).normalized().to_track_quat('Y', 'Z').to_euler()


def coin_mesh(name, r=0.5, depth=0.08):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=48, location=(0, 0, -200))
    c = active()
    c.name = name
    bev = c.modifiers.new('b', 'BEVEL')
    bev.width = depth * 0.3
    bev.segments = 3
    bpy.ops.object.shade_smooth()
    return c


# ===================================================================================== particules
def source_coll(name):
    """Collection d'objets modèles : liée à la scène mais exclue du rendu direct (seulement instanciée)."""
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    return coll


def exclude(coll):
    lc = bpy.context.view_layer.layer_collection.children.get(coll.name)
    if lc:
        lc.exclude = True
    return coll


def _instances(name, colors, strength, size_obj=1.0, shape='ico', power=1.5, flicker=False):
    coll = source_coll(name)
    for i, col in enumerate(colors):
        if shape == 'ico':
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=size_obj, location=(0, 0, -300))
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=size_obj, location=(0, 0, -300))
        o = active()
        o.name = f'{name}{i}'
        o.data.materials.append(particle_fade_mat(f'{name}M{i}', col, strength, power, flicker))
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    return exclude(coll)


def _emitter(name, loc, radius=0.08):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=loc)
    em = active()
    em.name = name
    return em


def _psys(em, name, count, f0, f1, life, coll, size, size_rand=0.5, seed=1):
    mod = em.modifiers.new(name, 'PARTICLE_SYSTEM')
    ps = mod.particle_system.settings
    ps.count = count
    ps.frame_start, ps.frame_end = f0, f1
    ps.lifetime = life
    ps.lifetime_random = 0.4
    ps.render_type = 'COLLECTION'
    ps.instance_collection = coll
    ps.use_collection_pick_random = True
    ps.particle_size = size
    ps.size_random = size_rand
    mod.particle_system.seed = seed
    em.show_instancer_for_render = False
    em.show_instancer_for_viewport = False
    return ps


def firework(loc, frame, colors, count=600, speed=7.0, life=48, gravity=0.18, drag=0.55, size=0.045, seed=1,
             strength=40.0, light=3000.0, flicker=True):
    """Bouquet de feu d'artifice : coquille d'étincelles qui ralentit, retombe et s'éteint (+ éclair)."""
    coll = _instances(f'Feu{seed}', colors, strength, flicker=flicker)
    em = _emitter(f'Bouquet{seed}', loc, 0.1)
    ps = _psys(em, 'feu', count, frame, frame + 1, life, coll, size, 0.4, seed)
    ps.emit_from = 'FACE'
    ps.normal_factor = speed
    ps.factor_random = speed * 0.12
    ps.drag_factor = drag
    ps.effector_weights.gravity = gravity
    if light:
        p = point(f'Flash{seed}', loc, 0.0, colors[0], 0.5)
        key(p.data, 'energy', [(frame - 1, 0.0), (frame, light), (frame + 14, light * 0.2), (frame + 30, 0.0)], 'LINEAR')
    return em


def spark_burst(loc, frame, colors, count=300, speed=9.0, life=20, gravity=0.6, size=0.03, seed=3, strength=30.0,
                frames=2):
    coll = _instances(f'Etinc{seed}', colors, strength)
    em = _emitter(f'Burst{seed}', loc, 0.15)
    ps = _psys(em, 'etinc', count, frame, frame + frames, life, coll, size, 0.6, seed)
    ps.emit_from = 'FACE'
    ps.normal_factor = speed
    ps.factor_random = speed * 0.5
    ps.drag_factor = 0.2
    ps.effector_weights.gravity = gravity
    return em


def trail(parent, f0, f1, colors, rate=45, life=12, size=0.035, seed=8, strength=25.0, offset=(0, -1.2, 0), spread=0.3):
    """Traînée d'étincelles qui suit un objet (comète)."""
    coll = _instances(f'Trainee{seed}', colors, strength)
    em = _emitter(f'Queue{seed}', (0, 0, 0), 0.06)
    em.parent = parent
    em.location = offset
    ps = _psys(em, 'queue', int(rate * (f1 - f0)), f0, f1, life, coll, size, 0.6, seed)
    ps.emit_from = 'VOLUME'
    ps.normal_factor = 0.0
    ps.factor_random = spread
    ps.effector_weights.gravity = 0.15
    ps.use_emit_random = True
    return em


def rain_from_plane(name, inst_coll, f0, f1, count, loc, size_xy, life, down=1.0, gravity=0.3, size=0.1, spin=6.0, seed=1,
                    size_rand=0.4):
    """Pluie d'objets (confettis, pièces, pétales) depuis un plan au-dessus."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    em = active()
    em.name = name
    em.scale = (size_xy[0], size_xy[1], 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = em.modifiers.new(name, 'PARTICLE_SYSTEM')
    ps = mod.particle_system.settings
    ps.count = count
    ps.frame_start, ps.frame_end = f0, f1
    ps.lifetime = life
    ps.emit_from = 'FACE'
    ps.normal_factor = 0.0
    ps.object_align_factor = (0, 0, -down)
    ps.factor_random = 0.6
    ps.effector_weights.gravity = gravity
    ps.drag_factor = 0.3
    ps.render_type = 'COLLECTION'
    ps.instance_collection = inst_coll
    ps.use_collection_pick_random = True
    ps.particle_size = size
    ps.size_random = size_rand
    ps.use_rotations = True
    ps.rotation_mode = 'NONE'
    ps.rotation_factor_random = 1.0
    ps.angular_velocity_mode = 'RAND'
    ps.angular_velocity_factor = spin
    mod.particle_system.seed = seed
    em.show_instancer_for_render = False
    em.show_instancer_for_viewport = False
    return em


def confetti_coll(name='Confettis', colors=(YELLOW, CYAN, MAGENTA, GREEN, WHITE)):
    coll = source_coll(name)
    for i, col in enumerate(colors):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -300))
        o = active()
        o.scale = (1.0, 0.42, 1.0)
        bpy.ops.object.transform_apply(scale=True)
        o.data.materials.append(mat(f'{name}{i}', col, metallic=0.6, rough=0.3, emit=col, emit_strength=0.6))
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    return exclude(coll)


def coin_coll(name='Pieces'):
    coll = source_coll(name)
    c = coin_mesh(name + 'P', 1.0, 0.16)
    c.data.materials.append(mat(name + 'Or', GOLD, metallic=1.0, rough=0.18, emit=GOLD, emit_strength=0.15))
    for cc in c.users_collection:
        cc.objects.unlink(c)
    coll.objects.link(c)
    return exclude(coll)


# ===================================================================================== fonds
def sunburst(name, loc, radius, colors, rays=16, spin_deg=40, frames=(1, 150), strength=3.0, rot=(90, 0, 0),
             softness=0.25):
    """Disque de rayons alternés qui tourne (fond d'arcade). Couleurs : (rayon A, rayon B)."""
    bpy.ops.mesh.primitive_circle_add(vertices=128, radius=radius, fill_type='TRIFAN', location=loc,
                                      rotation=[math.radians(a) for a in rot])
    d = active()
    d.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    at = nt.nodes.new('ShaderNodeMath')
    at.operation = 'ARCTAN2'
    nt.links.new(sep.outputs['Y'], at.inputs[0])
    nt.links.new(sep.outputs['X'], at.inputs[1])
    ang = nt.nodes.new('ShaderNodeValue')
    ang.name = 'Angle'
    ang.outputs[0].default_value = 0.0
    add = nt.nodes.new('ShaderNodeMath')
    add.operation = 'ADD'
    nt.links.new(at.outputs[0], add.inputs[0])
    nt.links.new(ang.outputs[0], add.inputs[1])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = rays / 2.0
    nt.links.new(add.outputs[0], mul.inputs[0])
    sn = nt.nodes.new('ShaderNodeMath')
    sn.operation = 'SINE'
    nt.links.new(mul.outputs[0], sn.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = -softness
    mr.inputs['From Max'].default_value = softness
    nt.links.new(sn.outputs[0], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*colors[0], 1)
    mix.inputs['B'].default_value = (*colors[1], 1)
    nt.links.new(mr.outputs['Result'], mix.inputs['Factor'])
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], ln.inputs[0])
    fall = nt.nodes.new('ShaderNodeMapRange')
    fall.inputs['From Min'].default_value = radius
    fall.inputs['From Max'].default_value = 0.0
    nt.links.new(ln.outputs['Value'], fall.inputs['Value'])
    pw = nt.nodes.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 1.6
    nt.links.new(fall.outputs['Result'], pw.inputs[0])
    st = nt.nodes.new('ShaderNodeValue')
    st.name = 'Force'
    st.outputs[0].default_value = strength
    m2 = nt.nodes.new('ShaderNodeMath')
    m2.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], m2.inputs[0])
    nt.links.new(st.outputs[0], m2.inputs[1])
    e = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(mix.outputs['Result'], e.inputs['Color'])
    nt.links.new(m2.outputs[0], e.inputs['Strength'])
    nt.links.new(e.outputs[0], o.inputs['Surface'])
    d.data.materials.append(m)
    node = nt.nodes['Angle']
    for fr, v in ((frames[0], 0.0), (frames[1], math.radians(spin_deg))):
        node.outputs[0].default_value = v
        node.outputs[0].keyframe_insert('default_value', frame=fr)
    interp(nt, 'LINEAR')
    no_shadow(d)
    d.visible_diffuse = False
    d.visible_glossy = True
    return d, m


def value_keys(m, node_name, pts, mode='LINEAR'):
    node = m.node_tree.nodes[node_name]
    for fr, v in pts:
        node.outputs[0].default_value = v
        node.outputs[0].keyframe_insert('default_value', frame=fr)
    interp(m.node_tree, mode)


def sky_world(top, horizon, bottom=(0, 0, 0), stars=0.0, strength=1.0, light_strength=0.15):
    """Ciel en dégradé (vu par la caméra) avec étoiles ; éclaire peu la scène (light_strength)."""
    w = bpy.context.scene.world
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*bottom, 1)
    cr.elements[1].position = 0.6
    cr.elements[1].color = (*top, 1)
    hz = cr.elements.new(0.06)
    hz.color = (*horizon, 1)
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = -0.05
    mr.inputs['From Max'].default_value = 1.0
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    col = ramp.outputs['Color']
    if stars:
        vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vor.inputs['Scale'].default_value = 220.0
        nt.links.new(tc.outputs['Generated'], vor.inputs['Vector'])
        thr = nt.nodes.new('ShaderNodeMapRange')
        thr.inputs['From Min'].default_value = 0.06
        thr.inputs['From Max'].default_value = 0.0
        nt.links.new(vor.outputs['Distance'], thr.inputs['Value'])
        pw = nt.nodes.new('ShaderNodeMath')
        pw.operation = 'POWER'
        pw.inputs[1].default_value = 8.0
        nt.links.new(thr.outputs['Result'], pw.inputs[0])
        sm = nt.nodes.new('ShaderNodeMath')
        sm.operation = 'MULTIPLY'
        sm.inputs[1].default_value = stars
        nt.links.new(pw.outputs[0], sm.inputs[0])
        mz = nt.nodes.new('ShaderNodeMapRange')
        mz.inputs['From Min'].default_value = 0.05
        mz.inputs['From Max'].default_value = 0.4
        nt.links.new(sep.outputs['Z'], mz.inputs['Value'])
        sm2 = nt.nodes.new('ShaderNodeMath')
        sm2.operation = 'MULTIPLY'
        nt.links.new(sm.outputs[0], sm2.inputs[0])
        nt.links.new(mz.outputs['Result'], sm2.inputs[1])
        addc = nt.nodes.new('ShaderNodeMix')
        addc.data_type = 'RGBA'
        addc.blend_type = 'ADD'
        nt.links.new(sm2.outputs[0], addc.inputs['Factor'])
        nt.links.new(col, addc.inputs['A'])
        addc.inputs['B'].default_value = (1, 1, 1, 1)
        col = addc.outputs['Result']
    bg_cam = nt.nodes.new('ShaderNodeBackground')
    nt.links.new(col, bg_cam.inputs['Color'])
    bg_cam.inputs['Strength'].default_value = strength
    bg_light = nt.nodes.new('ShaderNodeBackground')
    nt.links.new(ramp.outputs['Color'], bg_light.inputs['Color'])
    bg_light.inputs['Strength'].default_value = light_strength
    lp = nt.nodes.new('ShaderNodeLightPath')
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs['Fac'])
    nt.links.new(bg_light.outputs[0], mx.inputs[1])
    nt.links.new(bg_cam.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
    return w


def ring(name, color, loc, start, end, r0=0.2, r1=8.0, thick=0.03, strength=8.0, rot=(90, 0, 0), soft=0.6):
    """Onde de choc : cercle lumineux d'épaisseur constante qui grandit (dessiné par la matière d'un disque)."""
    bpy.ops.mesh.primitive_plane_add(size=2.0 * (r1 + thick * 4), location=loc, rotation=[math.radians(a) for a in rot])
    p = no_shadow(active())
    p.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], ln.inputs[0])
    rv = nt.nodes.new('ShaderNodeValue')
    rv.name = 'Rayon'
    sub = nt.nodes.new('ShaderNodeMath')
    sub.operation = 'SUBTRACT'
    nt.links.new(ln.outputs['Value'], sub.inputs[0])
    nt.links.new(rv.outputs[0], sub.inputs[1])
    dv = nt.nodes.new('ShaderNodeMath')
    dv.operation = 'DIVIDE'
    dv.inputs[1].default_value = thick
    nt.links.new(sub.outputs[0], dv.inputs[0])
    sq = nt.nodes.new('ShaderNodeMath')
    sq.operation = 'MULTIPLY'
    nt.links.new(dv.outputs[0], sq.inputs[0])
    nt.links.new(dv.outputs[0], sq.inputs[1])
    ng = nt.nodes.new('ShaderNodeMath')
    ng.operation = 'MULTIPLY'
    ng.inputs[1].default_value = -1.0 / soft
    nt.links.new(sq.outputs[0], ng.inputs[0])
    ex = nt.nodes.new('ShaderNodeMath')
    ex.operation = 'EXPONENT'
    nt.links.new(ng.outputs[0], ex.inputs[0])
    fv = nt.nodes.new('ShaderNodeValue')
    fv.name = 'Force'
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(ex.outputs[0], mul.inputs[0])
    nt.links.new(fv.outputs[0], mul.inputs[1])
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    nt.links.new(mul.outputs[0], e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(e.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], o.inputs['Surface'])
    not_a_lamp(m)
    p.data.materials.append(m)
    p.visible_diffuse = False
    p.visible_glossy = False
    for nm, pts in (('Rayon', [(start, r0), (end, r1)]), ('Force', [(start - 1, 0.0), (start, strength), (end, 0.0)])):
        node = nt.nodes[nm]
        for fr, v in pts:
            node.outputs[0].default_value = v
            node.outputs[0].keyframe_insert('default_value', frame=fr)
    for fc in fcurves(nt.animation_data.action):
        for k in fc.keyframe_points:
            k.interpolation = 'BEZIER' if 'Rayon' in fc.data_path else 'LINEAR'
            if 'Rayon' in fc.data_path:
                k.easing = 'EASE_OUT'
    key(p, 'scale', [(start - 1, (0, 0, 0)), (start, (1, 1, 1)), (end, (1, 1, 1)), (end + 1, (0, 0, 0))], 'CONSTANT')
    return p


def flash_sphere(loc, frame, color=(1, 1, 1), r=3.0, strength=4.0, dur=5):
    """Boule de lumière qui gonfle et s'éteint (explosion, impact)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0, location=loc)
    s = no_shadow(active())
    m = light_mat('Eclair', color, 0.0, additive=True)
    s.data.materials.append(m)
    key(s, 'scale', [(frame - 1, (0.01,) * 3), (frame, (r * 0.3,) * 3), (frame + dur, (r,) * 3), (frame + dur + 1, (0, 0, 0))],
        'BEZIER')
    strength_keys(m, [(frame - 1, 0.0), (frame, strength), (frame + dur, 0.0)])
    return s


def light_beam(name, loc, direction, length, radius, color, strength=2.0):
    """Faisceau de lumière (cône additif dégradé) : rayons de projecteurs, colonnes de lumière."""
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=radius, radius2=radius * 0.08, depth=length, end_fill_type='NOTHING',
                                    location=(0, 0, 0))
    c = no_shadow(active())
    c.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.6
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs['Facing'], inv.inputs[1])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(sep.outputs['Z'], mul.inputs[0])
    nt.links.new(inv.outputs[0], mul.inputs[1])
    st = nt.nodes.new('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    st.inputs[1].default_value = strength
    st.name = 'Force'
    nt.links.new(mul.outputs[0], st.inputs[0])
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    nt.links.new(st.outputs[0], e.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(e.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], o.inputs['Surface'])
    not_a_lamp(m)
    c.data.materials.append(m)
    # cône : base (grande) en bas -Z, pointe en haut ; on place la pointe sur loc et on oriente la base vers direction
    root = empty(name + 'Pivot', loc)
    c.parent = root
    c.location = (0, 0, -length / 2)
    root.rotation_euler = Vector(direction).normalized().to_track_quat('-Z', 'Y').to_euler()
    c.visible_diffuse = False
    c.visible_glossy = False
    return root, m


def city(y=60, x_span=140, seed=3, colors=(CYAN, MAGENTA, YELLOW), base_z=-4.0):
    """Silhouette de ville au loin avec fenêtres allumées."""
    rnd = random.Random(seed)
    m = bpy.data.materials.new('Ville')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (0.004, 0.004, 0.01, 1)
    b.inputs['Roughness'].default_value = 0.6
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sp = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sp.inputs[0])
    xz = nt.nodes.new('ShaderNodeVectorMath')            # x + y (façades avant et côtés) en abscisse, z en ordonnée
    xz.operation = 'ADD'
    cx = nt.nodes.new('ShaderNodeCombineXYZ')
    cy = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(sp.outputs['X'], cx.inputs['X'])
    nt.links.new(sp.outputs['Z'], cx.inputs['Y'])
    nt.links.new(sp.outputs['Y'], cy.inputs['X'])
    nt.links.new(cx.outputs[0], xz.inputs[0])
    nt.links.new(cy.outputs[0], xz.inputs[1])
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 1.0, 1.0)
    nt.links.new(xz.outputs[0], mp.inputs['Vector'])
    br = nt.nodes.new('ShaderNodeTexBrick')
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = 0.35
    br.inputs['Brick Width'].default_value = 1.3
    br.inputs['Row Height'].default_value = 1.6
    br.offset = 0.0
    br.inputs['Color1'].default_value = (1, 1, 1, 1)
    br.inputs['Color2'].default_value = (0, 0, 0, 1)
    nt.links.new(mp.outputs['Vector'], br.inputs['Vector'])
    wn = nt.nodes.new('ShaderNodeTexWhiteNoise')
    wn.noise_dimensions = '3D'
    sn = nt.nodes.new('ShaderNodeVectorMath')
    sn.operation = 'SNAP'
    sn.inputs[1].default_value = (1.3, 1.6, 1.0)
    nt.links.new(mp.outputs['Vector'], sn.inputs[0])
    nt.links.new(sn.outputs[0], wn.inputs['Vector'])
    gt = nt.nodes.new('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = 0.62
    nt.links.new(wn.outputs['Value'], gt.inputs[0])
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(br.outputs['Fac'], inv.inputs[1])
    win = nt.nodes.new('ShaderNodeMath')
    win.operation = 'MULTIPLY'
    nt.links.new(gt.outputs[0], win.inputs[0])
    nt.links.new(inv.outputs[0], win.inputs[1])
    st = nt.nodes.new('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    st.inputs[1].default_value = 2.5
    nt.links.new(win.outputs[0], st.inputs[0])
    nt.links.new(st.outputs[0], b.inputs['Emission Strength'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*colors[0], 1)
    ramp.color_ramp.elements[1].color = (*YELLOW, 1)
    mid = ramp.color_ramp.elements.new(0.5)
    mid.color = (*colors[1], 1)
    wn2 = nt.nodes.new('ShaderNodeTexWhiteNoise')
    nt.links.new(sn.outputs[0], wn2.inputs['Vector'])
    nt.links.new(wn2.outputs['Value'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Emission Color'])
    x = -x_span / 2
    bm = bmesh.new()
    while x < x_span / 2:
        w = rnd.uniform(2.5, 6.0)
        h = rnd.uniform(4, 22) * (1.4 if rnd.random() < 0.12 else 1.0)
        d = rnd.uniform(2.0, 5.0)
        yy = y + rnd.uniform(-6, 10)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(
            Vector((x + w / 2, yy, base_z + h / 2)), None, Vector((w, d, h))))
        x += w + rnd.uniform(0.2, 1.2)
    me = bpy.data.meshes.new('Ville')
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new('Ville', me))
    o.data.materials.append(m)
    return o


def searchlight(name, base, color, f0, f1, sweep=(-30, 30), tilt=(65, 80), length=60, radius=3.0, strength=0.8, phase=0.0):
    """Projecteur de spectacle : faisceau qui balaie le ciel d'un côté à l'autre."""
    root, m = light_beam(name, base, (0, 0.3, 1), length, radius, color, strength)
    pts = []
    n = 6
    for i in range(n + 1):
        t = i / n
        a = math.radians(sweep[0] + (sweep[1] - sweep[0]) * (0.5 - 0.5 * math.cos(math.pi * (t * 2 + phase))))
        el = math.radians(tilt[0] + (tilt[1] - tilt[0]) * t)
        d = Vector((math.sin(a) * math.cos(el), math.cos(a) * math.cos(el) * 0.4, math.sin(el)))
        pts.append((round(f0 + (f1 - f0) * t), tuple(d.normalized().to_track_quat('-Z', 'Y').to_euler())))
    key(root, 'rotation_euler', pts, 'BEZIER')
    return root


# ===================================================================================== sortie
def set_frames_output(sc, folder):
    """Images JPEG numérotées, sans écraser : relancer la commande reprend là où le rendu s'était arrêté."""
    os.makedirs(folder, exist_ok=True)
    im = sc.render.image_settings
    try:
        im.media_type = 'IMAGE'
    except (AttributeError, TypeError):
        pass
    im.file_format = 'JPEG'
    im.quality = 95
    im.color_mode = 'RGB'
    sc.render.use_overwrite = False
    sc.render.use_placeholder = True
    sc.render.use_file_extension = True
    sc.render.filepath = os.path.join(folder, '')
