"""Petites commandes d'After : outils, aller au point d'entrée, pousser au pixel, dupliquer, aligner, plume."""
import json
import bpy
from bpy.props import BoolProperty, FloatProperty, StringProperty
from . import tete_butee, curves, fx_pile, hors_saisie, matieres_copie, parents_passages, temps_video, video_branche
from .fx import rebuild
from .reperes import T, comp_view, in_comp, in_timeline, voisine


def timeline_area(context):
    """De quoi agir dans la timeline, même détachée, ou None"""
    return voisine(context, "DOPESHEET_EDITOR", lambda a: a.spaces.active.mode != "TIMELINE")


DIALOGS = {"nemo_kit.stretch", "nemo_kit.solid", "nemo_kit.still", "nemo_kit.comp_new", "nemo_kit.keys_speed", "nemo_kit.cascade", "nemo_kit.keys_menu", "nemo_kit.layer_rename", "nemo_kit.help_keys", "nemo_kit.expression", "nemo_kit.find", "nemo_kit.import_footage", "nemo_kit.import_figma", "nemo_kit.figma_key", "nemo_kit.vectorize", "nemo_kit.other_project", "nemo_kit.go_time", "nemo_kit.quick_expr", "nemo_kit.replace"}


class AK_OT_key(bpy.types.Operator):
    "Commande du kit"
    bl_idname = "nemo_kit.key"
    bl_label = "Commande du kit"
    bl_options = {"UNDO"}                               # sinon Cmd+Z ignorerait ce qui part de la compo
    op: StringProperty()
    args: StringProperty(default="{}")
    tl: BoolProperty(description="À exécuter dans la timeline")

    def invoke(self, context, event):
        # venue d'un menu, la commande vaut partout ; venue d'une touche, dans la compo seulement. Pas de réglage pour les distinguer : Blender n'écrirait plus la touche dans le menu
        menu = event.type == "LEFTMOUSE" or context.area is None or context.area.type not in {"VIEW_3D", "IMAGE_EDITOR"}
        if not (menu and in_comp(context.scene)) and not comp_view(context):
            return {"PASS_THROUGH"}
        if self.op not in DIALOGS:
            return self.execute(context)
        args = {k: getattr(self, k) for k in ("op", "args", "tl")}
        where = {"window": context.window, "area": context.area, "region": context.region}

        def later():                                    # ouverte pendant l'appui, la fenêtre se refermerait aussitôt
            with bpy.context.temp_override(**where):
                bpy.ops.nemo_kit.key("EXEC_DEFAULT", **args)
        bpy.app.timers.register(later, first_interval=.01)
        return {"FINISHED"}

    def execute(self, context):
        mod, name = self.op.split(".")
        fn = getattr(getattr(bpy.ops, mod), name)
        try:
            if self.tl:
                a = timeline_area(context)
                if a is None:
                    self.report({"INFO"}, "Ouvrir d'abord la timeline")
                    return {"CANCELLED"}
                with context.temp_override(**a):
                    r = fn("INVOKE_DEFAULT", **json.loads(self.args))
            else:
                r = fn("INVOKE_DEFAULT", **json.loads(self.args))
            if r == {"CANCELLED"}:                      # rien n'a changé : pas d'étape d'annulation vide
                return r
        except RuntimeError as e:
            self.report({"INFO"}, str(e).strip().splitlines()[-1])
            return {"CANCELLED"}
        return {"FINISHED"}


class AK_OT_reveal_fx(bpy.types.Operator):
    "Afficher les effets du calque dans la timeline (E)"
    bl_idname = "nemo_kit.reveal_fx"
    bl_label = "Afficher les effets"

    def execute(self, context):
        t = T()
        want = {o: fx_pile.paths(o) for o in t.picked_layers(context) or t.layers(context) if fx_pile.stack(o)}
        if not want:
            return {"PASS_THROUGH"}
        if all(set(t.shown(o)) == set(P) for o, P in want.items()):      # la même touche referme
            want = dict.fromkeys(want, ())
        for o, P in want.items():
            t.show(o, P, keep=True)
        t.redraw()
        return {"FINISHED"}


class AK_OT_goto(bpy.types.Operator):
    "Aller au point d'entrée (I) ou de sortie (O) du calque"
    bl_idname = "nemo_kit.goto"
    bl_label = "Aller au point d'entrée ou de sortie"
    out: BoolProperty()

    @classmethod
    def poll(cls, context):
        return context.object is not None and bool(T())

    def execute(self, context):
        o = context.object
        T().here(context, o)
        context.scene.frame_set(tete_butee.tient(context.scene, T().span_of(o, context.scene)[int(self.out)] + T().late(o, T().BAR)))
        return {"FINISHED"}


class AK_OT_nudge(bpy.types.Operator):
    "Déplacer les calques au pixel (flèches, Maj pour 10)"
    bl_idname = "nemo_kit.nudge"
    bl_label = "Déplacer d'un pixel"
    bl_options = {"REGISTER", "UNDO"}
    x: FloatProperty()
    y: FloatProperty()

    def execute(self, context):
        if not (comp_view(context) or in_timeline(context)):
            return {"PASS_THROUGH"}
        from . import snap
        for o in snap.tops(list(context.selected_objects)):      # un enfant suit déjà son parent
            o.location.x += self.x / 100
            o.location.y -= self.y / 100
            if T():
                T().key_if_animated(context, o, "location", None)
        return {"FINISHED"}


@hors_saisie.finit()
class AK_OT_duplicate(bpy.types.Operator):
    "Dupliquer le calque juste au-dessus, avec ses clés et ses propres couleurs. Si un effet ou un masque est choisi : lui seul"
    bl_idname = "nemo_kit.duplicate"
    bl_label = "Dupliquer"
    bl_options = {"REGISTER", "UNDO"}
    calque: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"}, description="Le calque, même si un de ses effets est choisi")

    @classmethod
    def poll(cls, context):
        return bool(T()) and hors_saisie.libre(context) and bool(context.selected_objects)

    def execute(self, context):
        from . import caches, dossiers_lus, fx_double, masque_vif, precomp
        lost = None if self.calque else fx_double.double(context)                    # un effet, ou un masque, est choisi : c'est lui qu'on double
        if lost is not None or not self.calque and masque_vif.double(context):
            if lost:
                self.report({"WARNING"}, " ; ".join(lost))
            return {"FINISHED"}
        if dossiers_lus.picked(context):                     # un dossier se copie avec tout ce qu'il contient
            copy_whole(context)
            return {"FINISHED"}
        from . import maille_calque, rig
        for o in T().picked_layers(context):
            o["ak_modele"] = o.name                     # la copie saura de qui elle vient
        was = T().picked_layers(context)
        T().copy_layers(self, context)
        for o in was:
            del o["ak_modele"]
        for o in T().picked_layers(context):
            src = o.get("ak_modele")
            if "ak_modele" in o:
                del o["ak_modele"]
            src = bpy.data.objects.get(src or "")
            if src and src != o:
                rig.twin(src, o, context)
                maille_calque.twin(src, o)
                parents_passages.twin({src: o})
            curves.own(o)
            avant = [s.material for s in o.material_slots]
            for s in o.material_slots:
                if s.material and not s.material.get("ak_interne"):
                    s.material = s.material.copy()
            matieres_copie.suit(o, dict(zip(avant, (s.material for s in o.material_slots))))
            if "ak_start" in o and temps_video.source(o) == o:
                video_branche.bind(o, context.scene)
            if o.get("ak_fx") or o.get("ak_fxs") or caches.live(o):
                rebuild(o)
        T().redraw()
        return {"FINISHED"}


def copy_whole(context):
    from . import decor_marques, dossier, dossiers_lus, folders, folders_ops, precomp
    scene = context.scene
    nodes, items = dossiers_lus.tree(scene), dossier.items(decor_marques.sans(None, T().picked_layers(context)), scene)
    up = dossiers_lus.parents(nodes)
    items = [x for x in items if not any(a in items for a in folders_ops._ups(x, up))]
    made, twins = [], {}
    for x in items:
        n = ["COLL", x, dossiers_lus.branch(nodes, x)] if isinstance(x, bpy.types.Collection) else ["OBJ", x]
        home = up.get(x)
        tops, tw = precomp.clone([n], home or scene.collection)
        twins.update(tw)
        folders.put(scene, tops, home, x)
        made += tops
    precomp.redo(scene, twins)
    from .empile import sync_stack
    sync_stack(scene)
    T().refresh_visibility(scene)
    T().pick(context, [dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x for x in made])
    T().redraw()
    return made


def _thick(d):
    """La forme a une épaisseur, posée ou animée : Blender la multiplie par le rayon des points"""
    a = d.animation_data
    if d.extrude or d.bevel_depth:
        return True
    return bool(a and (T().curves_for(d, "extrude") or any(v.data_path == "extrude" for v in a.drivers)))


def tight(objs):
    """Points de rayon nul : sinon Blender agrandit le cadre des formes de 100 px, et fausse l'alignement. Une forme épaisse garde les siens, et les retrouve si une version d'avant les a mis à zéro."""
    for o in objs:
        if o.type != "CURVE" or not o.get("ak_calque"):
            continue
        P = [p for sp in o.data.splines for p in sp.bezier_points]
        if _thick(o.data):
            if P and not any(p.radius for p in P):
                for p in P:
                    p.radius = 1
            continue
        for p in P:
            if p.radius:
                p.radius = 0


@bpy.app.handlers.persistent
def _tight_all(*_a):
    tight(bpy.data.objects)


class AK_OT_open_comp(bpy.types.Operator):
    "Ouvrir cette compo"
    bl_idname = "nemo_kit.open_comp"
    bl_label = "Ouvrir la compo"
    name: StringProperty()

    def execute(self, context):
        s = bpy.data.scenes.get(self.name)
        if not s:
            return {"CANCELLED"}
        if s.ak_dans:
            from .dossier_ouvert import enter
            enter(context, None)
        from .comp_layer import settle
        settle(context.scene)                           # ce qu'on vient de changer se voit déjà dans celle qu'on ouvre
        settle(s)
        context.window.scene = s
        return {"FINISHED"}


class AK_OT_place(bpy.types.Operator):
    "Ajouter cet élément à la compo ouverte, au-dessus des calques"
    bl_idname = "nemo_kit.place"
    bl_label = "Ajouter à la compo"
    bl_options = {"REGISTER", "UNDO"}
    path: StringProperty()
    sequence: BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        from . import entree_sortie
        from .footage import MOV, SND, add_image, add_sound
        p = bpy.path.abspath(self.path)
        try:
            o = add_sound(context, p) if p.lower().endswith(SND) else add_image(context, p, self.sequence)
            B = entree_sortie.bornes(p)
            if B and "ak_fps" in o:                     # une entrée et une sortie choisies dans la visionneuse
                entree_sortie.coupe(context, o, B)
        except (RuntimeError, ValueError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


classes = (AK_OT_key, AK_OT_reveal_fx, AK_OT_goto, AK_OT_nudge, AK_OT_duplicate, AK_OT_open_comp, AK_OT_place)


def register():
    bpy.app.handlers.load_post.append(_tight_all)
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    if _tight_all in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_tight_all)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
