"""Les nouveautés de la 0.8.3 entre elles : un jeu de dessins qui porte plusieurs masques ; précomposer, dans les deux choix, un calque à plusieurs masques puis un jeu de dessins ;
un effet de dossier qui lit un autre calque. PARTIE = un ou plusieurs cas, séparés par des virgules"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import anim2d, caches, comp, comp_layer as cl, folders, fx, groupes_3d, jeu, jeu_dessin, layers, mattes, paint, pen, pen_points, precomp, precomp_choix as pc, units
T, C, D = units.T(), bpy.context, bpy.data
CAS, F = [], (1, 10, 20)


def cas(f):
    CAS.append(f)
    return f


def va(s):
    C.window.scene = s
    commun.sc = s


def tri():
    s = C.scene
    folders.settle(s); layers.sync_stack(s); cl.settle(s); mattes.settle(s); T.refresh_visibility(s); C.view_layer.update()


def vide():
    va(D.scenes.get("Hôte") or D.scenes[0])
    for s in [s for s in D.scenes if s != C.scene]:
        comp.drop_scene(s)
    for c in list(D.collections):
        D.collections.remove(c)
    compo()
    C.scene.name = "Hôte"
    C.scene.frame_start, C.scene.frame_end = 1, 50


def lay(k, nom, couleur=(1, 1, 1), x=0, s=.5):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.nemo_kit.add_layer(kind=k, color=couleur)
    o = C.object
    o.name, o.location.x, o.scale = nom, x, (s, s, 1)
    C.view_layer.update()
    return o


class Dit:
    def report(self, *a):
        print("DIT", *a, flush=True)


def masque(o, x0, y0, x1, y1, mode="ADD"):
    """Un masque rectangulaire, posé comme par la plume ; mesures en unités de la compo"""
    x = pen_points.new_layer(C, o)
    groupes_3d.attache(x, o)
    m = o.matrix_world.inverted()
    pen_points.write(x.data, [{"closed": True, "pts": [[m @ Vector((*p, 0))] * 3 + [False] for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]}])
    pen.cut(Dit(), C, o, x)
    next(q for _i, q in caches.drawn(o) if q.obj == x).op = mode
    mattes.settle(C.scene)
    return x


def image(nom, f):
    tri()
    s = C.scene
    s.frame_set(f)
    T.refresh_visibility(s)
    im = s.render.image_settings
    im.media_type, im.file_format, im.color_mode = "IMAGE", "PNG", "RGBA"
    s.render.filepath = os.path.join(OUT, nom + ".png")
    bpy.ops.render.render(write_still=True)
    i = D.images.load(s.render.filepath, check_existing=False)
    i.colorspace_settings.name = "Non-Color"
    a = np.empty(len(i.pixels), "f4")
    i.pixels.foreach_get(a)
    a = a.reshape(i.size[1], i.size[0], 4) * 255
    D.images.remove(i)
    return a


def point(a, x, y):
    """La couleur à cette place de la compo, en unités"""
    return tuple(int(v) for v in a[int(135 + y * 100), int(240 + x * 100), :3])


def ecart(a, b):
    d = np.abs(a - b).max(axis=2)
    return int(d.max()), int((d > 4).sum())


def cles(o, *K):
    for f, n in K:
        C.scene.frame_set(f)
        jeu_dessin.montre(C, o, n)
        if not T.curves_for(o, jeu.chemin(o)):
            o.keyframe_insert(jeu.chemin(o), frame=f)
    for c in T.curves_for(o, jeu.chemin(o)):
        for q in c.keyframe_points:
            q.interpolation = "CONSTANT"
    tri()


def pose(o, att, nom):
    """Précompose ce calque ou ce dossier → le contrôle de la compo posée"""
    tri()
    T.pick(C, [o])
    r = bpy.ops.nemo_kit.comp(do="NEW", name=nom, attributes=att)
    tri()
    return next((x for x in D.objects if precomp.is_ctl(x) and cl.comp_of(x) == D.scenes.get(nom)), None) if r == {"FINISHED"} else None


def dossier_jeu():
    """Un jeu de deux formes : le rouge à l'image 1, le vert à l'image 10, le rouge encore à l'image 20"""
    a, b = lay("RECT", "Rouge", (1, 0, 0)), lay("RECT", "Vert", (0, 1, 0))
    c = folders.new(C, [a, b], "Main")
    tri()
    k, dit = jeu_dessin.faire(C, c)
    tri()
    n = {x: i for i, x in enumerate(jeu.noms(k), 1)}
    cles(k, (1, n["Rouge"]), (10, n["Vert"]), (20, n["Rouge"]))
    return k


def dessin_jeu():
    """Un calque dessiné à trois dessins, chacun à sa place, qui devient un jeu"""
    o = paint.new_layer(C, "Dessin")
    L = o.data.layers[0]
    for f in [q.frame_number for q in L.frames]:
        L.frames.remove(f)
    for f, x in ((1, -1), (4, 0), (8, 1)):
        d = L.frames.new(f).drawing
        d.add_strokes([24])
        d.set_types(type="POLY", indices=[0])
        s = d.strokes[0]
        s.material_index, s.cyclic = 0, True
        for i, p in enumerate(s.points):
            t = i / 24 * 2 * np.pi
            p.position, p.radius, p.opacity, p.vertex_color = (x + .4 * np.cos(t), .4 * np.sin(t), 0), .1, 1, (1, 1, 0, 1)
        d.tag_positions_changed()
    anim2d.touch(o)
    if C.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    tri()
    k, _dit = jeu_dessin.faire(C, o)
    tri()
    cles(k, (1, 1), (10, 3), (20, 2))
    return k


def compare(nom, fait, att):
    """La même image avant et après, à trois moments → le contrôle"""
    vide()
    o = fait()
    ref = {f: image(f"{nom}_{att}_{f}a", f) for f in F}
    ok(f"{nom} : il y a quelque chose à voir", all((a[..., :3].max(axis=2) > 40).sum() > 200 for a in ref.values()))
    k = pose(o, att, "Dedans")
    if k is None:
        ok(f"{nom}, {att} : précomposé", False)
        return None
    r = {f: ecart(image(f"{nom}_{att}_{f}b", f), ref[f]) for f in F}
    ok(f"{nom}, {att} : même image", all(q[1] == 0 for q in r.values()), r)
    return k


# ---------------------------------------------------------------- un jeu de dessins et des masques
@cas
def jeu_masques():
    vide()
    k = dossier_jeu()
    C.scene.frame_set(1)
    masque(k, -.8, -.6, .8, .6)
    masque(k, -.2, -.6, .2, .6, "SUB")
    ok("deux masques sur le jeu", [q.op for _i, q in caches.drawn(k)] == ["ADD", "SUB"], [q.op for _i, q in caches.drawn(k)])
    ok("ses dessins n'ont pas changé", len(jeu.noms(k)) == 2, jeu.noms(k))
    for f, plein in ((1, 0), (10, 1), (20, 0)):
        a = image(f"jeu_masques_{f}", f)
        q = [point(a, x, y) for x, y in ((-.5, 0), (.5, 0), (0, 0), (-1.2, 0), (0, 1.1))]
        ok(f"image {f} : le bon dessin, coupé par les deux masques", all(v[plein] > 240 and v[1 - plein] < 10 for v in q[:2]) and all(max(v) < 10 for v in q[2:]), q)


@cas
def dessin_masque():
    """Un calque dessiné garde ses couleurs une fois découpé"""
    vide()
    k = dessin_jeu()
    C.scene.frame_set(1)
    ref = image("dessin_entier", 1)
    masque(k, -1.6, 0, 1.6, .7)
    a = image("dessin_masque", 1)
    ok("un dessin masqué : sa moitié du haut, de la même couleur", ecart(a[140:], ref[140:])[1] == 0 and (ref[140:, :, :3].max(axis=2) > 200).sum() > 500, ecart(a[140:], ref[140:]))
    ok("et rien en dessous", a[:130, :, :3].max() < 10 and ref[:130, :, :3].max() > 200, float(a[:130, :, :3].max()))


# ---------------------------------------------------------------- précomposer
def masques():
    o = lay("RECT", "Sujet", (1, .5, .1), .3)
    masque(o, -.7, -.7, .9, .5)
    masque(o, -.1, -.3, .4, .3, "SUB")
    masque(o, .7, -.9, 1.1, .9)
    return o


@cas
def precomp_masques():
    modes = ["ADD", "SUB", "ADD"]
    for att in ("LEAVE", "MOVE"):
        k = compare("masques", masques, att)
        if k is None:
            continue
        ici, dedans = [q.op for _i, q in caches.drawn(k)], [[q.op for _i, q in caches.drawn(o)] for o in D.scenes["Dedans"].objects if caches.drawn(o)]
        ok(f"masques, {att} : ils sont où on l'a demandé", (ici, dedans) == ((modes, []) if att == "LEAVE" else ([], [modes])), (ici, dedans))


@cas
def precomp_jeu():
    for att in ("LEAVE", "MOVE"):
        compare("jeu_dessine", dessin_jeu, att)
    compare("jeu_dossier", dossier_jeu, "MOVE")
    vide()
    k = dossier_jeu()
    ok("un dossier ne laisse pas ses attributs ici, et on dit pourquoi", bool(pc.why([precomp.folder(k)])), pc.why([precomp.folder(k)]))


@cas
def precomp_jeu_masques():
    def fait():
        k = dessin_jeu()
        C.scene.frame_set(1)
        masque(k, -1.6, -.2, 1.6, .7)
        masque(k, -1.05, -.2, 1.05, .1, "SUB")
        return k
    for att in ("LEAVE", "MOVE"):
        compare("jeu_a_masques", fait, att)


# ---------------------------------------------------------------- un effet de dossier qui lit un autre calque
@cas
def volet_dossier():
    vide()
    d = lay("GRADIENT", "Degrade", (1, 1, 1), s=1)
    a, b = lay("RECT", "A", (1, 0, 0), -1, .4), lay("RECT", "B", (0, 1, 0), 1, .4)
    c = folders.new(C, [a, b], "Deux")
    tri()
    d.ak_visible = False
    k = precomp.ctl(c)
    plein = image("volet_plein", 1)
    i = fx.add(C, k, "gwipe")
    carte = next(q for q in fx.FX["gwipe"][3] if q[0] == "carte")
    for q in fx.FX["gwipe"][3]:
        if q[0] in ("fin", "doux"):
            fx.set_param(k, i, q, 75.0 if q[0] == "fin" else 0.0)
    tri()
    ok("sans calque choisi : le volet se pose sans erreur", a.get("ak_fxs") and b.get("ak_fxs"))
    fx.set_param(k, i, carte, d)
    tri()
    v = image("volet_moitie", 1)
    n, m = (plein[..., :3].max(axis=2) > 200).sum(), (v[..., :3].max(axis=2) > 200).sum()
    ok("en chemin, une partie des deux est partie", n * .1 < m < n * .9, (int(n), int(m)))
    g, h = ((v[:, x, :3].max(axis=1) > 200) for x in (140, 340))
    ok("le même dégradé passe sur les deux, à la même hauteur", g.any() and (g == h).all(), (int(g.sum()), int(h.sum())))
    fx.set_param(k, i, carte, None)
    v = image("volet_sans", 1)
    ok("calque retiré du volet : chacun reprend sa propre clarté", point(v, -1, 0)[0] < 20 and point(v, 1, 0)[1] > 200, (point(v, -1, 0), point(v, 1, 0)))


seuls = [q for q in os.environ.get("PARTIE", "").split(",") if q]
for f in CAS:
    if seuls and f.__name__ not in seuls:
        continue
    try:
        f()
    except Exception:
        traceback.print_exc()
        ok(f.__name__, False, "exception")
print("FIN")
