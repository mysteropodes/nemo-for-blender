"""Interface anglaise. Le code est écrit en français ; ce script rassemble les traductions dans nemo_kit/en.json, que langue.py applique si Blender n'est pas en français.
python3 langues/anglais.py manque [n]   : les textes sans traduction, sauf ceux de tels_quels.json
python3 langues/anglais.py relus        : range dans tels_quels.json ce que « manque » montre encore. À lancer après l'avoir relu : rien de ce qui s'affiche en français ne doit y entrer
python3 langues/anglais.py              : écrit nemo_kit/en.json"""
import ast
import glob
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ICI, "..", "nemo_kit")
sys.path.insert(0, SRC)
from langue import ASIS, NEVER, entree, pattern
sys.path.pop(0)
FR = re.compile(r"[éèêàâùûôîïçœÉÈÊÀ«»’…]|\b(le|la|les|des|du|un|une|et|ou|de|sur|dans|pour|avec|sans|calques?|images?|clés?|pas|au|aux|ce|cette|est|par|en|son|ses|tout|tous|toute|nouveau|nouvelle|aucun|aucune)\b|\b[ld]'", re.I)
DICO = {}
for p in sorted(glob.glob(os.path.join(ICI, "en*.json"))):
    with open(p, encoding="utf-8") as f:
        DICO.update(json.load(f))
RELUS = os.path.join(ICI, "tels_quels.json")            # relus un par un : noms de Blender, de nœuds, de formats, mots de recherche, notes du code
with open(RELUS, encoding="utf-8") as f:
    TELS = set(json.load(f))


class Lit(ast.NodeVisitor):
    def __init__(self):
        self.vus = []

    def visit_Module(self, n):
        self.corps(n)

    def corps(self, n):
        b = n.body
        doc = b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) and isinstance(b[0].value.value, str)
        for x in b[1:] if doc and not isinstance(n, ast.ClassDef) else b:
            self.visit(x)

    def visit_FunctionDef(self, n):
        for x in n.args.defaults + n.args.kw_defaults:
            x and self.visit(x)
        self.corps(n)

    def visit_JoinedStr(self, n):
        t, trous = pattern(n)
        self.vus.append((t, n.lineno))
        for v in trous:
            self.visit(v)

    def visit_FormattedValue(self, n):
        self.visit(n.value)

    def visit_Constant(self, n):
        if isinstance(n.value, str):
            self.vus.append((n.value, n.lineno))


def textes():
    out = {}
    for p in sorted(glob.glob(os.path.join(SRC, "*.py"))):
        if os.path.basename(p)[:-3] in ASIS:
            continue
        with open(p, encoding="utf-8") as f:
            v = Lit()
            v.visit(ast.parse(f.read()))
        for t, l in v.vus:
            m = os.path.basename(p)[:-3]
            out.setdefault(entree(m, t), []).append(f"{m}:{l}")
    return out


def utile(t):
    if not re.search(r"[A-Za-zÀ-ÿ]{2}|[À-ÿ]", t) or t in DICO or t in TELS:
        return False
    return bool(FR.search(t)) or t[:1].isupper() and not t.isupper() and "_" not in t and not re.match(r"[A-Z][a-z]+(Node|Socket)|NS[A-Z]|Nemo Kit|AK |ADBE|CC ", t)


def americain(t):
    for u, v in (("olour", "olor"), ("entre ", "enter "), ("entred", "entered"), ("eighbour", "eighbor"), ("nalyse", "nalyze"), ("tabilis", "tabiliz"), ("rey ", "ray ")):
        t = t.replace(u, v)
    return re.sub(r"\b([Cc])entre\b", r"\1enter", t)


def reglages(v):
    """Les réglages d'un effet : écrits dans la table, ou, pour Particules et Boîte, rangés par groupes dans la leur"""
    if isinstance(v.elts[3], ast.List):
        return v.elts[3].elts
    with open(os.path.join(SRC, v.elts[3].value.id + ".py"), encoding="utf-8") as f:
        t = next(n for n in ast.parse(f.read()).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "GROUPS")
    return [q for g in t.value.elts for q in g.elts[3].elts]


def lus(q):
    """[(clé, nom affiché)] d'un réglage écrit, ou d'une suite de réglages numérotés écrite d'un seul trait : Couleur 1, Couleur 2…"""
    if isinstance(q, ast.Tuple):
        return [(q.elts[0].value, q.elts[1].value)] if isinstance(q.elts[1], ast.Constant) else []
    return [t[:2] for t in eval(compile(ast.Expression(q.value), "réglages", "eval"), {"F": 0, "C": 0, "L": 0, "W": 0, "range": range})]


def noms(py):
    """{nom traduit: français} des réglages d'effets : leur nom français est aussi celui des nœuds"""
    K, V = [], []
    for name in ("fx_table.py", "fx_table_plus.py"):
        with open(os.path.join(SRC, name), encoding="utf-8") as f:
            t = next(n for n in ast.parse(f.read()).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FX")
        K, V = K + t.value.keys, V + t.value.values
    out = {}
    def anglais(t):
        n = re.search(r"\d+", t)
        return py.get(t) or (py.get(t.replace(n[0], "{0}"), t).replace("{0}", n[0]) if n else t)
    lost = {t for k, v in zip(K, V) for t in (k.value, *(c for q in reglages(v) for c, _n in lus(q))) if t in py} - NEVER
    if lost:                                            # « force » devenait « strength » : la matière ne trouvait plus le réglage
        raise SystemExit(f"Clés de réglages d'effets traduites par erreur : {', '.join(sorted(lost))}. Changer le texte affiché du même nom")
    double = {}
    for v in V:
        for t in (v.elts[0].value, *(n for q in reglages(v) for _c, n in lus(q))):
            if out.setdefault(anglais(t), t) != t:
                double.setdefault(anglais(t), {out[anglais(t)]}).add(t)
    if double:
        raise SystemExit("Réglages ou effets différents qui portent le même nom :\n" + "\n".join(f"  {n} = {', '.join(sorted(L))}" for n, L in double.items()))
    return out


def construit():
    with open(os.path.join(ICI, "js.json"), encoding="utf-8") as f:
        js = json.load(f)
    vus = textes()
    py = {k: americain(v) for k, v in DICO.items() if k in vus}
    dst, names = os.path.join(SRC, "en.json"), noms(py)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"py": py, "js": js, "noms": names}, f, ensure_ascii=False, indent=0, sort_keys=True)
    return dst, len(py), "textes,", len(DICO) - len(py), "qui ne servent plus,", sum(utile(t) and bool(FR.search(t)) for t in vus), "à regarder"


if __name__ == "__main__":
    if sys.argv[1:2] == ["manque"]:
        L = [(t, w) for t, w in textes().items() if utile(t)]
        a = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        n = int(sys.argv[3]) if len(sys.argv) > 3 else 10 ** 6
        print(len(L), sum(len(t) for t, _w in L))
        for t, w in L[a:a + n]:
            print(json.dumps(t, ensure_ascii=False), w[0] if len(sys.argv) > 4 else "")
    elif sys.argv[1:2] == ["relus"]:
        vus = textes()
        L = sorted({t for t in vus if t in TELS} | {t for t in vus if utile(t)})
        with open(RELUS, "w", encoding="utf-8") as f:
            json.dump(L, f, ensure_ascii=False, indent=0)
        print(len(L), "textes à laisser tels quels")
    else:
        print(*construit())
