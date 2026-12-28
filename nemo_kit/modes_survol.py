"""La liste des modes de fusion : le mode sous la souris se voit tout de suite dans la compo, comme dans les logiciels d'image. Rien n'est écrit dans le projet
tant qu'on n'a pas cliqué : fusion_vue.ESSAI dit à la grande vue quel mode montrer.
Blender ne dit pas quelle ligne d'un menu est sous la souris. Mais il redessine le menu chaque fois qu'une ligne s'éteint, en donnant sa place ; les lignes ont une
hauteur connue. Une écoute, posée devant le menu, lit donc la souris, puis laisse tout passer : le menu reste celui de Blender.
Un menu ouvert par un bouton de Blender ne se redessine pas, et un sous-menu défile : là, seule la bulle d'aide montre le mode où la souris s'arrête. D'où
l'opérateur mode_liste, pour le champ Mode des propriétés et pour le menu Calque."""
import bpy
from . import fusion_vue
from .fusion_modes import TABLE
from .fusion_ordre import KEY, LIVE
from .units import in_comp

PAS = ((1, "Mode suivant"), (-1, "Mode précédent"))
LISTE = [*TABLE, None, *PAS]
MONTE, DESCEND = {"UP_ARROW", "WHEELUPMOUSE"}, {"DOWN_ARROW", "WHEELDOWNMOUSE"}
BOUTS = {"PAGE_UP": 0, "HOME": 0, "PAGE_DOWN": -1, "END": -1}
_m = {}                                                 # le menu ouvert : scene, fenetre, ids, cols, rect (x, y, largeur, hauteur) ou None, la (il vient de se redessiner), souris, ligne, cle, ecoute


# ---------------------------------------------------------------- où est chaque ligne
def mesures():
    """(hauteur d'une ligne, d'un trait, marge du haut, marge du bas), comme Blender les compte"""
    p = bpy.context.preferences.system
    f, u = p.ui_scale, round(18 * p.ui_scale) + 2 * round(p.pixel_size)
    pad = int(.2 * u) + 1
    return u, int(7 * f), int(10 * f) + pad, 12 * f + pad


def haut(col, u, trait):
    return sum(trait if q is None else u for q in col)


def colonnes(context):
    """La liste, en deux colonnes quand la fenêtre est trop basse pour elle : un menu qui défile ne dit pas de combien"""
    u, trait, a, b = mesures()
    place = max((q.y + q.height for q in context.screen.areas), default=0) if context.screen else 0
    if not place or haut(LISTE, u, trait) + u + trait + a + b < place:
        return [LISTE]
    k = [i for i, q in enumerate(LISTE) if q is None]
    k = min(k, key=lambda i: abs(haut(LISTE[:i], u, trait) - haut(LISTE[i + 1:], u, trait)))
    return [LISTE[:k], LISTE[k + 1:]]


def ligne(rect, cols, x, y, m):
    """Ce qui est sous la souris : une ligne de LISTE, "" sur un trait, ou None. m : mesures()"""
    u, trait, a, b = m
    x0, y0, w, h = rect
    reste = h - a - b - max(haut(c, u, trait) for c in cols)
    titre = u + trait if abs(reste - u - trait) <= 3 else 0         # le menu qui s'ouvre sous la souris a un titre, celui d'un bouton n'en a pas
    if abs(reste - titre) > 3:                          # il défile, ou Blender a changé ses mesures : ne rien montrer plutôt que le mode d'à côté
        return None
    top = y0 + h - a - titre
    for q in cols[min(len(cols) - 1, int((x - x0) * len(cols) / w))]:
        k = trait if q is None else u
        if top - k <= y < top:
            return q or ""
        top -= k
    return None


def dedans(rect, x, y):
    m = 12 * bpy.context.preferences.system.ui_scale    # l'ombre du menu
    return rect[0] + m <= x < rect[0] + rect[2] - m and rect[1] + m <= y < rect[1] + rect[3]


# ---------------------------------------------------------------- montrer, remettre
def pose(q):
    """Montre le mode de cette ligne ; None, ou une ligne qui n'est pas un mode : la compo telle qu'elle est"""
    s = bpy.data.scenes.get(_m.get("scene", ""))
    _m["ligne"] = q
    if s is not None:
        fusion_vue.essaie(s, dict.fromkeys(_m["ids"], q[0]) if q and q not in PAS else {})


def fini():
    """Le menu est fermé, ou un mode est choisi"""
    if _m:
        pose(None)
        _m.clear()
    fusion_vue.ESSAI.clear()


def lit():
    """Le mode sous la souris, si le menu est là"""
    if _m.get("rect") and _m["la"] and _m["souris"] and not _m["cle"]:
        q = ligne(_m["rect"], _m["cols"], *_m["souris"], mesures()) if dedans(_m["rect"], *_m["souris"]) else None
        if q != "":                                     # sur un trait, le mode d'avant reste : l'image ne clignote pas d'un groupe à l'autre
            pose(q)


def montre(context, L, cols):
    """Appelée par le menu à chaque dessin. L : les matières et les dossiers dont on choisit le mode"""
    s, r = context.scene, context.region_popup
    if not LIVE or not L or context.window is None or not in_comp(s) or any(x.ak_mode != "NORMAL" and KEY not in x for x in L):      # un mode d'avant la 0.8 est dans la matière elle-même : il ne s'essaie pas à part
        return
    if not _m or _m["scene"] != s.name:
        _m.update(scene=s.name, fenetre=context.window, souris=None, ligne=None, cle=None, ecoute=False)
    _m.update(ids=[x.session_uid for x in L], cols=cols, rect=(r.x, r.y, r.width, r.height) if r and r.height else None, la=True)
    if not bpy.app.timers.is_registered(_apres):
        bpy.app.timers.register(_apres)


def _apres():
    """Minuteur, juste après le dessin du menu : là, on peut lancer l'écoute et refaire l'image"""
    if not _m:
        return
    if _m["ecoute"]:
        lit()
    elif _m["fenetre"] in list(bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=_m["fenetre"]):
            bpy.ops.nemo_kit.mode_survol("INVOKE_DEFAULT")
    else:
        fini()


def dit(mode):
    """La bulle d'aide de cette ligne va s'ouvrir : c'est elle qui est choisie, sans aucun doute"""
    if _m.get("rect") and _m.get("souris") and not dedans(_m["rect"], *_m["souris"]):
        return                                          # la bulle attendue s'ouvre alors que la souris est déjà sortie : l'essai est fini
    if _m.get("ecoute"):
        _m["la"], _m["vrai"] = True, next(q for q in TABLE if q and q[0] == mode)
        if not bpy.app.timers.is_registered(_sur):
            bpy.app.timers.register(_sur)


def _sur():
    if _m and _m.get("vrai"):
        _m["bulle"] = _m["souris"][1]
        pose(_m.pop("vrai"))


class AK_OT_mode_survol(bpy.types.Operator):
    "Montre dans la compo le mode de fusion qui est sous la souris"
    bl_idname = "nemo_kit.mode_survol"
    bl_label = "Mode de fusion au survol"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if not _m or _m["ecoute"]:
            return {"CANCELLED"}
        _m["ecoute"], _m["souris"] = True, (event.mouse_x, event.mouse_y)
        self.depart = _m["souris"]
        context.window_manager.modal_handler_add(self)  # après l'ouverture du menu : l'écoute passe donc avant lui
        lit()
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        """Tout passe au menu ; l'écoute s'arrête dès qu'il n'est plus là, et le prochain dessin du menu la relance"""
        k = event.type
        if not _m or not _m["ecoute"]:
            return {"FINISHED", "PASS_THROUGH"}
        if k in {"ESC", "WINDOW_DEACTIVATE"} and event.value != "RELEASE":
            fini()
        elif k == "MOUSEMOVE":
            self.bouge(event.mouse_x, event.mouse_y)
        elif k == "LEFTMOUSE" and event.value == "PRESS" and _m["rect"] is None:
            fini()                                      # à côté du menu, il se ferme ; dessus, le mode est choisi
        elif event.value == "PRESS" and not (event.shift or event.ctrl or event.alt or event.oskey) and k in {*MONTE, *DESCEND, *BOUTS}:
            self.touche(k, (event.mouse_x, event.mouse_y))
        return {"PASS_THROUGH"} if _m else {"FINISHED", "PASS_THROUGH"}

    def cancel(self, context):
        fini()

    def bouge(self, x, y):
        cle, u = _m["cle"], mesures()[0]
        if cle and max(abs(x - cle[0]), abs(y - cle[1])) <= 8:
            return                                      # après une flèche, Blender ne suit pas la souris pour si peu
        _m["cle"], _m["souris"] = None, (x, y)
        if _m["rect"] is None:                          # le menu n'a pas encore dit sa place
            t = mesures()[1]
            if abs(x - self.depart[0]) > 15 * u or abs(y - self.depart[1]) > haut(LISTE, u, t) + 4 * u:
                fini()
            elif _m["ligne"] and abs(y - _m["bulle"]) > u / 2:
                pose(None)
        elif dedans(_m["rect"], x, y):
            lit()
        elif _m["la"]:                                  # la souris sort : le menu se redessine s'il reste ouvert, et le redira
            pose(None)
            _m["la"] = False
        else:
            fini()

    def touche(self, k, souris):
        """Les flèches et la molette changent de ligne, comme Blender le fait"""
        L = [q for c in _m["cols"] for q in c if q]
        i = L.index(_m["ligne"]) if _m["ligne"] in L else None
        if k in BOUTS:
            i = BOUTS[k]
        elif i is None:
            return                                      # la ligne de départ n'est connue que de Blender : sa bulle d'aide la dira
        else:
            i = (i + (1 if k in DESCEND else -1)) % len(L)
        _m["cle"] = souris
        pose(L[i])


class AK_OT_mode_liste(bpy.types.Operator):
    "Choisir le mode de fusion : celui qui est sous la souris se voit tout de suite dans la compo"
    bl_idname = "nemo_kit.mode_liste"
    bl_label = "Mode de fusion"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        bpy.ops.wm.call_menu(name="AK_MT_mode")
        return {"FINISHED"}


@bpy.app.handlers.persistent
def _loin(*_a):
    """Autre projet, annulation, rendu : il n'y a plus de menu"""
    _m.clear()
    fusion_vue.ESSAI.clear()


classes = (AK_OT_mode_survol, AK_OT_mode_liste)


def register():
    for k in classes:
        bpy.utils.register_class(k)
    bpy.app.handlers.load_pre.append(_loin)


def unregister():
    fini()
    if _loin in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_loin)
    for k in reversed(classes):
        bpy.utils.unregister_class(k)
