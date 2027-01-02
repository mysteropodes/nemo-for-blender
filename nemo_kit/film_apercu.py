"""L'aperçu en mémoire d'une compo qui en montre d'autres « par leur caméra ». Hors de la vue, leurs images seraient celles d'avant :
elles sont refaites à l'instant demandé, juste avant que la compo se dessine (apercu_image.py). La vue retrouve ensuite les siennes, sans rien avoir à recalculer."""
import contextlib
import gpu
from . import film_garde, film_marques, film_pile, film_vue, filmed, fusion_tranches, mips
from .film_marques import SHEET

_vues = {}                                              # {feuille: l'image que la vue y avait laissée}


def _feuilles(scene):
    return [k for k in film_marques.films(scene) if k.get(SHEET) is not None]


def regard(scene):
    """Ce qui, dans les compos filmées, change l'image sans être un calque"""
    return [(k.name, filmed.reglee(film_marques.comp_of(k))) for k in film_marques.films(scene)]


def _taille(k, scene, at):
    """Celle de la vue, pour ne pas lui faire refaire son image au retour ; plus grande si une autre vue le demande"""
    a, b = film_vue._size(k, scene, (at[2], at[3])), tuple(filmed.picture(k[SHEET]).size)
    return max(a, b) if film_vue._look.get("area") else a


def _recopie(src, img, toiles):
    tex = gpu.texture.from_image(img)
    with gpu.types.GPUFrameBuffer(color_slots=[tex]).bind():
        fusion_tranches._pass("TEL", src, src, (0.0, 0.0, 1.0))
    mips.fill(tex, src, toiles)


def _garde(p, img, toiles):
    """Met de côté l'image de la vue, la première fois qu'on la remplace"""
    if p in _vues or film_vue._look["stale"]:
        return
    src, size = gpu.texture.from_image(img), tuple(img.size)
    t = gpu.types.GPUTexture(size, format="RGBA16F")
    with gpu.types.GPUFrameBuffer(color_slots=[t]).bind():
        fusion_tranches._pass("TEL", src, src, (0.0, 0.0, 1.0))
    _vues[p] = t


def prend(scene, at, n, toiles):
    """Refait les images des compos filmées qui se voient à l'instant où l'on est. toiles : celles de cette fenêtre, gardées par celui qui appelle"""
    K = _feuilles(scene)
    if not K:
        return
    tailles = {k: _taille(k, scene, at) for k in K}
    voulu = lambda k: min(n, film_marques.comp_of(k).eevee.taa_samples or 16)
    cles = {k: film_garde.cle(scene, k, regard(scene), tailles, at) for k in K}
    vues = [k for k in K if k[SHEET].visible_get(view_layer=at[0].view_layer)]
    if all(film_garde.prete(cles[k], voulu(k)) and tuple(filmed.picture(k[SHEET]).size) == tailles[k] for k in vues):
        for k in vues:                                  # déjà filmées telles quelles, pour une autre image ou avant qu'on touche au reste : rien à refaire
            img = filmed.picture(k[SHEET])
            _garde(k[SHEET], img, toiles.setdefault("mips", {}))
            _recopie(film_garde.RESERVE.prend(cles[k]), img, toiles["mips"])
            k[SHEET].update_tag()
        at[0].view_layer.update()
        return
    if not film_vue.ready(scene, K, tailles):
        film_vue.prepare(scene, K, tailles)
    S, fin = film_vue.shots(), n >= (scene.eevee.taa_samples or 16)
    vif, pile = film_vue._look["tex"], film_pile._toiles["off"]
    film_vue._look["tex"], film_pile._toiles["off"] = toiles.setdefault("prises", {}), toiles.setdefault("pile", {})
    etat = gpu.state.blend_get()
    try:
        for k in K:                                     # les plus profondes d'abord
            t, p = S[k], k[SHEET]
            if t.camera is None or not p.visible_get(view_layer=at[0].view_layer) and not _dans_une_autre(p, S):
                continue
            img = filmed.picture(p)
            _garde(p, img, toiles.setdefault("mips", {}))
            film_garde.pose(cles[k], film_vue.expose(t, img, at[3], at[2], (t.eevee.taa_samples or 16) if fin else n), voulu(k))
            p.update_tag()
    finally:
        film_vue._look["tex"], film_pile._toiles["off"] = vif, pile
        gpu.state.blend_set(etat)
    at[0].view_layer.update()


def _dans_une_autre(p, S):
    return any(p.name in t.objects for t in S.values())


@contextlib.contextmanager
def a_part(toiles):
    """Le temps de prendre des images ailleurs : à la fin, chaque feuille retrouve celle de la vue"""
    _vues.clear()
    try:
        yield
    finally:
        for p, t in _vues.items():
            try:
                img = filmed.picture(p)
                if img is not None and tuple(img.size) == (t.width, t.height):
                    _recopie(t, img, toiles.setdefault("mips", {}))
                    p.update_tag()
                else:
                    film_vue.refresh()
            except ReferenceError:                      # la feuille n'existe plus
                pass
        _vues.clear()
