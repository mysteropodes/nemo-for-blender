"""L'aperçu en mémoire, ce qu'on en voit : la barre verte dans la règle, la tête de lecture qui avance, l'image par-dessus la vue ; ses réglages, dans les menus Aperçu et Affichage."""
import traceback
import bpy
from bpy.props import BoolProperty, IntProperty
from . import apercu_cles, apercu_garde, apercu_image, apercu_lecture, apercu_moteur, apercu_peint, apercu_range, apercu_range_ui, hors_cadre_garde, preferences, tc
from .apercu_memoire import suites
from .gfx import Pen, text, width
from .units import T, in_comp

VERT, TETE = (.24, .80, .38), (.24, .80, .38, 1.0)
NOIR = 0, 0, 0, 1
_poignees, _dit = [], set()


def _sur(f):
    """Une erreur de dessin se dit une fois, et ne casse pas la vue"""
    def g():
        try:
            f()
        except Exception:
            e = traceback.format_exc()
            if e not in _dit:
                _dit.add(e)
                print("Nemo Kit, aperçu :", e, sep="\n")
    return g


@_sur
def _dessus():
    """Après tout le reste : pendant la lecture, on ne voit que l'image"""
    L = apercu_lecture._lit
    if apercu_lecture.montre_ici(bpy.context.region) and L["scene"] == bpy.context.scene.session_uid:
        s, at = bpy.context.scene, apercu_peint.ici(bpy.context)
        apercu_peint.montre(L["tex"], s, at)
        hors_cadre_garde.montre(s, at, L["f"], not L.get("tire"))


@_sur
def _regle():
    c, t = bpy.context, T()
    if not t or not t.is_open(c) or not in_comp(c.scene):
        return
    r, p = c.region, Pen()
    haut = t.work_band(r)[1]
    if apercu_garde.actif():
        for a, b in suites(apercu_garde.pretes(c.scene)):
            x0, x1 = t.x_of(r, a), t.x_of(r, b + 1)
            if x1 > 0 and x0 < r.width:
                p.rect(max(0, x0), haut - t.px(3), min(r.width, x1), haut, (*VERT, 1.0))
    f = apercu_lecture.image()
    if f is not None:
        x = round(t.x_of(r, f))
        p.rect(x, 0, x + max(1, t.px(1)), r.height, TETE)
        if apercu_lecture.en_lecture():
            p.tri((x - t.px(5), r.height), (x + t.px(6), r.height), (x + .5, r.height - t.px(8)), TETE)
        else:                                           # on la tire : son temps la suit, dans une case comme celle de Blender
            q = tc.show(c.scene, f)
            m = width(q, t.px(10)) / 2 + t.px(5)
            p.rect(x - m, r.height - t.px(20), x + m, r.height - t.px(3), TETE, t.px(4))
            p.flush()
            text(x, r.height - t.px(15), q, t.px(10), NOIR, center=True)
    p.flush()


# ---------------------------------------------------------------- la souris qui bouge arrête le remplissage
class AK_OT_apercu_guet(bpy.types.Operator):
    "La souris a bougé"
    bl_idname = "nemo_kit.apercu_guet"
    bl_label = "Guet de l'aperçu"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        apercu_garde.geste()
        return {"PASS_THROUGH"}


class AK_OT_apercu_vide(bpy.types.Operator):
    "Oublier les images gardées et libérer leur mémoire"
    bl_idname = "nemo_kit.apercu_vide"
    bl_label = "Vider l'aperçu"

    def execute(self, context):
        n = len(apercu_garde.RESERVE)
        apercu_range.jette()
        apercu_garde.vide()
        apercu_cles.oublie()
        T().redraw()
        self.report({"INFO"}, "Aperçu vidé : %d images" % n)
        return {"FINISHED"}


def _change(self, context):
    if not self.apercu:
        apercu_lecture.arrete()
        apercu_garde.vide()
        apercu_cles.oublie()                            # éteint, il ne suit plus rien : rallumé, il relira tout
    apercu_garde.limite()
    T().redraw()


def _change_moteur(self, context):
    apercu_moteur.rallume()
    _change(self, context)


REGLAGES = {"apercu_moteur": BoolProperty(name="Calculer avec le moteur 2D", default=True, update=_change_moteur, description="Les compos en 2D et les modèles 3D importés se calculent plusieurs fois plus vite. Ce que nos moteurs ne savent pas dessiner reste à Blender"),
            "apercu": BoolProperty(name="Aperçu en mémoire", default=False, update=_change, description="Garder les images de la compo sur la carte graphique : la lecture va à la vraie vitesse, avec le son, et la barre verte montre ce qui est prêt"),
            "apercu_memoire": IntProperty(name="Mémoire de l'aperçu (Mo)", default=0, min=0, max=32768, soft_max=8192, step=128, update=_change, description="0 : réglée d'après cette machine. Au-delà, les images les plus loin de la tête de lecture partent d'abord"),
            **apercu_range_ui.REGLAGES}


preferences.AK_Preferences.__annotations__.update(REGLAGES)              # rangés avec les autres préférences du kit, avant que Blender ne les lise


def reglages(l):
    """Dans les préférences de l'extension et dans le menu"""
    r = apercu_garde.reglages()
    if r:
        l.prop(r, "apercu")
        q = l.column()
        q.active = r.apercu
        q.prop(r, "apercu_memoire")
        q.prop(r, "apercu_moteur")
        apercu_range_ui.reglages(q, r)


def _menu(self, context):
    l = self.layout
    l.separator()
    reglages(l)
    l.operator("nemo_kit.apercu_vide", icon="TRASH")


# ---------------------------------------------------------------- mise en route
@bpy.app.handlers.persistent
def _ferme(*_a):
    """Le projet s'en va : aucune image ne lui survit"""
    apercu_lecture.coupe()
    apercu_garde.vide()
    apercu_cles.oublie()
    apercu_range.ferme_projet()


_touches = []
MENUS = ("AK_MT_preview", "AK_MT_display")              # à côté du bouton de lecture, et dans Affichage
classes = (AK_OT_apercu_guet, AK_OT_apercu_vide, *apercu_lecture.classes, *apercu_range_ui.classes)


def dessins():
    V, D = bpy.types.SpaceView3D, bpy.types.SpaceDopeSheetEditor
    _poignees.append((V, V.draw_handler_add(_dessus, (), "WINDOW", "POST_PIXEL"), "WINDOW"))
    _poignees.append((D, D.draw_handler_add(_regle, (), "WINDOW", "POST_PIXEL"), "WINDOW"))


@bpy.app.handlers.persistent
def _quitte(*_a):
    """Avant que Blender se ferme, tout ce qui tient à la carte graphique est rendu : gardé jusqu'à la fin de Python, cela le fait tomber. En premier : la lecture coupée rend ses toiles à fusion_vue, qui se vide ensuite"""
    apercu_lecture.coupe()
    apercu_garde.vide()
    apercu_image.oublie()
    apercu_moteur.adieu()


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.load_pre.append(_ferme)
    bpy.app.handlers.exit_pre.insert(0, _quitte)
    for m in MENUS:
        getattr(bpy.types, m).append(_menu)
    dessins()
    k = bpy.context.window_manager.keyconfigs.addon
    if k:
        m = k.keymaps.new(name="Window", space_type="EMPTY")
        for e, v in (("MOUSEMOVE", "ANY"), ("LEFTMOUSE", "PRESS"), ("RIGHTMOUSE", "PRESS"), ("MIDDLEMOUSE", "PRESS"), ("TRACKPADPAN", "ANY"), ("WHEELUPMOUSE", "PRESS"), ("WHEELDOWNMOUSE", "PRESS")):
            _touches.append((m, m.keymap_items.new("nemo_kit.apercu_guet", e, v, any=True)))


def unregister():
    apercu_lecture.coupe()
    for m, i in _touches:
        m.keymap_items.remove(i)
    _touches.clear()
    for s, h, r in _poignees:
        s.draw_handler_remove(h, r)
    _poignees.clear()
    for m in MENUS:
        getattr(bpy.types, m).remove(_menu)
    if _ferme in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_ferme)
    if _quitte in bpy.app.handlers.exit_pre:
        bpy.app.handlers.exit_pre.remove(_quitte)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
