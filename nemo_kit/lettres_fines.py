"""Le détail d'un texte, dans le volet Texte : l'écart entre deux lettres, les exposants, les indices, les petites majuscules, et les retraits de paragraphe.
Tout se règle hors de l'écriture, et se voit aussitôt. Pendant qu'on écrit, les boutons servent aux lettres choisies."""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty
from . import fx, lettres, lettres_choisies as choisies, panes, paragraphes
from .reperes import T, in_comp

UNDO = {"REGISTER", "UNDO"}
GENRES = {"SUP": {"size": 58.3, "up": 33.3}, "SUB": {"size": 58.3, "up": -8.3}, "CAPS": {"caps": 1}}
RIEN = {"SUP": {"size": 100.0, "up": 0.0}, "SUB": {"size": 100.0, "up": 0.0}, "CAPS": {"caps": 0}}
RETRAITS = (("premier", "Première ligne", "Retrait de la première ligne de chaque paragraphe, en pixels. Au-dessous de zéro, elle dépasse à gauche"),
            ("gauche", "Retrait à gauche", "Écarte le texte de son bord gauche, en pixels"),
            ("droite", "Retrait à droite", "Écarte le texte de son bord droit, en pixels. Dans un cadre, les lignes se coupent plus tôt"),
            ("avant", "Entre les paragraphes", "Espace ajouté à chaque retour à la ligne, en pixels"))


def texte(context):
    o = context.object
    return o if o is not None and o.type == "FONT" and o.get("ak_calque") and in_comp(context.scene) else None


def seul(o):
    """Ses mots ne servent qu'à lui"""
    if o.data.users > 1:
        o.data = o.data.copy()


def porte(q, do):
    """Ce style a-t-il déjà cet effet ?"""
    return bool(q[3][2]) if do == "CAPS" else abs(q[3][0] - GENRES[do]["up"]) < .5


def donne(context, o, which, **new):
    """Ce style à ces lettres (rangs), hors de l'écriture → faux s'il y a trop de styles"""
    seul(o)
    lettres.keep(o)
    if not lettres.dress(o, which, **new):
        return False
    fx.rebuild(o)
    context.view_layer.update()
    return True


class AK_OT_letters_fine(bpy.types.Operator):
    "Donner cette allure aux lettres choisies pendant l'écriture, ou à tout le texte. Un second clic la retire"
    bl_idname = "nemo_kit.letters_fine"
    bl_label = "Exposant, indice, petites majuscules"
    bl_options = UNDO
    do: EnumProperty(items=[("SUP", "Exposant", "Plus petit, et plus haut que la ligne : m², 1er"), ("SUB", "Indice", "Plus petit, et plus bas que la ligne : H₂O"),
                            ("CAPS", "Petites majuscules", "Les minuscules deviennent des majuscules à leur taille")])
    first: IntProperty(name="Première lettre", description="Rang de la première lettre, à partir de 1. Zéro : les lettres choisies, ou tout le texte", default=0, min=0, options={"SKIP_SAVE"})
    last: IntProperty(name="Dernière lettre", default=0, min=0, options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description + ". Pour les lettres choisies pendant l'écriture, ou pour tout le texte. Un second clic l'enlève"

    @classmethod
    def poll(cls, context):
        return texte(context) is not None

    def execute(self, context):
        o = context.object
        if o.mode == "EDIT":
            on = porte(choisies.reading(o), self.do)
            choisies.change(context, o, **(RIEN if on else GENRES)[self.do])
            T().redraw()
            return {"FINISHED"}
        n = len(o.data.body)
        R = range(max(self.first, 1) - 1, min(self.last or (self.first or n), n))
        L, M = lettres.styles(o), lettres.marks(o) if lettres.on(o) else [0] * n
        on = bool(R) and all(porte(L[M[i] - 1] if M[i] else lettres.NU, self.do) for i in R)
        if not R or not donne(context, o, R, **(RIEN if on else GENRES)[self.do]):
            self.report({"WARNING"}, "Trop de styles dans ce texte" if R else "Pas de lettre à ce rang")
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


class AK_OT_letters_gap(bpy.types.Operator):
    "Resserrer ou écarter deux lettres"
    bl_idname = "nemo_kit.letters_gap"
    bl_label = "Écart entre deux lettres"
    bl_options = UNDO
    first: IntProperty(name="Lettre", description="Rang de la lettre de gauche, à partir de 1", default=1, min=1)
    gap: FloatProperty(name="Écart", description="En millièmes de la taille du texte. Au-dessous de zéro, les deux lettres se rapprochent", default=0, min=-2000, max=5000)

    @classmethod
    def poll(cls, context):
        return texte(context) is not None and context.object.mode == "OBJECT"

    def invoke(self, context, _event):
        i = paire(context, context.object)
        if i is None:
            return self.execute(context)
        self.first, self.gap = i + 1, _lit_ecart(None)
        return context.window_manager.invoke_props_dialog(self, width=260)

    def execute(self, context):
        o = context.object
        if self.first >= len(o.data.body) or not donne(context, o, [self.first - 1], gap=self.gap):
            self.report({"WARNING"}, "Pas de lettre à ce rang")
            return {"CANCELLED"}
        context.window_manager.ak_paire = self.first - 1
        T().redraw()
        return {"FINISHED"}


def paires(o):
    """Les lettres que suit une autre lettre, sur la même ligne"""
    b = o.data.body
    return [i for i in range(len(b) - 1) if not b[i].isspace() and not b[i + 1].isspace()]


def paire(context, o):
    """La paire montrée : le rang de sa lettre de gauche, ou None"""
    P, i = paires(o), context.window_manager.ak_paire
    return i if i in P else next((p for p in P if p >= i), P[-1] if P else None)


class AK_OT_letters_pair(bpy.types.Operator):
    "Les deux lettres suivantes, ou précédentes"
    bl_idname = "nemo_kit.letters_pair"
    bl_label = "Autre paire de lettres"
    bl_options = {"INTERNAL"}
    step: IntProperty(default=1)

    @classmethod
    def poll(cls, context):
        return texte(context) is not None

    def execute(self, context):
        P, i = paires(context.object), paire(context, context.object)
        if not P:
            return {"CANCELLED"}
        context.window_manager.ak_paire = P[(P.index(i) + self.step) % len(P)]
        T().redraw()
        return {"FINISHED"}


class AK_OT_paragraph(bpy.types.Operator):
    "Les retraits d'un texte et l'espace entre ses paragraphes, en pixels"
    bl_idname = "nemo_kit.paragraph"
    bl_label = "Retraits de paragraphe"
    bl_options = UNDO
    first: FloatProperty(name="Première ligne", default=0)
    left: FloatProperty(name="Retrait à gauche", default=0)
    right: FloatProperty(name="Retrait à droite", default=0)
    before: FloatProperty(name="Entre les paragraphes", default=0)

    @classmethod
    def poll(cls, context):
        return texte(context) is not None

    def invoke(self, context, _event):
        self.first, self.left, self.right, self.before = (paragraphes.lit(context.object, k) for k in paragraphes.CLES)
        return context.window_manager.invoke_props_dialog(self, width=260)

    def execute(self, context):
        for k, v in zip(paragraphes.CLES, (self.first, self.left, self.right, self.before)):
            _retrait(context.object, k, v)
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- le volet
def _retrait(o, k, v):
    if paragraphes.met(o, k, v):
        fx.rebuild(o)
    elif paragraphes.on(o):
        from .text_range import follow
        follow(o)
    o.update_tag()


def _lit_retrait(k):
    return lambda _w: paragraphes.lit(bpy.context.object, k) if texte(bpy.context) else 0.0


def _met_retrait(k):
    def met(_w, v):
        from . import tous_ensemble
        L = [o for o in tous_ensemble.texts(bpy.context)] or [bpy.context.object]
        for o in L:
            if o is not None and o.type == "FONT":
                _retrait(o, k, v)
    return met


def _lit_ecart(_w):
    o = texte(bpy.context)
    i = paire(bpy.context, o) if o and lettres.on(o) else None
    k = lettres.marks(o)[i] if i is not None else 0
    return lettres.styles(o)[k - 1][3][1] if k else 0.0


def _met_ecart(_w, v):
    o = texte(bpy.context)
    i = paire(bpy.context, o) if o and o.mode == "OBJECT" else None
    if i is not None:
        donne(bpy.context, o, [i], gap=v)


def draw(l, context):
    """Sous les styles de lettres, dans le volet Texte"""
    o, w = texte(context), context.window_manager
    if o is None:
        return
    r = l.row(align=True)
    q = choisies.reading(o) if o.mode == "EDIT" else (lettres.styles(o)[0] if lettres.on(o) and set(lettres.marks(o)) == {1} else lettres.NU)
    for do, mot in (("SUP", "Exposant"), ("SUB", "Indice"), ("CAPS", "Petites maj.")):
        r.operator("nemo_kit.letters_fine", text=mot, depress=porte(q, do)).do = do
    r = l.row(align=True)
    r.alignment = "LEFT"
    r.prop(w, "ak_fin_ouvert", text="Écart et retraits", icon="DOWNARROW_HLT" if w.ak_fin_ouvert else "RIGHTARROW", emboss=False)
    if not w.ak_fin_ouvert:
        return
    c = l.column(align=True)
    i = paire(context, o) if o.mode == "OBJECT" else None
    if i is not None:
        v = panes.line(c, "Entre deux lettres")
        v.operator("nemo_kit.letters_pair", text="", icon="TRIA_LEFT").step = -1
        b = lettres.montre(o)
        v.label(text=f"{b[i]} | {b[i + 1]}", translate=False)
        v.operator("nemo_kit.letters_pair", text="", icon="TRIA_RIGHT").step = 1
        v.prop(w, "ak_ecart", text="")
    for k, mot, _d in RETRAITS:
        panes.line(c, mot).prop(w, "ak_par_" + k, text="")


FIND = [("Exposant", "Superscript, m2, puissance, petites lettres en haut", "nemo_kit.letters_fine", {"do": "SUP"}, 0), ("Indice", "Subscript, H2O, petites lettres en bas", "nemo_kit.letters_fine", {"do": "SUB"}, 0),
        ("Petites majuscules", "Small Caps, capitales", "nemo_kit.letters_fine", {"do": "CAPS"}, 0), ("Écart entre deux lettres…", "Kerning, crénage, approche de paire, resserrer deux lettres", "nemo_kit.letters_gap", {}, 0),
        ("Retraits de paragraphe…", "Indent, paragraph, alinéa, marge, espace avant, première ligne", "nemo_kit.paragraph", {}, 0)]
classes = (AK_OT_letters_fine, AK_OT_letters_gap, AK_OT_letters_pair, AK_OT_paragraph)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    W, skip = bpy.types.WindowManager, {"options": {"SKIP_SAVE"}}
    W.ak_fin_ouvert = BoolProperty(name="Écart et retraits", description="L'écart entre deux lettres, et les retraits de paragraphe", default=False, **skip)
    W.ak_paire = IntProperty(default=0, min=0, **skip)
    W.ak_ecart = FloatProperty(name="Écart", description="Entre ces deux lettres, en millièmes de la taille du texte. Au-dessous de zéro, elles se rapprochent", min=-2000, max=5000, soft_min=-300, soft_max=500, step=500, precision=0,
                               get=_lit_ecart, set=_met_ecart, **skip)
    for k, mot, dit in RETRAITS:
        setattr(W, "ak_par_" + k, FloatProperty(name=mot, description=dit, soft_min=-500, soft_max=1000, step=100, precision=0, get=_lit_retrait(k), set=_met_retrait(k), **skip))


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    W = bpy.types.WindowManager
    del W.ak_fin_ouvert, W.ak_paire, W.ak_ecart
    for k, _mot, _dit in RETRAITS:
        delattr(W, "ak_par_" + k)
