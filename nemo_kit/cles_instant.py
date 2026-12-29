"""Deux outils de la barre des clés : caler les clés choisies sur l'instant courant, et les jouer à l'envers.
Chaque calque garde ses écarts entre ses clés. Le temps est celui de la compo : un calque rangé dans un dossier décalé se cale au même endroit que les autres."""
import bpy
from bpy.props import EnumProperty
from . import caches, drawings, tl_keys
from .gestes_cles import finish, renverse
from .reperes import T
from .tl_ops_base import UNDO, _Keyed

CALER = (("FIRST", "Caler sur l'instant courant", "La première clé choisie de chaque calque vient à la tête de lecture, les autres suivent. Si elles y sont déjà, chaque propriété s'y cale à son tour"),
         ("LAST", "Finir à l'instant courant", "La dernière clé choisie de chaque calque vient à la tête de lecture, les autres suivent"),
         ("BLOCK", "Amener le tout à l'instant courant", "Toutes les clés choisies se déplacent ensemble : les décalages entre calques restent"))
RENVERSER = (("ALL", "Inverser le mouvement", "Toutes les clés choisies se jouent à l'envers, d'un bloc : le calque parti en dernier part en premier"),
             ("LAYER", "Inverser calque par calque", "Chaque calque se joue à l'envers à sa place : l'ordre des départs reste"))


def tenues(context):
    """[(calque, courbe, clé, image comptée depuis la tête de lecture)] des clés choisies. La clé d'un masque compte avec son calque"""
    la, L = {}, []
    for o, fc, k in tl_keys.picked_keys_by_layer(context):
        c = fc.as_pointer()
        if c not in la:
            la[c] = T().here(context, o, fc.data_path)
        L.append((caches.owner(o), fc, k, k.co.x - la[c]))
    return L


def lots(L, par):
    """Range ces clés par lots qui bougent d'un bloc : tout (None), par calque, ou par propriété. X et Y d'une position restent ensemble"""
    G = {}
    for q in L:
        o, fc = q[0], q[1]
        G.setdefault({"LAYER": lambda: o.name, "PROP": lambda: (fc.id_data.as_pointer(), fc.data_path)}.get(par, lambda: None)(), []).append(q)
    return list(G.values())


def ecarts(L, par, bout):
    """[(lot, de combien d'images il doit bouger)]"""
    return [(G, -bout(q[3] for q in G)) for G in lots(L, par)]


def cale(L, mode):
    """Décale les clés ; rend celles qui ont bougé"""
    bout = max if mode == "LAST" else min
    E = ecarts(L, None if mode == "BLOCK" else "LAYER", bout)
    if mode != "BLOCK" and all(abs(d) < 1e-3 for _G, d in E):       # tout y est déjà : un cran plus fin
        E = ecarts(L, "PROP", bout)
    M = [(q, d) for G, d in E if abs(d) >= 1e-3 for q in G]
    for q, d in M:
        tl_keys.shift(q[2], d)
    return [q[1:3] for q, _d in M]


def inverse(L, mode):
    """Joue les clés à l'envers ; rend toutes les clés"""
    for G in lots(L, "LAYER" if mode == "LAYER" else None):
        X, C = [q[3] for q in G], {}
        axe = min(X) + max(X)
        for _o, fc, k, x in G:
            C.setdefault(fc.as_pointer(), (fc, k.co.x - x, []))[2].append(k)
        for fc, la, ks in C.values():
            ks.sort(key=lambda k: k.co.x)
            if drawings.mine(fc):
                fc.flat(ks[0].co.x, ks[-1].co.x)
            renverse(ks, axe + 2 * la)
    return [q[1:3] for q in L]


class _Tenues(_Keyed):
    def execute(self, context):
        L = tenues(context)
        if len(L) < self.moins:
            self.report({"WARNING"}, self.vide)
            return {"CANCELLED"}
        done = self.fait(context, L)
        if done:
            finish(done)
        T().redraw()
        return {"FINISHED"}


class AK_OT_keys_here(_Tenues, bpy.types.Operator):
    "Caler les clés choisies sur la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_here", "Caler sur l'instant courant", UNDO
    mode: EnumProperty(items=CALER)
    moins, vide = 1, "Choisir d'abord une clé"

    @classmethod
    def description(cls, context, p):
        return next(q[2] for q in CALER if q[0] == p.mode)

    def fait(self, context, L):
        return cale(L, self.mode)


class AK_OT_keys_flip(_Tenues, bpy.types.Operator):
    "Jouer à l'envers les clés choisies"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_flip", "Inverser le mouvement", UNDO
    mode: EnumProperty(items=RENVERSER)
    moins, vide = 2, "Choisir au moins deux clés"

    @classmethod
    def description(cls, context, p):
        return next(q[2] for q in RENVERSER if q[0] == p.mode)

    def fait(self, context, L):
        return inverse(L, self.mode)


COMMANDES = (("nemo_kit.keys_here", CALER, "Align keyframes to playhead, snap to current time, aligner les clés, tête de lecture"),
             ("nemo_kit.keys_flip", RENVERSER, "Time-Reverse Keyframes, à l'envers, retourner les clés, miroir"))
FIND = [(n, autres, op, {"mode": k}, 1) for op, L, autres in COMMANDES for k, n, _d in L]


def in_menu(l):
    for op, L, _autres in COMMANDES:
        for k, n, _d in L:
            l.operator(op, text=n).mode = k
        l.separator()


def depuis_la_barre(context, kind, event):
    """Un clic sur l'un des deux boutons ; Maj et Alt en changent la portée. Faux : ce bouton n'est pas ici"""
    how = ("EXEC_DEFAULT", True)
    if kind == "HERE":
        bpy.ops.nemo_kit.keys_here(*how, mode="FIRST" if event is None else "BLOCK" if event.alt else "LAST" if event.shift else "FIRST")
    elif kind == "FLIP":
        bpy.ops.nemo_kit.keys_flip(*how, mode="LAYER" if event is not None and event.alt else "ALL")
    else:
        return False
    return True


def register():
    for c in (AK_OT_keys_here, AK_OT_keys_flip):
        bpy.utils.register_class(c)


def unregister():
    for c in (AK_OT_keys_flip, AK_OT_keys_here):
        bpy.utils.unregister_class(c)
