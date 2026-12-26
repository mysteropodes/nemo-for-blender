"""Lance un test ($AK_T) dans un Blender anglais ou chinois : ses textes passent par la même traduction que l'extension"""
import ast, builtins, importlib.abc, importlib.util, os, sys
D = os.environ["R"] + "/tests/"
from bl_ext.user_default.nemo_kit import langue
assert langue.EN, "Blender est en français"
words, plain = langue.dico()["py"], builtins.exec
import re
words = {**words, "Refuser": "Deny", "Autoriser cette fois": "Allow this time", "Toujours pour ce script": "Always for this script"}
if "AK_MOTS" in os.environ:                             # certains tests ont leurs propres mots : ne traduire que ceux-là
    words = {k: v for k, v in words.items() if k in os.environ["AK_MOTS"].split("|")}
# un test peut déclarer GARDE = "a|b" (ses propres noms, à laisser en français) et DIT = {"bout de message": ("bout anglais", "bout chinois")}
garde = set()
for n in ast.parse(open(D + os.environ["AK_T"] + ".py").read()).body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("GARDE", "DIT"):
        v = ast.literal_eval(n.value)
        if isinstance(v, dict): words = {**words, **{k: w if isinstance(w, str) else w[langue.LANGUE == "zh"] for k, w in v.items()}}
        elif isinstance(v, str): garde = set(v.split("|")); words = {k: w for k, w in words.items() if k not in garde}
def trous(k):
    """Un texte à trous en motif ; le même trou une deuxième fois doit porter le même nombre"""
    vus = set(); trou = lambda q: f"(?P=h{q[1:-1]})" if q in vus else (vus.add(q), f"(?P<h{q[1:-1]}>\\d+)")[1]
    return re.compile("".join(trou(q) if re.fullmatch(r"\{\d\}", q) else re.escape(q) for q in re.split(r"(\{\d\})", k)))
PAT = [(trous(k), re.sub(r"\{(\d)\}", r"\\g<h\1>", v)) for k, v in words.items() if re.search(r"\{\d\}", k) and 3 < len(k) < 40]
class Tr(langue.Translate):
    def visit_Assign(self, n): return n if getattr(n.targets[0], "id", "") in ("GARDE", "DIT") or getattr(n.targets[0], "attr", "") == "view_transform" else self.generic_visit(n)      # « Standard » : ici, un réglage de Blender
    def visit_Subscript(self, n):                        # les entrées de nœuds gardent leur nom français dans les fichiers
        if isinstance(n.value, ast.Call) and getattr(n.value.func, "attr", "") == "inputs" or getattr(n.value, "id", "") == "I":
            n.value = self.visit(n.value); return n
        return self.generic_visit(n)
    def visit_Constant(self, n):
        if n.value.__hash__ and n.value in garde: return n
        m = super().visit_Constant(n)
        if m is n and isinstance(n.value, str) and re.search(r"[^\W\d].*\d|\d.*[^\W\d]", n.value) and len(n.value) < 60:
            for a, b in PAT:
                z = a.fullmatch(n.value)
                if z:
                    return ast.copy_location(ast.Constant(z.expand(b)), n)
            z = re.fullmatch(r"(.+?)( \d+|\.\d{3})", n.value)
            if z and z[1] in words:
                return ast.copy_location(ast.Constant(words[z[1]] + z[2]), n)
        if m is n and isinstance(n.value, str) and " · " in n.value:
            return ast.copy_location(ast.Constant(" · ".join(words.get(q, q) for q in n.value.split(" · "))), n)
        return m
def code(src, path):
    return compile(Tr("tests", words).visit(ast.parse(src)), path, "exec")
def exec_(src, g=None, l=None):
    f = sys._getframe(1)
    if g is None: g, l = f.f_globals, f.f_locals if l is None else l      # comme le vrai exec : Blender y lit ses variables locales
    return plain(code(src, "<string>") if isinstance(src, str) else src, g, *([l] if l is not None else []))
class Load(importlib.abc.Loader):
    def __init__(self, p): self.p = p
    def create_module(self, spec): return None
    def exec_module(self, m): m.__file__ = self.p; plain(code(open(self.p).read(), self.p), m.__dict__)
class Find(importlib.abc.MetaPathFinder):
    def find_spec(self, n, *_a):
        p = D + n + ".py"
        return importlib.util.spec_from_loader(n, Load(p), origin=p) if "." not in n and os.path.isfile(p) else None
sys.meta_path.insert(0, Find()); builtins.exec = exec_
p = D + os.environ["AK_T"] + ".py"
g = {"__name__": "__main__", "__file__": p, "__builtins__": builtins}; plain(code(open(p).read(), p), g)
