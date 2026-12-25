"""Ce que l'effet Boîte demande au calque : quels nœuds poser, quelles lignes, quels mots ou quelles lettres encadrer"""
import re
from . import boite, boite_coupe, boite_table as t, text_path, text_vertical
from .aplats import flat_color
from .boite_modeles import values
from .comp import PX
from .fx_pile import path, prop, stack
from .fx_plus import choices
from .text_noeuds import _tree, inputs

MOD = "AK Repères"
SOCKETS = {t.KIND: boite.SOCKETS, "coupe": (("Couleur dedans", "Color"),)}


def boxes(o):
    """Les effets Boîte allumés d'un texte"""
    return [i for i, k, on in stack(o) if k == t.KIND and on] if o.type == "FONT" else []


def dress(o, i, name, keyed=()):
    """Pose un modèle, à la taille du texte ; keyed : les réglages qui ont des clés, laissés en paix"""
    fresh = prop(i, "modele") not in o
    for k, v in values(name, o.data.size * PX, flat_color(o), lambda k: None if fresh else o.get(prop(i, k))).items():
        if path(i, k) not in keyed:
            o[prop(i, k)] = v
    o[prop(i, "modele")] = name
    o.update_tag()


# ---------------------------------------------------------------- lesquels
def pieces(body, par):
    """[(numéro dans les nœuds, texte)] des lignes, des mots ou des lettres ; une espace ne compte pas comme une lettre"""
    if par == 1:
        return list(enumerate(body.split("\n")))
    if par == 2:
        return list(enumerate(body.split()))
    return [(n, c) for n, c in enumerate(body) if not c.isspace()]


def chosen(body, par, text):
    """Les numéros que demande « 2, 4-5, -1, bonjour » ; None : tous. -1 est le dernier"""
    text, L = text.strip(), pieces(body, par)
    if not text or not par:
        return None
    many, out = len(L) if par != 1 else max(len(L), 1), set()
    rank = lambda s: int(s) - 1 if int(s) > 0 else many + int(s)
    for q in re.split(r"[,;]+", text):
        q = q.strip()
        m = re.fullmatch(r"(-?\d+)(?:\s*(-)\s*(-?\d*))?", q)
        if m:
            a = rank(m[1])
            b = a if not m[2] else rank(m[3]) if m[3] else many - 1
            out |= {L[n][0] if n < len(L) else n for n in range(max(a, 0), b + 1)}      # une ligne coupée par le cadre du texte n'est pas dans la liste : son numéro suffit
        elif q:
            out |= spelled(L, q, par)
    return out


def spelled(L, q, par):
    """Les morceaux du texte où l'on lit q, sans regarder les capitales ni la ponctuation autour"""
    bare, words = (lambda s: s.casefold().strip(".,;:!?…«»\"'()")), q.split()
    if par != 2:
        return {n for n, s in L if bare(q) in s.casefold()}
    return {L[n + k][0] for n in range(len(L) - len(words) + 1) for k in range(len(words)) if all(bare(L[n + j][1]) == bare(w) for j, w in enumerate(words))}


def mask(o, i):
    """Une case par boîte possible, « 1 » : on la garde ; vide : toutes"""
    par = int(o.get(prop(i, "par"), 0))
    L = chosen(o.data.body, par, str(o.get(prop(i, "lesquels"), "")))
    return "" if L is None else "".join("1" if n in L else "0" for n in range(max(L, default=0) + 1)) + "0"


def kept(o, n, by, at):
    """Un texte décomposé en morceaux d'un niveau (1 lignes, 2 mots, 3 lettres) : n, celui qui commence à la lettre at, garde les boîtes des siens. → les effets de n"""
    out = []
    for i, k, on in stack(n):
        par = int(n.get(prop(i, "par"), 0)) if k == t.KIND else 0
        if k == t.KIND:
            if par < by:                                # une boîte autour de plusieurs morceaux n'est à aucun
                continue
            L, first, mine = chosen(o.data.body, par, str(o.get(prop(i, "lesquels"), ""))), len(pieces(o.data.body[:at], par)) - (par == 1), len(pieces(n.data.body, par))
            whole = [r for r, (q, _s) in enumerate(pieces(o.data.body, par)) if L is None or q in L]
            here = [r - first + 1 for r in whole if first <= r < first + mine]
            if not here:
                continue
            n[prop(i, "lesquels")] = "" if par == by or len(here) == mine else ", ".join(map(str, here))
            if par == by:
                n[prop(i, "par")] = 0.0
                if int(n.get(prop(i, "grad"), 0)) == 3:             # une couleur sur deux : la sienne
                    n[prop(i, "grad")], n[prop(i, "couleur")] = 0.0, tuple(n[prop(i, "couleur2" if whole.index(first) % 2 else "couleur")])
        out.append([i, k, on])
    return out


def follow(o):
    """Le texte ou le choix a changé : les boîtes suivent. Vrai si quelque chose a bougé"""
    moved = False
    for i in boxes(o):
        s = next((inputs(m)[boite.WHO] for m in o.modifiers if m.name.startswith("AK ") and m.name.endswith(f" {i}") and m.type == "NODES" and m.node_group and boite.WHO in inputs(m)), None)
        if s is not None and s.value != (v := mask(o, i)):
            s.value, moved = v, True
    m = o.modifiers.get(MOD)
    if m and m.node_group:
        I = inputs(m)
        for k, v in (("Police", o.data.font), ("Taille", o.data.size)):
            if I[k].value != v:
                I[k].value, moved = v, True
    return moved


# ---------------------------------------------------------------- les nœuds
def landmarks(add):
    """Le modificateur qui relève la place de chaque lettre au repos, avant les animations ; add vient de text_range.build"""
    add(MOD, _tree("Repères de lettres", [("Police", "Font"), ("Taille", "Float")], boite.rest))


def landed(o, add):
    """Le modificateur qui relève la pose de chaque lettre après les animations et le tracé, si une boîte s'incline avec elles"""
    if any(read(o, i)["penche"] for i in boxes(o)):
        add(MOD + " 2", _tree("Pose des lettres", [], boite.stance))


def read(o, i):
    """Les listes de l'effet ; celles qui ne servent pas valent 0, pour partager les mêmes nœuds"""
    C = choices(o, i, t.KIND)
    get = lambda k: o.get(prop(i, k), t.START[k]) or (0 if k in t.LISTS else 1)
    C = {k: 0 if t.idle(k, get) else v for k, v in C.items()}
    road = text_path.spec(o) is not None or text_vertical.on(o)      # sur un tracé ou en colonne, une lettre n'est plus où elle était au repos : on la mesure en place
    C["mesure"] = 2 if road and not C["mesure"] else C["mesure"]
    C["penche"] = int(C["par"] > 1 and (road or C["mesure"] == 2 and not C["reunir"]))     # un mot ou une lettre qui tourne emmène sa boîte
    return C


def cuts(o):
    return [i for i in boxes(o) if read(o, i)["cache"]]


def recipe(o, i, kind):
    """→ (corps du groupe, son nom, réglages liés en plus)"""
    C = read(o, i)
    name = f"{'Boîte' if kind == t.KIND else 'Découpe de boîte'} {i} ({'-'.join(str(v) for v in C.values())})"
    return (boite.drawn(C, i, boite_coupe.cutter), name, {}) if kind == t.KIND else (boite_coupe.cut(C, i), name, {"Couleur dedans": prop(i, "lcouleur")})


def given(o, i, kind, paint, strokes):
    """Les matières et le choix que lisent les nœuds. paint() : la matière de la boîte ; strokes : celles des contours du texte"""
    if kind == t.KIND:
        return {"Matière 2": paint(), boite.WHO: mask(o, i)}
    if read(o, i)["cache"] == boite_coupe.HOLES:
        return {"Matière 2": paint()}
    return dict(zip(("Matière 2", "Matière 3"), strokes))
