"""Une langue de plus que l'anglais : contrôle son dictionnaire et l'écrit dans nemo_kit/, où langue.py le trouve. Un texte absent s'affiche en anglais.
Le dictionnaire est dans langues/zh.json, rangé comme nemo_kit/en.json ({"py": …, "js": …}), ou en plusieurs fichiers langues/zh_*.json (texte français: texte chinois).
python3 langues/autre.py zh                  : contrôle, puis écrit nemo_kit/zh.json. N'écrit rien s'il reste une erreur
python3 langues/autre.py zh manque [fichier] : ce qui reste à traduire, texte français: texte anglais. Remplacer l'anglais, puis enregistrer sous langues/zh_….json
python3 langues/autre.py zh faux [dossier]   : un faux dictionnaire où chaque texte change, pour essayer le kit avant d'avoir le vrai"""
import ast
import glob
import json
import os
import re
import sys

import anglais as A

TROU = re.compile(r"(?<!\{)\{\d+\}(?!\})")
POUR = re.compile(r"%[sdgfr]|%\.\d+f")
TOUCHE = re.compile(r"‹[^›]*›")                         # une touche du clavier, dessinée en capsule dans la visite guidée
SANS_S = {"zh"}                                          # langues dont le pluriel ne change pas les mots
CODE = re.compile(r"\(function|\)\(|thisComp|=>")       # du JavaScript : seuls les mots entre guillemets se traduisent


def lit(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def anglais():
    """Tout ce qui se traduit : {français: anglais} du code et des scripts, avec les mots pareils dans les deux langues"""
    d = lit(os.path.join(A.SRC, "en.json"))
    return {**{t: t for t in lit(os.path.join(A.ICI, "memes.json"))}, **d["py"]}, d["js"]


def dictionnaire(l):
    """({français: traduction} du code, celui des scripts)"""
    py, js = {}, {}
    for p in sorted(glob.glob(os.path.join(A.ICI, l + ".json")) + glob.glob(os.path.join(A.ICI, l + "_*.json"))):
        d = lit(p)
        py |= d["py"] if isinstance(d.get("py"), dict) else d if "js" not in d else {}
        js |= d["js"] if isinstance(d.get("js"), dict) else {}
    return py, js


def signes(t, L):
    return [c for c in t if c in L]


def nu(t):
    """Le code sans ce qui est entre guillemets"""
    return re.sub(r"\"[^\"]*\"|'[^']*'", "''", t)


def marque(e):
    """« 's' * (n > 1) » ou « 's' if n > 1 else '' » : la marque du pluriel, un trou qui ne vaut que pour le français et l'anglais"""
    q = (e.left,) if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mult) else (e.body, e.orelse) if isinstance(e, ast.IfExp) else ()
    return bool(q) and all(isinstance(c, ast.Constant) and isinstance(c.value, str) and (not c.value or c.value.isalpha() and len(c.value) < 4) for c in q)


def pluriels():
    """{texte à trous: ses trous qui n'ajoutent qu'un « s »}"""
    out = {}
    for p in glob.glob(os.path.join(A.SRC, "*.py")):
        with open(p, encoding="utf-8") as f:
            T = ast.parse(f.read())
        for n in ast.walk(T):
            if isinstance(n, ast.JoinedStr):
                k, holes = A.pattern(n)
                holes = [h.value for h in holes]
            elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "format":
                k, holes = next((c.value for c in ast.walk(n.func.value) if isinstance(c, ast.Constant) and isinstance(c.value, str)), ""), n.args
            else:
                continue
            s = {"{%d}" % i for i, h in enumerate(holes) if marque(h)}
            out[k] = out[k] & s if k in out else s
    return {k: s for k, s in out.items() if s}


def faute(k, en, v, s=frozenset(), sans_s=False):
    """Pourquoi cette traduction casserait le kit, ou rien. s : les trous du pluriel de ce texte"""
    if not isinstance(v, str) or not v.strip() and k.strip():
        return "vide"
    if set(TROU.findall(v)) - set(TROU.findall(k)):
        return "un trou {n} de trop"
    if sans_s and s & set(TROU.findall(v)):
        return "enlever " + ", ".join(sorted(s & set(TROU.findall(v)))) + ", qui ajoute le « s » du pluriel"
    lost = set(TROU.findall(k)) & set(TROU.findall(en)) - set(TROU.findall(v)) - s
    if lost:
        return "il manque " + ", ".join(sorted(lost))
    if POUR.findall(v) != POUR.findall(k):
        return "les % ne sont plus les mêmes"
    if sorted(TOUCHE.findall(v)) != sorted(TOUCHE.findall(en)):
        return "les touches ‹…› ne sont plus les mêmes"
    if v.count("\n") != k.count("\n"):
        return "les retours à la ligne ne sont plus les mêmes"
    return "du code a changé, hors des guillemets" if CODE.search(k) and nu(v) != nu(k) else ""


def faute_js(k, v):
    if not isinstance(v, str) or not v.strip():
        return "vide"
    if signes(v, '"`\\[]{}\n') != signes(k, '"`\\[]{}\n') or v.count("'") > k.count("'"):
        return "les guillemets ou les crochets ne sont plus les mêmes"
    return ""


def controle(py, js, l="zh"):
    """[erreurs], [remarques]"""
    (EN, JS), S = anglais(), pluriels()
    bad = [f"{f} : {k!r} → {py[k]!r}" for k in py if k in EN for f in [faute(k, EN[k], py[k], S.get(k, frozenset()), l in SANS_S)] if f]
    bad += [f"{f} (js) : {k!r} → {js[k]!r}" for k in js if k in JS for f in [faute_js(k, js[k])] if f]
    try:
        A.noms({**EN, **{k: v for k, v in py.items() if k in EN and isinstance(v, str)}})
    except SystemExit as e:
        bad.append(str(e))
    old, left = [k for k in (*py, *js) if k not in EN and k not in JS], manque(py, js)
    return bad, [f"{len(old)} textes ne servent plus", f"{len(left)} textes manquent : ils s'afficheront en anglais"]


def manque(py, js):
    EN, JS = anglais()
    return {k: v for k, v in {**EN, **JS}.items() if k not in py and k not in js}


def ecrit(l, py, js, dossier=A.SRC):
    EN, JS = anglais()
    py = {k: v for k, v in py.items() if k in EN}
    dst = os.path.join(dossier, l + ".json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"py": py, "js": {k: v for k, v in js.items() if k in JS}, "noms": A.noms({**EN, **py})}, f, ensure_ascii=False, indent=0, sort_keys=True)
    return dst


def faux():
    """Chaque texte change, sans espace entre les mots chinois : « Flou » → « 译Blur »"""
    (EN, JS), S = anglais(), pluriels()
    EN = {k: "".join(p for p in re.split(r"(\{\d+\})", v) if p not in S.get(k, ())) for k, v in EN.items()}
    dit = lambda v: ", ".join(re.sub(r"^((?:\{\d+\}|‹[^›]*›|\W)*+)(?=[^\W\d])", r"\1译", q) for q in v.split(", "))
    return {k: v if CODE.search(k) else dit(v) for k, v in EN.items()}, dict(JS)


def main(l, quoi="", ou=""):
    if quoi == "faux":
        return print(ecrit(l, *faux(), ou or A.SRC))
    py, js = dictionnaire(l)
    if quoi == "manque":
        L = json.dumps(manque(py, js), ensure_ascii=False, indent=0)
        if ou:
            with open(ou, "w", encoding="utf-8") as f:
                f.write(L + "\n")
        return print(len(manque(py, js)), "textes") if ou else print(L)
    bad, notes = controle(py, js, l)
    print(*bad, *notes, sep="\n")
    if bad or not py:
        sys.exit(f"{len(bad)} erreurs : rien n'est écrit" if bad else f"Aucun fichier langues/{l}.json ni langues/{l}_*.json")
    print(ecrit(l, py, js))


if __name__ == "__main__":
    main(*(sys.argv[1:4] or ["zh"]))
