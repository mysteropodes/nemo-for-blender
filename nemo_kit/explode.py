"""Décomposer : un texte en lettres, mots ou lignes ; une forme en un calque par contour. Et l'inverse : réunir plusieurs formes en une seule.
Chaque morceau est un vrai calque, exactement à sa place, avec son point d'ancrage au milieu et les effets de l'original."""
import bpy
from bpy.props import BoolProperty, EnumProperty
from mathutils import Matrix, Vector
from . import anchor, ancre, bench, boite_pose, dossiers_lus, expr_notes, folders, follow, fx, fx_pile, liens_lus, lettres, lettres_pieces, parents_lus, parents_passages, pen_points, pivot_place, presets, reperes, trace
from .empile import sync_stack
from .formes_coupe import _bare, cut
from .reperes import T

BY = [("LETTER", "Lettres", "Un calque par lettre"), ("WORD", "Mots", "Un calque par mot"), ("LINE", "Lignes", "Un calque par ligne")]


# ---------------------------------------------------------------- lire une forme, contour par contour
def _inside(p, W):
    hit = False
    for a, b in zip(W, W[1:] + W[:1]):
        if (a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x:
            hit = not hit
    return hit


def outlines(o):
    """[rangs des tracés] : un contour extérieur et ses trous vont ensemble"""
    R = [[p for L in follow.pieces(o, n) for p in L[:-1]] for n in range(len(o.data.splines))]
    shut = [sp.use_cyclic_u and len(R[n]) > 2 for n, sp in enumerate(o.data.splines)]
    area = lambda V: abs(sum(a.x * b.y - b.x * a.y for a, b in zip(V, V[1:] + V[:1])))
    around = [[m for m in range(len(R)) if m != n and shut[m] and shut[n] and area(R[m]) > area(R[n]) and _inside(R[n][0], R[m])] for n in range(len(R))]
    out = {n: [n] for n in range(len(R)) if len(around[n]) % 2 == 0}
    for n in range(len(R)):
        if len(around[n]) % 2:
            home = min((m for m in around[n] if m in out), key=lambda m: area(R[m]), default=None)
            out[home].append(n) if home is not None else out.setdefault(n, [n])
    return list(out.values())


# ---------------------------------------------------------------- poser les morceaux
def _strip(n):
    """Une copie de calque sans ses clés, ses expressions ni ses animateurs de texte"""
    anchor.forget(n)
    n.animation_data_clear()
    if n.data:
        n.data.animation_data_clear()
    for k in (expr_notes.KEY, trace.PATH[2:-2], "ak_poses", trace.TIENT, "ak_ancre", "ak_texte", "ak_traj"):
        if k in n:
            del n[k]
    fx.save(n, [q for q in fx_pile.stack(n) if q[1] not in {"texte", "chemin", "vertical", "ecrire", "frappe", "follow"}])


def _moves(o):
    """Le calque bouge-t-il dans le temps ?"""
    return ancre.on(o) or parents_lus.on(o) or any(fc.data_path in {"location", "scale", reperes.ROT} for fc in T().curves_of(o)) or any(expr_notes.on(o, p) or liens_lus.drivers(o, p) for p in ("location", "scale", reperes.ROT)) or fx and follow.spec(o) is not None


def place(context, src, n, d):
    """Le morceau n, dessiné autour de d dans le repère de src, prend sa place. Si src bouge, il lui reste attaché"""
    c = src.users_collection[0]
    if n.name not in c.objects:
        c.objects.link(n)
    if _moves(src):
        n.parent, n.matrix_parent_inverse = src, Matrix()
        n["ak_lien"] = True
        n.location, n.rotation_euler, n.scale = (d.x, d.y, 0), (0, 0, 0), (1, 1, 1)
        n.delta_location = (0, 0, 0)
    else:
        n.parent, n.matrix_parent_inverse = src.parent, src.matrix_parent_inverse.copy()
        n.rotation_euler, n.scale = src.rotation_euler, src.scale
        v = Matrix.LocRotScale(None, src.rotation_euler, src.scale).to_3x3() @ Vector((d.x, d.y, 0))
        n.location = src.location + v
        n.delta_location = (0, 0, 0)
    n["ak_calque"] = True
    for k in ("ak_duree", "ak_entree", "ak_sortie", "ak_teinte", "ak_teinte_choisie"):
        try:
            setattr(n, k, getattr(src, k))
        except (AttributeError, TypeError):
            pass


def _shape(context, src, paths, name):
    """Un calque de forme avec ces contours, la couleur et les effets de src"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode, cu.resolution_u = "2D", src.data.fill_mode if src.type == "CURVE" else "BOTH", getattr(src.data, "resolution_u", 24)
    pen_points.write(cu, paths)
    n = bpy.data.objects.new(name, cu)
    m = next((s.material for s in src.material_slots if s.material), None)
    if m:
        cu.materials.append(m.copy())
    n["ak_opacite"] = src.get("ak_opacite", 100.0)
    n["ak_trace"] = 0.0
    return n


def _dress(context, src, n):
    """Repose sur n les effets de src"""
    E = [e for e in presets.read(src)["effets"] if e["sorte"] not in {"texte", "chemin", "vertical", "ecrire", "frappe", "follow"} and fx_pile.fits(n, e["sorte"])]
    if E:
        presets.apply(context, n, {"effets": E}, context.scene.frame_current)
    T().prepare_opacity(n)


def _middle(paths):
    X, Y = [p[0].x for q in paths for p in q["pts"]], [p[0].y for q in paths for p in q["pts"]]
    return Vector(((min(X) + max(X)) / 2, (min(Y) + max(Y)) / 2, 0))


def _moved(paths, d):
    return [{"closed": q["closed"], "pts": [[p[0] - d, p[1] - d, p[2] - d, p[3]] for p in q["pts"]]} for q in paths]


def finish(context, src, made, folder, name):
    """Les morceaux se rangent à la place de src, qui s'éteint"""
    s, t = context.scene, T()
    nodes = dossiers_lus.tree(s)
    home = dossiers_lus.parents(nodes).get(src)
    folders.put(s, made, home, src)
    src.ak_visible = False
    context.view_layer.update()
    if folder and len(made) > 1:
        c = folders.new(context, made, name)
        folders.focus(context, c)
    else:
        t.pick(context, made)
    sync_stack(s)
    t.refresh_visibility(s)
    t.redraw()


def text(context, o, by, shapes, folder):
    P, made = cut(context, o, by), []
    for body, fmt, at, S in P:
        if shapes:
            d = _middle(S)
            n = _shape(context, o, _moved(S, d), body[:24])
            if lettres.on(o):
                lettres_pieces.give(o, n, [f["rang"] for f in fmt])
            place(context, o, n, d)
            context.view_layer.update()
            _dress(context, o, n)
            fx.rebuild(n)                               # la matière d'un texte aux lettres animées lit chaque lettre : une forme n'en a pas
        else:
            n = o.copy()
            n.data = _bare(o.data, body, fmt)
            for m in list(n.modifiers):
                n.modifiers.remove(m)
            for s in n.material_slots:
                if s.material and not s.material.get("ak_interne"):
                    s.material = s.material.copy()
            n.name = n.data.name = body[:24]
            _strip(n)
            fx.save(n, boite_pose.kept(o, n, {"LINE": 1, "WORD": 2, "LETTER": 3}[by], fmt[0]["rang"]))
            if lettres.on(o):
                lettres_pieces.give(o, n, [f["rang"] for f in fmt])
            place(context, o, n, at)
            context.view_layer.update()
            fx.rebuild(n)
            context.view_layer.update()
            anchor.move(n, pivot_place.spot(n, "MC"))
            for k in ("ak_ancre",):
                n.pop(k, None)
        made.append(n)
    finish(context, o, made, folder, o.data.body.split("\n")[0][:24].strip() or "Texte")
    return made


def shape(context, o, folder):
    P, made = pen_points.read(o.data), []
    for k, R in enumerate(outlines(o)):
        S = [P[i] for i in R]
        d = _middle(S)
        n = _shape(context, o, _moved(S, d), f"{o.name} {k + 1}")
        place(context, o, n, d)
        context.view_layer.update()
        _dress(context, o, n)
        made.append(n)
    finish(context, o, made, folder, o.name)
    return made


def join(context, L):
    """Toutes les formes dans la première, à leur place"""
    a = L[0]
    inv, P = a.matrix_world.inverted(), pen_points.read(a.data)
    for o in L[1:]:
        m = inv @ o.matrix_world
        flip = m.to_3x3().determinant() < 0
        for q in pen_points.read(o.data):
            Q = [[Vector((*(m @ v)[:2], 0)) for v in p[:3]] + [p[3]] for p in q["pts"]]
            P.append({"closed": q["closed"], "pts": [[p[0], p[2], p[1], p[3]] for p in Q[::-1]] if flip else Q})
    pen_points.write(a.data, P)
    for o in L[1:]:
        for c in o.children:
            if parents_passages.adopt(c, a):
                continue
            m = ancre.mat(c)
            c.parent = a
            c.matrix_parent_inverse = a.matrix_world.inverted()
            c.matrix_world = m
        bpy.data.objects.remove(o)
    fx.rebuild(a)
    return a


# ---------------------------------------------------------------- commandes
class AK_OT_explode_text(bench.Op, bpy.types.Operator):
    "Un calque par lettre, par mot ou par ligne, à la même place. Le texte d'origine est gardé, éteint"
    bl_idname = "nemo_kit.explode_text"
    bl_label = "Décomposer le texte"
    by: EnumProperty(name="En", items=BY, default="WORD")
    shapes: BoolProperty(name="En formes", description="Des tracés, à modifier point par point, au lieu de textes qu'on peut retaper")
    folder: BoolProperty(name="Dans un dossier", default=True, description="Range les morceaux dans un dossier")

    def execute(self, context):
        L = [o for o in bench.picked(context) if o.type == "FONT"]
        if not L:
            return self.no("Sélectionner d'abord un calque de texte")
        n = 0
        for o in L:
            if not o.data.body.strip():
                continue
            n += len(text(context, o, self.by, self.shapes, self.folder))
        if not n:
            return self.no("Ce texte est vide")
        self.report({"INFO"}, f"{n} calques. Le texte d'origine est éteint, juste en dessous")
        return {"FINISHED"}


class AK_OT_explode_shape(bench.Op, bpy.types.Operator):
    "Un calque par contour ; les trous restent avec leur contour. La forme d'origine est gardée, éteinte"
    bl_idname = "nemo_kit.explode_shape"
    bl_label = "Décomposer la forme"
    folder: BoolProperty(name="Dans un dossier", default=True)

    def execute(self, context):
        L = [o for o in bench.picked(context) if o.type == "CURVE"]
        if not L:
            return self.no("Sélectionner d'abord une forme")
        L = [o for o in L if len(outlines(o)) > 1]
        if not L:
            return self.no("Cette forme n'a qu'un seul contour")
        froze = any(trace.animated(o) for o in L)
        n = sum(len(shape(context, o, self.folder)) for o in L)
        self.report({"INFO"}, f"{n} calques" + (". Le tracé animé est pris à l'image courante" if froze else ""))
        return {"FINISHED"}


class AK_OT_join_shapes(bench.Op, bpy.types.Operator):
    "Réunit les formes choisies dans la plus haute, qui donne sa couleur et ses effets. Un contour posé dans un autre y fait un trou"
    bl_idname = "nemo_kit.join_shapes"
    bl_label = "Réunir les formes"

    def execute(self, context):
        L = [o for o in bench.picked(context) if o.type == "CURVE" and o.data.splines]
        if len(L) < 2:
            return self.no("Sélectionner au moins deux formes")
        if any(trace.animated(o) for o in L):
            return self.no("Une de ces formes a un tracé animé : enlever ses clés de Tracé d'abord")
        T().pick(context, [join(context, L)])
        bench.redraw()
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Décomposer"

    def draw(self, context):
        l, wm, o = self.layout, context.window_manager, context.object
        kind = o.type if o and o.select_get() else ""
        c = l.column(align=True)
        c.label(text="Texte en…")
        r = c.row(align=True)
        r.enabled = kind == "FONT"
        for k, n, _d in BY:
            b = r.operator("nemo_kit.explode_text", text=n)
            b.by, b.shapes, b.folder = k, wm.ak_ex_shapes, wm.ak_ex_folder
        r = c.row(align=True)
        r.prop(wm, "ak_ex_shapes")
        r.prop(wm, "ak_ex_folder")
        c = l.column(align=True)
        c.label(text="Formes")
        r = c.row(align=True)
        r.enabled = kind == "CURVE"
        r.operator("nemo_kit.explode_shape", text="Un calque par contour").folder = wm.ak_ex_folder
        r.operator("nemo_kit.join_shapes", text="Réunir")


FIND = [*[(f"Décomposer le texte en {n.lower()}", "Decompose Text, explode text, exploser le texte, séparer, éclater, un calque par lettre", "nemo_kit.explode_text", {"by": k}, 0) for k, n, _d in BY],
        ("Créer des formes d'après le texte", "Create Shapes from Text, vectoriser le texte", "nemo_kit.explode_text", {"by": "LETTER", "shapes": True}, 0),
        ("Décomposer la forme", "split shapes, séparer les formes, séparer les tracés, un calque par contour", "nemo_kit.explode_shape", {}, 0), ("Réunir les formes", "Merge shape layers, joindre, fusionner les calques de forme", "nemo_kit.join_shapes", {}, 0)]
classes = (AK_OT_explode_text, AK_OT_explode_shape, AK_OT_join_shapes)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    W = bpy.types.WindowManager
    W.ak_ex_shapes = BoolProperty(name="En formes", description="Des tracés, à modifier point par point, au lieu de textes qu'on peut retaper")
    W.ak_ex_folder = BoolProperty(name="Dans un dossier", default=True, description="Range les morceaux dans un nouveau dossier")


def unregister():
    W = bpy.types.WindowManager
    del W.ak_ex_shapes, W.ak_ex_folder
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
