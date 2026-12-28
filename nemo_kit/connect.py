"""Relier des calques par un trait qui les suit, et détacher une forme de ce qui tire ses points.
Le trait est une forme comme une autre : contour, tirets, début et fin s'animent dans Options d'effet."""
import bpy
from bpy.props import EnumProperty
from mathutils import Vector
from . import ancre, bench, dossier, dossiers_lus, folders, nuls_points, pen_points, shape_look
from .comp import PX
from .empile import sync_stack
from .pen_points import hooked, shown
from .reperes import T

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


def _seat(line, o, ch):
    """L'ancrage animé d'un calque n'est pas son origine : une propriété du trait en suit la place. Rend son nom"""
    x = ch == "LOC_X"
    p = f"ak_pt{o.session_uid}{'x' if x else 'y'}"
    if p not in line:
        line[p] = 0.0
        d = line.driver_add(f'["{p}"]').driver
        d.type = "SCRIPTED"
        for n, k in (("l", ch), ("r", "ROT_Z"), ("s", "SCALE_X"), ("t", "SCALE_Y")):
            v = d.variables.new()
            v.name, v.type = n, "TRANSFORMS"
            v.targets[0].id, v.targets[0].transform_type, v.targets[0].transform_space = o, k, "WORLD_SPACE"
        for n, k, i in (("a", ancre.KEY, 0), ("b", ancre.HOME, 0), ("c", ancre.KEY, 1), ("d", ancre.HOME, 1)):
            v = d.variables.new()
            v.name = n
            v.targets[0].id, v.targets[0].data_path = o, f'["{k}"][{i}]'
        d.expression = f"l + ( ( a - b ) * s * cos( r ) + ( c - d ) * t * sin( r ) ) / {PX}" if x else f"l + ( ( a - b ) * s * sin( r ) - ( c - d ) * t * cos( r ) ) / {PX}"
    return p


def _drive(cu, path, i, expr, objs, line):
    fc = cu.driver_add(path, i)
    d = fc.driver
    d.type = "SCRIPTED"
    for n, (o, ch) in objs.items():
        v = d.variables.new()
        if ancre.on(o):
            v.name, v.targets[0].id, v.targets[0].data_path = n, line, f'["{_seat(line, o, ch)}"]'
            continue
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
    P = [[ancre.world(o) for o in S] for S, _c in R]
    pen_points.write(cu, [{"closed": c, "pts": [[Vector((p.x, p.y, 0)) for _k in range(3)] + [False] for p in Q]} for Q, (_S, c) in zip(P, R)])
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
    line = pen_points.new_layer(context)
    line.name = line.data.name = "Lien"
    line[BOW] = 50.0
    line.id_properties_ui(BOW).update(min=-200, max=200, soft_min=-100, soft_max=100, precision=0, description="Force de la courbe, en %")
    line[KEY] = how
    wire(line, R, bend)
    shape_look.lay(line, True)
    line.ak_fill_on = False
    if under:                                           # le trait passe derrière ce qu'il relie
        up = dossiers_lus.parents(dossiers_lus.tree(context.scene))
        low = max(L, key=lambda o: o.ak_ordre)
        x = dossier.items([low], context.scene)[0]
        while up.get(x) is not None:
            x = up[x]
        folders.put(context.scene, [line], None, x, True)
    sync_stack(context.scene)
    context.view_layer.update()
    return line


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
                pen_points.write(o.data, P)
            if KEY in o:
                P = pen_points.read(o.data)
                for fc in list(o.data.animation_data.drivers) if o.data.animation_data else ():
                    o.data.driver_remove(fc.data_path, fc.array_index)
                pen_points.write(o.data, P)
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
        o = next((o for o in bench.picked(context) if o.type == "CURVE"), None)
        if o is None:
            return self.no("Sélectionner d'abord une forme")
        busy = nuls_points.held(o)
        pts = [k for k in range(len(nuls_points.spots(o))) if k not in busy]
        no = nuls_points.why_not(o, "DRIVE", pts)
        if no:
            return self.no(no)
        T().pick(context, nuls_points.drive(context, o, pts))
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
