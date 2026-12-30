"""Tire du .zip complet le paquet pour iPad : le même kit, sans les moteurs compilés pour ordinateur, que l'iPad refuse d'ouvrir.
    python3 outils/paquet_ipad.py <zip complet> <dossier de sortie>
nemo_kit-<version>-ipad.zip : sa fiche ne nomme aucun système, car les Blender pour iPad ne se nomment pas tous pareil. Il n'entre pas dans index.json : il s'installe à la main.
Le kit y tient dans un seul fichier, contenu.zip, que son premier départ déplie (voir depart_ipad.py)."""
import io
import os
import re
import sys
import tomllib
import zipfile

FICHE = "blender_manifest.toml"
COMPILES = ".whl", ".dylib", ".so", ".dll", ".pyd", ".exe"


def fiche(s):
    """La fiche du kit, sans la liste des systèmes ni celle des moteurs"""
    s = re.sub(r"^platforms = \[.*?\]\n", "", s, flags=re.S | re.M)
    return re.sub(r"^(?:#[^\n]*\n)*wheels = \[.*?\]\n", "", s, flags=re.S | re.M)


def entree(nom, date):
    """Un fichier du .zip, lisible par tous"""
    q = zipfile.ZipInfo(nom, date)
    q.external_attr, q.compress_type = 0o644 << 16, zipfile.ZIP_DEFLATED
    return q


def main(source, vers):
    with zipfile.ZipFile(source) as z:
        s = fiche(z.read(FICHE).decode())
        M = tomllib.loads(s)
        if {"wheels", "platforms"} & set(M):
            sys.exit("la fiche nomme encore un moteur ou un système")
        os.makedirs(vers, exist_ok=True)
        out = os.path.join(vers, f"nemo_kit-{M['version']}-ipad.zip")
        L = [i for i in z.infolist() if not i.is_dir() and not i.filename.endswith(COMPILES)]
        dedans = io.BytesIO()
        with zipfile.ZipFile(dedans, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
            for i in L:
                if i.filename != FICHE:
                    w.writestr(entree(i.filename, i.date_time), z.read(i))
        date = max(i.date_time for i in L)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "depart_ipad.py"), encoding="utf-8") as f:
        depart = f.read()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
        w.writestr(entree(FICHE, date), s)
        w.writestr(entree("__init__.py", date), depart)
        w.writestr(entree("contenu.zip", date), dedans.getvalue(), zipfile.ZIP_STORED)
    print(out, os.path.getsize(out), "octets")


if __name__ == "__main__":
    main(*sys.argv[1:3])
