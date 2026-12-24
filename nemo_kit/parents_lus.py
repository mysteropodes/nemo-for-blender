"""Multi Parent : lire les parents d'un calque, leur influence, et ce que chacun donne"""
from .dossier import is_ctl
from .expr_notes import E
from .reperes import T

KEY, MARK, FLAG, WORLD = "ak_mp", "ak_mp_support", "ak_mp_ici", "ak_mp_monde"      # sur le calque : son support ; sur le support ; sur la compo ; sur l'objet fixe
INF, HEAD, MOST = "ak_inf", '["ak_inf', 8               # influences du calque, en %
NAME = "AK Parents "                                    # contraintes du calque, quand un parent ne donne pas tout
CODE = "frame+0.0"                                      # marque nos pilotes à paliers
POS, TURN, SIZE, ALL = 1, 2, 4, 7                       # ce qu'on suit d'un parent
BASES = (("b0", POS), ("b1", TURN), ("b2", SIZE))       # la place « sans parent », une par canal quand ils sont séparés
EVER, EPS = -1e6, .05


# ---------------------------------------------------------------- lecture
def on(o):
    return o is not None and KEY in o and o.parent is not None and o.parent == o[KEY]


def path(i):
    return f'{HEAD}{i}"]'


def number(p):
    """« ["ak_inf2"] » → 2"""
    return int(p[len(HEAD):-2]) if p.startswith(HEAD) else 0


def nums(o):
    H = o[KEY]
    return [i for i in range(1, MOST + 1) if H.get(f"k{i}") is not None]


def hook(o, i):
    """L'attache du parent i"""
    return o[KEY][f"k{i}"]


def flags(k):
    return int(k.get("canaux", ALL))


def apart(o):
    """Un des parents ne donne-t-il qu'une partie de son mouvement ?"""
    return any(flags(hook(o, i)) != ALL for i in nums(o))


def paths(o):
    return [path(i) for i in nums(o)] if on(o) else []


def value(o, i=1):
    if on(o):
        return float(o.get(f"{INF}{i}", 0.0))
    return 100.0 if i == 1 and up(o) else 0.0


def moving(o, i):
    """L'influence change-t-elle dans le temps, ou est-elle commandée ?"""
    from . import expr_notes
    p = path(i)
    return bool(T().curves_for(o, p)) or expr_notes.rec(o, p) is not None or bool(o.animation_data and any(d.data_path == p for d in o.animation_data.drivers))


def main(o, f=None):
    """Le parent qui compte le plus à l'image f, ou en ce moment ; None s'il n'y en a pas"""
    if not on(o):
        return o.parent
    w = {i: value(o, i) for i in nums(o)} if f is None else _shares(o, f)
    v, i = max(((v, -i) for i, v in w.items()), default=(0, 0))
    return hook(o, -i).parent if v > EPS else None


def seat(p, bone=""):
    return f"{p.name} : {bone}" if bone else p.name


def label(o, i):
    if not on(o):
        p = up(o)
        return seat(p, o.parent_bone if o.parent_type == "BONE" else "") if p else "Aucun"
    k = hook(o, i)
    return seat(k.parent, k.parent_bone if k.parent_type == "BONE" else "") if k.parent else "?"


def words(o):
    """Ce qu'on lit dans la colonne Parent"""
    if not on(o):
        return T().parent_name(o)
    N = nums(o)
    return f"{len(N)} parents" if len(N) > 1 else f"{label(o, N[0])} {round(value(o, N[0]))} %"


def ups(o, now=False):
    """Ceux dont ce calque dépend pour sa place. now : seulement ceux qui l'emmènent entièrement en ce moment"""
    if not on(o):
        return [o.parent] if o.parent and WORLD not in o.parent else []
    if now:
        L = [i for i in nums(o) if value(o, i) > EPS]
        return [hook(o, L[0]).parent] if len(L) == 1 and value(o, L[0]) > 99.9 and flags(hook(o, L[0])) == ALL else []
    return [k.parent for n in ("b0", *(f"k{i}" for i in nums(o))) for k in [o[KEY].get(n)] if k and k.parent and WORLD not in k.parent]


def line(o, now=False):
    """Le calque, ses parents, les parents de ses parents…"""
    out = []
    todo = [o] if o is not None else []
    while todo:
        q = todo.pop(0)
        if q not in out:
            out.append(q)
            todo += ups(q, now)
    return out


def reaches(p, o):
    """p dépend-il déjà de o ? Le prendre pour parent ferait une boucle"""
    seen, todo = set(), [p]
    while todo:
        q = todo.pop()
        if q is None or q in seen:
            continue
        if q == o:
            return True
        seen.add(q)
        todo += ups(q) + [c.target for c in q.constraints if getattr(c, "target", None) and not c.name.startswith(NAME)]
    return False


def owner(H):
    """Le calque que porte ce support : celui dont il lit les influences"""
    for d in H.animation_data.drivers if H.animation_data else ():
        for v in d.driver.variables:
            return v.targets[0].id
    return None


def home(o):
    """Le contrôle du dossier où le calque est rangé"""
    from . import dossier
    k = next((k for c in o.users_collection for k in [dossier.ctl(c)] if k is not None), None)
    return k if k != o else None


def _shares(o, f):
    """{parent: influence} à l'image f, sans jamais descendre sous zéro"""
    return {i: max(0.0, E().post(o, path(i), f)) for i in nums(o)}


def up(o):
    """Le parent tel qu'After le montrerait : appartenir à un dossier n'est pas un lien de parenté"""
    if on(o):
        return main(o)
    return None if is_ctl(o.parent) and "ak_lien" not in o else o.parent
