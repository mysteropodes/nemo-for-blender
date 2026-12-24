"""Panneau Projet : compositions, images, vidéos et sons du fichier, rangés dans des dossiers. Affiché dans un éditeur NLA dont on ne garde que le volet.
projet_lu.py lit, projet_range.py range, projet_liens.py suit les fichiers, projet_dessin.py dessine,
projet_vignettes.py fait les images, projet_souris.py et projet_ligne.py répondent à la souris, projet_ops.py et projet_menus.py font les commandes."""
import bpy
from bpy.app.handlers import persistent
from bpy.props import EnumProperty, StringProperty
from . import floating, peek, projet_dessin as D, projet_ligne as V, projet_lu as P, projet_range, projet_vignettes as pics, projet_zones as Z, reperes
from .shortcuts import prefs

def gather(wm):
    """Ce que le panneau montre"""
    s, p = bpy.context.scene, prefs()
    every, grid = P.everything(), bool(p and p.projet_grille)
    if wm.ak_projet_ici and not any(q.key == "D:" + wm.ak_projet_ici for q in every):
        wm.ak_projet_ici = ""
    L = P.rows(wm.ak_search, wm.ak_projet_vue, wm.ak_projet_tri, every, wm.ak_projet_ici if grid else None)
    V.shown[:] = [q.key for q in L]
    c = next((q for q in every if V.chosen and q.key == V.chosen[-1]), None) or next((q for q in every if q.key == "C:" + s.name), None) or every[0]
    D.now.update(every=every, rows=L, card=c, scene=s, comp=bool(s.get("ak_compo")), show=wm.ak_projet_vue, sort=wm.ak_projet_tri, grid=grid, home=wm.ak_projet_ici if grid else "",
                 zoom=p.projet_taille if p else .15)


def room(l, h):
    """Un vide de h pixels de haut, où dessiner"""
    r = l.row()
    r.scale_y = h / (20 * bpy.context.preferences.system.ui_scale)
    r.label(text="")


class AK_PT_project(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Projet"
    bl_label = "Projet"
    bl_order = 0

    def draw_header_preset(self, context):
        if context.area.type == "NLA_EDITOR":
            floating.button(self.layout, context, "L")

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context)

    def draw(self, context):
        l, wm, r, u = self.layout, context.window_manager, context.region, context.preferences.system.ui_scale
        gather(wm)
        room(l, D.CARD * u)
        q = l.row(align=True)
        q.prop(wm, "ak_search", text="", icon="VIEWZOOM", placeholder="Rechercher")
        q.menu("AK_MT_project", text="", icon="DOWNARROW_HLT")
        k = r.as_pointer()
        h = max(D.height(_wide.get(k, r.width - 46 * u), u), r.height - (D.CARD + 74) * u - _others.get(k, 0))       # la barre du bas reste en bas ; ce que prennent les autres volets de l'onglet leur reste
        D.need[k] = h
        room(l, h)
        if P.waiting():
            later()


_wide, _others = {}, {}                                 # région → largeur utile, et hauteur des autres volets du même onglet, vues au dernier dessin


def _paint():
    r = bpy.context.region
    if bpy.context.area is None or r is None or not D.now:
        return
    L, q = peek.panels(r), peek.panel(r, "AK_PT_project")
    if q is None or q[6]:
        Z.start(r)
        return
    u = bpy.context.preferences.system.ui_scale
    D.draw(r, q, u, any(o[4] <= q[2] + 1 for o in L if o[0] != q[0]))
    k, w, h = r.as_pointer(), q[3] - q[1] - 18 * u, sum(o[4] - o[2] + 4 * u for o in L if o[0] != q[0])
    if abs(_wide.get(k, 0) - w) > 1 or abs(_others.get(k, 0) - h) > 1:       # une autre largeur : les filtres ou la grille ne prennent plus la même hauteur
        _wide[k], _others[k] = w, h
        later(.01)


# ---------------------------------------------------------------- suivre ce qui change
def _again():
    """Relit ce qui a bougé, range ce qui arrive, puis redessine"""
    if bpy.context.screen is None or bpy.context.screen.is_animation_playing:
        return .5
    d = P.find(V.chosen[-1]) if V.chosen else None
    if projet_range.arrivals(d.key[2:] if d is not None and d.kind == "FOLDER" else ""):
        P.stale()
    P.known(True)
    for a in reperes.partout(bpy.context) if bpy.context.window else ():
        if a.type == "NLA_EDITOR":
            a.tag_redraw()
    return None


def later(wait=.5):
    if not bpy.app.timers.is_registered(_again):
        bpy.app.timers.register(_again, first_interval=wait)


@persistent
def _moved(scene=None, *_a):
    P.stale()
    if scene is not None:
        pics.moved(scene)


@persistent
def _loaded(*_a):
    V.chosen.clear()
    projet_range.forget()
    pics.forget()
    P.stale()


_handle = None
HOOKS = (("depsgraph_update_post", _moved), ("undo_post", _moved), ("redo_post", _moved), ("load_post", _loaded))


def register():
    global _handle
    W = bpy.types.WindowManager
    W.ak_search = StringProperty(name="Rechercher", options={"TEXTEDIT_UPDATE"}, description="Un nom, ou « inutilisé », « utilisé », « introuvable »")
    W.ak_projet_vue = EnumProperty(name="Montrer", options={"SKIP_SAVE"}, items=[
        ("ALL", "Tout", ""), ("COMP", "Compos", ""), ("IMAGE", "Images", ""), ("MOVIE", "Vidéos", ""), ("SOUND", "Sons", ""), ("HERE", "Dans la compo", ""), ("IDLE", "Inutilisés", ""), ("LOST", "Introuvables", "")])
    W.ak_projet_tri = EnumProperty(name="Trier par", items=[("NAME", "Nom", ""), ("KIND", "Genre", ""), ("LABEL", "Étiquette", ""), ("USE", "Utilisation", "")])
    W.ak_projet_ici = StringProperty(name="Dossier ouvert", options={"SKIP_SAVE"})
    bpy.utils.register_class(AK_PT_project)
    if not bpy.app.background:
        _handle = bpy.types.SpaceNLA.draw_handler_add(_paint, (), "UI", "POST_PIXEL")
    for k, f in HOOKS:
        getattr(bpy.app.handlers, k).append(f)


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceNLA.draw_handler_remove(_handle, "UI")
        _handle = None
    if bpy.app.timers.is_registered(_again):
        bpy.app.timers.unregister(_again)
    for k, f in HOOKS:
        if f in getattr(bpy.app.handlers, k):
            getattr(bpy.app.handlers, k).remove(f)
    bpy.utils.unregister_class(AK_PT_project)
    for k in ("ak_search", "ak_projet_vue", "ak_projet_tri", "ak_projet_ici"):
        delattr(bpy.types.WindowManager, k)
