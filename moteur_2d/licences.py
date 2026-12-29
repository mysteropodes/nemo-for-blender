"""Écrit nemo_kit/moteurs/LICENCES_2D.txt : la licence de tout ce que contient la bibliothèque nemo_2d, sur chaque système.
python3 licences.py            : à relancer après chaque changement de Cargo.lock
python3 licences.py verifie    : le fichier est-il à jour ?"""
import collections
import json
import os
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
VERS = os.path.join(ICI, "..", "nemo_kit", "moteurs", "LICENCES_2D.txt")
SYSTEMES = "x86_64-unknown-linux-gnu", "x86_64-pc-windows-msvc", "aarch64-apple-darwin"
TETE = """Nemo Kit draws flat comps with its own 2D engine (moteur_2d/ in Nemo Kit's repository, GPL-3.0-or-later): nemo_2d_macos_arm64.dylib, nemo_2d_linux_x64.so and nemo_2d_windows_x64.dll. An edition without the library of a system lets Blender render everything there.
The library contains the projects below, written in Rust; vello_shaders and vello_encoding are changed by Nemo Kit, as moteur_2d/vello_shaders/NEMO.md and moteur_2d/vello_encoding/NEMO.md say. When a project offers several licences, all its texts are here."""


def paquets():
    """{(nom, version): paquet} de tout ce qui entre dans la bibliothèque : ni les outils de construction, ni les essais"""
    out = {}
    for s in SYSTEMES:
        m = json.loads(subprocess.run(["cargo", "metadata", "--locked", "--format-version", "1", "--filter-platform", s], cwd=ICI, capture_output=True, text=True, check=True).stdout)
        par, suite = {p["id"]: p for p in m["packages"]}, {n["id"]: n for n in m["resolve"]["nodes"]}
        vus, file = set(), [m["resolve"]["root"]]
        while file:
            i = file.pop()
            if i in vus or any("proc-macro" in t["kind"] for t in par[i]["targets"]):
                continue
            vus.add(i)
            file += [d["pkg"] for d in suite[i]["deps"] if any(k["kind"] is None for k in d["dep_kinds"])]
        out.update({(par[i]["name"], par[i]["version"]): par[i] for i in vus if i != m["resolve"]["root"]})
    return out


def textes(p):
    d = os.path.dirname(p["manifest_path"])
    for n in sorted(os.listdir(d)):
        if re.match(r"(licen[sc]e|copying|notice|unlicense)", n, re.I) and os.path.isfile(os.path.join(d, n)):
            with open(os.path.join(d, n), encoding="utf-8") as f:
                yield "\n".join(l.rstrip() for l in f.read().strip().splitlines())


def page():
    P, qui, sans = paquets(), collections.defaultdict(list), []
    for (nom, version), p in sorted(P.items()):
        L = list(textes(p))
        for t in L:
            qui[t].append(nom)
        if not L:
            sans.append(nom)
    trait = "=" * 78
    liste = [f"{n} {v}: {p['license']}{', ' + p['repository'] if p['repository'] else ''}" for (n, v), p in sorted(P.items())]
    fin = [f"{trait}\n{', '.join(dict.fromkeys(L))}\n{trait}\n{t}" for t, L in qui.items()]
    return "\n\n".join([TETE, "\n".join(liste), *([f"No licence file in the package, only its name above: {', '.join(sans)}. The texts below cover them."] if sans else []), *fin]) + "\n"


if __name__ == "__main__":
    t = page()
    if sys.argv[1:] == ["verifie"]:
        with open(VERS, encoding="utf-8") as f:
            sys.exit(f.read() != t and "LICENCES_2D.txt n'est pas à jour")
    with open(VERS, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)
