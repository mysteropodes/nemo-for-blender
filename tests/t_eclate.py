"""Décomposer textes et formes : même image avant et après"""
import sys, os, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import explode as X, fx, folders, dossiers_lus, precomp, pen, units, cadres, lettres
from mathutils import Vector
S = bpy.context.scene; W_, H_ = 600, 300
def image(n, f=1):
    rendu(n, f); i = bpy.data.images[-1] if 0 else bpy.data.images.load(OUT + "/" + n + ".png", check_existing=False); a = np.empty(W_ * H_ * 4, np.float32); i.pixels.foreach_get(a); return a.reshape(H_, W_, 4)[..., :3]
def ecart(a, b): d = np.abs(a - b).max(2); return round(float((d > .25).mean()) * 100, 3)
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    bpy.context.view_layer.objects.active = L[0]
def texte(body, **k):
    compo(W_, H_); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="TEXT", color=(1, 1, 1)); o = bpy.context.object; o.data.body = body; o.data.size = .7
    for q, v in k.items(): setattr(o.data, q, v)
    o.rotation_euler.z = .3; o.scale = (1.2, .9, 1); o.location = (.2, -.1, 0); bpy.context.view_layer.update(); return o
def calques(): return [o for o in S.objects if o.get("ak_calque") and o.ak_visible]
for by, n in (("LETTER", 14), ("WORD", 5), ("LINE", 2)):
    for f in (False, True):
        o = texte("AVA To éclat\nde Rire", align_x="CENTER", space_line=1.3, space_character=1.1); a = image("av")
        bpy.ops.nemo_kit.explode_text(by=by, shapes=f, folder=False); L = calques(); b = image(f"ap_{by}_{int(f)}"); e = ecart(a, b)
        n = {"LETTER": 16, "WORD": 5, "LINE": 2}[by]
        ok(f"{by} {'formes' if f else 'textes'} : même image, {n} calques", len(L) == n and e < .35 and all(q.type == ("CURVE" if f else "FONT") for q in L), (len(L), e, [q.name for q in L][:6]))
for by, f in (("LETTER", False), ("WORD", False), ("LINE", False), ("LETTER", True)):
    o = texte("Styles", align_x="CENTER"); lettres.dress(o, (0, 1, 2), color=(1, .1, .1), size=160); lettres.dress(o, (4,), color=(.1, 1, .1), size=60); fx.rebuild(o); bpy.context.view_layer.update(); a = image("st")
    bpy.ops.nemo_kit.explode_text(by=by, shapes=f, folder=False); L2 = calques(); b = image(f"st_{by}_{int(f)}"); ok(f"plusieurs styles, {by} {'formes' if f else 'textes'} : même image", ecart(a, b) < .35 and len(L2) == (6 if by == "LETTER" else 1), (len(L2), ecart(a, b)))
o = texte("AVA To éclat\nde Rire"); bpy.ops.nemo_kit.explode_text(by="LINE", shapes=False, folder=False); L = calques()
ok("ordre de lecture dans la timeline", [q.name for q in dossiers_lus.ordered(S) if q in L] == ["AVA To éclat", "de Rire"], [q.name for q in dossiers_lus.ordered(S)])
def cerne(by, f): o = texte("Un deux", align_x="RIGHT"); o.ak_line_on = True; o.ak_line_color = (1, 0, 0, 1); o.ak_line_width = 6; bpy.ops.nemo_kit.explode_text(by=by, shapes=True, folder=f); return image("c" + by)
a = cerne("LINE", False); b = cerne("LETTER", True); L = [q for q in S.objects if q.type == "CURVE"]
ok("contour repris : lettre par lettre comme d'un bloc, dans un dossier", ecart(a, b) < .1 and any(precomp.is_ctl(q) for q in S.objects) and all(q.ak_line_on and q.ak_line_width == 6 for q in L), ecart(a, b))
o = texte("Bouge ici"); o.keyframe_insert("location", frame=1); o.location.x += 1; o.keyframe_insert("location", frame=20); S.frame_set(20); a = image("av3", 20); S.frame_set(5)
bpy.ops.nemo_kit.explode_text(by="WORD", shapes=False, folder=False); b = image("ap3", 20); ok("texte animé : les mots le suivent", ecart(a, b) < .35, ecart(a, b))
L = calques(); c = L[0]; ok("ancrage au milieu du morceau", (cadres.box(c)[0] + cadres.box(c)[-1]).xy.length < .02, cadres.box(c)[0])
bpy.ops.ed.undo_push() if 0 else None
# une forme avec trou et deux ilots
compo(W_, H_); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, 1, 1)); o = bpy.context.object
q = pen.read(o.data)[0]; f = lambda k, x: {"closed": True, "pts": [[p[0] * k + Vector((x, 0, 0)), p[1] * k + Vector((x, 0, 0)), p[2] * k + Vector((x, 0, 0)), p[3]] for p in q["pts"]]}
pen.write(o.data, [f(.5, -1.5), f(.25, -1.5), f(.1, -1.5), f(.3, 1.5)]); fx.rebuild(o); bpy.context.view_layer.update(); a = image("fav")
ok("contour, trou, ilot dans le trou, voisin", sorted(map(sorted, X.outlines(o))) == [[0, 1], [2], [3]], X.outlines(o))
choisir(o); bpy.ops.nemo_kit.explode_shape(folder=False); b = image("fap"); L = calques(); ok("un calque par contour, même image", len(L) == 3 and ecart(a, b) < .2, (len(L), ecart(a, b)))
choisir(*L); bpy.ops.nemo_kit.join_shapes(); b = image("fre"); ok("réunies : une seule forme, même image", len(calques()) == 1 and ecart(a, b) < .2, (len(calques()), ecart(a, b)))
r = bpy.ops.nemo_kit.explode_text(); ok("rien à décomposer : message, rien ne change", r == {"CANCELLED"})
print("FIN")
