"""De qui un calque dépend, prêt à montrer : ses parents, la part de chacun à l'image affichée, celui qui commande, et la chaîne au-dessus"""
from . import comp_lien, dossier, multiparent, precomp

CHAIN = 3                                               # au-delà, la chaîne n'aide plus à lire
PARTS = ((multiparent.POS, "position"), (multiparent.TURN, "rotation"), (multiparent.SIZE, "échelle"))


def title(p, bone=""):
    """Le nom qu'on lit dans la liste : celui du dossier si p est son contrôle"""
    c = dossier.folder_any(p) if precomp.is_ctl(p) else None
    return comp_lien.title(c or p) + (f" : {bone}" if bone else "")


def share(o, i):
    """« position » si le parent i ne donne que ça, ou rien s'il donne tout"""
    f = multiparent.flags(multiparent.hook(o, i))
    return "" if f == multiparent.ALL else " + ".join(n for b, n in PARTS if f & b)


def parents(o):
    """[(parent ou None, nom, part en %, ce qu'il donne, commande en ce moment ?)]"""
    if not multiparent.on(o):
        p = precomp.up(o)
        return [(p, title(p, o.parent_bone if o.parent_type == "BONE" else ""), 100.0, "", True)] if p else []
    out, lead = [], multiparent.main(o)
    for i in multiparent.nums(o):
        k = multiparent.hook(o, i)
        if k.parent:
            out.append((k.parent, title(k.parent, k.parent_bone if k.parent_type == "BONE" else ""), multiparent.value(o, i), share(o, i), k.parent == lead))
    left = 100 - sum(q[2] for q in out)
    if left > .5:                                       # ce qui manque pour faire 100 : le calque reste où il est
        out.append((None, "Aucun parent", left, "", lead is None))
    return out


def above(o):
    """La chaîne au-dessus du parent qui commande, du plus proche au plus lointain ; vide si elle est trop longue pour se lire d'un coup d'œil"""
    out, p = [], precomp.up(o)
    p = p and precomp.up(p)
    while p and p not in out:
        out.append(p)
        if len(out) > CHAIN:
            return []
        p = precomp.up(p)
    return out
