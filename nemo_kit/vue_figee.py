"""Suspendre l'actualisation de la vue. Tant que Verr. Maj est enfoncé, ou que la commande du menu est cochée, la compo montre l'image où elle en était : rien ne se recalcule pendant qu'on règle, qu'on déplace ou qu'on lit le son.
Les poignées, la timeline et les panneaux, eux, restent vivants. La vue se réveille le temps de dessiner, d'écrire un texte ou de déplacer des points : il faut y voir ce qu'on fait. Les rendus ne changent pas."""
import time
import traceback
import bpy
import gpu
from . import apercu_image, apercu_lecture, apercu_peint, canvas, hors_cadre, hors_cadre_garde, preferences, verr_maj, vue_figee_etat as etat
from .comp import comp_camera, frame
from .gfx import Pen, text, width
from .reperes import gesture
from .units import T, in_comp

ROUGE, BLANC = (.64, .016, .016, 1), (1, 1, 1, 1)
PAS = .1                                                # secondes entre deux coups d'œil à la touche
GARDEES = 4                                             # compos dont on garde l'image : passer de l'une à l'autre ne recalcule rien
_images = {}                                            # {compo: (image du cadre, pourtour ou None)}
_vie = {"main": False, "marche": False, "attend": 0.0, "dit": ""}
_poignees = []


def prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a and a.preferences


def suspendue():
    """Le demande-t-on, par la touche ou par le menu ?"""
    r = prefs()
    return _vie["main"] or bool(r and r.vue_verr_maj and verr_maj.enfoncee())


def demandee():
    """La commande du menu est-elle cochée ?"""
    return _vie["main"]


def suspend(on):
    """La commande du menu. Sur un clavier sans Verr. Maj, il n'y a qu'elle"""
    _vie["main"] = on
    accorde()


def _vues():
    """(fenêtre, zone, région, vue) de chaque vue qui montre sa compo par la caméra"""
    for w in bpy.context.window_manager.windows:
        if in_comp(w.scene) and comp_camera(w.scene):
            for a in w.screen.areas:
                sp = a.spaces.active
                if a.type == "VIEW_3D" and sp.region_3d and sp.region_3d.view_perspective == "CAMERA" and not sp.region_quadviews:
                    yield w, a, next(r for r in a.regions if r.type == "WINDOW"), sp


def _dessine(w):
    """Dessiner, écrire, déplacer des points : la vue doit suivre"""
    o = w.view_layer.objects.active
    return o is not None and o.mode != "OBJECT"


# ---------------------------------------------------------------- figer, réveiller
def _prend(scene, at):
    """Garde l'image de la compo telle qu'elle est, et ce qui dépasse autour. Faux : pas possible maintenant"""
    if not apercu_image.possible():
        apercu_image.reveille(at)
        return False
    autour, ou, taille = None, hors_cadre.a_peindre(scene, at[2], at[3]), (at[2].width, at[2].height)
    if ou:                                              # à part : pendant que le moteur de l'aperçu tient la compo, Blender ne la dessine plus
        with apercu_image.ailleurs(scene, at, False):
            autour = hors_cadre_garde.prend(scene, at, taille), *ou, taille
    with apercu_image.ailleurs(scene, at, False):
        q = apercu_image.prend(scene, at, scene.frame_current, scene.eevee.taa_samples or 16)
    if q is None:
        return False
    for k in list(_images)[:max(0, len(_images) + 1 - GARDEES)]:
        del _images[k]
    _images[scene.session_uid] = q[0], autour
    return True


def _fige(at):
    w, a, _r, _sp = at
    if etat.genre(a) not in etat.VIVES:                 # en fil de fer par choix : rien à suspendre
        return
    if w.scene.session_uid not in _images:
        if time.perf_counter() < _vie["attend"] or gesture():
            return
        etat.rend(a)
        if not _prend(w.scene, at):
            _vie["attend"] = time.perf_counter() + .5
            return
    if not etat.figee(a):
        etat.fige(a)
        a.tag_redraw()


def reveille():
    if _images or any(etat.CLE in s for s in bpy.data.screens):
        etat.rend_tout()
        _images.clear()
        for _w, a, _r, _sp in _vues():
            a.tag_redraw()


def accorde():
    """Fige ou réveille, d'après la touche, le menu et ce qu'on est en train de faire"""
    if not suspendue() or bpy.context.window_manager.ak_native:
        reveille()
        return
    if apercu_lecture._lit or bpy.app.is_job_running("RENDER"):       # des images déjà prêtes ne coûtent rien : la lecture finit d'abord
        return
    L = list(_vues())
    if any(_dessine(at[0]) for at in L):
        reveille()
        return
    for w in bpy.context.window_manager.windows:        # une vue passée en vue libre, ou qui montre autre chose
        for a in w.screen.areas:
            if a.type == "VIEW_3D" and etat.figee(a) and not any(a == at[1] for at in L):
                etat.rend(a)
    for at in L:
        _fige(at)


def _tour():
    if not _vie["marche"]:
        return None
    try:
        accorde()
    except Exception:                                   # une panne ne laisse jamais la vue figée
        e = traceback.format_exc()
        if e != _vie["dit"]:
            _vie["dit"] = e
            print("Nemo Kit, vue suspendue :", e, sep="\n")
        etat.rend_tout()
        _images.clear()
        return 2.0
    return PAS


# ---------------------------------------------------------------- dessiner
def _ici():
    c = bpy.context
    if not in_comp(c.scene) or not etat.figee(c.area) or c.region_data.view_perspective != "CAMERA":
        return None
    return _images.get(c.scene.session_uid)


def _dessous():
    """Avant les poignées : l'image figée couvre la vue"""
    q, c = _ici(), bpy.context
    f = q and frame(c)
    if not f:
        return
    blend, tour = gpu.state.blend_get(), canvas.Turn(c.region_data, f)
    try:
        with hors_cadre.a_plat(c.region):
            apercu_peint.montre(q[0], c.scene, apercu_peint.ici(c))
        hors_cadre.entoure(*(q[1][:3] if q[1] and hors_cadre.montre(c.scene) else (None, f, tour)), f, tour, c.region, q[1] and q[1][3])
    finally:
        gpu.state.blend_set(blend)


def _dessus():
    """Le trait rouge et le mot : on ne cherche pas pourquoi rien ne bouge"""
    c = bpy.context
    if not _ici():
        return
    r, t, p = c.region, T(), Pen()
    k, mot = t.px(2), bpy.app.translations.pgettext_iface("Actualisation suspendue (menu Affichage pour reprendre)" if _vie["main"] else "Actualisation suspendue (Verr. Maj pour reprendre)")
    f = frame(c)
    if f:
        tour, (x0, y0, x1, y1) = canvas.Turn(c.region_data, f), f
        with tour.draw():
            for q in ((x0 - k, y0 - k, x1 + k, y0), (x0 - k, y1, x1 + k, y1 + k), (x0 - k, y0, x0, y1), (x1, y0, x1 + k, y1)):
                tour.bar(p, *q, ROUGE)
            p.flush()
    bas = max((q.y + q.height - r.y for q in c.area.regions if q.type == "TOOL_HEADER" and q.alignment == "BOTTOM" and q.height > 1), default=0)      # la barre du viewer passe devant la vue
    m, x, y = width(mot, t.px(12)) / 2 + t.px(12), r.width / 2, max(0, bas) + t.px(10)
    p.rect(x - m, y, x + m, y + t.px(24), ROUGE, r=t.px(5))
    p.flush()
    text(x, y + t.px(8), mot, t.px(12), BLANC, center=True)
    gpu.state.blend_set("NONE")


# ---------------------------------------------------------------- menus, réglage
class AK_OT_vue_figee(bpy.types.Operator):
    "La compo garde l'image où elle en est : rien ne se recalcule tant que c'est coché. Verr. Maj fait pareil"
    bl_idname = "nemo_kit.vue_figee"
    bl_label = "Suspendre l'actualisation de la vue"
    do: bpy.props.EnumProperty(items=[(k, k, "") for k in ("TOGGLE", "ON", "OFF")], options={"SKIP_SAVE", "HIDDEN"})

    def execute(self, context):
        suspend(not _vie["main"] if self.do == "TOGGLE" else self.do == "ON")
        return {"FINISHED"}


def _menu(self, context):
    if not in_comp(context.scene):
        return
    l, s = self.layout, context.scene
    l.separator()
    o = l.operator("nemo_kit.viewer", text="Voir autour de la compo", icon="CHECKBOX_HLT" if hors_cadre.montre(s) else "CHECKBOX_DEHLT")
    o.do = "wide"
    l.operator("nemo_kit.vue_figee", icon="CHECKBOX_HLT" if _vie["main"] else "CHECKBOX_DEHLT")


def _reglage(l):
    l.prop(prefs(), "vue_verr_maj")


preferences.AK_Preferences.__annotations__["vue_verr_maj"] = bpy.props.BoolProperty(
    name="Verr. Maj suspend l'actualisation de la vue", default=True, description="Tant que Verr. Maj est enfoncé, la compo garde la même image et rien ne se recalcule")


# ---------------------------------------------------------------- enregistrer, ouvrir, fermer
@bpy.app.handlers.persistent
def _avant(*_a):
    """Le fichier emporte le vrai réglage de la vue ; les images, elles, restent"""
    etat.rend_tout()


@bpy.app.handlers.persistent
def _apres(*_a):
    if _images:
        accorde()


@bpy.app.handlers.persistent
def _oublie(*_a):
    _images.clear()
    etat.rend_tout()


ECOUTES = (("save_pre", _avant), ("save_post", _apres), ("load_pre", _oublie), ("load_post", _oublie), ("exit_pre", _oublie))


def register():
    bpy.utils.register_class(AK_OT_vue_figee)
    bpy.types.AK_MT_display.append(_menu)
    preferences.LIGNES.append(_reglage)
    if bpy.app.background:
        return
    V = bpy.types.SpaceView3D
    _poignees.extend(V.draw_handler_add(f, (), "WINDOW", q) for f, q in ((_dessous, "POST_VIEW"), (_dessus, "POST_PIXEL")))
    for h, f in ECOUTES:
        getattr(bpy.app.handlers, h).append(f)
    _vie.update(marche=True, main=False, attend=0.0)
    bpy.app.timers.register(_tour, first_interval=1, persistent=True)


def unregister():
    _vie.update(marche=False, main=False)
    if bpy.app.timers.is_registered(_tour):
        bpy.app.timers.unregister(_tour)
    for p in _poignees:
        bpy.types.SpaceView3D.draw_handler_remove(p, "WINDOW")
    _poignees.clear()
    for h, f in ECOUTES:
        L = getattr(bpy.app.handlers, h)
        if f in L:
            L.remove(f)
    _oublie()
    preferences.LIGNES.remove(_reglage)
    bpy.types.AK_MT_display.remove(_menu)
    bpy.utils.unregister_class(AK_OT_vue_figee)
