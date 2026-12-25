"""Le volet « Jeu de dessins » : une vignette par dessin, le numéro et ses clés, l'os à suivre et la réglette des angles. Et les commandes pour faire ou défaire un jeu.
Les vignettes se peignent pendant un temps mort, comme celles de la planche."""
import time
import bpy
import bpy.utils.previews
import numpy as np
from bpy.props import EnumProperty, IntProperty
from . import comp, docking, folders_ops, fx_cartes as cartes, fx_pile, jeu, jeu_dessin, jeu_os, jeu_vignettes as vignettes, peek, planche, planche_traits, planche_vue
from .reperes import T, fr, in_comp

SIZE, WIDE, RULE = planche_vue.SIZE, planche_vue.WIDE, 12        # RULE : au-delà, les parts de la réglette seraient trop fines pour porter leur numéro
LOOK = bpy.types.GreasePencil, bpy.types.Curve, bpy.types.Mesh, bpy.types.Material, bpy.types.World, bpy.types.Image      # ce qui change l'aspect d'un dessin
_pics = None
_state = {"of": None, "keys": [], "todo": {}, "stale": True, "rows": [], "cost": 0.0}
_choix = []                                             # Blender ne garde pas les textes d'une liste : on les tient pour lui


def current(context):
    """Ce qui commande le jeu choisi, ou celui dont on a choisi un dessin ; None sans jeu"""
    o = context.object
    return jeu.of(o, context.scene)[0] if o is not None and o.select_get() and in_comp(context.scene) else None


# ---------------------------------------------------------------- les vignettes
def _what(scene, o):
    return scene.name, o.name, o[jeu.MARK]


def read(context, o):
    t0, L = time.perf_counter(), vignettes.dessins(o, context.scene)
    B = [planche_vue._bounds(S) for _n, S in L if S]
    box = planche_traits.frame(B)
    ground = planche_traits.ground(planche.as_seen((*comp.get_background(context.scene), 1)), [S for _n, S in L])
    keys = [f"{vignettes.empreinte(S)}:{box}:{ground}" for _n, S in L]
    _state.update(of=_what(context.scene, o), keys=keys, stale=False, cost=time.perf_counter() - t0, todo={k: (S, box, ground) for k, (_n, S) in zip(keys, L) if k not in _pics})


def _tick():
    if _pics is None:
        return None
    if planche_vue.busy():
        return .4
    t0, o = time.perf_counter(), current(bpy.context)
    if o is None:
        return None
    if _state["stale"] or _state["of"] != _what(bpy.context.scene, o):
        read(bpy.context, o)
    while _state["todo"]:
        k, (S, box, ground) = _state["todo"].popitem()
        if len(_pics) > planche_vue.KEEP:
            _pics.clear()
            _state["stale"] = True
        if k not in _pics:
            p = _pics.new(k)
            p.image_size = SIZE, SIZE
            p.image_pixels_float.foreach_set(vignettes.peint(S, box, SIZE, ground).astype(np.float32).ravel())
        if time.perf_counter() - t0 > planche_vue.ROOM:
            break
    planche_vue.redraw()
    return .02 if _state["todo"] else None


def ask():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=max(planche_vue.PAUSE, min(2.0, 8 * _state["cost"])))


@bpy.app.handlers.persistent
def _changed(_scene, dg=None):
    if not _state["stale"] and (dg is None or any(isinstance(u.id, LOOK) or u.is_updated_transform and jeu.VIEW in u.id for u in dg.updates)):
        _state["stale"] = True
        planche_vue.redraw()


# ---------------------------------------------------------------- le volet
class AK_PT_jeu(bpy.types.Panel):
    bl_label = "Jeu de dessins"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Propriétés"
    bl_order = 0

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and current(context) is not None

    def draw(self, context):
        o = current(context)
        if _state["of"] != _what(context.scene, o) or _state["stale"] or _state["todo"]:
            ask()
        names, now = jeu.noms(o), jeu.numero(o)
        self.pictures(context, names, now, _state["keys"] if _state["of"] == _what(context.scene, o) else [])
        l = self.layout
        l.context_pointer_set("object", o)              # le chronomètre et les flèches règlent le jeu, même quand c'est un de ses dessins qui est choisi
        i, t = jeu.lu(o)["n"], T()
        r, p = l.row(align=True), [jeu.chemin(o)]
        on = cartes.watch(r, o, p, t)
        s = r.split(factor=cartes.NAME, align=True)
        s.label(text=fx_pile.title(o, i, "menu"), translate=False)
        s.label(text=f"{now} · {names[now - 1]}" if 0 < now <= len(names) else str(now), translate=False)
        cartes.tail(r, o, p, on, t)
        self.follow(l.column(align=True), o, len(names), now)
        l.operator("nemo_kit.jeu", text="Défaire le jeu", icon="X").do = "UNDO"

    def pictures(self, context, names, now, keys):
        unit = 20 * context.preferences.system.ui_scale
        n = max(2, round((context.region.width / unit * 20 - 30) / WIDE))
        tall, g = (context.region.width / unit - 2.2) / n, self.layout.column(align=True)
        _state["rows"] = []
        for a in range(0, len(names), n):
            row = g.row(align=True)
            for k in range(a, min(a + n, len(names))):
                q, pic = row.column(align=True), _pics.get(keys[k]) if k < len(keys) else None
                q.template_icon(pic.icon_id if pic else 0, scale=tall)
                q.operator("nemo_kit.jeu_choix", text=names[k], translate=False, depress=k + 1 == now).n = k + 1
            for _k in range(a + n - len(names)):
                row.column(align=True).label(text="")
            _state["rows"].append((tall + 1, [k + 1 if k < len(names) else 0 for k in range(a, a + n)]))

    def follow(self, c, o, n, now):
        if not jeu_os.suit(o):
            c.operator("nemo_kit.jeu_suivre", text="Suivre un os…", icon="BONE_DATA")
            return
        who, x, a, b = jeu_os.lu(o)
        r = c.row(align=True)
        r.operator("nemo_kit.jeu_suivre", text=who or "L'os a disparu", icon="BONE_DATA" if who else "ERROR", translate=not who)
        r.operator("nemo_kit.jeu", text="", icon="X").do = "FREE"
        r = c.row(align=True)
        r.prop(o, f'["{jeu_os.DE}"]', text="De")
        r.prop(o, f'["{jeu_os.A}"]', text="À")
        c.separator(factor=.5)
        r = c.row(align=True)                           # la réglette : une part par dessin, celle du moment enfoncée ; dessous, où en est l'angle
        for k in range(1, n + 1) if n <= RULE else ():
            r.operator("nemo_kit.jeu_choix", text=str(k), depress=k == now).n = k
        part = (x - a) / (b - a) if a != b else 0.0
        c.progress(factor=min(1.0, max(0.0, part)), text=f"{fr(x, 0)}°", type="BAR")


def under(context, event):
    """Le dessin dont la vignette est sous la souris, ou 0"""
    r, unit = context.region, 20 * context.preferences.system.ui_scale
    P = peek.panel(r, "AK_PT_jeu") if r and r.type == "UI" else None
    if P is None or P[6]:
        return 0
    pad = .5 * unit
    x, y, wide = event.mouse_region_x - P[1] - pad, P[5] - pad - event.mouse_region_y, P[3] - P[1] - 2 * pad
    for h, ranks in _state["rows"]:
        if 0 <= y < h * unit:
            return ranks[int(x / wide * len(ranks))] if 0 <= x < wide else 0
        y -= h * unit
    return 0


# ---------------------------------------------------------------- les commandes
class AK_OT_jeu(bpy.types.Operator):
    "Un seul des calques du dossier, ou des dessins du calque, se montre à la fois. Lequel : un numéro, qui prend des clés ou suit un os"
    bl_idname = "nemo_kit.jeu"
    bl_label = "Faire un jeu de dessins"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[(k, k, "") for k in ("MAKE", "UNDO", "FREE")], options={"SKIP_SAVE"})
    TIPS = {"UNDO": "Tous les dessins se montrent de nouveau. Le numéro et ses clés s'en vont", "FREE": "Ne plus suivre l'os : le dessin du moment reste, et les clés d'avant reviennent"}

    @classmethod
    def description(cls, _c, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    def execute(self, context):
        o = context.object
        if self.do == "MAKE":
            x = jeu_dessin.source(o, context.scene)
            if x is None:
                self.report({"WARNING"}, "C'est déjà un jeu de dessins" if jeu.lu(o) else "Choisis un dossier, ou un calque dessiné")
                return {"CANCELLED"}
            k, said = jeu_dessin.faire(context, x)
            if k is None:
                self.report({"WARNING"}, said)
                return {"CANCELLED"}
            T().pick(context, [k])
        else:
            k = jeu.of(o, context.scene)[0]
            if k is None:
                self.report({"WARNING"}, "Choisis un jeu de dessins")
                return {"CANCELLED"}
            jeu_dessin.defaire(context, k) if self.do == "UNDO" else jeu_os.lacher(k)
        _state["stale"] = True
        T().redraw()
        planche_vue.redraw()
        return {"FINISHED"}


class AK_OT_jeu_choix(bpy.types.Operator):
    "Montrer ce dessin, avec une clé si le chronomètre est allumé. Alt : aller le retoucher"
    bl_idname = "nemo_kit.jeu_choix"
    bl_label = "Montrer ce dessin"
    bl_options = {"REGISTER", "UNDO"}
    n: IntProperty(options={"SKIP_SAVE"})
    go: bpy.props.BoolProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.go = event.alt
        return self.execute(context)

    def execute(self, context):
        s, o = context.scene, jeu.of(context.object, context.scene)[0]
        if o is None or not 0 < self.n <= len(jeu.noms(o)):
            return {"CANCELLED"}
        if self.go:
            if o.type == "GREASEPENCIL":
                T().pick(context, [o])
                s.frame_set(jeu.lu(o)["m"][self.n - 1][1])
            else:
                c = next(c for c, k in jeu.jeux(s).items() if k == o)
                x = jeu.membres(jeu.dossiers_lus.tree(s), c)[self.n - 1][0]
                T().pick(context, [jeu.dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x])
        elif jeu_os.suit(o):
            self.report({"INFO"}, "Ce jeu suit un os : c'est son angle qui choisit le dessin")
            return {"CANCELLED"}
        else:
            jeu_dessin.montre(context, o, self.n)
        T().refresh_visibility(s)
        T().redraw()
        planche_vue.redraw()
        return {"FINISHED"}


class AK_OT_jeu_clic(bpy.types.Operator):
    "Un clic sur une vignette"
    bl_idname = "nemo_kit.jeu_clic"
    bl_label = "Cliquer une vignette du jeu"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        n = under(context, event)
        if not n:
            return {"PASS_THROUGH"}
        bpy.ops.nemo_kit.jeu_choix("EXEC_DEFAULT", True, n=n, go=event.alt)
        return {"FINISHED"}


def _cibles(_self, context):
    o = jeu.of(context.object, context.scene)[0] if context and context.object else None
    _choix[:] = [(k, f"{x.name} · {nom}", "") for k, nom, x in jeu_os.cibles(context.scene, o)] if o else []
    return _choix


class AK_OT_jeu_suivre(bpy.types.Operator):
    "Le dessin dépend de l'angle d'un os, de deux pins de Shapper, ou de la rotation d'un calque"
    bl_idname = "nemo_kit.jeu_suivre"
    bl_label = "Suivre un os"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "cible"
    cible: EnumProperty(items=_cibles, name="À suivre")

    def invoke(self, context, _event):
        if not _cibles(self, context):
            self.report({"INFO"}, "Rien à suivre ici : pose un os avec Shapper, ou fais tourner un calque")
            return {"CANCELLED"}
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        o = jeu.of(context.object, context.scene)[0]
        if o is None or not jeu_os.suivre(o, self.cible):
            return {"CANCELLED"}
        T().refresh_visibility(context.scene)
        T().redraw()
        planche_vue.redraw()
        return {"FINISHED"}


def in_menu(l, context):
    """La ligne du menu d'un dossier ou d'un calque dessiné"""
    o = context.object
    if o is not None and jeu.lu(o):
        l.operator("nemo_kit.jeu", text="Défaire le jeu de dessins").do = "UNDO"
    elif jeu_dessin.source(o, context.scene) is not None:
        l.operator("nemo_kit.jeu").do = "MAKE"


def cartes_dites(o):
    """Le numéro du jeu se règle dans son volet : pas de carte en plus dans Options d'effet"""
    d = jeu.lu(o)
    return {d["n"]} if d else set()


FIND = [("Faire un jeu de dessins", "jeu dessins changer remplacer substitution swap main bouche tete vues poses un seul a la fois dossier", "nemo_kit.jeu", {"do": "MAKE"}, 0),
        ("Défaire le jeu de dessins", "jeu dessins enlever tout montrer", "nemo_kit.jeu", {"do": "UNDO"}, 0),
        ("Suivre un os", "jeu dessins os angle rotation piloter pilote poignet tete lier", "nemo_kit.jeu_suivre", {}, 0)]
classes = (AK_PT_jeu, AK_OT_jeu, AK_OT_jeu_choix, AK_OT_jeu_clic, AK_OT_jeu_suivre)
HOOKS = ("depsgraph_update_post", "undo_post", "redo_post", "load_post")
_keys = []


def register():
    global _pics
    for c in classes:
        bpy.utils.register_class(c)
    _pics = bpy.utils.previews.new()
    cartes.ailleurs.append(cartes_dites)
    folders_ops.EN_PLUS.append(in_menu)
    for h in HOOKS:
        getattr(bpy.app.handlers, h).append(_changed)
    kc = None if bpy.app.background else bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")
        _keys.append((km, km.keymap_items.new("nemo_kit.jeu_clic", "LEFTMOUSE", "PRESS", any=True)))


def unregister():
    global _pics
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    for h in HOOKS:
        L = getattr(bpy.app.handlers, h)
        if _changed in L:
            L.remove(_changed)
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    cartes.ailleurs.remove(cartes_dites)
    folders_ops.EN_PLUS.remove(in_menu)
    bpy.utils.previews.remove(_pics)
    _pics = None
    vignettes.oublie()
    _state.update(of=None, keys=[], todo={}, stale=True, rows=[])
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
