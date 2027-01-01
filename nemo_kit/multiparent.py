"""Multi Parent : un calque suit plusieurs parents, chacun avec une influence de 0 à 100 % qui s'anime, et passe de l'un à l'autre sans sauter.
Tant qu'il n'a qu'un parent, à 100 % et sans clé, c'est le parentage habituel : rien n'est ajouté.
Sinon le calque devient l'enfant d'un « support » invisible, qui n'est dans aucune compo. Pour chaque parent, une « attache » (un objet vide, enfant de ce parent)
retient où le calque se trouvait par rapport à lui ; le support mélange les attaches avec des contraintes natives, dosées par les influences.
Les clés de Position, Rotation et Échelle ne sont jamais touchées, et le rendu marche sans Nemo Kit."""
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty, StringProperty
from . import hors_saisie, units
from .parents_commandes import add, before_set, channel, pass_to, refuse, relink, remove, set_value, show
from .parents_lus import ALL, EPS, FLAG, HEAD, MOST, POS, SIZE, TURN, flags, hook, label, main, number, nums, on, path, paths, reaches, value, words
from .parents_passages import _remember, now, settle
from .parents_pose import _busy, _last, ensure, free, rest, sweep
from .reperes import T, in_comp


# ---------------------------------------------------------------- opérateurs
DO = (("ADD", "Ajouter un parent", "Le calque suit ce parent en plus des autres. Il ne bouge pas à l'image affichée"),
      ("PASS", "Passer à ce parent ici", "Pose des clés d'influence à la tête de lecture : le calque quitte ses parents pour celui-ci, sans sauter"),
      ("NONE", "Lâcher ses parents ici", "Pose des clés d'influence à la tête de lecture : à partir d'ici, le calque ne suit plus personne et reste où il est"),
      ("REMOVE", "Retirer ce parent", "Le calque ne suit plus ce parent"),
      ("CHANNEL", "Suivre", "Suivre ou non la position, la rotation ou l'échelle de ce parent"),
      ("RELINK", "Refaire les raccords", "Après avoir changé le mouvement d'un parent : à chaque passage, le calque repart de là où il est"),
      ("CLEAR", "Aucun parent", "Retire tous les parents et leurs clés d'influence. Le calque reste où il est"),
      ("SHOW", "Afficher les influences", "Montre une ligne par parent dans la timeline"))


@hors_saisie.finit()
class AK_OT_parents(bpy.types.Operator):
    "Plusieurs parents pour un calque"
    bl_idname = "nemo_kit.parents"
    bl_label = "Multi Parent"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(name="Action", items=DO, options={"SKIP_SAVE"})
    name: StringProperty(name="Parent", options={"SKIP_SAVE"})
    bone: StringProperty(name="Os", options={"SKIP_SAVE"})
    names: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    i: IntProperty(options={"HIDDEN", "SKIP_SAVE"})
    bit: IntProperty(options={"HIDDEN", "SKIP_SAVE"})
    fade: IntProperty(name="Fondu", description="Durée du passage, en images. 0 : d'un coup", default=-1, min=-1, max=500, options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and hors_saisie.libre(context)

    def invoke(self, context, event):
        if self.do in {"ADD", "PASS"} and not self.name:
            return bpy.ops.nemo_kit.parent_find("INVOKE_DEFAULT", do=self.do)
        return self.execute(context)

    def draw(self, context):
        if self.do in {"PASS", "NONE"}:
            self.layout.prop(self, "fade")

    def execute(self, context):
        from . import dossier, parents_lus, precomp
        s, t = context.scene, T()
        L = [o for o in map(s.objects.get, self.names.split("\n")) if o] if self.names else [o for o in t.picked_layers(context) if dossier.LOW not in o]
        L = [o for o in L if not o.hide_select]
        if not L:
            self.report({"WARNING"}, "Choisir d'abord un calque")
            return {"CANCELLED"}
        if self.fade < 0:
            self.fade = context.window_manager.ak_mp_fade
        x = s.objects.get(self.name)
        if x is None and self.name in bpy.data.collections:
            x = precomp.make(s, bpy.data.collections[self.name])
        if self.do in {"ADD", "PASS"} and x is None:
            self.report({"WARNING"}, "Parent introuvable")
            return {"CANCELLED"}
        bad, good = "", 0
        for o in L:
            why = ""
            if self.do == "ADD":
                why = refuse(o, x, self.bone)
                if not why:
                    add(o, x, self.bone)
            elif self.do in {"PASS", "NONE"}:
                why = pass_to(o, x if self.do == "PASS" else None, self.bone, self.fade)
            elif self.do == "REMOVE":
                remove(o, self.i)
            elif self.do == "CHANNEL":
                why = "" if channel(o, self.i, self.bit) else "Il faut suivre au moins une chose. Pour ne plus rien suivre : retirer ce parent"
            elif self.do == "RELINK":
                relink(o)
            elif self.do == "CLEAR":
                free(o) if on(o) else t.attach(o, None)
            else:
                ensure(o) if not on(o) and parents_lus.up(o) else None
                show(o) if on(o) else None
            bad, good = why or bad, good + (not why)
        if bad:
            self.report({"WARNING"}, bad)
        now(s)
        t.redraw()
        return {"FINISHED"} if good else {"CANCELLED"}


_items = []


def _choices(self, context):
    """Calques, dossiers et os qui peuvent devenir parent"""
    from . import dossier
    L = [o for o in T().picked_layers(context)] if T() else []
    _items[:] = []
    for o in T().layers(context) if T() else ():
        if o in L or any(reaches(o, q) for q in L):
            continue
        _items.append((o.name, o.name, ""))
        if o.type == "ARMATURE" and not dossier.is_ctl(o):
            _items.extend((f"{o.name}\n{b.name}", f"{o.name} : {b.name}", "") for b in o.data.bones)
    return _items or [("", "Aucun autre calque", "")]


class AK_OT_parent_find(bpy.types.Operator):
    "Choisir un parent dans une liste, en tapant quelques lettres"
    bl_idname = "nemo_kit.parent_find"
    bl_label = "Choisir un parent"
    bl_options = {"INTERNAL"}
    bl_property = "who"
    do: StringProperty(default="ADD", options={"SKIP_SAVE"})
    who: EnumProperty(name="Parent", items=_choices)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not self.who:
            return {"CANCELLED"}
        name, _s, bone = self.who.partition("\n")
        return bpy.ops.nemo_kit.parents("EXEC_DEFAULT", True, do=self.do, name=name, bone=bone)


class AK_MT_parents(bpy.types.Menu):
    bl_label = "Parents"

    def draw(self, context):
        from . import parents_lus
        l, o = self.layout, context.object
        if o is None:
            l.label(text="Choisir d'abord un calque", icon="INFO")
            return
        l.operator_context = "INVOKE_DEFAULT"
        many, one = on(o), parents_lus.up(o)
        for i in nums(o) if many else [1] if one else []:
            r = l.operator("nemo_kit.parents", text=f"Passer à « {label(o, i)} » ici", icon="RADIOBUT_ON" if value(o, i) > EPS else "RADIOBUT_OFF", translate=False)
            k = hook(o, i) if many else o
            r.do, r.name, r.bone = "PASS", k.parent.name if k.parent else "", k.parent_bone if k.parent_type == "BONE" else ""
        l.operator("nemo_kit.parents", text="Passer à un autre parent ici…", icon="FORWARD").do = "PASS"
        if many or one:
            l.operator("nemo_kit.parents", text="Lâcher ses parents ici", icon="UNLINKED").do = "NONE"
        l.prop(context.window_manager, "ak_mp_fade")
        l.separator()
        l.operator("nemo_kit.parents", text="Ajouter un parent…", icon="ADD").do = "ADD"
        if many:
            for i in nums(o):
                r = l.operator("nemo_kit.parents", text=f"Retirer « {label(o, i)} »", icon="REMOVE", translate=False)
                r.do, r.i = "REMOVE", i
        if many or one:
            l.operator("nemo_kit.parents", text="Aucun parent", icon="X").do = "CLEAR"
            l.separator()
            l.operator("nemo_kit.parents", text="Afficher les influences").do = "SHOW"
        if many:
            l.operator("nemo_kit.parents", text="Refaire les raccords").do = "RELINK"


# ---------------------------------------------------------------- panneau Propriétés
def draw(lay, context, o):
    """Une ligne par parent : chronomètre, nom, influence, ce qu'on en suit"""
    from . import parents_lus
    many = on(o)
    N = nums(o) if many else [1] if parents_lus.up(o) else []
    c = lay.column(align=True)
    h = c.row(align=True)
    h.label(text="Parents" if len(N) > 1 else "Parent")
    if not N:
        h.operator_context = "INVOKE_DEFAULT"
        h.operator("nemo_kit.parents", text="Ajouter…").do = "ADD"
        return
    h.prop(context.window_manager, "ak_mp_fade", text="Fondu")
    h.menu("AK_MT_parents", text="", icon="DOWNARROW_HLT")
    for i in N:
        r = c.row(align=True)
        keyed = many and bool(T().curves_for(o, path(i)))
        w = r.operator("nemo_kit.parent_watch", text="", icon="PREVIEW_RANGE", emboss=keyed, depress=keyed)
        w.i = i
        q = r.row(align=True)
        q.active = value(o, i) > EPS
        x = q.operator("nemo_kit.parents", text=label(o, i), translate=False)
        k = hook(o, i) if many else o
        x.do, x.name, x.bone = "PASS", k.parent.name if k.parent else "", k.parent_bone if k.parent_type == "BONE" else ""
        q = r.row(align=True)
        q.scale_x = .8
        q.prop(o, f"ak_influence_{i}", text="")
        v = flags(k) if many else ALL
        for bit, ico in ((POS, "CON_LOCLIKE"), (TURN, "CON_ROTLIKE"), (SIZE, "CON_SIZELIKE")):
            z = r.operator("nemo_kit.parents", text="", icon=ico, depress=bool(v & bit))
            z.do, z.i, z.bit = "CHANNEL", i, bit
        z = r.operator("nemo_kit.parents", text="", icon="X")
        z.do, z.i = "REMOVE", i
    r = c.row(align=True)
    r.operator_context = "INVOKE_DEFAULT"
    r.operator("nemo_kit.parents", text="Ajouter…", icon="ADD").do = "ADD"
    r.operator("nemo_kit.parents", text="Passer à… ici", icon="FORWARD").do = "PASS"


class AK_OT_parent_watch(bpy.types.Operator):
    "Chronomètre : anime l'influence de ce parent à partir d'ici, ou retire ses clés"
    bl_idname = "nemo_kit.parent_watch"
    bl_label = "Animer l'influence"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(default=1, options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.object is not None and bool(T()) and context.mode == "OBJECT"

    def execute(self, context):
        from .chrono import stopwatch
        o = context.object
        ensure(o)
        if self.i not in nums(o):
            return {"CANCELLED"}
        stopwatch(context, o, path(self.i))
        now()
        show(o)
        rest(o)
        T().redraw()
        return {"FINISHED"}


def _field(i):
    def put(o, v):
        set_value(o, i, v)
        if on(o):
            units._key(o, path(i), None)
    return lambda o: value(o, i), put


# ---------------------------------------------------------------- tenir à jour
@bpy.app.handlers.persistent
def _watch(scene, *_a):
    try:
        if not _busy[0] and hasattr(scene, "objects") and FLAG in scene and scene == bpy.context.scene and not bpy.app.is_job_running("RENDER"):
            settle(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _moved(scene, *_a):
    if FLAG in scene and not _busy[0] and scene == bpy.context.scene and not bpy.app.is_job_running("RENDER"):
        for o in scene.objects:
            if on(o):
                _remember(o)


@bpy.app.handlers.persistent
def _before(*_a):
    """Avant un rendu ou un enregistrement"""
    s = bpy.context.scene
    if s is not None and FLAG in s:
        settle(s)
        sweep()


@bpy.app.handlers.persistent
def _loaded(*_a):
    _last.clear()


FIND = [("Multi Parent : ajouter un parent…", "Multi Parent, multiparent, parent, link, pick whip, plusieurs parents, parentage", "nemo_kit.parents", {"do": "ADD"}, 0),
        ("Multi Parent : passer à ce parent ici…", "Multi Parent, switch parent, animate parent, changer de parent, attraper, lâcher, parent animé, fondu", "nemo_kit.parents", {"do": "PASS"}, 0),
        ("Multi Parent : lâcher ses parents ici", "Multi Parent, unparent, no parent, aucun parent, détacher", "nemo_kit.parents", {"do": "NONE"}, 0),
        ("Multi Parent : afficher les influences", "Multi Parent, influence, weight, poids", "nemo_kit.parents", {"do": "SHOW"}, 0),
        ("Multi Parent : refaire les raccords", "Multi Parent, relink, jump, saut", "nemo_kit.parents", {"do": "RELINK"}, 0)]
classes = (AK_OT_parents, AK_OT_parent_find, AK_OT_parent_watch, AK_MT_parents)
HOOKS = (("depsgraph_update_post", _watch), ("frame_change_post", _moved), ("save_pre", _before), ("render_init", _before), ("load_post", _loaded))


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for i in range(1, MOST + 1):
        g, s = _field(i)
        setattr(bpy.types.Object, f"ak_influence_{i}", FloatProperty(name="Influence", description="Part de ce parent dans le mouvement du calque", get=g, set=s, min=0, max=100, precision=0, subtype="PERCENTAGE", options={"SKIP_SAVE"}))
    bpy.types.WindowManager.ak_mp_fade = IntProperty(name="Fondu du passage (images)", description="Durée du passage d'un parent à l'autre, en images. 0 : d'un coup", default=0, min=0, max=500)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    del bpy.types.WindowManager.ak_mp_fade
    for i in range(1, MOST + 1):
        delattr(bpy.types.Object, f"ak_influence_{i}")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
