"""Noms demandés à un fichier du kit qui ne les a pas (module.nom, from .module import nom, T().nom), avec le fichier où ils sont maintenant.
python3 outils/attributs.py   à lancer avant et après chaque réunion de branches"""
import ast, glob, os, sys
R = sys.argv[1] if len(sys.argv) > 1 else "."
T, W = {}, {}
for f in sorted(glob.glob(R + "/nemo_kit/*.py")):
    m = os.path.basename(f)[:-3]
    try:
        T[m] = ast.parse(open(f, encoding="utf-8").read())
    except SyntaxError as e:
        print("SYNTAXE", f, e.lineno, e.msg); continue
    W[m] = set()
    for n in ast.walk(T[m]):
        if isinstance(n, ast.Global): W[m] |= set(n.names)
    def tops(body):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)): W[m].add(n.name)
            elif isinstance(n, (ast.Import, ast.ImportFrom)): W[m] |= {(a.asname or a.name).split(".")[0] for a in n.names}
            elif isinstance(n, (ast.If, ast.Try, ast.With, ast.For)):
                tops(n.body); tops(getattr(n, "orelse", [])); tops(getattr(n, "finalbody", []))
                for h in getattr(n, "handlers", []): tops(h.body)
            for q in ast.walk(n) if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.For, ast.With)) else ():
                if isinstance(q, ast.Name) and isinstance(q.ctx, ast.Store): W[m].add(q.id)
    tops(T[m].body)
D = {}
for m, t in T.items():
    for n in t.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)): D.setdefault(n.name, []).append(m)
        elif isinstance(n, ast.Assign):
            for q in ast.walk(n):
                if isinstance(q, ast.Name) and isinstance(q.ctx, ast.Store): D.setdefault(q.id, []).append(m)
S = set()
files = [(m, T[m]) for m in T] + [("tests/" + os.path.basename(f), ast.parse(open(f, encoding="utf-8").read())) for f in glob.glob(R + "/tests/*.py")]
def recus(t, vus=()):
    """Les fichiers du kit qu'un essai reçoit d'un autre essai, par « from autre import * » : {nom: fichier}"""
    A = {}
    for n in ast.walk(t):
        if not isinstance(n, ast.ImportFrom) or n.level: continue
        u = E.get(n.module or "")
        if u is not None and n.module not in vus and any(a.name == "*" for a in n.names): A.update(recus(u, (*vus, n.module)))
        elif (n.module or "").split(".")[-1] == "nemo_kit": A.update({a.asname or a.name: a.name for a in n.names if a.name in T})
    return A
E = {m[6:-3]: t for m, t in files if m.startswith("tests/")}
for m, t in files:
    test = m.startswith("tests/"); alias = recus(t) if test else {}
    for n in ast.walk(t):
        if isinstance(n, ast.ImportFrom):
            mod = n.module or ""
            if n.level == 1 and not mod or test and mod.split(".")[-1] == "nemo_kit":
                for a in n.names:
                    if a.name in T: alias[a.asname or a.name] = a.name
                    elif a.name not in W.get("__init__", ()): S.add((m, n.lineno, "?", a.name))
            elif n.level == 1 and mod in T or test and ".nemo_kit." in "." + mod and mod.split(".")[-1] in T:
                for a in n.names:
                    if a.name not in W[mod.split(".")[-1]]: S.add((m, n.lineno, mod.split(".")[-1], a.name))
            elif n.level == 1: S.add((m, n.lineno, mod, "<fichier absent>"))
    for n in ast.walk(t):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", getattr(n.value.func, "attr", "")) == "T" and n.attr not in W["timeline"]:
            S.add((m, n.lineno, "T()", n.attr))         # la timeline du kit, demandée par T()
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias and n.attr not in W[alias[n.value.id]] and not n.attr.startswith("__"):
            S.add((m, n.lineno, alias[n.value.id], n.attr))
for m, l, a, b in sorted(S): print(f"{m}:{l}  {a}.{b}  -> {','.join(D.get(b, ['PERDU']))}")
print("demandes sans réponse :", len(S))
