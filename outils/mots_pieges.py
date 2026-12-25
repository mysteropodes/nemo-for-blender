"""Mots du code qu'une autre langue remplacerait alors qu'ils ne s'affichent pas : clé d'un dictionnaire, nom d'une prise, d'un modificateur, collection de Blender, valeur comparée.
python3 outils/mots_pieges.py   à lancer après chaque texte ajouté ; les cas relus et sans danger sont dans outils/mots_relus.json (option --relus pour l'écrire)"""
import ast, glob, json, os, sys
ICI = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.join(ICI, "..", "nemo_kit"); RELUS = os.path.join(ICI, "mots_relus.json")
lire = lambda p: open(p, encoding="utf-8").read()
mots = json.loads(lire(os.path.join(KIT, "en.json")))["py"]
mots |= {t: mots.get(t, t) for t in json.loads(lire(os.path.join(ICI, "..", "langues", "memes.json")))}      # « Position », « Index » : pareils en anglais, mais pas en chinois
L = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(lire(os.path.join(KIT, "langue.py"))).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("ASIS", "KEEP", "NEVER", "TOP")}


def prises(n):
    """nodes["…"], inputs["…"] : langue.py n'y touche pas"""
    return isinstance(n, ast.Attribute) and n.attr in {"nodes", "inputs", "outputs"}


def nom(n):
    return {n.name} if hasattr(n, "name") else {e.id for t in getattr(n, "targets", ()) for e in ast.walk(t) if isinstance(e, ast.Name)}


def cherche(n):
    """La fonction cherche-t-elle par un de ses paramètres ? → leurs rangs. val = lambda k: I[k], puis val("Largeur") : la clé est à l'appel, pas entre les crochets"""
    P, out = [a.arg for a in n.args.posonlyargs + n.args.args], set()
    for q in ast.walk(n):
        k = q.slice if isinstance(q, ast.Subscript) else q.args[0] if isinstance(q, ast.Call) and getattr(q.func, "attr", "") in ("get", "setdefault", "pop") and q.args else None
        if isinstance(k, ast.Name) and k.id in P:
            out.add(P.index(k.id))
    return out


def chercheuses(arbre):
    """{nom de fonction: rangs}, lambda comprises, où qu'elles soient dans le module"""
    F = {}
    for n in ast.walk(arbre):
        d = (n.name, n) if isinstance(n, ast.FunctionDef) else (n.targets[0].id, n.value) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda) and isinstance(n.targets[0], ast.Name) else None
        if d:
            F.setdefault(d[0], set()).update(cherche(d[1]))
    return F


def appels(arbre, m):
    """Les textes donnés à une fonction du kit qui s'en sert de clé : du même module, importée, ou module.fonction"""
    I = {a.asname or a.name: (n.module, a.name) for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom) for a in n.names}
    def rangs(f):
        if isinstance(f, ast.Name):
            q = I.get(f.id, ("", ""))
            return FN[m].get(f.id) or FN.get(q[0], {}).get(q[1], ())
        return FN.get(I.get(f.value.id, ("", ""))[1], {}).get(f.attr, ()) if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ()
    return rangs


def places(arbre, laisse, rangs):
    """Les textes qui servent au code, pas à l'écran"""
    for n in (n for bloc in arbre.body if not nom(bloc) & laisse for n in ast.walk(bloc)):
        if isinstance(n, ast.Subscript) and not prises(n.value):
            yield n.slice
        elif isinstance(n, ast.Dict):
            yield from (k for k in n.keys if k is not None)
        elif isinstance(n, ast.Compare):
            for q in (n.left, *n.comparators):
                yield from q.elts if isinstance(q, (ast.Tuple, ast.Set, ast.List)) else (q,)
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "new" and getattr(n.func.value, "attr", "") == "keymaps":
            yield from (k.value for k in n.keywords if k.arg == "name" and not str(getattr(k.value, "value", "")).startswith("Nemo Kit"))      # un jeu de raccourcis de Blender
        elif isinstance(n, ast.Call) and n.args:
            f = n.func
            yield from (n.args[i] for i in rangs(f) if i < len(n.args))
            if isinstance(f, ast.Attribute) and f.attr == "new" and getattr(f.value, "attr", "") in ("modifiers", "node_groups"):
                yield n.args[0]                         # un nom rangé dans le fichier, cherché plus tard, peut-être par un autre module
            elif isinstance(f, ast.Attribute) and f.attr in ("get", "setdefault", "pop", "startswith", "endswith") and not (f.attr == "get" and prises(f.value)):
                yield n.args[0]
            elif getattr(f, "id", "") in ("getattr", "hasattr", "setattr") and len(n.args) > 1:
                yield n.args[1]
        elif isinstance(n, (ast.Tuple, ast.List, ast.Set)) and len(n.elts) > 1 and all(isinstance(e, ast.Constant) and isinstance(e.value, str) and e.value.isascii() and e.value.isidentifier() and e.value.islower() for e in n.elts):
            yield from n.elts                           # une suite de mots simples : des noms, pas des textes


def constantes(arbre, laisse):
    """NOM = "texte" en tête de module : modifiers.get(NOM) cherche ce texte"""
    P = [p for n in arbre.body if isinstance(n, ast.Assign) and not nom(n) & laisse for t in n.targets for p in (zip(t.elts, getattr(n.value, "elts", ())) if isinstance(t, ast.Tuple) else [(t, n.value)])]
    return {a.id: v for a, v in P if isinstance(a, ast.Name) and isinstance(v, ast.Constant)}


vus = {}
ARBRES = {os.path.basename(f)[:-3]: ast.parse(lire(f)) for f in sorted(glob.glob(os.path.join(KIT, "*.py")))}
FN = {m: chercheuses(a) for m, a in ARBRES.items()}
for m, arbre in ARBRES.items():
    if m not in L["ASIS"]:
        laisse = L["TOP"].get(m, set()); C = constantes(arbre, laisse)
        garde = L["NEVER"] | L["KEEP"].get(m, set())
        P = {n.value: n.lineno for n in (C.get(getattr(q, "id", ""), q) for q in places(arbre, laisse, appels(arbre, m))) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value not in garde and n.value in mots}
        if P:
            vus[m] = P
if "--relus" in sys.argv:
    json.dump({m: sorted(P) for m, P in vus.items()}, open(RELUS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
relus = json.loads(lire(RELUS)) if os.path.exists(RELUS) else {}
neufs = [(m, l, t) for m, P in vus.items() for t, l in P.items() if t not in relus.get(m, ())]
for m, l, t in neufs:
    print(f"{m}.py:{l}  « {t} » deviendrait « {mots[t]} »")
print("mots pièges :", len(neufs)); sys.exit(bool(neufs))
