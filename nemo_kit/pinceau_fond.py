"""Pinceau de remplissage : peindre large SOUS le trait, sans l'abîmer. Un bouton passe du trait au fond et revient ; chacun garde sa taille, sa force et sa couleur.
C'est le pinceau du dessin et l'option « derrière » de Blender : le trait posé reste un trait ordinaire, à l'opacité et à la brosse de son choix."""
import bpy
from . import anim2d, brosses
from .reperes import T, in_comp

KEEP = "ak_pinceau_fond"                                # sur la compo : {"trait" et "fond" : [taille, force, rouge, vert, bleu]}
FIRST = (90, 100, .96, .62, .32)                        # le fond, la première fois


_deja = {}                                              # la même chose par compo : annuler vide la compo, mais laisse le pinceau tel qu'il est


def under(context):
    return context.scene.tool_settings.use_gpencil_draw_onback


def paints(context):
    """Qui porte la couleur du pinceau : lui, ou le réglage commun à tous"""
    p = context.scene.tool_settings.gpencil_paint
    u = getattr(p, "unified_paint_settings", None)
    return u if u is not None and u.use_unified_color else p.brush


def held(context):
    b = context.window_manager.ak_brosse
    return [b.taille, b.force, *paints(context).color[:3]]


def swap(context):
    """Passe du trait au fond, ou du fond au trait"""
    s, was = context.scene, under(context)
    k = {**(s[KEEP].to_dict() if KEEP in s else {}), **_deja.get(s.name, {})}
    k["fond" if was else "trait"] = [float(v) for v in held(context)]
    size, force, *color = k.get("trait" if was else "fond", FIRST)
    b = context.window_manager.ak_brosse
    b.taille, b.force, paints(context).color = round(size), round(force), color
    s.tool_settings.use_gpencil_draw_onback = not was
    s[KEEP] = _deja[s.name] = k


class AK_OT_pinceau_fond(bpy.types.Operator):
    "Peindre sous le trait, avec un pinceau large qui garde sa taille et sa couleur. Encore une fois : retour au trait"
    bl_idname, bl_label, bl_options = "nemo_kit.pinceau_fond", "Pinceau de remplissage", {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and anim2d.drawn(context.object) and brosses._brush() is not None

    def execute(self, context):
        swap(context)
        T().redraw()
        return {"FINISHED"}


def button(r, context):
    """À droite du nom de la brosse"""
    r.operator("nemo_kit.pinceau_fond", text="", icon="NODE_TEXTURE", depress=under(context))


FIND = [("Pinceau de remplissage : peindre sous le trait", "Fill brush, paint behind, brush behind, fond, colorier, sous le trait", "nemo_kit.pinceau_fond", {}, 0)]


@bpy.app.handlers.persistent
def _autre(*_a):
    _deja.clear()


def register():
    bpy.utils.register_class(AK_OT_pinceau_fond)
    bpy.app.handlers.load_post.append(_autre)


def unregister():
    bpy.app.handlers.load_post.remove(_autre)
    bpy.utils.unregister_class(AK_OT_pinceau_fond)
