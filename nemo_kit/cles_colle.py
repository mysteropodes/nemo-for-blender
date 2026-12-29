"""Coller une partie seulement des clés copiées, sur les clés choisies : l'accélération, ou les valeurs. Rien ne bouge dans le temps.
La première clé copiée d'une propriété va à la première choisie, la suivante à la suivante, et l'on recommence au début s'il en manque."""
import bpy
from bpy.props import EnumProperty
from . import cles_forme, drawings, tl_keys
from .reperes import T
from .tl_ops_base import UNDO, _Keyed

QUOI = (("EASE", "Coller l'accélération", "Les clés choisies prennent l'accélération des clés copiées ; leurs valeurs et leur place restent"),
        ("VALUE", "Coller les valeurs", "Les clés choisies prennent les valeurs des clés copiées ; leur accélération et leur place restent"))


def copiees():
    """{calque copié: {(propriété, axe): ses clés dans l'ordre}}"""
    out = {}
    for c in T().key_clipboard:
        out.setdefault(c["obj"], {}).setdefault((c["path"], c["index"]), []).append(c)
    for C in out.values():
        for L in C.values():
            L.sort(key=lambda c: c["dt"])
    return out


def source(C, path, index, quoi):
    """Les clés copiées à suivre pour cette courbe. Une accélération vient aussi d'une autre propriété, d'abord d'un axe qui bouge"""
    if quoi == "VALUE":
        return C.get((path, index))
    L = [C[path, index]] if (path, index) in C else []
    L += [q for (p, _i), q in C.items() if p == path] + list(C.values())
    return next((q for q in L if any(cles_forme.bouge(c["forme"]) for c in q)), L[0])


def colle(context, quoi):
    """Rend le nombre de clés changées"""
    S, cibles, rang, n = copiees(), {}, {}, 0
    for o, fc, _k in tl_keys.picked_keys_by_layer(context):
        if not drawings.mine(fc):
            rang.setdefault(o.name, len(rang))
            cibles[fc.as_pointer()] = o, fc
    for o, fc in cibles.values() if S else ():
        C = S.get(o.name) or list(S.values())[rang[o.name] % len(S)]
        src = source(C, fc.data_path, fc.array_index, quoi)
        if not src:
            continue
        L = cles_forme.rangees(fc)
        prises = {i: src[r % len(src)] for r, i in enumerate(i for i, k in enumerate(L) if k.select_control_point)}
        if quoi == "VALUE":
            cles_forme.valeurs(L, {i: c["y"] for i, c in prises.items()})
        else:
            cles_forme.pose(L, {i: c["forme"] for i, c in prises.items()})
        fc.update()
        n += len(prises)
    return n


class AK_OT_keys_paste_part(_Keyed, bpy.types.Operator):
    "Coller sur les clés choisies l'accélération des clés copiées, ou leurs valeurs"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_paste_part", "Coller l'accélération", UNDO
    do: EnumProperty(items=QUOI)

    @classmethod
    def description(cls, context, p):
        return next(q[2] for q in QUOI if q[0] == p.do)

    def execute(self, context):
        if not T().key_clipboard:
            self.report({"WARNING"}, "Copier d'abord les clés qui servent de modèle")
            return {"CANCELLED"}
        if not T().picked_keys(context):
            self.report({"WARNING"}, "Choisir d'abord une clé")
            return {"CANCELLED"}
        n = colle(context, self.do)
        T().redraw()
        if not n:
            self.report({"WARNING"}, "Les clés copiées sont d'une autre propriété")
            return {"CANCELLED"}
        return {"FINISHED"}


FIND = [(n, "Paste ease, copy easing, paste values, graphe de vitesse, lissage, courbe, collage spécial", "nemo_kit.keys_paste_part", {"do": k}, 1) for k, n, _d in QUOI]


def depuis_la_barre(context, kind, event):
    """Le bouton de la barre des clés ; Alt : les valeurs"""
    if kind == "PASTE":
        bpy.ops.nemo_kit.keys_paste_part("EXEC_DEFAULT", True, do="VALUE" if event is not None and event.alt else "EASE")
    return kind == "PASTE"


def _menu(self, _context):
    if T() and T().key_clipboard:
        self.layout.separator()
        for k, n, _d in QUOI:
            self.layout.operator("nemo_kit.keys_paste_part", text=n).do = k


def register():
    bpy.utils.register_class(AK_OT_keys_paste_part)
    bpy.types.AK_MT_keys_kind.append(_menu)


def unregister():
    bpy.types.AK_MT_keys_kind.remove(_menu)
    bpy.utils.unregister_class(AK_OT_keys_paste_part)
