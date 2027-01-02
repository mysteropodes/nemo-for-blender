"""L'aperçu en mémoire, calculé par le moteur 2D quand il sait dessiner la compo : la même image que l'export, plusieurs fois plus vite. Au premier refus, Blender la dessine comme avant.
Lire une compo prend du temps, et peut éteindre dans la vue ce que le moteur dessine lui-même : elle s'ouvre pour une série d'images et se referme avant que Blender reprenne la main (seance)."""
import glob
import os
import threading
import time
import traceback
import bpy
from . import apercu_cadre, apercu_cles, apercu_course, apercu_envoi, apercu_modele3d, finesse, fusion_vue, lit_posees, rangement, refus_2d, temps_lecture, tl_vue
from .moteur_2d import Moteur, bibliotheque

NOM = "moteur 2D 5"                                     # dans la clé de chaque image : à changer si ses images changent
LEGER, SUITE, LONG = .06, .2, 1.0                       # secondes : ouvrir sans que cela se sente ; au moins, puis au plus, d'affilée, quand personne ne se sert de Blender
_moteurs = {}                                           # {(largeur, hauteur): le moteur, ou None pendant qu'il s'ouvre}
_couts = {}                                             # ce que coûte d'ouvrir puis de fermer une compo
_refus = {}                                             # {compo: (l'état refusé, la raison)}
_passage = [None]                                      # la texture où l'image arrive avant d'être réduite
_la = {"compo": None, "scene": None, "long": False, "serie": "", "lance": False, "panne": None, "neuf": True, "temoin": "", "essai": False, "posees": frozenset()}


def permis(scene):
    """Ses images viennent-elles du moteur, s'il ne refuse pas ?"""
    return _voulu() and finesse.MARQUE in scene and not scene.render.film_transparent and refus_2d.reste(scene) is None and bibliotheque() is not None


def nom(scene):
    return NOM + apercu_modele3d.nom(scene) if permis(scene) else ""


def raison(scene):
    """Pourquoi Blender dessine cette compo, ou rien"""
    return next((r for (u, _q), (_e, r) in reversed(_refus.items()) if u == scene.session_uid), "")


def qui(scene):
    """La compo, et celles qu'elle montre en ce moment parmi les compos posées dedans : chaque partie d'un film monté a sa vitesse, et ses raisons d'aller à Blender"""
    return scene.session_uid, _la["posees"]


# ---------------------------------------------------------------- le moteur
def _temoin(pid=0):
    """Posé le temps d'ouvrir le moteur, puis de faire sa première image, et jamais entre les deux : fermer Blender à ce moment-là n'est pas une panne. S'il est encore là au démarrage, la carte graphique a emporté Blender : le moteur ne se rouvre plus tout seul"""
    return os.path.join(rangement.dossier("moteur_2d"), f"ouverture-{pid or os.getpid()}")


def _version():
    q = os.stat(bibliotheque())
    return f"{bpy.app.version_string} {q.st_size} {int(q.st_mtime)}"


def _tombe():
    """La dernière ouverture, avec ce Blender et cette bibliothèque, n'est pas allée au bout"""
    for p in _perdus():
        try:
            with open(p, encoding="utf-8") as h:
                if h.read() == _version():
                    return True
        except OSError:
            pass
    return False


def _perdus():
    """Les témoins des Blender qui ne tournent plus"""
    return [p for p in glob.glob(_temoin("*")) if not rangement.vivant(int(p.rsplit("-", 1)[1]))]


def _voulu():
    x = bpy.context.preferences.addons.get(__package__)
    if _la["panne"] is None and bibliotheque() is not None:
        _la["panne"] = _tombe()
        if _la["panne"]:
            print("Nemo Kit : le moteur 2D a arrêté Blender la dernière fois, l'aperçu s'en passe. Les préférences du kit peuvent le rallumer.")
    return not _la["panne"] and (x is None or x.preferences.apercu_moteur)


def rallume():
    """Le réglage vient de changer : on lui redonne sa chance"""
    ferme()
    for p in _perdus():
        _range(p)
    _refus.clear()
    apercu_course.oublie()
    apercu_modele3d.rallume()
    _la["panne"] = False


def _range(p=None):
    try:
        os.remove(p or _la["temoin"] or _temoin())
    except OSError:
        pass


def _pose():
    _la["temoin"] = _temoin()
    with open(_la["temoin"], "w", encoding="utf-8") as h:
        h.write(_version())


def _ouvre(taille):
    try:
        m = Moteur(bibliotheque(), *taille)
        _range()                                        # avant de le donner : la première image pose le sien
        _moteurs[taille] = m
    except Exception as e:                              # pas de carte qui convienne : Blender garde l'aperçu
        print("Nemo Kit, aperçu :", e)
        _la["panne"] = True
        _range()


def _moteur(scene):
    """Celui de cette taille. Le premier s'ouvre à côté, en une demi-seconde : None d'ici là"""
    r = scene.render
    taille = r.resolution_x, r.resolution_y
    if taille not in _moteurs:
        for k in [k for k, m in _moteurs.items() if m is not None]:
            _moteurs.pop(k).ferme()
        _moteurs[taille] = None
        if _la["neuf"]:
            _pose()
        threading.Thread(target=_ouvre, args=(taille,), daemon=True).start()
    return _moteurs[taille]


# ---------------------------------------------------------------- une série d'images
def seance(scene, longue, pour=""):
    """Une série commence. longue : personne n'attend ; on peut prendre le temps d'ouvrir une compo lourde. pour : « remplit » la réserve au repos, ou « lit » et garde la compo ouverte jusqu'à l'arrêt ; le plus rapide des deux s'en charge. Sinon le moteur, s'il sait"""
    _la.update(scene=scene.session_uid, long=longue, serie=pour)


def ferme():
    """La série est finie : la vue retrouve tout ce que la compo ouverte lui avait pris"""
    c, _la["compo"] = _la["compo"], None
    fusion_vue.COUVERTE[:] = []
    if c is not None:
        t = time.perf_counter()
        try:
            apercu_modele3d.ferme()
            c.ferme()
        except (ReferenceError, RuntimeError) as e:     # le projet a changé pendant la lecture
            print("Nemo Kit, aperçu :", e)
        bpy.context.view_layer.update()
        _couts[_la["scene"], _la["posees"]] = _la["cout"] + time.perf_counter() - t


def duree(court, main=0):
    """Combien de temps d'affilée calculer : ouvrir une compo, et rendre la main à la vue, ne valent le coup que pour beaucoup d'images. main : la souris bouge encore (apercu_garde._remplit)"""
    if not _la["long"]:
        return court
    if _la["compo"] is None:                            # Blender dessine : rendre la main après chaque image coûterait presque autant qu'elle
        return (SUITE, LEGER, SUITE)[main]
    if main:
        return max(main * 2 * LEGER, _la["cout"] * (1 + main) / 2)
    return max(SUITE, min(LONG, 6 * _la["cout"]), 1.5 * _la["cout"])


def _compo(scene):
    """La compo ouverte, avec tout ce qui ne change pas déjà envoyé. None : pas cette fois"""
    if _la["compo"] is not None:
        return _la["compo"]
    if _couts.get(qui(scene), LONG) > LEGER and not _la["long"]:
        return None
    m = _moteur(scene)
    if m is None or not apercu_modele3d.pret(scene):
        return None
    from . import lit_compo                             # chargé à la première image seulement
    t = time.perf_counter()
    if any(o.hide_get() and not o.hide_viewport for o in scene.objects) or tl_vue.guides(scene):
        raise refus_2d.Refus("un calque ne se voit que dans la vue, ou qu'au rendu")
    if _la["neuf"]:
        _la["essai"] = True
        _pose()
    fusion_vue.COUVERTE[:] = [True]
    c = lit_compo.ouvre(scene, False, apercu_modele3d.accepte())
    _la.update(compo=c, cout=0)
    apercu_modele3d.ouvre(c, m)
    m.fond(*c.fond)
    c.envoie(m)
    _la["cout"] = _couts[qui(scene)] = time.perf_counter() - t
    return c


def _perd(scene):
    """Blender va-t-il plus vite ici ? Tant qu'on ne le sait pas, il fait les premières images, le temps de comparer"""
    k = qui(scene)
    if not _la["serie"]:
        return False
    if _la["compo"] is None and apercu_course.temps(k, False) is None:
        return True
    return apercu_course.lent(k)


def _comme_la_vue(c):
    """Ce que montre la vue est-il ce que montre le rendu ? Un calque choisi hors de sa durée n'y est qu'en fil de fer"""
    return all(o.hide_render == o.hide_viewport or o.display_type == "WIRE" for o in (*c.calques_kit, *c.modeles))


def _posees(scene, f):
    """Ce que la compo montre à l'image f parmi celles qui sont posées dedans. Il faut y être pour le savoir ; Blender, s'il la dessine, n'aura plus à y venir"""
    G = lit_posees.groupes(scene) if temps_lecture.used(scene) else ()
    if G and (scene.frame_current != f or scene.frame_subframe):
        scene.frame_set(f)
    return lit_posees.montrees(G) if G else frozenset()


def prend(scene, at, f, texture):
    """L'image f de la compo, à la taille que garde l'aperçu, ou None : à Blender. texture : de quoi en avoir une de cette taille"""
    if _la["scene"] != scene.session_uid or not permis(scene) or bpy.context.mode != "OBJECT":
        return None
    try:
        return _prend(scene, at, f, texture)
    except refus_2d.Ailleurs:                           # une autre partie du film
        ferme()
        return _prend(scene, at, f, texture)


def _prend(scene, at, f, texture):
    if _la["compo"] is None:
        _la["posees"] = _posees(scene, f)
    etat = apercu_cles.version()
    if _refus.get(qui(scene), (None,))[0] == etat:
        return None
    from . import lit_instants, lit_video
    try:
        if _perd(scene):
            ferme()
            return None
        t, neuve = time.perf_counter(), _la["compo"] is None
        c = _compo(scene)
        if c is None:
            return None
        apercu_course.commence(qui(scene), True, _la["lance"])
        _la["lance"] = True
        m = _moteurs[c.largeur, c.hauteur]
        points = lit_instants.dessine(c, m, f)
        if neuve and lit_video.ouvertes():              # chaque ouverture recharge les films
            _la["cout"] = _couts[qui(scene)] = time.perf_counter() - t
        if not _comme_la_vue(c):
            raise refus_2d.Refus("un calque ne se voit que dans la vue, ou qu'au rendu")
        at[3].region_3d.update()
        q = apercu_cadre.mesure(scene, at)
        if q is None:
            return None
        tex = texture(q[2])
        part = apercu_cadre.part(*q, (c.largeur, c.hauteur))
        if part is None:
            apercu_envoi.pose(points, tex)
        else:
            _passage[0] = apercu_envoi.pose(points, _passage[0])
            apercu_envoi.reduit(_passage[0], tex, *part)
        if _la["neuf"]:                                 # la première est passée : la carte s'en sort
            _la["neuf"] = False
        return tex
    except refus_2d.Ailleurs:
        raise
    except refus_2d.Refus as e:
        _refus[qui(scene)] = etat, str(e)
    except Exception:                                   # un défaut du moteur : plus d'essai jusqu'à la prochaine ouverture de Blender
        traceback.print_exc()
        if apercu_modele3d.fautif():
            _refus[qui(scene)] = etat, "le moteur 3D s'est arrêté"
        else:
            _la["panne"] = True
    finally:
        if _la["essai"]:                                # faite, refusée ou ratée : Blender est toujours là
            _la["essai"] = False
            _range()
    ferme()
    return None


def adieu():
    """Blender se ferme de lui-même, peut-être pendant que le moteur s'ouvre"""
    if _la["temoin"]:
        _range()


def oublie():
    """Kit éteint, ou autre projet"""
    ferme()
    apercu_modele3d.oublie()
    for k in [k for k, m in _moteurs.items() if m is not None]:
        _moteurs.pop(k).ferme()
    _couts.clear()
    _refus.clear()
    _passage[0] = None
    _la.update(scene=None, long=False, serie="")
    apercu_course.oublie()
    apercu_envoi.oublie()
