"""Ce qui était en bas de la timeline : la lecture passe à côté du temps, les outils de clés n'apparaissent que si des clés sont choisies.
En bas ne reste que la réglette de zoom, tenue par ses deux ronds."""
import sys
import bpy
from .reperes import T, a_blender, in_comp
from . import apercu_lecture, cles_cascade, cles_colle, cles_instant, cles_sortie, decor_objets

TOOLS = (("ALIGN_LEFT", "k_left", "Aligner les clés choisies sur la première"), ("ALIGN_CENTER", "k_center", "Aligner les clés choisies au milieu"),
         ("ALIGN_RIGHT", "k_right", "Aligner les clés choisies sur la dernière"), None,
         ("HERE", "k_here", "Caler les clés choisies sur l'instant courant, calque par calque. Recliquer : propriété par propriété. Maj : la dernière clé s'y cale. Alt : tout d'un bloc"),
         ("FLIP", "k_flip", "Inverser le mouvement : les clés choisies se jouent à l'envers. Alt : chaque calque à sa place"),
         ("EXIT", "k_exit", "Créer la sortie : l'entrée est recopiée à l'envers à partir de la tête de lecture. Maj : elle y finit. Alt : le premier arrivé part en premier"),
         ("WAVE", "k_wave", "Décaler en cascade : bouger la souris pour étaler les clés, calque par calque. O : l'ordre, molette : la courbe, clic : garder"), None,
         ("HOLD", "k_hold", "Maintien : la valeur saute d'une clé à l'autre"), ("LINEAR", "k_linear", "Linéaire"), ("AUTO", "k_auto", "Bézier automatique"), None,
         ("EASE", "k_ease", "Lissage à l'entrée et à la sortie (F9)"), ("IN", "k_in", "Lissage à l'entrée (Maj+F9)"), ("OUT", "k_out", "Lissage à la sortie (Cmd+Maj+F9)"),
         ("PASTE", "k_paste", "Coller sur les clés choisies l'accélération des clés copiées, sans toucher à leurs valeurs. Alt : seulement les valeurs"), None,
         ("SPLIT", "k_split", "Séparer les dimensions"))
PARTS = cles_instant, cles_sortie, cles_cascade, cles_colle        # les boutons que Maj et Alt changent
TIPS = {q[0]: q[2] for q in TOOLS if q}


class AK_OT_key_tool(bpy.types.Operator):
    "Agir sur les clés choisies"
    bl_idname = "nemo_kit.key_tool"
    bl_label = "Outil de clés"
    kind: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, p):
        return TIPS.get(p.kind, "")

    def invoke(self, context, event):
        return {"FINISHED"} if any(m.depuis_la_barre(context, self.kind, event) for m in PARTS) else self.execute(context)

    def execute(self, context):
        if not any(m.depuis_la_barre(context, self.kind, None) for m in PARTS):
            T().run_tool(context, self.kind)
        return {"FINISHED"}


class AK_MT_preview(bpy.types.Menu):
    bl_label = "Aperçu"

    def draw(self, context):
        s, l = context.scene, self.layout
        l.operator("screen.frame_jump", text="Aller au début", icon="REW").end = False
        l.operator("screen.frame_jump", text="Aller à la fin", icon="FF").end = True
        l.separator()
        l.label(text="Si la lecture prend du retard")
        l.prop_enum(s, "sync_mode", "NONE", text="Montrer toutes les images")
        l.prop_enum(s, "sync_mode", "FRAME_DROP", text="Sauter des images pour rester à l'heure")
        l.prop_enum(s, "sync_mode", "AUDIO_SYNC", text="Suivre le son")
        l.separator()
        l.prop(s, "ak_frames")


def chosen(context):
    """Au moins une clé choisie, sur un calque choisi"""
    t = T()
    return bool(t) and any(k.select_control_point for o in decor_objets.choisis(context) for fc in t.curves_of(o) for k in fc.keyframe_points)


def keys(l, context):
    from .tools import icon
    if not chosen(context):
        return
    r = l.row(align=True)
    for q in TOOLS:
        if q is None:
            r.separator(factor=.6)
        else:
            r.operator("nemo_kit.key_tool", text="", icon_value=icon(q[1]), emboss=False).kind = q[0]
    l.separator(factor=.5)


def play(l, context):
    """Image d'avant, lecture, image d'après, et un menu pour le reste"""
    r = l.row(align=True)
    r.operator("screen.frame_offset", text="", icon="FRAME_PREV", emboss=False).delta = -1
    apercu_lecture.bouton(r, context)
    r.operator("screen.frame_offset", text="", icon="FRAME_NEXT", emboss=False).delta = 1
    r.menu("AK_MT_preview", text="", icon="DOWNARROW_HLT")


def left(l, context, used, need):
    """Une rangée large comme la colonne des calques, moins la place de « used » : la suite s'aligne sur le bord des calques, comme dans After"""
    c = next((r for r in context.area.regions if r.type == "CHANNELS"), None)
    r = l.row(align=True)
    if c and T():
        room = c.width / (20 * T().ui_scale()) - used
        if room > need:
            r.ui_units_x = room
    return r


def quitting():
    """Blender se ferme : toucher à l'écran à ce moment-là le fait planter"""
    f = sys._getframe(1)
    while f:
        if f.f_code.co_name in {"_on_exit", "disable_all"}:
            return True
        f = f.f_back
    return bpy.context.window is None and not bpy.context.window_manager.windows


def footer(show=False):
    """La barre de lecture de Blender et l'encart de la dernière action, sur la timeline : cachés dans une compo, rendus ailleurs"""
    if show and quitting():
        return
    for w in bpy.context.window_manager.windows:
        tous = show or not in_comp(w.scene) or bpy.context.window_manager.ak_native
        for a in w.screen.areas:
            want = tous or a_blender(a.spaces.active)
            for k in ("show_region_footer", "show_region_hud") if a.type == "DOPESHEET_EDITOR" else ():
                if getattr(a.spaces.active, k, want) != want:
                    with bpy.context.temp_override(window=w, area=a):      # sans fenêtre, Blender plante en animant le volet
                        setattr(a.spaces.active, k, want)


def register():
    for c in (AK_OT_key_tool, AK_MT_preview):
        bpy.utils.register_class(c)


def unregister():
    for c in (AK_MT_preview, AK_OT_key_tool):
        bpy.utils.unregister_class(c)
