"""Les commandes des réglages exposés : exposer, ranger, revenir à l'original, lui envoyer une valeur, remplacer une image ou une vidéo, garder et poser une variante."""
import json
import os
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from . import dims, expose, expose_habit as habit, expose_propose, expose_variantes as variantes, footage, valeurs_choisies
from .comp_layer import settle
from .comp_lu import comp_of
from .comp_ui import use
from .dossier import is_ctl
from .expose import HEAD, IMG, NUS, OPA, POL, TXT
from .reperes import T, in_comp, scenes

UNDO = {"REGISTER", "UNDO"}


def picked(context):
    """Les exemplaires choisis de la même compo que le premier, le calque actif d'abord"""
    k = use(context)
    if k:
        return [k]
    a, L = context.view_layer.objects.active, [o for o in context.selected_objects if comp_of(o)]
    L.sort(key=lambda o: o != a)
    return [o for o in L if comp_of(o) == comp_of(L[0])]


def home(context):
    """La compo dont on range les réglages : celle de l'exemplaire choisi, sinon celle qui est ouverte"""
    L = picked(context)
    return comp_of(L[0]) if L else context.scene


# ---------------------------------------------------------------- quoi exposer
def targets(context, o, p, ci=None):
    """(compo, calques, nom) à exposer depuis ce réglage. Un calque montré par une compo posée s'expose chez lui ; un réglage d'exemplaire, dans la compo où il est posé"""
    if p.startswith(HEAD):
        if comp_of(o) is None:
            return None, [], ""
        o, s = expose.home(o)
        return s, expose.handed(o, p), expose.named(o, p)
    o = expose.deep(o)
    s, L = next(iter(scenes(o)), None), [o]
    if s == context.scene:                              # plusieurs calques choisis, de même valeur : un seul réglage pour tous
        v = expose.raw(o, p)
        mates = valeurs_choisies.mates(context, o, p) if p != expose.COL and p not in NUS else [m for m in context.selected_objects if m != o and o.select_get() and p in (expose.COL, POL) and expose.raw(m, p) is not None]
        L += [m for m in mates if not expose.why_not(m, p) and expose.same(expose.raw(m, p), v)]
    return s, [(q, p, ci) for q in L], ""


def fields(o, ident, data):
    """Le réglage derrière un champ des Propriétés qui n'est pas dans la timeline : le texte, sa police, la couleur du fond, celle du contour, l'image"""
    from . import fx_noeuds, fx_pile, peinture
    from .aplats import color_source
    from .fond_contour import stroke
    if isinstance(data, bpy.types.TextCurve) and data == o.data and ident in ("body", "font"):
        return TXT if ident == "body" else POL
    n = color_source(o)
    if ident == "default_value" and n and n.type == "RGB" and data == n.outputs[0]:
        return expose.COL
    if ident == "image" and data == fx_noeuds.image_node(o):
        return IMG
    s = stroke(o) if ident in ("ak_line_color", "ak_line_width", peinture.PROP[peinture.LINE], "ak_peint_largeur") else None
    if s:
        return fx_pile.path(s[0], "couleur" if ident in ("ak_line_color", peinture.PROP[peinture.LINE]) else "largeur")
    return expose.COL if ident == peinture.PROP[peinture.FILL] and o.type == "FONT" else None


class AK_OT_expose(bpy.types.Operator):
    "Exposer ce réglage : chaque exemplaire de cette compo pourra avoir le sien"
    bl_idname = "nemo_kit.expose"
    bl_label = "Exposer ce réglage"
    bl_options = UNDO
    layer: StringProperty(options={"HIDDEN"})
    path: StringProperty(options={"HIDDEN"})
    ci: IntProperty(default=-1, options={"HIDDEN"})
    many: StringProperty(options={"HIDDEN", "SKIP_SAVE"})       # une proposition : [compo, nom, [[calque, réglage, axe]]]

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        settle(context.scene)
        if self.many:
            name, nom, L = json.loads(self.many)
            s = bpy.data.scenes.get(name)
            L = [(s.objects.get(o), p, None if i < 0 else i) for o, p, i in L] if s else []
            L = [q for q in L if q[0] is not None]
        else:
            o = context.scene.objects.get(self.layer)
            s, L, nom = targets(context, o, self.path, None if self.ci < 0 else self.ci) if o else (None, [], "")
        if not L or s is None:
            self.report({"WARNING"}, "Ce réglage ne s'expose pas")
            return {"CANCELLED"}
        for o, p, _i in L:
            if p == OPA:
                T().prepare_opacity(o)
        e, why = expose.add(s, L, nom)
        if why:
            self.report({"INFO"} if e else {"WARNING"}, why)
            return {"CANCELLED"}
        self.report({"INFO"}, f"« {e.nom} » se règle maintenant sur chaque exemplaire de « {s.name} »")
        T().redraw()
        return {"FINISHED"}


class AK_OT_expose_line(bpy.types.Operator):
    "Réglage exposé"
    bl_idname = "nemo_kit.expose_line"
    bl_label = "Réglage exposé"
    bl_options = UNDO
    do: EnumProperty(items=[
        ("RESET", "Revenir à l'original", "Cet exemplaire reprend la valeur de l'original, et la suivra si elle change"),
        ("PUSH", "Envoyer vers l'original", "La valeur de cet exemplaire devient celle de l'original. Les exemplaires qui ne l'ont pas changée la prennent aussi"),
        ("UP", "Monter", "En haut d'un groupe : tout le groupe monte"), ("DOWN", "Descendre", "En bas d'un groupe : tout le groupe descend"),
        ("DROP", "Ne plus exposer", "Le réglage redevient commun : tous les exemplaires reprennent la valeur de l'original")])
    num: IntProperty(options={"HIDDEN"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        K, s = picked(context), home(context)
        settle(context.scene)
        e = next((e for e in s.ak_expose if e.num == self.num), None)
        if e is None or self.do in {"RESET", "PUSH"} and not K:
            return {"CANCELLED"}
        if self.do == "RESET":
            for k in K:
                habit.reset(k, e)
        elif self.do == "PUSH":
            bad = habit.push(context.scene, K[0], e)
            if bad:
                self.report({"WARNING"}, bad)
                return {"CANCELLED"}
            self.report({"INFO"}, f"« {e.nom} » : l'original de « {s.name} » a pris cette valeur")
        elif self.do == "DROP":
            expose.drop(s, e)
        elif not expose.move(s, e, -1 if self.do == "UP" else 1):
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


class AK_OT_expose_edit(bpy.types.Operator):
    "Son nom, son groupe, ses limites"
    bl_idname = "nemo_kit.expose_edit"
    bl_label = "Modifier le réglage exposé"
    bl_options = UNDO
    num: IntProperty(options={"HIDDEN"})

    def _of(self, context):
        return next((e for e in home(context).ak_expose if e.num == self.num), None)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=300) if self._of(context) else {"CANCELLED"}

    def draw(self, context):
        e, c = self._of(context), self.layout.column()
        c.use_property_split, c.use_property_decorate = True, False
        c.activate_init = True
        c.prop(e, "nom")
        c.prop(e, "groupe")
        if e.genre in ("NUM", "VEC"):
            c.prop(e, "borne")
            r = c.column(align=True)
            r.active = e.borne
            r.prop(e, "bas")
            r.prop(e, "haut")
        elif e.genre == "IMG":
            c.prop(e, "remplir")

    def execute(self, context):
        T().redraw()
        return {"FINISHED"}


class AK_OT_expose_image(bpy.types.Operator):
    "Choisir l'image ou la vidéo de cet exemplaire. Elle prend la place de l'ancienne, sans se déformer, et commence au même moment"
    bl_idname = "nemo_kit.expose_image"
    bl_label = "Remplacer le média"
    bl_options = UNDO
    num: IntProperty(options={"HIDDEN"})
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default=";".join("*" + e for e in footage.IMG + footage.MOV), options={"HIDDEN"})
    sequence: BoolProperty(name="Séquence d'images", description="Lire les fichiers numérotés à la suite", default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        K = picked(context)
        e = next((e for e in comp_of(K[0]).ak_expose if e.num == self.num), None) if K else None
        if e is None:
            return {"CANCELLED"}
        if not self.filepath.lower().endswith(footage.IMG + footage.MOV):
            self.report({"WARNING"}, "Choisir une image ou une vidéo")
            return {"CANCELLED"}
        try:
            suite = self.sequence and self.filepath.lower().endswith(footage.IMG) and os.path.splitext(self.filepath)[0][-1:].isdigit()
            img, _path = footage.load(self.filepath, suite)
            if suite:
                img.source = "SEQUENCE"
        except RuntimeError as x:
            self.report({"WARNING"}, str(x))
            return {"CANCELLED"}
        for k in K:
            habit.give(k, e, img)
        T().redraw()
        return {"FINISHED"}


class AK_OT_variante(bpy.types.Operator):
    "Variante"
    bl_idname = "nemo_kit.variante"
    bl_label = "Variante"
    bl_options = UNDO
    do: EnumProperty(items=[
        ("WEAR", "Appliquer la variante", "Donne à cet exemplaire les valeurs de cette variante. Un second clic les retire"),
        ("BARE", "Original", "Retire tout ce qui a été changé sur cet exemplaire"),
        ("KEEP", "Garder comme variante", "Garde les réglages changés ici sous un nom, pour les remettre d'un clic sur n'importe quel exemplaire"),
        ("UPDATE", "Mettre à jour", "La variante prend les valeurs de cet exemplaire. Ceux qui la portaient suivent"),
        ("RENAME", "Renommer…", "Un autre nom"), ("DROP", "Supprimer", "Les exemplaires qui la portent gardent leurs valeurs")])
    i: IntProperty(options={"HIDDEN"})
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and bool(picked(context))

    def invoke(self, context, event):
        if self.do in {"KEEP", "RENAME"} and not self.name:
            L = home(context).ak_variantes
            self.name = L[self.i].nom if self.do == "RENAME" else f"Variante {len(L) + 1}"
            return context.window_manager.invoke_props_dialog(self, width=280, title="Renommer la variante" if self.do == "RENAME" else "Garder comme variante")
        return self.execute(context)

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "name", text="Nom")

    def execute(self, context):
        settle(context.scene)
        K, s = picked(context), home(context)
        v = s.ak_variantes[self.i] if self.do not in {"BARE", "KEEP"} and self.i < len(s.ak_variantes) else None
        if self.do == "BARE":
            for k in K:
                variantes.bare(k)
        elif self.do == "KEEP":
            if variantes.keep(K[0], self.name.strip() or "Variante") is None:
                self.report({"INFO"}, "Changer d'abord un réglage de cet exemplaire")
                return {"CANCELLED"}
        elif v is None:
            return {"CANCELLED"}
        elif self.do == "WEAR":
            on = variantes.active(K[0], v)
            for k in K:
                if variantes.active(k, v) == on:
                    variantes.wear(k, v)
        elif self.do == "UPDATE":
            variantes.update(K[0], v)
        elif self.do == "RENAME":
            v.nom = self.name.strip() or v.nom
        else:
            s.ak_variantes.remove(self.i)
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- le clic droit
def add(l, o, p, ci, text="Exposer ce réglage"):
    b = l.operator("nemo_kit.expose", text=text, icon="ADD")
    b.layer, b.path, b.ci = o.name, p, -1 if ci is None else ci


def items(l, o, p, ci=None):
    """À la suite du menu d'une propriété (dims.py)"""
    if not in_comp(bpy.context.scene) or p in NUS and o.type not in {"FONT", "MESH"}:
        return
    e = expose.of(o, p)
    if e:
        l.separator()
        for do, icon in (("RESET", "LOOP_BACK"), ("PUSH", "EXPORT")):
            b = l.operator("nemo_kit.expose_line", text=AK_OT_expose_line.bl_rna.properties["do"].enum_items[do].name, icon=icon)
            b.do, b.num = do, e.num
        return
    if expose.shape(expose.deep(o), p, ci) is None or is_ctl(o) and comp_of(o) is None:
        return
    x = expose.deep(o)
    s = next(iter(scenes(x)), None)
    old = expose.find(s, x, p, "" if ci is None else str(ci)) if s else None
    l.separator()
    if old is None:
        add(l, o, p, ci)
    else:
        b = l.operator("nemo_kit.expose_drop", text="Ne plus exposer ce réglage", icon="REMOVE")
        b.comp, b.num = s.name, old.num


class AK_OT_expose_drop(bpy.types.Operator):
    "Le réglage redevient commun : tous les exemplaires reprennent la valeur de l'original"
    bl_idname = "nemo_kit.expose_drop"
    bl_label = "Ne plus exposer ce réglage"
    bl_options = UNDO
    comp: StringProperty(options={"HIDDEN"})
    num: IntProperty(options={"HIDDEN"})

    def execute(self, context):
        s = bpy.data.scenes.get(self.comp)
        e = next((e for e in s.ak_expose if e.num == self.num), None) if s else None
        if e is None:
            return {"CANCELLED"}
        settle(context.scene)
        expose.drop(s, e)
        T().redraw()
        return {"FINISHED"}


def _right(self, context):
    """Clic droit sur le texte, sa police, la couleur ou l'image, dans Propriétés"""
    o, q, x = context.object, getattr(context, "button_prop", None), getattr(context, "button_pointer", None)
    p = fields(o, q.identifier, x) if o is not None and q is not None and x is not None and in_comp(context.scene) else None
    if p:
        self.layout.operator_context = "INVOKE_DEFAULT"
        items(self.layout, o, p)


classes = (AK_OT_expose, AK_OT_expose_line, AK_OT_expose_edit, AK_OT_expose_image, AK_OT_expose_drop, AK_OT_variante)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    dims.plus.append(items)
    dims._host().append(_right)


def unregister():
    dims.plus.remove(items)
    m = getattr(bpy.types, "UI_MT_button_context_menu", None)
    if m:
        m.remove(_right)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
