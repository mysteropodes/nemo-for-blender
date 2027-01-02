"""L'aperçu en mémoire : les images gardées, et l'ordre où on les remplit. Pendant un temps mort, un petit morceau à la fois ; au premier geste, tout s'arrête. Une souris qui ne fait que bouger n'arrête rien : la main garde seulement sa part du temps."""
import time
import traceback
import bpy
from . import apercu_cadre, apercu_cles, apercu_course, apercu_image, apercu_moteur, apercu_range, film_garde
from .apercu_memoire import Reserve, ordre
from .units import T, gesture, in_comp

RESERVE = Reserve(1 << 30)
REPOS, SOIN, TOUR, TOT = .6, 2.5, .04, 1.2                        # secondes sans geste avant de remplir, puis avant d'affiner ; avant d'ouvrir une compo lourde au moteur 2D : TOT ; durée d'un passage : au-delà, la main revient à Blender
VITE = ((.06, None), (.12, 4), (9e9, 1))                # une image qui prend plus que ça se fait d'abord en moins d'échantillons : 1, c'est la qualité de la lecture de Blender
FILE = .12                                              # secondes : entre deux mouvements d'une souris qui ne s'arrête pas
FLANE = 3.0                                             # secondes sans clic : la souris qui bouge encore ne prépare rien, les passages s'allongent
PAUSE = .006                                            # entre deux morceaux de relecture : la main passe à Blender
MOI = "NEMO_KIT_OT_apercu"                              # nos propres gestes : ils ne nous arrêtent pas
A_COTE = []                                             # (le veut-on dans cette compo ? ; en calculer un de plus) : ce qui se garde en plus du cadre, une fois celui-ci prêt (hors_cadre_garde.py)
_vie = {"geste": 0.0, "souris": 0.0, "su": None, "couvre": None, "duree": {}, "marche": False, "faute": 0, "lit": False, "chaud": False, "vu": 0.0, "ronde": 0.0, "tete": (None, None, None)}


def reglages():
    p = bpy.context.preferences.addons.get(__package__)
    return p.preferences if p else None


def actif():
    r = reglages()
    return bool(r and r.apercu)


def total():
    """La mémoire de l'aperçu, en octets"""
    r = reglages()
    return r.apercu_memoire << 20 if r and r.apercu_memoire else apercu_range.memoire()


def limite():
    """Ce qu'en ont les images du cadre : le reste va à ce qui se garde à côté"""
    q, s = total() - film_garde.RESERVE.total, bpy.context.scene
    RESERVE.limite = q * 3 // 4 if s and any(veut(s) for veut, _f in A_COTE) else q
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


def su(scene):
    """Le plan d'après ce qu'on sait déjà, sans rien relire ; None si quelque chose a pu changer"""
    q = apercu_image.permis(scene)
    c = q and apercu_cles.sue(scene, q[0][0].view_layer, q[1])
    return (q[0], c[2], c[0], c[1]) if c and c[:2] == zone(scene) else None


def vite(scene):
    """Le plan pour lire tout de suite : celui qu'on sait, ou relu au plus court. Le reste se vérifie pendant la lecture"""
    p = su(scene)
    if p is None:
        with apercu_cles.au_plus_court():
            p = plan(scene)
    return p


def pretes(scene):
    """Images de la zone déjà gardées, d'après ce qu'on sait sans rien recalculer : pour la barre"""
    c = apercu_cles.probable(scene)
    return [f for f, k in c.items() if k in RESERVE] if c else []


def pleine(scene):
    return scene.eevee.taa_samples or 16


def fait(scene, at, f, cle, n):
    """Calcule l'image f et la garde, ou la reprend sur le disque si elle y est. La compo ne revient pas où elle était : à l'appelant de le faire"""
    if apercu_range.relit(RESERVE, scene, at, f, cle):
        return True
    t = time.perf_counter()
    q = apercu_image.prend(scene, at, f, n)
    if q is None:
        return False
    tex, octets, n = q
    RESERVE.pose(cle, tex, octets, n)
    apercu_image.rends(RESERVE.partis)
    if _vie["chaud"]:                                   # la première paie la mise en route de la carte graphique : elle ne dit rien des suivantes
        _vie["duree"][scene.session_uid, n] = time.perf_counter() - t
    _vie["chaud"] = True
    return True


def rangs(p, tete):
    return RESERVE.rangs(p[1], ordre(tete, p[2], p[3]))


def octets(scene, at):
    """Ce que pèse une image de cette compo, vue ainsi"""
    c = apercu_cadre.mesure(scene, at)
    return 4 * c[2][0] * c[2][1] if c else 0


def capacite(scene, at):
    return RESERVE.tient(octets(scene, at))


def finesse(cle, taille):
    """Échantillons de l'image gardée ; presque rien si elle est plus petite que ce que la vue demande : elle se lit, et se refait au repos. 0 : pas gardée"""
    n = RESERVE.finesse(cle)
    return n if not n or RESERVE.images[cle][0].width >= taille[0] - 1 else .5


def duree(scene):
    """Ce que coûte une image finie de cette compo-ci, en secondes ; 0 tant qu'aucune n'est faite : celle d'une autre compo n'en dit rien"""
    return _vie["duree"].get((scene.session_uid, pleine(scene)), 0)


def premiers(scene):
    """Les échantillons d'une première passe, d'après ce que coûte une image finie"""
    n = pleine(scene)
    d = duree(scene)
    q = next(q for t, q in VITE if d < t)
    return min(q or n, n)


def suivante(scene, p, soigne, tete):
    """(image, échantillons) à calculer maintenant : la tête d'abord, puis ce qui la suit, dans la limite de la mémoire. None quand tout y est"""
    n, vite = pleine(scene), premiers(scene)
    R = rangs(p, tete)
    RESERVE.allege(R)
    apercu_image.rends(RESERVE.partis)
    vus, max_ = set(), capacite(scene, p[0])
    reste, taille = None, apercu_cadre.mesure(scene, p[0])[2]
    for f in ordre(tete, p[2], p[3]):
        k = p[1][f]
        if k in vus:
            continue
        vus.add(k)
        if len(vus) > max_:
            break
        q = finesse(k, taille)
        if not q:
            return f, vite
        if q < n and reste is None:
            reste = f, n
    return reste if soigne else None


# ---------------------------------------------------------------- pendant un temps mort
def geste(souris=False):
    """La souris ou le clavier vient de servir. souris : elle a seulement bougé, et le remplissage continue ; tant qu'elle n'arrête pas, aucun clic n'a pu se glisser entre deux mouvements, et ce qui est relu le reste"""
    t = time.perf_counter()
    suite = souris and t - max(_vie["geste"], _vie["souris"]) < FILE
    if souris:
        _vie["souris"] = t
    else:
        _vie["geste"], _vie["couvre"] = t, None
        apercu_course.coupe()
    if not _vie["lit"] and not suite:                                 # pendant la lecture, un clic l'arrête ; la souris qui passe ne change rien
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


def _relit(scene, budget=.02):
    """Un morceau de la relecture. Ce qu'elle trouve elle-même de changé n'est pas un nouveau geste : sans cela, elle recommencerait tout"""
    v = apercu_cles.version()
    p = plan(scene, budget)
    if apercu_cles.version() != v:
        _vie.update(su=(scene.session_uid, scene.frame_current, apercu_cles.version()), couvre=None)
    return p


def _tour():
    """Minuteur. Rend le temps à attendre avant le suivant"""
    c = bpy.context
    s = c.scene
    if not _vie["marche"]:
        return None
    apercu_cles.passe()
    if not actif() or s is None or not in_comp(s) or not libre():
        geste()
        return .3
    depuis = _bouge(s)
    calme = time.perf_counter() - _vie["souris"]        # la souris qui passe
    if depuis < REPOS:
        if depuis <= .1 and apercu_cles.en_cours():     # la main bouge encore : par tout petits morceaux
            _relit(s, .008)
            return .02
        if depuis > .1 and (apercu_cles.derniere(s) is None or apercu_cles.en_cours()):       # la barre dit vite ce qui reste bon, et tout est relu quand le repos commence
            avant = apercu_cles.derniere(s)
            _relit(s, .008 if calme < FILE else .02)
            if apercu_cles.derniere(s) is not avant:
                T().redraw()
            return PAUSE
        return min(.3, max(.05, REPOS - depuis))
    try:
        limite()
        p = _relit(s)
        if p is None or apercu_cles.en_attente(s):
            _vie["couvre"] = None
            return PAUSE if apercu_cles.en_cours() else .5
        soigne = min(depuis, calme) > SOIN * (2 if duree(s) > .12 else 1)     # une image longue à affiner retarderait le prochain geste : on attend d'être sûr
        q = suivante(s, p, soigne, s.frame_current)
        if q is None:
            if _vie["couvre"]:                          # le dernier morceau de barre
                _vie["couvre"] = None
                T().redraw()
            if time.perf_counter() - _vie["ronde"] > 3:         # un raccourci, un script : rien ne l'a dit
                _vie["ronde"] = time.perf_counter()
                apercu_cles.ombre()
            if any(veut(s) and une(s, p) for veut, une in A_COTE):
                T().redraw()
                return .004
            return .01 if apercu_range.une_de_plus(RESERVE, s, p) else .4        # rien d'autre à faire : ce qui est calculé se range sur le disque
        return _remplit(s, p, *q, soigne, depuis > TOT, (2 if depuis > FLANE else 1) if calme < REPOS else 0)
    except Exception:                                   # une panne d'aperçu ne doit pas revenir en boucle
        _vie["faute"] += 1
        _vie["couvre"] = None
        traceback.print_exc()
        return 5.0 if _vie["faute"] < 5 else None


def _remplit(s, p, f, n, soigne, longue, main):
    """main : la souris bouge encore ; des passages plus courts, et du temps pour elle entre deux. 1 : on vient de cliquer, 2 : plus depuis un moment"""
    at, cles, t, tete = p[0], p[1], time.perf_counter(), s.frame_current
    ici, vue = cles.get(tete), apercu_image.cadrage(s, at)
    with apercu_image.ailleurs(s, at, longue, "remplit"):
        while True:
            if not fait(s, at, f, cles[f], n):
                apercu_image.reveille(at)
                return .5
            q = suivante(s, p, soigne, tete) if time.perf_counter() - t < apercu_moteur.duree(TOUR, main) else None
            if q is None:
                break
            f, n = q
        if ici in RESERVE and _vie["tete"][:2] != (ici, vue) and s.ak_channel == "RGB" and not s.ak_exposure and not s.ak_alpha:      # sinon la barre du viewer repeint tout
            apercu_image.rends([_vie["tete"][2]] if _vie["tete"][2] else [])
            _vie["tete"] = ici, vue, apercu_image.prend_vue(s, at, tete, pleine(s))
    tex = _vie["tete"][2] if _vie["tete"][:2] == (ici, vue) else None      # la vue repart de ses premiers échantillons à chaque retour : l'image gardée la couvre, et rien ne tremble
    maintenant = time.perf_counter()
    _vie["couvre"] = (tex, vue, at[2].as_pointer(), ici, maintenant) if tex else None
    if maintenant - _vie["vu"] > .15:
        _vie["vu"] = maintenant
        T().redraw()
    if main:
        apercu_course.coupe()
        _vie["souris"] += maintenant - t                # aucun mouvement n'a pu arriver pendant ce passage : il ne compte pas comme un arrêt
        return .05 if main > 1 else max(.04, .5 * (maintenant - t))
    return .004


def couverture():
    """Dans le dessin de la vue, pendant le remplissage : l'image de la vue telle qu'elle était, ou None"""
    c, q = bpy.context, _vie["couvre"]
    if q is None or _vie["lit"] or q[2] != c.region.as_pointer() or time.perf_counter() - q[4] > 1 or not libre():
        return None
    s = c.scene
    if s.ak_2d and (s.ak_onion or c.mode != "OBJECT"):       # sous l'image, il y a les pelures et les traits bruts : on dessine dessus
        return None
    d = apercu_cles.derniere(s)
    if d is None or d.get(s.frame_current) != q[3] or apercu_image.cadrage(s, (c.window, c.area, c.region, c.space_data)) != q[1]:
        return None
    return q[0]


def gardee(scene):
    """L'image gardée de l'instant où l'on est, si rien n'a changé depuis, ou None"""
    d = None if _vie["lit"] or gesture() else apercu_cles.derniere(scene)
    k = d.get(scene.frame_current) if d else None
    return RESERVE.images[k][0] if k in RESERVE else None


def vide():
    """Libère toutes les images"""
    RESERVE.vide()
    film_garde.RESERVE.vide()
    apercu_image.rends(RESERVE.partis)
    _vie.update(couvre=None, faute=0, tete=(None, None, None))
    geste()


def register():
    if bpy.app.background:
        return
    apercu_cles.branche(True)
    _vie.update(marche=True, couvre=None, su=None, faute=0, lit=False)
    bpy.app.timers.register(_tour, first_interval=2, persistent=True)


def unregister():
    _vie["marche"] = False
    if bpy.app.timers.is_registered(_tour):
        bpy.app.timers.unregister(_tour)
    vide()
    apercu_range.ferme()
    apercu_cles.branche(False)
    apercu_image.oublie()
