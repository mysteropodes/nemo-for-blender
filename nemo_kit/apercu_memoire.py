"""L'aperçu en mémoire : quelles images garder, dans quel ordre les calculer, lesquelles laisser partir. Des nombres et des clés, rien de Blender"""

NEUVE = 1 << 30                                         # rang d'une image qui ne sert plus à la compo telle qu'elle est


def ordre(tete, a, b):
    """Les images de la zone, dans l'ordre où elles serviront : de la tête à la fin, puis du début à la tête"""
    if not a <= tete <= b:
        return list(range(a, b + 1))
    return [*range(tete, b + 1), *range(a, tete)]


def suites(images):
    """[12, 13, 14, 20] → [(12, 14), (20, 20)] : les morceaux de la barre"""
    out = []
    for f in sorted(images):
        if out and out[-1][1] == f - 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    return [tuple(p) for p in out]


class Reserve:
    """Images gardées, chacune une seule fois, sous une clé qui dit tout ce qu'on y voit"""

    def __init__(self, limite):
        self.limite, self.total, self.images, self.tour, self.partis = limite, 0, {}, 0, []

    def __len__(self):
        return len(self.images)

    def __contains__(self, cle):
        return cle in self.images

    def prend(self, cle):
        """L'image gardée sous cette clé, ou None"""
        x = self.images.get(cle)
        if x is None:
            return None
        self.tour += 1
        x[3] = self.tour
        return x[0]

    def finesse(self, cle):
        x = self.images.get(cle)
        return x[2] if x else 0

    def pose(self, cle, image, octets, finesse):
        self.ote(cle)
        self.tour += 1
        self.images[cle], self.total = [image, octets, finesse, self.tour], self.total + octets

    def ote(self, cle):
        x = self.images.pop(cle, None)
        if x:
            self.total -= x[1]
            self.partis.append(x[0])                    # la carte graphique ne se libère qu'au bon moment : voir apercu_image.py

    def vide(self):
        for cle in list(self.images):
            self.ote(cle)

    def rangs(self, plan, suite):
        """{clé: rang de sa première utilité}. plan : {image: clé}, suite : les images dans l'ordre où elles serviront"""
        out = {}
        for f in suite:
            if f in plan:
                out.setdefault(plan[f], len(out))
        return out

    def tient(self, octets):
        """Combien d'images de cette taille la limite permet"""
        return max(1, self.limite // max(1, octets))

    def allege(self, rangs, en_plus=0):
        """Laisse partir de quoi passer sous la limite : d'abord ce qui ne sert plus, du plus ancien au plus récent, puis le plus loin de la tête"""
        if self.total + en_plus <= self.limite:
            return
        for cle in sorted(self.images, key=lambda c: (-rangs.get(c, NEUVE), self.images[c][3])):
            if self.total + en_plus <= self.limite:
                break
            self.ote(cle)
