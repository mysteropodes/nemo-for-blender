"""Les commandes du montage ouvert : rogner à la tête de lecture, aller de coupe en coupe, entrée et sortie, marqueurs, copier et coller, navette, figer, vitesse. Chacune vaut aussi dans le menu du clic droit"""
import time
import bpy
from . import apercu_lecture, edit_clips as ec, edit_faire as F, edit_mode as M, edit_outils as O, edit_rogne as rg, footage, marques, press, tl_durees
from .edit_film import POSE
from .machine import CMD
from .reperes import T

TOUCHES = [*((k, k, ()) for k in "TABNRYU"), ("ROGNE_A", "Q", ()), ("ROGNE_B", "W", ()), ("COUPE_AV", "UP_ARROW", ()), ("COUPE_AP", "DOWN_ARROW", ()), ("ENTREE", "I", ()), ("SORTIE", "O", ()), ("VA_ENTREE", "I", ("shift",)), ("VA_SORTIE", "O", ("shift",)),
           ("SANS_ES", "X", ("alt",)), ("ENLEVE", "E", ()), ("EXTRAIT", "E", ("shift",)), ("MARQUE", "M", ()), ("MARQUE_AP", "M", ("shift",)), ("MARQUE_NON", "M", ("alt",)), ("PAS_G", "LEFT_ARROW", ("alt",)), ("PAS_D", "RIGHT_ARROW", ("alt",)),
           ("PAS_GG", "LEFT_ARROW", ("alt", "shift")), ("PAS_DD", "RIGHT_ARROW", ("alt", "shift")), ("COPIE", "C", (CMD,)), ("COUPE", "X", (CMD,)), ("COLLE", "V", (CMD,)), ("SOUS", "D", ()), ("SELECT_ALL", "A", (CMD,)), ("FIGE", "F", ("shift",)), ("VITESSE", "R", (CMD,)),
           ("RECULE", "J", ()), ("ARRETE", "K", ()), ("AVANCE", "L", ()), ("FIN", "END", ())]
AIDES = {"ROGNE_A": "Retirer ce qui est avant la tête de lecture, et refermer (Q)", "ROGNE_B": "Retirer ce qui est après la tête de lecture, et refermer (W)", "ENTREE": "Entrée à la tête de lecture (I)", "SORTIE": "Sortie à la tête de lecture (O)",
         "SANS_ES": "Oublier l'entrée et la sortie (Alt+X)", "ENLEVE": "Vider entre l'entrée et la sortie (E)", "EXTRAIT": "Retirer ce qui est entre l'entrée et la sortie, et refermer (Maj+E)", "MARQUE": "Marqueur à la tête de lecture (M)",
         "FIGE": "Figer l'image à partir de la tête de lecture (Maj+F)", "RECOLLE": "Annuler une coupe : le plan reprend le morceau qui le suit", "REFERME": "Refermer tous les trous de cette piste"}
LISTE = (("Q  W", "Retirer ce qui est avant, ou après, la tête de lecture"), ("↑  ↓", "Aller à la coupe d'avant, ou d'après"), ("I  O", "Entrée, sortie. Maj y va, Alt+X les oublie"), ("E", "Vider entre l'entrée et la sortie. Maj : et refermer"),
         ("J  K  L", "Reculer, arrêter, lire. Plusieurs fois : plus vite"), ("M", "Marqueur. Maj : aller au suivant, Alt : retirer"), ("D", "Choisir le plan sous la tête de lecture"), ("Alt+←  →", "Décaler d'une image. Maj : de dix"), ("Cmd+C  V", "Copier, coller à la tête de lecture"),
         ("Cmd+R", "Vitesse du plan"), ("Maj+F", "Figer l'image"), ("Suppr", "Retirer, ou refermer le trou choisi. Maj : retirer et refermer"), ("Alt", "En lâchant un élément du projet sur un plan : le remplacer"))
_nav = {"v": 0, "t": 0.0, "rate": 0, "f": 0}


# ---------------------------------------------------------------- où l'on est
def _ici(context):
    """(numéro, compo, montage) du montage ouvert, montré dans la vue"""
    i = O.grand()
    s = M.montre(context, i)
    return i, s, ec.lis(s)


def _dessous(context):
    """Le plan choisi qui est sous la tête de lecture, sinon celui qu'on voit, sinon un son"""
    i, s, m = _ici(context)
    f = s.frame_current
    L = [c for c in O.libres(i) if c.a <= f <= c.b and not c.cache]
    pris = {c.k.name for j, c in M.clips_choisis() if j == i}
    return next((c for c in L if c.k.name in pris), None) or min(L, key=lambda c: (c.son, -c.piste if not c.son else c.piste), default=None)


def va(s, f):
    s.frame_set(max(s.frame_start, min(s.frame_end, int(f))))


# ---------------------------------------------------------------- rogner et extraire
def rogne(bord):
    def f(context):
        i, s, _m = _ici(context)
        c = _dessous(context)
        if c is None:
            return F.dis("Mets la tête de lecture sur un plan.")
        if i[0] == "z":
            return F.dis("Dans un film, ce geste dérangerait l'ordre des flèches. Ouvre le montage lui-même.")
        n, f = c.k.name, s.frame_current
        t = rg.bout(context, s, n, f, bord)
        if t is None:
            return F.dis("La tête de lecture est déjà au bord du plan.")
        va(s, t)
        O.choisit(context, i, [ec.lis(s).clip(n)])
        F.fini("Rogner et refermer")
    return f


def extrait(referme):
    def f(context):
        i, s, _m = _ici(context)
        if not s.use_preview_range:
            return F.dis("Pose d'abord une entrée (I) et une sortie (O).")
        if i[0] == "z":
            return F.dis("Dans un film, ce geste dérangerait l'ordre des flèches. Ouvre le montage lui-même.")
        a, b = tl_durees.work_span(s)
        rg.extrait(context, s, a, b, referme)
        M.sel.clear()
        if referme:
            s.use_preview_range = False
        va(s, a)
        F.fini("Extraire" if referme else "Enlever")
    return f


# ---------------------------------------------------------------- se déplacer
def saut(sens, marque=False):
    def f(context):
        _i, s, m = _ici(context)
        ou, P = s.frame_current, sorted({k.frame for k in s.timeline_markers} if marque else {m.debut, *(v for c in m.clips for v in (c.a, c.b + 1))})
        L = [p for p in P if (p > ou if sens > 0 else p < ou)]
        if L:
            va(s, L[0] if sens > 0 else L[-1])
        elif marque and P:
            va(s, P[0])
        elif marque:
            F.dis("Aucun marqueur. M en pose un.")
    return f


def borne_es(sortie):
    def f(context):
        s, on = _ici(context)[1], None
        on, x = s.use_preview_range, s.frame_current
        a, b = tl_durees.work_span(s)
        if sortie:
            tl_durees.set_work(s, a if on and a <= x else s.frame_start, x)
        else:
            tl_durees.set_work(s, x, b if on and b >= x else s.frame_end)
    return f


def va_es(sortie):
    def f(context):
        s = _ici(context)[1]
        va(s, tl_durees.work_span(s)[sortie])
    return f


def _sans_es(context):
    _ici(context)[1].use_preview_range = False


def _marque(context):
    s = _ici(context)[1]
    marques.new(s, f"F_{s.frame_current}", s.frame_current)
    F.fini("Marqueur")


def _marque_non(context):
    s = _ici(context)[1]
    k = min(s.timeline_markers, key=lambda k: abs(k.frame - s.frame_current), default=None)
    if k:
        s.timeline_markers.remove(k)
        F.fini("Retirer un marqueur")


# ---------------------------------------------------------------- les plans choisis
def _pris(i):
    return [c for j, c in M.clips_choisis() if j == i and not O.fixe(i, c)]


def pas(n):
    def f(context):
        i = _ici(context)[0]
        L = _pris(i)
        O.deplace(i, [c.k.name for c in L], n) if L else F.dis("Choisis d'abord un plan.")
    return f


def _copie(context):
    i = _ici(context)[0]
    L = _pris(i)
    if not L:
        F.dis("Choisis d'abord un plan.")
        return False
    T().pick(context, [c.k for c in L])
    F.dis(f"Plans copiés : {press.copy(context)}. Cmd+V les pose à la tête de lecture.")
    return True


def _coupe(context):
    if _copie(context):
        F.retirer()


def _colle(context):
    """Les plans copiés arrivent à la tête de lecture, chacun sur sa piste ; ce qui est dessous est rogné"""
    i, s, _m = _ici(context)
    from . import edit_fondu
    with edit_fondu.geste(context, s):
        if not press.paste(context, True):
            return F.dis("Rien à coller : copie d'abord un plan.")
        K = list(T().picked_layers(context))
        for k in K:
            k[ec.APERCU] = 1
            k.pop(ec.PASSAGE, None)
        ec.sale(s)
        for k in K:
            a, b = T().span_of(k, s)
            ec.fait_place(context, s, "ak_son" in k, max(1, int(k.get(ec.PISTE, 1))), a, b, K)
        for k in K:
            del k[ec.APERCU]
    O.choisit(context, i, [c for c in ec.lis(s).clips if c.k in K])
    F.fini("Coller")


def _sous(context):
    i, c = _ici(context)[0], _dessous(context)
    if c:
        O.choisit(context, i, [c])


def _tous(context):
    i = _ici(context)[0]
    O.choisit(context, i, O.libres(i))


def _fige(context):
    i, s, _m = _ici(context)
    c = _dessous(context)
    n = rg.fige(context, s, c.k.name, s.frame_current) if c else None
    if n is None:
        return F.dis("Figer demande une vidéo sous la tête de lecture.")
    O.choisit(context, i, [ec.lis(s).clip(n)])
    F.fini("Figer l'image")


def _recolle(context):
    i, s, _m = _ici(context)
    n = 0
    for c in _pris(i):
        n += ec.lis(s).clip(c.k.name) is not None and rg.recolle(context, s, c.k.name)
    F.fini("Recoller") if n else F.dis("Le plan qui suit n'est pas la suite de celui-ci.")


def _referme(context):
    i, s, _m = _ici(context)
    L = _pris(i)
    if L and i[0] == "e":
        rg.referme(context, s, L[0].son, L[0].piste)
        F.fini("Refermer les trous")


def trou(context):
    """Referme le vide choisi à la souris → vrai s'il y en avait un"""
    q, M.E["trou"] = M.E.get("trou"), None
    if not q or q[0] != O.grand() or M.sel:
        return False
    rg.referme(context, M.montre(context, q[0]), *q[1:])
    F.fini("Refermer un trou")
    return True


def remplace(i, cle, x):
    """Le plan garde sa place, ses clés et ses effets, et montre ce média"""
    s = M.montre(bpy.context, i)
    c = M.montage(i).clip(cle)
    if O.fixe(i, c) or c.genre not in {"MOVIE", "IMAGE", "SOUND"} or isinstance(x, bpy.types.Scene) or c.son != isinstance(x, bpy.types.Sound):
        F.dis("Ce plan ne peut pas être remplacé par cet élément.")
        return False
    footage.swap(c.k, bpy.path.abspath(x.filepath, library=x.library), s)
    ec.sale(s)
    M.sel[:] = [("clip", i, c.k.name)]                  # le calque prend le nom de son nouveau média
    F.fini("Remplacer")
    return True


# ---------------------------------------------------------------- la navette
def _joue_encore():
    if apercu_lecture.en_lecture() or any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows):
        _nav["rate"] = 0
        return .08
    _nav["rate"] += 1                                   # en tours et non en secondes : une machine chargée saute des tours
    return .08 if _nav["rate"] < 6 else None


def _tourne():
    """Avance la tête de lecture, sans le son, à la vitesse de la navette"""
    s = bpy.context.scene
    if not _nav["v"] or not M.on() or s.session_uid != _nav["s"]:
        _nav["v"] = 0
        return None
    f = _nav["f"] + _nav["v"] * (time.monotonic() - _nav["t"]) * s.render.fps / s.render.fps_base
    va(s, f)
    if not s.frame_start <= f <= s.frame_end:
        _nav["v"] = 0
    M.redessine()
    return .03 if _nav["v"] else None


def navette(sens):
    """L lit, puis va deux fois plus vite à chaque appui ; J recule ; K arrête"""
    def f(context):
        s, v = _ici(context)[1], _nav["v"]
        lisait = bpy.app.timers.is_registered(_joue_encore)      # la touche a pu arrêter la lecture juste avant nous
        arrete()
        if sens == 0:
            return
        if sens > 0 and v <= 0 and not lisait:
            apercu_lecture.joue(context)
            bpy.app.timers.register(_joue_encore, first_interval=.05)
            return
        w = v * 2 if v * sens > 0 else 2 if lisait and sens > 0 else sens
        _nav.update(v=max(-16, min(16, w)), t=time.monotonic(), f=s.frame_current, s=s.session_uid)
        bpy.app.timers.register(_tourne)
        F.dis(f"Navette : {_nav['v']} ×")
    return f


def arrete():
    _nav.update(v=0, rate=0)
    for q in (_tourne, _joue_encore):
        if bpy.app.timers.is_registered(q):
            bpy.app.timers.unregister(q)
    if apercu_lecture.en_lecture():
        apercu_lecture.arrete()


# ---------------------------------------------------------------- la vitesse
class AK_OT_edit_vitesse(bpy.types.Operator):
    "Donner une vitesse au plan"
    bl_idname = "nemo_kit.edit_vitesse"
    bl_label = "Vitesse du plan"
    bl_options = {"INTERNAL"}
    v: bpy.props.FloatProperty(name="Vitesse", min=5, max=2000, default=100, subtype="PERCENTAGE", precision=0)
    suite: bpy.props.BoolProperty(name="Décaler la suite", default=True, description="Ce qui vient après s'écarte ou se rapproche. Sinon le plan s'arrête au suivant")

    @classmethod
    def poll(cls, context):
        return M.ici(context.area) and O.grand() is not None

    def invoke(self, context, _event):
        L = [c for c in _pris(O.grand()) if not c.son and POSE not in c.k]
        if not L:
            F.dis("Choisis d'abord un plan.")
            return {"CANCELLED"}
        self.v = rg.allure(L[0])
        return context.window_manager.invoke_props_dialog(self, width=260, confirm_text="Appliquer")

    def draw(self, _context):
        self.layout.activate_init = True
        self.layout.prop(self, "v")
        self.layout.prop(self, "suite")

    def execute(self, context):
        i, s, _m = _ici(context)
        for n in [c.k.name for c in _pris(i) if not c.son]:
            rg.vitesse(context, s, n, self.v, self.suite and i[0] == "e")
        F.fini("Vitesse")
        return {"FINISHED"}


FAIT = {"ROGNE_A": rogne(-1), "ROGNE_B": rogne(1), "COUPE_AV": saut(-1), "COUPE_AP": saut(1), "ENTREE": borne_es(False), "SORTIE": borne_es(True), "VA_ENTREE": va_es(False), "VA_SORTIE": va_es(True), "SANS_ES": _sans_es, "ENLEVE": extrait(False),
        "EXTRAIT": extrait(True), "MARQUE": _marque, "MARQUE_AP": saut(1, True), "MARQUE_NON": _marque_non, "PAS_G": pas(-1), "PAS_D": pas(1), "PAS_GG": pas(-10), "PAS_DD": pas(10), "COPIE": _copie, "COUPE": _coupe, "COLLE": _colle, "SOUS": _sous,
        "SELECT_ALL": _tous, "FIGE": _fige, "VITESSE": lambda c: bpy.ops.nemo_kit.edit_vitesse("INVOKE_DEFAULT"), "RECOLLE": _recolle, "REFERME": _referme, "RECULE": navette(-1), "ARRETE": navette(0), "AVANCE": navette(1),
        "FIN": lambda c: va(c.scene, c.scene.frame_end)}


def register():
    bpy.utils.register_class(AK_OT_edit_vitesse)


def unregister():
    arrete()
    for f in (_joue_encore,):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    bpy.utils.unregister_class(AK_OT_edit_vitesse)
