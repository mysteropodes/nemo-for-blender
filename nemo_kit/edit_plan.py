"""Le bac à sable du mode Edit : où est chaque montage, chaque carte, chaque zone, et dans quel ordre les flèches enchaînent les montages.
Que du calcul. Les places sont en points du plan, y vers le bas ; les temps en secondes."""
import math

PPS, PISTE_V, PISTE_A, REGLE, ROUGE, BORD = 24, 46, 28, 16, 8, 8      # à l'échelle 1 : une seconde, une piste d'image, une piste de son, la règle, l'écart entre images et sons, la marge
CARTE, HAUT_IMAGE, HAUT_SON = 150, 84.4, 44
SUITE = [""]                                            # à plusieurs, la fin des numéros créés ici
GENRES = {"z": "zones", "e": "edits", "l": "liens", "k": "cartes", "n": "notes"}      # la première lettre d'un numéro dit de quelle liste il est
TRANS = {"coupe": "Coupe franche", "fondu": "Fondu enchaîné", "volet": "Balayage", "iris": "Iris", "lames": "Lamelles", "eventail": "Éventail", "paves": "Pavés", "pousse": "Poussée"}


def vide():
    return {"zones": [], "edits": [], "liens": [], "cartes": [], "notes": [], "n": 0}


def neuf(d, genre):
    d["n"] += 1
    return f"{genre}{d['n']}{SUITE[0]}"


def trouve(d, i):
    return next((o for o in d[GENRES[i[0]]] if o["id"] == i), None) if i and i[0] in GENRES else None


def nom_libre(base, pris):
    n = 1
    while f"{base} {n}" in pris:
        n += 1
    return f"{base} {n}"


class Plan:
    """Le plan et ce qu'il faut savoir de ses montages. tailles : {montage: (durée en secondes, pistes d'image, pistes de son)} ; genres : {carte: « SOUND », « IMAGE »…} ; durees : {carte: secondes}"""

    def __init__(self, d, tailles, genres, durees):
        self.d, self.tailles, self.genres, self.durees = d, tailles, genres, durees

    # ------------------------------------------------------------ mesurer
    def rect(self, o):
        g = o["id"][0]
        if g == "e":
            t, v, a = self.tailles.get(o["id"], (0, 2, 2))
            return o["x"], o["y"], max(200, t * PPS + 34), REGLE + ROUGE + v * (PISTE_V + 3) + a * (PISTE_A + 3) + 4
        if g == "k":
            return o["x"], o["y"], CARTE, HAUT_SON if self.genres.get(o["id"]) == "SOUND" else HAUT_IMAGE
        return o["x"], o["y"], o["w"], o["h"]

    def objets(self):
        return [*self.d["zones"], *self.d["edits"], *self.d["cartes"], *self.d["notes"]]

    def dans(self, z, o):
        x, y, w, h = self.rect(o)
        return z["x"] < x + w / 2 < z["x"] + z["w"] and z["y"] < y + h / 2 < z["y"] + z["h"]

    def zone_de(self, o, compo=False):
        """La plus petite zone autour de cet élément ; compo : la plus grande de celles qui font une compo"""
        L = [z for z in self.d["zones"] if z is not o and (z["compo"] or not compo) and self.dans(z, o)]
        return (max if compo else min)(L, key=lambda z: z["w"] * z["h"], default=None)

    def contenu(self, z):
        return [o for o in self.objets() if o is not z and (o["id"][0] != "z" or o["w"] * o["h"] < z["w"] * z["h"]) and self.dans(z, o)]

    def tout(self, L=None):
        """Le rectangle qui contient tout, ou ces éléments"""
        R = [self.rect(o) for o in (self.objets() if L is None else L)]
        if not R:
            return None
        x, y = min(r[0] for r in R), min(r[1] for r in R)
        return x, y, max(r[0] + r[2] for r in R) - x, max(r[1] + r[3] for r in R) - y

    # ------------------------------------------------------------ enchaîner
    def film(self, z):
        """Le film d'une zone : on part du premier montage et on suit les flèches, chacune une seule fois → ([(montage, début, durée, flèche, recouvrement)], fin, flèches prises, cartes de son)"""
        E = sorted((e for e in self.d["edits"] if self.dans(z, e) and self.tailles.get(e["id"], (0,))[0] > 0), key=lambda e: e["x"])
        ids, S, pris = {e["id"]: e for e in E}, [], []
        L = [q for q in self.d["liens"] if q["a"] in ids and q["b"] in ids]
        part, vient = {q["a"] for q in L}, {q["b"] for q in L}
        ici = next((e for e in E if e["id"] in part - vient), None) or next((e for e in E if e["id"] in part), None) or (E[0] if E else None)
        q = None
        while ici and len(S) < 60:
            t = self.tailles[ici["id"]][0]
            x = min(q["d"], t / 2, S[-1][2] / 2) if q and q["k"] != "coupe" else 0
            S.append((ici, S[-1][1] + S[-1][2] - x if S else 0, t, q, x))
            q = next((q for q in L if q["a"] == ici["id"] and q["id"] not in pris), None)
            if q is None:
                break
            pris.append(q["id"])
            ici = ids[q["b"]]
        sons = [k for k in self.d["cartes"] if self.genres.get(k["id"]) == "SOUND" and not k.get("muet") and self.zone_de(k) is z]
        return S, S[-1][1] + S[-1][2] if S else 0, pris, sons

    def numeros(self, e):
        """Les places de ce montage dans le film de sa zone, ou None s'il n'est dans aucune"""
        z = self.zone_de(e, True)
        return None if z is None else [i + 1 for i, s in enumerate(self.film(z)[0]) if s[0] is e]

    def zone_du_lien(self, q):
        """La zone dont le film passe par cette flèche"""
        return next((z for z in self.d["zones"] if z["compo"] and q["id"] in self.film(z)[2]), None) or self.zone_de(trouve(self.d, q["a"]), True)

    # ------------------------------------------------------------ tenir le plan en ordre
    def pousser(self):
        """Un montage qui grandit pousse ses voisins de droite, et sa zone s'agrandit avec lui"""
        E = sorted(self.d["edits"], key=lambda e: e["x"])
        dz = [(z, [e for e in E if z["x"] - 1 < e["x"] < z["x"] + z["w"] and z["y"] < e["y"] + 60 < z["y"] + z["h"]]) for z in self.d["zones"]]
        for i, a in enumerate(E):
            x, y, w, h = self.rect(a)
            for b in E[i + 1:]:
                X, Y, _w, H = self.rect(b)
                if X < x + w + 30 and Y - 34 < y + h and Y + H > y - 34:
                    b["x"] = x + w + 100
        for z, L in dz:
            z["h"] = max([z["h"], *(round(sum(self.rect(e)[1::2]) - z["y"]) + 20 for e in L)])
            x = max([z["x"] + z["w"], *(sum(self.rect(e)[::2]) + 40 for e in L)])
            d = x - z["x"] - z["w"]
            if d < 1:
                continue
            avec = {}
            for q in self.d["zones"]:
                if q is not z and z["x"] + z["w"] - 1 <= q["x"] < x + 40 and q["y"] < z["y"] + z["h"] and q["y"] + q["h"] > z["y"]:
                    avec.update({o["id"]: o for o in [q, *self.contenu(q)]})
            z["w"] = x - z["x"]
            for o in avec.values():
                o["x"] += d

    def englober(self, L, noms):
        """Une zone autour de ces éléments. Elle fait une compo dès qu'elle contient un montage"""
        x, y, w, h = self.tout(L)
        z = {"id": neuf(self.d, "z"), "n": "", "x": x - 40, "y": y - 50, "w": w + 80, "h": h + 80, "compo": int(any(o["id"][0] == "e" for o in L))}
        z["n"] = nom_libre("Compo" if z["compo"] else "Rangement", noms | {q["n"] for q in self.d["zones"]})
        self.d["zones"].append(z)
        return z

    def ranger(self, L, noms, z=None):
        """Met ces cartes en grille, par genre puis par nom, dans la zone s'il y en a une"""
        ordre = ("COMP", "SCENE", "MOVIE", "SEQUENCE", "IMAGE", "SOUND")
        L = sorted(L, key=lambda k: (ordre.index(self.genres.get(k["id"], "IMAGE")), noms.get(k["id"], "").casefold()))
        x0, y0 = (z["x"] + 30, z["y"] + 45) if z else (min(k["x"] for k in L), min(k["y"] for k in L))
        n = max(1, int((z["w"] - 40) // (CARTE + 25))) if z else math.ceil(math.sqrt(len(L) * 1.6))
        y, haut = y0, 0
        for i, k in enumerate(L):
            if i and i % n == 0:
                y, haut = y + haut + 45, 0
            k["x"], k["y"] = x0 + i % n * (CARTE + 25), y
            haut = max(haut, self.rect(k)[3])
        if z:
            z["h"] = max(z["h"], y + haut + 30 - z["y"])

    def retire(self, i):
        """Enlève un élément du plan ; un montage emmène ses flèches"""
        L = self.d[GENRES[i[0]]]
        L[:] = [o for o in L if o["id"] != i]
        if i[0] == "e":
            self.d["liens"][:] = [q for q in self.d["liens"] if i not in (q["a"], q["b"])]

    def relier(self, a, b, k="fondu", d=1.0):
        if a == b or any((q["a"], q["b"]) == (a, b) for q in self.d["liens"]):
            return None
        q = {"id": neuf(self.d, "l"), "a": a, "b": b, "k": k, "d": d}
        self.d["liens"].append(q)
        return q

    def guides(self, o, x, y, pris, marge):
        """Aligne un élément qu'on déplace sur ses voisins → (x, y, [(« x » ou « y », où)])"""
        _x, _y, w, h = self.rect(o)
        V, out, P = [self.rect(q) for q in self.d["edits"] + self.d["cartes"] + self.d["notes"] if q["id"] not in pris], [], [x, y]
        for i, t in ((0, w), (1, h)):
            best = marge
            trait = None
            for r in V:
                for u, v in ((r[i], P[i]), (r[i] + r[i + 2], P[i] + t)):
                    if abs(u - v) < abs(best):
                        best, trait = u - v, u
            if trait is not None:
                P[i] += best
                out.append(("xy"[i], trait))
        return *P, out
