"""Commandes de la timeline : les images clés. Lisser, changer de forme, copier, décaler, aligner, aller de l'une à l'autre"""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty
from . import tete_butee, cles_vers, decor_objets, drawings, gestes_cles, marques_calque, tl_data, tl_keys, traj, traj_cles
from .reperes import T
from .tl_ops_base import UNDO, _Keyed, free, influence, opaque


# ---------------------------------------------------------------- clés
class AK_OT_ease(_Keyed, bpy.types.Operator):
    "Lissage de vitesse : arrêt en douceur sur les clés choisies, ou sur toutes celles du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.ease", "Lissage de vitesse", UNDO
    mode: EnumProperty(items=[("BOTH", "Lissage de vitesse", ""), ("IN", "Lissage à l'approche", ""), ("OUT", "Lissage à l'éloignement", "")])

    def execute(self, context):
        q = influence()
        return self.smooth(context, self.mode, q, q)

    def smooth(self, context, mode, a, b):
        n = T().smooth(tl_keys.owners(context), mode, a, b)
        T().redraw()
        if not n:
            self.report({"WARNING"}, "Aucune clé à lisser")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Lissage : {n} clés")
        return {"FINISHED"}


class AK_OT_keys_speed(_Keyed, bpy.types.Operator):
    "Influence de l'arrivée et du départ des clés choisies"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_speed", "Vitesse d'image clé", UNDO
    infl_in: FloatProperty(name="Influence entrante (%)", default=33.33, min=.1, max=100)
    infl_out: FloatProperty(name="Influence sortante (%)", default=33.33, min=.1, max=100)

    def ask(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=280)

    def execute(self, context):
        return AK_OT_ease.smooth(self, context, "BOTH", self.infl_in, self.infl_out)


KINDS = [("LINEAR", "Linéaire", "Vitesse constante d'une clé à l'autre"), ("AUTO", "Bézier automatique", "Courbe douce, réglée toute seule"), ("CONT", "Bézier continu", "Les deux poignées restent alignées"),
         ("BEZIER", "Bézier", "Les deux poignées sont libres"), ("HOLD", "Maintien", "La valeur reste jusqu'à la clé suivante"), ("TOGGLE_HOLD", "Activer/désactiver le maintien", "")]


class AK_OT_keys_kind(_Keyed, bpy.types.Operator):
    "Interpolation des clés choisies, ou de toutes celles du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_kind", "Interpolation d'image clé", UNDO
    kind: EnumProperty(items=KINDS)

    @classmethod
    def description(cls, context, p):
        return next(k[2] for k in KINDS if k[0] == p.kind) or cls.__doc__

    def execute(self, context):
        K = tl_keys.aimed(context, tl_keys.owners(context))
        if not K:
            self.report({"WARNING"}, "Aucune clé à changer")
            return {"CANCELLED"}
        T().set_shape(K, self.kind)
        T().redraw()
        return {"FINISHED"}


class AK_MT_keys_kind(bpy.types.Menu):
    bl_idname, bl_label = "AK_MT_keys_kind", "Image clé"

    def draw(self, context):
        l = self.layout
        for k, n, _d in KINDS[:-1]:
            l.operator("nemo_kit.keys_kind", text=n).kind = k
        l.separator()
        for k, n in (("BOTH", "Lissage de vitesse"), ("IN", "Lissage à l'approche"), ("OUT", "Lissage à l'éloignement")):
            l.operator("nemo_kit.ease", text=n).mode = k
        l.operator("nemo_kit.keys_speed", text="Vitesse d'image clé…")
        l.separator()
        l.operator("nemo_kit.press", text="Copier").do = "COPY"
        l.operator("nemo_kit.erase", text="Supprimer")


class AK_OT_keys_menu(_Keyed, bpy.types.Operator):
    "Ouvrir le menu des images clés"
    bl_idname, bl_label = "nemo_kit.keys_menu", "Interpolation d'image clé"

    def execute(self, context):
        bpy.ops.wm.call_menu(name="AK_MT_keys_kind")
        return {"FINISHED"}


class AK_OT_keys_copy(_Keyed, bpy.types.Operator):
    "Copier les clés choisies"
    bl_idname, bl_label = "nemo_kit.keys_copy", "Copier les clés"

    def execute(self, context):
        return drawings.copy(self, context)


class AK_OT_keys_paste(_Keyed, bpy.types.Operator):
    "Coller les clés à la tête de lecture, sur les calques choisis. Celles de plusieurs calques s'y rangent dans l'ordre de la liste, de haut en bas"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_paste", "Coller les clés", UNDO

    def execute(self, context):
        r, n = drawings.paste(self, context), cles_vers.sans_place(context)
        if n and "FINISHED" in r:
            self.report({"INFO"}, f"{n} calque{'s' * (n > 1)} copié{'s' * (n > 1)} sans place : choisir autant de calques que de calques copiés")
        return r


class AK_OT_keys_nudge(_Keyed, bpy.types.Operator):
    "Décaler dans le temps les clés choisies, ou toutes celles du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_nudge", "Décaler les clés", UNDO
    frames: IntProperty(name="Images", default=1)

    def execute(self, context):
        K = tl_keys.aimed(context, tl_keys.owners(context))
        if not K:
            return {"CANCELLED"}
        for _fc, k in K:
            tl_keys.shift(k, self.frames)
        gestes_cles.finish(K)
        T().redraw()
        return {"FINISHED"}


class AK_OT_keys_align(_Keyed, bpy.types.Operator):
    "Aligner dans le temps les clés choisies"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_align", "Aligner les clés", UNDO
    mode: EnumProperty(items=[("LEFT", "Sur la première", ""), ("CENTER", "Au milieu", ""), ("RIGHT", "Sur la dernière", "")])

    def execute(self, context):
        K = T().picked_keys(context)
        if len(K) < 2:
            self.report({"WARNING"}, "Choisir au moins deux clés")
            return {"CANCELLED"}
        X = [k.co.x for _fc, k in K]
        goal = {"LEFT": min(X), "RIGHT": max(X), "CENTER": round((min(X) + max(X)) / 2)}[self.mode]
        rows = {}
        for fc, k in K:
            rows.setdefault(fc.as_pointer(), (fc, []))[1].append(k)
        for fc, L in rows.values():                     # une seule clé par courbe peut tenir à cette image
            k = min(L, key=lambda k: abs(k.co.x - goal))
            if not any(q != k and abs(q.co.x - goal) < tl_keys.BY_FRAME for q in fc.keyframe_points):
                tl_keys.shift(k, goal - k.co.x)
            fc.update()
        T().redraw()
        return {"FINISHED"}


def stops(context, L):
    """Là où la tête de lecture s'arrête : clés, bords de ces calques, marqueurs"""
    t = T()
    with drawings.without("HIDDEN"):                    # les dessins comptent quand leur ligne est ouverte
        t.here(context, L[0]) if L else None
        X = {k.co.x + t.late(o, fc.data_path) for o in L for fc in t.all_curves([o]) for k in fc.keyframe_points}
    X |= {m.frame for m in context.scene.timeline_markers}
    for o in L:
        X |= {m["f"] + t.late(o, t.BAR) for m in marques_calque.of(o)}
        if o.ak_duree:
            X |= {o.ak_entree + t.late(o, t.BAR), o.ak_sortie + t.late(o, t.BAR)}
    return X


class AK_OT_keys_jump(_Keyed, bpy.types.Operator):
    "Aller à la clé, au bord de calque ou au marqueur suivant ou précédent"
    bl_idname, bl_label = "nemo_kit.keys_jump", "Aller à la clé voisine"
    next: BoolProperty(default=True)

    def execute(self, context):
        t, sc = T(), context.scene
        f = sc.frame_current
        X = [x for x in stops(context, decor_objets.choisis(context) or t.layers(context)) if (x > f + tl_keys.BY_FRAME if self.next else x < f - tl_keys.BY_FRAME)]
        if not X:
            return {"CANCELLED"}
        f = tete_butee.tient(sc, round(min(X) if self.next else max(X)))
        if f == sc.frame_current:                       # la clé voisine est avant le début de la compo, et on y est déjà
            return {"CANCELLED"}
        sc.frame_set(f)
        return {"FINISHED"}


class AK_OT_tl_go(_Keyed, bpy.types.Operator):
    "Avancer ou reculer la tête de lecture"
    bl_idname, bl_label = "nemo_kit.tl_go", "Déplacer la tête de lecture"
    by: IntProperty(name="Images", options={"SKIP_SAVE"})
    end: EnumProperty(items=[("NO", "Relatif", ""), ("START", "Au début", ""), ("END", "À la fin", ""), ("WORK_IN", "Au début de la zone de travail", ""), ("WORK_OUT", "À la fin de la zone de travail", "")], options={"SKIP_SAVE"})

    def execute(self, context):
        sc = context.scene
        a, b = T().work_span(sc)
        sc.frame_set(tete_butee.tient(sc, {"NO": sc.frame_current + self.by, "START": sc.frame_start, "END": sc.frame_end, "WORK_IN": a, "WORK_OUT": b}[self.end]))
        return {"FINISHED"}


class AK_OT_key_here(_Keyed, bpy.types.Operator):
    "Poser une clé à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.key_here", "Poser une clé", UNDO
    prop: EnumProperty(items=[("P", "Position", ""), ("S", "Échelle", ""), ("R", "Rotation", ""), ("T", "Opacité", "")])

    def execute(self, context):
        t, done = T(), False
        for o in free(context, decor_objets.pris(context.scene) or t.picked_or_active(context)):
            if self.prop == "T" and not opaque(o):
                continue
            if self.prop == "T":
                t.prepare_opacity(o)
            p = t.path_of(o, self.prop)
            done |= tl_data.add_key(o, p, None, t.here(context, o, p))
            t.show(o, t.shown(o) + [p])
            if p == "location" and traj_cles.on(o):
                traj.settle(o)
        t.redraw()
        return {"FINISHED"} if done else {"CANCELLED"}


# ---------------------------------------------------------------- outils de clés
def divide(context):
    """Sépare les dimensions des propriétés affichées qui le peuvent, ou les réunit si toutes le sont déjà"""
    from . import dims, dims_lues
    t = T()
    L = [(o, p) for o in t.picked_or_active(context) for p in t.shown(o) if t.splits(o, p)]
    if not L:                                           # rien d'affiché : montrer d'abord la position
        L = [(o, "location") for o in t.picked_or_active(context) if t.splits(o, "location")]
        for o, p in L:
            t.show(o, t.shown(o) + [p])
    on = not all(p in t.split_of(o) for o, p in L)
    for o, p in L:
        if (p in t.split_of(o)) != on:
            dims.divide(o, p, on) if dims_lues.can(o, p) else t.flip_split(o, p)
    return bool(L)


class AK_OT_divide(bpy.types.Operator):
    "Séparer les dimensions des propriétés affichées, ou les réunir"
    bl_idname, bl_label, bl_options = "nemo_kit.divide", "Séparer les dimensions", UNDO

    def execute(self, context):
        done = divide(context)
        T().redraw()
        return {"FINISHED"} if done else {"CANCELLED"}


def run_tool(context, kind):
    """Un bouton de la barre des clés"""
    N, how = bpy.ops.nemo_kit, ("EXEC_DEFAULT", True)
    if kind == "GRAPH":
        N.graph_switch(*how)
    elif kind == "MENU":
        N.keys_menu(*how)
    elif kind in {"EASE", "IN", "OUT"}:
        N.ease(*how, mode="BOTH" if kind == "EASE" else kind)
    elif kind.startswith("ALIGN_"):
        N.keys_align(*how, mode=kind[6:])
    elif kind == "SPLIT":
        N.divide(*how)
    else:
        N.keys_kind(*how, kind=kind)
    T().redraw()
