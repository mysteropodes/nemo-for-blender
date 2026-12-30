"""Pot de peinture d'Animation 2D : cliquer dans une zone fermée la remplit, glisser règle la direction du dégradé.
Les petits trous du trait se ferment tout seuls ; Alt+glisser trace une fermeture invisible. Un aplat se souvient de son point de départ :
il se recalcule quand le trait change et se reporte sur les autres dessins."""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, PointerProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from . import accord, anim2d, fill2d, inbetween, liens, paint, pairing, tint, trait_rempli, traits_compares
from .comp import PX
from .reperes import T, in_comp

SEED, COL2, D0, D1, SHUT, ZONE, AUTO = "pot_graine", "pot_couleur2", "pot_debut", "pot_fin", "pot_fermeture", "pot_zone", "pot_auto"      # AUTO : posé tout seul, voir coloriage.py
TEINTES = "teinte_fond", "teinte_fin"                   # la teinte de palette de l'aplat, et celle du bout de son dégradé (teintes_dessin.py)
KIND = {SEED: "FLOAT_VECTOR", COL2: "FLOAT_COLOR", D0: "FLOAT_VECTOR", D1: "FLOAT_VECTOR", SHUT: "INT", ZONE: "INT", AUTO: "INT", **dict.fromkeys(TEINTES, "INT")}
TYPES = ("FLAT", "LINEAR", "RADIAL")
drag = {"o": "", "line": None, "path": [], "links": [], "miss": None}      # ce que la vue montre pendant et après le geste
apart = []                                              # le calque de couleur s'annonce ici : (est-ce pour lui ?, son clic, ses commandes) — voir couleur.py


def _whole(self, _context):
    if self.apart:
        self.frames = "ALL"


class Pot(bpy.types.PropertyGroup):
    gap: FloatProperty(name="Fermer les trous", description="Longueur des trous du trait à fermer, en pixels. 0 : la zone doit être parfaitement fermée", default=24, min=0, max=400, soft_max=120, precision=0, step=100)
    grow: FloatProperty(name="Débord", description="Agrandit l'aplat sous le trait, en pixels ; négatif, il se retire", default=0, min=-50, max=50, precision=1, step=50)
    kind: EnumProperty(name="Remplissage", items=[("FLAT", "Uni", "Une seule couleur"), ("LINEAR", "Dégradé linéaire", "Glisser dans la zone pour donner la direction"), ("RADIAL", "Dégradé radial", "Glisser du centre vers le bord")])
    color2: FloatVectorProperty(name="Couleur de fin", description="Deuxième couleur du dégradé, transparence comprise", subtype="COLOR", size=4, min=0, max=1, default=(.02, .05, .4, 1))
    place: EnumProperty(name="Ordre", items=[("BACK", "Derrière les traits", "L'aplat passe sous le dessin"), ("FRONT", "Devant tout", "L'aplat passe par-dessus")])
    lines: EnumProperty(name="Limites", items=[("LAYER", "Ce calque", "Seuls les traits de ce calque arrêtent la peinture"), ("ALL", "Tous les dessins", "Les traits de tous les calques de dessin visibles arrêtent la peinture : pratique pour colorier sur un calque séparé")])
    frames: EnumProperty(name="Dessins", items=[("ONE", "Ce dessin", "Remplir seulement le dessin affiché"), ("ALL", "Tous les dessins", "Remplir la même zone sur tous les dessins clés du calque")])
    apart: BoolProperty(name="Sur un calque de couleur", description="La couleur va sur son propre calque, sous le trait, et se pose sur toute la suite de dessins, intermédiaires compris", default=False, update=_whole)
    follow: BoolProperty(name="Suivre le trait", description="Recalculer les aplats quand un trait est déplacé ou modifié", default=True)


# ---------------------------------------------------------------- lire et écrire un dessin
def raw(dr, name):
    a = dr.attributes.get(name)
    if a is None or a.domain != "CURVE" or not len(a.data):
        return None
    f, w, typ = anim2d.FIELD[a.data_type]
    v = np.empty(len(a.data) * w, typ)
    a.data.foreach_get(f, v)
    return v.reshape(-1, w)


def put(dr, name, rows, v):
    a = dr.attributes.get(name) or dr.attributes.new(name, KIND[name], "CURVE")
    f = anim2d.FIELD[KIND[name]][0]
    for i in rows:
        setattr(a.data[i], f, v)


def column(dr, name, default=0):
    v = raw(dr, name)
    return v[:, 0] if v is not None else np.full(len(dr.strokes), default)


def groups(dr):
    """{numéro d'aplat: [traits]} — les aplats posés par le pot"""
    s, g = raw(dr, SEED), column(dr, "fill_id")
    out = {}
    if s is not None:
        for i in np.flatnonzero((s[:, 2] != 0) & (g != 0) & (column(dr, "material_index") == paint.FILL)):
            out.setdefault(int(g[i]), []).append(int(i))
    return out


def outline(dr, rows):
    return [np.array([p.position[:2] for p in dr.strokes[i].points], float) for i in rows]


def lines(dr):
    """Les traits d'un dessin, fermetures invisibles comprises, sans les aplats"""
    if dr is None:
        return []
    out = []
    for q in inbetween.strokes(dr):
        mat = int(q["at"]["material_index"][2][0][0]) if "material_index" in q["at"] else 0
        hid = "hide_stroke" in q["at"] and q["at"]["hide_stroke"][2][0][0]
        shut = SHUT in q["at"] and q["at"][SHUT][2][0][0]
        if mat != paint.FILL and (not hid or shut):
            out.append((q["xy"][:, :2], q["cyc"], 0.0 if shut else float(np.median(q["at"]["radius"][2])) if "radius" in q["at"] else .01))
    return out


def shown(lay, f):
    """Le dessin d'un sous-calque affiché à l'image f"""
    k = max((q.frame_number for q in lay.frames if q.frame_number <= f), default=None)
    return next((q.drawing for q in lay.frames if q.frame_number == k), None)


def walls(context, o, f, scope):
    """Tous les traits qui arrêtent la peinture, dans le repère du calque o"""
    out = [l for lay in o.data.layers if not lay.hide for l in lines(shown(lay, f))]
    if scope == "ALL":
        back = o.matrix_world.inverted_safe()
        for x in anim2d.drawings(context):
            if x != o and x.visible_get():
                m = back @ x.matrix_world
                k = (abs(m.to_scale().x * m.to_scale().y)) ** .5
                for lay in x.data.layers:
                    for p, c, r in ([] if lay.hide else lines(shown(lay, f))):
                        out.append((np.array([(m @ Vector((*q, 0)))[:2] for q in p]), c, r * k))
    return out


# ---------------------------------------------------------------- remplir
def find(L, at, gap, grow, sheets=None):
    """(contours, segments de fermeture) ; contours vide si la zone est ouverte. D'abord sans rien fermer, puis en fermant les trous. sheets : les feuilles déjà quadrillées de ce dessin"""
    sheets = {} if sheets is None else sheets
    for g in dict.fromkeys((0.0, gap / 4, gap / 2, gap)):
        if g not in sheets:
            sheets[g] = fill2d.Sheet(L, g)
        s = sheets[g]
        z = s.zone(at)
        if z is not None:
            return s.shape(z, grow), s.links
    return [], []


def needed(L, at, gap):
    """Le plus petit réglage, en pixels, qui fermerait la zone"""
    g = max(gap, 4 / PX)
    while g < 4:
        g *= 1.3
        if fill2d.Sheet(L, g).zone(at) is not None:
            return int(np.ceil(g * PX / 5) * 5)
    return None


def number(dr):
    return int(column(dr, "fill_id").max(initial=0)) + 1


def lay_down(dr, L, look, place="BACK", at=None):
    """Écrit l'aplat dans le dessin. at : place dans la pile, sinon derrière les traits ou devant tout"""
    n, gid = len(dr.strokes), number(dr)
    mats = column(dr, "material_index")
    dr.add_strokes([len(q) for q in L])
    rows = range(n, n + len(L))
    for i, q in zip(rows, L):
        s = dr.strokes[i]
        s.points.foreach_set("position", np.c_[q, np.zeros(len(q))].astype(np.float32).ravel()) if hasattr(s.points, "foreach_set") else [setattr(p, "position", (*c, 0)) for p, c in zip(s.points, q)]
        for p in s.points:
            p.radius, p.opacity = .01, 1
        s.cyclic, s.material_index, s.fill_id, s.fill_opacity, s.fill_color = True, paint.FILL, gid, look["alpha"], look["color"]
        s.hide_stroke = True                            # sans quoi la vue borde l'aplat d'un filet noir
    dr.set_types(type="POLY", indices=list(rows))
    for name in (SEED, COL2, D0, D1, *(n for n in TEINTES if look.get(n))):
        put(dr, name, rows, look[name])
    if at is None:
        at = n if place == "FRONT" else next((i for i, m in enumerate(mats) if m != paint.FILL), n)
    if at < n:
        dr.reorder_strokes(new_indices=[*range(at), *rows, *range(at, n)])
    dr.tag_positions_changed()
    return gid


def look_of(dr, i):
    """L'apparence d'un aplat posé, pour le refaire ailleurs à l'identique"""
    s = dr.strokes[i]
    get = lambda n: tuple(float(v) for v in raw(dr, n)[i])
    return {"color": tuple(s.fill_color), "alpha": s.fill_opacity, SEED: get(SEED), COL2: get(COL2), D0: get(D0), D1: get(D1), **{n: int(column(dr, n)[i]) for n in TEINTES}}


def moved(look, old, new):
    """Le dégradé suit la zone quand elle bouge ou change de taille"""
    a, b = np.concatenate(old), np.concatenate(new)
    la, lb, sa, sb = a.min(0), b.min(0), np.ptp(a, 0), np.ptp(b, 0)
    out = dict(look)
    for n in (D0, D1):
        p = (np.array(look[n][:2]) - la) / np.maximum(sa, 1e-6) * sb + lb
        out[n] = (float(p[0]), float(p[1]), look[n][2])
    return out


def paired(A, B):
    try:
        return pairing.pairs(A, B)[0]
    except (ValueError, IndexError):
        return {}


def follow(A, B, at, P=None):
    """Où va un point du dessin A sur le dessin B, d'après les traits qui se correspondent autour de lui"""
    P = paired(A, B) if P is None else P
    far, go = [], []
    for i, (j, st, back) in P.items():
        a, b = accord.ready(A[i], B[j])
        p, q = (traits_compares.along(z, traits_compares.spots(z, 32, *k))[:, :2] for z, k in ((a, ()), (b, (st, back))))
        far.append(np.linalg.norm(p - at, axis=1))
        go.append(q - p)
    if not far:
        return at
    d, v = np.concatenate(far), np.concatenate(go)
    w = 1 / (d + d.min() * .1 + 1e-6) ** 2
    m = np.asarray(at) + (v * w[:, None]).sum(0) / w.sum()
    return float(m[0]), float(m[1])


def size(L):
    return sum(abs(fill2d.area(l)) * (1 if n == 0 else -1) for n, l in enumerate(L))


def refit(W, look, old, tries, grow, held=False, sheets=None):
    """Retrouve parmi les traits W la zone d'un aplat, en partant de ces points → (contours, apparence) ou rien"""
    gap = abs(look[SEED][2]) - 1e-4
    for at in tries:
        L, _k = find(W, at, gap, grow, sheets)
        if held and L and (len(L) != len(old) or tint.common(L, old) < .97):
            continue
        if L and .25 < size(L) / max(size(old), 1e-9) < 4:      # une zone sans rapport de taille n'est pas la même
            return L, {**moved(look, old, L), SEED: (*fill2d.heart(L), look[SEED][2])}
    return None


def redo(context, o, dr, f, scope, grow, rows, src=None, held=False):
    """Refait un aplat sur les traits de l'image f. src : (dessin, traits) d'où vient son apparence, s'il est repris d'un autre dessin
    held : le contour suit déjà les traits, la zone ne le remplace que si c'est bien la même"""
    from_, those = src or (dr, rows)
    look, old = look_of(from_, those[0]), outline(from_, those)
    W = walls(context, o, f, scope)
    c = fill2d.heart(old)
    tries = (look[SEED][:2], c)
    if src and scope == "LAYER":
        A, B = ([q for q in inbetween.strokes(d) if "material_index" not in q["at"] or int(q["at"]["material_index"][2][0][0]) != paint.FILL] for d in (from_, dr))
        tries = (follow(A, B, c), follow(A, B, look[SEED][:2]), c)
    got = refit(W, look, old, tries, grow, held)
    if got is None:
        return False
    where = rows[0] if rows else None
    if rows:
        dr.remove_strokes(indices=rows)
    lay_down(dr, *got, at=where)
    return True


def drawings_at(o, f):
    return [q.drawing for lay in o.data.layers for q in lay.frames if q.frame_number == f and q.drawing]


def refresh(context, o, f):
    """Recalcule tous les aplats du dessin affiché à l'image f → (refaits, laissés)"""
    done = kept = 0
    s = context.scene.ak_pot
    for lay in o.data.layers:
        dr = shown(lay, f)
        done += trait_rempli.suit(dr)
        for gid in list(groups(dr)) if dr else ():
            rows = groups(dr).get(gid)
            if rows and redo(context, o, dr, f, s.lines, s.grow / PX, rows):
                done += 1
            else:
                kept += 1
    if done:
        anim2d.touch(o)
    return done, kept


def spread(context, o, lay, f, gid):
    """Reporte un aplat sur les autres dessins clés, de proche en proche → nombre de dessins remplis"""
    s, ks = context.scene.ak_pot, sorted(q.frame_number for q in lay.frames)
    here, n = max(k for k in ks if k <= f), 0
    W, seen = liens.who(o), set()
    seen.add(W[here])
    for way in ([k for k in ks if k > here], [k for k in reversed(ks) if k < here]):
        src, g = shown(lay, here), gid
        for k in way:
            dr = shown(lay, k)
            if W[k] in seen:                            # dessin lié, déjà rempli
                continue
            seen.add(W[k])
            if not lines(dr) and s.lines == "LAYER":
                continue
            was = set(groups(dr))
            if redo(context, o, dr, k, s.lines, s.grow / PX, [], (src, groups(src)[g])):
                src, g = dr, next(iter(set(groups(dr)) - was))
                mid = fill2d.heart(outline(dr, groups(dr)[g]))
                old = [i for q in was for i in groups(dr)[q] if fill2d.inside(mid, outline(dr, groups(dr)[q]))]
                if old:                                 # la zone avait déjà un aplat : le nouveau le remplace
                    dr.remove_strokes(indices=old)
                n += 1
    return n


def opened(W, at):
    """La zone est ouverte : ce qu'il faut dire, et la croix à montrer"""
    need = needed(W, at, bpy.context.scene.ak_pot.gap / PX)
    drag["miss"] = tuple(at)
    return f"Cette zone est ouverte : elle se ferme avec « Fermer les trous » à {need} px" if need else "Cette zone est ouverte sur l'extérieur"


def style(context, at, shape, line=None):
    """L'apparence d'un aplat posé maintenant sur ces contours, d'après le pinceau et les réglages du pot"""
    s = context.scene.ak_pot
    b = context.scene.tool_settings.gpencil_paint.brush if context.scene.tool_settings.gpencil_paint else None
    P = np.concatenate(shape)
    lo, hi = P.min(0), P.max(0)
    if line is None:                                    # sans geste : de haut en bas, ou du milieu vers le bord
        line = ((lo[0] + hi[0]) / 2, hi[1]), ((lo[0] + hi[0]) / 2, lo[1])
        if s.kind == "RADIAL":
            mid = (lo + hi) / 2
            line = mid, (mid[0] + float(np.linalg.norm(hi - lo)) / 2, mid[1])
    t = float(TYPES.index(s.kind))
    return {"color": (*(b.color if b else (1, 1, 1)), 1), "alpha": b.strength if b and b.strength > 0 else 1.0, SEED: (float(at[0]), float(at[1]), s.gap / PX + 1e-4),
            COL2: tuple(s.color2), D0: (float(line[0][0]), float(line[0][1]), t), D1: (float(line[1][0]), float(line[1][1]), 0.0)}


def pour(context, o, at, line=None):
    """Un clic (at), avec la direction du dégradé (line : deux points) → (réussi, message)"""
    lay, f = o.data.layers.active or o.data.layers[0], context.scene.frame_current
    void = shown(lay, f) is None
    out = _pour(context, o, at, line)
    if void and not out[0] and any(q.frame_number == f for q in lay.frames):      # rien de peint : pas de dessin vide en plus
        lay.frames.remove(f)
        anim2d.touch(o)
    return out


def _pour(context, o, at, line):
    for mine, go, _do in apart:
        if mine(o):
            drag["links"], drag["miss"] = [], None
            return go(context, o, at, line)
    s, f, lay = context.scene.ak_pot, context.scene.frame_current, o.data.layers.active or o.data.layers[0]
    drag["links"], drag["miss"] = [], None
    paint.fresh(o)
    dr = shown(lay, f)
    if dr is None:
        dr = lay.frames.new(f).drawing
    G = groups(dr)
    under = next((g for g in reversed(list(G)) if fill2d.inside(at, outline(dr, G[g]))), None)
    W = walls(context, o, f, s.lines)
    libre = trait_rempli.seul(dr, at, raw(dr, SEED))
    if not W and under is None and not libre and trait_rempli.dessous(dr, at) is None:
        return False, "Aucun trait à remplir sur cette image"
    L, links = find(W, at, s.gap / PX, s.grow / PX) if W else ([], [])
    fond = trait_rempli.dessous(dr, at)
    if fond is not None and (under is None or G[under][0] < fond):      # la zone est couverte par le remplissage d'un trait
        under = None
        if not L:
            return trait_rempli.repeint(dr, fond, style(context, at, [trait_rempli.points(dr, fond)], line), (COL2, D0, D1), put) and (anim2d.touch(o) or True), ""
    else:
        fond = None
    if not L and under is None:                         # un morceau coupé au lasso n'a plus de trait autour : il change seulement de couleur
        return all([trait_rempli.repeint(dr, i, style(context, at, outline(dr, libre), line), (COL2, D0, D1), put) for i in libre]) and (anim2d.touch(o) or True) if libre else False, "" if libre else opened(W, at)
    shape = L or outline(dr, G[under])
    look = style(context, at, shape, line)
    where = None if fond is None else fond + 1          # juste au-dessus de lui, sous son trait
    if under is not None:
        where = G[under][0]
        dr.remove_strokes(indices=G[under])
    gid = lay_down(dr, shape, look, s.place, where)
    drag["o"], drag["links"] = o.name, [(tuple(a), tuple(c)) for a, c in links]
    n = spread(context, o, lay, f, gid) if s.frames == "ALL" else 0
    anim2d.touch(o)
    return True, f"Zone remplie sur {n + 1} dessin{'s' * (n > 0)}" if s.frames == "ALL" else ""


def shut(context, o, P):
    """Un trait invisible qui ferme une zone ; il va avec les traits, pas sur leur calque de couleur"""
    o = o.parent if "ak_couleur" in o and anim2d.drawn(o.parent) else o
    lay = o.data.layers.active or o.data.layers[0]
    dr = shown(lay, context.scene.frame_current)
    if dr is None or len(P) < 2:
        return False
    dr.add_strokes([len(P)])
    n = len(dr.strokes) - 1
    s = dr.strokes[n]
    for p, c in zip(s.points, P):
        p.position, p.radius, p.opacity = (*c, 0), .01, 0
    s.material_index, s.hide_stroke = paint.LINE, True
    put(dr, SHUT, [n], 1)
    dr.set_types(type="POLY", indices=[n])
    dr.tag_positions_changed()
    anim2d.touch(o)
    return True


def intervals(context, o, k, mid, seal, held={}):
    """Sur les intermédiaires calculés, l'aplat vient du trait et non d'un mélange des deux contours"""
    s = context.scene.ak_pot
    for no, lay in enumerate(o.data.layers):
        src = shown(lay, k)
        if src is None or not groups(src):
            continue
        for f in mid:
            dr = next((q.drawing for q in lay.frames if q.frame_number == f), None)
            for gid in list(groups(dr)) if dr else ():
                rows = groups(dr).get(gid)
                if rows and redo(context, o, dr, f, s.lines, s.grow / PX, rows, held=gid in held.get(no, ())):
                    seal(dr)


# ---------------------------------------------------------------- à la souris
def ground(context, o, x, y):
    """Le point du calque sous la souris"""
    g, r = context.region, context.region_data
    a, v, m = region_2d_to_origin_3d(g, r, (x, y)), region_2d_to_vector_3d(g, r, (x, y)), o.matrix_world.inverted_safe()
    p, d = m @ a, m.to_3x3() @ v
    k = -p.z / d.z if abs(d.z) > 1e-9 else 0
    return (p.x + d.x * k, p.y + d.y * k)


def ready(context):
    from .outil_actif import current
    return context.mode == "PAINT_GREASE_PENCIL" and in_comp(context.scene) and current(context) == "BUCKET"


class AK_OT_bucket(bpy.types.Operator):
    "Remplir la zone sous la souris. Glisser : direction du dégradé. Alt+glisser : fermer un trou d'un trait invisible"
    bl_idname = "nemo_kit.bucket"
    bl_label = "Pot de peinture"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return ready(context) and context.region_data is not None

    def invoke(self, context, event):
        self.o = context.object
        self.at, self.start, self.alt = ground(context, self.o, event.mouse_region_x, event.mouse_region_y), (event.mouse_region_x, event.mouse_region_y), event.alt
        self.far = False
        drag.update(o=self.o.name, line=None, path=[self.at] if self.alt else [], links=[], miss=None)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        x, y = event.mouse_region_x, event.mouse_region_y
        if event.type == "MOUSEMOVE":
            self.far = self.far or abs(x - self.start[0]) + abs(y - self.start[1]) > 6 * (T().px(1) if T() else 1)
            p = ground(context, self.o, x, y)
            if self.alt:
                drag["path"].append(p)
            elif self.far and context.scene.ak_pot.kind != "FLAT":
                drag["line"] = self.at, p
            context.area.tag_redraw()
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            drag.update(line=None, path=[])
            context.area.tag_redraw()
            return {"CANCELLED"}
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            line, path = drag["line"], drag["path"]
            drag.update(line=None, path=[])
            context.area.tag_redraw()
            if self.alt:
                return {"FINISHED"} if shut(context, self.o, path) else {"CANCELLED"}
            done, word = pour(context, self.o, self.at, line)
            if word:
                self.report({"INFO"} if done else {"WARNING"}, word)
            return {"FINISHED"} if done else {"CANCELLED"}
        return {"RUNNING_MODAL"}


class AK_OT_bucket_do(bpy.types.Operator):
    bl_idname = "nemo_kit.bucket_do"
    bl_label = "Aplats"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("REFRESH", "Recalculer les aplats", "Refait les aplats de ce dessin d'après ses traits actuels"), ("REFRESH_ALL", "Recalculer sur tous les dessins", "Refait les aplats de tous les dessins du calque"),
                            ("CLEAR", "Retirer les aplats", "Enlève les aplats de ce dessin, garde les traits"), ("SWAP", "Échanger les couleurs", "Échange la couleur et la couleur de fin")])

    @classmethod
    def description(cls, context, p):
        return next(i.description for i in p.bl_rna.properties["do"].enum_items if i.identifier == p.do)

    @classmethod
    def poll(cls, context):
        return anim2d.drawn(context.object)

    def execute(self, context):
        o, s, f = context.object, context.scene.ak_pot, context.scene.frame_current
        if self.do == "SWAP":
            b = context.scene.tool_settings.gpencil_paint.brush
            a = tuple(b.color)
            b.color, s.color2 = s.color2[:3], (*a, s.color2[3])
            return {"FINISHED"}
        if self.do == "CLEAR":
            for lay in o.data.layers:
                dr = shown(lay, f)
                rows = [i for r in groups(dr).values() for i in r] if dr else []
                if rows:
                    dr.remove_strokes(indices=rows)
            for _mine, _go, do in apart:
                do(context, o, self.do, f)
            anim2d.touch(o)
            return {"FINISHED"}
        done = kept = 0
        for _mine, _go, do in apart:
            done += do(context, o, self.do, f)
        for k in [f] if self.do == "REFRESH" else sorted({q.frame_number for lay in o.data.layers for q in lay.frames}):
            a, b = refresh(context, o, k)
            done, kept = done + a, kept + b
        self.report({"INFO"}, f"{done} aplat{'s' * (done > 1)} recalculé{'s' * (done > 1)}" + (f", {kept} laissé{'s' * (kept > 1)} : zone ouverte ou trop changée" if kept else ""))
        return {"FINISHED"}


def options(lay, context):
    """Les réglages, montrés dans Propriétés quand le pot est l'outil en cours"""
    s, b = context.scene.ak_pot, context.scene.tool_settings.gpencil_paint.brush
    c = lay.column(align=True)
    c.label(text="Pot de peinture")
    c.prop(s, "kind", text="")
    r = c.row(align=True)
    if b:
        r.prop(b, "color", text="")
    if s.kind != "FLAT":
        r.prop(s, "color2", text="")
        r.operator("nemo_kit.bucket_do", text="", icon="UV_SYNC_SELECT").do = "SWAP"
    if b:
        c.prop(b, "strength", text="Opacité", slider=True)
    c = lay.column(align=True)
    c.prop(s, "gap", text="Fermer les trous (px)")
    c.prop(s, "grow", text="Débord (px)")
    c = lay.column(align=True)
    c.prop(s, "apart")
    for name in ("lines", "frames") if s.apart else ("place", "lines", "frames"):
        c.prop(s, name, text="")
    c = lay.column(align=True)
    c.prop(s, "follow")
    r = c.row(align=True)
    r.operator("nemo_kit.bucket_do", text="Recalculer").do = "REFRESH"
    r.operator("nemo_kit.bucket_do", text="Tous les dessins").do = "REFRESH_ALL"
    c.operator("nemo_kit.bucket_do", text="Retirer les aplats").do = "CLEAR"


def _draw():
    c = bpy.context
    if not ready(c) or c.region_data is None or c.screen.is_animation_playing:
        return
    from .gfx import Pen
    o, u = c.object, T().px(1) if T() else 1
    scr = lambda p: location_3d_to_region_2d(c.region, c.region_data, o.matrix_world @ Vector((p[0], p[1], 0)))
    pen = Pen()

    def way(P, col, w=1.6, dots=False):
        Q = [q for q in map(scr, P) if q]
        for i, (a, b) in enumerate(zip(Q, Q[1:])):
            if not dots or i % 2 == 0 or len(Q) < 4:
                pen.line([(a.x, a.y), (b.x, b.y)], col, w * u)
    red, blue = (1, .35, .3, 1), (.35, .6, 1, 1)
    lay = o.data.layers.active
    dr = shown(lay, c.scene.frame_current) if lay else None
    if dr:                                              # les fermetures invisibles, visibles ici seulement
        for i in np.flatnonzero(column(dr, SHUT)):
            way([p.position for p in dr.strokes[int(i)].points], blue, dots=True)
    if drag["o"] == o.name:
        way(drag["path"], blue)
        for a, b in drag["links"]:
            way((a, b), red, 2.2)
        if drag["miss"]:
            q = scr(drag["miss"])
            if q:
                pen.line([(q.x - 6 * u, q.y - 6 * u), (q.x + 6 * u, q.y + 6 * u)], red, 2 * u)
                pen.line([(q.x - 6 * u, q.y + 6 * u), (q.x + 6 * u, q.y - 6 * u)], red, 2 * u)
        if drag["line"]:
            a, b = map(scr, drag["line"])
            if a and b:
                pen.line([(a.x, a.y), (b.x, b.y)], (0, 0, 0, .6), 3.5 * u)
                pen.line([(a.x, a.y), (b.x, b.y)], (1, 1, 1, 1), 1.6 * u)
                for q in (a, b):
                    pen.box(q.x, q.y, 5 * u, 5 * u, (1, 1, 1, 1), 5 * u, (.1, .1, .1, 1), 1.5 * u)
    pen.flush()


_handle = None
classes = (Pot, AK_OT_bucket, AK_OT_bucket_do)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_pot = PointerProperty(type=Pot)
    _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
    del bpy.types.Scene.ak_pot
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
