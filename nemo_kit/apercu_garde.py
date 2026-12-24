"""L'aperçu en mémoire : les images gardées, et l'ordre où on les remplit. Pendant un temps mort, un petit morceau à la fois ; au premier geste, tout s'arrête."""
import time
import traceback
import bpy
from . import apercu_cles, apercu_image
from .apercu_memoire import Reserve, ordre
from .units import T, gesture, in_comp

RESERVE = Reserve(1 << 30)
REPOS, SOIN, TOUR = .6, 2.5, .04                        # secondes sans geste avant de remplir, puis avant d'affiner ; durée d'un passage : au-delà, la main revient à Blender
VITE = ((.06, None), (.12, 4), (9e9, 1))                # une image qui prend plus que ça se fait d'abord en moins d'échantillons : 1, c'est la qualité de la lecture de Blender
MOI = "NEMO_KIT_OT_apercu"                              # nos propres gestes : ils ne nous arrêtent pas
_vie = {"geste": 0.0, "su": None, "couvre": None, "duree": {}, "marche": False, "faute": 0, "lit": False, "chaud": False, "vu": 0.0, "ronde": 0.0}


def reglages():
    p = bpy.context.preferences.addons.get(__package__)
    return p.preferences if p else None


def actif():
    r = reglages()
    return bool(r and r.apercu)


def limite():
    r = reglages()
    RESERVE.limite = (r.apercu_memoire if r else 1024) << 20
    return RESERVE.limite


# ---------------------------------------------------------------- ce qu'il y a à garder
def zone(scene):
    a, b = T().work_span(scene)
    return int(a), max(int(a), int(b))


def plan(scene, budget=None):
    """(lieu, {image: clé}, première, dernière) de la zone de travail. None : rien à garder, ou pas encore prêt"""
    q = apercu_image.permis(scene)
    if not q:
        return None
    a, b = zone(scene)
    cles = apercu_cles.carte(scene, q[0][0].view_layer, a, b, q[1], budget)
    return (q[0], cles, a, b) if cles else None


def pretes(scene):
    """Images de la zone déjà gardées, d'après ce qu'on sait sans rien recalculer : pour la barre"""
    c = apercu_cles.probable(scene)
    return [f for f, k in c.items() if k in RESERVE] if c else []


def pleine(scene):
    return scene.eevee.taa_samples or 16


def fait(scene, at, f, cle, n):
    """Calcule l'image f et la garde. La compo reste à l'image f"""
    t = time.perf_counter()
    q = apercu_image.prend(scene, at, f, n)
    if q is None:
        return False
    tex, octets, _c = q
    RESERVE.pose(cle, tex, octets, n)
    apercu_image.rends(RESERVE.partis)
    if _vie["chaud"]:                                   # la première paie la mise en route de la carte graphique : elle ne dit rien des suivantes
        _vie["duree"][n] = time.perf_counter() - t
    _vie["chaud"] = True
    return True


def rangs(p, tete):
    return RESERVE.rangs(p[1], ordre(tete, p[2], p[3]))


def capacite(scene, at):
    c = apercu_image.cadre(scene, at)
    return RESERVE.tient(c[2] * c[3] * 4) if c else 1


def premiers(scene):
    """Les échantillons d'une première passe, d'après ce que coûte une image finie"""
    n = pleine(scene)
    d = _vie["duree"].get(n, 0)
    q = next(q for t, q in VITE if d < t)
    return min(q or n, n)


def suivante(scene, p, soigne, tete):
    """(image, échantillons) à calculer maintenant : la tête d'abord, puis ce qui la suit, dans la limite de la mémoire. None quand tout y est"""
    n, vite = pleine(scene), premiers(scene)
    R = rangs(p, tete)
    RESERVE.allege(R)
    apercu_image.rends(RESERVE.partis)
    vus, max_ = set(), capacite(scene, p[0])
    reste = None
    for f in ordre(tete, p[2], p[3]):
        k = p[1][f]
        if k in vus:
            continue
        vus.add(k)
        if len(vus) > max_:
            break
        q = RESERVE.finesse(k)
        if not q:
            return f, vite
        if q < n and reste is None:
            reste = f, n
    return reste if soigne else None


# ---------------------------------------------------------------- pendant un temps mort
def geste():
    """La souris ou le clavier vient de servir"""
    _vie["geste"], _vie["couvre"] = time.perf_counter(), None
    if not _vie["lit"]:                                 # pendant la lecture, un clic l'arrête ; la souris qui passe ne change rien
        apercu_cles.ombre()


def _bouge(scene):
    """Quelque chose a-t-il changé depuis le dernier passage ?"""
    su = scene.session_uid, scene.frame_current, apercu_cles.version()
    if su != _vie["su"]:
        _vie["su"] = su
        geste()
    return time.perf_counter() - _vie["geste"]


def libre():
    """Personne ne se sert de Blender : ni geste, ni lecture, ni rendu"""
    wm = bpy.context.window_manager
    return not gesture() and not any(w.screen.is_animation_playing for w in wm.windows) and not bpy.app.is_job_running("RENDER")


def _tour():
    """Minuteur. Rend le temps à attendre avant le suivant"""
    c = bpy.context
    s = c.scene
    if not _vie["marche"]:
        return None
    if not actif() or s is None or not in_comp(s) or not libre():
        geste()
        return .3
    depuis = _bouge(s)
    if depuis < REPOS:
        if depuis > .1 and apercu_cles.derniere(s) is None:        # la barre dit vite ce qui reste bon
            plan(s, .01)
            T().redraw()
        return .1 if apercu_cles.derniere(s) is None else min(.3, max(.05, REPOS - depuis))
    try:
        limite()
        p = plan(s, .02)
        if p is None or apercu_cles.en_attente(s):
            _vie["couvre"] = None
            return .02 if apercu_cles.en_cours() else .5
        soigne = depuis > SOIN * (2 if _vie["duree"].get(pleine(s), 0) > .12 else 1)     # une image longue à affiner retarderait le prochain geste : on attend d'être sûr
        q = suivante(s, p, soigne, s.frame_current)
        if q is None:
            if _vie["couvre"]:                          # le dernier morceau de barre
                _vie["couvre"] = None
                T().redraw()
            if time.perf_counter() - _vie["ronde"] > 3:         # un raccourci, un script : rien ne l'a dit
                _vie["ronde"] = time.perf_counter()
                apercu_cles.ombre()
            return .4
        return _remplit(s, p, *q, soigne)
    except Exception:                                   # une panne d'aperçu ne doit pas revenir en boucle
        _vie["faute"] += 1
        _vie["couvre"] = None
        traceback.print_exc()
        return 5.0 if _vie["faute"] < 5 else None


def _remplit(s, p, f, n, soigne):
    at, cles, t, tete = p[0], p[1], time.perf_counter(), s.frame_current
    ici = cles.get(tete)
    with apercu_image.ailleurs(s, at):
        while True:
            if not fait(s, at, f, cles[f], n):
                apercu_image.reveille(at)
                return .5
            q = suivante(s, p, soigne, tete) if time.perf_counter() - t < TOUR else None
            if q is None:
                break
            f, n = q
    tex = RESERVE.prend(ici) if ici else None           # la vue repart de ses premiers échantillons à chaque retour : l'image gardée la couvre, et rien ne tremble
    maintenant = time.perf_counter()
    _vie["couvre"] = (tex, apercu_image.cadre(s, at), at[2].as_pointer(), ici, maintenant) if tex else None
    if maintenant - _vie["vu"] > .15:
        _vie["vu"] = maintenant
        T().redraw()
    return .004


def couverture():
    """Dans le dessin de la vue, pendant le remplissage : (image, cadre), ou None"""
    c, q = bpy.context, _vie["couvre"]
    if q is None or _vie["lit"] or q[2] != c.region.as_pointer() or time.perf_counter() - q[4] > 1 or not libre():
        return None
    s = c.scene
    if s.ak_2d and (s.ak_onion or c.mode != "OBJECT"):       # sous l'image, il y a les pelures et les traits bruts : on dessine dessus
        return None
    d = apercu_cles.derniere(s)
    if d is None or d.get(s.frame_current) != q[3] or apercu_image.cadre(s, (c.window, c.area, c.region, c.space_data)) != q[1]:
        return None
    return q[0], q[1]


def vide():
    """Libère toutes les images"""
    RESERVE.vide()
    apercu_image.rends(RESERVE.partis)
    _vie.update(couvre=None, faute=0)
    geste()


def _dessous():
    """Avant les poignées du kit : l'image gardée couvre la vue pendant le remplissage"""
    try:
        if in_comp(bpy.context.scene):
            apercu_image.vue_dessinee()
            q = couverture()
            if q:
                apercu_image.montre(*q)
    except Exception:
        _vie["couvre"] = None
        traceback.print_exc()


_poignee = None


def register():
    """Inscrit tôt : ce que les autres dessinent dans la vue passe par-dessus"""
    global _poignee
    if bpy.app.background:
        return
    apercu_cles.branche(True)
    _vie.update(marche=True, couvre=None, su=None, faute=0, lit=False)
    _poignee = bpy.types.SpaceView3D.draw_handler_add(_dessous, (), "WINDOW", "POST_PIXEL")
    bpy.app.timers.register(_tour, first_interval=2, persistent=True)


def unregister():
    global _poignee
    _vie["marche"] = False
    if bpy.app.timers.is_registered(_tour):
        bpy.app.timers.unregister(_tour)
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    vide()
    apercu_cles.branche(False)
    apercu_image.oublie()
