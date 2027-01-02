"""Le flou d'une image, calculé d'un coup. Le kit la lit en 32 endroits tirés en cloche autour de chaque point ; ici, un calcul exact qui leur ressemble. La carte lit les endroits lointains dans des versions réduites de l'image : le milieu du flou est donc plus net qu'une cloche, et ses bords vont plus loin. Deux cloches l'imitent ensemble (mesuré de 6 à 90 pixels)."""
import numpy as np
from . import refus_2d as refus
from .noeuds_fils import fils

ETENDUE = 3                                             # où s'arrête une cloche, en écarts
FORT = 50                                               # au-delà, l'écart avec le kit commencerait à se voir : Blender s'en charge
FINE, LARGE, PART, BORD = .88, 1.62, .2, 1.12                    # la cloche étroite et la large, en écarts, et la part de la large ; les mêmes nombres sont dans moteur_2d/src/photos.rs et photos.wgsl


def image(o):
    """Le calque montre-t-il une image ?"""
    m = getattr(o, "active_material", None)
    return bool(m and m.node_tree and any(n.type == "TEX_IMAGE" and not n.name.startswith("AK_") for n in m.node_tree.nodes))


def _entier(o, F):
    """Refuse un flou dosé : ce calcul adoucit toute l'image, et autant partout"""
    if any(refus.kit("fx_dosage_lu").on(o, i) for i, _k, _on, _chez in F):
        refus.non("image dont le flou est dosé", o)


def flous(o):
    """Les numéros des flous que le kit calcule en lisant l'image ; refusé s'il en est d'une autre sorte"""
    F = [f for f in refus.kit("fx_pile").full(o) if f[2]]
    sortes = refus.kit("fx_flou_image").KINDS
    if not any(k in sortes for _i, k, _on, _chez in F):
        return []
    n = refus.kit("fx_flou_image").wanted(F, o)
    L = [f for f in F if f[1] in sortes]
    if not n or any(k != "blur" or not refus.kit("fx_flou").fine(o, i, chez) for i, k, _on, chez in L):
        refus.non("image floue autrement que par un flou simple", o)
    _entier(o, F[:n])
    return [f[0] for f in L]


def sans_trous(o):
    """Refuse d'adoucir une image qui a sa propre transparence : le kit y mêle la couleur cachée sous les parties vides, ce que ce calcul ne sait pas faire"""
    for n in o.active_material.node_tree.nodes:
        i = n.image if n.type == "TEX_IMAGE" else None
        if i is None or i.alpha_mode == "NONE" or i.depth in {8, 16, 24, 48, 96}:
            continue
        if i.source in {"FILE", "GENERATED"} and len(i.pixels):
            p = np.empty(len(i.pixels), np.float32)
            i.pixels.foreach_get(p)
            if p[3::4].min() > .999:
                continue
        refus.non("image floue qui a sa propre transparence", o)


def suite(o):
    """[(numéro, sorte)] des flous fins que le kit calcule en lisant l'image, dans l'ordre ; vide s'il s'y prend autrement"""
    F = [f for f in refus.kit("fx_pile").full(o) if f[2]]
    sortes = refus.kit("fx_flou_image").KINDS
    n = refus.kit("fx_flou_image").wanted(F, o)
    _entier(o, F[:n])
    return [(i, k) for i, k, _on, chez in F[:n] if k in sortes and refus.kit("fx_flou").fine(o, i, chez)]


def ecart(o, L):
    """L'écart de la cloche, en pixels de l'image : plusieurs flous se suivent comme un seul"""
    e = sum(float(o[refus.kit("fx_pile").prop(i, "rayon")]) ** 2 for i in L) ** .5 / 2
    if e > FORT:
        refus.non("image floue à plus de 100 pixels", o)
    return e


def reglages(o, arbre, sauf):
    """Ce dont dépend l'image nette : les réglages que lit la matière, sans la force du flou ; None si la matière elle-même bouge"""
    if refus.courbes(arbre):
        return None
    noms = {n.attribute_name for n in arbre.nodes if n.type == "ATTRIBUTE" and n.attribute_type == "OBJECT"} - set(sauf)
    lu = {n: o.get(n, o.data.get(n) if o.data else None) for n in sorted(noms)}
    return tuple((n, tuple(v) if hasattr(v, "__len__") else v) for n, v in lu.items())


def _avant(prise, sorte, operation):
    """Le nœud qui calcule cette prise, s'il est de cette sorte, en passant les mélanges qui n'en gardent que le second"""
    while prise.is_linked:
        n = fils(prise)[0].from_node
        if n.type == "MIX" and not n.inputs[0].is_linked and n.inputs[0].default_value == 1 and (n.data_type == "FLOAT" or n.blend_type == "MIX" and not n.clamp_result):
            prise = n.inputs[3 if n.data_type == "FLOAT" else 7]
            continue
        return n if n.type == sorte and n.operation == operation else None
    return None


def boucle(couleur, varies):
    """Le nœud qui adoucit l'image, si rien ne touche plus à ses couleurs ensuite : le moteur peut alors s'en charger"""
    if len(varies) != 1:
        return None
    c, a = _avant(couleur, "VECT_MATH", "DIVIDE"), _avant(varies[0], "MATH", "DIVIDE")
    if c is None or a is None or not c.inputs[0].is_linked or not a.inputs[0].is_linked:
        return None
    x, y = fils(c.inputs[0])[0].from_node, fils(a.inputs[0])[0].from_node
    return x if x == y and x.type == "REPEAT_OUTPUT" else None


def lue(n):
    """Le nœud d'image que lit cette boucle"""
    return next((x for x in n.id_data.nodes if x.type == "TEX_IMAGE" and x.inputs[0].is_linked and x.name.startswith("AK_")), None)


def tendu(n):
    """Les bords de l'image se prolongent-ils sous le flou ?"""
    t = lue(n)
    return t is not None and t.extension != "CLIP"


def cloche(p, ecart, tendu):
    """p (h, w, 4), adouci dans les deux sens. ecart : en pixels ; tendu : les bords de l'image se prolongent, sinon elle est vide au-dehors"""
    if ecart < .05:
        return p
    teinte = min(1, .79 + .0126 * max(0, ecart - 20))
    large = LARGE * ecart
    pas = max(1, int(ecart / 4))                        # un grand flou se calcule sur une image réduite : rien n'y reste assez fin pour se perdre
    h, w = p.shape[:2]
    marge = int(np.ceil(max(large, BORD * ecart) * ETENDUE / pas) + 1) * pas
    p = np.pad(p, ((marge, marge + -h % pas), (marge, marge + -w % pas), (0, 0)), "edge" if tendu else "constant")
    plein = [(np.abs(np.arange(m) - marge - (n - 1) / 2) < n / 2 if not tendu else np.ones(m, bool)).astype(np.float32)[::pas] for n, m in ((h, p.shape[0]), (w, p.shape[1]))]
    if pas > 1:
        p = p.reshape(p.shape[0] // pas, pas, p.shape[1] // pas, pas, 4).mean((1, 3))
    deja = (pas ** 2 - 1) / 12 + pas ** 2 / 6 if pas > 1 else 0         # réduire puis agrandir adoucit déjà un peu
    fine, large, coin = (max(1e-3, e ** 2 - deja) ** .5 / pas for e in (FINE * ecart, large, BORD * ecart))
    r = int(np.ceil(max(large, coin) * ETENDUE))
    x = np.arange(-r, r + 1)
    k = (1 - PART) * np.exp(-.5 * (x / fine) ** 2) / fine + PART * np.exp(-.5 * (x / large) ** 2) / large
    k, kb = ((v / v.sum()).astype(np.float32) for v in (k, np.exp(-.5 * (x / coin) ** 2)))
    for axe in (0, 1):
        p = np.moveaxis(p, axe, 0)
        q, dedans, bord = np.zeros_like(p), np.zeros(len(p), np.float32), np.zeros(len(p), np.float32)
        for d, v, vb in zip(range(-r, r + 1), k, kb):
            a, b = max(0, d), max(0, -d)
            q[a:len(p) - b] += v * p[b:len(p) - a]
            dedans[a:len(p) - b] += v * plein[axe][b:len(p) - a]
            bord[a:len(p) - b] += vb * plein[axe][b:len(p) - a]
        # un bord où l'image s'arrête ne s'adoucit pas comme le dedans, et sa couleur baisse un peu : la carte y lit déjà du noir
        q *= (bord / np.maximum(dedans, 1e-6))[:, None, None]
        q[..., :3] *= (teinte + (1 - teinte) * bord)[:, None, None]
        p = np.moveaxis(q, 0, axe)
    if pas == 1:
        return p[marge:marge + h, marge:marge + w]
    for axe, n in ((0, h), (1, w)):
        x = (np.arange(n) + marge + .5) / pas - .5
        a = np.floor(x).astype(int)
        f = (x - a).astype(np.float32).reshape((-1, 1, 1) if axe == 0 else (1, -1, 1))
        p = np.take(p, a, axe) * (1 - f) + np.take(p, a + 1, axe) * f
    return p
