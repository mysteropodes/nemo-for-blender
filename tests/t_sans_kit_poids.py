"""Ce que coûte la bascule native : un compteur de 10 s, 250 valeurs, puis 5 calques de texte à clés"""
import os, sys, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, source_text, standalone
C, A = bpy.context, bpy.ops.nemo_kit
def sauve(n, avec):
    if not avec: bpy.app.handlers.save_pre.remove(standalone._before)
    p = f"{OUT}/{n}_{avec}.blend"; t = time.time(); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); t = time.time() - t
    if not avec: bpy.app.handlers.save_pre.append(standalone._before)
    return round(t, 2), round(os.path.getsize(p) / 1024)
for n in ("compteur", "cles"):
    compo(); sc.frame_end = 249
    for k in range(1 if n == "compteur" else 5):
        A.add_layer(kind="TEXT"); o = C.object
        if n == "compteur": print(expr_commandes.put(o, exprs.TEXT, "Math.round(time * 1000)")); exprs.settle()
        else: [source_text.key(o, f, f"texte {f}") for f in range(0, 240, 30)]
    sauve(n, False); a, b = sauve(n, False), sauve(n, True); ok(n + " : enregistrer reste rapide", b[0] < a[0] + 1.0, f"sans {a[0]} s {a[1]} ko, avec {b[0]} s {b[1]} ko, textes differents {len(standalone.changes(o, sc)[0])}")
