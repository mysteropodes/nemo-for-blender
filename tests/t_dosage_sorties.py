"""Un effet dosé dans un fichier de formes (SVG, Rive, Lottie) : jamais montré en entier, toujours nommé"""
import glob, os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_dosage_pose as pose
C, O = bpy.context, bpy.ops.nemo_kit
def dit(nom, t): return f"partial {nom[0]} effect" in t or f"effet {nom[1]} dosé" in t
def sort(sorte, dose):
    """→ {format: (ce qui est dit, le fichier)}"""
    compo(w=320, h=180, color=(.2, .3, .5)); sc.frame_start, sc.frame_end = 1, 2; sc.frame_set(1); O.add_layer("EXEC_DEFAULT", kind="ELLIPSE", color=(.8, .4, .2)); o = C.object; i = fx.add(C, o, sorte); fx.set_param(o, i, next(q for q in fx.FX[sorte][3] if q[0] == "couleur"), (0, 1, 0))
    if dose: pose.pose(o, i, sorte); o[f"fx{i}_effet"] = 40.0
    C.view_layer.update(); out = {}
    for bout, f in (("svg", lambda p: O.svg("EXEC_DEFAULT", filepath=p)), ("json", lambda p: O.web("EXEC_DEFAULT", kind="LOTTIE", filepath=p)), ("riv", lambda p: O.rive("EXEC_DEFAULT", filepath=p))):
        p = f"{OUT}/{sorte}{int(dose)}"; [os.remove(x) for x in glob.glob(p + "*." + bout)]; sc["ak_web_dit"] = ""; f(p + ("" if bout == "riv" else "." + bout)); L = [x for x in glob.glob(p + "/**/*.rml", recursive=True)] if bout == "riv" else glob.glob(p + "*." + bout); out[bout] = sc["ak_web_dit"], open(L[0], "rb").read() if L else b""
    return out
for sorte in ("fill", "stroke"):
    nom, a, b = {"fill": ("Flat Color", "Couleur unie"), "stroke": ("Stroke", "Contour")}[sorte], sort(sorte, False), sort(sorte, True)
    ok(f"{sorte} : sans dosage, rien n'est signalé", all(q[1] and not dit(nom, q[0]) for q in a.values()) and b"<image" not in a["svg"][1], {k: q[0] for k, q in a.items()})
    ok(f"{sorte} : dosé, le SVG passe ce calque en image et le dit", dit(nom, b["svg"][0]) and b"<image" in b["svg"][1], b["svg"][0])
    for k in ("json", "riv"):
        ok(f"{sorte} : dosé, {k} s'en passe et le nomme", b[k][1] and b[k][1] != a[k][1] and dit(nom, b[k][0]), (len(a[k][1]), len(b[k][1]), b[k][0]))
print("FIN")
