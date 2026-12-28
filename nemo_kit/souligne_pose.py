"""Ce que l'effet Soulignement demande au calque : quels nœuds poser et quels mots souligner ; ses allures"""
from . import souligne, souligne_table as t
from .boite import WHO
from .boite_pose import chosen
from .fx_pile import path, prop, stack
from .fx_plus import choices
from .text_noeuds import inputs


def lines(o):
    """Les soulignements allumés d'un texte"""
    return [i for i, k, on in stack(o) if k == t.KIND and on] if o.type == "FONT" else []


def mask(o, i):
    """Une case par mot ou par lettre, « 1 » : souligné ; vide : tous"""
    L = chosen(o.data.body, 3 if int(o.get(prop(i, "par"), 0)) == 2 else 2, str(o.get(prop(i, "lesquels"), "")))
    return "" if L is None else "".join("1" if n in L else "0" for n in range(max(L, default=0) + 1)) + "0"


def given(o, i, paint):
    """La matière, le choix et la taille que lisent les nœuds"""
    return {"Matière 2": paint(), WHO: mask(o, i), souligne.SIZE: o.data.size}


def recipe(o, i):
    """→ (corps du groupe, son nom, réglages liés en plus)"""
    C = choices(o, i, t.KIND)
    return souligne.drawn(C, i), f"Soulignement {i} ({'-'.join(str(v) for v in C.values())})", {}


def follow(o):
    """Le texte, le choix ou la taille a changé : le trait suit. Vrai si quelque chose a bougé"""
    moved = False
    for i in lines(o):
        for m in o.modifiers:
            if m.type != "NODES" or not m.node_group or not m.name.startswith("AK ") or not m.name.endswith(f" {i}"):
                continue
            I = inputs(m)
            if souligne.SIZE not in I:
                continue
            for k, v in ((WHO, mask(o, i)), (souligne.SIZE, o.data.size)):
                if I[k].value != v:
                    I[k].value, moved = v, True
    return moved


def dress(o, i, name, keyed=()):
    """Pose une allure ; keyed : les réglages qui ont des clés, laissés en paix"""
    for k, v in t.look(name).items():
        if path(i, k) not in keyed:
            o[prop(i, k)] = v
    o[prop(i, "modele")] = name
    o.update_tag()
