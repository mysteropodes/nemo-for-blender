"""Écrit docs/MODULES.md : chaque fichier du kit, son étage, sa phrase d'en-tête. docs/ARCHITECTURE.md explique les principaux ; ici il ne manque personne.
python3 outils/modules.py            : réécrit la liste
python3 outils/modules.py verifie    : sort avec 1 si elle n'est plus à jour, ou si un fichier n'a pas de phrase en tête"""
import ast
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
KIT, DOC = os.path.join(ICI, "..", "nemo_kit"), os.path.join(ICI, "..", "docs", "MODULES.md")
TITRES = {"calcul": "Calculation", "calques": "Layers", "interface": "Interface"}
DIT = {"calcul": "Knows nothing about Blender: numbers, text, files, settings.", "calques": "The comp, its layers, the effects, the render.", "interface": "Timeline, panels, menus, gestures, shortcuts."}


def phrase(p):
    """La première phrase du texte d'en-tête, sans retour à la ligne"""
    with open(p, encoding="utf-8") as f:
        d = " ".join((ast.get_docstring(ast.parse(f.read())) or "").split())
    i = d.find(". ")
    return (d if i < 0 else d[:i]).rstrip(". ").replace("|", "\\|")


def ecrit():
    """(texte de la page, fichiers sans phrase)"""
    with open(os.path.join(ICI, "limites.json"), encoding="utf-8") as f:
        E = json.load(f)["etages"]
    out, muets, n = [], [], 0
    for e, noms in E.items():
        L = []
        for m in sorted(noms):
            p = os.path.join(KIT, m + ".py")
            if not os.path.exists(p):
                continue
            d = phrase(p)
            muets += [] if d else [m]
            L.append(f"| `{m}.py` | {d} |")
        n += len(L)
        out += [f"## {TITRES[e]}", "", DIT[e], "", "| File | What it does, in its own words |", "|---|---|", *L, ""]
    tete = ["# Every file", "", f"The {n} files of `nemo_kit/`, by level. A file only uses its own level or the ones above it in this page.", "",
            "The sentences are the ones at the top of each file, in French like the rest of the source. [Architecture](ARCHITECTURE.md) explains the main ones in English.", "",
            "This page is written by `python3 outils/modules.py`.", ""]
    return "\n".join(tete + out), muets


if __name__ == "__main__":
    texte, muets = ecrit()
    if sys.argv[1:] == ["verifie"]:
        with open(DOC, encoding="utf-8") as f:
            vieux = f.read() != texte
        print("à jour" if not (vieux or muets) else f"à refaire : {'la page a changé' if vieux else ''} {' '.join(muets)}")
        sys.exit(1 if vieux or muets else 0)
    with open(DOC, "w", encoding="utf-8") as f:
        f.write(texte)
    print("docs/MODULES.md écrit", "| sans phrase :" if muets else "", *muets)
