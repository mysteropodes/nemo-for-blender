"""Ce qui se compose d'un bloc : les dossiers qui ont leur propre mode ou leur propre opacité, et les calques d'effets, qui agissent sur l'image de ce qui est dessous.
La pile du kit (fusion_ordre.program) devient une suite de repères entre les calques ; sans eux, elle reste une simple liste et rien ici ne sert."""
import numpy as np
import bpy
from . import couleurs_vue, refus_2d as refus
from .lit_calculs import carre
from .lit_etages import Etages
from .moteur_2d import CALQUE, FERME, OUVRE, PLEIN
from .noeuds_ecran_2d import RecetteEcran, vaut

DROITE = 1, 0, 0, 1, 0, 0


def repere(genre, mode=0, opacite=1.0):
    r = np.zeros(1, CALQUE)
    r["genre"], r["mode"], r["opacite"] = genre, mode, opacite
    return r


def plan(compo, objets):
    """→ ["(", ("dim", contrôles), (")", mode), ("fx", calque d'effets, tout en bas ?), ["suite", bas, haut, calques], …] du bas vers le haut, ou None s'il n'y a que des calques posés un par un"""
    s, F, C = compo.scene, refus.kit("fusion_ordre"), refus.kit("fx_calques")
    z, out, simple = {o: F.level(o) for o in objets}, [], True
    suite = None                                        # ce qui se suit au même endroit : ses calques peuvent passer l'un devant l'autre, et une scène 3D entre eux
    for op in F.program(s, objets) or [(-F.FAR, F.FAR, None)]:
        if op[0] == "fx" and op[1] in compo.hors:
            continue
        if op != "(" and len(op) == 3 and op[0] != "fx":
            if isinstance(op[2], tuple):
                refus.non("une compo posée est filmée par sa propre caméra")
            L = sorted((o for o in objets if op[0] <= z[o] < op[1] and o != compo.decor), key=z.get)
            if op[2] and any(F.special(o) != op[2] for o in L):     # le mode est celui de leur dossier
                L, simple = ["(", ["suite", *op[:2], L], (")", refus.mode(op[2]))], False
                out, suite = out + L, None
            elif suite:
                suite[2], suite[3] = op[1], suite[3] + L
            else:
                suite = ["suite", *op[:2], L]
                out.append(suite)
            continue
        simple, suite = False, None
        if op[0] == ")":
            op = ")", refus.mode(op[1])
        out.append(op)
    loin = F.cuts(s)
    haut = [o for o in C.adjusts(s) if o not in loin and o not in compo.hors and any(q[2] for q in refus.kit("fx_pile").stack(o))]
    if simple and not haut:
        return None
    out += [("fx", o, True) for o in haut]
    if not couleurs_vue.simple(s) and any(q[0] == "fx" for q in out if isinstance(q, tuple)):
        refus.non("un calque d'effets, avec d'autres réglages de couleur que ceux d'une compo")
    return out


class Pile:
    """Le plan d'une compo et ses calques d'effets, prêts à servir à chaque image"""

    def __init__(self, compo, plan):
        self.compo, self.plan = compo, plan
        self.effets = {}
        try:
            for op in plan:
                if isinstance(op, tuple) and op[0] == "fx":
                    self.effets[op[1]] = Effets(compo, op[1], op[2])
        except Exception:
            self.ferme()
            raise

    def ferme(self):
        for e in self.effets.values():
            e.ferme()

    def monte(self, lignes):
        """lignes(calque) → (les siennes, aucune s'il ne se voit pas ; sa hauteur ; son rang, du plus loin au plus près). → celles de l'image entière"""
        pile, ici = [], []
        for op in self.plan:
            if isinstance(op, list):
                L = [q for q in sorted(map(lignes, op[3]), key=lambda q: q[2]) if len(q[0])]
                q, z = [x for x, _z, _r in L], [z for x, z, _r in L for _x in x]
                q = np.concatenate(q) if q else np.zeros(0, CALQUE)
                if self.compo.tranches:
                    q = self.compo.tranches.mele(q, np.array(z), op[1], op[2])
                ici += [q] if len(q) else []
            elif op == "(":
                pile.append(ici)
                ici = []
            elif op[0] == "dim" and ici:
                v = 1.0
                for k in op[1]:
                    v *= min(1.0, max(0.0, float(k["ak_opacite"]) / 100))
                ici = [repere(OUVRE, 0, v), *ici, repere(FERME)] if v < 1 else ici
            elif op[0] == ")":
                dedans, ici = ici, pile.pop()
                ici += [repere(OUVRE, op[1]), *dedans, repere(FERME)] if dedans else []
            elif op[0] == "fx" and (ici or op[2]):
                ici = self.effets[op[1]].passe(ici, op[2])
        return np.concatenate(ici) if ici else np.zeros(0, CALQUE)


class Effets:
    """Les effets d'un calque d'effets, l'un après l'autre. Le kit pose ses nœuds dans un groupe à part, effacé à la fermeture : ils ne servent qu'à être lus"""

    def __init__(self, compo, o, racine):
        self.compo, self.o, self.part = compo, o, vaut(o)
        self.apart = not racine or compo.fond[3] < 1    # l'image a des trous : une couleur ne doit pas les remplir
        self.entier = "ak_ctl" in o                     # un dossier : son opacité vient après
        bacs = bpy.data.node_groups, bpy.data.images
        self.neufs, avant = [], [set(b) for b in bacs]
        self.sommets = carre((compo.largeur, compo.hauteur))
        self.sommets[:, 4:6] = self.sommets[:, 2:4]
        try:
            self.etapes = self._etapes()
        except Exception:
            self._note(bacs, avant)
            self.ferme()
            raise
        self._note(bacs, avant)

    def _note(self, bacs, avant):
        self.neufs = [(b, x) for b, a in zip(bacs, avant) for x in b if x not in a]

    def ferme(self):
        for b, x in self.neufs:
            b.remove(x)
        self.neufs = []

    def _etapes(self):
        """Ce qui déplace ou étale des pixels relit une image finie ; les couleurs qui suivent se calculent avec"""
        P, C = refus.kit("fx_pile"), refus.kit("fx_comp")
        F = [q for q in P.stack(self.o) if q[2]]
        paquets = []
        for i, sorte, _on in F:
            if sorte == "blur":
                paquets.append(("flou", i))
            elif sorte in {"glow", "mosaic"}:
                paquets.append(("étages", (i, sorte)))
            if sorte in {"blur", "glow", "mosaic"}:     # calculés à part : dosés, ils se mêlent ensuite à l'image d'avant eux
                paquets += [("dose", i)] if refus.kit("fx_dosage_lu").on(self.o, i) else []
            elif sorte in C.SPREAD or sorte in {"tramage", "ascii", "crt", "edges", "cartoon"} or not paquets or paquets[-1][0] != "couleurs":
                paquets.append(("couleurs" if sorte not in C.SPREAD else "lit", [(i, sorte)]))
            else:
                paquets[-1][1].append((i, sorte))
        if paquets[0][0] == "flou":                     # un flou part d'une image que la carte a calculée
            paquets.insert(0, ("couleurs", []))
        if len(paquets) > 1 and paquets[-1][0] in {"flou", "dose"} and not self.entier:
            paquets.append(("couleurs", []))
        out = []
        for n, (g, q) in enumerate(paquets):
            fin = n == len(paquets) - 1
            if g == "étages":
                q = Etages(self.compo, self.o, *q, self.part if fin and not self.entier else None)
            out.append((g, q if g in {"flou", "étages"} else self._dose(q) if g == "dose" else self._recette(g, q, fin, len(paquets) == 1)))
        return out

    def _net(self):
        """→ (de quoi poser des nœuds dans un groupe à part, l'image qu'ils lisent)"""
        g = bpy.data.node_groups.new("NK essai", "CompositorNodeTree")
        g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        net = refus.kit("net").Net(g)
        net.apart = self.apart
        return net, net("CompositorNodeImage").outputs[0]

    def _dose(self, i):
        """Un effet calculé à part, mêlé à l'image d'avant lui"""
        net, prise = self._net()
        k = refus.kit("fx_dosage").ecran(net, self.o, i, self.compo.scene, prise, lambda nom: refus.kit("fx_comp").value(net, self.o, nom))
        return RecetteEcran(self.o, net("NodeGroupOutput", {0: prise}).inputs[0], dose=net("ShaderNodeMath", {0: k}).inputs[0])

    def _recette(self, genre, F, dernier, seul):
        C, s = refus.kit("fx_comp"), self.compo.scene
        (net, prise), taille = self._net(), self.compo.largeur / s.render.resolution_x
        for i, sorte in F:
            prise = refus.kit("fx_dosage").image(net, self.o, i, s, prise, C.step(net, self.o, i, sorte, prise, s, None if taille == 1 else taille), lambda nom: C.value(net, self.o, nom))
        fin = net("NodeGroupOutput", {0: prise}).inputs[0]
        r = RecetteEcran(self.o, fin, droite=self.apart and genre == "couleurs", part=None if self.entier or not dernier else self.part, avant=0 if seul else 1)
        return r

    def passe(self, dessous, racine):
        """dessous : ce qui est déjà dessiné → la seule ligne qui le remplace, une image qui couvre tout"""
        c, o = self.compo, self.o
        if not self.entier and self.part() <= 0:
            return dessous
        if racine and c.fond[3] >= 1:
            fond = repere(PLEIN)
            fond["forme"], fond["couleur"], fond["matrice"] = c.ecran(), c.fond[:3], DROITE
            dessous = [fond, *dessous]
        R, taille = np.concatenate(dessous), (c.largeur, c.hauteur)
        plat = c._numero(("dessous", o.session_uid))
        out, cle, ici, calcule, avant = [("a_part", plat, taille, R)], [R.tobytes()], plat, 0, (plat, 0)
        for n, (genre, q) in enumerate(self.etapes):
            vers = c._numero(("effets", o.session_uid, n))
            if genre == "étages":
                vers, ordres = q.ordres(lambda j, n=n: c._numero(("effets", o.session_uid, n, j)), ici, calcule, plat)
                out += ordres
                cle += [x for d in ordres for x in (d[2], d[5].tobytes())]
            elif genre == "flou":
                ecart = c.largeur / c.scene.render.resolution_x * max(0.0, float(o[refus.kit("fx_pile").prop(q, "rayon")])) * CLOCHE_ECRAN
                out.append(("floute", vers, ici, ecart, True))
                cle.append(ecart)
            else:
                V = q.valeurs()
                cle.append(V.tobytes())
                out.append(("calcul", vers, taille, DROITE, q.code, V, [(ici, calcule), avant if genre == "dose" else (plat, 0)], self.sommets, 1, False, False, False))
            avant, ici, calcule = (ici, calcule), vers, 1
        c.attends(ici, None if c._attente else tuple(cle), out)
        r = repere(PLEIN)
        r["forme"], r["peinture"], r["couleur"], r["matrice"] = c.ecran(), ici, 1, DROITE
        return [r]


CLOCHE_ECRAN = 1 / 3                                    # le compositeur va jusqu'à trois écarts types
