"""Fabrique le .zip complet d'une version : les moteurs qui n'ont pas changé sont repris octet pour octet du dernier paquet Windows ARM public.
    python3 outils/complet.py <commit> <nemo_kit-X-windows-arm.zip public> <sortie.zip> [dossier des moteurs refabriqués]
À passer ensuite à paquets.py. Un moteur de dessin dont la source a changé se prend dans le dossier donné, pour Windows et Linux (.github/workflows/systemes.yml les fabrique) ; celui du Mac est dans le dépôt. S'arrête s'il en manque un."""
import io
import os
import re
import subprocess
import sys
import tarfile
import tomllib
import zipfile

FICHE, REPRIS = "blender_manifest.toml", ("wheels/", "moteurs/")
SOURCES = {"moteur": None, "moteur_2d": "nemo_2d", "moteur_3d": "nemo_3d", "moteur_rive": None}      # le nom de ceux qu'on sait remplacer
SYSTEMES = "windows_x64.dll", "linux_x64.so", "macos_arm64.dylib"


def git(*mots):
    return subprocess.run(["git", *mots], check=True, capture_output=True).stdout


def fiche(neuve, publique):
    """La fiche du dépôt, avec les systèmes et les moteurs JavaScript de la fiche publique"""
    systemes, moteurs = re.search(r"^platforms = .*\n", publique, re.M)[0], re.search(r"# Le moteur JavaScript.*?\]\n", publique, re.S)[0]
    return neuve.replace("license = ", systemes + "license = ", 1).replace("\n[permissions]", moteurs + "\n[permissions]", 1)


def refaits(avant, commit, dossier):
    """{fichier du paquet: contenu} des moteurs dont la source a changé depuis"""
    out = {}
    for source, nom in SOURCES.items():
        if not [n for n in git("diff", "--name-only", avant, commit, "--", source).decode().split() if not n.endswith(".md")]:
            continue
        if nom is None or dossier is None:
            sys.exit(f"la source de {source} a changé depuis {avant}")
        for s in SYSTEMES[:2]:
            with open(os.path.join(dossier, f"{nom}_{s}"), "rb") as f:
                out[f"moteurs/{nom}_{s}"] = f.read()
    return out


def main(commit, public, vers, dossier=None):
    with zipfile.ZipFile(public) as z:
        P = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    avant = "v" + tomllib.loads(P[FICHE].decode())["version"]
    neufs = refaits(avant, commit, dossier)
    with tarfile.open(fileobj=io.BytesIO(git("archive", commit, "nemo_kit"))) as t:
        F = {m.name.removeprefix("nemo_kit/"): t.extractfile(m).read() for m in t.getmembers() if m.isfile()}
    F.update(neufs)
    seuls = sorted({n.rpartition("/")[2].removesuffix("_" + SYSTEMES[0]) for n in neufs if n.endswith(SYSTEMES[0])})
    manque = [f"moteurs/{n}_{s}" for n in seuls for s in SYSTEMES if f"moteurs/{n}_{s}" not in F]
    if manque:
        sys.exit("il manque " + ", ".join(manque))
    for n, b in P.items():
        if n in neufs or n.startswith("moteurs/") and n.rpartition("/")[2].startswith(tuple(q + "_" for q in seuls)):
            continue
        if n.startswith(REPRIS) and F.setdefault(n, b) != b:
            sys.exit(f"{n} n'est plus celui de {avant}")
    F[FICHE] = fiche(F[FICHE].decode(), P[FICHE].decode()).encode()
    with zipfile.ZipFile(vers, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
        for n in sorted(F, key=lambda n: (n != FICHE, n)):
            w.writestr(n, F[n])
    print("depuis", avant, ":", len(F), "fichiers ; en plus", sorted(set(F) - set(P)), "; en moins", sorted(set(P) - set(F)), "; changés", sum(P[n] != b for n, b in F.items() if n in P))


if __name__ == "__main__":
    main(*sys.argv[1:5])
