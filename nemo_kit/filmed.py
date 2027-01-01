"""Une compo posée « par sa caméra » : Blender la filme pour de bon, avec sa caméra, ses lumières, son décor et son moteur, et l'image obtenue se pose ici
sur un plan, sa « feuille ». C'est la précomposition d'After ; sans cela, les calques de la compo se mêlent à ceux d'ici, sous la caméra d'ici.
Le contenu reste celui de comp_layer.py, à l'heure de son dossier, mais dans son propre repère : son dossier est caché dans cette compo, et une scène à part le filme.
Dans la vue, film_vue.py dessine cette scène dans l'image de la feuille. Au rendu, film_rendu.py la calcule et la pose à la place de la feuille."""
import json
import sys
import bpy
from mathutils import Matrix
from . import comp_layer, comp_lien, decor_marques, dossier, film_effets, film_marques, folders, fusion_ordre, precomp, reperes
from .comp import drop_scene, size_units
from .film_marques import BARE, FILM, SHEET, _S, films, on
from .fusion_menage import empty
from .net import Net
from .precomp_opacite import BLOC, LOW
from .reperes import SHOT
from .units import T

NAME, SIGN = film_marques.PRISE, "ak_film_signe"        # la scène qui filme ; ce dont elle a été faite
stale = []                                              # à appeler quand l'image d'une feuille n'est plus à jour : la vue s'y inscrit


# ---------------------------------------------------------------- lecture
def needs(s):
    """Cette compo ne se comprend-elle que par sa propre caméra ? Sa caméra bouge ou regarde de biais, elle a des lumières, ou des objets en volume"""
    cam, lamps = comp_layer.left_out(s)
    deep = s.camera is not None and s.camera.data.type != "ORTHO"
    solid = lambda o: o.type in {"MESH", "CURVE", "SURFACE", "META", "FONT", "VOLUME", "CURVES", "POINTCLOUD"} and not precomp.inner(o) and (not o.get("ak_calque") or deep and (o.get("ak_3d") or o.get("ak_volume")))
    away = film_marques.shots(s)
    return cam or lamps or any(solid(o) and o not in away for o in s.objects)


# ---------------------------------------------------------------- la feuille
def _paper(name, img):
    """Matière d'un calque d'image. Au rendu, la feuille est pleine : c'est l'image filmée qui apporte ses trous"""
    from .footage import image_material
    m, t = image_material(name, img)
    nt, t.extension = m.node_tree, "EXTEND"
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    net = Net(nt, at=(-1000, -200))
    bare = net("ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name=BARE).outputs["Fac"]
    nt.links.new(net.math("MAXIMUM", t.outputs["Alpha"], bare), b.inputs["Alpha"])
    return m


def picture(p):
    return next((n.image for s in p.material_slots if s.material for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and n.image.name.startswith(NAME)), None)


def _burn(p):
    me, M, img = p.data, [s.material for s in p.material_slots if s.material], picture(p)
    bpy.data.objects.remove(p, do_unlink=True)
    for x, L in ((me, bpy.data.meshes), *((m, bpy.data.materials) for m in M), (img, bpy.data.images)):
        if x is not None and not x.users:
            L.remove(x)


def hold(scene, c, k, chain):
    """Tient la feuille d'une compo filmée à jour, ou l'enlève. chain : les contrôles au-dessus d'elle. Vrai si quelque chose a changé"""
    from .layers import plane_mesh
    p = k.get(SHEET)
    if not on(k):
        if p is None and SHEET not in k:
            return False
        if p is not None:
            _burn(p)
        if SHEET in k:
            del k[SHEET]
        c.hide_viewport = c.hide_render = False
        return True
    done = False
    if not (c.hide_viewport and c.hide_render):
        c.hide_viewport = c.hide_render = done = True
    if not k.get(BLOC):
        k[BLOC] = 1                                     # une image entière, par nature
    w, h = size_units(comp_layer.comp_of(k))
    f, size = comp_layer.ensure_frame(scene, k, c), [round(w, 4), round(h, 4)]
    if p is None or p.parent != k:
        img = bpy.data.images.new(NAME, 8, 8, alpha=True, float_buffer=True)
        img.colorspace_settings.name, img.alpha_mode, img.pixels = "Linear Rec.709", "PREMUL", [0.0] * 256
        p = bpy.data.objects.new(c.name + " – image", plane_mesh(NAME, w, h))
        p.data.materials.append(_paper(c.name + " – image", img))
        p[SHEET], p[LOW], k[SHEET] = 1, 1, p
        p.parent = k
        next(q for q in k.users_collection if q.name in bpy.data.collections or q == scene.collection).objects.link(p)
        T().prepare_opacity(p)
        done = True
    if p.matrix_parent_inverse != f.matrix_parent_inverse:
        p.matrix_parent_inverse = f.matrix_parent_inverse
        done = True
    if p.hide_select != (k.hide_select or c.ak_lock):
        p.hide_select = k.hide_select or c.ak_lock
    chain = [k, *chain]
    if list(p.get("ak_taille", ())) != size:
        p["ak_taille"] = size
        x, y = w / 2, h / 2
        for v, co in zip(p.data.vertices, ((-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0))):
            v.co = co
        p.data.update()
        done = True
    done |= precomp.inherit(p, chain, (scene.render.resolution_x, scene.render.resolution_y))
    if done:
        for f in stale:
            f()
    return done


# ---------------------------------------------------------------- passer d'un mode à l'autre
def turn(scene, k, state):
    """Pose la compo « par sa caméra », ou remet ses calques parmi ceux d'ici"""
    if bool(state) == (FILM in k) or comp_layer.comp_of(k) is None:
        return False
    c = precomp.folder(k, scene) or dossier.folder_any(k)
    f = comp_layer.ensure_frame(scene, k, c)
    if state:
        k[FILM], k["ak_bloc_avant"], k[BLOC] = 1, int(bool(k.get(BLOC))), 1
        for o in premiers(c):
            o.parent = None
            o.matrix_parent_inverse = Matrix()
    else:
        for o in [o for o in c.all_objects if o.type in {"CAMERA", "LIGHT"} and comp_layer.OF in o and nearest(c, k, o) == k]:
            bpy.data.objects.remove(o, do_unlink=True)
        del k[FILM]
        k[BLOC] = k.pop("ak_bloc_avant", 1)
        for o in premiers(c):
            if o.parent is None:
                o.parent, o.parent_type = k, "OBJECT"
                o.matrix_parent_inverse = f.matrix_parent_inverse
        if comp_layer.PLAN in k:
            A = comp_layer.scan(scene, k)
            k[comp_layer.PLAN] = comp_layer.mine(A)
            k[comp_layer.KNOWN] = [x.name for x in comp_layer.links(comp_layer.comp_of(k), A).values()]      # sa caméra n'a pas été retirée ici : elle n'y est plus, c'est tout
    for o in c.all_objects:
        if not precomp.inner(o):
            o["ak_fxs"] = "?"                           # opacité et effets : à refaire, ils ne viennent plus des mêmes dossiers
    precomp.rebuild(k)
    comp_layer.settle(scene)                            # enlève aussi le rognage au cadre, d'après ce que le contrôle en note : ne pas l'effacer avant
    folders.settle(scene)
    return True


def premiers(c):
    """Ce qui est rangé directement dans ce dossier, contrôles de ses sous-dossiers compris"""
    return [o for o in c.objects if LOW not in o and precomp.EDGE not in o and (o.parent is None or o.parent == precomp.ctl(c))]


def nearest(c, k, o):
    """Le contrôle de la compo filmée la plus proche autour de o, à partir du dossier c"""
    if o.name in c.objects:
        return k
    for q in c.children:
        x = precomp.ctl(q)
        r = nearest(q, x if x is not None and FILM in x else k, o)
        if r is not None:
            return r
    return None


# ---------------------------------------------------------------- la scène qui filme
def reglee(s):
    """Ce que la compo elle-même impose à l'image qu'on en filme, au-delà de ses calques"""
    r, e = s.render, s.eevee
    simple = lambda x: [str(getattr(x, p.identifier)) for p in x.bl_rna.properties if p.type in {"BOOLEAN", "INT", "FLOAT", "ENUM"} and not p.is_readonly and not getattr(p, "is_array", False)]
    return [s.name, s.camera.name if s.camera else "", s.world.name if s.world else "", r.engine, r.film_transparent, r.resolution_x, r.resolution_y, simple(e)]


def made(k, s, c):
    return json.dumps([sorted(o.session_uid for o in c.objects), [q.session_uid for q in c.children], *reglee(s), film_effets.signe(c)])


def eye(k, s, c):
    """Le reflet de la caméra de la compo, ou le reflet de ce reflet quand la compo est posée plusieurs étages plus bas"""
    def of(o):
        x = comp_lien.source(o)
        return x is not None and (x == s.camera or of(x))
    return next((o for o in c.all_objects if o.type == "CAMERA" and of(o)), None) if s.camera else None


def roll(k, name=None):
    """La scène qui filme cette compo ; name : celle d'un rendu, qui garde le moteur de la compo"""
    s, c = comp_layer.comp_of(k), dossier.folder_any(k)
    t = s.copy()
    t.name = name or f"{NAME} {c.name}"
    if t.animation_data:
        t.animation_data_clear()
    for q in [q for q in t.keys() if q.startswith("ak_")]:
        del t[q]
    if decor_marques.MARQUE in s:
        t[decor_marques.MARQUE] = s[decor_marques.MARQUE]       # ses objets passent entre les calques, ici aussi
    t.ak_rendus.clear()
    t.ak_dans = ""
    empty(t)
    t[SHOT], t[SIGN], t.background_set = k, made(k, s, c), None
    for o in c.objects:
        t.collection.objects.link(o)
    for q in c.children:
        t.collection.children.link(q)
    was = s[fusion_ordre.PACKED]["vues"].split("\n") if fusion_ordre.PACKED in s else None
    for l in t.view_layers:
        l.use = l.name in was if was is not None else l.use
    r = t.render
    t.camera, t.compositing_node_group = eye(k, s, c), None
    r.film_transparent, r.use_compositing, r.use_sequencer, r.use_border, r.resolution_percentage = fusion_ordre.plain(s) or s.render.film_transparent, False, False, False, 100
    if not name:
        if "EEVEE" not in r.engine:
            r.engine = "BLENDER_EEVEE"                  # la vue ne sait dessiner à part qu'avec lui
        r.use_motion_blur = False
    return t


def throw(t):
    if bpy.context.scene != t:
        film_effets.range_(t)
        drop_scene(t)


# ---------------------------------------------------------------- réglage
def _get(o):
    return FILM in o


def _set(o, state):
    if comp_layer.comp_of(o) is not None:
        s = next((s for s in reperes.scenes(o)), bpy.context.scene)
        turn(s, o, state)


def register():
    bpy.types.Object.ak_par_camera = bpy.props.BoolProperty(name="Par sa caméra", get=_get, set=_set, description="Montre la compo comme sa propre caméra la filme, avec ses lumières et son décor : une seule image. Sinon, ses calques se mêlent à ceux d'ici, sous la caméra d'ici")


def unregister():
    del bpy.types.Object.ak_par_camera


_S[:] = [sys.modules[__name__]]                         # film_marques.studio()
