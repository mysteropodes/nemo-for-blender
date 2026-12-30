"""Doser un effet qui fait lire l'image d'un calque ailleurs (mosaïque, flou, ondulation…). On ne mélange pas deux places mais deux images :
chaque effet dosé garde une lecture d'avant lui, et les effets suivants passent sur toutes. Sans dosage, rien ici ne pose de nœud."""
from types import SimpleNamespace
from . import fx_dosage, fx_edge, fx_plus
from .fx_noeuds import instead, lookup
from .fx_plus import N
from .media_noeuds import lue, sorties

AILLEURS = {"mosaic", "dblur", "rblur", "disp", "blur", "choke"} | fx_plus.UV


class Lectures:
    # node : le nœud de l'image du calque. L : ses lectures, chacune avec son poids et ce que les effets y ont creusé ; la première est le nœud lui-même

    def __init__(self, net, o, node):
        self.net, self.o, self.node = net, o, node
        self.L = [SimpleNamespace(node=node, poids=None, trous=[])]

    def passe(self, fait, k=None):
        """fait(nœud) → ce que l'effet y laisse voir, ou rien. k : la part de l'effet s'il est dosé. → le trou à compter comme avant, s'il n'y a qu'une lecture"""
        net = self.net
        if k is None and len(self.L) == 1:
            return fait(self.node)
        avant = []
        if k is not None:
            for q in self.L:
                n = fx_edge.noeud(net, self.o, q.node, lookup(net, q.node))
                avant.append(SimpleNamespace(node=n, poids=self._fois(q.poids, 1 - k), trous=list(q.trous)))
        for q in self.L:
            h = fait(q.node)
            q.trous += [h] if h is not None else []
            q.poids = q.poids if k is None else self._fois(q.poids, k)
        self.L += avant
        return None

    def avant(self, sorte, src, k, suite):
        """→ (la couleur d'avant cet effet, vrai si elle est relue à part). Des caractères ou des points tracés sur l'image déplacée se mêlent à l'image intacte, pas à un mélange des deux.
        src : la couleur ; suite : les effets d'après, qui ne doivent plus rien déplacer"""
        if k is None or self.node is None or sorte not in fx_plus.UV & fx_plus.LIGHT or len(self.L) > 1 or src != sorties(self.node)[0] or any(s[1] in AILLEURS for s in suite):
            return src, False
        return fx_edge.tap(self.net, self.o, self.node, lookup(self.net, self.node)).outputs["Color"], True

    def _fois(self, a, b):
        return b if a is None else a * b

    def _reste(self, q):
        out = N(self.net, 1.0)
        for h in q.trous:
            out = out * N(self.net, h)
        return out

    def tire(self, xi):
        """Pour un flou fin, qui lit l'image en beaucoup d'endroits : à chacun, une des lectures, choisie selon son poids → (où lire, ce qu'elle laisse voir)"""
        net, at, reste, bas = self.net, lookup(self.net, self.node), self._reste(self.L[0]), self.L[0].poids
        for q in self.L[1:]:
            ici = xi.over(bas) * (1 - xi.over(bas + q.poids))
            n = net("ShaderNodeMix", {0: ici.v, 4: at, 5: lookup(net, q.node)}, data_type="VECTOR")
            at, reste, bas = n.outputs[1], reste + (self._reste(q) - reste) * ici, bas + q.poids
        return at, reste

    def pose(self):
        """Les réunit : tout ce qui lisait l'image lit leur mélange"""
        if len(self.L) == 1:
            return
        net, c, a = self.net, None, N(self.net, 0.0)
        for q in self.L:
            n = fx_edge.noeud(net, self.o, q.node, lookup(net, q.node)) if q.node == self.node else q.node      # le nœud du calque, lui, reçoit le mélange
            s = [lue(net, n).outputs[k] for k in ("Color", "Alpha")]
            w = N(net, s[1]) * q.poids * self._reste(q)
            un = net.vec("MULTIPLY", s[0], net.xyz(w.v, w.v, w.v))
            c, a = un if c is None else net.vec("ADD", c, un), a + w
        bas = a.least(1e-5).v
        instead(net, self.node, net.vec("DIVIDE", c, net.xyz(bas, bas, bas)), a.v)


def choisi(net, k, rang, xi):
    """Dans un flou fin dosé : la lecture de ce rang est-elle floue ? Une part k d'entre elles, bien réparties"""
    return ((rang * .6180339887 + xi).fract()).under(k)


def fin(net, o, i, home, rang, xi, avant, apres):
    """Où lire l'image pour un flou fin : à côté pour une part des lectures, sur place pour les autres"""
    k = fx_dosage.du_calque(net, o, i, home)
    return apres if k is None else net("ShaderNodeMix", {0: choisi(net, k, rang, xi).v, 4: avant, 5: apres}, data_type="VECTOR").outputs[1]
