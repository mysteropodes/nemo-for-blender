"""La surface d'un morceau, en triangles : gardée seulement quand sa matière y lit ce qu'une règle droite ne dit pas (une image tordue, une valeur qui change d'un point à l'autre)."""
import numpy as np

CHAMPS = {"FLOAT": ("value", 1), "INT": ("value", 1), "BOOLEAN": ("value", 1), "FLOAT_VECTOR": ("vector", 3), "FLOAT2": ("vector", 2), "FLOAT_COLOR": ("color", 4), "BYTE_COLOR": ("color", 4)}


def valeurs(a):
    """Tout ce que contient un attribut (combien, 1 à 4) ; None s'il est d'une autre sorte"""
    champ, large = CHAMPS.get(a.data_type, ("", 0))
    if not large:
        return None
    v = np.empty(len(a.data) * large, {"BOOLEAN": bool, "INT": np.int32}.get(a.data_type, np.float32))
    a.data.foreach_get(champ, v)
    return v.reshape(-1, large).astype(np.float32)


def uv_de(m):
    """La carte d'image d'une surface : l'active, ou la première quand un effet a refait la surface"""
    return m.uv_layers.active or next(iter(m.uv_layers), None)


class Surface:
    """ou, uv : trois points par triangle (n, 2) ; porte : {attribut: (n, 1 à 4)}"""

    def __init__(self, ou, uv, porte):
        self.ou, self.uv, self.porte = ou, uv, porte

    @classmethod
    def prend(cls, m, xy, garde, noms):
        """Les faces voulues d'une surface de Blender. xy : ses points à plat, dans le calque ; noms : les attributs à garder"""
        m.calc_loop_triangles()
        n = len(m.loop_triangles)
        coins, face, points = np.empty(n * 3, np.int32), np.empty(n, np.int32), np.empty(len(m.loops), np.int32)
        m.loop_triangles.foreach_get("loops", coins)
        m.loop_triangles.foreach_get("polygon_index", face)
        m.loops.foreach_get("vertex_index", points)
        ici = garde[face]
        face, coins = np.repeat(face[ici], 3), coins.reshape(-1, 3)[ici].ravel()
        points, porte = points[coins], {}
        for nom in noms:
            a = m.attributes.get(nom)
            v = valeurs(a) if a is not None else None
            porte[nom] = np.zeros((len(coins), 1), np.float32) if v is None else v[{"POINT": points, "CORNER": coins}.get(a.domain, face)]
        c = uv_de(m)
        uv = np.zeros((len(coins), 2), np.float32)
        if c is not None:
            t = np.empty(len(m.loops) * 2, np.float32)
            c.uv.foreach_get("vector", t)
            uv = t.reshape(-1, 2)[coins]
        return cls(xy[points], uv, porte)

    @classmethod
    def ensemble(cls, L):
        """Plusieurs surfaces qui portent les mêmes attributs, bout à bout ; None s'il en manque une"""
        if any(s is None for s in L):
            return None
        return cls(np.concatenate([s.ou for s in L]), np.concatenate([s.uv for s in L]), {n: np.concatenate([s.porte[n] for s in L]) for n in L[0].porte}) if len(L) > 1 else L[0]

    def triangles(self, places):
        """→ (où, uv, ce que portent les points). places : [(attribut, 1 ou 3 nombres)], à la suite, lus comme le fait Blender"""
        out = [np.zeros((len(self.ou), 0), np.float32)]
        for nom, large in places:
            v = self.porte.get(nom)
            if v is None:
                v = np.zeros((len(self.ou), 1), np.float32)
            v = np.repeat(v, 3, 1) if v.shape[1] == 1 else np.pad(v, ((0, 0), (0, 1))) if v.shape[1] == 2 else v[:, :3]
            out.append(v.mean(1, keepdims=True) if large == 1 else v)
        return self.ou, self.uv, np.concatenate(out, 1)
