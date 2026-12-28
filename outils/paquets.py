"""Tire du .zip complet les deux paquets d'une sortie, et l'index.json que lisent les mises à jour.
    python3 outils/paquets.py <zip complet> <dossier de sortie>
nemo_kit-<version>-windows-x64-mac-linux.zip : Mac, Windows et Linux, sans le moteur JavaScript de Windows ARM, qu'un antivirus prend parfois à tort pour un virus.
nemo_kit-<version>-windows-arm.zip : le paquet complet, tel quel. Un PC ARM fait souvent tourner le Blender classique : il lui faut les deux moteurs de Windows."""
import hashlib
import json
import os
import re
import shutil
import sys
import tomllib
import zipfile

FICHE, ARM = "blender_manifest.toml", "windows-arm64"
PRINCIPAL, POUR_ARM = "-windows-x64-mac-linux.zip", "-windows-arm.zip"          # la fin des deux noms ; le kit les lit dans l'index, il n'en suppose aucun
CHAMPS = "schema_version", "id", "name", "tagline", "version", "type", "maintainer", "license", "blender_version_min", "permissions", "tags"


def fiche(texte, systemes):
    """La fiche du paquet principal : sans Windows ARM ni son moteur"""
    s = re.sub(r"^platforms = \[.*?\]\n", "", texte, flags=re.S | re.M)
    s = re.sub(r"^license = ", "platforms = [" + ", ".join(f'"{q}"' for q in systemes) + "]\nlicense = ", s, count=1, flags=re.M)
    return "".join(l for l in s.splitlines(True) if "win_arm64.whl" not in l)


def allege(source, vers, texte):
    """Le même .zip, avec cette fiche et sans le moteur de Windows ARM"""
    with zipfile.ZipFile(source) as z, zipfile.ZipFile(vers, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
        L = [i for i in z.infolist() if not i.is_dir() and not i.filename.endswith("win_arm64.whl")]
        for i in L:
            q = zipfile.ZipInfo(i.filename, i.date_time)
            q.external_attr, q.compress_type = i.external_attr, zipfile.ZIP_DEFLATED
            w.writestr(q, texte if i.filename == FICHE else z.read(i))
    if {i.filename for i in L if i.filename.endswith(".whl")} != {q.removeprefix("./") for q in tomllib.loads(texte)["wheels"]}:
        sys.exit("la fiche ne nomme pas les moteurs du paquet")


def ligne(M, chemin, systemes):
    """Un paquet dans l'index"""
    with open(chemin, "rb") as f:
        b = f.read()
    print(os.path.basename(chemin), len(b), "octets :", ", ".join(systemes))
    return {**{c: M[c] for c in CHAMPS if c in M}, "platforms": systemes, "python_versions": ["3"], "archive_url": "./" + os.path.basename(chemin),
            "archive_size": len(b), "archive_hash": "sha256:" + hashlib.sha256(b).hexdigest()}


def main(source, vers):
    with zipfile.ZipFile(source) as z:
        s = z.read(FICHE).decode()
    M = tomllib.loads(s)
    if ARM not in M.get("platforms", []) or not any("win_arm64" in q for q in M["wheels"]):
        sys.exit("ce .zip n'est pas le paquet complet : il lui manque Windows ARM")
    os.makedirs(vers, exist_ok=True)
    autres, nom = [q for q in M["platforms"] if q != ARM], os.path.join(vers, f"nemo_kit-{M['version']}")
    allege(source, nom + PRINCIPAL, fiche(s, autres))
    shutil.copyfile(source, nom + POUR_ARM)
    L = [ligne(M, nom + PRINCIPAL, autres), ligne(M, nom + POUR_ARM, [ARM])]
    with open(os.path.join(vers, "index.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"version": "v1", "blocklist": [], "assetlib_auth_method": "PER_LIBRARY", "data": L}, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main(*sys.argv[1:3])
