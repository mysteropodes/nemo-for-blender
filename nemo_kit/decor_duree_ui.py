"""Tirer la barre d'un objet de la scène 3D dans la timeline : ses bouts pour couper, son milieu pour déplacer avec ses clés. Les mêmes touches que pour un calque la coupent à la tête de lecture."""
import bpy
from . import decor_duree as duree, decor_objets as objets, skin, tl_bords, tl_gestes
from .gestes_cles import finish, put, store
from .reperes import T
from .tl_ops_base import UNDO


def sous(context, mx, my):
    """(objet, "in", "out" ou None pour le milieu) de la barre sous la souris, ou None"""
    t, r, c = T(), context.region, context.scene
    if my >= t.marker_band(r)[0] or not objets.ouvert(c):
        return None
    sub = t.row_at(t.rows(context, r)[1], t.marker_band(r)[0], my)
    if not sub or not sub[1].startswith(objets.OBJ):
        return None
    a, b = duree.montree(c, sub[0])
    x0, x1 = t.x_of(r, a), t.x_of(r, b + 1)
    bord = tl_bords.side_at(mx, x0, x1)
    return (sub[0], bord) if bord or x0 <= mx <= x1 else None


class AK_OT_decor_duree(bpy.types.Operator):
    "Le début et la fin des objets 3D choisis"
    bl_idname, bl_label, bl_options = "nemo_kit.decor_duree", "Durée d'un objet 3D", UNDO
    do: bpy.props.EnumProperty(items=[("TIRE", "Tirer un bout pour couper, le milieu pour déplacer", ""), ("TRIM_IN", "Couper avant", ""), ("TRIM_OUT", "Couper après", ""),
                                      ("MOVE_IN", "Amener l'entrée ici", ""), ("MOVE_OUT", "Amener la sortie ici", ""), ("TOUT", "Durer autant que la scène 3D", "")])

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return bool(objets.pris(context.scene))

    def _pose(self, context, o, a, b):
        rates = duree.donne(context.scene, o, a, b)
        if rates:
            self.report({"WARNING"}, f"« {rates[0].name} » a déjà des clés de visibilité : elles restent, la barre ne le cache pas")

    def execute(self, context):
        c = context.scene
        for o in objets.pris(c):
            (a, b), f = duree.montree(c, o), c.frame_current
            if self.do == "TOUT":
                duree.rend(o)
            elif self.do.startswith("MOVE"):
                d = f - (a if self.do == "MOVE_IN" else b)
                self._pose(context, o, a + d, b + d)
                T().move_keys([o], d)
            elif self.do.startswith("TRIM"):
                self._pose(context, o, *((min(f, b), b) if self.do == "TRIM_IN" else (a, max(f, a))))
        T().redraw()
        return {"FINISHED"}

    # -------------------------------------------------- à la souris
    def invoke(self, context, event):
        z = sous(context, event.mouse_region_x, event.mouse_region_y) if self.do == "TIRE" else None
        if z is None:
            return self.execute(context) if self.do != "TIRE" else {"CANCELLED"}
        c, (o, self.bord) = context.scene, z
        self.seul = o if o in objets.pris(c) and not event.shift else None          # un simple clic sur un objet déjà choisi le garde seul
        if self.seul is None:
            from .decor_liste import choisir
            choisir(context, o, event.shift or event.ctrl or event.oskey)
        self.L = [(q, duree.montree(c, q), duree.duree(q)) for q in objets.pris(c)]
        if not any(q == o for q, _a, _b in self.L):
            return {"FINISHED"}
        self.o, self.x, self.bouge = o, event.mouse_region_x, False
        self.cles = [(fc, k) for q, _a, _b in self.L for fc in T().all_curves([q]) for k in fc.keyframe_points] if self.bord is None else []
        self.avant = store(self.cles)
        context.window_manager.modal_handler_add(self)
        T().redraw()
        return {"RUNNING_MODAL"}

    def _tire(self, context, event):
        t, c = T(), context.scene
        d = round((event.mouse_region_x - self.x) * t.frames_per_pixel(context.region))
        a, b = next(v for q, v, _w in self.L if q == self.o)
        if event.shift:
            d = tl_gestes.magnet(context, {"in": [a], "out": [b + 1]}.get(self.bord, [a, b + 1]), d)[0]
        for q, v, _w in self.L:
            self._pose(context, q, *tl_bords.pull(q, {self.bord} if self.bord else {"in", "out"}, v, d))
        for (_f, k), v in zip(self.cles, self.avant):
            put(k, v, v[0] + d)
        n = duree.montree(c, self.o)[self.bord == "out"]
        return f"{d:+d} image{'s' * (abs(d) > 1)}   Sortie {skin.timecode(c, n)}   (Maj : aimanter)" if self.bord == "out" else f"{d:+d} image{'s' * (abs(d) > 1)}   Entrée {skin.timecode(c, n)}   (Maj : aimanter)"

    def modal(self, context, event):
        if event.type == "MOUSEMOVE":
            if self.bouge or abs(event.mouse_region_x - self.x) >= T().px(3):
                self.bouge = True
                context.area.header_text_set(self._tire(context, event))
                T().redraw()
            return {"RUNNING_MODAL"}
        fini = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not fini and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        context.area.header_text_set(None)
        if not fini and self.bouge:
            for q, _v, w in self.L:
                duree.donne(context.scene, q, *w) if w else duree.rend(q)
            for (_f, k), v in zip(self.cles, self.avant):
                put(k, v, v[0])
        if self.bouge:
            finish(self.cles)
        elif fini and self.seul is not None:
            from .decor_liste import choisir
            choisir(context, self.seul)
        T().redraw()
        return {"FINISHED"} if fini else {"CANCELLED"}


classes = AK_OT_decor_duree,


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
