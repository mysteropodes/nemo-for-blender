"""Mise à jour par-dessus une version déjà installée, comme chez quelqu'un : l'ancienne sert à faire un projet, la nouvelle s'installe par-dessus et le rouvre.
  python tests/maj_dessus.py --blender <programme> --avant <ancien.zip> --apres <nouveau.zip> --out <dossier vide>
Sort avec 1 si une étape rate."""
import argparse
import os
import re
import subprocess
import sys

P = argparse.ArgumentParser()
for a in ("blender", "avant", "apres", "out"):
    P.add_argument("--" + a, required=True)
A = P.parse_args()
OUT = os.path.abspath(A.out).replace("\\", "/")
os.makedirs(OUT + "/iso", exist_ok=True)
ENV = {**os.environ, "BLENDER_USER_RESOURCES": OUT + "/iso", "KEASE_USER_FOLDER": OUT + "/kease", "O": OUT, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
TETE = '''import bpy, os, sys, tomllib
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
import bl_ext.user_default.nemo_kit as K
D, F, C = os.path.dirname(K.__file__), os.environ["O"] + "/projet.blend", bpy.context
V = tomllib.load(open(D + "/blender_manifest.toml", "rb"))["version"]
allume = "bl_ext.user_default.nemo_kit" in C.preferences.addons
'''
AVANT = TETE + '''print("VERSION", V); ok("ancienne version allumée", allume)
bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
for k in ("TEXT", "RECT", "ELLIPSE"): bpy.ops.nemo_kit.add_layer(kind=k)
o = C.object; o.keyframe_insert("location", frame=0); o.location.x = 3; o.keyframe_insert("location", frame=20)
C.scene["noms"] = sorted(q.name for q in C.scene.objects)
C.preferences.addons["bl_ext.user_default.nemo_kit"].preferences.apercu_memoire = 777
T = lambda: [round(v, 3) for v in C.preferences.themes[0].view_3d.object_active]; C.scene["theme"] = T(); bpy.ops.nemo_kit.theme(); ok("habillage posé", T() != list(C.scene["theme"]))
bpy.ops.wm.save_userpref(); bpy.ops.wm.save_as_mainfile(filepath=F); ok("projet enregistré", os.path.isfile(F)); print("FIN")
'''
APRES = TETE + '''print("VERSION", V); ok("nouvelle version allumée", allume)
ok("réglage gardé", C.preferences.addons["bl_ext.user_default.nemo_kit"].preferences.apercu_memoire == 777)
restes = [os.path.relpath(os.path.join(r, f), D) for r, _d, L in os.walk(D) for f in L if "__pycache__" not in r]
Z = set(open(os.environ["O"] + "/liste.txt", encoding="utf-8").read().split("\\n")); restes = [f for f in restes if f.replace(os.sep, "/") not in Z]
ok("aucun fichier de l'ancienne version ne reste", not restes, restes[:8])
bpy.ops.wm.open_mainfile(filepath=F); s = bpy.context.scene
ok("projet rouvert, mêmes calques", sorted(q.name for q in s.objects) == list(s["noms"]), sorted(q.name for q in s.objects))
T = lambda: [round(v, 3) for v in C.preferences.themes[0].view_3d.object_active]; avant = [round(v, 3) for v in s["theme"]]
ok("l'habillage a passé la mise à jour", T() != avant, T()); bpy.ops.nemo_kit.theme(restore=True); ok("l'apparence gardée par l'ancienne version revient", T() == avant, (T(), avant))
n = len(s.objects); bpy.ops.nemo_kit.add_layer(kind="RECT"); ok("un calque de plus", len(s.objects) == n + 1)
from bl_ext.user_default.nemo_kit import boite, js, vitrine      # des modules que l'ancienne n'avait pas, et le moteur
ok("moteur des expressions", js.lib()); print("FIN")
'''


def blender(nom, *args):
    q = subprocess.run([A.blender, *args], env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    s = q.stdout.decode("utf-8", "replace").replace("\r", "")
    bad = [l for l in s.splitlines() if re.search(r"ECHEC|Traceback|\bError\b", l) and "Add-on not loaded" not in l]
    print(f"== {nom} : {q.returncode}", *[l for l in s.splitlines() if re.match("RESULTAT|VERSION", l)], sep="\n   ", flush=True)
    rate = bool(bad) or q.returncode and "FIN" not in s or nom[:2] != "in" and "\nFIN" not in s
    if rate:
        print(s[-4000:], flush=True)
    return not rate


def script(nom, texte):
    p = f"{OUT}/{nom}.py"
    with open(p, "w", encoding="utf-8") as f:
        f.write(texte)
    return ["--background", "--python", p]


def pose(z):
    return ["--offline-mode", "--command", "extension", "install-file", "-r", "user_default", "-e", os.path.abspath(z)]


import zipfile
with open(OUT + "/liste.txt", "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(zipfile.ZipFile(A.apres).namelist()))
ETAPES = [("installe l'ancienne", pose(A.avant)), ("projet avec l'ancienne", script("avant", AVANT)), ("installe la nouvelle par-dessus", pose(A.apres)), ("rouvre avec la nouvelle", script("apres", APRES))]
bons = [blender(n, *a) for n, a in ETAPES]
print("mise à jour :", "bonne" if all(bons) else "RATE")
sys.exit(not all(bons))
