"""Noms utilisés mais jamais définis dans Nemo Kit : python3 tests/noms.py"""
import ast, builtins, pathlib, symtable
n = 0
for f in sorted((pathlib.Path(__file__).parent.parent / "nemo_kit").glob("**/*.py")):
    top = symtable.symtable(f.read_text(), str(f), "exec")
    known = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()} | set(dir(builtins)) | {"__file__", "__name__", "__package__", "__path__", "__class__"}
    def walk(t):
        global n
        for s in t.get_symbols():
            if s.is_declared_global() and s.is_assigned(): known.add(s.get_name())
        for c in t.get_children(): walk(c)
    walk(top)
    def look(t):
        global n
        for s in t.get_symbols():
            if s.is_referenced() and (s.is_global() or t is top) and s.get_name() not in known:
                n += 1; print(f"{f.name} : {s.get_name()} dans {t.get_name()} (ligne {t.get_lineno()})")
        for c in t.get_children(): look(c)
    look(top)
# Un nom lu dans un autre fichier du kit (« fichier.nom ») doit y exister : une fonction renommée ne se voit pas autrement
here = pathlib.Path(__file__).parent.parent / "nemo_kit"
trees = {f.stem: ast.parse(f.read_text()) for f in here.glob("*.py")}


def given(tree):
    """Les noms qu'un fichier donne aux autres"""
    out = set()
    for x in ast.walk(tree):
        if isinstance(x, (ast.FunctionDef, ast.ClassDef)): out.add(x.name)
        elif isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store): out.add(x.id)
        elif isinstance(x, (ast.Import, ast.ImportFrom)): out |= {(a.asname or a.name).split(".")[0] for a in x.names}
        elif isinstance(x, ast.Global): out |= set(x.names)
    return out


gives = {k: given(t) for k, t in trees.items()}
for k, t in trees.items():
    files = {}
    for x in ast.walk(t):
        if not isinstance(x, ast.ImportFrom) or x.level != 1: continue
        for a in x.names:
            if not x.module and a.name in trees: files[a.asname or a.name] = a.name
            elif x.module in trees and a.name != "*" and a.name not in gives[x.module]:
                n += 1; print(f"{k}.py : {a.name} n'est pas dans {x.module}.py (ligne {x.lineno})")
    # Un nom repris pour autre chose dans le même fichier ne dit plus rien
    for x in ast.walk(t):
        if isinstance(x, ast.arg): files.pop(x.arg, None)
        elif isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store): files.pop(x.id, None)
    for x in ast.walk(t):
        if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in files and not x.attr.startswith("__") and x.attr not in gives[files[x.value.id]]:
            n += 1; print(f"{k}.py : {x.value.id}.{x.attr} n'existe pas (ligne {x.lineno})")
print("noms inconnus :", n)
