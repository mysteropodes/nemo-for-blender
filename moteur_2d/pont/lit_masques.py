"""Les masques et les caches d'un calque : un groupe d'images d'opacité, qui ne garde du calque que ce qu'il montre. Mêmes règles que `caches.py` et `mattes_image.py` du kit."""
import numpy as np
try:
    from . import refus
    from .lit_effets import RAYON, Ligne, bord, ferme, halos, ouvre
    from .lit_matieres import PX, Habit
    from .moteur import DOUX, FLOU, GARDE, PERCE, PLEIN, PLUS_GRAND, UN_SEUL
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus
    from lit_effets import RAYON, Ligne, bord, ferme, halos, ouvre
    from lit_matieres import PX, Habit
    from moteur import DOUX, FLOU, GARDE, PERCE, PLEIN, PLUS_GRAND, UN_SEUL

CACHE = "AK Cache"                                      # le modificateur du kit, que le moteur remplace


def sources(o):
    """Les calques qui servent de cache à celui-ci"""
    S = refus.kit("mattes_image").sources
    return [x for q in refus.kit("caches").live(o) for x in S(q)]


def verifie(o, x):
    """Ce cache est-il à la portée de l'essai ?"""
    c = refus.kit("caches")
    if x.type not in refus.PLATS:
        refus.non(f"cache de sorte {x.type}", o)
    if c.live(x):
        refus.non("cache lui-même découpé", o)
    doux = bord(halos(x))
    suivi = {refus.kit("fx_pile").path(doux[0], RAYON[doux[1]])} if doux else set()      # la largeur du bord est relue à chaque image
    if any(c.startswith('["fx') for c in refus.courbes(x) - suivi):
        refus.non("cache dont un effet est animé", o)
    if refus.courbes(x.data) or getattr(x.data, "shape_keys", None):
        refus.non("masque ou cache dont la forme est animée", o)


def _suivi(scene, x, chemin, defaut):
    """Une fonction qui donne la valeur de ce réglage à l'image courante. Blender ne recalcule pas un calque masqué : ses clés se lisent directement"""
    nom = chemin[2:-2]
    ad = x.animation_data
    if ad and any(d.data_path == chemin for d in ad.drivers):
        refus.non(f"cache dont l'opacité est tenue par une expression ({nom})", x)
    if ad and ad.action:
        for l in ad.action.layers:
            for s in l.strips:
                for b in s.channelbags:
                    for c in b.fcurves:
                        if c.data_path == chemin and b.slot_handle == ad.action_slot_handle:
                            return lambda: float(c.evaluate(scene.frame_current_final))
    return lambda: float(x.get(nom, defaut))


def _valeur(scene, x, dossier):
    """Ce que vaut un cache : son opacité, nulle hors de ses points d'entrée et de sortie, comme `follow` du kit"""
    p, t = _suivi(scene, x, '["ak_opacite"]', 100.0), _suivi(scene, x, '["ak_trans"]', 0.0)
    r = "ak_rendu" in x

    def dedans(q, image):
        return q.get("ak_duree", 0) < .5 or q.get("ak_entree", 0) - .5 <= image <= q.get("ak_sortie", 0) + .5

    def vaut():
        image = scene.frame_current_final
        if not dedans(x, image) or dossier is not None and not (dossier.get("ak_visible", 1) and dedans(dossier, image)):
            return 0.0
        return min(1.0, max(0.0, p() / 100 * (1 - t() + (float(x["ak_rendu"]) if r else 0))))
    return vaut


def _gris(o, x):
    """La luminance d'un cache de couleur unie, telle qu'on la voit"""
    n = refus.kit("aplats").color_source(x)
    if n is None or n.type != "RGB":
        return lambda: 1.0
    return lambda: float(max(0.0, np.dot(tuple(n.outputs[0].default_value)[:3], (.2126, .7152, .0722)))) ** (1 / 2.2)


def _part(compo, o, q, mode):
    """Les lignes qui posent ce que montre un cache, avec ce mode (0 : par-dessus, à la façon de l'opacité)"""
    M = refus.kit("mattes_image")
    S = M.sources(q)
    coffre = refus.kit("dossier").ctl(q.coll) if q.coll else None
    out = []
    for x in S:
        cle = compo.place(x, o)                         # ce cache est lu dans le plan du calque qu'il découpe
        vaut, clair = _valeur(compo.scene, x, coffre), q.mode == "LUMA"
        dans = M.in_shader(q)
        gris = _gris(o, x) if clair and not dans else None
        flou = bord(halos(x))
        for m in compo.formes_de(x):
            p = 0
            if dans:
                h = Habit(x, m)
                if h.lus() & refus.courbes(x) or h.anime:
                    refus.non("cache dont un effet est animé", o)
                p = compo.peins(x, m, h, clair) if h.peint else 0
            opacite = (lambda v=vaut, g=gris: v() * g()) if gris else vaut
            r = _suivi(compo.scene, x, refus.kit("fx_pile").path(flou[0], RAYON[flou[1]]), 0.0) if flou else None
            genre, forme = (PLEIN, m.numero) if not flou else (FLOU, m.numero) if flou[1] != "plume" else (DOUX, compo.plume(x, m))
            out.append(Ligne(genre, cle, forme, mode, opacite, rayon=(lambda r=r: max(0.0, r()) / PX) if r else None, peinture=p, vif=True))
    if not out:                                         # un cache sans surface ne montre rien
        out.append(Ligne(PLEIN, None, compo.ecran(), mode, lambda: 0.0))
    return out


def _entier(compo, o, q, mode, inverse):
    """Un cache comme une seule image, inversée ou non, posée d'un coup"""
    L = _part(compo, o, q, 0)
    if len(L) == 1 and not inverse:
        L[0].mode = mode
        return L
    if inverse:
        return [ouvre(mode), Ligne(PLEIN, None, compo.ecran()), *_part(compo, o, q, PERCE), ferme()]
    return [ouvre(mode), *L, ferme()]


def enveloppe(compo, o, lignes):
    """Ces lignes, réduites à ce que montrent les masques et les caches du calque"""
    G = refus.kit("caches").groups(o)
    out = [ouvre(), *lignes]
    for g in G:
        out.append(ouvre(GARDE))
        for n, q in enumerate(g):
            retire = q.op == "SUB"
            if n == 0:
                out += _entier(compo, o, q, 0, bool(q.invert) != retire)
            elif retire:
                out += _entier(compo, o, q, GARDE, True) if not q.invert else _entier(compo, o, q, GARDE, False)
            else:
                mode = {"DIFF": UN_SEUL, "ADD": 0 if q.dessin else PLUS_GRAND}.get(q.op, GARDE)
                out += _entier(compo, o, q, mode, bool(q.invert))
        out.append(ferme())
    return [*out, ferme()]
