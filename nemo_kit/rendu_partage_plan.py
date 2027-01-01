"""Un rendu à plusieurs machines : qui calcule quelle image. Une image est libre, confiée à une seule machine, ou faite ; jamais deux de ces choses à la fois, donc jamais calculée par deux machines.
Chacun reçoit des images qui se suivent : deux cartes graphiques ne donnent pas toujours le même grain, et une image sur deux se verrait. Ne connaît ni Blender ni le réseau."""
import time

PREMIERES, VISE = 3, 15.0                               # images confiées à qui n'a encore rien rendu ; secondes de travail confiées ensuite à la fois


class Plan:
    def __init__(self, a, b):
        self.libres = [(a, b)] if b >= a else []        # suites d'images, dans l'ordre
        self.tient, self.par, self.total = {}, {}, max(0, b - a + 1)       # {machine: images confiées et pas encore reçues}, {image faite: machine}
        self.debut, self.temps = {}, {}                 # {machine: depuis quand elle travaille}, {machine: secondes par image}

    def fini(self):
        return len(self.par) == self.total

    def reste(self):
        return sum(b - a + 1 for a, b in self.libres)

    def attend(self, m):
        """Combien d'images on attend encore de cette machine"""
        return len(self.tient.get(m, ()))

    def faim(self, m):
        """Est-il temps de lui en confier d'autres ? Un peu avant qu'elle ait fini, pour qu'elle ne s'arrête pas"""
        return bool(self.libres) and self.attend(m) <= self._combien(m) // 2

    def _combien(self, m):
        return max(1, round(VISE / max(self.temps[m], 1e-3))) if m in self.temps else PREMIERES

    def confie(self, m, machines=1, t=None):
        """Des images qui se suivent pour cette machine → (première, dernière), ou None. machines : combien travaillent ; vers la fin, chacune en prend moins, pour finir ensemble, mais jamais une image sur deux"""
        if not self.libres:
            return None
        n = min(self._combien(m), max(PREMIERES, self.reste() // (2 * max(1, machines))))
        a, b = self.libres[0]
        fin = min(b, a + n - 1)
        self.libres[:1] = [(fin + 1, b)] if fin < b else []
        if not self.attend(m):
            self.debut[m] = time.monotonic() if t is None else t
        self.tient.setdefault(m, set()).update(range(a, fin + 1))
        return a, fin

    def attendue(self, m, f):
        """Cette image a-t-elle été confiée à cette machine, et pas encore reçue ? En retard, en double ou jamais demandée : elle ne compte pas"""
        return f in self.tient.get(m, ())

    def recue(self, m, f, t=None):
        """L'image est arrivée, et elle est bonne → vrai si elle compte"""
        if not self.attendue(m, f):
            return False
        t = time.monotonic() if t is None else t
        self.tient[m].discard(f)
        self.par[f] = m
        if m in self.debut:                             # sinon elle est partie entre-temps : rien à mesurer
            d = max(0.0, t - self.debut[m])
            self.temps[m] = d if m not in self.temps else self.temps[m] * .7 + d * .3
        self.debut[m] = t
        return True

    def lache(self, m, sauf=()):
        """Cette machine n'est plus là : ce qu'on attendait d'elle redevient libre, ce qu'elle a déjà donné reste → combien d'images sont à refaire. sauf : ses images arrivées, encore à vérifier"""
        T = self.tient.pop(m, set())
        F = sorted(T.difference(sauf))
        if T.intersection(sauf):
            self.tient[m] = T.intersection(sauf)
        self.debut.pop(m, None)
        self.temps.pop(m, None)
        for f in F:
            self.libres.append((f, f))
        self.libres = _suites(self.libres)
        return len(F)

    def compte(self):
        """{machine: images faites}"""
        out = {}
        for m in self.par.values():
            out[m] = out.get(m, 0) + 1
        return out


def _suites(L):
    """Des suites voisines n'en font qu'une"""
    out = []
    for a, b in sorted(L):
        if out and out[-1][1] + 1 == a:
            out[-1] = out[-1][0], b
        else:
            out.append((a, b))
    return out


def trous(a, b, faites):
    """Ce qu'il manque entre a et b → suites d'images"""
    return _suites([(f, f) for f in range(a, b + 1) if f not in faites])
