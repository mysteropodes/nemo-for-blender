"""Le suivi de caméra 3D : semer des détails sur toute l'image, les suivre, écarter ce qui bouge, puis retrouver la caméra. Le calcul est celui de Blender (libmv) ; ici, tout ce qu'un opérateur ferait à la main autour.
Le film de ce suivi est à part (« ak_clip3d ») : les points posés pour le suivi 2D et la stabilisation n'y sont pas mêlés."""
import os
from contextlib import contextmanager
import bpy
import numpy as np
from . import camera_math as cm
from .track_points import desk, first_file, marks, moment, run, shape

PAS = 8                                                 # images suivies d'un trait, entre deux semis
CASES = (9, 5)                                          # l'image est découpée ainsi : chaque case doit garder ses détails
PAR_CASE = 2
FONDU = 4                                               # un changement de plan peut s'étaler sur autant d'images


class Echec(Exception):
    """Ce qu'on dit à l'utilisateur quand la caméra ne se retrouve pas"""


def clip_of(src, make=False):
    c, p = src.ak_clip3d, first_file(src)
    if (c is None or bpy.path.abspath(c.filepath) != p) and make:
        if not os.path.exists(p):                       # Blender plante sur une vidéo absente
            raise Echec("Vidéo introuvable : " + os.path.basename(p))
        c = bpy.data.movieclips.load(p, check_existing=False)
        c.name = "Caméra 3D · " + src.name
        src.ak_clip3d = c
    return c


def _jette(context, c, noms):
    if noms:
        for t in c.tracking.tracks:
            t.hide = False
            t.select = t.name in noms
        with desk(context, c, 1):
            bpy.ops.clip.delete_track("EXEC_DEFAULT")


def _case(co):
    return min(CASES[0] - 1, max(0, int(co[0] * CASES[0]))), min(CASES[1] - 1, max(0, int(co[1] * CASES[1])))


def _seme(context, c, f, vivants):
    """De nouveaux détails, dans les cases qui en manquent. Rend leurs noms"""
    tr, (w, h) = c.tracking.tracks, c.size
    la = [np.array(marks(tr[n])[f].co) for n in vivants]
    plein = {}
    for co in la:
        plein[_case(co)] = plein.get(_case(co), 0) + 1
    if sum(min(PAR_CASE, v) for v in plein.values()) >= .8 * PAR_CASE * CASES[0] * CASES[1]:
        return []
    avant, loin = {t.name for t in tr}, w * .028
    for t in tr:
        t.select = False
    with moment(context, c, f):
        for seuil in (.2, .03, .004, .0005):            # d'abord les détails francs ; s'il en manque, on est moins exigeant
            bpy.ops.clip.detect_features("EXEC_DEFAULT", placement="FRAME", margin=max(16, int(w * .015)), threshold=seuil, min_distance=int(loin))
            neufs = [t for t in tr if t.name not in avant]
            if len({_case(t.markers[0].co) for t in neufs}) >= .8 * CASES[0] * CASES[1]:
                break
    garde, trop, px = [], [], np.array((w, h))
    for t in neufs:
        co = np.array(t.markers[0].co)
        k = _case(co)
        if plein.get(k, 0) >= PAR_CASE or any(np.linalg.norm((co - q) * px) < loin for q in la):
            trop.append(t.name)
            continue
        plein[k] = plein.get(k, 0) + 1
        la.append(co)
        garde.append(t.name)
        r = np.full(2, max(9, w * .0075)) / px
        shape(t.markers[0], np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * r, r * 2.6)
        t.motion_model, t.pattern_match, t.use_brute, t.use_normalization, t.correlation_min, t.margin = "Affine", "KEYFRAME", True, True, .8, 4
    _jette(context, c, set(trop))
    return garde


def _coupure(tr, noms, F):
    """L'image après laquelle presque tout se perd : un changement de plan, net ou en fondu court. F : images dans le sens du suivi"""
    M = [marks(tr[n]) for n in noms]
    for f, g in zip(F, F[FONDU:]):
        ici = [m for m in M if f in m]
        if len(ici) >= 12 and sum(g in m for m in ici) < .4 * len(ici):
            return f
    return None


def seme_et_suit(context, clip, K, ici):
    """Suit des détails sur tout le plan où est l'image « ici », vers la fin puis vers le début, et s'arrête aux changements de plan.
    Générateur : rend l'avancement, de 0 à 1 ; sa valeur finale est la liste des images du plan"""
    tr = clip.tracking.tracks
    _jette(context, clip, {t.name for t in tr})
    bouts, total = [], max(1, K[-1] - K[0])
    for arriere, fin in ((False, K[-1]), (True, K[0])):
        a, sens = ici, -1 if arriere else 1
        vivants = [t.name for t in tr if ici in marks(t)]
        while a != fin:
            vivants += _seme(context, clip, a, vivants)
            n = min(PAS, abs(fin - a))
            for t in tr:
                t.select, t.lock = t.name in vivants, False
            if vivants:
                run(context, clip, a, n, arriere)
            q = _coupure(tr, vivants, [a + sens * i for i in range(-min(FONDU, abs(a - ici)), n + 1)])
            if q is not None:
                a = q
                break
            a += sens * n
            vivants = [k for k in vivants if a in marks(tr[k])]
            yield (abs(a - ici) + (abs(bouts[0] - ici) if arriere else 0)) / total
        bouts.append(a)
    plan = range(bouts[1], bouts[0] + 1)
    for t in tr:                                        # rien de ce qui a survécu à la coupure ne compte
        for f in [f for f in marks(t) if f not in plan]:
            t.markers.delete_frame(f)
    return [k for k in K if k in plan]


def _pistes(clip):
    """[{image: (x, y) en pixels}], dans l'ordre des détails du film"""
    w, h = clip.size
    return [{f: (m.co[0] * w, m.co[1] * h) for f, m in marks(t).items()} for t in clip.tracking.tracks]


@contextmanager
def _compo_gardee(scene):
    """Le calcul de Blender donne à la compo la taille de la vidéo, et règle sa caméra au passage : une vidéo agrandie débordait alors du cadre"""
    d = scene.camera.data if scene.camera and scene.camera.type == "CAMERA" else None
    garde = [(x, n, getattr(x, n)) for x, L in ((scene.render, ("resolution_x", "resolution_y", "pixel_aspect_x", "pixel_aspect_y")),
                                                (d, ("sensor_fit", "sensor_width", "sensor_height", "lens", "shift_x", "shift_y"))) if x for n in L]
    try:
        yield
    finally:
        for x, n, v in garde:
            if getattr(x, n) != v:
                setattr(x, n, v)


def _resout(context, clip, K, focale, paire=None, trepied=False):
    """Une tentative. Rend (note, erreur, part d'images retrouvées), la note la plus basse gagne ; None si le calcul échoue"""
    s, cam, ob = clip.tracking.settings, clip.tracking.camera, clip.tracking.objects[0]
    cam.sensor_width, cam.units, cam.k1, cam.k2, cam.k3 = 36.0, "MILLIMETERS", 0, 0, 0
    cam.principal_point = (0, 0)
    cam.focal_length_pixels = focale
    s.use_tripod_solver = trepied
    s.use_keyframe_selection = paire is None and not trepied
    s.refine_intrinsics_focal_length = True
    s.refine_intrinsics_principal_point = s.refine_intrinsics_radial_distortion = s.refine_intrinsics_tangential_distortion = False
    if paire:
        ob.keyframe_a, ob.keyframe_b = paire
    with _compo_gardee(context.scene), desk(context, clip, K[0]):
        try:
            bpy.ops.clip.solve_camera("EXEC_DEFAULT")
        except RuntimeError:
            return None
    r = ob.reconstruction
    if not r.is_valid or not len(r.cameras):
        return None
    part = len({q.frame for q in r.cameras} & set(K)) / len(K)
    f = cam.focal_length_pixels / max(clip.size)
    fou = 1 if .35 < f < 6 else 4                       # objectif impossible : le calcul s'est trompé de scène
    E = [t.average_error for t in clip.tracking.tracks if t.has_bundle]
    if len(E) < 8:
        return None
    # la médiane : deux ou trois détails partis de travers ne doivent pas faire rejeter la bonne caméra
    return float(np.median(E)) / max(part, .05) ** 3 * fou, r.average_error, part


def _essaie(context, clip, K, essais):
    """Le meilleur de ces essais, remis en place : (résultat, essai), ou None"""
    L = [(n, e) for e in essais for n in [_resout(context, clip, K, *e)] if n]
    if not L:
        return None
    n, e = min(L, key=lambda q: q[0][0])
    return (n if e == essais[-1] else _resout(context, clip, K, *e) or n), e


def trouve(context, clip, K):
    """La caméra, à partir des détails suivis. Générateur : rend l'avancement ; sa valeur finale est (erreur, trépied)"""
    tr, w = clip.tracking.tracks, max(clip.size)
    _jette(context, clip, {t.name for t in tr if len(marks(t)) < min(10, len(K))})
    tol = max(1.0, w * .0009)
    _jette(context, clip, {n for n, m in zip([t.name for t in tr], cm.colles(_pistes(clip), K)) if m})
    for pas in (10, 24):                                # un passant lent ne se voit que sur un grand écart
        M = _pistes(clip)
        noms = [t.name for t in tr]
        _jette(context, clip, {noms[i] for i in cm.mobiles(M, K, tol, pas)})
        yield .1
    if len(tr) < 10:
        raise Echec("Pas assez de détails fixes dans cette vidéo pour retrouver la caméra")
    M = _pistes(clip)
    D = cm.departs(M, K, tol * 1.5)
    yield .2
    fixe = not D or max(q[3] for q in D) < w * .0008    # partout, une simple rotation explique l'image : la caméra est sur pied
    general = [(w * k, p, False) for p in [q[1:3] for q in D[:3]] + [None] for k in (.75, 1.3)]
    best = None
    for essais in ([[(w * k, None, True) for k in (.8, 1.6)], general] if fixe else [general]):
        best = _essaie(context, clip, K, essais)
        yield .5
        if best:
            break
    if best is None:
        raise Echec("La caméra bouge trop peu, ou l'image change trop : rien à calculer sur ce plan")
    fixe = best[1][2]
    for i in range(6):                                  # on retire les détails qui jurent, et on recommence tant qu'il y en a
        E = np.array([t.average_error if t.has_bundle else 1e9 for t in tr])
        mauvais = E > max(w * .0004, 3 * np.median(E[E < 1e8]))
        if not mauvais.any() or (~mauvais).sum() < 14:
            break
        _jette(context, clip, {t.name for t, q in zip(list(tr), mauvais) if q})
        # le même départ d'abord ; s'il ne mène plus au même endroit, les autres
        suite = _essaie(context, clip, K, [best[1]])
        if suite is None or suite[0][0] > 1.3 * best[0][0]:
            suite = _essaie(context, clip, K, [best[1], *([(w * 1.6, None, True)] if fixe else general)])
        if suite is None:
            raise Echec("Pas assez de détails fixes dans cette vidéo pour retrouver la caméra")
        best = suite
        yield .5 + .08 * (i + 1)
    n = best[0]
    if n[1] > w * .002:
        raise Echec("Le calcul ne tombe pas juste sur ce plan : trop de choses bougent, ou l'image est trop floue")
    if n[2] * len(K) < 12:                              # une partie du plan vaut mieux que rien, si elle se tient
        raise Echec("La caméra ne se retrouve que sur une partie du plan : choisir un moment où le décor se voit bien, puis relancer")
    return n[1], fixe, n[2]
