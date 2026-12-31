"""Les mots que Blender attend tels quels (« Standard », « None », « sRGB ») ne sont traduits dans aucune langue. Sans Blender : python3 tests/mots_de_blender.py"""
import ast
import os
import sys

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nemo_kit")
sys.path.insert(0, RACINE)
import langue  # noqa: E402

REGLAGES = {"view_transform", "look", "display_device"}


def mots(arbre):
    """Les textes posés dans un de ces réglages, ou comparés à lui"""
    for n in ast.walk(arbre):
        if isinstance(n, ast.Assign):
            for c in n.targets:
                a, b = (c.elts, n.value.elts) if isinstance(c, ast.Tuple) and isinstance(n.value, ast.Tuple) else ([c], [n.value])
                yield from (v.value for k, v in zip(a, b) if getattr(k, "attr", "") in REGLAGES and isinstance(v, ast.Constant))
        elif isinstance(n, ast.Compare) and getattr(n.left, "attr", "") in REGLAGES:
            yield from (v.value for c in n.comparators for v in ast.walk(c) if isinstance(v, ast.Constant))


def ecarts():
    """[(langue, module, mots du code, mots traduits)]"""
    r = []
    for f in sorted(os.listdir(RACINE)):
        nom = f[:-3]
        if not f.endswith(".py") or nom in langue.ASIS:
            continue
        with open(os.path.join(RACINE, f), encoding="utf-8") as h:
            src = h.read()
        avant = list(mots(ast.parse(src)))
        for l in langue._autres() if avant else ():
            apres = list(mots(langue.Translate(nom, langue.dico(l)["py"]).visit(ast.parse(src))))
            if apres != avant:
                r.append((l, nom, avant, apres))
    return r


if __name__ == "__main__":
    L = ecarts()
    for x in L:
        print(*x)
    print("mots de Blender traduits :", len(L))
    sys.exit(bool(L))
