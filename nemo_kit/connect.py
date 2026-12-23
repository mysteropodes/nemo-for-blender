"""Relier des calques par un trait qui les suit, et attacher les points d'une forme à des nuls.
Le trait est une forme comme une autre : contour, tirets, début et fin s'animent dans Options d'effet."""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty
from mathutils import Matrix, Vector
from . import bench, folders, fx, pen, precomp, shape_look, trace
from .layers import sync_stack
from .units import T

HOW = [("CHAIN", "À la suite", "Du premier au dernier, dans l'ordre de la timeline"), ("LOOP", "En boucle", "Le dernier revient au premier"), ("STAR", "En étoile", "Du calque actif vers chacun des autres"), ("ALL", "Tous entre eux", "Un trait entre chaque paire de calques")]
BEND = [("NONE", "Droit", "Traits droits"), ("X", "Courbe horizontale", "Part et arrive à l'horizontale, comme dans un organigramme couché"), ("Y", "Courbe verticale", "Part et arrive à la verticale, comme dans un organigramme"), ("ARC", "Arc", "Chaque trait se bombe d'un côté")]
KEY, BOW = "ak_relie", "ak_courbure"


def routes(L, how, active):
    """[(suite de calques, fermé)]"""
    if how == "CHAIN":
        return [(L, False)]
    if how == "LOOP":
        return [(L, len(L) > 2)]
    if how == "STAR":
        a = active if active in L else L[0]
        return [([a, b], False) for b in L if b != a]
    return [([a, b], False) for i, a in enumerate(L) for b in L[i + 1:]]


def _drive(cu, path, i, expr, objs, line):
    fc = cu.driver_add(path, i)
    d = fc.driver
    d.type = "SCRIPTED"
    for n, (o, ch) in objs.items():
        v = d.variables.new()
        v.name, v.type = n, "TRANSFORMS"
        v.targets[0].id, v.targets[0].transform_type, v.targets[0].transform_space = o, ch, "WORLD_SPACE"
    if "k" in expr.split():
        v = d.variables.new()
        v.name, v.type = "k", "SINGLE_PROP"
        v.targets[0].id, v.targets[0].data_path = line, f'["{BOW}"]'
    d.expression = expr
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)


def _handle(bend, axis, side):
    """Où va la poignée d'un point a vers son voisin b. a, b : sur cet axe ; c, d : les mêmes sur l'autre axe"""
    if bend == "NONE":
        return "a"
    if bend == "ARC":                                   # un tiers du chemin, plus un écart de côté
        s = "-" if (axis == 0) == (side > 0) else "+"
        return f"a + ( b - a ) / 3 {s} ( d - c ) * k / 150"
    return "a + ( b - a ) * k / 100" if (axis == 0) == (bend == "X") else "a"


def wire(line, R, bend):
    """Écrit les points et leurs pilotes"""
    cu = line.data
    P = [[o.matrix_world.translation.copy() for o in S] for S, _c in R]
    pen.write(cu, [{"closed": c, "pts": [[Vector((p.x, p.y, 0)) for _k in range(3)] + [False] for p in Q]} for Q, (_S, c) in zip(P, R)])
    ch = ("LOC_X", "LOC_Y")
    for s, (S, closed) in enumerate(R):
        for n, o in enumerate(S):
            at = f"splines[{s}].bezier_points[{n}]."
            p = cu.splines[s].bezier_points[n]
            p.handle_left_type = p.handle_right_type = "FREE"
            for ax in (0, 1):
                _drive(cu, at + "co", ax, "a", {"a": (o, ch[ax])}, line)
                for side, prop in ((-1, "handle_left"), (1, "handle_right")):
                    m = n + side
                    b = S[m % len(S)] if closed or 0 <= m < len(S) else None
                    e = _handle(bend, ax, side) if b else "a"
                    V = {"a": (o, ch[ax])}
                    if b and e != "a":
                        V["b"] = (b, ch[ax])
                        if bend == "ARC":
                            V |= {"c": (o, ch[1 - ax]), "d": (b, ch[1 - ax])}
                    _drive(cu, at + prop, ax, e, V, line)


def connect(context, L, how, bend, under=True):
    R = routes(L, how, context.view_layer.objects.active)
    line = pen.new_layer(context)
    line.name = line.data.name = "Lien"
    line[BOW] = 50.0
    line.id_properties_ui(BOW).update(min=-200, max=200, soft_min=-100, soft_max=100, precision=0, description="Force de la courbe, en %")
    line[KEY] = how
    wire(line, R, bend)
    shape_look.lay(line, True)
    line.ak_fill_on = False
    if under:                                           # le trait passe derrière ce qu'il relie
        up = folders.parents(folders.tree(context.scene))
        low = max(L, key=lambda o: o.ak_ordre)
        x = precomp.items([low], context.scene)[0]
        while up.get(x) is not None:
            x = up[x]
        folders.put(context.scene, [line], None, x, True)
    sync_stack(context.scene)
    context.view_layer.update()
    return line


def point_nulls(context, o):
    """Un nul par point de la forme ; la forme les suit"""
    made, k = [], 0
    s = context.scene
    where = o.users_collection[0]
    for n, sp in enumerate(o.data.splines):
        for j, p in enumerate(sp.bezier_points):
            e = bpy.data.objects.new(f"{o.name} · point {k + 1}", None)
            e.empty_display_type, e.empty_display_size = "PLAIN_AXES", .25
            where.objects.link(e)
            e.location = (o.matrix_world @ p.co)[:2] + (0,)
            e.ak_ordre = o.ak_ordre - 1
            made.append((e, k))
            k += 1
    context.view_layer.update()
    for e, i in made:
        m = o.modifiers.new(f"Point {i + 1}", "HOOK")
        m.object = e
        m.vertex_indices_set([i * 3, i * 3 + 1, i * 3 + 2])
        m.matrix_inverse = e.matrix_world.inverted() @ o.matrix_world
        m.show_expanded = False
        o.modifiers.move(len(o.modifiers) - 1, i)       # avant les effets, qui partent du tracé déjà bougé
    sync_stack(s)
    return [e for e, _i in made]


class AK_OT_connect(bench.Op, bpy.types.Operator):
    "Un trait relie les points d'ancrage des calques sélectionnés, et les suit"
    bl_idname = "nemo_kit.connect"
    bl_label = "Relier les calques"
    how: EnumProperty(name="Relier", items=HOW)
    bend: EnumProperty(name="Trait", items=BEND)

    @classmethod
    def description(cls, _c, p):
        return "Un trait relie les points d'ancrage des calques sélectionnés, et les suit. " + next(d for k, _n, d in HOW if k == p.how)

    def execute(self, context):
        L = [o for o in bench.picked(context, True) if KEY not in o]
        if len(L) < 2:
            return self.no("Sélectionner au moins deux calques à relier")
        if self.how == "ALL" and len(L) > 14:
            return self.no("Tous entre eux : 14 calques au plus")
        o = connect(context, L, self.how, self.bend)
        T().pick(context, [o])
        bench.redraw()
        self.report({"INFO"}, "Le trait va d'un point d'ancrage à l'autre. Pour le dessiner peu à peu : Début et Fin de son Contour")
        return {"FINISHED"}


def hooked(o):
    """Les attaches des points de cette forme à des nuls"""
    return [m for m in o.modifiers if m.type == "HOOK" and m.name.startswith("Point ")] if o.type == "CURVE" else []


def shown(o):
    """Le tracé tel qu'il s'affiche, points tirés par leurs nuls compris"""
    P, H, k = pen.read(o.data), {m.name: m for m in hooked(o)}, 0
    for q in P if H else ():
        for p in q["pts"]:
            k += 1
            m = H.get(f"Point {k}")
            if m and m.object:
                M = o.matrix_world.inverted() @ m.object.matrix_world @ m.matrix_inverse
                p[:3] = [Vector((*(M @ v)[:2], 0)) for v in p[:3]]
    return P


class AK_OT_unhook(bench.Op, bpy.types.Operator):
    "Le trait garde sa forme de maintenant et ne suit plus rien"
    bl_idname = "nemo_kit.unhook"
    bl_label = "Détacher le tracé"

    def execute(self, context):
        n = 0
        for o in bench.picked(context):
            H = hooked(o)
            if o.type != "CURVE" or not (H or KEY in o):
                continue
            if H:                                       # le tracé affiché devient le vrai tracé
                P = shown(o)
                for m in H:
                    o.modifiers.remove(m)
                pen.write(o.data, P)
            if KEY in o:
                P = pen.read(o.data)
                for fc in list(o.data.animation_data.drivers) if o.data.animation_data else ():
                    o.data.driver_remove(fc.data_path, fc.array_index)
                pen.write(o.data, P)
                del o[KEY]
            o.update_tag()
            n += 1
        if not n:
            return self.no("Sélectionner un trait qui relie des calques, ou une forme attachée à des nuls")
        bench.redraw()
        return {"FINISHED"}


class AK_OT_point_nulls(bench.Op, bpy.types.Operator):
    "Un nul sur chaque point de la forme : bouger, animer ou parenter un nul bouge ce point"
    bl_idname = "nemo_kit.point_nulls"
    bl_label = "Nuls sur les points"

    def execute(self, context):
        L = [o for o in bench.picked(context) if o.type == "CURVE"]
        if not L:
            return self.no("Sélectionner d'abord une forme")
        o = L[0]
        if KEY in o or any(m.type == "HOOK" for m in o.modifiers):
            return self.no("Les points de cette forme suivent déjà des calques")
        if trace.animated(o):
            return self.no("Cette forme a un tracé animé : enlever ses clés de Tracé d'abord")
        n = sum(len(s.bezier_points) for s in o.data.splines)
        if n > 60:
            return self.no(f"{n} points : 60 au plus")
        T().pick(context, point_nulls(context, o))
        bench.redraw()
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Relier"

    def draw(self, context):
        l, wm, o = self.layout, context.window_manager, context.object
        l.prop(wm, "ak_link_bend", text="")
        g = l.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        for k, n, _d in HOW:
            b = g.operator("nemo_kit.connect", text=n)
            b.how, b.bend = k, wm.ak_link_bend
        if o and KEY in o and o.select_get():
            c = bench.split(l)
            if any(v.name == "k" for fc in (o.data.animation_data.drivers if o.data.animation_data else ()) for v in fc.driver.variables):
                c.use_property_decorate = True
                c.prop(o, f'["{BOW}"]', text="Courbure")
            c.prop(o, "ak_line_width", text="Épaisseur")
        r = l.row(align=True)
        r.operator("nemo_kit.point_nulls")
        r.operator("nemo_kit.unhook", text="Détacher")


FIND = [*[(f"Relier les calques : {n.lower()}", "Connect layers, line, trait entre deux calques, plexus, organigramme", "nemo_kit.connect", {"how": k}, 0) for k, n, _d in HOW],
        ("Nuls sur les points de la forme", "Create Nulls From Paths, points follow nulls, attacher le tracé", "nemo_kit.point_nulls", {}, 0), ("Détacher le tracé", "Unlink path, unhook, détacher des nuls", "nemo_kit.unhook", {}, 0)]
classes = (AK_OT_connect, AK_OT_unhook, AK_OT_point_nulls)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.ak_link_bend = EnumProperty(name="Trait", items=BEND)


def unregister():
    del bpy.types.WindowManager.ak_link_bend
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
