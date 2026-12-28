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
src = open("tests/maj_dessus.py", encoding="utf-8").read(); ns = {}; exec(src[src.index("TETE = "):src.index("def blender(")], ns)
os.environ["O"] = O.replace("\\", "/")
TOUT = ns["AVANT"]; LIGNES = TOUT.splitlines()
sans = lambda mot: "\n".join(l for l in LIGNES if mot not in l)
def etat(d):
    r = f"{O}/{d}/extensions"
    for a, _b, F in os.walk(r):
        if a.count(os.sep) + a.count("/") - r.count("/") - r.count(os.sep) < 3: print("  ", a[len(r):], len(F), [f for f in F if "manifest" in f or "blender_ext" in a][:6])
RETIRE = """import bpy
bpy.ops.nemo_kit.theme(restore=True); bpy.ops.wm.save_userpref(); print("RESULTAT police", bpy.context.preferences.view.font_path_ui)
"""
KIT2 = "import bpy; print('RESULTAT police', bpy.context.preferences.view.font_path_ui)\n" + KIT
for d, etapes in (("g", [("mise à jour par le kit, habillage gardé", script("kit2", KIT2))]), ("h", [("retire l'habillage", script("retire", RETIRE)), ("mise à jour par le kit", script("kit3", KIT2))])):
    go(d + " installe", d, *pose(AV)); go(d + " projet", d, "--background", "--python", script("avant_" + d, TOUT))
    for n, f in etapes: go(f"{d} {n}", d, "--background", "--python", f)
    go(d + " voir", d, *voir)
