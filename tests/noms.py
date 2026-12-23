"""Noms utilisés mais jamais définis dans Nemo Kit : python3 tests/noms.py"""
import builtins, pathlib, symtable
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
print("noms inconnus :", n)
