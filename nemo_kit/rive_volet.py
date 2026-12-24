"""Le volet d'un calque Rive, en tête d'« Options d'effet » : ce qu'il joue et comment, puis ses contrôles, une ligne chacun, rangés par groupes comme dans le fichier"""
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from . import fx_cartes as cartes, fx_pile, rive_atelier, rive_calque, rive_moteur, rive_options as R
from .fx import FX
from .fx_ui import AK_PT_controls
from .reperes import T

DEFS = ((.5, "Moitié"), (1.0, "Pleine"), (2.0, "Double"), (4.0, "Quadruple"))      # un .riv est vectoriel : il se calcule à la taille qu'on veut
TAILLES = (("0", "Celle du fichier", "Le calque a la taille de l'artboard"), ("1", "Celle de la compo", "Le calque remplit la compo ; le cadrage dit comment l'artboard s'y place"))
FONDS = (("0", "Celui du fichier", ""), ("1", "Aucun", "Le fond de l'artboard disparaît, le reste ne change pas"))
OUI = (("0", "Non", ""), ("1", "Oui", "Deux contrôles de plus : où est la souris, et si son bouton est enfoncé. Ils prennent des clés"))
_listes = {}                                            # Blender ne garde pas les textes d'une liste : on les tient pour lui


def nom(L, i, sorte):
    """Un fichier publié perd les noms que personne ne lit"""
    x = L[i] if isinstance(L[i], str) else L[i]["name"]
    return x or f"{sorte} {i + 1}"


def joue(d, b):
    """Nom de ce que joue le calque"""
    if d["sorte"] == 1 and d["n"] < len(b["animations"]):
        return nom(b["animations"], d["n"], "Animation")
    if d["sorte"] == 2 and d["n"] < len(b["machines"]):
        return nom(b["machines"], d["n"], "State machine")
    return b["default"] or "Automatique"


# ---------------------------------------------------------------- les choix
def choix(quoi, d, B):
    """[(valeur, nom, explication)] de ce qu'on peut choisir ici"""
    b = B[d["board"]]
    if quoi == "PLANCHE":
        return [(str(i), nom(B, i, "Artboard"), f"{x['w']:g} × {x['h']:g}") for i, x in enumerate(B)]
    if quoi == "JOUE":
        L = [("0:0", "Automatique", "Ce que le fichier joue de lui-même")] + [(f"2:{i}", nom(b["machines"], i, "State machine"), "State machine") for i in range(len(b["machines"]))]
        return L + [(f"1:{i}", nom(b["animations"], i, "Animation"), f"Animation, {a['seconds']:.2f} s") for i, a in enumerate(b["animations"])]
    if quoi == "INSTANCE":
        return [("-1", "Celle du fichier", "")] + [(str(i), nom(b["instances"], i, "Instance"), "") for i in range(len(b["instances"]))]
    if quoi == "PLACE":
        return [(f"{x}:{y}", t, "") for (x, y), t in R.PLACES]
    if quoi == "BOUCLE":
        return [(str(v), t, "") for v, t in R.BOUCLES]
    if quoi == "CADRE":
        return [(str(v), t, s) for v, t, s in R.CADRES]
    return list({"TAILLE": TAILLES, "FOND": FONDS, "SOURIS": OUI}.get(quoi) or [(str(v), t, "") for v, t in DEFS])


def actuel(quoi, d):
    """La valeur choisie, écrite comme dans la liste"""
    if quoi in {"FOND", "SOURIS", "TAILLE"}:
        return str(int(bool(d.get({"FOND": "nu", "SOURIS": "souris", "TAILLE": "boite"}[quoi]))))
    if quoi == "JOUE":
        return f"{d['sorte']}:{d['n']}"
    if quoi == "PLACE":
        return "{}:{}".format(*d.get("place", (0, 0)))
    if quoi == "DEF":
        return str(float(d["def"]))
    return str({"PLANCHE": d["board"], "INSTANCE": d.get("inst", -1), "BOUCLE": d.get("boucle", -1), "CADRE": d.get("cadre", 1)}[quoi])


def neuf(quoi, c, scene):
    """Ce que ce choix change dans la fiche du calque. None : comme le fichier"""
    if quoi == "PLANCHE":
        return {"board": int(c), "sorte": 0, "n": 0}
    if quoi == "JOUE":
        return dict(zip(("sorte", "n"), map(int, c.split(":"))))
    if quoi == "TAILLE":
        r = scene.render
        return {"boite": [r.resolution_x, r.resolution_y] if c == "1" else None}
    if quoi == "PLACE":
        return {"place": [int(x) for x in c.split(":")]}
    if quoi in {"FOND", "SOURIS"}:
        return {"nu" if quoi == "FOND" else "souris": True if c == "1" else None}
    if quoi in {"INSTANCE", "BOUCLE"}:
        return {"inst" if quoi == "INSTANCE" else "boucle": int(c) if c != "-1" else None}
    return {"cadre": int(c)} if quoi == "CADRE" else {"def": float(c)}


def montre(d, B):
    """[(quoi, titre)] : les lignes utiles à ce calque, et elles seules"""
    b = B[d["board"]]
    L = [("PLANCHE", "Artboard"), ("JOUE", "Joue")]
    if not rive_moteur.complet():
        return L + [("DEF", "Définition")]
    if d["sorte"] == 1:
        L.append(("BOUCLE", "Boucle"))
    if len(b.get("instances", ())) > 1:
        L.append(("INSTANCE", "Instance"))
    L.append(("TAILLE", "Taille"))
    if "boite" in d:
        L += [("CADRE", "Cadrage")] + ([("PLACE", "Alignement")] if d.get("cadre", 1) not in (0, 7) else [])
    L += [("FOND", "Fond")] + ([("SOURIS", "Souris")] if R.ecoute(b, d) or d.get("souris") else [])
    return L + [("DEF", "Définition")]


def _choix(self, context):
    d = context.object and rive_calque.fiche(context.object)
    try:
        L = choix(self.quoi, d, rive_moteur.contenu(d["src"])) if d else []
    except (RuntimeError, IndexError):
        L = []
    _listes[self.quoi] = L or [("0", "Rien", "")]
    return _listes[self.quoi]


class AK_OT_rive_joue(bpy.types.Operator):
    "Choisir ce que joue ce calque Rive, et comment. Il garde sa place, ses clés et ses effets"
    bl_idname = "nemo_kit.rive_joue"
    bl_label = "Calque Rive"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "choix"
    quoi: StringProperty(default="JOUE", options={"SKIP_SAVE"})
    choix: EnumProperty(items=_choix)

    @classmethod
    def poll(cls, context):
        return context.object is not None and rive_calque.CLE in context.object and rive_moteur.lib() is not None

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        try:
            dit(self, rive_calque.change(context, context.object, **neuf(self.quoi, self.choix, context.scene)))
        except (RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


def dit(op, reste):
    if reste:
        op.report({"INFO"}, f"{reste} réglages du fichier n'ont pas de contrôle : un calque en porte {rive_calque.WIDE} au plus")


# ---------------------------------------------------------------- le volet
def controles(o):
    """Les contrôles que le volet montre en lignes, et pas en cartes"""
    d = rive_calque.fiche(o)
    return {q[0] for q in d["regles"]} if d else set()


def groupe(ou, chemin):
    """« Carte/Titre » se range sous « Carte »"""
    return "Souris" if ou == 2 else "State machine" if ou == 0 else chemin.rpartition("/")[0]


def lignes(l, o, d, t):
    avant, c = None, None
    for i, ou, chemin, genre, _v in d["regles"]:
        q = next((q for q in fx_pile.stack(o) if q[0] == i), None)
        if q is None:
            continue
        g = groupe(ou, chemin)
        if c is None or g != avant:
            c, avant = l.column(align=True), g
            if g:
                c.label(text=g, translate=ou == 2)
        kind, key = rive_calque.GENRES[genre]
        P, titre = [fx_pile.path(i, k) for k in ((key, "py") if genre == "point" else (key,))], fx_pile.title(o, i, kind)
        r = c.row(align=True)
        on = cartes.watch(r, o, P, t)
        s = r.split(factor=cartes.NAME, align=True)
        s.label(text=titre.rpartition("/")[2], translate=False)
        if genre == "point":
            s = s.row(align=True)
            for n in (0, 1):
                s.prop(o, cartes.field(kind, i, n), text="")
        elif genre == "string":
            s.prop(o, f"ak_t{i}", text="")
        elif genre == "enum":                           # ses éléments viennent du fichier : rien à y corriger
            N, v = fx_pile.items(o, i), int(o.get(fx_pile.prop(i, key), 1))
            b = s.operator("nemo_kit.fx_choice", text=N[v - 1] if 0 < v <= len(N) else str(v), icon="DOWNARROW_HLT", translate=False)
            b.i, b.key = i, key
        else:
            cartes.value(s, o, i, kind, FX[kind][3][0], 0)
        cartes.tail(r, o, P, on, t)


def _tete(self, context):
    o = context.object
    d = rive_calque.fiche(o) if o is not None and o.select_get() else None
    if d is None:
        return
    c = self.layout.column(align=True)
    c.label(text=os.path.basename(d["src"]), icon="FILE_MOVIE", translate=False)
    if rive_moteur.lib() is None:
        c.label(text="Le lecteur Rive n'existe pas encore pour cette machine", icon="INFO")
        return
    try:
        B = rive_moteur.contenu(d["src"])
        b = B[d["board"]]
    except (RuntimeError, IndexError):
        c.label(text="Fichier introuvable : les images restent, sans changer", icon="ERROR")
        return
    for quoi, titre in montre(d, B):
        s = c.split(factor=.4, align=True)
        s.label(text=titre)
        libre = quoi in {"PLANCHE", "JOUE", "INSTANCE"} and not (quoi == "INSTANCE" and "inst" not in d)
        texte = nom(B, d["board"], "Artboard") if quoi == "PLANCHE" else joue(d, b) if quoi == "JOUE" else next((t for v, t, _s in choix(quoi, d, B) if v == actuel(quoi, d)), actuel(quoi, d))
        s = s.row(align=True)
        s.operator("nemo_kit.rive_joue", text=texte, icon="DOWNARROW_HLT", translate=not libre).quoi = quoi
        if quoi == "PLANCHE" and len(B) > 1:
            s.operator("nemo_kit.rive_planches", text="", icon="IMGDISPLAY")
    if rive_atelier.faute(d["id"]):
        c.label(text=rive_atelier.faute(d["id"]), icon="ERROR", translate=False)
    if d["regles"]:
        c.separator()
        lignes(self.layout, o, d, T())
    self.layout.separator()


def register():
    bpy.utils.register_class(AK_OT_rive_joue)
    AK_PT_controls.prepend(_tete)
    cartes.ailleurs.append(controles)


def unregister():
    cartes.ailleurs.remove(controles)
    AK_PT_controls.remove(_tete)
    bpy.utils.unregister_class(AK_OT_rive_joue)
