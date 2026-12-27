"""Deux Blender qui travaillent ensemble pour un essai. Le premier (HOTE) relance le même essai dans un second ; ils s'attendent l'un l'autre par de petits fichiers"""
import sys, subprocess, time, traceback
from commun import *
from commun import ok as _ok
from bl_ext.user_default.nemo_kit import comp_layer, comp_lien, dossiers_lus, partage_colis, partage_empreinte as E, partage_session as PS
HOTE = "INVITE" not in sys.argv
D = os.path.join(OUT, os.path.basename(sys.argv[sys.argv.index("--python") + 1]).removesuffix(".py") + "_duo")
A = bpy.ops.nemo_kit
veille = [0]
def ok(nom, cond, info=""): _ok(("" if HOTE else "chez l'invité : ") + nom, cond, info if not cond else ""); return cond
def tourne(t=1.0, cond=None):
    """Laisse passer du temps, comme quand Blender attend"""
    fin = time.time() + t
    while time.time() < fin:
        if os.path.exists(os.path.join(D, "mort")): print("RESULTAT ECHEC l'autre Blender s'est arrêté", flush=True); os._exit(1)
        PS._horloge(); time.sleep(.02)
        if time.time() - veille[0] > .3: veille[0] = time.time(); comp_layer.settle(bpy.context.scene)       # sans fenêtre, le kit n'allume pas sa veille
        bpy.context.view_layer.update()
        if cond and cond(): return True
    return cond() if cond else True
def dit(n, x="1"):
    p = os.path.join(D, n)
    with open(p + ".part", "w", encoding="utf-8") as f: f.write(x)
    os.replace(p + ".part", p)
def lu(n, t=60):
    p = os.path.join(D, n)
    if not tourne(t, lambda: os.path.exists(p)): raise RuntimeError("rien reçu : " + n)
    with open(p, encoding="utf-8") as f: return f.read()
def etat(s=None):
    """L'ordre, les noms et les dossiers d'une compo"""
    def w(ns): return [(comp_lien.title(n[1]), w(n[2])) if n[0] == "COLL" else comp_lien.title(n[1]) for n in ns]
    return w(dossiers_lus.tree(s or bpy.context.scene))
def tous(): return repr({s.name: etat(s) for s in bpy.data.scenes if s.get(E.PART)})
def ob(n): return bpy.context.scene.objects.get(n)
def entre(nom, code):
    PS.entre(nom, code)
    if not ok("le projet s'ouvre", tourne(30, lambda: PS.ouverte() is None or PS.ouverte().etat is not None) and PS.ouverte() is not None, PS.dernier): raise RuntimeError("pas entré")
    return PS.ouverte()
def _mort(t, v, tb):
    traceback.print_exception(t, v, tb); print("RESULTAT ECHEC arrêt :", v, flush=True)
    dit("mort"); os._exit(1)
sys.excepthook = _mort
if HOTE:
    os.makedirs(D, exist_ok=True)
    for f in os.listdir(D): os.remove(os.path.join(D, f))
    autre = subprocess.Popen([bpy.app.binary_path, "--background", "--python", sys.argv[sys.argv.index("--python") + 1], "--", "INVITE"])
def fini():
    PS.arrete()
    if HOTE: ok("l'autre Blender se ferme bien", autre.wait(30) == 0)
