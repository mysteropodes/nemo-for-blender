"""Lueur : même rendu sur un texte simple et sur un texte animé arrivé à sa place."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import fx, text_range as tr
compo(960, 540); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, .6, .2)); o = bpy.context.object; o.data.body = "MOTION"; o.data.size *= .8
sc.eevee.taa_render_samples = 64
i = fx.add(bpy.context, o, "glow"); sc.frame_set(1); a = rendu("lueur_simple", 1)
sc.frame_set(1); bpy.ops.nemo_kit.animate_text("EXEC_DEFAULT", True, style="FADE", by="0", out="IN"); k = tr.animators(o)[0][0]
fin = round(max(q.co.x for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves for q in c.keyframe_points)); b = rendu("lueur_anime", fin + 2); m = rendu("lueur_milieu", round(fin * .5))
d = [abs(p - q) for x in range(0, 960, 6) for y in range(0, 540, 6) for p, q in zip(a(x, y)[:3], b(x, y)[:3])]
ok("lueur identique une fois en place", sum(d) / len(d) < 2, (sum(d) / len(d), max(d), fin))
saut = max(abs(m(x, y)[2] - m(x + 1, y)[2]) for y in range(384, 420, 3) for x in range(0, 959)); ok("pas de coupure entre les lettres", saut < 40, saut)
