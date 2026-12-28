"""Pourquoi la mise à jour 0.8.5 vers 0.8.6 ne remplace rien sous Windows : ligne de commande, puis le chemin du kit dans un Blender ouvert."""
import os, subprocess, sys
B, AV, AP, O = sys.argv[1], *(os.path.abspath(p) for p in sys.argv[2:5])
def go(nom, d, *a):
    env = {**os.environ, "BLENDER_USER_RESOURCES": f"{O}/{d}", "KEASE_USER_FOLDER": f"{O}/{d}_k", "PYTHONUTF8": "1"}; os.makedirs(f"{O}/{d}", exist_ok=True)
    q = subprocess.run([B, *a], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    print(f"== {nom} : {q.returncode}\n" + q.stdout.decode("utf-8", "replace")[-3500:], flush=True)
def script(n, t):
    p = f"{O}/{n}.py"; os.makedirs(O, exist_ok=True); open(p, "w", encoding="utf-8").write(t); return p
VOIR = '''import bpy, os, tomllib, glob
D = os.path.join(bpy.utils.user_resource("EXTENSIONS"), "user_default"); print("DOSSIER", os.listdir(D))
print("RESULTAT version", tomllib.load(open(D + "/nemo_kit/blender_manifest.toml", "rb"))["version"], [os.path.basename(w)[-15:] for w in glob.glob(D + "/nemo_kit/wheels/*")])
'''
KIT = '''import bpy
from bl_ext.user_default.nemo_kit import updates as u, js
print("moteur chargé", js.lib())
u.S["found"] = {"version": "0.8.6"}
import shutil; shutil.copy(%r, bpy.app.tempdir + "/n.zip"); u._put(bpy.app.tempdir + "/n.zip"); print("RESULTAT kit", u.S.get("done"), u.S["say"])
''' % AP
pose = lambda z: ("--offline-mode", "--command", "extension", "install-file", "-r", "user_default", "-e", z)
voir = ("--background", "--python", script("voir", VOIR))
for d, etapes in (("a", [("commande, sans rien lancer entre les deux", pose(AP))]), ("b", [("lance une fois", ("--background",)), ("commande après un lancement", pose(AP))]), ("c", [("mise à jour par le kit", ("--background", "--python", script("kit", KIT)))])):
    go(d + " installe 0.8.5", d, *pose(AV))
    for n, a in etapes: go(f"{d} {n}", d, *a)
    go(d + " voir", d, *voir); go(d + " voir encore", d, *voir)
