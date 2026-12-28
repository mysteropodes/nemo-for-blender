"""Régler un texte au clavier : la taille des lettres, leur écartement, l'interligne et l'alignement, pendant l'écriture ou calque choisi"""
import bpy
from bpy.props import EnumProperty, FloatProperty
from . import lettres, lettres_choisies as choix, texte_poignees
from .comp import PX
from .machine import CMD
from .reperes import T, in_comp

DO = [("SIZE", "Taille des lettres", "En pixels"), ("TRACK", "Écartement des lettres", "En pour cent de l'écartement normal"), ("LEAD", "Interligne", "En pixels"),
      ("LEFT", "Aligner le texte à gauche", ""), ("CENTER", "Centrer le texte", ""), ("RIGHT", "Aligner le texte à droite", "")]
SIDES = "LEFT", "CENTER", "RIGHT"
GROS, GRAND = (CMD, "shift"), (CMD, "alt", "shift")
# calque choisi, dans la compo et la timeline
TOUCHES = [("text_touch", k, m, {"do": "SIZE", "by": d * n}) for k, d in (("COMMA", -1.0), ("PERIOD", 1.0)) for m, n in ((GROS, 1), (GRAND, 10))]
# pendant l'écriture ; les flèches pour les claviers où la virgule et le point ne sont pas côte à côte
ECRIT = [*TOUCHES, *[("text_touch", k, m, {"do": "SIZE", "by": d * n}) for k, d in (("DOWN_ARROW", -1.0), ("UP_ARROW", 1.0)) for m, n in ((GROS, 1), (GRAND, 10))],
         *[("text_touch", k, ("alt",) + m, {"do": do, "by": d * n}) for do, k, d in (("TRACK", "LEFT_ARROW", -2.0), ("TRACK", "RIGHT_ARROW", 2.0), ("LEAD", "UP_ARROW", -2.0), ("LEAD", "DOWN_ARROW", 2.0))
           for m, n in (((), 1), ((CMD,), 5))],
         *[("text_touch", k, GROS, {"do": do}) for k, do in (("L", "LEFT"), ("C", "CENTER"), ("R", "RIGHT"))]]


def cibles(context):
    """Le texte qu'on écrit, sinon les textes choisis"""
    o = choix.editing(context)
    if o or context.mode != "OBJECT" or not T():
        return [o] if o else []
    return [x for x in T().picked_layers(context) if x.type == "FONT" and not x.hide_select and not x.data.library]


def _pose(d, k, v):
    """La valeur, et sa clé si elle est animée"""
    p = d.bl_rna.properties[k]
    setattr(d, k, max(p.soft_min if k == "size" else p.hard_min, min(v, p.hard_max)) if isinstance(v, float) else v)
    ad = d.animation_data
    if ad and ad.action and any(c.data_path == k for l in ad.action.layers for s in l.strips for b in s.channelbags for c in b.fcurves):
        d.keyframe_insert(k)


def taille(context, o, by):
    """Pendant l'écriture : les lettres choisies seulement. Toutes choisies, ou aucune : le texte entier, où les lettres plus grandes le restent"""
    d = o.data
    if o.mode == "EDIT" and d.has_selection:
        pct = choix.reading(o)[1] + by / PX / d.size * 100
        if choix.change(context, o, entier=("size",), size=max(1.0, pct)) != "ALL":
            return
    _pose(d, "size", d.size + by / PX)
    texte_poignees.sized()


def regle(context, o, do, by):
    d = o.data
    if do == "SIZE":
        taille(context, o, by)
    elif do == "TRACK":
        _pose(d, "space_character", d.space_character + by / 100)
    elif do == "LEAD":                                  # Blender compte l'interligne en part de la taille
        _pose(d, "space_line", d.space_line + by / PX / d.size)
    else:
        d.align_x = do
    o.update_tag()


class AK_OT_text_touch(bpy.types.Operator):
    "Régler le texte choisi, ou celui qu'on écrit"
    bl_idname, bl_label, bl_options = "nemo_kit.text_touch", "Régler le texte", {"REGISTER", "UNDO"}
    do: EnumProperty(items=DO, options={"SKIP_SAVE"})
    by: FloatProperty(name="De combien", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and bool(cibles(context))

    def execute(self, context):
        L = cibles(context)
        for d in {o.data: o for o in L}.values():       # deux calques peuvent partager leur texte
            regle(context, d, self.do, self.by)
        d = L[0].data
        self.report({"INFO"}, {"SIZE": f"Taille : {round(d.size * PX * (choix.reading(L[0])[1] / 100 if L[0].mode == 'EDIT' and lettres.on(L[0]) else 1), 1):g} px",
                               "TRACK": f"Écartement : {round(d.space_character * 100):g} %", "LEAD": f"Interligne : {round(d.space_line * d.size * PX, 1):g} px"}.get(self.do) or dict(q[:2] for q in DO)[self.do])
        T().redraw()
        return {"FINISHED"}


FIND = [(n, "Paragraph alignment, paragraphe, justifier, left, center, right, Cmd+Maj+L, Cmd+Maj+C, Cmd+Maj+R", "nemo_kit.text_touch", {"do": k}, 0) for k, n, _d in DO if k in SIDES]


def register():
    bpy.utils.register_class(AK_OT_text_touch)


def unregister():
    bpy.utils.unregister_class(AK_OT_text_touch)
