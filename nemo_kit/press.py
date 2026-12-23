"""Copier, couper et coller des calques ou des dossiers, d'une compo à l'autre. Avec des images clés choisies, ce sont elles qu'on copie ; avec un effet ou une propriété, voir fx_clip.py."""
import bpy
from bpy.props import EnumProperty
from . import anchor, folders, fx_clip, graph_edit, keylabels, multiparent, precomp, precomp_opacite
from .units import T, in_comp

NAME = "AK_presse"
_held = {"what": "", "names": [], "scene": "", "of": {}, "lost": []}


def nodes_of(tops):
    """L'arbre de calques qui ne sont dans aucune compo"""
    def order(x):
        L = [x] if isinstance(x, bpy.types.Object) else [o for o in x.all_objects if not precomp.inner(o)]
        return min((o.ak_ordre for o in L), default=0)

    def one(x):
        if isinstance(x, bpy.types.Object):
            return ["OBJ", x]
        return ["COLL", x, [one(y) for y in sorted([*x.children, *(o for o in x.objects if not precomp.inner(o))], key=order)]]
    return [one(x) for x in tops]


def empty():
    c = bpy.data.collections.get(NAME)
    if c:
        for o in list(c.all_objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for d in list(c.children_recursive):
            bpy.data.collections.remove(d)
        bpy.data.collections.remove(c)


def picked(context):
    """Calques et dossiers choisis, chacun avec son contenu"""
    scene = context.scene
    nodes = folders.tree(scene)
    L, up = precomp.items([o for o in T().picked_layers(context) if precomp_opacite.LOW not in o], scene), folders.parents(nodes)
    L = [x for x in L if not any(a in L for a in folders._ups(x, up))]
    return [["COLL", x, folders.branch(nodes, x)] if isinstance(x, bpy.types.Collection) else ["OBJ", x] for x in L]


def copy(context, link=False):
    N = picked(context)
    if not N:
        return 0
    empty()
    c = bpy.data.collections.new(NAME)
    tops, tw = precomp.clone(N, c)
    of = {b.name: a.name for a, b in tw.items() if isinstance(b, bpy.types.Object)} if link else {}
    _held.update(what="LAYERS", of=of, names=[(x.name, isinstance(x, bpy.types.Collection)) for x in tops], scene=context.scene.name)
    return len(tops)


def loose(scene, twin):
    """Collé dans une autre compo : on oublie parents, caches et liens restés dans la première, sans bouger"""
    here = set(scene.objects)
    kids = [o for o in twin.values() if isinstance(o, bpy.types.Object)]
    for o in kids:
        if multiparent.loose(o, here):
            pass
        elif o.parent and o.parent not in here:
            w = anchor.mat(o)
            o.parent = None
            o.matrix_world = w
        for i in reversed([i for i, q in enumerate(o.ak_mattes) if (q.obj and q.obj not in here) or (q.coll and q.coll not in scene.collection.children_recursive)]):
            o.ak_mattes.remove(i)
        for l in (o.ak_tl_in, o.ak_tl_out):
            if l.obj and l.obj not in here:
                l.obj = None


def paste(context, at_head=False):
    from .layers import sync_stack
    scene, t = context.scene, T()
    tops = [x for n, coll in _held["names"] for x in [(bpy.data.collections if coll else bpy.data.objects).get(n)] if x]
    if not tops:
        return 0
    anchor = next((n[1] for n in picked(context)), None)
    home = folders.parents(folders.tree(scene)).get(anchor) if anchor else precomp.inside(scene)
    made, twin = precomp.clone(nodes_of(tops), home or scene.collection)
    context.view_layer.update()
    loose(scene, twin)
    if _held["of"]:                                     # « Copier avec les liens de propriété »
        fx_clip.held.update(scene=_held["scene"], link=True)
        _held["lost"] = fx_clip.follow_layers(context, [(b, _held["of"][a.name]) for a, b in twin.items() if isinstance(b, bpy.types.Object) and a.name in _held["of"]])
    line = folders.branch(folders.tree(scene), home)
    first = anchor or next((n[1] for n in line if n[1] not in made), None)
    folders.put(scene, made, home, first)
    precomp.redo(scene, twin)
    sync_stack(scene)
    objs = [precomp.ctl(x) if isinstance(x, bpy.types.Collection) else x for x in made]
    if at_head and t:
        d = scene.frame_current - min(t.span_of(o, scene)[0] for o in objs)
        if d:
            for o in objs:
                t.move_span(o, d, True)
    t.refresh_visibility(scene)
    t.pick(context, objs)
    t.redraw()
    return len(made)


class AK_OT_press(bpy.types.Operator):
    "Copier, couper ou coller des calques"
    bl_idname = "nemo_kit.press"
    bl_label = "Presse-papiers"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("COPY", "Copier", "Copie les images clés choisies, sinon l'effet ou la propriété choisie, sinon les calques et dossiers sélectionnés"), ("CUT", "Couper", "Coupe les calques et dossiers sélectionnés"),
                            ("LINK", "Copier avec les liens de propriété", "Ce qu'on collera suivra l'original, par des expressions"),
                            ("PASTE", "Coller", "Colle au-dessus du calque sélectionné, dans cette compo ou une autre"), ("PASTE_HEAD", "Coller à la tête de lecture", "Les calques collés commencent ici")])

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and not context.scene.ak_2d

    def execute(self, context):
        t = T()
        keys = folders.live_keys(context)
        if self.do in {"COPY", "CUT", "LINK"}:
            from .svg2d import copied
            copied(context)
            if (self.do == "LINK" or not fx_clip.keys_only(context, keys)) and fx_clip.chosen(context):
                n = fx_clip.copy(context, self.do == "LINK")
                _held.update(what="CLIP")
                if self.do == "CUT":
                    fx_clip.cut(context)
                    t.redraw()
                self.report({"INFO"}, f"« {n} » coupé" if self.do == "CUT" else f"« {n} » copié")
                return {"FINISHED"}
            graph_edit.widen(context)
            if keys and self.do != "LINK":
                r = bpy.ops.nemo_kit.keys_copy()
                keylabels.copied(context)
                _held.update(what="KEYS")
                if self.do == "CUT" and "FINISHED" in r:
                    bpy.ops.nemo_kit.erase()
                return r
            n = copy(context, self.do == "LINK")
            if not n:
                self.report({"INFO"}, "Sélectionner d'abord un calque")
                return {"CANCELLED"}
            if self.do == "CUT":
                t.erase(self, context)
            self.report({"INFO"}, f"{n} élément{'s' * (n > 1)} copié{'s' * (n > 1)}" if self.do != "CUT" else f"{n} élément{'s' * (n > 1)} coupé{'s' * (n > 1)}")
            return {"FINISHED"}
        from . import svg2d
        try:                                            # un SVG copié dans Figma ou une page web, depuis notre dernière copie
            said = svg2d.paste(context, context.window_manager.clipboard)
        except (ValueError, RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        if said:
            self.report({"INFO"}, said)
            return {"FINISHED"}
        if _held["what"] == "CLIP" and fx_clip.held:
            n, lost = fx_clip.paste(context)
            if lost:
                self.report({"WARNING"}, "Non collé : " + ", ".join(lost[:4]))
            return {"FINISHED"} if n else {"CANCELLED"}
        if _held["what"] == "KEYS":
            anchor.receive(context)
            r = bpy.ops.nemo_kit.keys_paste()
            keylabels.pasted(context)
            return r
        _held["lost"] = []
        if not paste(context, self.do == "PASTE_HEAD"):
            self.report({"INFO"}, "Rien à coller")
            return {"CANCELLED"}
        if _held["lost"]:
            self.report({"WARNING"}, "Non collé : " + ", ".join(dict.fromkeys(_held["lost"][:3])))
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_press)


def unregister():
    bpy.utils.unregister_class(AK_OT_press)
