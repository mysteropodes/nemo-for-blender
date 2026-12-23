"""Renommer beaucoup de calques d'un coup, et choisir des calques par leur nom, leur sorte ou leur couleur d'étiquette. Les expressions qui citent un calque suivent son nouveau nom."""
import re
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from . import bench, exprs, folders, palette, precomp
from .blending import image_node
from .layers import color_source, flat_color
from .units import T, in_comp


def cite(text, names, call="layer"):
    """Change les noms cités par layer("…") ou comp("…") dans une expression"""
    return re.sub(r"(\b" + call + r"\s*\(\s*)([\"'])((?:\\.|(?!\2).)*)\2", lambda m: m[1] + m[2] + names.get(m[3].replace("\\" + m[2], m[2]), m[3]).replace(m[2], "\\" + m[2]) + m[2], text)


def follow(names, objs, call="layer"):
    """Les expressions de ces calques citent les nouveaux noms"""
    n = 0
    for o in objs:
        for p, r in exprs.recs(o).items():
            t = cite(r["t"], names, call)
            if t != r["t"]:
                on = r.get("on", True)
                exprs.put(o, p, t)
                if not on:
                    exprs.switch(o, p, False)
                n += 1
    return n


def rename(pairs):
    """[(calque, dossier ou compo, nouveau nom)] ; deux passes, pour que deux noms puissent s'échanger"""
    old = {x: x.name for x, _n in pairs}
    for k, (x, _n) in enumerate(pairs):
        x.name = f"~{k}~"
    for x, n in pairs:
        x.name = n
    L = {old[x]: x.name for x in old if isinstance(x, bpy.types.Object)}
    C = {old[x]: x.name for x in old if isinstance(x, bpy.types.Scene)}
    for q in (L, C):
        if q:
            follow(q, [o for o in bpy.data.objects if exprs.KEY in o], "layer" if q is L else "comp")
    return sum(old[x] != x.name for x in old)


class AK_Names(bpy.types.PropertyGroup):
    where: EnumProperty(name="Dans", items=[("SEL", "Sélection", "Les calques sélectionnés"), ("ALL", "Toute la compo", "Tous les calques et dossiers de la compo"), ("COMPS", "Compos", "Les compos du projet")])
    find: StringProperty(name="Chercher", description="Vide : rien n'est remplacé")
    to: StringProperty(name="Remplacer par")
    case: BoolProperty(name="Respecter la casse", description="Différencier majuscules et minuscules")
    base: StringProperty(name="Nouveau nom", description="Remplace le nom entier. # donne un numéro, ## un numéro sur deux chiffres. Exemple : Carte ##")
    first: IntProperty(name="À partir de", default=1, min=0)
    before: StringProperty(name="Avant", description="Ajouté devant chaque nom")
    after: StringProperty(name="Après", description="Ajouté après chaque nom")


def things(context, q):
    s = context.scene
    if q.where == "COMPS":
        return [c for c in sorted(bpy.data.scenes, key=lambda c: c.name) if in_comp(c)]
    if q.where == "SEL":
        return precomp.items(bench.picked(context, True), s)
    out = []

    def walk(N):
        for n in N:
            if n[0] == "COLL" or n[1].type not in {"CAMERA", "LIGHT"}:
                out.append(n[1])
            if n[0] == "COLL":
                walk(n[2])
    walk(folders.tree(s))
    return out


def new_name(q, name, i):
    if q.base:
        name = re.sub("#+", lambda m: str(q.first + i).zfill(len(m[0])), q.base) if "#" in q.base else f"{q.base} {q.first + i}"
    if q.find:
        name = re.sub(re.escape(q.find), lambda _m: q.to, name, flags=0 if q.case else re.I)
    return (q.before + name + q.after).strip()


def plan(context, q):
    return [(x, n) for i, x in enumerate(things(context, q)) if (n := new_name(q, x.name, i)) and n != x.name]


class AK_OT_names(bench.Op, bpy.types.Operator):
    "Renommer selon ces réglages. Les expressions qui citent ces calques sont mises à jour"
    bl_idname = "nemo_kit.names"
    bl_label = "Renommer"

    def execute(self, context):
        q = context.scene.ak_names
        P = plan(context, q)
        if not P:
            return self.no("Sélectionner d'abord les calques à renommer" if not things(context, q) else "Aucun nom ne change avec ces réglages")
        n = rename(P)
        folders.settle(context.scene)
        q.find = q.to = q.base = q.before = q.after = ""
        bench.redraw()
        self.report({"INFO"}, f"{n} noms changés")
        return {"FINISHED"}


def sort_of(o):
    if precomp.is_ctl(o):
        return "FOLDER"
    if o.type == "MESH":
        return "IMAGE" if image_node(o) else "SOLID"
    return {"CURVE": "SHAPE", "FONT": "TEXT", "EMPTY": "NULL", "GREASEPENCIL": "DRAW"}.get(o.type, o.type)


BY = [("NAME", "Par nom", "Les calques dont le nom contient ce texte"), ("SORT", "Même sorte", "Tous les calques de la même sorte que le calque actif : formes, textes, images…"), ("COLOR", "Même couleur", "Tous les calques qui ont la même couleur de remplissage que le calque actif"),
      ("LABEL", "Même étiquette", "Tous les calques qui ont la même couleur d'étiquette que le calque actif"), ("INVERT", "Inverser", "Les calques non sélectionnés")]


class AK_OT_pick(bench.Op, bpy.types.Operator):
    "Sélectionner des calques"
    bl_idname = "nemo_kit.pick"
    bl_label = "Sélectionner des calques"
    by: EnumProperty(items=BY)

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["by"].enum_items[p.by].description

    def execute(self, context):
        a, q = context.view_layer.objects.active, context.scene.ak_names
        L = [o for o in folders.ordered_layers(context) if not o.hide_select and o.type not in {"CAMERA", "LIGHT"}]
        L += [k for c in context.scene.collection.children_recursive if (k := precomp.ctl(c)) and not k.hide_select and k not in L]
        if self.by == "NAME":
            if not q.find:
                return self.no("Écrire d'abord le texte dans « Chercher »")
            name = lambda o: (precomp.folder(o, context.scene) or o).name
            G = [o for o in L if (q.find in name(o) if q.case else q.find.lower() in name(o).lower())]
        elif self.by == "INVERT":
            G = [o for o in L if not o.select_get() and not precomp.is_ctl(o)]
        elif a is None or not a.select_get():
            return self.no("Sélectionner d'abord un calque modèle")
        elif self.by == "SORT":
            G = [o for o in L if sort_of(o) == sort_of(a)]
        elif self.by == "COLOR":
            if color_source(a) is None:
                return self.no("Ce calque n'a pas de couleur de remplissage")
            G = [o for o in L if color_source(o) is not None and palette.close(flat_color(o), flat_color(a))]
        else:
            G = [o for o in L if all(abs(u - v) < .01 for u, v in zip(o.ak_teinte, a.ak_teinte))]
        if not G:
            return self.no("Aucun calque ne correspond")
        if a in G:                                      # le modèle reste le calque actif
            G.append(G.pop(G.index(a)))
        T().pick(context, G)
        bench.redraw()
        self.report({"INFO"}, f"{len(G)} calques")
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Noms et sélection"

    def draw(self, context):
        l, q = self.layout, context.scene.ak_names
        c = bench.split(l)
        c.prop(q, "where")
        c.prop(q, "find")
        c.prop(q, "to")
        c.prop(q, "case")
        c = bench.split(l)
        c.prop(q, "base")
        if q.base:
            c.prop(q, "first")
        c.prop(q, "before")
        c.prop(q, "after")
        P = plan(context, q) if q.find or q.base or q.before or q.after else []
        if P:
            c = l.column(align=True)
            c.enabled = False
            for x, n in P[:3]:
                c.label(text=f"{x.name}  →  {n}", translate=False)
            if len(P) > 3:
                c.label(text=f"et {len(P) - 3} autres")
        bench.big(l, "nemo_kit.names", f"Renommer ({len(P)})" if P else "Renommer")
        c = l.column(align=True)
        c.label(text="Sélectionner")
        g = c.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        for k, n, _d in BY:
            g.operator("nemo_kit.pick", text=n).by = k


FIND = [("Renommer les calques par lot", "Rename, search and replace, chercher remplacer, numéroter, préfixe", "nemo_kit.names", {}, 0),
        *[(f"Sélectionner : {n.lower()}", "Select layers, " + e, "nemo_kit.pick", {"by": k}, 0) for (k, n, _d), e in zip(BY, ("by name", "same type", "same fill color", "label group, groupe d'étiquettes", "invert selection"))]]
classes = (AK_Names, AK_OT_names, AK_OT_pick)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_names = PointerProperty(type=AK_Names)


def unregister():
    del bpy.types.Scene.ak_names
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
