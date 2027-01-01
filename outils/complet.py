"""Fabrique le .zip complet d'une version dont les moteurs n'ont pas changé : ils sont repris octet pour octet du dernier paquet Windows ARM public.
    python3 outils/complet.py <commit> <nemo_kit-X-windows-arm.zip public> <sortie.zip>
À passer ensuite à paquets.py. S'arrête si la source d'un moteur a changé depuis : il faut alors les refabriquer (.github/workflows/systemes.yml)."""
import io
import re
import subprocess
import sys
import tarfile
import tomllib
import zipfile

FICHE, REPRIS = "blender_manifest.toml", ("wheels/", "moteurs/")
SOURCES = "moteur", "moteur_2d", "moteur_3d", "moteur_rive"


def git(*mots):
    return subprocess.run(["git", *mots], check=True, capture_output=True).stdout


def fiche(neuve, publique):
    """La fiche du dépôt, avec les systèmes et les moteurs JavaScript de la fiche publique"""
    systemes, moteurs = re.search(r"^platforms = .*\n", publique, re.M)[0], re.search(r"# Le moteur JavaScript.*?\]\n", publique, re.S)[0]
    return neuve.replace("license = ", systemes + "license = ", 1).replace("\n[permissions]", moteurs + "\n[permissions]", 1)


def main(commit, public, vers):
    with zipfile.ZipFile(public) as z:
        P = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    avant = "v" + tomllib.loads(P[FICHE].decode())["version"]
    if git("diff", "--name-only", avant, commit, "--", *SOURCES):
        sys.exit(f"la source d'un moteur a changé depuis {avant}")
    with tarfile.open(fileobj=io.BytesIO(git("archive", commit, "nemo_kit"))) as t:
        F = {m.name.removeprefix("nemo_kit/"): t.extractfile(m).read() for m in t.getmembers() if m.isfile()}
    for n, b in P.items():
        if n.startswith(REPRIS) and F.setdefault(n, b) != b:
            sys.exit(f"{n} n'est plus celui de {avant}")
    F[FICHE] = fiche(F[FICHE].decode(), P[FICHE].decode()).encode()
    with zipfile.ZipFile(vers, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
        for n in sorted(F, key=lambda n: (n != FICHE, n)):
            w.writestr(n, F[n])
    print("depuis", avant, ":", len(F), "fichiers ; en plus", sorted(set(F) - set(P)), "; en moins", sorted(set(P) - set(F)), "; changés", sum(P[n] != b for n, b in F.items() if n in P))


if __name__ == "__main__":
    main(*sys.argv[1:4])
