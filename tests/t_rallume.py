"""Éteindre puis rallumer le kit, et relancer Blender : le moteur JavaScript est toujours là. Dans une copie du profil, pour ne pas gêner les essais voisins.
Sous Windows, une bibliothèque ouverte est verrouillée : Blender ne pouvait plus remettre la sienne, et les expressions étaient perdues pour de bon."""
import os, shutil, subprocess, sys, time, glob; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
K = "bl_ext.user_default.nemo_kit"; P = os.path.join(OUT, "profil")
def moteur():
    js = sys.modules[K + ".js"]; e = js.Engine(lambda *a: None) if js.available() else None; r = e and e.run("[1, 2, 3].map(x => x * 2).join()"); e and e.close(); return r == "2,4,6"
if os.environ.get("ETAPE") == "1":
    import bl_ext.user_default.nemo_kit
    ok("moteur au départ", moteur()); garde = sys.modules[K + ".js"]._lib       # la bibliothèque reste ouverte, comme chez quelqu'un qui a des expressions
    for n in range(2):
        bpy.ops.preferences.addon_disable(module=K); bpy.ops.preferences.addon_enable(module=K)
        ok(f"éteint, rallumé, {n + 1} fois : moteur", moteur())
elif os.environ.get("ETAPE") == "2":
    import bl_ext.user_default.nemo_kit
    ok("Blender relancé : moteur", moteur()); js = sys.modules[K + ".js"]; M = glob.glob(os.path.join(bpy.utils.extension_path_user(K, path="moteur", create=True), "*"))
    ok("une seule copie du moteur, rien à moitié écrit", js.lib()[1] is js.Mac or len({os.path.basename(m).partition("-")[2] for m in M}) == len(M) >= 1 and not any(m.endswith("~") or ".tmp" in m for m in M), M)      # sous Windows, le lecteur de .riv se range au même endroit
else:
    if os.path.isdir(P): shutil.rmtree(P)
    shutil.copytree(os.environ["BLENDER_USER_RESOURCES"], P, ignore=shutil.ignore_patterns("__pycache__")); vus = 0
    for e in "12":
        r = subprocess.run([bpy.app.binary_path, "--background", "--python", __file__], env={**os.environ, "BLENDER_USER_RESOURCES": P, "ETAPE": e}, capture_output=True, stdin=subprocess.DEVNULL)
        L = [l for l in r.stdout.decode("utf-8", "replace").splitlines() if l.startswith("RESULTAT") or "Traceback" in l or "Error" in l]; vus += len(L); print("\n".join(L))
        if len(L) < 2: print(r.stdout.decode("utf-8", "replace")[-1500:], r.stderr.decode("utf-8", "replace")[-1500:])
    ok("les deux étapes ont tourné", vus == 5, vus); shutil.rmtree(P, ignore_errors=True)
print("FIN")
