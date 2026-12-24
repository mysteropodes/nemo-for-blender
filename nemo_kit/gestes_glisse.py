"""Faire défiler le contenu sous un calque coupé, comme dans After : le début et la fin de la barre restent, la vidéo ou le son glisse dessous.
On tire la partie pâle qui dépasse de la barre, ou la barre elle-même avec l'outil Point d'ancrage (Y). Les clés choisies suivent, les autres restent."""
from . import outil_actif, remap
from .gestes_cles import put
from .units import T


def lane(o, sc):
    """(première image, dernière) de toute la vidéo, au temps du calque. None si elle n'a pas de début à elle : image fixe, temps remappé"""
    s = remap.film(o)
    if s is None or "ak_remap" in s or not {"ak_start", "ak_n", "ak_fps"} <= set(s.keys()):
        return None
    a = round(s["ak_start"])
    return a, a + remap.length(s, sc) - 1


def hidden(o, sc):
    """Les morceaux de la vidéo coupés avant et après la barre : [(début, fin)]"""
    L = lane(o, sc)
    if not L:
        return []
    a, b = T().span_of(o, sc)
    return [(x, y) for x, y in ((L[0], min(L[1], a - 1)), (max(L[0], b + 1), L[1])) if x <= y]


def grabbed(context, o, mx, inside):
    """La souris prend-elle le contenu de ce calque ? inside : elle est sur sa barre"""
    if inside:
        return remap.film(o) is not None and outil_actif.current(context) == "ANCHOR"
    t, r = T(), context.region
    return any(t.x_of(r, a, t.late(o)) <= mx <= t.x_of(r, b + 1, t.late(o)) for a, b in hidden(o, context.scene))


def draw(p, o, sc, px, y0, y1, color):
    """Sous la barre, ce qui est coupé, en pâle"""
    for a, b in hidden(o, sc):
        p.rect(px(a), y0, px(b + 1), y1, color + (.2,), T().px(4))


def limit(L, span, d):
    """La vidéo couvrait toute la barre : elle continue de la couvrir"""
    if L and L[0] <= span[0] and L[1] >= span[1]:
        return max(span[1] - L[1], min(span[0] - L[0], d))
    return d


class Glisse:
    def note(self, sc):
        """Au début du geste : où va la vidéo de chaque calque, et quelles clés sont choisies"""
        self.lanes = [lane(o, sc) for o in self.layers]
        self.follow = [[k.select_control_point for _f, k in q] for q in self.lkeys]

    def slip(self, d):
        """Avance ou recule le contenu de chaque calque choisi, d'autant"""
        for L, span in zip(self.lanes, self.span):
            d = limit(L, span, d)
        for i, film in enumerate(self.films):
            if film:
                remap.place(film[0], film[1] + d)
            for (_f, k), old, on in zip(self.lkeys[i], self.lorig[i], self.follow[i]):
                if on:
                    put(k, old, old[0] + d)
        return f"Contenu : {d:+d} image{'s' * (abs(d) > 1)}   (l'entrée et la sortie ne bougent pas)"
