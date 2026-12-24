"""Garde l'organisation du code : rien n'a le droit d'empirer. Mêmes règles que Nemo (engineering/remediation, 04_MODULARITY_POLICY).
python3 outils/limites.py            : compare le code à limites.json, sort avec 1 si quelque chose a empiré
python3 outils/limites.py serre      : après un rangement, abaisse les plafonds. Ne les relève jamais
python3 outils/limites.py bilan      : l'état du code en quelques lignes

Trois étages. Un fichier n'importe que son étage ou plus bas :
  calcul     ne connaît pas Blender : nombres, texte, fichiers, réglages
  calques    la compo, les calques, les effets, le rendu
  interface  timeline, panneaux, menus, gestes, raccourcis
Une scène ne se supprime que par comp.drop_scene : sans cela Blender relit après un rendu une scène déjà supprimée, et peut tomber sous Windows.
Les écarts d'aujourd'hui sont écrits dans limites.json, un par un. Un écart corrigé s'enlève ; aucun ne s'ajoute."""
import ast
import glob
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(ICI, "..", "nemo_kit")
FICHE = os.path.join(ICI, "limites.json")
LIGNES, CORPS = 500, 100                                # lignes non vides : par fichier, par fonction
ETAGES = ("calcul", "calques", "interface")
JETER = re.compile(r"\bscenes\s*\.\s*remove\b|\bops\.scene\.delete\b")     # supprimer une scène, même dans le texte d'un script


def pleines(L):
    return sum(1 for l in L if l.strip())


def lit(kit=KIT):
    """{module: (lignes, {fonction: lignes}, modules importés, connaît Blender, lignes qui suppriment une scène)}"""
    noms = {os.path.basename(p)[:-3]: p for p in glob.glob(os.path.join(kit, "*.py"))}
    out = {}
    for n, p in sorted(noms.items()):
        with open(p, encoding="utf-8") as f:
            s = f.read()
        L, t = s.split("\n"), ast.parse(s)
        F, liens, blender = {}, set(), False

        def visite(q, ou):
            nonlocal blender
            for x in ast.iter_child_nodes(q):
                nom = ou
                if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    nom = f"{ou}.{x.name}" if ou else x.name
                    if not isinstance(x, ast.ClassDef):
                        F[nom] = max(F.get(nom, 0), pleines(L[x.lineno - 1:x.end_lineno]))
                elif isinstance(x, ast.ImportFrom) and x.level == 1:
                    liens.update({x.module.split(".")[0]} if x.module else {a.name for a in x.names})
                elif isinstance(x, (ast.Import, ast.ImportFrom)):
                    blender |= any(m.split(".")[0] in {"bpy", "gpu", "blf", "bmesh", "gpu_extras", "bpy_extras"} for m in ([x.module or ""] if isinstance(x, ast.ImportFrom) else [a.name for a in x.names]))
                visite(x, nom)
        visite(t, "")
        permis = {i for x in t.body if n == "comp" and getattr(x, "name", "") == "drop_scene" for i in range(x.lineno, x.end_lineno + 1)}
        jete = [i for i, l in enumerate(L, 1) if i not in permis and JETER.search(l.split("#")[0])]
        out[n] = (pleines(L), F, (liens & set(noms)) - {n, "__init__"}, blender, jete)
    return out


def boucles(M):
    """Les groupes de fichiers qui s'importent en rond (Tarjan)"""
    rang, bas, pile, dans, out = {}, {}, [], set(), []

    def va(x):
        rang[x] = bas[x] = len(rang)
        pile.append(x); dans.add(x)
        for y in M[x][2]:
            if y not in rang:
                va(y); bas[x] = min(bas[x], bas[y])
            elif y in dans:
                bas[x] = min(bas[x], rang[y])
        if bas[x] == rang[x]:
            g = []
            while not g or g[-1] != x:
                g.append(pile.pop()); dans.discard(g[-1])
            if len(g) > 1:
                out.append(sorted(g))
    sys.setrecursionlimit(10000)
    for x in M:
        if x not in rang:
            va(x)
    return sorted(out, key=len, reverse=True)


def etat(M, etages):
    """Ce qui dépasse les règles aujourd'hui"""
    r = {n: ETAGES.index(e) for e, L in etages.items() for n in L}
    return {"fichiers": {n: m[0] for n, m in M.items() if m[0] > LIGNES},
            "fonctions": {f"{n}.{f}": k for n, m in M.items() for f, k in m[1].items() if k > CORPS},
            "montent": sorted(f"{n} > {d}" for n, m in M.items() if n != "__init__" for d in m[2] if n in r and d in r and r[d] > r[n]),
            "en_rond": sum(map(len, boucles(M)))}


def compare(M, fiche):
    """Tout ce qui a empiré depuis la fiche"""
    E, e, out = fiche["etages"], etat(M, fiche["etages"]), []
    connus = [n for L in E.values() for n in L]
    for n in sorted(set(M) - set(connus) - {"__init__"}):
        out.append(f"{n} : pas encore rangé dans un étage de limites.json")
    out += [f"{n} : rangé dans deux étages" for n in sorted({n for n in connus if connus.count(n) > 1})]
    out += [f"{n} : dans « calcul », mais importe Blender" for n in E["calcul"] if n in M and M[n][3]]
    out += [f"{n}, ligne {i} : supprime une scène, passer par comp.drop_scene" for n, m in M.items() for i in m[4]]
    for cle, quoi, regle in (("fichiers", "fichier", LIGNES), ("fonctions", "fonction", CORPS)):
        for n, k in e[cle].items():
            max_ = fiche[cle].get(n, regle)
            if k > max_:
                out.append(f"{n} : {quoi} de {k} lignes, plafond {max_}")
    out += [f"{x} : un étage bas importe un étage haut" for x in e["montent"] if x not in set(fiche["montent"])]
    if e["en_rond"] > fiche["en_rond"]:
        out.append(f"{e['en_rond']} fichiers s'importent en rond, plafond {fiche['en_rond']}")
    return out


def serre(M, fiche):
    e = etat(M, fiche["etages"])
    for cle in ("fichiers", "fonctions"):
        fiche[cle] = {n: min(k, e[cle][n]) for n, k in fiche[cle].items() if n in e[cle]}
    fiche["montent"] = [x for x in fiche["montent"] if x in set(e["montent"])]
    fiche["en_rond"] = min(fiche["en_rond"], e["en_rond"])
    fiche["etages"] = {k: [n for n in L if n in M] for k, L in fiche["etages"].items()}
    return fiche


def main(quoi=""):
    M = lit()
    with open(FICHE, encoding="utf-8") as f:
        fiche = json.load(f)
    mal = compare(M, fiche)
    if quoi == "bilan":
        e = etat(M, fiche["etages"])
        print(f"{len(M)} fichiers, {sum(m[0] for m in M.values())} lignes. Au-dessus des règles : {len(e['fichiers'])} fichiers, {len(e['fonctions'])} fonctions, {len(e['montent'])} liens qui montent, {e['en_rond']} fichiers en rond")
    if quoi == "serre" and not mal:
        with open(FICHE, "w", encoding="utf-8") as f:
            json.dump(serre(M, fiche), f, ensure_ascii=False, indent=1); f.write("\n")
        print("Plafonds abaissés")
    print("\n".join(mal) if mal else "Rien n'a empiré")
    return bool(mal)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:2]))
