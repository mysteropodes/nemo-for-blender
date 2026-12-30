"""Tire du .zip complet le paquet pour iPad : le même kit, sans les moteurs compilés pour ordinateur, que l'iPad refuse d'ouvrir.
    python3 outils/paquet_ipad.py <zip complet> <dossier de sortie>
nemo_kit-<version>-ipad.zip : sa fiche ne nomme aucun système, car les Blender pour iPad ne se nomment pas tous pareil. Il n'entre pas dans index.json : il s'installe à la main."""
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


def main(source, vers):
    with zipfile.ZipFile(source) as z:
        s = fiche(z.read(FICHE).decode())
        M = tomllib.loads(s)
        if {"wheels", "platforms"} & set(M):
            sys.exit("la fiche nomme encore un moteur ou un système")
        os.makedirs(vers, exist_ok=True)
        out = os.path.join(vers, f"nemo_kit-{M['version']}-ipad.zip")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
            for i in z.infolist():
                if i.is_dir() or i.filename.endswith(COMPILES):
                    continue
                q = zipfile.ZipInfo(i.filename, i.date_time)
                q.external_attr, q.compress_type = i.external_attr, zipfile.ZIP_DEFLATED
                w.writestr(q, s if i.filename == FICHE else z.read(i))
    print(out, os.path.getsize(out), "octets")


if __name__ == "__main__":
    main(*sys.argv[1:3])
